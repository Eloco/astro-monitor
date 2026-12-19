#!/usr/bin/env bash
# 把仓库里的两页成品发到豆包线上（doubao.link）。
#
# 为什么需要它：CI 只负责保持仓库里的快照最新，豆包线上页面不随仓库自动更新。
# 这个脚本把「门禁 → 发布 → 轮询到 finished」串成一条命令，避免手抖发错版本。
#
# 用法：
#   ./scripts/publish_online.sh            # 校验通过后发布两页
#   ./scripts/publish_online.sh --dry-run  # 只跑门禁，不发
#
# 前提：本机已登录 lark-cli（发布身份 user），且改动已提交——脚本会拒绝发布
# 带未提交改动的成品页，免得线上和图上的提交对不上。
set -euo pipefail

cd "$(dirname "$0")/.."

MAP_FILE="全球天文地图.html"
DASH_FILE="天文事件监控台.html"
MAP_APP_ID="${MAP_APP_ID:-app_17m3m6ypq0k}"
DASH_APP_ID="${DASH_APP_ID:-app_17m3k7v1eym}"

echo "== 1/4 门禁：结构校验 + 食带宽度回归"
python3 scripts/validate.py
python3 scripts/check_calibration.py

echo "== 2/4 检查工作区干净（只允许未跟踪的调试图）"
if ! git diff --quiet -- "$MAP_FILE" "$DASH_FILE"; then
  echo "!! 两页有未提交改动，先 git commit 再发布，避免线上与提交不一致" >&2
  exit 1
fi
echo "   快照 generated_at = $(python3 -c 'import json;print(json.load(open("astro_monitor/data/astro_data.json"))["generated_at"])')"

if [ "${1:-}" = "--dry-run" ]; then
  echo "== --dry-run：跳过发布"
  exit 0
fi

poll() {  # $1=app_id  $2=release_id
  for _ in $(seq 1 40); do
    sleep 5
    status=$(lark-cli apps +release-get --app-id "$1" --release-id "$2" 2>/dev/null \
      | python3 -c 'import sys,json;print(json.load(sys.stdin).get("data",{}).get("status",""))' 2>/dev/null || true)
    case "$status" in
      finished) echo "   $1 → finished"; return 0 ;;
      failed|error) echo "!! $1 发布失败（$2）" >&2; return 1 ;;
    esac
  done
  echo "!! $1 轮询超时（$2），用 +release-get 再查一次，别急着重发" >&2
  return 1
}

deploy() {  # $1=file  $2=app_id
  echo "== 发布 $1 → $2"
  out=$(lark-cli apps +deploy --file-path "./$1" --app-id "$2" 2>/dev/null)
  ok=$(printf '%s' "$out" | python3 -c 'import sys,json;print(json.load(sys.stdin).get("ok"))')
  if [ "$ok" != "True" ]; then
    printf '%s\n' "$out" | head -c 800 >&2
    echo "!! $1 发布请求被拒" >&2
    return 1
  fi
  rid=$(printf '%s' "$out" | python3 -c 'import sys,json;d=json.load(sys.stdin)["data"];print(d.get("release_id",""))')
  url=$(printf '%s' "$out" | python3 -c 'import sys,json;d=json.load(sys.stdin)["data"];print(d.get("online_url",""))')
  if [ -n "$url" ]; then echo "   同步完成：$url"; return 0; fi
  echo "   release_id=$rid，轮询中"
  poll "$2" "$rid"
}

echo "== 3/4 发布地图页"
deploy "$MAP_FILE" "$MAP_APP_ID"
echo "== 4/4 发布仪表盘"
deploy "$DASH_FILE" "$DASH_APP_ID"

echo "全部完成：两页线上版本已等于当前提交 $(git rev-parse --short HEAD)"
