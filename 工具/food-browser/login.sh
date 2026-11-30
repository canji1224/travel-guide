#!/usr/bin/env bash
# 打开带持久化配置目录的可见 Edge 窗口，供人类扫码/短信登录大众点评（美团同源）与抖音。
# 登录态仅保存在 工具/food-browser/.profile/（已 .gitignore，永不提交）。
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
PORT="${FOOD_BROWSER_PORT:-18061}"
EDGE="/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"

if [ ! -x "$EDGE" ]; then
  echo "未找到 Microsoft Edge：$EDGE" >&2
  exit 1
fi

# 若此前有 headless 进程占用同一 profile，先平滑结束，再拉起可见窗口
pkill -f "user-data-dir=$DIR/.profile" 2>/dev/null || true
sleep 1

mkdir -p "$DIR/.profile"
nohup "$EDGE" \
  --remote-debugging-port="$PORT" \
  --user-data-dir="$DIR/.profile" \
  --no-first-run \
  --no-default-browser-check \
  --disable-blink-features=AutomationControlled \
  --window-size=1280,900 \
  "https://www.dianping.com/" \
  "https://www.douyin.com/" \
  >"$DIR/browser.log" 2>&1 &

echo "已打开 Edge 登录窗口（CDP 端口 ${PORT}）："
echo "  1. 标签页 1：大众点评（美团同源评分与团购，支持美团/大众点评 App 扫码或手机号登录）"
echo "  2. 标签页 2：抖音（支持抖音 App 扫码或手机号登录）"
echo "登录完成后保持窗口打开（或直接运行 food_pick.py），登录态会自动保存在 工具/food-browser/.profile/。"
