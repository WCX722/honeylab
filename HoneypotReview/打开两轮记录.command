#!/bin/bash
set -e
cd "$(dirname "$0")"
codebin="/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"
"$codebin" --new-window "$PWD" "$PWD/第一轮/记录.md" "$PWD/第二轮/记录.md"
sleep 2
"$codebin" --reuse-window --diff "$PWD/第一轮/记录.md" "$PWD/第二轮/记录.md"
