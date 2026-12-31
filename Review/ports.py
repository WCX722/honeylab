import subprocess,re
from pathlib import Path

def configured(root):
    file=root/'HoneyDefense/galah/config/local.yaml'
    if not file.exists():return set()
    ports=set()
    active=False
    for line in file.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith('#'):continue
        if not line[0].isspace():
            active=line.partition('#')[0].strip()=='ports:'
        elif active:
            match=re.fullmatch(r'\s*-\s*port:\s*(\d+)\s*(?:#.*)?',line)
            if match and 0<int(match[1])<=65535:ports.add(int(match[1]))
    return ports

def listening():
    try:
        result=subprocess.run(['/usr/sbin/lsof','-nP','-a','-c','/^galah-mac$/','-iTCP','-sTCP:LISTEN','-Fn'],
                              capture_output=True,text=True,timeout=2)
        if result.returncode not in (0,1) or result.stderr:return None
        return {int(p) for p in re.findall(r'^n.*:(\d+)$',result.stdout,re.M)}
    except (OSError,subprocess.TimeoutExpired):return None
