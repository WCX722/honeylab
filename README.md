# HoneyLab

在 VS Code 打开整个 HoneyLab 文件夹。打开目录不会启动实验服务。

| 文件夹 | 用途 |
|---|---|
| [EvoHoneyLab](EvoHoneyLab/使用说明.md) | 本地实验界面、Python 代码和历史数据库 |
| [HoneyDefense/galah](HoneyDefense/galah/README.md) | Galah 的 Go 源码和原项目文档 |
| [HoneyDefense](HoneyDefense/使用说明.md) | 防守侧 Python 程序和 records 本地记录 |
| [HoneypotReview](HoneypotReview/使用说明.md) | 两轮记录模板，按 ⌘⇧B 并排查看两个日志文件 |
| Strix | runs 存放已有记录，bin 链接到原安装目录。本机未找到 Strix 源码 |

两轮日志需要自行放入脱敏记录。原始日志、数据库和本地配置可能包含私人信息，请勿直接分享整个目录。原项目路径保留了指向这里的软链接。移动 HoneyLab 后需要更新这些链接。

## 本地采集演示

按 ⌘⇧P，选择 Tasks: Run Task → Galah 两轮本机采集演示。只访问本机静态页面，完成后自动关闭服务。每次在 LocalDemo 下新建时间戳目录，保存摘要和两轮独立的 galah.jsonl。⌘⇧B 仍用于原来的手工复盘文件。

## 防守观察

按 ⌘⇧P → Tasks: Run Task → 防守观察：自动归档与评判。打开 [总览](Review/reports/总览.md)，按 ⌘⇧V 预览。终端按 Control+C 停止。只需一个观察器。也可以从 HoneyLab 根目录运行 python3 Review/watch.py --once 生成一次。

每 3 秒读取 Galah 主日志和已有的 run.json、findings.sarif。只保存统计字段。查看 [质量复盘](Review/reports/质量复盘.md) 和 [归档](Review/reports/归档/)。

- 当前配置来自 HoneyDefense/galah/config/local.yaml，监听状态来自本机 galah-mac 进程。首次成功读取的配置保留在各轮摘要中，历史运行时实际配置可能不同。原始事件按自己的端口和时间归类。
- 轮次按目录和开始时间区分。已结束的记录发生变化时保留新旧摘要。未匹配目录保留曾经无法关联的快照。原始日志轮换可能改变当前统计。
- 只有已完成、有结构化报告、有同期事件且未发现时间重叠的两轮才比较完整率。相同端口与时间仍不能确认流量来源。演示样例独立展示。
- V1 检查响应字段，V2 增加请求方法检查。固定样例回归通过才采用 V2，规则只影响离线日志质量提示。没有真实阻断证据或标注时不计算防御成功率。
- VS Code 任务「防守观察：打开报告」打开两份报告。「防守观察：运行回归测试」使用临时样例，不启动任何服务。

## 大模型评测

默认使用本地 Ollama 中的 Qwen3 1.7B。观察器对计数变化异步复核，成功后至少间隔 30 秒，失败后等待 5 分钟。若本地模型服务未启动，先运行小哦。查看 [模型评测](Review/reports/模型评测.md)，同一组统计复用结果。模型从规则核实的选项中选择优先复核项，不改变任何服务。

云端可选。先撤销已暴露的旧密钥。在 VS Code 运行任务「防守观察：OpenRouter 单次评测（新密钥）」。确认屏幕上的计数，再在终端隐藏输入中使用独立新密钥。本次请求仅允许 Strix 配置中的 OpenRouter 免费模型，输出到 Review/reports/云端评测.md。密钥不写入项目。外部提供商会接收计数及固定评判说明。

## 公开数据离线评测

[两种分类器的对比](Offline/评测.md) · [训练程序](Offline/train.py)

使用 SR-BH2020-fix 的 data_capec_multilabel_fix.csv（CC0），原始数据 DOI 10.7910/DVN/OGOIXX。下载文件位于 Offline/private/data.csv，已从 Git 和编辑器搜索中排除。文件包含未经信任的网络内容，按纯文本解析，不执行或回放。排除 126003 条所有标签为零的记录和 2 条请求字段不完整的记录。

在 VS Code 的运行任务中选择「离线评测：重训与比较」会用本地数据重算两个模型，覆盖当前分类器和评测报告。Python 3.12 独立环境的依赖列在 Offline/requirements.txt。运行中的观察器读取模型 JSON，只显示 Galah 主日志上的汇总数，不保存单条请求预测。分类提示没有经过本机人工标签校准，不能自动阻断。现有本地大模型只对汇总指标做复核排序。

## Galah 实时复核与 Strix 报告

在 VS Code 运行任务“Galah 两轮本机采集演示”，然后打开 [防守总览](Review/reports/总览.md) 的演示链接。演示和正式日志分开。Strix 部分只读已有 SARIF 文件，不启动扫描，也不改变 Strix。

Galah 在写入请求日志时使用内嵌的 [SR-BH2020-fix](https://huggingface.co/datasets/mattebit/SR-BH2020-fix) 分类器 V1，结果见 defenseTriage.decision。review 表示建议复核，unflagged 表示未触发，unknown 表示无法判断。日志请求体最多保留 1 MiB，超限或读取不完整时不分类。标记不触发拦截。[离线评测和选型限制](Offline/评测.md)

模型快照在 HoneyDefense/galah/internal/logger/srbh.json，更新模型后需要重新测试和编译。回退时先停止 Galah，再将 HoneyDefense/galah-mac.pre-srbh 复制回同目录的 galah-mac。
