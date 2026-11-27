#!/usr/bin/env bash
# ============================================================
#  一键推送到 GitHub
#
#  用法：
#    export GITHUB_USER=你的用户名
#    export GITHUB_TOKEN=ghp_xxxx     # 需要 repo 权限
#    export GITHUB_REPO=workerbuddy2api   # 仓库名（不存在会自动创建）
#    bash deploy/push_github.sh
#
#  凭据只在本次执行中使用，不会写进仓库、不会被 git 记录。
# ============================================================
set -euo pipefail

USER_NAME="${GITHUB_USER:?请设置 GITHUB_USER（你的 GitHub 用户名）}"
TOKEN="${GITHUB_TOKEN:?请设置 GITHUB_TOKEN（Personal Access Token，需 repo 权限）}"
REPO="${GITHUB_REPO:-workerbuddy2api}"
API="https://api.github.com"

echo "==> 检查 GitHub 凭据"
CODE=$(curl -s -o /tmp/gh_user.json -w "%{http_code}" \
  -H "Authorization: token $TOKEN" -H "Accept: application/vnd.github+json" \
  "$API/user")
if [ "$CODE" != "200" ]; then
  echo "!! 凭据无效（HTTP $CODE）"
  head -c 300 /tmp/gh_user.json; echo
  exit 1
fi
echo "    已登录：$(python3 -c "import json;print(json.load(open('/tmp/gh_user.json'))['login'])" 2>/dev/null || echo ok)"

echo "==> 检查仓库 $USER_NAME/$REPO"
CODE=$(curl -s -o /dev/null -w "%{http_code}" \
  -H "Authorization: token $TOKEN" -H "Accept: application/vnd.github+json" \
  "$API/repos/$USER_NAME/$REPO")
if [ "$CODE" != "200" ]; then
  echo "    仓库不存在，自动创建（公开）"
  CODE=$(curl -s -o /tmp/gh_new.json -w "%{http_code}" -X POST \
    -H "Authorization: token $TOKEN" -H "Accept: application/vnd.github+json" \
    -d "{\"name\":\"$REPO\",\"description\":\"自托管的 OpenAI 兼容中转站：WorkBuddy 账号池 + 本地部署大模型\",\"private\":false,\"auto_init\":false}" \
    "$API/user/repos")
  if [ "$CODE" != "201" ]; then
    echo "!! 创建失败（HTTP $CODE）"; head -c 300 /tmp/gh_new.json; echo; exit 1
  fi
  echo "    已创建"
else
  echo "    仓库已存在"
fi

echo "==> 配置 remote"
git remote remove origin 2>/dev/null || true
git remote add origin "https://github.com/$USER_NAME/$REPO.git"
git branch -M main

echo "==> 推送"
# 用一次性 header 传凭据，不写进 .git/config
AUTH=$(printf 'x-access-token:%s' "$TOKEN" | base64 | tr -d '\n')
git -c http.https://github.com/.extraheader="Authorization: Basic $AUTH" \
    push -u origin main

echo
echo "==> 完成"
echo "    https://github.com/$USER_NAME/$REPO"
echo "    （凭据未写入仓库，可在 GitHub 设置里撤销这个 Token）"
