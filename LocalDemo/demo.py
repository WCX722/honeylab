"""两轮本机普通页面访问，使用真实 Galah 静态响应，日志逐次隔离。"""
from datetime import datetime
from pathlib import Path
import json, os, socket, subprocess, time, http.client, tempfile

base = Path(__file__).resolve().parent
defense = base.parent / "HoneyDefense"
host, port = "127.0.0.1", 18762
os.umask(0o077)
with socket.socket() as sock:
    sock.bind((host, port))
root = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=base))
print("本轮记录", root)
report = ["# Galah 本地采集验证", "", "普通页面访问，静态响应。仅验证采集，不统计攻击或拦截率。", "",
          "| 轮次 | 页面 | HTTP 状态 | 日志条数（累计） | Galah 复核标记 |", "|---|---|---|---|---|"]
for name, pages in [("第一轮", ["/"]), ("第二轮", ["/", "/help"])]:
    folder = root / name
    folder.mkdir()
    log = folder / "galah.jsonl"
    with (folder / "服务.log").open("w") as out:
        proc = subprocess.Popen([str(defense/"galah-mac"), "-p","openai","-m","disabled",
            "-u","http://127.0.0.1:1","-r","config/capture.yaml","-c","config/local.yaml",
            "-o",str(log),"-f",str(folder/"cache.db")],cwd=defense/"galah",
            env={"HOME":str(Path.home()),"PATH":"/usr/bin:/bin","LLM_API_KEY":"disabled"},
            stdout=out,stderr=out)
        try:
            for i,page in enumerate(pages,1):
                client = http.client.HTTPConnection(host,port,timeout=4)
                for _ in range(60):
                    if proc.poll() is not None: raise RuntimeError("启动失败，请查看服务.log")
                    try:
                        client.connect()
                        break
                    except ConnectionRefusedError: time.sleep(.1)
                else: raise RuntimeError("启动超时")
                print(name, "浏览器模拟 → GET", page)
                try:
                    client.request("GET",page,headers={"Connection":"close"})
                    response = client.getresponse()
                    response.read()
                finally: client.close()
                for _ in range(40):
                    lines=log.read_bytes().split(b'\n')[:-1] if log.exists() else []
                    if len(lines)>=i: break
                    time.sleep(.1)
                else: raise RuntimeError("未收到预期日志，请查看服务.log")
                event=json.loads(lines[-1])
                print("Galah → HTTP",response.status,"已记录",event["httpRequest"]["method"],event["eventTime"])
                decision=event.get("defenseTriage",{}).get("decision")
                if decision not in ("review","unknown","unflagged"): decision="缺失"
                print("复核标记",decision)
                report.append(f"| {name} | {page} | {response.status} | {len(lines)} | {decision} |")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
(root/"摘要.md").write_text("\n".join(report)+"\n")
print("采集结束，已停止演示服务。",root/"摘要.md")
