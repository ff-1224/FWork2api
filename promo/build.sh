#!/usr/bin/env bash
# 重新生成宣传片（27s / 1920x1080 / 30fps）
#   1) promo.html 6 张数据页 → Edge 截图 → 缓推镜片段
#   2) 真实站点 4 个页面 → puppeteer 整页截图 → ui.html 逐帧渲染「滚动 + 光标 + 点击」动画
#   3) ffmpeg 黑场转场拼接
#
# 依赖：Microsoft Edge + `npm install ffmpeg-static puppeteer-core`
# 用法：bash promo/build.sh
set -euo pipefail
cd "$(dirname "$0")"

EDGE="/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
FF="./node_modules/ffmpeg-static/ffmpeg.exe"
TMP="/c/Users/Administrator/AppData/Local/Temp/danko-frames"
OUT="build"

mkdir -p "$TMP" "$OUT"
cp promo.html "$TMP/danko.html"

echo "==> 1/4 渲染 6 张数据页"
for i in 1 2 3 4 5 6; do
  "$EDGE" --headless=new --disable-gpu --hide-scrollbars --window-size=1920,1080 \
    --screenshot="C:\\Users\\Administrator\\AppData\\Local\\Temp\\danko-frames\\s$i.png" \
    "file:///C:/Users/Administrator/AppData/Local/Temp/danko.html?s=$i" >/dev/null 2>&1
  "$FF" -y -loop 1 -framerate 30 -t 3.4 -i "$TMP/s$i.png" \
    -vf "scale=2112:1188,zoompan=z='min(zoom+0.00045,1.10)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1920x1080:fps=30,format=yuv420p" \
    -c:v libx264 -preset veryfast -crf 20 "$OUT/c$i.mp4" >/dev/null 2>&1
done

echo "==> 2/4 抓真实站点截图（登录 090130）"
node capture_ui.js

echo "==> 3/4 逐帧渲染 UI 动画（30fps × 3.2s × 4 场景）"
node render_ui.js
for s in dash models work gifts; do
  "$FF" -y -framerate 30 -i "$OUT/ui_frames/${s}_%04d.png" \
    -c:v libx264 -preset veryfast -crf 19 -pix_fmt yuv420p "$OUT/ui_$s.mp4" >/dev/null 2>&1
done

echo "==> 4/4 拼接成片"
"$FF" -y -i "$OUT/c1.mp4" -i "$OUT/ui_dash.mp4" -i "$OUT/ui_models.mp4" \
  -i "$OUT/ui_work.mp4" -i "$OUT/ui_gifts.mp4" -i "$OUT/c3.mp4" \
  -i "$OUT/c4.mp4" -i "$OUT/c5.mp4" -i "$OUT/c6.mp4" \
  -filter_complex "\
[0:v][1:v]xfade=transition=fadeblack:duration=0.35:offset=3.05[v1];\
[v1][2:v]xfade=transition=fadeblack:duration=0.35:offset=5.90[v2];\
[v2][3:v]xfade=transition=fadeblack:duration=0.35:offset=8.75[v3];\
[v3][4:v]xfade=transition=fadeblack:duration=0.35:offset=11.60[v4];\
[v4][5:v]xfade=transition=fadeblack:duration=0.35:offset=14.45[v5];\
[v5][6:v]xfade=transition=fadeblack:duration=0.35:offset=17.50[v6];\
[v6][7:v]xfade=transition=fadeblack:duration=0.35:offset=20.55[v7];\
[v7][8:v]xfade=transition=fadeblack:duration=0.35:offset=23.60,\
fade=t=out:st=26.35:d=0.55[v]" \
  -map "[v]" -c:v libx264 -crf 19 -preset medium -pix_fmt yuv420p -r 30 \
  -movflags +faststart danko-relay-promo.mp4

echo "完成：$(pwd)/danko-relay-promo.mp4"
