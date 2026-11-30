#!/usr/bin/env bash
# 启动本地餐饮取材浏览器服务（Edge CDP，默认端口 18061）。
# 若已启动则直接复用；若未登录，请运行 login.sh 扫码。
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
PORT="${FOOD_BROWSER_PORT:-18061}"

if curl -sf "http://127.0.0.1:$PORT/json/version" >/dev/null 2>&1; then
  echo "food-browser 已在运行（127.0.0.1:$PORT）"
  exit 0
fi

EDGE="/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
mkdir -p "$DIR/.profile"
nohup "$EDGE" \
  --remote-debugging-port="$PORT" \
  --user-data-dir="$DIR/.profile" \
  --no-first-run \
  --no-default-browser-check \
  --disable-blink-features=AutomationControlled \
  --window-size=1280,900 \
  about:blank \
  >"$DIR/browser.log" 2>&1 &

for _ in $(seq 1 20); do
  if curl -sf "http://127.0.0.1:$PORT/json/version" >/dev/null 2>&1; then
    echo "food-browser 启动成功（127.0.0.1:$PORT）"
    exit 0
  fi
  sleep 0.5
done

echo "food-browser 启动超时，请查看 $DIR/browser.log" >&2
exit 1
