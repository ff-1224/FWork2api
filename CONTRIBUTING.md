# 贡献指南

欢迎贡献！这个项目没有门槛，PR 都很欢迎。

## 快速开始

```bash
git clone https://github.com/<你的用户名>/workerbuddy2api.git
cd workerbuddy2api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python workerbuddy2api.py
```

改完直接跑起来看效果，数据在 `data/wb.db`（已 gitignore，删了会重新生成）。

## 代码风格

- Python：4 空格缩进，尽量不引入新依赖
- 前端：原生 JS，无构建步骤，改完刷新即可
- 中文注释为主，解释「为什么这么做」而不是「这行在做什么」
- 提交信息用中文或英文都可以，说清楚改了什么

## 提交 PR 前

1. 确认没有把 `data/`、`.env`、`*.db` 提交进来
2. 确认没有把任何真实的账号凭据、token、邮箱、手机号写进代码
3. 如果改了数据库表结构，在 `portal.py` 的 `_init_db` 里写迁移（用 `ALTER TABLE ... ADD COLUMN`
   包在 try 里，兼容老库）
4. 在 README 里更新对应的说明

## 想做的方向

这些都还缺人，欢迎认领：

- [ ] 接入更多上游渠道（当前只支持 WorkBuddy 账号池 + 本地 llama.cpp）
- [ ] 计费支持「按次收费」而不只是按 Token
- [ ] 管理后台的图表用真实图表库替换现在的 CSS 柱状图
- [ ] 用户端支持绑定自己的第三方 API Key（不走号池）
- [ ] Docker Compose 一键部署
- [ ] Prometheus metrics 端点
- [ ] 模型健康度看板加上熔断自动切换

## 不接受的 PR

- 硬编码任何真实凭据、token、服务器地址
- 引入重量级依赖（前端构建链尤其不要）
- 与上游服务条款冲突的功能（比如批量养号、绕过风控）
