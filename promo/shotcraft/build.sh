#!/usr/bin/env bash
# 重新出片：./build.sh [still <frame>]
# 依赖：Node 18+、本机 Edge（沙箱内无法 spawn 下载版 headless shell）
set -euo pipefail
cd "$(dirname "$0")"

export TEMP="$(pwd)/.tmp"      # 关键：Remotion 音频混流会写系统临时目录，沙箱下会被拒
export TMP="$TEMP"
mkdir -p .tmp out/qa

if [ "${1:-}" = "still" ]; then
  npx remotion still src/index.ts DankoPromo "out/qa/frame-${2:-0}.png" --frame="${2:-0}"
else
  npx remotion render src/index.ts DankoPromo out/promo.mp4 --codec=h264 --crf=18
fi
