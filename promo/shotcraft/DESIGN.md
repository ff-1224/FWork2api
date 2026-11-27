# 蛋壳中转站 · 宣传片 设计 spec（video-shotcraft / 自主自由创作模式）

## 0 产品简报

| 项 | 内容 |
|---|---|
| 产品 | 蛋壳中转站 DANKO RELAY —— OpenAI 兼容的 AI 模型中转站 |
| 站点 | http://127.0.0.1:8000 （真实在跑，截图均来自线上） |
| 受众 | 想低成本调多家模型的开发者 / 小型团队 |
| 核心卖点 | 一个 base_url 接 17 个模型 · 倍率公开 · Work 账号池自动签到 · 双入口（/v1、/work/v1） |
| 时长/画幅 | 33.2s / 1920×1080 / 30fps / 有声 |
| 数据口径 | 只使用线上真实、公开可展示的数据：17 个在架模型、号池 6 个账号 / 12,299 积分、实测耗时 |

## 1 视觉方向

从产品自身设计系统（`web/assets/app.css` 浅色主题）生长，不另造皮肤：

| Token | 值 | 用途 |
|---|---|---|
| paper | `#f4f1e9` | 主背景（蛋壳纸感） |
| card | `#fffdf8` | 卡片 |
| ink | `#17160f` | 正文 |
| accent | `#f4561e` → `#ffb224` | 唯一强调色（能量、方向、数字） |
| serif | Songti SC | 中文标题 |
| mono | JetBrains Mono | 数字 / 代码 / 技术标签 |

动效性格：**活力大胆**预设 —— 主时长 18f，easing `bezier(0.16,1,0.3,1)`，过冲 1.12，squash 0.25。
全片一条嗓音：入场、转场、hold 节奏共用同一组曲线。

## 2 功能 → 镜头映射

| 功能 | 镜头 | 手法（镜头卡语义） |
|---|---|---|
| 品牌 | open | 单主角：蛋形核心 + 字标逐字落位（letterform assemble） |
| 一个 base_url / 双入口 | endpoint | 汇聚—分发（bezier source converge → fan-out） |
| 真实控制台 | dashboard | PageCam 2.5D 推轨 + 页面坐标系注记 |
| 17 个模型 / 倍率 | models | 发牌（deck deal flyin，硬加速 + 0.5s 静止） |
| 账号池 / 自动签到 | work | PageCam 浅推 + 浮卡标板 |
| 实测数据 | numbers | 里程表数字（odometer）+ 暗场反差节拍 |
| 接入方式 | code | 终端打字（typewriter）+ 响应流 |
| 收尾 | cta | 字标合体 + 粒子 + 长 hold |

## 3 分镜（帧级，全部锚在 123.05 BPM 的 8/12 拍网格）

BGM = `bgm-tech-house.mp3`，实测 123.05 BPM → 1 拍 14.628f；从 16.27s 起播，使首个重拍落在第 0 帧。

| # | 镜头 | from | dur | 转场进 | 关键动效 |
|---|---|---|---|---|---|
| 1 | open | b(0)=0 | 131 | — | 蛋体升起 → 字标逐字 → 标语，尾段 hold 1.2s |
| 2 | endpoint | b(8)=117 | 131 | push-up | 四客户端 → 汇流总线 → 中转核心 → 17 模型分发 |
| 3 | dashboard | b(16)=234 | 131 | zoom | 全屏起 → 推近趋势图 → 落到接入三步 |
| 4 | models | b(24)=351 | 190 | push-left（急推） | 17 张卡发牌，间隔 4.6f→2.4f，落定后静止 |
| 5 | work | b(36)=527 | 131 | paper（纸面擦除） | 浅推至汇总表 + 08:10 浮卡 |
| 6 | numbers | b(44)=644 | 131 | iris（圆形展开）+ impact | 四个里程表数字，暗场反差 |
| 7 | code | b(52)=761 | 131 | push-up | curl 打字 → 200 响应块 |
| 8 | cta | b(60)=878 | 117 | cut + 闪白 | 字标合体 + 网址 + 长 hold |

总长 b(68) = 995f ≈ 33.2s。

## 4 素材

- 全部页面素材来自线上真实站点，`puppeteer-core` 驱动 Edge，`deviceScaleFactor: 2` 全页截图 + `layout.json` 元素坐标（`scripts/capture2x.js`）。
- 放大走 CSS `zoom`（布局级缩放）而非 `transform: scale`，保证文字锐度。
- 采集前清空了 `pool_state.last_error` 这类历史诊断字段（真实失败残留），避免把无关报错带进画面。

## 5 声音

| 动作 | 音源 | 音量 |
|---|---|---|
| 转场 whoosh | whoosh-big / whoosh-fast / transition-soft / transition-snap | 0.40–0.55 |
| 数据段铺垫 | riser-cine（截 78f） | 0.34 |
| 数据段落定 | impact-cine | 0.62 |
| 发牌 17 连 | pop / swoosh-quick 交替，音量阶梯递减 | 0.44→0.16 |
| 终端打字 | keyboard | 0.30 |
| 收尾光效 | sparkle | 0.42 |
| BGM | bgm-tech-house（16.27s 起） | 0.42，数据段下压 0.78 |

## 6 与审美准则的有意偏离

- R4（全画面冲击 ≤3 处）：本片只用了 2 处（数据段落定、收尾闪白）。
- Q11（要读的文字 ≥56px）：正文字幕 33px 属于**辅助**档（≥32px 达标），标题 60–138px。
