#!/usr/bin/env bash
# 本地 → 服务器 源码同步（蛋壳中转站 / workerbuddy2api）
#
# 用法（在项目根目录或任意位置执行）：
#   WB_KEY="$HOME/Downloads/LightsailDefaultKey-ap-southeast-2.pem" bash deploy/sync.sh
#
# 可选环境变量：
#   WB_SERVER     服务器 IP        必填，例如 WB_SERVER=1.2.3.4
#   WB_SSH_USER   SSH 用户         默认 admin
#   WB_APP_DIR    远端部署目录     默认 /opt/workerbuddy2api
#   WB_SERVICE    systemd 服务名   默认 wb2api
#
# 只同步源码与前端资源；远端 data/（数据库）绝不覆盖，重启前自动备份一份。
set -euo pipefail

SERVER="${WB_SERVER:?请设置 WB_SERVER 为你的服务器 IP，例如 WB_SERVER=1.2.3.4}"
SUSER="${WB_SSH_USER:-admin}"
APP_DIR="${WB_APP_DIR:-/opt/workerbuddy2api}"
SERVICE="${WB_SERVICE:-wb2api}"
KEY="${WB_KEY:?请先设置 WB_KEY=私钥路径，例如 WB_KEY=~/Downloads/LightsailDefaultKey-ap-southeast-2.pem}"

cd "$(dirname "$0")/.."
SSH=(ssh -i "$KEY" -o StrictHostKeyChecking=no "$SUSER@$SERVER")
SCP=(scp -i "$KEY" -o StrictHostKeyChecking=no)

FILES=(workerbuddy2api.py portal.py catalog.py codebuddy_direct_api.py requirements.txt)
DIRS=(web docs)
for f in "${FILES[@]}" "${DIRS[@]}"; do
  [ -e "$f" ] || { echo "!! 缺少 $f"; exit 1; }
done

echo "==> 1/4 上传源码"
"${SSH[@]}" 'rm -rf /tmp/wb-sync && mkdir -p /tmp/wb-sync'
"${SCP[@]}" "${FILES[@]}" README.md "$SUSER@$SERVER:/tmp/wb-sync/"
for d in "${DIRS[@]}"; do
  "${SSH[@]}" "mkdir -p /tmp/wb-sync/$d"
  "${SCP[@]}" -r "$d/." "$SUSER@$SERVER:/tmp/wb-sync/$d/"
done

echo "==> 2/4 备份远端数据库"
"${SSH[@]}" "sudo -n sh -c 'cp $APP_DIR/data/wb.db $APP_DIR/data/backup-\$(date +%Y%m%d-%H%M).db && ls -1t $APP_DIR/data/backup-*.db | head -1'"

echo "==> 3/4 覆盖文件并重启 $SERVICE"
"${SSH[@]}" "sudo -n cp -a /tmp/wb-sync/. $APP_DIR/ && sudo -n chown -R root:root $APP_DIR/*.py $APP_DIR/web $APP_DIR/docs && sudo -n rm -rf $APP_DIR/__pycache__ /tmp/wb-sync && sudo -n systemctl restart $SERVICE"

echo "==> 4/4 健康检查"
sleep 3
"${SSH[@]}" "systemctl is-active $SERVICE; curl -s -o /dev/null -w 'local:%{http_code}\n' http://127.0.0.1/; curl -s -o /dev/null -w 'api:%{http_code}\n' http://127.0.0.1:8000/api/site; sha1sum $APP_DIR/workerbuddy2api.py $APP_DIR/web/assets/app.js"
echo "本地校验：$(sha1sum workerbuddy2api.py web/assets/app.js | awk '{print $1}' | tr '\n' ' ')"
