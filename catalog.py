# -*- coding: utf-8 -*-
"""catalog.py — 站点目录：模型价目、新人礼包、充值套餐、文案

所有「产品向」的静态定义集中在这里，改价格 / 加礼包只动这一个文件。
倍率（mult）单位：积分 / 千 Token。0.15x 即 0.15 积分/千 Token。
"""
from __future__ import annotations

import os

# 站点品牌：这些值都可以在后台「设置」里改，这里只是首次启动的默认值。
# 开源部署时改成你自己的站名即可。
SITE = {
    "name": "WorkBuddy 中转站",
    "name_en": "WORKBUDDY RELAY",
    "slogan": "把账号池和本地模型缝在一起的 OpenAI 兼容中转站",
    "sub_slogan": "接上 Base URL，填上 Key，直接开跑。",
    "description": ("一个把 WorkBuddy 账号池、本地部署模型和平台新人礼包"
                    "缝在一起的 OpenAI 兼容中转站。注册、开密钥、直接调。"),
    "icp": "自建自用 · 请遵守上游服务条款",
    "doc_note": "OpenAI 兼容：把 Base URL 指向本站 /v1，Key 用站内生成的 sk-wb-… 即可。",
}

# ---------------------------------------------------------------- 模型（18）
# upstream 为上游候选 id（按优先级），运行时与 /v3/config 的真实列表模糊匹配。
MODELS = [
    {
        "id": "wb-fast", "name": "快速", "vendor": "WorkBuddy", "mult": 0.15,
        "tier": "smart", "ctx": "128K", "tag": "自动路由",
        "upstream": ["auto", "hy4-flash", "deepseek-v4.1-flash"],
        "desc": "自动挑一条最快最省的通道。翻译、摘要、改小段代码，够用且便宜。",
        "color": "#0ea5a4",
    },
    {
        "id": "wb-balanced", "name": "均衡", "vendor": "WorkBuddy", "mult": 0.50,
        "tier": "smart", "ctx": "128K", "tag": "自动路由",
        "upstream": ["auto", "deepseek-v4.1-flash", "glm-5.3-flash"],
        "desc": "质量与成本各让一步。日常写作、读文档、常规代码任务的主力档。",
        "color": "#4f6bed",
    },
    {
        "id": "wb-ultra", "name": "极致", "vendor": "WorkBuddy", "mult": 1.00,
        "tier": "smart", "ctx": "200K", "tag": "自动路由",
        "upstream": ["auto", "glm-5.3", "kimi-k3"],
        "desc": "把难题丢给它。复杂推理、长链路改代码，走当前最强的一条线。",
        "color": "#8b5cf6",
    },
    {
        "id": "hy4", "name": "Hy4", "vendor": "混元", "mult": 0.29,
        "tier": "chat", "ctx": "128K", "tag": "长文本",
        "upstream": ["hy4", "hunyuan-4", "hy-4"],
        "desc": "长文档、合同、论文通读，中文语感稳，价格也稳。",
        "color": "#2563eb",
    },
    {
        "id": "hy4-flash", "name": "Hy4flash", "vendor": "混元", "mult": 0.00,
        "tier": "free", "ctx": "128K", "tag": "限时免费",
        "upstream": ["hy4-flash", "hy4flash", "hy4-flash-free"],
        "desc": "限时免费通道，适合批量清洗、打标签、跑草稿。额度以平台为准。",
        "color": "#10b981",
    },
    {
        "id": "hy4-flash-c", "name": "Hy4 flashc", "vendor": "混元", "mult": 0.03,
        "tier": "free", "ctx": "64K", "tag": "极速",
        "upstream": ["hy4-flash-c", "hy4-flashc", "hy4-flash-cn"],
        "desc": "比免费档更稳的极速小模型，适合高频短请求。",
        "color": "#059669",
    },
    {
        "id": "deepseek-4.1-flash", "name": "DeepSeek 4.1 Flash", "vendor": "DeepSeek",
        "mult": 0.11, "tier": "chat", "ctx": "128K", "tag": "性价比",
        "upstream": ["deepseek-v4.1-flash", "deepseek-v4-flash", "deepseek-4.1-flash"],
        "desc": "新一代 Flash，速度和价格都压得很低，写脚本、跑批处理很顺手。",
        "color": "#3b82f6",
    },
    {
        "id": "glm-5.3-flash", "name": "GLM-5.3-Flash", "vendor": "智谱", "mult": 0.08,
        "tier": "chat", "ctx": "128K", "tag": "高频",
        "upstream": ["glm-5.3-flash", "glm-5-3-flash", "glm-5.3-flash-cn"],
        "desc": "智谱的走量档，中文问答和结构化输出又快又便宜。",
        "color": "#0ea5e9",
    },
    {
        "id": "glm-5.2-night", "name": "GLM-5.2 夜间折扣", "vendor": "智谱", "mult": 0.79,
        "tier": "chat", "ctx": "200K", "tag": "夜间",
        "upstream": ["glm-5.2", "glm-5-2", "glm-5.2-night"],
        "desc": "夜间时段折扣通道，长上下文任务适合挂着跑。",
        "color": "#1e3a8a",
    },
    {
        "id": "glm-5.3", "name": "GLM-5.3", "vendor": "智谱", "mult": 0.69,
        "tier": "pro", "ctx": "200K", "tag": "旗舰",
        "upstream": ["glm-5.3", "glm-5-3"],
        "desc": "智谱当季旗舰，中文理解、工具调用、代码都均衡。",
        "color": "#1d4ed8",
    },
    {
        "id": "kimi-k3.1-pro", "name": "Kimi K3.1 Pro", "vendor": "月之暗面", "mult": 0.97,
        "tier": "pro", "ctx": "256K", "tag": "长上下文",
        "upstream": ["kimi-k3.1-pro", "kimi-k3-1-pro", "kimi-k3.1"],
        "desc": "超长上下文 + 强推理，整本手册、整套仓库丢进去问。",
        "color": "#111827",
    },
    {
        "id": "kimi-k3", "name": "Kimi K3", "vendor": "月之暗面", "mult": 1.62,
        "tier": "pro", "ctx": "256K", "tag": "顶配",
        "upstream": ["kimi-k3", "kimi-k-3"],
        "desc": "本站最贵也最全面的一档，难题、长文、复杂 agent 流程。",
        "color": "#0f172a",
    },
    {
        "id": "kimi-k2.8-preview", "name": "Kimi K2.8 Preview", "vendor": "月之暗面",
        "mult": 0.77, "tier": "chat", "ctx": "200K", "tag": "预览",
        "upstream": ["kimi-k2.8-preview", "kimi-k2-8-preview", "kimi-k2.8"],
        "desc": "K2.8 预览版，长文写作和代码理解比正式版更激进。",
        "color": "#374151",
    },
    {
        "id": "space-bunny", "name": "Space-Bunny", "vendor": "WorkBuddy", "mult": 0.08,
        "tier": "chat", "ctx": "64K", "tag": "轻量",
        "upstream": ["space-bunny", "spacebunny", "space_bunny"],
        "desc": "轻量小模型，聊天、分类、抽取这类活儿的省钱选择。",
        "color": "#db2777",
    },
    {
        "id": "minimax-m3.1-flash", "name": "MiniMax M3.1 Flash", "vendor": "MiniMax",
        "mult": 0.08, "tier": "chat", "ctx": "128K", "tag": "高并发",
        "upstream": ["minimax-m3.1-flash", "minimax-m3-1-flash", "minimax-m3.1"],
        "desc": "高并发小模型，角色对话、客服问答的走量档。",
        "color": "#e11d48",
    },
    {
        "id": "deepseek-v4-pro", "name": "DeepSeek V4 Pro", "vendor": "DeepSeek",
        "mult": 0.51, "tier": "pro", "ctx": "200K", "tag": "推理",
        "upstream": ["deepseek-v4-pro", "deepseek-v4", "deepseek-v-4-pro"],
        "desc": "DeepSeek 旗舰，数学、代码、逻辑推理的稳定选择。",
        "color": "#1d4ed8",
    },
    {
        "id": "step-5-preview", "name": "Step-5 Preview", "vendor": "阶跃星辰", "mult": 0.33,
        "tier": "chat", "ctx": "128K", "tag": "多模态",
        "upstream": ["step-5-preview", "step-5", "step5-preview"],
        "desc": "阶跃 Step-5 预览，图文理解和中文创作兼顾。",
        "color": "#7c3aed",
    },
    {
        "id": "xiaomi-mimo-v2.6-pro", "name": "Xiaomi MiMo-V2.6-Pro", "vendor": "小米",
        "mult": 0.13, "tier": "chat", "ctx": "128K", "tag": "新晋",
        "upstream": ["mimo-v2.6-pro", "xiaomi-mimo-v2.6-pro", "xiaomi-mimo-v2-6-pro"],
        "desc": "小米 MiMo 新版本，代码与工具调用表现超出价位。",
        "color": "#f97316",
    },
]

# ================================================================
# 本地部署模型：跑在本机 CPU 上（llama.cpp llama-server），OpenAI 兼容接口。
# 倍率 0 = 不扣积分；能不能用由密钥分组决定（local / local_unlimited）。
# ================================================================
LOCAL_ENDPOINTS = {
    # 上游代号 -> OpenAI 兼容 base（不带 /v1）
    "local-minicpm": os.environ.get("WB_LOCAL_MINICPM", "http://127.0.0.1:8080"),
    "local-qwen": os.environ.get("WB_LOCAL_QWEN", "http://127.0.0.1:8081"),
}

LOCAL_MODELS = [
    {
        "id": "minicpm5-2b", "name": "MiniCPM5-2B", "vendor": "本地部署",
        "mult": 0.02, "tier": "free", "ctx": "16K", "tag": "本地",
        "upstream": ["minicpm5-2b"], "endpoint": "local-minicpm", "local": True,
        "desc": "面壁智能 2.5B 端侧模型，本机 CPU 实跑约 13 tok/s，是站内最快的一档。",
        "color": "#0f766e",
    },
    {
        "id": "qwen3.5-4b", "name": "Qwen3.5-4B", "vendor": "本地部署",
        "mult": 0.05, "tier": "free", "ctx": "8K", "tag": "本地",
        "upstream": ["qwen3.5-4b"], "endpoint": "local-qwen", "local": True,
        "desc": "通义千问 4.3B，本机 CPU 约 6 tok/s，质量高于 2B，适合不赶时间的任务。",
        "color": "#7c3aed",
    },
]
MODELS = MODELS + LOCAL_MODELS

MODEL_BY_ID = {m["id"]: m for m in MODELS}

TIERS = [
    {"key": "all", "label": "全部"},
    {"key": "smart", "label": "智能路由"},
    {"key": "chat", "label": "通用对话"},
    {"key": "pro", "label": "旗舰推理"},
    {"key": "free", "label": "免费 / 极速"},
]

# ---------------------------------------------------------------- 新人礼包
# claim: instant = 站内积分秒到；guide = 站内积分 + 平台跳转指引；work = 需绑定 Work 账号
# serial 仅用于卡片上的「卡号」装饰。
GIFTS = [
    {
        "id": "aliyun", "platform": "阿里云", "mark": "阿里云",
        "title": "7000 万 Token 大模型礼包", "sub": "通义千问全系 · 每模型 100 万",
        "value": "约 ¥450", "value_note": "7000 万 Token", "bonus": 600,
        "claim": "guide", "serial": "6217 0088 4500 1300", "tag": "限新用户",
        "colors": ["#ff6a2b", "#ff9f43", "#ffd08a"], "ink": "#3b1600",
        "url": "https://www.aliyun.com/product/bailian",
        "steps": ["打开阿里云百炼控制台，开通服务并完成实名", "进入「模型广场 / 新人额度」逐个模型领取（每个约 100 万 Token）",
                  "创建 API Key，把 Base URL 换成本站即可"],
        "note": "90 天有效，仅华北 2（北京）地域；同一实名主体不能重复领取。",
    },
    {
        "id": "glm", "platform": "智谱 GLM", "mark": "GLM",
        "title": "GLM 新人 2000 万 Token", "sub": "智谱开放平台 · Flash 档长期免费",
        "value": "约 ¥300", "value_note": "2000 万 Token", "bonus": 400,
        "claim": "guide", "serial": "6217 0088 5300 1000", "tag": "限新用户",
        "colors": ["#22262e", "#3d4451", "#6b7280"], "ink": "#ffffff",
        "url": "https://open.bigmodel.cn/",
        "steps": ["注册智谱开放平台并完成实名认证", "在控制台领取新人 2000 万 Token（GLM-4-Flash 另有长期免费额度）",
                  "复制 API Key 即可直连，或继续用本站统一入口"],
        "note": "新手额度按平台政策发放，Flash 系列长期免费。",
    },
    {
        "id": "workbuddy", "platform": "WorkBuddy", "mark": "WB",
        "title": "新人 2000 积分", "sub": "国内版 · 每日签到还能继续领",
        "value": "约 ¥49", "value_note": "2000 积分", "bonus": 500,
        "claim": "work", "serial": "6217 0088 2000 0100", "tag": "可自动领取",
        "colors": ["#0f8a72", "#2bb894", "#7ee0c0"], "ink": "#04241c",
        "url": "https://www.workbuddy.cn/",
        "steps": ["在「Work 模式」绑定你的 WorkBuddy 账号", "点「一键领取」，签到 / 任务 / 连登一次跑完",
                  "积分回到 WorkBuddy 账户，本站再补 500 站内积分"],
        "note": "平台积分以 WorkBuddy 实际到账为准。",
    },
    {
        "id": "workbuddy-intl", "platform": "WorkBuddy 国际版", "mark": "WB INTL",
        "title": "350 积分", "sub": "国际版 · 独立账户体系",
        "value": "约 ¥8", "value_note": "350 积分", "bonus": 120,
        "claim": "work", "serial": "6217 0088 0350 0008", "tag": "国际版",
        "colors": ["#5b3fa8", "#7c5ce0", "#b7a4ff"], "ink": "#ffffff",
        "url": "https://workbuddy.ai/",
        "steps": ["用国际版账号登录 WorkBuddy", "在「Work 模式」绑定国际版账号",
                  "一键领取后回读积分"],
        "note": "国际版额度独立结算。",
    },
    {
        "id": "siliconflow", "platform": "硅基流动", "mark": "SF",
        "title": "2000 万 Token + ¥14", "sub": "SiliconFlow · 15 个永久免费模型",
        "value": "约 ¥130", "value_note": "2000 万 Token", "bonus": 200,
        "claim": "guide", "serial": "6217 0088 1600 0000", "tag": "代金券",
        "colors": ["#1b5cff", "#3f7cff", "#8ab4ff"], "ink": "#ffffff",
        "url": "https://cloud.siliconflow.cn/",
        "steps": ["注册硅基流动账号并完成实名（送 2000 万 Token + 14 元余额）",
                  "在「费用中心 → 优惠券」确认到账，15 个模型长期免费",
                  "生成 API Key 可用于任意兼容客户端"],
        "note": "邀请好友每人再送 2000 万，单人封顶约 2 亿 Token。",
    },
    {
        "id": "huawei", "platform": "华为云码道", "mark": "华为",
        "title": "新人礼包", "sub": "CodeArts · 开发者专属",
        "value": "积分以平台为准", "value_note": "新人礼包", "bonus": 300,
        "claim": "guide", "serial": "6217 0088 3000 0001", "tag": "开发者",
        "colors": ["#c81e3a", "#e8475f", "#ff92a4"], "ink": "#ffffff",
        "url": "https://www.huaweicloud.com/product/codearts.html",
        "steps": ["注册华为云并完成实名认证", "进入码道 / CodeArts 活动页领取",
                  "按提示开通模型服务"],
        "note": "积分以华为云活动页展示为准。",
    },
    {
        "id": "trae", "platform": "TRAE CN", "mark": "TRAE",
        "title": "新人礼包", "sub": "字节 AI IDE · 国内版",
        "value": "积分以平台为准", "value_note": "新人礼包", "bonus": 300,
        "claim": "guide", "serial": "6217 0088 3000 0002", "tag": "AI IDE",
        "colors": ["#0b4f3a", "#17835c", "#5ed3a4"], "ink": "#ffffff",
        "url": "https://www.trae.cn/",
        "steps": ["下载 TRAE CN 并用手机号注册", "在礼包中心领取新人大礼",
                  "登录后可直接切换国内模型"],
        "note": "礼包内容随版本更新。",
    },
    {
        "id": "qoder", "platform": "Qoder CN", "mark": "Qoder",
        "title": "首购奖励", "sub": "阿里 Qoder · 需完成首购",
        "value": "需付费首购", "value_note": "首购奖励", "bonus": 100,
        "claim": "guide", "serial": "6217 0088 0100 0003", "tag": "首购",
        "colors": ["#7a4318", "#b9762f", "#e7b06a"], "ink": "#2a1400",
        "url": "https://qoder.com/",
        "steps": ["注册 Qoder 账号", "完成任意首购套餐", "在账单页领取首购奖励"],
        "note": "需付费，量力而行。",
    },
    {
        "id": "qianfan-invite", "platform": "百度千帆", "mark": "千帆",
        "title": "邀请活动", "sub": "限邀用户 · 邀请码准入",
        "value": "限邀", "value_note": "邀请活动", "bonus": 200,
        "claim": "invite", "serial": "6217 0088 0200 0004", "tag": "限邀",
        "colors": ["#f05a1a", "#ff8c42", "#ffc48a"], "ink": "#3a1400",
        "url": "https://qianfan.cloud.baidu.com/",
        "steps": ["确认你已收到千帆邀请", "用邀请链接注册并实名", "在活动页领取 Token 券"],
        "note": "无邀请则无法参与。",
    },
    {
        "id": "qianfan", "platform": "百度千帆", "mark": "千帆",
        "title": "¥20 券 + ERNIE-Speed 永久免费", "sub": "千帆 ModelBuilder · 新用户",
        "value": "平台代金券", "value_note": "新人券", "bonus": 200,
        "claim": "guide", "serial": "6217 0088 0200 0005", "tag": "代金券",
        "colors": ["#23262b", "#3c4149", "#6b7280"], "ink": "#ffffff",
        "url": "https://qianfan.cloud.baidu.com/",
        "steps": ["注册百度智能云并实名", "进入千帆控制台领取新人券", "开通需要的模型服务"],
        "note": "券种以控制台为准。",
    },
    {
        "id": "meoo", "platform": "秒悟 Meoo", "mark": "Meoo",
        "title": "受邀注册", "sub": "平台代金券 · 需邀请",
        "value": "平台代金券", "value_note": "受邀注册", "bonus": 150,
        "claim": "invite", "serial": "6217 0088 0150 0006", "tag": "限邀",
        "colors": ["#0e7c66", "#1aa88a", "#6ee7c0"], "ink": "#04231b",
        "url": "https://meoo.ai/",
        "steps": ["使用邀请链接打开 Meoo", "完成注册并登录", "在账户页查看代金券"],
        "note": "邀请名额有限。",
    },
    {
        "id": "sensetime", "platform": "商汤小浣熊", "mark": "小浣熊",
        "title": "新人礼包", "sub": "办公小浣熊 · 新用户",
        "value": "积分以平台为准", "value_note": "新人礼包", "bonus": 200,
        "claim": "guide", "serial": "6217 0088 0200 0007", "tag": "办公",
        "colors": ["#4a2bd6", "#6d4bf0", "#b3a0ff"], "ink": "#ffffff",
        "url": "https://raccoon.sensetime.com/",
        "steps": ["注册商汤小浣熊账号", "在活动页领取新人积分", "下载客户端开始用"],
        "note": "积分以平台为准。",
    },
    {
        "id": "volcengine", "platform": "火山方舟", "mark": "方舟",
        "title": "每模型 50 万 Token", "sub": "豆包 / DeepSeek 全系 · 需手动开通",
        "value": "约 ¥50", "value_note": "50 万 Token/模型", "bonus": 300,
        "claim": "guide", "serial": "6217 0088 0300 0008", "tag": "限新用户",
        "colors": ["#165dff", "#3f7cff", "#8fb4ff"], "ink": "#ffffff",
        "url": "https://www.volcengine.com/product/ark",
        "steps": ["注册火山引擎并实名", "开通方舟大模型服务（不开通即使有 Key 也调不通）",
                  "在活动页领取各模型新人 Token"],
        "note": "一次性新人额度；另有协作奖励计划每日发放额度。",
    },
    {
        "id": "minimax", "platform": "MiniMax", "mark": "MM",
        "title": "新人 ¥15 代金券", "sub": "开放平台 · 全系模型",
        "value": "体验金", "value_note": "新用户", "bonus": 200,
        "claim": "guide", "serial": "6217 0088 0200 0009", "tag": "体验",
        "colors": ["#d92d6b", "#f0508a", "#ffa3c0"], "ink": "#ffffff",
        "url": "https://www.minimaxi.com/",
        "steps": ["注册 MiniMax 开放平台", "在费用中心领取体验金", "创建 Key 开始调用"],
        "note": "体验金有效期以平台为准。",
    },
    {
        "id": "tencent", "platform": "腾讯云", "mark": "腾讯云",
        "title": "语言 + 多模态各 100 万 Token", "sub": "腾讯云 TokenHub · 有效期 1 年",
        "value": "约 ¥60", "value_note": "200 万 Token", "bonus": 200,
        "claim": "guide", "serial": "6217 0088 0200 0010", "tag": "代金券",
        "colors": ["#0a66c2", "#2b8ae0", "#7cc0f5"], "ink": "#ffffff",
        "url": "https://cloud.tencent.com/product/lke",
        "steps": ["注册腾讯云并实名", "进入大模型知识引擎 / TokenHub 领取新人包（语言 100 万 + 多模态 100 万）",
                  "混元 Lite 另有免费档可直接调用"],
        "note": "有效期 1 年，图像 / 视频 / 3D 按次数或积分另算。",
    },
]

GIFT_BY_ID = {g["id"]: g for g in GIFTS}

# ---------------------------------------------------------------- 充值套餐
PLANS = [
    # 充值比例：1 元 = 10 积分（后台 settings.credit_per_yuan 可改）
    # 套餐给的是「基础积分 + 赠送」，赠送比例随金额递增
    {"id": "starter", "name": "尝鲜包", "price": 10, "credits": 100, "bonus": 0,
     "tag": "", "desc": "先跑通，几十次快速档调用"},
    {"id": "daily", "name": "日常包", "price": 30, "credits": 300, "bonus": 30,
     "tag": "最常买 · 送 10%", "desc": "一个月日常写作 + 代码问答"},
    {"id": "pro", "name": "进阶包", "price": 100, "credits": 1000, "bonus": 200,
     "tag": "送 20%", "desc": "团队共用、批量任务不断档"},
    {"id": "studio", "name": "工作室", "price": 300, "credits": 3000, "bonus": 900,
     "tag": "送 30%", "desc": "重度使用，长上下文随便跑"},
]
PLAN_BY_ID = {p["id"]: p for p in PLANS}

# ---------------------------------------------------------------- 渠道
CHANNELS = [
    {"code": "workbuddy-cn", "name": "WorkBuddy 国内主通道", "kind": "account_pool",
     "base_url": "https://copilot.tencent.com", "note": "账号池轮询 · 流式优先"},
    {"code": "workbuddy-work", "name": "Work 模式通道", "kind": "work",
     "base_url": "/work/v1", "note": "Work 密钥专用 · 计费独立标记"},
    {"code": "workbuddy-intl", "name": "WorkBuddy 国际版", "kind": "planned",
     "base_url": "https://workbuddy.ai", "note": "规划中 · 暂未接入"},
]

FAQ = [
    {"q": "你们和 WorkBuddy 官方什么关系？",
     "a": "没关系。本站是个人学习项目，把公开接口和账号池包了一层，方便自己用，不提供商业 SLA。"},
    {"q": "为什么只支持 QQ 邮箱注册？",
     "a": "目前只做 QQ 邮箱 + 密码注册，省掉短信通道，也少一个泄露面；登录后不需要再填任何令牌。"},
    {"q": "Work 模式会不会把我的号跑封？",
     "a": "只调用官方 App 里同样存在的签到 / 任务 / 旅行 / 补偿接口，频率按天。但风控在平台手里，风险自担。"},
    {"q": "余额怎么算的？",
     "a": "按倍率 × 千 Token 计费，例如 0.15x 表示每 1000 Token 扣 0.15 积分；免费档不扣费。"},
    {"q": "领了礼包，站内积分什么时候到？",
     "a": "平台类卡片要在对应平台注册并真的领到新人额度，回来填上你在该平台的账号，站主核对后当天发放；"
          "Work 类卡片绑定本站 Work 账号后立即到账。只点一下不登记平台账号的，不会凭空加余额。"},
]
