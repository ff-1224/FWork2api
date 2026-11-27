@echo off
chcp 65001 >nul
cd /d "%~dp0"
title workerbuddy2api · WorkBuddy 中转站

echo ============================================
echo   workerbuddy2api · WorkBuddy 中转站
echo   自建自用的 OpenAI 兼容中转站
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [x] 没找到 python，请先安装 Python 3.10+ 并勾选 Add to PATH
  pause
  exit /b 1
)

python -c "import fastapi, uvicorn, requests" >nul 2>nul
if errorlevel 1 (
  echo [*] 首次运行，安装依赖...
  python -m pip install -r requirements.txt
  if errorlevel 1 (
    echo [x] 依赖安装失败，请手动执行: python -m pip install -r requirements.txt
    pause
    exit /b 1
  )
)

if not exist data mkdir data

echo [*] 启动中，默认 http://127.0.0.1:8000
echo [*] 管理员账号：看下面的启动日志（首次启动会随机生成密码）
echo     或在 .env 里设置 WB_ADMIN_EMAIL / WB_ADMIN_PASSWORD
echo.
python workerbuddy2api.py
echo.
echo [x] 服务已退出，按任意键关闭
pause >nul
