#!/bin/zsh
set -eu
cd "${0:A:h}"
umask 077
mkdir -p records
cd galah
typeset -a opts
if [[ -z "${DEEPSEEK_API_KEY:-}" ]]; then
 read -rs 'DEEPSEEK_API_KEY?输入 DeepSeek API Key，直接回车仅采集 HTTP：'
 echo
fi
if [[ -n "$DEEPSEEK_API_KEY" ]]; then
 export LLM_API_KEY="$DEEPSEEK_API_KEY"
 opts=(-m deepseek-flash -u https://api.deepseek.com)
 echo 'DeepSeek 模式，未缓存的请求可能产生 API 费用。'
else
 export LLM_API_KEY=disabled
 opts=(-m disabled -u http://127.0.0.1:1 -r config/capture.yaml)
 echo '本地采集模式，不调用模型。'
fi
echo 'http://127.0.0.1:18762/   Control+C 停止'
exec ../galah-mac -p openai "${opts[@]}" -c config/local.yaml -o ../records/galah.jsonl -f ../records/cache.db
