#!/usr/bin/env bash
# 蛋壳中转站 · workerbuddy2api —— Linux 一键部署（root / sudo）
set -euo pipefail

APP_DIR="${WB_APP_DIR:-/opt/workerbuddy2api}"
PORT="${WB_PORT:-8000}"
HOUR="${WB_CHECKIN_HOUR:-8}"
MINUTE="${WB_CHECKIN_MINUTE:-10}"
ENV_FILE="/etc/workerbuddy2api.env"
SERVICE="/etc/systemd/system/wb2api.service"

echo "==> 1/6 准备目录 $APP_DIR"
mkdir -p "$APP_DIR" "$APP_DIR/data"

if [ ! -f "$APP_DIR/workerbuddy2api.py" ]; then
  echo "!! 没找到 $APP_DIR/workerbuddy2api.py"
  echo "   先把项目文件同步到 $APP_DIR（例如：rsync -a ./ $APP_DIR/），再运行本脚本。"
  exit 1
fi

echo "==> 2/6 安装 Python 与依赖"
if ! command -v python3 >/dev/null 2>&1; then
  apt-get update -y && apt-get install -y python3 python3-pip python3-venv
fi
if [ ! -d "$APP_DIR/venv" ]; then
  python3 -m venv "$APP_DIR/venv"
fi
"$APP_DIR/venv/bin/pip" install --upgrade pip >/dev/null 2>&1 || true
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt" \
  || "$APP_DIR/venv/bin/pip" install fastapi uvicorn requests cryptography

echo "==> 3/6 写入环境变量 $ENV_FILE"
if [ ! -f "$ENV_FILE" ]; then
  ENC_KEY="$("$APP_DIR/venv/bin/python" - <<'PY'
try:
    from cryptography.fernet import Fernet
    print(Fernet.generate_key().decode())
except Exception:
    print("")
PY
)"
  ADMIN_PW="${WB_ADMIN_PASSWORD:-$("$APP_DIR/venv/bin/python" -c 'import secrets;print(secrets.token_urlsafe(9))')}"
  [ -n "$ADMIN_PW" ] || ADMIN_PW="$("$APP_DIR/venv/bin/python" -c 'import secrets;print(secrets.token_urlsafe(9))')"
  # 管理员邮箱：环境变量优先，否则用 site 名 + @example.com（部署者应改成自己的）
  ADMIN_MAIL="${WB_ADMIN_EMAIL:-admin@example.com}"
  cat > "$ENV_FILE" <<EOF
# workerbuddy2api 环境变量（chmod 600，含密钥，别提交到仓库）
WB_HOST=0.0.0.0
WB_PORT=$PORT
WB_CHECKIN_HOUR=$HOUR
WB_CHECKIN_MINUTE=$MINUTE
WB_DB_PATH=$APP_DIR/data/wb.db
WB_ADMIN_EMAIL=$ADMIN_MAIL
WB_ADMIN_PASSWORD=$ADMIN_PW
WB_ENCRYPT_KEY=$ENC_KEY
EOF
  chmod 600 "$ENV_FILE"
  echo "    管理员账号：$ADMIN_MAIL"
  echo "    管理员初始密码：$ADMIN_PW"
  echo "    （只显示这一次；登录后请立刻修改，或改 $ENV_FILE 后重启）"
  echo "    ⚠️ 部署到公网前请把 WB_ADMIN_EMAIL 改成你自己的邮箱"
else
  echo "    $ENV_FILE 已存在，保留原配置"
fi

echo "==> 4/6 写入 systemd 服务"
cat > "$SERVICE" <<EOF
[Unit]
Description=danko relay - workerbuddy2api
After=network.target

[Service]
Type=simple
WorkingDirectory=$APP_DIR
EnvironmentFile=$ENV_FILE
ExecStart=$APP_DIR/venv/bin/python $APP_DIR/workerbuddy2api.py
Restart=always
RestartSec=5
# 单进程：内置调度器，多 worker 会重复签到
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

echo "==> 5/6 启动服务"
systemctl daemon-reload
systemctl enable wb2api >/dev/null 2>&1 || true
systemctl restart wb2api

echo "==> 6/6 防火墙"
if command -v ufw >/dev/null 2>&1; then ufw allow "${PORT}/tcp" >/dev/null 2>&1 || true; fi
if command -v firewall-cmd >/dev/null 2>&1; then firewall-cmd --permanent --add-port="${PORT}/tcp" >/dev/null 2>&1 || true; firewall-cmd --reload >/dev/null 2>&1 || true; fi

sleep 2
echo "==================================================="
systemctl status wb2api --no-pager | head -12 || true
echo "==================================================="
echo "部署完成：http://<服务器IP>:$PORT/   健康检查 /health"
echo "生产环境请用 Nginx/Caddy 反代并启用 HTTPS。"
echo "管理员账号：$(grep '^WB_ADMIN_EMAIL=' "$ENV_FILE" | cut -d= -f2)"
echo "改配置：编辑 $ENV_FILE 后 systemctl restart wb2api"
