# WorkBuddy 中转站 · workerbuddy2api

> 把 WorkBuddy 账号池、本地部署大模型和一堆平台新人礼包，缝成一个 OpenAI 兼容的中转站。

一个**自托管**的 API 中转站：注册登录、密钥管理、分组计费、模型广场、调用日志、管理后台、用户自助绑定 WorkBuddy 账号、自动签到领积分，全部内置。

**开源版不包含任何账号凭据** —— 仓库里没有你的 WorkBuddy 账号、token、手机号，
也没有任何用户的邮箱、密钥、余额数据。每个人部署完都要**自己绑定自己的账号**。

![仪表盘](docs/dashboard.jpg)

<table>
<tr>
<td><img src="docs/models.jpg" alt="模型广场"></td>
<td><img src="docs/gifts.jpg" alt="新人礼包"></td>
</tr>
<tr>
<td><img src="docs/work.jpg" alt="Work 模式"></td>
<td><img src="docs/admin.jpg" alt="管理后台"></td>
</tr>
</table>

---

## 目录

- [1. 有什么](#1-有什么)
- [2. 快速开始](#2-快速开始)
- [3. 自行绑定 WorkBuddy 账号](#3-自行绑定-workbuddy-账号)
- [4. 部署本地大模型](#4-部署本地大模型)
- [5. 分组系统](#5-分组系统)
- [6. 自定义模型与别名](#6-自定义模型与别名)
- [7. 配置项](#7-配置项)
- [8. API 一览](#8-api-一览)
- [9. 项目结构](#9-项目结构)
- [10. 安全须知](#10-安全须知)
- [11. 常见问题](#11-常见问题)
- [12. License](#12-license)

---

## 1. 有什么

**门户（普通用户）**

- 邮箱注册 / 登录（默认任意邮箱，可在后台限制域名），注册送积分，自动发一把默认密钥
- 仪表盘：余额、今日消费、今日 Token、14 天消费曲线、模型用量、最近调用、余额明细
- 模型广场：倍率、上下文、标签、一键复制模型 ID、接入示例、**按分组筛选**
- API 密钥：每把密钥绑一个分组，随时在页面上切换分组，**立即生效不用换 key**
- 使用日志：按日期 / 模型 / 状态 / 分组筛选，支持 **CSV 导出**做对账
- 渠道状态：模型倍率、首字速度、平均耗时、成功率（账号池规模仅管理员可见）
- 新人礼包：多张平台礼包卡，领取盖章、进度环、领取记录
- 充值：多档套餐、兑换码即时到账、订单与余额流水
- 邀请：邀请注册返积分，被邀请人充值再返比例，同 IP 防刷
- 设置：改密码、自定义昵称头像、深浅色、Work 模式开关、API 文档、常见问题

**Work 模式（自行绑定账号）**

- 短信验证码登录绑定，或直接粘贴桌面端 AT / RT，也支持批量导入
- 每个号独立开关「自动领取」
- 一键领取 / 单号领取 / 刷新积分，结果逐号返回并留运行记录
- 每天北京时间 **08:10** 自动跑：续期 → 签到 → 连登 / 旅行 / 补偿 → 成长任务 → 回读积分
- 账号归你所有：只有你自己绑定的号，只有你能调

**中转**

- `GET /v1/models`、`POST /v1/chat/completions`（支持**真流式**）
- `GET /work/v1/models`、`POST /work/v1/chat/completions`（旧地址，保留兼容）
- 按「模型倍率 × 分组倍率 × Token / 1000」扣费，失败不计费，余额不足 402
- 账号池轮询、额度耗尽冷却、401/403 红色封禁、429/402 黄色额度、熔断
- **真流式**：上游 SSE 逐块转发，首字立刻到达，不是收完再一次性吐
- 账号故障转移：首字前失败自动换号，首字后失败如实报错（不重复内容）
- 支持 `tools` / `tool_calls` / `reasoning_content` / `max_completion_tokens`

**管理后台**

- 用户、密钥、订单、兑换码、模型、分组、提示词模板、礼包、渠道、公告、设置
- **分组完全自定义**：任意增删，每个分组可配倍率、限速、并发、计费来源、可见范围
- **每个分组独立系统提示词**，可在后台预览注入后的完整消息
- **模型完全自定义**：任意新增模型、指定上游 id、设倍率、归属分组
- **模型别名**：让用户用习惯写法调用（`gpt-4o` → 你的模型）
- **用量统计看板**：趋势、模型维度、分组维度、成功率、延迟
- **模型健康度**：每个模型的成功率、平均耗时、首字延迟
- **密钥级模型白名单**：限定某把密钥只能用指定模型
- **用户级限流**：每分钟请求上限 + 每日积分配额

**本地部署模型**

- 内置 `MiniCPM5-2B`（约 13 tok/s）与 `Qwen3.5-4B`（约 6 tok/s）两档，CPU 就能跑
- 走 llama.cpp 的 OpenAI 兼容接口，绑定到「本地部署分组」
- 可在后台新增本地模型，直接填 `http://127.0.0.1:8080` 这类地址指向任意实例

---

## 2. 快速开始

### 方式一：一键部署（Linux，推荐）

```bash
git clone https://github.com/<你的用户名>/workerbuddy2api.git
cd workerbuddy2api

# 1) 传源码到服务器
rsync -a --exclude data/ --exclude .git/ ./ root@你的服务器:/opt/workerbuddy2api/

# 2) 安装依赖 + 建 systemd 服务 + 写环境变量
sudo bash deploy/deploy.sh
```

部署脚本会：装 Python 依赖 → 创建 venv → 生成 `/etc/workerbuddy2api.env` →
注册 `wb2api.service` → 开机自启。

### 方式二：本地跑（Windows / macOS / Linux）

```bash
git clone https://github.com/<你的用户名>/workerbuddy2api.git
cd workerbuddy2api
pip install -r requirements.txt

# 复制配置示例并按需修改
cp .env.example .env      # Windows: copy .env.example .env

python workerbuddy2api.py
```

打开 <http://127.0.0.1:8000> 即可。

Windows 也可以直接双击 `start.bat`。

### 管理员账号

首次启动时会**自动生成一个随机管理员密码并打印在日志里**：

```
首次启动：已为管理员 admin@example.com 生成随机密码 → xK3mP9qL2nRt
（请立刻登录后修改，或设置环境变量 WB_ADMIN_PASSWORD）
```

想自己指定，在 `.env` 里设：

```bash
WB_ADMIN_EMAIL=you@example.com
WB_ADMIN_PASSWORD=你的强密码
```

> ⚠️ **不要用默认密码部署到公网**，务必改掉管理员邮箱和密码。

---

## 3. 自行绑定 WorkBuddy 账号

**仓库不含任何账号**，这是刻意的：账号凭据属于使用者个人，不该进公共仓库。

绑定流程（三选一）：

### 方式 A：短信验证码登录（最省事）

1. 后台登录 → 左侧「Work 模式」
2. 点「绑定账号」→ 输入手机号 → 收验证码 → 提交
3. 绑定成功后，账号出现在列表里，可单独开关「自动领取」

### 方式 B：粘贴 AT / RT（桌面端已有登录态）

1. 桌面端 WorkBuddy 登录后，从本地凭据里取出 `access_token` / `refresh_token`
2. 后台「Work 模式」→ 「粘贴 AT/RT」→ 填进去 → 保存

### 方式 C：批量导入

后台支持一次导入多个账号（JSON / 逐行 AT/RT 两种格式）。

### 绑定之后

- 账号在你自己的服务器上，token 用 `WB_ENCRYPT_KEY` 加密后存进 SQLite
- 「Work 分组」的密钥会**优先用调用者自己绑定的账号**，额度从那个号出，不扣站内余额
- 别人（普通用户）看不到你的账号，也调不动你的额度

### 关于额度与风控

- 每个 WorkBuddy 账号有每日免费额度，用完等次日重置
- 平台风控策略由上游决定，**封号风险自负**，建议只用小号
- 请遵守 WorkBuddy 的服务条款，不要用于商业分发

---

## 4. 部署本地大模型

不接账号池也能跑 —— 本地模型跑在你自己机器的 CPU 上，不消耗任何上游额度。

项目内置两个模型档位（llama.cpp）：

| 模型 | 参数量 | 4 核 CPU 实测 | 上下文 | 说明 |
|---|---|---|---|---|
| `minicpm5-2b` | 2.5B | ~13 tok/s | 16K | 面壁智能，最快的一档 |
| `qwen3.5-4b` | 4.3B | ~6 tok/s | 8K | 通义千问，质量更好 |

### 装 llama.cpp

```bash
git clone https://github.com/ggml-org/llama.cpp
cd llama.cpp && cmake -B build && cmake --build build -j
```

### 下载模型并起服务

```bash
# 以 MiniCPM5-2B 为例（GGUF 格式）
./build/bin/llama-server -m ./MiniCPM5-2B-Q4_K_M.gguf \
  --host 127.0.0.1 --port 8080 -c 16384 -t 4 \
  --jinja --alias minicpm5-2b \
  --chat-template-kwargs '{"enable_thinking":false}'
```

### 接入站点

后台「模型」页 → 编辑 `minicpm5-2b` → 确认本地端点填的是 `local-minicpm`；
或直接用环境变量覆盖地址：

```bash
WB_LOCAL_MINICPM=http://127.0.0.1:8080
WB_LOCAL_QWEN=http://127.0.0.1:8081
```

### 新增自己的本地模型

后台「模型」页 → 新建模型 → 类型选「本地模型」→ 本地端点填 `http://127.0.0.1:9000` 即可。

> 建议给本地模型单独建一个分组（类型 = 本地模型），设置 rpm 和并发上限，
> 免得把 4 核 CPU 打满影响站上其他服务。

---

## 5. 分组系统

分组是这套系统的核心抽象：**密钥绑分组 → 分组决定走哪条上游、怎么限流、怎么计费、带什么提示词**。

分组数量不限，后台随时增删。内置四个：

| 分组 | 类型 | 计费 | 说明 |
|---|---|---|---|
| 国模分组1 | 账号池 | 站内积分 | 消耗站主公共号池额度 |
| Work分组2 | 账号池 | 绑定账号积分 | 优先用调用者自己的号，1:1 不加价 |
| 本地部署分组1 | 本地模型 | 站内积分 | 限速 30 次/分、并发 2 |
| 本地部署分组2（无限制） | 本地模型 | 站内积分 | 不限速不限并发 |

### 每个分组可配

- **名称**、**倍率**（实际扣费 = 模型倍率 × 分组倍率）
- **类型**：`pool`（账号池）/ `local`（本机模型）—— 决定走哪条上游
- **限速 rpm**、**并发上限**、**计费来源**（站内积分 / 绑定账号积分）
- **可见范围**：全部用户 / 仅管理员
- **系统提示词**：只对该分组的调用生效

### 分组提示词怎么生效

后台「分组」页点「提示词」按钮，能直接看到注入后的完整消息序列：

```
最终有 2 条 system 消息，顺序：分组提示词 → 站主提示词 → 客户端自带
```

优先级：**分组提示词 → 站主提示词（后台设置页的全局提示词）→ 客户端自带的 system**。

> 本地模型走 llama.cpp，其 Jinja 模板要求 system 必须且只能在最开头，
> 多条 system 会被自动合并成一条（否则 Qwen 系列直接报 500）。

---

## 6. 自定义模型与别名

### 新增模型

后台「模型」页 → 新建模型：

- **模型 ID**：客户端调用时用的名字
- **上游候选**：逗号分隔，第一个是首选；账号池模型填上游真实 id
- **倍率**：积分 / 千 Token
- **归属分组**：勾选后这些分组才能调它

模型元数据存在数据库里，新增的模型和内置模型完全平等对待。

### 模型别名

后台「模型」页 → 别名 → 加一条 `gpt-4o → 你的模型 id`。

解析顺序：

1. 站内模型 id 原样（支持自定义模型）
2. 后台配置的别名
3. 上游习惯写法（如 `deepseek-v4.1-flash`）
4. 兜底到当前分组里最便宜的模型

---

## 7. 配置项

所有配置走环境变量，`.env.example` 是完整清单：

```bash
# ── 服务 ──────────────────────────────────────────
WB_HOST=0.0.0.0
WB_PORT=8000
WB_DB_PATH=./data/wb.db

# ── 管理员（首次启动必填，否则随机生成密码）─────────
WB_ADMIN_EMAIL=you@example.com
WB_ADMIN_PASSWORD=change-me-please

# ── 站点 ──────────────────────────────────────────
WB_SITE_NAME=我的中转站
WB_SITE_SLOGAN=把账号池缝成 OpenAI 兼容接口

# ── 安全（务必设置）──────────────────────────────
# Fernet 密钥（base64 44 字符），用于加密数据库里的账号 token
# 生成：python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"
WB_ENCRYPT_KEY=

# ── 账号池 ────────────────────────────────────────
WB_POOL_MAX_TRIES=6
WB_POOL_COOLDOWN_MIN=30
WB_PROBE_MODEL=hy4-flash

# ── 自动签到 ──────────────────────────────────────
WB_CHECKIN_HOUR=8
WB_CHECKIN_MINUTE=10
WB_WORK_AUTOPILOT=1

# ── 本地模型端点 ──────────────────────────────────
WB_LOCAL_MINICPM=http://127.0.0.1:8080
WB_LOCAL_QWEN=http://127.0.0.1:8081
```

### 其他可以在后台改的（不需要重启）

站名、标语、公告、注册开关、注册送多少积分、邀请返佣比例、充值比例
（1 元 = 多少积分）、邮箱域名限制、SMTP 邮件配置、全局系统提示词。

---

## 8. API 一览

### OpenAI 兼容

```
GET  /v1/models
POST /v1/chat/completions        # 支持 stream / tools / max_completion_tokens
GET  /work/v1/models              # 旧地址，兼容保留
POST /work/v1/chat/completions    # 旧地址，兼容保留
```

### 用户端

```
POST /api/auth/register      GET /api/auth/me        POST /api/auth/login
GET  /api/user/keys          POST /api/user/keys     POST /api/user/keys/{id}/mode
GET  /api/user/logs          GET /api/user/logs.csv
GET  /api/user/dashboard     GET /api/user/ledger    GET /api/user/invite
GET  /api/models             GET /api/prices          GET /api/groups
```

### 管理端

```
POST   /api/admin/groups                    DELETE /api/admin/groups/{code}
GET    /api/admin/groups/{code}/models      POST   /api/admin/groups/{code}/models
POST   /api/admin/groups/{code}/prompt-preview
POST   /api/admin/models                    DELETE /api/admin/models/{mid}
GET    /api/admin/aliases                   POST   /api/admin/aliases
GET    /api/admin/stats?days=7              GET    /api/admin/model-health
GET    /api/admin/prompts                   POST   /api/admin/prompts
GET    /api/admin/keys/{id}/models          POST   /api/admin/keys/{id}/models
GET    /api/admin/users/{id}/limit          POST   /api/admin/users/{id}/limit
```

---

## 9. 项目结构

```
workerbuddy2api/
├── workerbuddy2api.py       # 主服务：/v1 中转、账号池、流式、渠道状态
├── portal.py                # 门户层：用户/密钥/计费/分组/模型/后台 API
├── catalog.py               # 静态目录：站点信息、模型、礼包、套餐
├── codebuddy_direct_api.py  # 上游客户端：账号池调用与 SSE 解析
├── requirements.txt
├── .env.example             # 配置示例
├── deploy/
│   ├── deploy.sh            # Linux 一键部署（systemd）
│   └── sync.sh              # 本地 → 服务器增量同步
├── web/                     # 前端（原生 JS，无构建步骤）
│   ├── index.html
│   └── assets/{app.js,app.css}
├── docs/                    # 截图
├── promo/                   # 宣传片工程（Remotion）
└── data/                    # 运行时数据（已 gitignore，不进仓库）
```

技术栈：Python 3.10+ / FastAPI / SQLite / 原生 JS 前端。
**前端零构建**，clone 下来直接跑。

---

## 10. 安全须知

请务必读完再部署到公网。

**必须做的**

- [ ] 改掉管理员邮箱和密码（`WB_ADMIN_EMAIL` / `WB_ADMIN_PASSWORD`）
- [ ] 设置 `WB_ENCRYPT_KEY`（生成命令见上文），否则账号 token 在数据库里是明文
- [ ] 给站点配 HTTPS（nginx / Caddy 反代 + Let's Encrypt）
- [ ] 数据库文件权限收紧（`chmod 600 data/wb.db`）
- [ ] `.env` 文件不要提交到 git（已在 `.gitignore` 里）

**这个项目不做的事**

- 不提供任何账号凭据，也不收集你的 token —— 账号始终在你自己服务器上
- 不共享、不上传、不代理你绑定的账号给第三方
- 用户之间互相看不到对方的账号和密钥
- 管理员能看全站账号（这是站主的权利），但看不到用户的密码（只存哈希）

**风险提示**

- 上游风控、额度变化、封号由 WorkBuddy 平台决定，**封号风险自负**
- 请遵守上游服务条款，本项目仅供学习与自建自用
- 本项目不提供商业 SLA

---

## 11. 常见问题

**Q：调用返回 503「账号池暂无可用账号」**
A：号池没绑账号，或绑定的账号额度已用尽 / 被封禁。后台「Work 模式」看账号状态。

**Q：调用返回 402「余额不足」**
A：你站内积分是 0。充值或去「新人礼包」页领积分。本地模型分组同样要扣站内积分。

**Q：本地模型返回 500，提示 `System message must be at the beginning`**
A：老版本没做 system 合并，升级到最新代码即可。最新版本会把多条 system 自动合并。

**Q：密钥换了分组不生效**
A：分组切换立即生效，不需要换 key。若仍不生效，检查该分组是否勾选了这个模型。

**Q：流式还是一次性吐字**
A：需要 `stream: true`。号池走真流式（上游 SSE 逐块转发）；上游本身只支持流式，
非流式请求会被上游拒（11101），所以本站的 `stream:false` 路径同样用流式取数再聚合。

**Q：怎么加自己的模型？**
A：后台「模型」页 → 新建模型，填上游真实 id 和归属分组。如果上游不认这个 id，
先在「渠道」页看看上游真实模型列表。

**Q：怎么让某把密钥只能用某几个模型？**
A：后台「密钥」页 → 该密钥的「模型」按钮，勾选允许的模型。

---

## 12. License

MIT License — 见 [LICENSE](LICENSE)。

代码可自由使用、修改、商用、私有部署。**但请自行承担使用上游服务带来的账号风险。**

---

如果这个项目对你有用，给个 Star ⭐️ 会很鼓励我继续维护。

遇到问题欢迎开 Issue；想自己改的话，PR 也很欢迎。
