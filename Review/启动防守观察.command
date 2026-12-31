#!/bin/bash
cd "$(dirname "$0")" || exit 1
echo '仅观察本机已写入的日志。按 Control+C 结束。'
exec /usr/bin/python3 -u "$PWD/watch.py"
