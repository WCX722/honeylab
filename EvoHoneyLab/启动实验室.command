#!/bin/zsh
cd "${0:A:h}"
echo 'EvoHoney · 本地实验室。停止请按 Control+C。'
exec /usr/bin/python3 -B app.py
