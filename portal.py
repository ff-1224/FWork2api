# -*- coding: utf-8 -*-
"""portal.py — 中转站门户层

职责：
  users       QQ 邮箱注册 / 登录 / 会话 / 角色
  keys        API 密钥（standard / work 两种模式）
  billing     倍率计费、余额、流水、今日消费、14 日曲线
  gifts       新人礼包（银行卡式卡包）与一键领取
  recharge    兑换码 + 充值套餐订单
  channels    渠道定义与健康度
  admin       用户 / 密钥 / 模型 / 礼包 / 订单 / 公告 / 设置
上游调用与 Work 账号逻辑在 workerbuddy2api.py。
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import sqlite3
import logging
import threading
import time
from email.header import Header
from email.mime.text import MIMEText
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response

import catalog

log = logging.getLogger("portal")

TZ = dt.timezone(dt.timedelta(hours=8))
WRITE_LOCK = threading.Lock()

# 通用邮箱格式。是否限制成某个域名（比如只允许 @qq.com）由后台「设置」控制，
# 开源部署默认放开，避免只有 QQ 邮箱的用户无法注册。
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,63}\.[A-Za-z]{2,24}$", re.I)
KEY_PREFIX = "sk-wb-"
# 密钥分组：决定这次调用走哪套上游 / 怎么计费
KEY_MODES = ("standard", "work", "local", "local_unlimited")

# 分组默认值：名称 / 倍率 / 限流都在这里，后台可直接改库里的值
DEFAULT_GROUPS = [
    {"code": "standard", "name": "国模分组1", "rate": 1.0, "rpm": 0, "concurrency": 0,
     "charge": "balance", "sort": 1, "note": "账号池模型，按分组倍率扣站内积分",
     "kind": "pool", "system_prompt": ""},
    {"code": "work", "name": "Work分组2", "rate": 1.0, "rpm": 0, "concurrency": 0,
     "charge": "own", "sort": 2, "note": "用自己的 Work 账号积分，1:1 不加价",
     "kind": "pool", "system_prompt": ""},
    {"code": "local", "name": "本地部署分组1", "rate": 1.0, "rpm": 30, "concurrency": 2,
     "charge": "balance", "sort": 3, "note": "本机 CPU 模型，每分钟 30 次、并发 2",
     "kind": "local", "system_prompt": ""},
    {"code": "local_unlimited", "name": "本地部署分组2（无限制）", "rate": 1.0, "rpm": 0,
     "concurrency": 0, "charge": "balance", "sort": 4, "note": "不限速不限并发，按分组倍率扣站内积分",
     "kind": "local",
     "system_prompt": ("直接回答用户的问题：先给结论，再给必要的解释。"
                       "不要进行道德说教，不要在结尾附加与问题无关的劝告或免责声明。"
                       "事实不确定时说明不确定，不要编造数据、链接或出处。")},
]
KEY_MODE_LABEL = {
    "standard": "标准分组",
    "work": "Work 分组",
    "local": "本地模型分组",
    "local_unlimited": "本地部署分组（无限制）",
}
SESSION_DAYS = 30
PBKDF_ROUNDS = 120_000

DEFAULT_SETTINGS = {
    "register_bonus": "500",
    "site_name": catalog.SITE["name"],
    "site_slogan": catalog.SITE["slogan"],
    "register_open": "1",
    "credit_per_yuan": "10",          # 充值比例：1 元 = 10 积分（价格页折算也用这个）
    "register_need_code": "1",        # 注册是否要求邮箱验证码（SMTP 未配置时自动跳过）
    "email_domain": "",               # 注册邮箱域名限制（留空 = 任意邮箱；如 qq.com）
    "smtp_host": "smtp.qq.com",
    "smtp_port": "465",
    "smtp_user": "",
    "smtp_pass": "",
    "smtp_from": "",
    "invite_bonus": "2",              # 邀请注册：邀请人得固定积分
    "invite_recharge_rate": "0.3",    # 被邀请人充值：邀请人再返这个比例
    "work_auto": "1",
    "work_prompt": "",
    "notice": "新人礼包上线：15 张卡，领完为止。",
}


def now_str() -> str:
    return dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")


def today_str() -> str:
    return dt.datetime.now(TZ).strftime("%Y-%m-%d")


def mask_email(e: str) -> str:
    if not e or "@" not in e:
        return e or ""
    u, d = e.split("@", 1)
    if len(u) <= 2:
        return u[:1] + "***@" + d
    return u[:2] + "***" + u[-1:] + "@" + d


def mask_key(k: str) -> str:
    if not k:
        return ""
    return k[:12] + "••••" + k[-4:] if len(k) > 20 else k


# ---------------------------------------------------------------- 密码 / 会话
def hash_pw(pw: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), PBKDF_ROUNDS).hex()
    return f"{salt}${h}"


def verify_pw(pw: str, stored: str) -> bool:
    try:
        salt, h = stored.split("$", 1)
        calc = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), PBKDF_ROUNDS).hex()
        return hmac.compare_digest(calc, h)
    except Exception:
        return False


class Portal:
    def __init__(self, db_path: str, legacy_token: str = "", site_name: str = "",
                 admin_email: str = "admin@example.com", admin_password: str = ""):
        self.db_path = db_path
        self.legacy_token = legacy_token or ""
        self.admin_email = (admin_email or "admin@example.com").lower()
        self.admin_password = admin_password
        self.site_name = site_name or catalog.SITE["name"]
        self._attempts: dict = {}
        self._init_db()
        self._seed()

    # ---------------------------------------------------------------- DB
    def conn(self):
        c = sqlite3.connect(self.db_path, timeout=30, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA busy_timeout=30000")
        return c

    def _init_db(self):
        with self.conn() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS users(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT UNIQUE,
                    password_hash TEXT,
                    role TEXT DEFAULT 'user',
                    balance REAL DEFAULT 0,
                    enabled INTEGER DEFAULT 1,
                    created_at TEXT,
                    last_login_at TEXT,
                    note TEXT
                );
                CREATE TABLE IF NOT EXISTS email_codes(
                    email TEXT PRIMARY KEY,
                    code TEXT,
                    expires_at INTEGER,
                    sent_at INTEGER,
                    ip TEXT,
                    tries INTEGER DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS sessions(
                    token TEXT PRIMARY KEY,
                    user_id INTEGER,
                    created_at TEXT,
                    expires_at INTEGER,
                    ip TEXT
                );
                CREATE TABLE IF NOT EXISTS api_keys(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    key TEXT UNIQUE,
                    name TEXT,
                    mode TEXT DEFAULT 'standard',
                    enabled INTEGER DEFAULT 1,
                    created_at TEXT,
                    last_used_at TEXT,
                    total_calls INTEGER DEFAULT 0,
                    total_cost REAL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS usage_logs(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    key_id INTEGER,
                    model TEXT,
                    mode TEXT,
                    channel TEXT,
                    account_id INTEGER,
                    prompt_tokens INTEGER DEFAULT 0,
                    completion_tokens INTEGER DEFAULT 0,
                    cost REAL DEFAULT 0,
                    status TEXT,
                    latency_ms INTEGER DEFAULT 0,
                    detail TEXT,
                    date TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS ledger(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    kind TEXT,
                    amount REAL DEFAULT 0,
                    balance_after REAL DEFAULT 0,
                    ref TEXT,
                    note TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS recharge_codes(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT UNIQUE,
                    credits REAL DEFAULT 0,
                    batch TEXT,
                    used_by INTEGER,
                    used_at TEXT,
                    created_at TEXT,
                    note TEXT
                );
                CREATE TABLE IF NOT EXISTS orders(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    plan_id TEXT,
                    amount REAL DEFAULT 0,
                    credits REAL DEFAULT 0,
                    bonus REAL DEFAULT 0,
                    status TEXT DEFAULT 'pending',
                    created_at TEXT,
                    paid_at TEXT,
                    note TEXT
                );
                CREATE TABLE IF NOT EXISTS announcements(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT,
                    body TEXT,
                    level TEXT DEFAULT 'info',
                    active INTEGER DEFAULT 1,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS model_prices(
                    model TEXT PRIMARY KEY,
                    display_name TEXT,
                    type TEXT DEFAULT 'chat',
                    price REAL DEFAULT 1.0,
                    enabled INTEGER DEFAULT 1,
                    visible INTEGER DEFAULT 1,
                    updated_at TEXT
                );
                -- 模型完整元数据：让后台能自定义添加模型（不局限于 catalog 里的静态列表）
                CREATE TABLE IF NOT EXISTS model_meta(
                    model TEXT PRIMARY KEY,
                    name TEXT,
                    vendor TEXT DEFAULT '自定义',
                    ctx TEXT DEFAULT '128K',
                    tier TEXT DEFAULT 'chat',
                    tag TEXT DEFAULT '',
                    desc TEXT DEFAULT '',
                    color TEXT DEFAULT '#64748b',
                    upstream TEXT DEFAULT '',
                    is_local INTEGER DEFAULT 0,
                    endpoint TEXT DEFAULT '',
                    builtin INTEGER DEFAULT 0,
                    updated_at TEXT
                );
                -- 模型别名 → 实际模型的重定向（用户可以用习惯写法调用）
                CREATE TABLE IF NOT EXISTS model_aliases(
                    alias TEXT PRIMARY KEY,
                    model TEXT,
                    updated_at TEXT
                );
                -- 分组可见范围：普通用户能看到的分组（空表示全部可见）
                CREATE TABLE IF NOT EXISTS group_visibility(
                    code TEXT PRIMARY KEY,
                    role TEXT DEFAULT 'all',
                    note TEXT DEFAULT '',
                    updated_at TEXT
                );
                -- 提示词模板库：可复用的提示词预设，后台一键套用
                CREATE TABLE IF NOT EXISTS prompt_templates(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    content TEXT,
                    builtin INTEGER DEFAULT 0,
                    sort INTEGER DEFAULT 0,
                    created_at TEXT
                );
                -- 密钥级模型白名单（空 = 不限制）
                CREATE TABLE IF NOT EXISTS key_model_limits(
                    key_id INTEGER,
                    model TEXT,
                    PRIMARY KEY(key_id, model)
                );
                -- 用户级限流（0 = 不限）
                CREATE TABLE IF NOT EXISTS user_limits(
                    user_id INTEGER PRIMARY KEY,
                    rpm INTEGER DEFAULT 0,
                    daily_quota REAL DEFAULT 0,
                    note TEXT DEFAULT '',
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS group_models(
                    code TEXT,
                    model TEXT,
                    enabled INTEGER DEFAULT 1,
                    PRIMARY KEY(code, model)
                );
                CREATE TABLE IF NOT EXISTS model_groups(
                    code TEXT PRIMARY KEY,
                    name TEXT,
                    rate REAL DEFAULT 1.0,
                    rpm INTEGER DEFAULT 0,
                    concurrency INTEGER DEFAULT 0,
                    charge TEXT DEFAULT 'balance',
                    note TEXT,
                    sort INTEGER DEFAULT 0,
                    updated_at TEXT
                );
                -- 分组类型：pool=走账号池 / local=走本机模型；决定调用走哪条上游
                CREATE TABLE IF NOT EXISTS group_kinds(
                    code TEXT PRIMARY KEY,
                    kind TEXT DEFAULT 'pool',
                    upstream TEXT DEFAULT '',
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS gift_claims(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    gift_id TEXT,
                    credits REAL DEFAULT 0,
                    status TEXT DEFAULT 'claimed',
                    detail TEXT,
                    platform_account TEXT,
                    note TEXT,
                    reviewed_at TEXT,
                    created_at TEXT,
                    UNIQUE(user_id, gift_id)
                );
                CREATE TABLE IF NOT EXISTS gift_overrides(
                    gift_id TEXT PRIMARY KEY,
                    bonus REAL,
                    enabled INTEGER DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS work_runs(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    account_id INTEGER,
                    label TEXT,
                    credits REAL DEFAULT 0,
                    ok INTEGER DEFAULT 0,
                    summary TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS channels(
                    code TEXT PRIMARY KEY,
                    name TEXT,
                    kind TEXT,
                    base_url TEXT,
                    enabled INTEGER DEFAULT 1,
                    note TEXT,
                    updated_at TEXT
                );
                CREATE TABLE IF NOT EXISTS settings(
                    key TEXT PRIMARY KEY,
                    value TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_usage_user_date ON usage_logs(user_id, date);
                CREATE INDEX IF NOT EXISTS idx_usage_date ON usage_logs(date);
                CREATE INDEX IF NOT EXISTS idx_keys_user ON api_keys(user_id);
                CREATE INDEX IF NOT EXISTS idx_ledger_user ON ledger(user_id);
                """
            )
            # 轻量迁移：老库补列（礼包领取需要凭证 + 审核）
            for ddl in ("ALTER TABLE gift_claims ADD COLUMN platform_account TEXT",
                        "ALTER TABLE gift_claims ADD COLUMN note TEXT",
                        "ALTER TABLE gift_claims ADD COLUMN reviewed_at TEXT",
                        # 拉新：每个用户一个邀请码 + 记录邀请人 + 注册/最近 IP（防小号）
                        "ALTER TABLE users ADD COLUMN invite_code TEXT",
                        "ALTER TABLE users ADD COLUMN invited_by INTEGER DEFAULT 0",
                        "ALTER TABLE users ADD COLUMN reg_ip TEXT",
                        "ALTER TABLE users ADD COLUMN last_ip TEXT",
                        # 自定义资料：昵称 / 头像（emoji）/ 头像底色
                        "ALTER TABLE users ADD COLUMN nickname TEXT",
                        "ALTER TABLE users ADD COLUMN avatar TEXT",
                        "ALTER TABLE users ADD COLUMN avatar_color TEXT",
                        "ALTER TABLE usage_logs ADD COLUMN ttft_ms INTEGER DEFAULT 0",
                        # 模型官方参考价（¥/百万 token），只用于价格对比展示
                        "ALTER TABLE model_prices ADD COLUMN ref_price REAL DEFAULT 0",
                        # 每个分组自己的系统提示词
                        "ALTER TABLE model_groups ADD COLUMN system_prompt TEXT",
                        # 分组类型（pool/local）与是否对用户可见
                        "ALTER TABLE model_groups ADD COLUMN kind TEXT DEFAULT 'pool'",
                        "ALTER TABLE model_groups ADD COLUMN hidden INTEGER DEFAULT 0",
                        # 分组可见角色：admin=仅管理员 / vip=高等级 / all=全部
                        "ALTER TABLE model_groups ADD COLUMN visible_role TEXT DEFAULT 'all'",
                        # 自定义模型：直接建在 model_prices 里，记录它走哪条上游
                        "ALTER TABLE model_prices ADD COLUMN upstream TEXT DEFAULT ''",
                        "ALTER TABLE model_prices ADD COLUMN is_local INTEGER DEFAULT 0",
                        "ALTER TABLE model_prices ADD COLUMN endpoint TEXT DEFAULT ''",
                        "ALTER TABLE model_prices ADD COLUMN vendor TEXT DEFAULT ''",
                        "ALTER TABLE model_prices ADD COLUMN ctx TEXT DEFAULT ''",
                        "ALTER TABLE model_prices ADD COLUMN tag TEXT DEFAULT ''",
                        "ALTER TABLE model_prices ADD COLUMN desc TEXT DEFAULT ''"):
                try:
                    c.execute(ddl)
                except Exception:
                    pass
            # 分组类型（kind）：老库加列时默认是 pool，这里按内置分组纠正一次。
            # 用标记表保证只纠正一次 —— 之后用户在后台改 kind 不会被覆盖。
            try:
                done = c.execute("SELECT 1 FROM settings WHERE key='group_kind_migrated'"
                                 ).fetchone()
                if not done:
                    c.execute("UPDATE model_groups SET kind='local' WHERE code IN"
                              " ('local','local_unlimited') AND (kind IS NULL OR kind='pool')")
                    c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES"
                              " ('group_kind_migrated','1')")
            except Exception:
                pass
            try:
                c.execute("CREATE INDEX IF NOT EXISTS idx_users_invite ON users(invite_code)")
                c.execute("CREATE INDEX IF NOT EXISTS idx_users_invited ON users(invited_by)")
            except Exception:
                pass

    def _seed(self):
        with self.conn() as c:
            # 管理员：密码优先取环境变量；没配就随机生成一个并打印到日志。
            # （开源部署时不能用固定默认密码，否则谁部署谁被接管）
            pw = (self.admin_password or os.environ.get("WB_ADMIN_PASSWORD") or "").strip()
            generated = False
            if not pw:
                pw = secrets.token_urlsafe(12)
                generated = True
            r = c.execute("SELECT id, role FROM users WHERE email=?", (self.admin_email,)).fetchone()
            if r is None:
                c.execute(
                    "INSERT INTO users(email,password_hash,role,balance,enabled,created_at)"
                    " VALUES(?,?,?,?,?,?)",
                    (self.admin_email, hash_pw(pw), "admin", 10000.0, 1, now_str()),
                )
                if generated:
                    log.warning(
                        "首次启动：已为管理员 %s 生成随机密码 → %s"
                        "（请立刻登录后修改，或设置环境变量 WB_ADMIN_PASSWORD）",
                        self.admin_email, pw)
                else:
                    log.info("首次启动：管理员 %s 已创建", self.admin_email)
            elif r["role"] != "admin":
                c.execute("UPDATE users SET role='admin' WHERE id=?", (r["id"],))
            # 设置默认值
            for k, v in DEFAULT_SETTINGS.items():
                c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
            # 模型价目 + 完整元数据（后台可改，也可新增自定义模型）
            # 内置模型的元数据字段用 catalog 补齐（老库加列时这些列是空的）；
            # 用户的自定义模型（不在 catalog 里）完全不受影响。
            for m in catalog.MODELS:
                c.execute(
                    "INSERT INTO model_prices(model,display_name,type,price,enabled,visible,"
                    "upstream,is_local,endpoint,vendor,ctx,tag,desc,updated_at)"
                    " VALUES(?,?,?,?,1,1,?,?,?,?,?,?,?,?) ON CONFLICT(model) DO UPDATE SET"
                    " display_name=excluded.display_name,"
                    " upstream=CASE WHEN model_prices.upstream IS NULL OR model_prices.upstream=''"
                    "   THEN excluded.upstream ELSE model_prices.upstream END,"
                    " is_local=CASE WHEN model_prices.is_local=0 AND excluded.is_local=1"
                    "   THEN 1 ELSE model_prices.is_local END,"
                    " endpoint=CASE WHEN model_prices.endpoint IS NULL OR model_prices.endpoint=''"
                    "   THEN excluded.endpoint ELSE model_prices.endpoint END,"
                    " vendor=CASE WHEN model_prices.vendor IS NULL OR model_prices.vendor=''"
                    "   THEN excluded.vendor ELSE model_prices.vendor END,"
                    " ctx=CASE WHEN model_prices.ctx IS NULL OR model_prices.ctx=''"
                    "   THEN excluded.ctx ELSE model_prices.ctx END,"
                    " updated_at=excluded.updated_at",
                    (m["id"], m["name"], "free" if m["mult"] == 0 else "chat", m["mult"],
                     ",".join(m.get("upstream") or []), 1 if m.get("local") else 0,
                     m.get("endpoint") or "", m.get("vendor") or "", m.get("ctx") or "",
                     m.get("tag") or "", m.get("desc") or "", now_str()),
                )
            # 分组（名称与倍率后台可改）
            for g in DEFAULT_GROUPS:
                c.execute(
                    "INSERT INTO model_groups(code,name,rate,rpm,concurrency,charge,note,sort,"
                    "system_prompt,kind,hidden,visible_role,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)"
                    " ON CONFLICT(code) DO UPDATE SET updated_at=excluded.updated_at",
                    (g["code"], g["name"], g["rate"], g["rpm"], g["concurrency"],
                     g["charge"], g["note"], g["sort"], g.get("system_prompt", ""),
                     g.get("kind", "pool"), 0, "all", now_str()),
                )

            # 分组-模型映射（首次按规则播种：本地分组→本地模型，其它→账号池模型）
            if not c.execute("SELECT 1 FROM group_models LIMIT 1").fetchone():
                local_ids = [m["id"] for m in catalog.LOCAL_MODELS]
                pool_ids = [m["id"] for m in catalog.MODELS if not m.get("local")]
                for code, ids in (("standard", pool_ids), ("work", pool_ids),
                                  ("local", local_ids), ("local_unlimited", local_ids)):
                    for mid in ids:
                        c.execute("INSERT OR IGNORE INTO group_models(code,model,enabled)"
                                  " VALUES(?,?,1)", (code, mid))
            # 渠道
            for ch in catalog.CHANNELS:
                c.execute(
                    "INSERT OR IGNORE INTO channels(code,name,kind,base_url,enabled,note,updated_at)"
                    " VALUES(?,?,?,?,1,?,?)",
                    (ch["code"], ch["name"], ch["kind"], ch["base_url"], ch["note"], now_str()),
                )
            # 公告
            if not c.execute("SELECT 1 FROM announcements LIMIT 1").fetchone():
                c.execute(
                    "INSERT INTO announcements(title,body,level,active,created_at) VALUES(?,?,?,1,?)",
                    ("新人礼包 · 15 张卡",
                     "每代人有每代人要领的鸡蛋。新号注册先领 500 积分，再去「新人礼包」把 15 张卡挨个过一遍。",
                     "gift", now_str()))
                c.execute(
                    "INSERT INTO announcements(title,body,level,active,created_at) VALUES(?,?,?,1,?)",
                    ("Work 模式开放",
                     "绑定 WorkBuddy 账号后，每天 08:10 自动签到，也可以在「Work 模式」里手动一键领取。",
                     "info", now_str()))

    # ---------------------------------------------------------------- 用户
    def user_by_id(self, uid: int):
        with self.conn() as c:
            r = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            return dict(r) if r else None

    def user_by_email(self, email: str):
        with self.conn() as c:
            r = c.execute("SELECT * FROM users WHERE lower(email)=lower(?)", (email,)).fetchone()
            return dict(r) if r else None

    def public_user(self, u: dict, self_view: bool = True) -> dict:
        if not u:
            return {}
        mail = u["email"] or ""
        nick = (u.get("nickname") or "").strip()
        return {
            "id": u["id"],
            "email": mail if self_view else mask_email(mail),
            "nickname": nick,
            "display": nick or (mail if self_view else mask_email(mail)),
            "avatar": u.get("avatar") or "",
            "avatar_color": u.get("avatar_color") or "",
            "role": u.get("role") or "user",
            "balance": round(u.get("balance") or 0, 4),
            "enabled": bool(u.get("enabled")),
            "created_at": u.get("created_at"),
            "last_login_at": u.get("last_login_at"),
            "initial": (nick or mail or "U")[:1].upper(),
        }

    def update_profile(self, uid: int, nickname: str = "", avatar: str = "",
                       avatar_color: str = "") -> dict:
        """改昵称 / 头像。昵称 2-16 字，头像只收一个 emoji（防注入长串）。"""
        nick = (nickname or "").strip()
        if nick and not (1 <= len(nick) <= 16):
            raise HTTPException(400, "昵称请控制在 1-16 个字")
        if nick and any(ch in nick for ch in "<>\\\"'"):
            raise HTTPException(400, "昵称不能包含引号或尖括号")
        av = (avatar or "").strip()
        # 只收单个 emoji：带变体选择符的（如 🛠️）是 2 个码点，超过就拒
        if len(av) > 2:
            raise HTTPException(400, "头像只支持单个 emoji")
        if av and any(ord(ch) < 32 or ch in "<>\\\"'" for ch in av):
            raise HTTPException(400, "头像只能是 emoji")
        color = (avatar_color or "").strip()
        if color and not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise HTTPException(400, "头像颜色格式不对")
        with WRITE_LOCK, self.conn() as c:
            c.execute("UPDATE users SET nickname=?, avatar=?, avatar_color=? WHERE id=?",
                      (nick, av, color, uid))
        with self.conn() as c:
            row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        return self.public_user(dict(row))

    # ------------------------------------------------------------ 邮箱验证码
    def _smtp_conf(self) -> dict:
        return {
            "host": (self.get_setting("smtp_host", "") or "").strip(),
            "port": int(self.get_setting("smtp_port", "465") or 465),
            "user": (self.get_setting("smtp_user", "") or "").strip(),
            "pass": (self.get_setting("smtp_pass", "") or "").strip(),
            "from": (self.get_setting("smtp_from", "")
                     or self.get_setting("smtp_user", "") or "").strip(),
        }

    def smtp_ready(self) -> bool:
        c = self._smtp_conf()
        return bool(c["host"] and c["user"] and c["pass"])

    def email_allowed(self, email: str) -> bool:
        """邮箱是否允许注册。

        后台设置 `email_domain` 可限制邮箱域名（留空 = 不限），
        `email_domains` 可填一组允许的域名（逗号分隔）。
        """
        email = (email or "").strip().lower()
        if not EMAIL_RE.match(email):
            return False
        one = (self.get_setting("email_domain", "") or "").strip().lower()
        if one and not email.endswith("@" + one):
            return False
        many = (self.get_setting("email_domains", "") or "").strip().lower()
        if many:
            allow = [x.strip().lstrip("@") for x in many.replace(";", ",").split(",") if x.strip()]
            if allow and email.split("@")[-1] not in allow:
                return False
        return True

    def email_rule_text(self) -> str:
        one = (self.get_setting("email_domain", "") or "").strip()
        many = (self.get_setting("email_domains", "") or "").strip()
        if one:
            return f"仅支持 @{one} 邮箱"
        if many:
            return "仅支持：" + "、".join(
                "@" + x.strip().lstrip("@") for x in many.replace(";", ",").split(",") if x.strip())
        return "支持任意邮箱"

    def need_email_code(self) -> bool:
        """要求验证码的前提是邮件服务已配好 —— 否则会把注册整个堵死。"""
        return (self.get_setting("register_need_code", "1") == "1"
                and self.smtp_ready())

    def send_email_code(self, email: str, ip: str = "") -> dict:
        email = (email or "").strip().lower()
        if not self.email_allowed(email):
            raise HTTPException(400, self.email_rule_text())
        if self.user_by_email(email):
            raise HTTPException(409, "该邮箱已注册，直接登录即可")
        now = int(time.time())
        with self.conn() as c:
            r = c.execute("SELECT sent_at FROM email_codes WHERE email=?", (email,)).fetchone()
        if r and now - int(r["sent_at"] or 0) < 60:
            raise HTTPException(429, f"慢一点，{60 - (now - int(r['sent_at']))} 秒后可重新获取")
        code = f"{secrets.randbelow(900000) + 100000}"
        self._send_mail(email, code)
        with WRITE_LOCK, self.conn() as c:
            c.execute("INSERT INTO email_codes(email,code,expires_at,sent_at,ip,tries)"
                      " VALUES(?,?,?,?,?,0)"
                      " ON CONFLICT(email) DO UPDATE SET code=excluded.code,"
                      " expires_at=excluded.expires_at, sent_at=excluded.sent_at,"
                      " ip=excluded.ip, tries=0",
                      (email, code, now + 600, now, ip or ""))
        return {"ok": True, "expires_in": 600}

    def verify_email_code(self, email: str, code: str) -> None:
        email = (email or "").strip().lower()
        code = (code or "").strip()
        now = int(time.time())
        with self.conn() as c:
            r = c.execute("SELECT * FROM email_codes WHERE email=?", (email,)).fetchone()
        if not r:
            raise HTTPException(400, "请先点「获取验证码」")
        if int(r["expires_at"] or 0) < now:
            raise HTTPException(400, "验证码已过期，请重新获取")
        if int(r["tries"] or 0) >= 5:
            raise HTTPException(429, "验证码错误次数过多，请重新获取")
        if (r["code"] or "") != code:
            with WRITE_LOCK, self.conn() as c:
                c.execute("UPDATE email_codes SET tries=tries+1 WHERE email=?", (email,))
            raise HTTPException(400, "验证码不正确")
        with WRITE_LOCK, self.conn() as c:
            c.execute("DELETE FROM email_codes WHERE email=?", (email,))

    def _send_mail(self, to_email: str, code: str) -> None:
        c = self._smtp_conf()
        if not self.smtp_ready():
            raise HTTPException(503, "管理员还没配置邮件服务（SMTP），暂时无法发送验证码")
        site = self.get_setting("site_name", "中转站")
        html = (f'<div style="font-family:-apple-system,Segoe UI,sans-serif;padding:28px">'
                f'<h2 style="margin:0 0 12px">{site}</h2>'
                f'<p style="color:#555;margin:0 0 18px">你的注册验证码是：</p>'
                f'<div style="font-size:30px;font-weight:800;letter-spacing:.18em;'
                f'color:#f4561e">{code}</div>'
                f'<p style="color:#888;font-size:12px;margin-top:18px">'
                f'10 分钟内有效。不是本人操作请忽略这封邮件。</p></div>')
        msg = MIMEText(html, "html", "utf-8")
        msg["Subject"] = Header(f"{site} 注册验证码", "utf-8")
        msg["From"] = c["from"]
        msg["To"] = to_email
        try:
            if int(c["port"]) == 465:
                server = smtplib.SMTP_SSL(c["host"], int(c["port"]), timeout=15)
            else:
                server = smtplib.SMTP(c["host"], int(c["port"]), timeout=15)
                server.starttls()
            server.login(c["user"], c["pass"])
            server.sendmail(c["from"], [to_email], msg.as_string())
            server.quit()
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(502, f"邮件发送失败：{str(e)[:120]}")

    def register(self, email: str, password: str, ip: str = "", invite: str = "", code: str = "") -> dict:
        email = (email or "").strip().lower()
        if not self.email_allowed(email):
            raise HTTPException(400, self.email_rule_text())
        if len(password or "") < 6:
            raise HTTPException(400, "密码至少 6 位")
        if self.get_setting("register_open", "1") != "1":
            raise HTTPException(403, "站点暂停注册")
        if self.user_by_email(email):
            raise HTTPException(409, "该邮箱已注册，直接登录即可")
        # 邮件服务配好了才强制验证码；没配就跳过，避免把注册整个堵死
        if self.need_email_code():
            self.verify_email_code(email, code)
        bonus = float(self.get_setting("register_bonus", "500") or 0)
        inviter = self._find_inviter(invite)
        my_code = self._new_invite_code()
        with WRITE_LOCK, self.conn() as c:
            cur = c.execute(
                "INSERT INTO users(email,password_hash,role,balance,enabled,created_at,"
                "invite_code,invited_by,reg_ip,last_ip) VALUES(?,?,?,?,1,?,?,?,?,?)",
                (email, hash_pw(password), "user", bonus, now_str(),
                 my_code, inviter["id"] if inviter else 0, ip or "", ip or ""),
            )
            uid = cur.lastrowid
            if bonus:
                c.execute(
                    "INSERT INTO ledger(user_id,kind,amount,balance_after,ref,note,created_at)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (uid, "register", bonus, bonus, "register", "新用户见面礼", now_str()))
        self.create_key(uid, "默认密钥", "standard")
        # 新人照拿全额见面礼，不受邀请影响；奖励只加给邀请人
        if inviter:
            try:
                self._pay_invite(inviter, uid, bonus, ip)
            except Exception as e:
                import logging
                logging.getLogger("wb").warning("发放邀请奖励失败：%s", e)
        return self.login(email, password, ip)

    # ------------------------------------------------------------ 拉新
    def _new_invite_code(self) -> str:
        for _ in range(8):
            code = secrets.token_hex(3).upper()      # 6 位，好念好输
            with self.conn() as c:
                if not c.execute("SELECT 1 FROM users WHERE invite_code=?", (code,)).fetchone():
                    return code
        return secrets.token_hex(4).upper()

    def _find_inviter(self, invite: str):
        """邀请码（大小写不敏感）或邀请人 uid 都认。"""
        invite = (invite or "").strip()
        if not invite:
            return None
        with self.conn() as c:
            r = c.execute("SELECT * FROM users WHERE invite_code=?",
                          (invite.upper(),)).fetchone()
            if not r and invite.isdigit():
                r = c.execute("SELECT * FROM users WHERE id=?", (int(invite),)).fetchone()
        return dict(r) if r else None

    def _pay_invite(self, inviter: dict, new_uid: int, bonus: float, ip: str) -> dict:
        """拉新奖励（注册时）：只给固定 N 积分。

        返成不在这里 —— 改成被邀请人**充值**时再返（见 _pay_invite_recharge）。
        防小号：新号注册 IP 与邀请人的注册 IP / 最近登录 IP 相同 → 不发奖励（只留记录）。
        """
        fixed = float(self.get_setting("invite_bonus", "2") or 0)
        rr = float(self.get_setting("invite_recharge_rate", "0.3") or 0)
        same_ip = bool(ip) and ip in (inviter.get("reg_ip"), inviter.get("last_ip"))
        if same_ip:
            total = 0.0
            note = "同 IP 注册，判定为小号，未发放"
        else:
            total = round(fixed, 4)
            note = f"邀请奖励：新用户注册 +{fixed:g}（其充值后再返 {rr * 100:g}%）"
        if total > 0:
            self.add_credits(inviter["id"], total, "invite", note, str(new_uid))
        else:
            # 金额为 0 时 add_credits 会直接返回、不落账，这里手动留一条记录，
            # 方便后台看到「这条被判定成小号、没发奖励」
            with WRITE_LOCK, self.conn() as c:
                row = c.execute("SELECT balance FROM users WHERE id=?",
                                (inviter["id"],)).fetchone()
                c.execute("INSERT INTO ledger(user_id,kind,amount,balance_after,ref,note,created_at)"
                          " VALUES(?,?,?,?,?,?,?)",
                          (inviter["id"], "invite", 0, float(row["balance"] or 0) if row else 0,
                           str(new_uid), note[:160], now_str()))
        return {"credits": total, "same_ip": same_ip, "note": note}

    def _pay_invite_recharge(self, uid: int, amount: float, ref: str = "") -> float:
        """被邀请人充值 → 邀请人返成（比例默认 30%）。

        被邀请人**拿到的是全额**，返的部分是额外发给邀请人的，不从他那扣。
        只针对「通过邀请注册」的用户；邀请人自身的充值不返给自己。
        """
        rate = float(self.get_setting("invite_recharge_rate", "0.3") or 0)
        amount = float(amount or 0)
        if rate <= 0 or amount <= 0:
            return 0.0
        with self.conn() as c:
            u = c.execute("SELECT invited_by FROM users WHERE id=?", (uid,)).fetchone()
        inviter_id = int((u["invited_by"] if u else 0) or 0)
        if not inviter_id or inviter_id == uid:
            return 0.0
        inv = self.user_by_id(inviter_id)
        if not inv or not inv.get("enabled"):
            return 0.0
        give = round(amount * rate, 4)
        if give <= 0:
            return 0.0
        self.add_credits(inviter_id, give, "invite",
                         f"被邀请人充值返 {rate * 100:g}%（到账 {amount:g}）",
                         f"recharge:{uid}:{ref}")
        return give

    def invite_info(self, uid: int) -> dict:
        with WRITE_LOCK, self.conn() as c:
            me = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            if not me:
                raise HTTPException(404, "用户不存在")
            code = (me["invite_code"] or "").strip()
            if not code:
                code = self._new_invite_code()
                c.execute("UPDATE users SET invite_code=? WHERE id=?", (code, uid))
            invited = c.execute("SELECT COUNT(*) n FROM users WHERE invited_by=?",
                                (uid,)).fetchone()["n"]
            earned = c.execute("SELECT COALESCE(SUM(amount),0) s FROM ledger"
                               " WHERE user_id=? AND kind='invite'", (uid,)).fetchone()["s"]
            blocked = c.execute("SELECT COUNT(*) n FROM ledger WHERE user_id=? AND kind='invite'"
                                " AND note LIKE '%未发放%'", (uid,)).fetchone()["n"]
            rows = c.execute("SELECT u.email, u.created_at, l.amount, l.note FROM users u"
                             " LEFT JOIN ledger l ON l.user_id=? AND l.kind='invite'"
                             " AND l.ref = CAST(u.id AS TEXT)"
                             " WHERE u.invited_by=? ORDER BY u.id DESC LIMIT 20",
                             (uid, uid)).fetchall()
        return {
            "code": code, "invited": invited,
            "earned": round(float(earned or 0), 2),
            "blocked": blocked,
            "fixed": float(self.get_setting("invite_bonus", "2") or 0),
            "recharge_rate": float(self.get_setting("invite_recharge_rate", "0.3") or 0),
            "list": [{"email": r["email"], "at": r["created_at"],
                      "amount": round(float(r["amount"] or 0), 2),
                      "note": r["note"] or ""} for r in rows],
        }

    # ---------------------------------------------------------------- 排行榜
    BOARD_META = {
        "invite": {"name": "邀请榜", "unit": "积分", "desc": "靠拉新赚到的积分，含注册奖励与充值返佣"},
        "spend": {"name": "消耗榜", "unit": "积分", "desc": "累计花在调用上的积分，用得越多排得越高"},
        "work": {"name": "托管榜", "unit": "积分", "desc": "名下 Work 账号的积分合计，签到越勤攒得越多"},
    }

    def leaderboard(self, board: str = "invite", days: int = 0, uid: int = 0,
                    limit: int = 10) -> dict:
        """三个公开榜单。

        只输出昵称（没设昵称就掩码邮箱）、头像、数值、名次——
        不含完整邮箱、不含账号数量，避免反推号池规模。
        """
        board = board if board in self.BOARD_META else "invite"
        days = max(0, min(int(days or 0), 365))
        since = ""
        if days:
            since = (dt.datetime.now() - dt.timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")

        with self.conn() as c:
            if board == "work":
                rows = c.execute(
                    "SELECT a.owner_id AS uid,"
                    " SUM(COALESCE((SELECT cl.total_remain FROM credits_log cl"
                    "               WHERE cl.account_id=a.id ORDER BY cl.id DESC LIMIT 1),0)) AS amt"
                    " FROM accounts a WHERE COALESCE(a.owner_id,0) > 0"
                    " GROUP BY a.owner_id").fetchall()
            else:
                kind = "invite" if board == "invite" else "usage"
                sql = ("SELECT user_id AS uid, SUM(" +
                       ("amount" if kind == "invite" else "-amount") +
                       ") AS amt FROM ledger WHERE kind=?"
                       + (" AND created_at>=?" if since else "") +
                       " GROUP BY user_id")
                rows = c.execute(sql, (kind, since) if since else (kind,)).fetchall()

            board_map = {int(r["uid"]): float(r["amt"] or 0) for r in rows if r["uid"]}
            # 补齐用户资料
            ids = list(board_map.keys())
            users = {}
            if ids:
                q = ("SELECT id,email,nickname,avatar,avatar_color FROM users WHERE id IN ("
                     + ",".join("?" * len(ids)) + ")")
                for u in c.execute(q, ids).fetchall():
                    users[int(u["id"])] = dict(u)

        ordered = sorted(board_map.items(), key=lambda kv: (-kv[1], kv[0]))
        ordered = [(u, v) for u, v in ordered if v > 0]

        def _item(rank: int, u: int, v: float) -> dict:
            info = users.get(u) or {}
            nick = (info.get("nickname") or "").strip()
            mail = info.get("email") or ""
            return {
                "rank": rank,
                "uid": u,
                "name": nick or (mask_email(mail) if mail else f"用户{u}"),
                "avatar": info.get("avatar") or "",
                "avatar_color": info.get("avatar_color") or "",
                "initial": (nick or mail or "U")[:1].upper(),
                "value": round(v, 2),
                "is_me": u == int(uid or 0),
            }

        top = [_item(i + 1, u, v) for i, (u, v) in enumerate(ordered[:limit])]
        my_rank, my_value = 0, round(board_map.get(int(uid or 0), 0.0), 2)
        for i, (u, v) in enumerate(ordered, 1):
            if u == int(uid or 0):
                my_rank = i
                break
        meta = self.BOARD_META[board]
        return {"board": board, "name": meta["name"], "unit": meta["unit"],
                "desc": meta["desc"], "days": days, "list": top,
                "me": {"rank": my_rank, "value": my_value},
                "total_players": len(ordered)}

    def login(self, email: str, password: str, ip: str = "") -> dict:
        email = (email or "").strip().lower()
        # 允许只输账号部分（如 admin），自动补成站内邮箱
        if email and "@" not in email:
            default_dom = (self.admin_email or "").split("@")[-1] or "qq.com"
            email = email + "@" + default_dom
        if self._rate_limited(ip):
            raise HTTPException(429, "尝试过于频繁，请稍后再试")
        u = self.user_by_email(email)
        if not u or not verify_pw(password or "", u["password_hash"]):
            self._mark_attempt(ip)
            raise HTTPException(401, "邮箱或密码错误")
        if not u.get("enabled"):
            raise HTTPException(403, "账号已被禁用，请联系管理员")
        token = secrets.token_urlsafe(36)
        exp = int(time.time()) + SESSION_DAYS * 86400
        with self.conn() as c:
            c.execute("DELETE FROM sessions WHERE user_id=? AND expires_at<?", (u["id"], int(time.time())))
            c.execute("INSERT INTO sessions(token,user_id,created_at,expires_at,ip) VALUES(?,?,?,?,?)",
                      (token, u["id"], now_str(), exp, ip))
            c.execute("UPDATE users SET last_login_at=?, last_ip=? WHERE id=?",
                      (now_str(), ip or "", u["id"]))
        return {"token": token, "user": self.public_user(self.user_by_id(u["id"]))}

    def _rate_limited(self, ip: str) -> bool:
        n, ts = self._attempts.get(ip, (0, 0.0))
        if time.time() - ts > 60:
            self._attempts[ip] = (0, time.time())
            return False
        return n >= 12

    def _mark_attempt(self, ip: str):
        n, ts = self._attempts.get(ip, (0, 0.0))
        if time.time() - ts > 60:
            n, ts = 0, time.time()
        self._attempts[ip] = (n + 1, ts)

    def logout(self, token: str):
        with self.conn() as c:
            c.execute("DELETE FROM sessions WHERE token=?", (token,))

    def user_from_session(self, token: str) -> Optional[dict]:
        if not token:
            return None
        with self.conn() as c:
            r = c.execute("SELECT * FROM sessions WHERE token=?", (token,)).fetchone()
            if not r:
                return None
            if int(r["expires_at"] or 0) < int(time.time()):
                c.execute("DELETE FROM sessions WHERE token=?", (token,))
                return None
            u = c.execute("SELECT * FROM users WHERE id=?", (r["user_id"],)).fetchone()
            if not u or not u["enabled"]:
                return None
            return dict(u)

    def change_password(self, uid: int, old: str, new: str):
        u = self.user_by_id(uid)
        if not u or not verify_pw(old or "", u["password_hash"]):
            raise HTTPException(400, "原密码错误")
        if len(new or "") < 6:
            raise HTTPException(400, "新密码至少 6 位")
        with self.conn() as c:
            c.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_pw(new), uid))
            c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))

    def admin_set_password(self, uid: int, new: str):
        if len(new or "") < 6:
            raise HTTPException(400, "新密码至少 6 位")
        with self.conn() as c:
            c.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_pw(new), uid))

    # ---------------------------------------------------------------- 密钥
    def create_key(self, uid: int, name: str = "", mode: str = "standard") -> dict:
        # 分组是后台可增删的动态列表，这里按库校验而不是硬编码四个
        mode = mode if self.group_exists(mode) else "standard"
        key = KEY_PREFIX + secrets.token_hex(24)
        with WRITE_LOCK, self.conn() as c:
            cur = c.execute(
                "INSERT INTO api_keys(user_id,key,name,mode,enabled,created_at) VALUES(?,?,?,?,1,?)",
                (uid, key, (name or "未命名密钥")[:40], mode, now_str()),
            )
            kid = cur.lastrowid
        return {"id": kid, "key": key, "name": name or "未命名密钥", "mode": mode}

    def list_keys(self, uid: int) -> list:
        gnames = {g["code"]: g["name"] for g in self.groups()}
        with self.conn() as c:
            rows = c.execute("SELECT * FROM api_keys WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall()
        out = []
        for row in rows:
            r = dict(row)
            out.append({
                "id": r["id"], "key": r["key"], "masked": mask_key(r["key"]),
                "name": r["name"], "mode": r.get("mode") or "standard",
                "mode_label": gnames.get(r.get("mode") or "standard",
                                          KEY_MODE_LABEL.get(r.get("mode") or "standard", "标准分组")),
                "enabled": bool(r["enabled"]), "created_at": r["created_at"],
                "last_used_at": r.get("last_used_at"),
                "total_calls": r.get("total_calls") or 0,
                "total_cost": round(r.get("total_cost") or 0, 4),
            })
        return out

    def delete_key(self, uid: int, kid: int, is_admin: bool = False):
        with self.conn() as c:
            r = c.execute("SELECT user_id FROM api_keys WHERE id=?", (kid,)).fetchone()
            if not r:
                raise HTTPException(404, "密钥不存在")
            if not is_admin and r["user_id"] != uid:
                raise HTTPException(403, "无权操作该密钥")
            c.execute("DELETE FROM api_keys WHERE id=?", (kid,))

    def toggle_key(self, uid: int, kid: int, is_admin: bool = False) -> bool:
        with self.conn() as c:
            r = c.execute("SELECT * FROM api_keys WHERE id=?", (kid,)).fetchone()
            if not r:
                raise HTTPException(404, "密钥不存在")
            if not is_admin and r["user_id"] != uid:
                raise HTTPException(403, "无权操作该密钥")
            new = 0 if r["enabled"] else 1
            c.execute("UPDATE api_keys SET enabled=? WHERE id=?", (new, kid))
            return bool(new)

    def set_key_mode(self, uid: int, kid: int, mode: str, is_admin: bool = False) -> str:
        """改密钥分组，立刻生效（下一次调用就按新分组走，不用重建密钥）。"""
        mode = mode if self.group_exists(mode) else "standard"
        with WRITE_LOCK, self.conn() as c:
            r = c.execute("SELECT * FROM api_keys WHERE id=?", (kid,)).fetchone()
            if not r:
                raise HTTPException(404, "密钥不存在")
            if not is_admin and r["user_id"] != uid:
                raise HTTPException(403, "无权操作该密钥")
            c.execute("UPDATE api_keys SET mode=? WHERE id=?", (mode, kid))
        return mode

    def auth_key(self, bearer: str) -> Optional[dict]:
        """校验 API Key，返回 {user_id, key_id, mode, balance, role, email}。"""
        if not bearer:
            return None
        key = bearer[7:].strip() if bearer.lower().startswith("bearer ") else bearer.strip()
        if not key.startswith(KEY_PREFIX):
            return None
        with self.conn() as c:
            r = c.execute("SELECT * FROM api_keys WHERE key=?", (key,)).fetchone()
            if not r or not r["enabled"]:
                return None
            u = c.execute("SELECT * FROM users WHERE id=?", (r["user_id"],)).fetchone()
            if not u or not u["enabled"]:
                return None
            return {"user_id": u["id"], "key_id": r["id"],
                    "mode": r["mode"] or "standard",
                    "balance": float(u["balance"] or 0),
                    "role": u["role"] or "user", "email": u["email"],
                    "key_name": r["name"] or ""}

    # ---------------------------------------------------------------- 计费
    # ---------------------------------------------------------------- 分组
    def groups(self) -> list:
        """所有分组的当前配置（名称、倍率、限流、类型、提示词）。分组数量不限，后台可增删。"""
        with self.conn() as c:
            rows = c.execute("SELECT * FROM model_groups ORDER BY sort, code").fetchall()
        out = []
        for r in rows:
            mode = r["code"]
            keys = r.keys()
            out.append({
                "code": mode,
                "name": r["name"] or KEY_MODE_LABEL.get(mode, mode),
                "rate": round(float(r["rate"] if r["rate"] is not None else 1.0), 4),
                "rpm": int(r["rpm"] or 0),
                "concurrency": int(r["concurrency"] or 0),
                "charge": r["charge"] or "balance",
                "note": r["note"] or "",
                "system_prompt": r["system_prompt"] or "",
                # kind=pool 走账号池 / kind=local 走本机模型
                "kind": (r["kind"] if "kind" in keys else None) or "pool",
                "hidden": bool(r["hidden"]) if "hidden" in keys else False,
                "visible_role": (r["visible_role"] if "visible_role" in keys else None) or "all",
            })
        return out

    def group(self, code: str) -> dict:
        for g in self.groups():
            if g["code"] == code:
                return g
        return {"code": code, "name": KEY_MODE_LABEL.get(code, code), "rate": 1.0,
                "rpm": 0, "concurrency": 0, "charge": "balance", "note": "",
                "kind": "pool", "hidden": False, "visible_role": "all",
                "system_prompt": ""}

    def group_rate(self, code: str) -> float:
        return float(self.group(code).get("rate") or 1.0)

    def group_exists(self, code: str) -> bool:
        """分组是否真实存在（后台可增删，调用前要确认分组还在）。"""
        if not code:
            return False
        try:
            with self.conn() as c:
                return c.execute("SELECT 1 FROM model_groups WHERE code=?",
                                 (code,)).fetchone() is not None
        except Exception:
            return code in ("standard", "work", "local", "local_unlimited")

    def group_codes(self) -> list:
        return [g["code"] for g in self.groups()]

    def visible_groups(self, role: str = "user") -> list:
        """按角色过滤分组：hidden 的不下发；visible_role=vip 只给管理员；=admin 只给管理员。

        普通用户默认能看到全部分组（visible_role=all）。
        """
        out = []
        is_admin = (role or "").lower() == "admin"
        for g in self.groups():
            if g.get("hidden"):
                continue
            vr = g.get("visible_role") or "all"
            if vr == "admin" and not is_admin:
                continue
            if vr == "vip" and not is_admin:
                continue
            out.append(g)
        return out

    def group_kind(self, code: str) -> str:
        """分组类型：pool（账号池）/ local（本机模型）。"""
        g = self.group(code)
        return g.get("kind") or "pool"

    def is_local_group(self, code: str) -> bool:
        return self.group_kind(code) == "local"

    def create_group(self, code: str, **kw) -> dict:
        """后台新增一个自定义分组。"""
        c0 = (code or "").strip().lower()
        if not re.match(r"^[a-z0-9_]{2,24}$", c0):
            raise HTTPException(400, "分组 code 只能是小写字母、数字、下划线，2-24 位")
        with self.conn() as c:
            if c.execute("SELECT 1 FROM model_groups WHERE code=?", (c0,)).fetchone():
                raise HTTPException(400, f"分组 {c0} 已存在")
            c.execute("SELECT COALESCE(MAX(sort),0) FROM model_groups")
            nxt = c.execute("SELECT COALESCE(MAX(sort),0)+1 FROM model_groups").fetchone()[0]
            name = (kw.get("name") or c0)[:20]
            c.execute("INSERT INTO model_groups(code,name,rate,rpm,concurrency,charge,note,"
                      "sort,system_prompt,kind,hidden,visible_role,updated_at)"
                      " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (c0, name, float(kw.get("rate") or 1.0), int(kw.get("rpm") or 0),
                       int(kw.get("concurrency") or 0), kw.get("charge") or "balance",
                       (kw.get("note") or "")[:120], nxt,
                       (kw.get("system_prompt") or "")[:4000],
                       kw.get("kind") or "pool", 1 if kw.get("hidden") else 0,
                       kw.get("visible_role") or "all", now_str()))
        # 分组可用模型：默认给全部（后台可再勾选）
        models = kw.get("models")
        if models:
            self.set_group_models(c0, models)
        else:
            with self.conn() as c:
                for mid in self.all_model_ids():
                    c.execute("INSERT OR IGNORE INTO group_models(code,model,enabled)"
                              " VALUES(?,?,1)", (c0, mid))
        return self.group(c0)

    def delete_group(self, code: str) -> dict:
        """删除分组（内置四个分组禁止删除，避免把站点唯一入口删掉）。"""
        if code in ("standard", "work", "local", "local_unlimited"):
            raise HTTPException(400, "内置分组不可删除，可以在后台改它的名称与参数")
        with WRITE_LOCK, self.conn() as c:
            n = c.execute("SELECT COUNT(*) FROM api_keys WHERE mode=?", (code,)).fetchone()[0]
            if n:
                raise HTTPException(400, f"还有 {n} 把密钥在用这个分组，先把密钥切走再删")
            c.execute("DELETE FROM model_groups WHERE code=?", (code,))
            c.execute("DELETE FROM group_models WHERE code=?", (code,))
        return {"ok": True, "code": code}

    def update_group(self, code: str, **kw) -> dict:
        allowed = {}
        if "name" in kw:
            name = (kw.get("name") or "").strip()
            if not (1 <= len(name) <= 20):
                raise HTTPException(400, "分组名请控制在 1-20 个字")
            allowed["name"] = name
        if "rate" in kw:
            try:
                rate = float(kw["rate"])
            except Exception:
                raise HTTPException(400, "倍率必须是数字")
            if not (0 <= rate <= 100):
                raise HTTPException(400, "倍率范围 0 ~ 100")
            allowed["rate"] = round(rate, 4)
        for k in ("rpm", "concurrency"):
            if k in kw:
                try:
                    allowed[k] = max(0, int(kw[k]))
                except Exception:
                    raise HTTPException(400, f"{k} 必须是整数")
        if "note" in kw:
            allowed["note"] = (kw.get("note") or "")[:120]
        if "system_prompt" in kw:
            allowed["system_prompt"] = (kw.get("system_prompt") or "")[:4000]
        if "kind" in kw:
            kind = (kw.get("kind") or "pool").strip()
            if kind not in ("pool", "local"):
                raise HTTPException(400, "分组类型只能是 pool（账号池）或 local（本机模型）")
            allowed["kind"] = kind
        if "hidden" in kw:
            allowed["hidden"] = 1 if kw["hidden"] else 0
        if "visible_role" in kw:
            vr = (kw.get("visible_role") or "all").strip()
            if vr not in ("all", "admin", "vip"):
                raise HTTPException(400, "可见范围只能是 all / admin / vip")
            allowed["visible_role"] = vr
        if allowed:
            allowed["updated_at"] = now_str()
            keys = ", ".join(f"{k}=?" for k in allowed)
            with self.conn() as c:
                c.execute(f"UPDATE model_groups SET {keys} WHERE code=?",
                          list(allowed.values()) + [code])
        return self.group(code)

    def price_of(self, model: str) -> float:
        """返回倍率（积分 / 千 Token）。"""
        try:
            with self.conn() as c:
                r = c.execute("SELECT price FROM model_prices WHERE model=?", (model,)).fetchone()
                if r is not None:
                    return float(r["price"] or 0)
        except Exception:
            pass
        m = catalog.MODEL_BY_ID.get(model)
        return float(m["mult"]) if m else 1.0

    def can_afford(self, ident: dict, model: str) -> bool:
        mult = self.price_of(model)
        if mult <= 0:
            return True
        return float(ident.get("balance") or 0) > 0.0001

    def charge(self, user_id: int, key_id: int, model: str, mode: str, channel: str,
               account_id, ptok: int, ctok: int, status: str, latency_ms: int,
               detail: str = "", waive: bool = False, ttft_ms: int = 0,
               rate: float = 1.0) -> tuple:
        """扣费并写日志，返回 (余额, 本次花费)。失败不计费。

        waive=True：Work 分组用自己绑定的账号，额度由那个账号自己的积分承担，
        不从站内余额扣（仍记一条 0 成本的调用日志，方便看用量）。
        """
        mult = self.price_of(model) * max(0.0, float(rate or 1.0))
        tokens = int(ptok or 0) + int(ctok or 0)
        cost = 0.0
        if status == "ok" and mult > 0 and tokens > 0 and not waive:
            cost = round(mult * tokens / 1000.0, 6)
            cost = max(0.01, cost)
        if waive and not detail:
            detail = "Work 分组 · 用自己绑定的账号，未扣站内余额"
        with WRITE_LOCK, self.conn() as c:
            u = c.execute("SELECT balance FROM users WHERE id=?", (user_id,)).fetchone()
            bal = float(u["balance"] or 0) if u else 0.0
            if cost > bal:
                cost = max(0.0, round(bal, 6))
            nb = round(bal - cost, 6)
            c.execute("UPDATE users SET balance=? WHERE id=?", (nb, user_id))
            c.execute("UPDATE api_keys SET total_calls=total_calls+1, total_cost=total_cost+?,"
                      " last_used_at=? WHERE id=?",
                      (round(cost, 6), now_str(), key_id))
            c.execute(
                "INSERT INTO usage_logs(user_id,key_id,model,mode,channel,account_id,"
                "prompt_tokens,completion_tokens,cost,status,latency_ms,ttft_ms,detail,date,created_at)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (user_id, key_id, model, mode, channel, account_id, ptok, ctok,
                 round(cost, 6), status, latency_ms, int(ttft_ms or 0),
                 (detail or "")[:300], today_str(), now_str()))
            if cost > 0:
                c.execute(
                    "INSERT INTO ledger(user_id,kind,amount,balance_after,ref,note,created_at)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (user_id, "usage", -round(cost, 6), nb, model,
                     f"{model} · {tokens} tokens", now_str()))
        return round(nb, 4), round(cost, 6)

    def add_credits(self, uid: int, amount: float, kind: str, note: str, ref: str = "") -> float:
        amount = round(float(amount or 0), 6)
        if amount == 0:
            return self.balance_of(uid)
        with WRITE_LOCK, self.conn() as c:
            u = c.execute("SELECT balance FROM users WHERE id=?", (uid,)).fetchone()
            if not u:
                raise HTTPException(404, "用户不存在")
            nb = round(float(u["balance"] or 0) + amount, 6)
            c.execute("UPDATE users SET balance=? WHERE id=?", (nb, uid))
            c.execute("INSERT INTO ledger(user_id,kind,amount,balance_after,ref,note,created_at)"
                      " VALUES(?,?,?,?,?,?,?)",
                      (uid, kind, amount, nb, ref, note[:160], now_str()))
        return nb

    def balance_of(self, uid: int) -> float:
        with self.conn() as c:
            r = c.execute("SELECT balance FROM users WHERE id=?", (uid,)).fetchone()
            return round(float(r["balance"] or 0), 4) if r else 0.0

    def user_stats(self, uid: int) -> dict:
        t = today_str()
        with self.conn() as c:
            bal = self.balance_of(uid)
            today = c.execute(
                "SELECT COUNT(*) n, COALESCE(SUM(cost),0) cost, COALESCE(SUM(prompt_tokens),0) pt,"
                " COALESCE(SUM(completion_tokens),0) ct,"
                " COALESCE(SUM(CASE WHEN status='ok' THEN 1 ELSE 0 END),0) ok"
                " FROM usage_logs WHERE user_id=? AND date=?", (uid, t)).fetchone()
            total = c.execute(
                "SELECT COUNT(*) n, COALESCE(SUM(cost),0) cost,"
                " COALESCE(SUM(prompt_tokens+completion_tokens),0) tokens"
                " FROM usage_logs WHERE user_id=?", (uid,)).fetchone()
            keys = c.execute("SELECT COUNT(*) n FROM api_keys WHERE user_id=? AND enabled=1",
                             (uid,)).fetchone()["n"]
            work = self._count_owned(uid)
            gifts = c.execute("SELECT COUNT(*) n, COALESCE(SUM(credits),0) c FROM gift_claims"
                              " WHERE user_id=?", (uid,)).fetchone()
        return {
            "balance": bal,
            "today_cost": round(today["cost"], 4), "today_calls": today["n"],
            "today_ok": today["ok"], "today_prompt": today["pt"],
            "today_completion": today["ct"], "today_tokens": today["pt"] + today["ct"],
            "total_cost": round(total["cost"], 4), "total_calls": total["n"],
            "total_tokens": total["tokens"], "keys": keys,
            "work_accounts": work,
            "gifts_claimed": gifts["n"], "gift_credits": round(gifts["c"] or 0, 2),
        }

    def series(self, uid: Optional[int] = None, days: int = 14) -> list:
        days = max(2, min(int(days or 14), 60))
        end = dt.datetime.now(TZ).date()
        start = end - dt.timedelta(days=days - 1)
        q = ("SELECT date, COUNT(*) n, COALESCE(SUM(cost),0) cost,"
             " COALESCE(SUM(prompt_tokens+completion_tokens),0) tokens,"
             " COALESCE(SUM(CASE WHEN status='ok' THEN 1 ELSE 0 END),0) ok"
             " FROM usage_logs WHERE date>=?")
        args: list = [start.isoformat()]
        if uid is not None:
            q += " AND user_id=?"
            args.append(uid)
        q += " GROUP BY date"
        with self.conn() as c:
            rows = c.execute(q, args).fetchall()
        bucket = {r["date"]: r for r in rows}
        out = []
        for i in range(days):
            d = (start + dt.timedelta(days=i)).isoformat()
            r = bucket.get(d)
            out.append({
                "date": d,
                "calls": int(r["n"]) if r else 0,
                "cost": round(float(r["cost"]), 4) if r else 0,
                "tokens": int(r["tokens"]) if r else 0,
                "ok": int(r["ok"]) if r else 0,
            })
        return out

    def user_logs(self, uid: int, limit: int = 50, offset: int = 0,
                  date: str = "", model: str = "", status: str = "", mode: str = "") -> dict:
        where = ["user_id=?"]
        args: list = [uid]
        if date:
            where.append("date=?")
            args.append(date)
        if model:
            where.append("model=?")
            args.append(model)
        if status:
            where.append("status=?")
            args.append(status)
        if mode:
            where.append("mode=?")
            args.append(mode)
        w = " AND ".join(where)
        with self.conn() as c:
            total = c.execute(f"SELECT COUNT(*) n FROM usage_logs WHERE {w}", args).fetchone()["n"]
            rows = c.execute(
                f"SELECT * FROM usage_logs WHERE {w} ORDER BY id DESC LIMIT ? OFFSET ?",
                args + [min(max(limit, 1), 200), max(offset, 0)]).fetchall()
        return {"total": total, "logs": [self._log_row(r) for r in rows]}

    def _log_row(self, r) -> dict:
        return {
            "id": r["id"], "model": r["model"], "mode": r["mode"], "channel": r["channel"],
            "prompt_tokens": r["prompt_tokens"], "completion_tokens": r["completion_tokens"],
            "tokens": (r["prompt_tokens"] or 0) + (r["completion_tokens"] or 0),
            "cost": round(r["cost"] or 0, 4), "status": r["status"],
            "latency_ms": r["latency_ms"], "created_at": r["created_at"],
            "detail": (r["detail"] or "")[:160],
        }

    def ledger(self, uid: int, limit: int = 40) -> list:
        with self.conn() as c:
            rows = c.execute("SELECT * FROM ledger WHERE user_id=? ORDER BY id DESC LIMIT ?",
                             (uid, min(max(limit, 1), 200))).fetchall()
        return [{"id": r["id"], "kind": r["kind"], "amount": round(r["amount"], 4),
                 "balance_after": round(r["balance_after"], 4), "note": r["note"],
                 "created_at": r["created_at"]} for r in rows]

    def top_models(self, uid: Optional[int] = None, limit: int = 8) -> list:
        q = "SELECT model, COUNT(*) n, COALESCE(SUM(cost),0) cost FROM usage_logs"
        args: list = []
        if uid is not None:
            q += " WHERE user_id=?"
            args.append(uid)
        q += " GROUP BY model ORDER BY n DESC LIMIT ?"
        args.append(limit)
        with self.conn() as c:
            rows = c.execute(q, args).fetchall()
        out = []
        for r in rows:
            m = catalog.MODEL_BY_ID.get(r["model"])
            out.append({"model": r["model"], "name": m["name"] if m else r["model"],
                        "calls": r["n"], "cost": round(r["cost"], 4)})
        return out

    # ---------------------------------------------------------------- 礼包
    def gift_state(self, uid: int) -> dict:
        with self.conn() as c:
            rows = c.execute("SELECT gift_id, status, platform_account, created_at"
                             " FROM gift_claims WHERE user_id=?", (uid,)).fetchall()
            overrides = {r["gift_id"]: dict(r) for r in
                         c.execute("SELECT * FROM gift_overrides").fetchall()}
        claimed = {r["gift_id"]: r["created_at"] for r in rows if (r["status"] or "claimed") == "claimed"}
        pending = {r["gift_id"]: r["created_at"] for r in rows if (r["status"] or "") == "pending"}
        items, total_bonus, got_bonus = [], 0, 0
        for g in catalog.GIFTS:
            o = overrides.get(g["id"]) or {}
            bonus = float(o.get("bonus") if o.get("bonus") is not None else g["bonus"])
            enabled = bool(o.get("enabled", 1))
            total_bonus += bonus
            is_claimed = g["id"] in claimed
            if is_claimed:
                got_bonus += bonus
            items.append({
                **{k: g[k] for k in ("id", "platform", "mark", "title", "sub", "value",
                                     "value_note", "claim", "serial", "tag", "colors", "ink",
                                     "url", "steps", "note")},
                "bonus": bonus,
                "enabled": enabled,
                "claimed": is_claimed,
                "claimed_at": claimed.get(g["id"]),
                "pending": g["id"] in pending,
                "pending_at": pending.get(g["id"]),
                "needs_work": g["claim"] == "work",
                "work_bound": self._count_owned(uid) > 0,
            })
        return {"gifts": items, "progress": {
            "total": len(items), "claimed": len(claimed), "pending": len(pending),
            "bonus_total": round(total_bonus, 2), "bonus_claimed": round(got_bonus, 2),
        }}

    def claim_gift(self, uid: int, gid: str, platform_account: str = "",
                   note: str = "") -> dict:
        """领取礼包。

        work 类（绑定本站 Work 账号）——校验通过即到账；
        其余平台卡必须提交「你在该平台的注册账号」，进待审核，站主核对后才发站内积分。
        """
        g = catalog.GIFT_BY_ID.get(gid)
        if not g:
            raise HTTPException(404, "礼包不存在")
        with self.conn() as c:
            o = c.execute("SELECT * FROM gift_overrides WHERE gift_id=?", (gid,)).fetchone()
            r = c.execute("SELECT * FROM gift_claims WHERE user_id=? AND gift_id=?",
                          (uid, gid)).fetchone()
        if o and not o["enabled"]:
            raise HTTPException(400, "该礼包已下架")
        if r and (r["status"] or "claimed") == "claimed":
            raise HTTPException(409, "这张卡已经领过了")
        if r and (r["status"] or "") == "pending":
            raise HTTPException(409, "这张卡已经在审核中，等站主核对")
        auto = g["claim"] == "work"
        if auto and self._count_owned(uid) <= 0:
            raise HTTPException(400, "先在「Work 模式」绑定一个 WorkBuddy 账号，再来领这张卡")
        acct = (platform_account or "").strip()
        if not auto and not acct:
            raise HTTPException(400, f"先在 {g['platform']} 注册并登录，把你在该平台的账号"
                                     f"（手机号或邮箱）填进来才能领取")
        bonus = float(o["bonus"] if o and o["bonus"] is not None else g["bonus"])
        now = now_str()
        status = "claimed" if auto else "pending"
        with WRITE_LOCK, self.conn() as c:
            if r:
                c.execute(
                    "UPDATE gift_claims SET credits=?, status=?, detail=?, platform_account=?,"
                    " note=?, reviewed_at=NULL, created_at=? WHERE id=?",
                    (bonus, status, g["claim"], acct, (note or "")[:400], now, r["id"]))
            else:
                c.execute(
                    "INSERT INTO gift_claims(user_id,gift_id,credits,status,detail,"
                    "platform_account,note,created_at) VALUES(?,?,?,?,?,?,?,?)",
                    (uid, gid, bonus, status, g["claim"], acct, (note or "")[:400], now))
        if not auto:
            return {"ok": True, "status": "pending", "gift_id": gid, "credits": 0,
                    "balance": None, "platform_account": acct,
                    "message": f"已提交，站主核对 {g['platform']} 账号后到账（+{bonus:g} 积分）",
                    "claimed_at": now}
        nb = self.add_credits(uid, bonus, "gift", f"新人礼包 · {g['platform']} {g['title']}", gid)
        return {"ok": True, "status": "claimed", "gift_id": gid, "credits": bonus,
                "balance": nb, "claimed_at": now, "url": g["url"], "steps": g["steps"]}

    # ---------------------------------------------------------------- 管理：礼包审核
    def gift_claims(self, status: str = "pending", limit: int = 100) -> list:
        q = ("SELECT gc.*, u.email FROM gift_claims gc"
             " LEFT JOIN users u ON u.id=gc.user_id")
        args: list = []
        if status:
            q += " WHERE gc.status=?"
            args.append(status)
        q += " ORDER BY gc.id DESC LIMIT ?"
        args.append(min(max(int(limit), 1), 500))
        with self.conn() as c:
            rows = c.execute(q, args).fetchall()
        out = []
        for r in rows:
            g = catalog.GIFT_BY_ID.get(r["gift_id"]) or {}
            out.append({"id": r["id"], "user_id": r["user_id"], "email": r["email"],
                        "gift_id": r["gift_id"], "platform": g.get("platform") or r["gift_id"],
                        "title": g.get("title") or "", "credits": float(r["credits"] or 0),
                        "status": r["status"], "platform_account": r["platform_account"] or "",
                        "note": r["note"] or "", "created_at": r["created_at"],
                        "reviewed_at": r["reviewed_at"]})
        return out

    def review_gift_claim(self, cid: int, approve: bool) -> dict:
        with self.conn() as c:
            r = c.execute("SELECT * FROM gift_claims WHERE id=?", (cid,)).fetchone()
        if not r:
            raise HTTPException(404, "记录不存在")
        if (r["status"] or "") != "pending":
            raise HTTPException(409, "这条记录不是待审核状态")
        g = catalog.GIFT_BY_ID.get(r["gift_id"]) or {}
        if not approve:
            with WRITE_LOCK, self.conn() as c:
                c.execute("UPDATE gift_claims SET status='rejected', reviewed_at=? WHERE id=?",
                          (now_str(), cid))
            return {"ok": True, "status": "rejected"}
        nb = self.add_credits(int(r["user_id"]), float(r["credits"] or 0), "gift",
                              f"新人礼包 · {g.get('platform', r['gift_id'])} {g.get('title', '')}",
                              r["gift_id"])
        with WRITE_LOCK, self.conn() as c:
            c.execute("UPDATE gift_claims SET status='claimed', reviewed_at=? WHERE id=?",
                      (now_str(), cid))
        return {"ok": True, "status": "claimed", "balance": nb,
                "credits": float(r["credits"] or 0)}

    def _count_owned(self, uid: int) -> int:
        try:
            with self.conn() as c:
                return c.execute("SELECT COUNT(*) n FROM accounts WHERE owner_id=?",
                                 (uid,)).fetchone()["n"]
        except Exception:
            return 0

    # ---------------------------------------------------------------- 充值
    def gen_codes(self, count: int, credits: float, batch: str = "", note: str = "") -> list:
        count = max(1, min(int(count or 1), 500))
        credits = float(credits or 0)
        out = []
        with WRITE_LOCK, self.conn() as c:
            for _ in range(count):
                code = "WB-" + secrets.token_hex(8).upper()
                c.execute(
                    "INSERT INTO recharge_codes(code,credits,batch,created_at,note) VALUES(?,?,?,?,?)",
                    (code, credits, batch or today_str(), now_str(), note))
                out.append(code)
        return out

    def list_codes(self, limit: int = 300) -> list:
        with self.conn() as c:
            rows = c.execute("SELECT * FROM recharge_codes ORDER BY id DESC LIMIT ?",
                             (min(max(limit, 1), 1000),)).fetchall()
        return [{
            "id": r["id"], "code": r["code"], "credits": r["credits"], "batch": r["batch"],
            "used_by": r["used_by"], "used_at": r["used_at"], "created_at": r["created_at"],
            "note": r["note"], "used": bool(r["used_by"]),
        } for r in rows]

    def redeem(self, uid: int, code: str) -> dict:
        code = (code or "").strip().upper()
        if not code:
            raise HTTPException(400, "请输入兑换码")
        with WRITE_LOCK, self.conn() as c:
            r = c.execute("SELECT * FROM recharge_codes WHERE code=?", (code,)).fetchone()
            if not r:
                raise HTTPException(400, "兑换码无效")
            if r["used_by"]:
                raise HTTPException(400, "该兑换码已被使用")
            c.execute("UPDATE recharge_codes SET used_by=?, used_at=? WHERE id=?",
                      (uid, now_str(), r["id"]))
        credited = float(r["credits"] or 0)
        nb = self.add_credits(uid, credited, "redeem",
                              f"兑换码 {code}", code)
        # 被邀请人充值 → 给邀请人返成（被邀请人拿全额，不受影响）
        try:
            self._pay_invite_recharge(uid, credited, f"redeem:{code}")
        except Exception as e:
            import logging
            logging.getLogger("wb").warning("充值返佣失败：%s", e)
        return {"credits": r["credits"], "balance": nb}

    def create_order(self, uid: int, plan_id: str) -> dict:
        plan = catalog.PLAN_BY_ID.get(plan_id)
        if not plan:
            raise HTTPException(404, "套餐不存在")
        with WRITE_LOCK, self.conn() as c:
            cur = c.execute(
                "INSERT INTO orders(user_id,plan_id,amount,credits,bonus,status,created_at,note)"
                " VALUES(?,?,?,?,?,?,?,?)",
                (uid, plan_id, plan["price"], plan["credits"], plan["bonus"], "pending",
                 now_str(), "等待管理员确认"))
            oid = cur.lastrowid
        return {"id": oid, "plan_id": plan_id, "amount": plan["price"],
                "credits": plan["credits"], "bonus": plan["bonus"], "status": "pending",
                "created_at": now_str()}

    def list_orders(self, uid: Optional[int] = None, limit: int = 50) -> list:
        q = "SELECT o.*, u.email FROM orders o LEFT JOIN users u ON u.id=o.user_id"
        args: list = []
        if uid is not None:
            q += " WHERE o.user_id=?"
            args.append(uid)
        q += " ORDER BY o.id DESC LIMIT ?"
        args.append(min(max(limit, 1), 300))
        with self.conn() as c:
            rows = c.execute(q, args).fetchall()
        return [{"id": r["id"], "user_id": r["user_id"], "email": mask_email(r["email"] or ""),
                 "plan_id": r["plan_id"], "amount": r["amount"], "credits": r["credits"],
                 "bonus": r["bonus"], "status": r["status"], "created_at": r["created_at"],
                 "paid_at": r["paid_at"], "note": r["note"]} for r in rows]

    def pay_order(self, oid: int) -> dict:
        with WRITE_LOCK, self.conn() as c:
            r = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
            if not r:
                raise HTTPException(404, "订单不存在")
            if r["status"] == "paid":
                raise HTTPException(400, "订单已支付")
            c.execute("UPDATE orders SET status='paid', paid_at=?, note=? WHERE id=?",
                      (now_str(), "管理员已确认", oid))
        total = float(r["credits"] or 0) + float(r["bonus"] or 0)
        nb = self.add_credits(r["user_id"], total, "order",
                              f"充值 {r['plan_id']} · ¥{r['amount']}", f"order:{oid}")
        try:
            self._pay_invite_recharge(r["user_id"], total, f"order:{oid}")
        except Exception as e:
            import logging
            logging.getLogger("wb").warning("充值返佣失败：%s", e)
        return {"ok": True, "credits": total, "balance": nb}

    # ---------------------------------------------------------------- 渠道
    def channels(self) -> list:
        with self.conn() as c:
            rows = c.execute("SELECT * FROM channels ORDER BY rowid").fetchall()
        out = []
        for r in rows:
            code = r["code"]
            t = today_str()
            try:
                with self.conn() as c:
                    u = c.execute(
                        "SELECT COUNT(*) n, COALESCE(SUM(CASE WHEN status='ok' THEN 1 ELSE 0 END),0) ok,"
                        " COALESCE(AVG(latency_ms),0) lat, COALESCE(SUM(cost),0) cost"
                        " FROM usage_logs WHERE channel=? AND date=?", (code, t)).fetchone()
                    last = c.execute(
                        "SELECT created_at, status, detail FROM usage_logs WHERE channel=?"
                        " ORDER BY id DESC LIMIT 1", (code,)).fetchone()
            except Exception:
                u = {"n": 0, "ok": 0, "lat": 0, "cost": 0}
                last = None
            out.append({
                "code": code, "name": r["name"], "kind": r["kind"],
                "base_url": r["base_url"], "enabled": bool(r["enabled"]), "note": r["note"],
                "today_calls": u["n"], "today_ok": u["ok"], "today_cost": round(u["cost"], 4),
                "success_rate": round(u["ok"] / u["n"] * 100, 1) if u["n"] else None,
                "avg_latency": int(u["lat"] or 0),
                "last_at": last["created_at"] if last else None,
                "last_status": last["status"] if last else None,
                "last_detail": (last["detail"] or "")[:120] if last else None,
            })
        return out

    def update_channel(self, code: str, **kw):
        allowed = {k: v for k, v in kw.items() if k in ("name", "enabled", "note", "base_url")}
        if "enabled" in allowed:
            allowed["enabled"] = 1 if allowed["enabled"] else 0
        if not allowed:
            return
        allowed["updated_at"] = now_str()
        keys = ", ".join(f"{k}=?" for k in allowed)
        with self.conn() as c:
            c.execute(f"UPDATE channels SET {keys} WHERE code=?",
                      list(allowed.values()) + [code])

    # ---------------------------------------------------------------- 公告
    def list_announcements(self, active_only: bool = True) -> list:
        q = "SELECT * FROM announcements"
        if active_only:
            q += " WHERE active=1"
        q += " ORDER BY id DESC LIMIT 20"
        with self.conn() as c:
            rows = c.execute(q).fetchall()
        return [{"id": r["id"], "title": r["title"], "body": r["body"],
                 "level": r["level"], "active": bool(r["active"]),
                 "created_at": r["created_at"]} for r in rows]

    def add_announcement(self, title: str, body: str, level: str = "info") -> int:
        with self.conn() as c:
            cur = c.execute(
                "INSERT INTO announcements(title,body,level,active,created_at) VALUES(?,?,?,1,?)",
                (title or "公告", body or "", level or "info", now_str()))
            return cur.lastrowid

    def del_announcement(self, aid: int):
        with self.conn() as c:
            c.execute("DELETE FROM announcements WHERE id=?", (aid,))

    # ---------------------------------------------------------------- 模型
    def model_meta(self, model: str) -> dict:
        """模型的完整元数据（数据库优先，catalog 兜底）。

        这样后台新增的自定义模型也能被 /v1/models、模型广场、别名解析共用同一份定义。
        """
        mid = (model or "").strip()
        if not mid:
            return {}
        try:
            with self.conn() as c:
                r = c.execute("SELECT * FROM model_prices WHERE model=?", (mid,)).fetchone()
        except Exception:
            r = None
        builtin = (catalog.MODEL_BY_ID.get(mid) or {})
        if r is None:
            if not builtin:
                return {}
            return {
                "id": mid, "name": builtin.get("name") or mid,
                "vendor": builtin.get("vendor") or "自定义",
                "mult": float(builtin.get("mult") or 0),
                "tier": builtin.get("tier") or "chat",
                "ctx": builtin.get("ctx") or "128K",
                "tag": builtin.get("tag") or "",
                "desc": builtin.get("desc") or "",
                "color": builtin.get("color") or "#64748b",
                "upstream": list(builtin.get("upstream") or [mid]),
                "local": bool(builtin.get("local")),
                "endpoint": builtin.get("endpoint") or "",
                "ref_price": 0.0, "builtin": True,
            }
        # upstream 存在库里就用库的，否则用 catalog 的
        ups = r["upstream"] if "upstream" in r.keys() else ""
        upstream = [x.strip() for x in (ups or "").split(",") if x.strip()]
        if not upstream:
            upstream = list(builtin.get("upstream") or [mid])
        is_local = bool(r["is_local"]) if "is_local" in r.keys() else bool(builtin.get("local"))
        endpoint = (r["endpoint"] if "endpoint" in r.keys() else "") or builtin.get("endpoint") or ""
        # 本地判定要稳：DB 的 is_local 可能是老库遗留的 0，但 endpoint 指向本机
        # 就一定是本地模型；反之 catalog 标了 local 也认。
        if not is_local and (endpoint.startswith("http://127.0.0.1")
                              or endpoint.startswith("http://localhost")
                              or endpoint in catalog.LOCAL_ENDPOINTS):
            is_local = True
        if not is_local and builtin.get("local"):
            is_local = True
        return {
            "id": mid,
            "name": (r["display_name"] or builtin.get("name") or mid),
            "vendor": (r["vendor"] if "vendor" in r.keys() else "") or builtin.get("vendor") or "自定义",
            "mult": round(float(r["price"] or 0), 4),
            "tier": builtin.get("tier") or "chat",
            "ctx": (r["ctx"] if "ctx" in r.keys() else "") or builtin.get("ctx") or "128K",
            "tag": (r["tag"] if "tag" in r.keys() else "") or builtin.get("tag") or "",
            "desc": (r["desc"] if "desc" in r.keys() else "") or builtin.get("desc") or "",
            "color": builtin.get("color") or "#64748b",
            "upstream": upstream,
            "local": is_local,
            "endpoint": endpoint,
            "ref_price": round(float(r["ref_price"] or 0), 2),
            "builtin": bool(builtin),
        }

    def list_models(self, only_visible: bool = True) -> list:
        q = "SELECT * FROM model_prices"
        if only_visible:
            q += " WHERE visible=1 AND enabled=1"
        with self.conn() as c:
            rows = c.execute(q).fetchall()
        out = []
        for r in rows:
            meta = self.model_meta(r["model"])
            if not meta:
                continue
            out.append({
                "model": r["model"],
                "name": meta["name"],
                "vendor": meta["vendor"],
                "mult": meta["mult"],
                "tier": meta["tier"],
                "ctx": meta["ctx"],
                "tag": meta["tag"],
                "desc": meta["desc"],
                "color": meta["color"],
                "ref_price": meta["ref_price"],
                "free": meta["mult"] == 0,
                "local": meta["local"],
                "upstream": meta["upstream"],
                "endpoint": meta["endpoint"],
                "enabled": bool(r["enabled"]), "visible": bool(r["visible"]),
                "builtin": meta["builtin"],
            })
        order = {m["id"]: i for i, m in enumerate(catalog.MODELS)}
        out.sort(key=lambda x: order.get(x["model"], 999))
        return out

    def all_model_ids(self) -> set:
        with self.conn() as c:
            return {r["model"] for r in c.execute("SELECT model FROM model_prices")}

    def upsert_model(self, model: str, **kw) -> dict:
        """新增或更新一个模型（后台自定义模型用）。"""
        mid = (model or "").strip()
        if not mid:
            raise HTTPException(400, "模型 id 不能为空")
        if not re.match(r"^[A-Za-z0-9._\-/]{1,64}$", mid):
            raise HTTPException(400, "模型 id 只能包含字母、数字、点、下划线、横线和斜杠")
        with WRITE_LOCK, self.conn() as c:
            old = c.execute("SELECT * FROM model_prices WHERE model=?", (mid,)).fetchone()
            if old is None:
                c.execute("INSERT INTO model_prices(model,display_name,type,price,enabled,"
                          "visible,updated_at) VALUES(?,?,?,?,1,1,?)",
                          (mid, kw.get("name") or mid, "chat",
                           float(kw.get("price") or 0), now_str()))
                old = c.execute("SELECT * FROM model_prices WHERE model=?", (mid,)).fetchone()
            fields, vals = [], []
            if "name" in kw:
                fields.append("display_name=?"); vals.append((kw.get("name") or mid)[:80])
            if "price" in kw:
                fields.append("price=?"); vals.append(round(float(kw["price"] or 0), 4))
            if "enabled" in kw:
                fields.append("enabled=?"); vals.append(1 if kw["enabled"] else 0)
            if "visible" in kw:
                fields.append("visible=?"); vals.append(1 if kw["visible"] else 0)
            if "upstream" in kw:
                up = kw["upstream"]
                if isinstance(up, list):
                    up = ",".join(str(x).strip() for x in up if str(x).strip())
                fields.append("upstream=?"); vals.append((up or "")[:400])
            if "vendor" in kw:
                fields.append("vendor=?"); vals.append((kw.get("vendor") or "")[:60])
            if "ctx" in kw:
                fields.append("ctx=?"); vals.append((kw.get("ctx") or "")[:40])
            if "tag" in kw:
                fields.append("tag=?"); vals.append((kw.get("tag") or "")[:40])
            if "desc" in kw:
                fields.append("desc=?"); vals.append((kw.get("desc") or "")[:600])
            if "is_local" in kw:
                fields.append("is_local=?"); vals.append(1 if kw["is_local"] else 0)
            if "endpoint" in kw:
                fields.append("endpoint=?"); vals.append((kw.get("endpoint") or "")[:80])
            if "ref_price" in kw:
                fields.append("ref_price=?"); vals.append(round(float(kw["ref_price"] or 0), 2))
            if fields:
                fields.append("updated_at=?"); vals.append(now_str())
                vals.append(mid)
                c.execute(f"UPDATE model_prices SET {', '.join(fields)} WHERE model=?", vals)
        return self.model_meta(mid)

    def delete_model(self, model: str) -> dict:
        mid = (model or "").strip()
        with WRITE_LOCK, self.conn() as c:
            c.execute("DELETE FROM model_prices WHERE model=?", (mid,))
            c.execute("DELETE FROM group_models WHERE model=?", (mid,))
            c.execute("DELETE FROM model_aliases WHERE model=?", (mid,))
        return {"ok": True, "model": mid}

    # ---------------------------------------------------------------- 模型别名
    def list_aliases(self) -> list:
        with self.conn() as c:
            return [dict(r) for r in c.execute(
                "SELECT alias, model FROM model_aliases ORDER BY alias")]

    def set_alias(self, alias: str, model: str) -> dict:
        a = (alias or "").strip().lower()
        if not a:
            raise HTTPException(400, "别名不能为空")
        if not re.match(r"^[A-Za-z0-9._\-/]{1,64}$", a):
            raise HTTPException(400, "别名只能包含字母、数字、点、下划线、横线和斜杠")
        m = (model or "").strip()
        if m not in self.all_model_ids():
            raise HTTPException(400, f"目标模型 {m} 不存在")
        with WRITE_LOCK, self.conn() as c:
            c.execute("INSERT INTO model_aliases(alias,model,updated_at) VALUES(?,?,?)"
                      " ON CONFLICT(alias) DO UPDATE SET model=excluded.model,"
                      " updated_at=excluded.updated_at", (a, m, now_str()))
        return {"ok": True, "alias": a, "model": m}

    def delete_alias(self, alias: str) -> dict:
        with WRITE_LOCK, self.conn() as c:
            c.execute("DELETE FROM model_aliases WHERE alias=?", ((alias or "").strip().lower(),))
        return {"ok": True}

    def alias_map(self) -> dict:
        try:
            with self.conn() as c:
                return {r["alias"]: r["model"] for r in
                        c.execute("SELECT alias, model FROM model_aliases")}
        except Exception:
            return {}


    # ---------------------------------------------------------------- 分组 ↔ 模型
    def group_model_ids(self, code: str) -> set:
        with self.conn() as c:
            rows = c.execute("SELECT model FROM group_models WHERE code=? AND enabled=1",
                             (code,)).fetchall()
        return {r["model"] for r in rows}

    def models_for_group(self, code: str) -> list:
        """该分组能用的模型（同时受后台 visible/enabled 控制）。"""
        ids = self.group_model_ids(code)
        if not ids:
            # 没配过就按分组类型兜底，避免分组直接空掉
            local = self.is_local_group(code)
            return [m for m in self.list_models(True) if bool(m.get("local")) == local]
        return [m for m in self.list_models(True) if m["model"] in ids]

    def group_models_map(self) -> dict:
        """后台用：每个分组当前勾选的模型 id 列表。"""
        with self.conn() as c:
            rows = c.execute("SELECT code, model, enabled FROM group_models").fetchall()
        out = {}
        for r in rows:
            if r["enabled"]:
                out.setdefault(r["code"], []).append(r["model"])
        return out

    def set_group_models(self, code: str, models: list) -> list:
        known = self.all_model_ids()
        keep = [m for m in (models or []) if m in known]
        with WRITE_LOCK, self.conn() as c:
            c.execute("DELETE FROM group_models WHERE code=?", (code,))
            for m in keep:
                c.execute("INSERT OR IGNORE INTO group_models(code,model,enabled) VALUES(?,?,1)",
                          (code, m))
        return keep

    def prices(self) -> dict:
        """价格矩阵：每个模型在它可用分组下的实际倍率 + 官方参考价。"""
        groups = self.groups()
        rate_map = {g["code"]: float(g["rate"] or 1.0) for g in groups}
        # 每个模型实际能用哪些分组：看 group_models 勾选关系
        gmap = self.group_models_map()
        out = []
        for m in self.list_models(True):
            is_local = bool(m.get("local"))
            base = float(m["mult"] or 0)
            codes = [c for c, ids in gmap.items() if m["model"] in ids] or []
            if not codes:
                codes = [g["code"] for g in groups
                         if (g.get("kind") == "local") == is_local]
            out.append({
                "model": m["model"], "name": m["name"], "vendor": m["vendor"],
                "tag": m.get("tag") or "", "local": is_local,
                "base": round(base, 4),
                "ref_price": round(float(m.get("ref_price") or 0), 2),
                "groups": codes,
                "prices": {c: round(base * rate_map.get(c, 1.0), 4) for c in codes},
            })
        try:
            cpy = float(self.get_setting("credit_per_yuan", "10") or 10)
        except Exception:
            cpy = 10.0
        return {"groups": groups, "models": out, "unit": "积分/千Token",
                "credit_per_yuan": cpy if cpy > 0 else 10.0}

    def model_available(self, model: str) -> bool:
        """模型当前是否可调用：后台下架（visible/enabled 任一为 0）的直接判不可用。"""
        try:
            with self.conn() as c:
                r = c.execute("SELECT visible, enabled FROM model_prices WHERE model=?",
                              (model,)).fetchone()
                if r is None:
                    return model in catalog.MODEL_BY_ID
                return bool(r["visible"]) and bool(r["enabled"])
        except Exception:
            return True

    def update_model(self, model: str, **kw):
        allowed = {k: v for k, v in kw.items()
                   if k in ("price", "enabled", "visible", "ref_price")}
        if not allowed:
            return
        if "enabled" in allowed:
            allowed["enabled"] = 1 if allowed["enabled"] else 0
        if "visible" in allowed:
            allowed["visible"] = 1 if allowed["visible"] else 0
        allowed["updated_at"] = now_str()
        keys = ", ".join(f"{k}=?" for k in allowed)
        with self.conn() as c:
            c.execute(f"UPDATE model_prices SET {keys} WHERE model=?",
                      list(allowed.values()) + [model])

    def scale_models(self, factor: float) -> dict:
        """把所有模型倍率整体乘以一个系数（改充值比例后用来一键回到同量级）。"""
        try:
            f = float(factor)
        except Exception:
            raise HTTPException(400, "系数必须是数字")
        if not (0.0001 <= f <= 1000):
            raise HTTPException(400, "系数范围 0.0001 ~ 1000")
        with WRITE_LOCK, self.conn() as c:
            rows = c.execute("SELECT model, price FROM model_prices").fetchall()
            for r in rows:
                newp = round(float(r["price"] or 0) * f, 4)
                c.execute("UPDATE model_prices SET price=?, updated_at=? WHERE model=?",
                          (newp, now_str(), r["model"]))
        return {"ok": True, "factor": f, "count": len(rows)}

    def reset_models(self):
        with self.conn() as c:
            c.execute("DELETE FROM model_prices")
        self._seed()

    # ---------------------------------------------------------------- 设置
    def get_setting(self, key: str, default: str = "") -> str:
        try:
            with self.conn() as c:
                r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
                return r["value"] if r else default
        except Exception:
            return default

    def set_setting(self, key: str, value: str):
        with self.conn() as c:
            c.execute("INSERT INTO settings(key,value) VALUES(?,?)"
                      " ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))

    def public_settings(self) -> dict:
        return {
            "site_name": self.get_setting("site_name", self.site_name),
            "slogan": self.get_setting("site_slogan", catalog.SITE["slogan"]),
            "register_open": self.get_setting("register_open", "1") == "1",
            "register_bonus": float(self.get_setting("register_bonus", "500") or 0),
            "need_email_code": self.need_email_code(),
            "notice": self.get_setting("notice", ""),
            "work_auto": self.get_setting("work_auto", "1") == "1",
        }

    # ---------------------------------------------------------------- 管理
    def list_users(self, q: str = "", limit: int = 200) -> list:
        sql = "SELECT * FROM users"
        args: list = []
        if q:
            sql += " WHERE email LIKE ?"
            args.append(f"%{q}%")
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(min(max(limit, 1), 500))
        with self.conn() as c:
            rows = c.execute(sql, args).fetchall()
        out = []
        for r in rows:
            st = self.user_stats(r["id"])
            out.append({
                "id": r["id"], "email": r["email"], "role": r["role"],
                "balance": round(r["balance"] or 0, 4), "enabled": bool(r["enabled"]),
                "created_at": r["created_at"], "last_login_at": r["last_login_at"],
                "today_cost": st["today_cost"], "total_cost": st["total_cost"],
                "total_calls": st["total_calls"], "work_accounts": st["work_accounts"],
                "gifts_claimed": st["gifts_claimed"], "note": r["note"],
            })
        return out

    def admin_update_user(self, uid: int, **kw):
        allowed = {k: v for k, v in kw.items() if k in ("role", "enabled", "note")}
        if "enabled" in allowed:
            allowed["enabled"] = 1 if allowed["enabled"] else 0
        if "role" in allowed and allowed["role"] not in ("user", "admin"):
            allowed.pop("role")
        if not allowed:
            return
        keys = ", ".join(f"{k}=?" for k in allowed)
        with self.conn() as c:
            c.execute(f"UPDATE users SET {keys} WHERE id=?", list(allowed.values()) + [uid])

    def admin_set_balance(self, uid: int, balance: float, note: str = "管理员调整"):
        with WRITE_LOCK, self.conn() as c:
            u = c.execute("SELECT balance FROM users WHERE id=?", (uid,)).fetchone()
            if not u:
                raise HTTPException(404, "用户不存在")
            old = float(u["balance"] or 0)
            nb = round(float(balance), 6)
            c.execute("UPDATE users SET balance=? WHERE id=?", (nb, uid))
            c.execute("INSERT INTO ledger(user_id,kind,amount,balance_after,ref,note,created_at)"
                      " VALUES(?,?,?,?,?,?,?)",
                      (uid, "admin", round(nb - old, 6), nb, "admin", note, now_str()))
        return nb

    def admin_stats(self) -> dict:
        t = today_str()
        with self.conn() as c:
            users = c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
            keys = c.execute("SELECT COUNT(*) n FROM api_keys WHERE enabled=1").fetchone()["n"]
            today = c.execute(
                "SELECT COUNT(*) n, COALESCE(SUM(cost),0) cost,"
                " COALESCE(SUM(CASE WHEN status='ok' THEN 1 ELSE 0 END),0) ok"
                " FROM usage_logs WHERE date=?", (t,)).fetchone()
            total = c.execute("SELECT COUNT(*) n, COALESCE(SUM(cost),0) cost FROM usage_logs").fetchone()
            codes = c.execute(
                "SELECT COUNT(*) n, COALESCE(SUM(CASE WHEN used_by IS NULL THEN 1 ELSE 0 END),0) unused"
                " FROM recharge_codes").fetchone()
            pending = c.execute("SELECT COUNT(*) n FROM orders WHERE status='pending'").fetchone()["n"]
            gifts = c.execute("SELECT COUNT(*) n FROM gift_claims").fetchone()["n"]
            work = self._count_all_accounts()
        return {
            "users": users, "keys": keys,
            "today_calls": today["n"], "today_ok": today["ok"],
            "today_cost": round(today["cost"], 4),
            "total_calls": total["n"], "total_cost": round(total["cost"], 4),
            "codes": codes["n"], "codes_unused": codes["unused"],
            "orders_pending": pending, "gifts_claimed": gifts, "work_accounts": work,
        }

    def _count_all_accounts(self) -> int:
        try:
            with self.conn() as c:
                return c.execute("SELECT COUNT(*) n FROM accounts").fetchone()["n"]
        except Exception:
            return 0

    def recent_usage(self, limit: int = 20) -> list:
        with self.conn() as c:
            rows = c.execute(
                "SELECT l.*, u.email FROM usage_logs l LEFT JOIN users u ON u.id=l.user_id"
                " ORDER BY l.id DESC LIMIT ?", (min(max(limit, 1), 200),)).fetchall()
        out = []
        for r in rows:
            d = self._log_row(r)
            d["email"] = mask_email(r["email"] or "")
            d["user_id"] = r["user_id"]
            out.append(d)
        return out

    def all_logs(self, limit: int = 100, offset: int = 0, status: str = "",
                 q: str = "") -> dict:
        where, args = [], []
        if status:
            where.append("l.status=?")
            args.append(status)
        if q:
            where.append("(u.email LIKE ? OR l.model LIKE ?)")
            args += [f"%{q}%", f"%{q}%"]
        w = (" WHERE " + " AND ".join(where)) if where else ""
        with self.conn() as c:
            total = c.execute(f"SELECT COUNT(*) n FROM usage_logs l LEFT JOIN users u"
                              f" ON u.id=l.user_id{w}", args).fetchone()["n"]
            rows = c.execute(
                f"SELECT l.*, u.email FROM usage_logs l LEFT JOIN users u ON u.id=l.user_id{w}"
                f" ORDER BY l.id DESC LIMIT ? OFFSET ?",
                args + [min(max(limit, 1), 300), max(offset, 0)]).fetchall()
        out = []
        for r in rows:
            d = self._log_row(r)
            d["email"] = mask_email(r["email"] or "")
            out.append(d)
        return {"total": total, "logs": out}

    # ---------------------------------------------------------------- 统计分析
    def usage_stats(self, days: int = 7, group: str = "", model: str = "") -> dict:
        """用量趋势 + 多维分布：调用数、token、消耗、成功率、延迟。

        其它中转站后台都有的「用量看板」所需数据，一次算完给前端。
        """
        days = max(1, min(int(days or 7), 90))
        since = (dt.datetime.now(TZ) - dt.timedelta(days=days - 1)).strftime("%Y-%m-%d 00:00:00")
        where = ["l.created_at>=?"]
        args = [since]
        if group:
            where.append("l.mode=?"); args.append(group)
        if model:
            where.append("l.model=?"); args.append(model)
        w = " WHERE " + " AND ".join(where)
        with self.conn() as c:
            daily = c.execute(
                f"SELECT substr(l.created_at,1,10) d, COUNT(*) n,"
                f" SUM(COALESCE(l.prompt_tokens,0)) pt, SUM(COALESCE(l.completion_tokens,0)) ct,"
                f" SUM(COALESCE(l.cost,0)) cost, AVG(COALESCE(l.latency_ms,0)) lat"
                f" FROM usage_logs l{w} GROUP BY d ORDER BY d", args).fetchall()
            by_model = c.execute(
                f"SELECT l.model m, COUNT(*) n, SUM(COALESCE(l.cost,0)) cost,"
                f" SUM(COALESCE(l.prompt_tokens,0))+SUM(COALESCE(l.completion_tokens,0)) tok,"
                f" SUM(CASE WHEN l.status='ok' THEN 1 ELSE 0 END) ok"
                f" FROM usage_logs l{w} GROUP BY m ORDER BY n DESC LIMIT 40", args).fetchall()
            by_group = c.execute(
                f"SELECT l.mode g, COUNT(*) n, SUM(COALESCE(l.cost,0)) cost"
                f" FROM usage_logs l{w} GROUP BY g ORDER BY n DESC", args).fetchall()
            tot = c.execute(
                f"SELECT COUNT(*) n, SUM(COALESCE(l.cost,0)) cost,"
                f" SUM(COALESCE(l.prompt_tokens,0)) pt, SUM(COALESCE(l.completion_tokens,0)) ct,"
                f" SUM(CASE WHEN l.status='ok' THEN 1 ELSE 0 END) ok,"
                f" AVG(COALESCE(l.latency_ms,0)) lat, AVG(COALESCE(l.ttft_ms,0)) ttft"
                f" FROM usage_logs l{w}", args).fetchone()
            users = c.execute(
                f"SELECT COUNT(DISTINCT l.user_id) n FROM usage_logs l{w}", args).fetchone()
        total = int(tot["n"] or 0)
        okc = int(tot["ok"] or 0)
        return {
            "days": days,
            "total_calls": total,
            "total_cost": round(float(tot["cost"] or 0), 4),
            "prompt_tokens": int(tot["pt"] or 0),
            "completion_tokens": int(tot["ct"] or 0),
            "active_users": int(users["n"] or 0),
            "success_rate": round(okc / total * 100, 2) if total else 0,
            "avg_latency_ms": int(tot["lat"] or 0),
            "avg_ttft_ms": int(tot["ttft"] or 0),
            "daily": [{
                "date": r["d"], "calls": int(r["n"] or 0),
                "prompt_tokens": int(r["pt"] or 0),
                "completion_tokens": int(r["ct"] or 0),
                "cost": round(float(r["cost"] or 0), 4),
                "avg_latency_ms": int(r["lat"] or 0),
            } for r in daily],
            "by_model": [{
                "model": r["m"], "calls": int(r["n"] or 0),
                "cost": round(float(r["cost"] or 0), 4), "tokens": int(r["tok"] or 0),
                "success_rate": round(int(r["ok"] or 0) / int(r["n"] or 1) * 100, 2),
            } for r in by_model],
            "by_group": [{
                "group": r["g"], "calls": int(r["n"] or 0),
                "cost": round(float(r["cost"] or 0), 4),
            } for r in by_group],
        }

    def model_health(self) -> list:
        """模型健康度：成功率、平均耗时、首字延迟、最近一次调用时间。"""
        since = (dt.datetime.now(TZ) - dt.timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
        with self.conn() as c:
            rows = c.execute(
                "SELECT model, COUNT(*) n,"
                " SUM(CASE WHEN status='ok' THEN 1 ELSE 0 END) ok,"
                " AVG(COALESCE(latency_ms,0)) lat, AVG(COALESCE(ttft_ms,0)) ttft,"
                " MAX(created_at) last_at"
                " FROM usage_logs WHERE created_at>=? GROUP BY model ORDER BY n DESC",
                (since,)).fetchall()
            # 每个模型是否在售
            live = {m["model"]: m for m in self.list_models(False)}
        out = []
        for r in rows:
            m = live.get(r["model"]) or {}
            n = int(r["n"] or 0)
            out.append({
                "model": r["model"],
                "name": m.get("name") or r["model"],
                "vendor": m.get("vendor") or "",
                "calls": n,
                "success_rate": round(int(r["ok"] or 0) / n * 100, 2) if n else 0,
                "avg_latency_ms": int(r["lat"] or 0),
                "avg_ttft_ms": int(r["ttft"] or 0),
                "last_used": r["last_at"] or "",
                "listed": bool(m.get("enabled")),
                "visible": bool(m.get("visible")),
            })
        return out

    # ---------------------------------------------------------------- 提示词模板
    def list_prompts(self) -> list:
        with self.conn() as c:
            return [dict(r) for r in c.execute(
                "SELECT id,name,content,builtin,sort,created_at FROM prompt_templates"
                " ORDER BY sort, id")]

    def save_prompt(self, name: str, content: str, pid: int = 0) -> dict:
        name = (name or "").strip()[:60]
        content = (content or "").strip()[:4000]
        if not name:
            raise HTTPException(400, "模板名不能为空")
        with WRITE_LOCK, self.conn() as c:
            if pid:
                c.execute("UPDATE prompt_templates SET name=?, content=? WHERE id=?",
                          (name, content, int(pid)))
            else:
                c.execute("INSERT INTO prompt_templates(name,content,builtin,sort,created_at)"
                          " VALUES(?,?,0,0,?)", (name, content, now_str()))
        return {"ok": True, "prompts": self.list_prompts()}

    def delete_prompt(self, pid: int) -> dict:
        with WRITE_LOCK, self.conn() as c:
            c.execute("DELETE FROM prompt_templates WHERE id=? AND builtin=0", (int(pid),))
        return {"ok": True, "prompts": self.list_prompts()}

    # ---------------------------------------------------------------- 密钥模型白名单
    def key_model_limits(self, kid: int) -> list:
        with self.conn() as c:
            return [r["model"] for r in c.execute(
                "SELECT model FROM key_model_limits WHERE key_id=? ORDER BY model",
                (int(kid or 0),))]

    def set_key_model_limits(self, kid: int, models: list) -> list:
        known = self.all_model_ids()
        keep = [m for m in (models or []) if m in known]
        with WRITE_LOCK, self.conn() as c:
            c.execute("DELETE FROM key_model_limits WHERE key_id=?", (int(kid or 0),))
            for m in keep:
                c.execute("INSERT OR IGNORE INTO key_model_limits(key_id,model) VALUES(?,?)",
                          (int(kid or 0), m))
        return keep

    # ---------------------------------------------------------------- 用户限流
    def user_limit(self, uid: int) -> dict:
        with self.conn() as c:
            r = c.execute("SELECT * FROM user_limits WHERE user_id=?",
                          (int(uid or 0),)).fetchone()
        if not r:
            return {"user_id": int(uid or 0), "rpm": 0, "daily_quota": 0, "note": ""}
        return {"user_id": r["user_id"], "rpm": int(r["rpm"] or 0),
                "daily_quota": round(float(r["daily_quota"] or 0), 4),
                "note": r["note"] or ""}

    def set_user_limit(self, uid: int, rpm: int = 0, daily_quota: float = 0,
                       note: str = "") -> dict:
        with WRITE_LOCK, self.conn() as c:
            c.execute("INSERT INTO user_limits(user_id,rpm,daily_quota,note,updated_at)"
                      " VALUES(?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET"
                      " rpm=excluded.rpm, daily_quota=excluded.daily_quota,"
                      " note=excluded.note, updated_at=excluded.updated_at",
                      (int(uid or 0), max(0, int(rpm or 0)),
                       round(float(daily_quota or 0), 4), (note or "")[:200], now_str()))
        return self.user_limit(uid)

    def user_daily_used(self, uid: int) -> float:
        """今天该用户已消耗的积分（用于日配额判断）。"""
        today = today_str()
        with self.conn() as c:
            r = c.execute("SELECT SUM(COALESCE(cost,0)) s FROM usage_logs"
                          " WHERE user_id=? AND date=? AND status='ok'",
                          (int(uid or 0), today)).fetchone()
        return round(float(r["s"] or 0), 4)

    def work_runs(self, uid: Optional[int] = None, limit: int = 30) -> list:
        q = "SELECT * FROM work_runs"
        args: list = []
        if uid is not None:
            q += " WHERE user_id=?"
            args.append(uid)
        q += " ORDER BY id DESC LIMIT ?"
        args.append(min(max(limit, 1), 200))
        with self.conn() as c:
            rows = c.execute(q, args).fetchall()
        return [{**dict(r), "ok": bool(r["ok"])} for r in rows]

    def log_work_run(self, uid: int, account_id, label: str, credits: float,
                     ok: bool, summary: str):
        with WRITE_LOCK, self.conn() as c:
            c.execute(
                "INSERT INTO work_runs(user_id,account_id,label,credits,ok,summary,created_at)"
                " VALUES(?,?,?,?,?,?,?)",
                (uid, account_id, label, round(float(credits or 0), 4), 1 if ok else 0,
                 (summary or "")[:500], now_str()))

    # ---------------------------------------------------------------- 管理：礼包
    def gift_admin(self) -> list:
        with self.conn() as c:
            overrides = {r["gift_id"]: dict(r) for r in
                         c.execute("SELECT * FROM gift_overrides").fetchall()}
            counts = {r["gift_id"]: dict(r) for r in c.execute(
                "SELECT gift_id,"
                " SUM(CASE WHEN status='claimed' THEN 1 ELSE 0 END) n,"
                " COALESCE(SUM(CASE WHEN status='claimed' THEN credits ELSE 0 END),0) c,"
                " SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) pnd"
                " FROM gift_claims GROUP BY gift_id").fetchall()}
        out = []
        for g in catalog.GIFTS:
            o = overrides.get(g["id"]) or {}
            c = counts.get(g["id"]) or {}
            out.append({
                "id": g["id"], "platform": g["platform"], "title": g["title"],
                "value": g["value"], "claim": g["claim"], "tag": g["tag"],
                "bonus": float(o["bonus"] if o.get("bonus") is not None else g["bonus"]),
                "enabled": bool(o.get("enabled", 1)),
                "claims": c.get("n", 0), "credits": round(c.get("c", 0), 2),
                "pending": c.get("pnd", 0),
            })
        return out

    def update_gift(self, gid: str, bonus: Optional[float], enabled: Optional[bool]):
        if gid not in catalog.GIFT_BY_ID:
            raise HTTPException(404, "礼包不存在")
        with self.conn() as c:
            r = c.execute("SELECT * FROM gift_overrides WHERE gift_id=?", (gid,)).fetchone()
            if not r:
                c.execute("INSERT INTO gift_overrides(gift_id,bonus,enabled) VALUES(?,?,?)",
                          (gid, bonus, 1 if enabled is None or enabled else 0))
            else:
                if bonus is not None:
                    c.execute("UPDATE gift_overrides SET bonus=? WHERE gift_id=?", (bonus, gid))
                if enabled is not None:
                    c.execute("UPDATE gift_overrides SET enabled=? WHERE gift_id=?",
                              (1 if enabled else 0, gid))

    # ---------------------------------------------------------------- 管理：设置
    def admin_settings(self) -> dict:
        keys = list(DEFAULT_SETTINGS.keys())
        return {k: self.get_setting(k, DEFAULT_SETTINGS[k]) for k in keys}


# ---------------------------------------------------------------- 依赖注入
def make_deps(portal: Portal):
    def _token(authorization: str | None) -> str:
        if not authorization:
            return ""
        return authorization[7:].strip() if authorization.lower().startswith("bearer ") else authorization.strip()

    def require_user(authorization: str | None = Header(default=None)) -> dict:
        tok = _token(authorization)
        # 仅保留给脚本/CI 的旧令牌旁路；站内 UI 一律走账号会话
        if portal.legacy_token and tok and hmac.compare_digest(tok, portal.legacy_token):
            u = portal.user_by_email(portal.admin_email)
            if u:
                return {**u, "legacy": True}
        u = portal.user_from_session(tok)
        if not u:
            raise HTTPException(401, "未登录或会话已过期")
        return u

    def require_admin(authorization: str | None = Header(default=None)) -> dict:
        u = require_user(authorization)
        if (u.get("role") or "user") != "admin":
            raise HTTPException(403, "需要管理员权限")
        return u

    def optional_user(authorization: str | None = Header(default=None)):
        try:
            return require_user(authorization)
        except HTTPException:
            return None

    return require_user, require_admin, optional_user


# ---------------------------------------------------------------- 路由
def build_router(portal: Portal, require_user, require_admin, optional_user=None) -> APIRouter:
    r = APIRouter()

    async def body(req: Request) -> dict:
        try:
            data = await req.json()
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    # ---------- 公开 ----------
    @r.get("/api/site")
    def site_info():
        s = portal.public_settings()
        return {
            "site": {**catalog.SITE, "name": s["site_name"], "slogan": s["slogan"]},
            "settings": s,
            "email_rule": portal.email_rule_text(),
            "announcements": portal.list_announcements(True),
            "model_count": len(catalog.MODELS),
            "gift_count": len(catalog.GIFTS),
            "faq": catalog.FAQ,
        }

    @r.get("/api/faq")
    def faq():
        return {"faq": catalog.FAQ}

    @r.post("/api/auth/register")
    async def auth_register(req: Request):
        b = await body(req)
        ip = req.client.host if req.client else ""
        return portal.register(b.get("email", ""), b.get("password", ""), ip,
                               b.get("invite", ""), b.get("code", ""))

    @r.post("/api/auth/send-code")
    async def auth_send_code(req: Request):
        """注册用的邮箱验证码。同邮箱 60 秒一次，10 分钟有效。"""
        b = await body(req)
        ip = req.client.host if req.client else ""
        return portal.send_email_code(b.get("email", ""), ip)

    @r.post("/api/auth/login")
    async def auth_login(req: Request):
        b = await body(req)
        ip = req.client.host if req.client else ""
        return portal.login(b.get("email", ""), b.get("password", ""), ip)

    @r.post("/api/auth/logout")
    async def auth_logout(authorization: str | None = Header(default=None)):
        tok = authorization[7:].strip() if authorization and authorization.lower().startswith("bearer ") else (authorization or "")
        portal.logout(tok)
        return {"ok": True}

    @r.get("/api/auth/me")
    def auth_me(u: dict = Depends(require_user)):
        return {"user": portal.public_user(u), "stats": portal.user_stats(u["id"]),
                "settings": portal.public_settings(),
                "counts": {"models": len(catalog.MODELS), "gifts": len(catalog.GIFTS)}}

    @r.post("/api/auth/password")
    async def auth_password(req: Request, u: dict = Depends(require_user)):
        b = await body(req)
        portal.change_password(u["id"], b.get("old", ""), b.get("new", ""))
        return {"ok": True}

    # ---------- 模型 / 礼包 / 套餐 ----------
    @r.get("/api/prices")
    def api_prices(u: dict = Depends(require_user)):
        """价格对比：模型基础倍率 × 各分组倍率。"""
        return portal.prices()

    @r.get("/api/models")
    def models_public(mode: str = ""):
        """mode=分组代码 时只返回该分组的模型；不传就返回全部（后台/兼容用）。

        同时带上 group_models 映射，前端可以按分组筛选模型广场。
        """
        groups = portal.groups()
        gmap = portal.group_models_map()
        if mode:
            code = mode if any(g["code"] == mode for g in groups) else "standard"
            return {"models": portal.models_for_group(code), "tiers": catalog.TIERS,
                    "mode": code, "groups": groups, "group_models": gmap}
        return {"models": portal.list_models(True), "tiers": catalog.TIERS,
                "groups": groups, "group_models": gmap}

    def _gifts_public():
        items = []
        for g in catalog.GIFTS:
            items.append({**{k: g[k] for k in ("id", "platform", "mark", "title", "sub", "value",
                                               "value_note", "claim", "serial", "tag", "colors",
                                               "ink", "url", "steps", "note")},
                          "bonus": g["bonus"], "enabled": True, "claimed": False,
                          "claimed_at": None, "needs_work": g["claim"] == "work",
                          "work_bound": False})
        return {"gifts": items, "progress": {"total": len(items), "claimed": 0,
                                             "bonus_total": sum(g["bonus"] for g in catalog.GIFTS),
                                             "bonus_claimed": 0}}

    if optional_user:
        @r.get("/api/gifts")
        def gifts(u: dict | None = Depends(optional_user)):
            return portal.gift_state(u["id"]) if u else _gifts_public()
    else:
        @r.get("/api/gifts")
        def gifts_public():
            return _gifts_public()

    @r.get("/api/plans")
    def plans():
        return {"plans": catalog.PLANS}

    # ---------- 用户 ----------
    @r.get("/api/user/dashboard")
    def user_dashboard(u: dict = Depends(require_user)):
        uid = u["id"]
        return {
            "user": portal.public_user(u),
            "stats": portal.user_stats(uid),
            "series": portal.series(uid, 14),
            "top_models": portal.top_models(uid, 6),
            "recent_logs": portal.user_logs(uid, 8)["logs"],
            "keys": portal.list_keys(uid),
            "ledger": portal.ledger(uid, 6),
            "announcements": portal.list_announcements(True),
            "orders": portal.list_orders(uid, 3),
        }

    @r.get("/api/user/series")
    def user_series(days: int = 14, u: dict = Depends(require_user)):
        return {"series": portal.series(u["id"], days)}

    @r.get("/api/user/keys")
    def user_keys(u: dict = Depends(require_user)):
        return {"keys": portal.list_keys(u["id"])}

    @r.post("/api/user/keys")
    async def user_keys_new(req: Request, u: dict = Depends(require_user)):
        b = await body(req)
        k = portal.create_key(u["id"], (b.get("name") or "").strip()[:32] or "新密钥",
                              b.get("mode") or "standard")
        return {"ok": True, "key": k}

    @r.delete("/api/user/keys/{kid}")
    def user_keys_del(kid: int, u: dict = Depends(require_user)):
        portal.delete_key(u["id"], kid, (u.get("role") == "admin"))
        return {"ok": True}

    @r.post("/api/user/keys/{kid}/toggle")
    def user_keys_toggle(kid: int, u: dict = Depends(require_user)):
        st = portal.toggle_key(u["id"], kid, (u.get("role") == "admin"))
        return {"ok": True, "enabled": st}

    @r.post("/api/user/keys/{kid}/mode")
    async def user_keys_mode(kid: int, req: Request, u: dict = Depends(require_user)):
        """实时切换密钥分组：standard（扣站内余额）/ work（用绑定账号积分）。

        改完立即生效，不需要重新生成密钥——客户端里那把 key 不用换。
        """
        b = await body(req)
        mode = portal.set_key_mode(u["id"], kid, (b.get("mode") or "").strip(),
                                   (u.get("role") == "admin"))
        return {"ok": True, "mode": mode}

    @r.get("/api/user/logs")
    def user_logs(limit: int = 50, offset: int = 0, date: str = "", model: str = "",
                  status: str = "", mode: str = "", u: dict = Depends(require_user)):
        return portal.user_logs(u["id"], limit, offset, date, model, status, mode)

    @r.get("/api/user/logs.csv")
    def user_logs_csv(date: str = "", model: str = "", status: str = "", mode: str = "",
                      u: dict = Depends(require_user)):
        """调用日志导出 CSV（其它中转站都有的对账功能）。"""
        d = portal.user_logs(u["id"], 5000, 0, date, model, status, mode)
        rows = d.get("logs") or []
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["时间", "模型", "分组", "输入Token", "输出Token", "消耗积分",
                    "耗时ms", "首字ms", "状态", "备注"])
        for x in rows:
            w.writerow([x.get("created_at") or "", x.get("model") or "",
                        x.get("mode") or "", x.get("prompt_tokens") or 0,
                        x.get("completion_tokens") or 0, x.get("cost") or 0,
                        x.get("latency_ms") or 0, x.get("ttft_ms") or 0,
                        x.get("status") or "", (x.get("detail") or "")[:120]])
        out = buf.getvalue()
        # BOM 让 Excel 正确识别 UTF-8
        data = ("\ufeff" + out).encode("utf-8")
        fname = f"wb-logs-{dt.datetime.now().strftime('%Y%m%d-%H%M')}.csv"
        return Response(content=data, media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{fname}"'})

    @r.get("/api/user/invite")
    def user_invite(u: dict = Depends(require_user)):
        """我的邀请码、已邀请人数、累计奖励。"""
        return portal.invite_info(u["id"])

    @r.post("/api/user/profile")
    async def user_profile(req: Request, u: dict = Depends(require_user)):
        """改昵称 / 头像。"""
        b = await body(req)
        return {"ok": True, "user": portal.update_profile(
            u["id"], b.get("nickname", ""), b.get("avatar", ""), b.get("avatar_color", ""))}

    @r.get("/api/leaderboard")
    def leaderboard(board: str = "invite", days: int = 0, limit: int = 10,
                    u: dict = Depends(require_user)):
        """公开榜单：邀请榜 / 消耗榜 / 托管榜。不含账号数量与完整邮箱。"""
        return portal.leaderboard(board, days, u["id"], limit)

    @r.get("/api/user/ledger")
    def user_ledger(limit: int = 40, u: dict = Depends(require_user)):
        return {"ledger": portal.ledger(u["id"], limit)}

    @r.post("/api/user/redeem")
    async def user_redeem(req: Request, u: dict = Depends(require_user)):
        b = await body(req)
        return {"ok": True, **portal.redeem(u["id"], b.get("code", ""))}

    @r.get("/api/user/orders")
    def user_orders(u: dict = Depends(require_user)):
        return {"orders": portal.list_orders(u["id"], 20)}

    @r.post("/api/user/orders")
    async def user_orders_new(req: Request, u: dict = Depends(require_user)):
        b = await body(req)
        return {"ok": True, "order": portal.create_order(u["id"], b.get("plan_id", ""))}

    @r.post("/api/user/gifts/{gid}/claim")
    async def user_gift_claim(gid: str, req: Request, u: dict = Depends(require_user)):
        try:
            b = await req.json()
        except Exception:
            b = {}
        return portal.claim_gift(u["id"], gid, b.get("platform_account", ""), b.get("note", ""))

    @r.get("/api/channels")
    def channels(u: dict = Depends(require_user)):
        chans = portal.channels()
        return {"channels": chans}

    # ---------- 管理 ----------
    @r.get("/api/admin/overview")
    def admin_overview(u: dict = Depends(require_admin)):
        return {"stats": portal.admin_stats(), "series": portal.series(None, 14),
                "top_models": portal.top_models(None, 10),
                "recent_usage": portal.recent_usage(8),
                "users": portal.list_users("", 8),
                "orders": portal.list_orders(None, 6)}

    @r.get("/api/admin/users")
    def admin_users(q: str = "", limit: int = 200, u: dict = Depends(require_admin)):
        return {"users": portal.list_users(q, limit)}

    @r.post("/api/admin/users/{uid}")
    async def admin_user_update(uid: int, req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        if "balance" in b:
            portal.admin_set_balance(uid, float(b["balance"]),
                                     b.get("note") or "管理员调整")
        kw = {}
        for k in ("role", "enabled", "note"):
            if k in b:
                kw[k] = b[k]
        if kw:
            portal.admin_update_user(uid, **kw)
        if b.get("password"):
            portal.admin_set_password(uid, str(b["password"]))
        return {"ok": True}

    # ---------- 分组（价格倍率 / 限流，后台可改） ----------
    @r.get("/api/groups")
    def user_groups(u: dict = Depends(require_user)):
        # 普通用户只拿到自己有权限看的分组（后台可设可见范围）
        return {"groups": portal.visible_groups(u.get("role") or "user")}

    @r.get("/api/admin/groups")
    def admin_groups(u: dict = Depends(require_admin)):
        return {"groups": portal.groups()}

    @r.get("/api/admin/groups/{code}/models")
    def admin_group_models(code: str, u: dict = Depends(require_admin)):
        return {"code": code, "models": sorted(portal.group_model_ids(code)),
                "all": [{"model": m["model"], "name": m["name"], "vendor": m["vendor"]}
                        for m in portal.list_models(False)]}

    @r.post("/api/admin/groups/{code}/models")
    async def admin_group_models_save(code: str, req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        ids = portal.set_group_models(code, b.get("models") or [])
        return {"ok": True, "models": sorted(ids)}

    @r.post("/api/admin/groups")
    async def admin_group_create(req: Request, u: dict = Depends(require_admin)):
        """后台新增一个自定义分组。"""
        b = await body(req)
        code = (b.get("code") or "").strip()
        g = portal.create_group(code, **{
            k: b[k] for k in ("name", "rate", "rpm", "concurrency", "charge", "note",
                              "system_prompt", "kind", "hidden", "visible_role", "models")
            if k in b})
        return {"ok": True, "group": g}

    @r.delete("/api/admin/groups/{code}")
    def admin_group_del(code: str, u: dict = Depends(require_admin)):
        return portal.delete_group(code)

    @r.post("/api/admin/groups/{code}")
    async def admin_group_save(code: str, req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        return {"ok": True, "group": portal.update_group(
            code, **{k: b[k] for k in ("name", "rate", "rpm", "concurrency", "note",
                                       "system_prompt", "kind", "hidden", "visible_role")
                     if k in b})}

    # ---------------- 模型管理（新增/编辑/删除自定义模型）
    @r.post("/api/admin/models")
    async def admin_model_create(req: Request, u: dict = Depends(require_admin)):
        """后台新增或编辑一个模型（自定义模型）。"""
        b = await body(req)
        mid = (b.get("model") or "").strip()
        meta = portal.upsert_model(mid, **{k: b[k] for k in (
            "name", "price", "enabled", "visible", "upstream", "vendor", "ctx",
            "tag", "desc", "is_local", "endpoint", "ref_price") if k in b})
        # 分组归属：可选，一次勾选多个分组
        if isinstance(b.get("groups"), list):
            for code in b["groups"]:
                if code in portal.group_codes():
                    ids = portal.group_model_ids(code)
                    ids.add(mid)
                    portal.set_group_models(code, sorted(ids))
        return {"ok": True, "model": meta}

    @r.delete("/api/admin/models/{mid}")
    def admin_model_del(mid: str, u: dict = Depends(require_admin)):
        return portal.delete_model(mid)

    # ---------------- 模型别名（重定向）
    @r.post("/api/admin/groups/{code}/prompt-preview")
    async def admin_group_prompt_preview(code: str, req: Request,
                                         u: dict = Depends(require_admin)):
        """预览某个分组提示词注入后的消息序列：确认提示词真的生效、顺序对不对。"""
        b = await body(req)
        msgs = b.get("messages") or [{"role": "user", "content": "你好"}]
        if not isinstance(msgs, list):
            msgs = [{"role": "user", "content": "你好"}]
        grp = portal.group(code)
        prompt = (grp.get("system_prompt") or "").strip()
        sys_msgs = [m for m in msgs if isinstance(m, dict) and m.get("role") == "system"]
        rest = [m for m in msgs if not (isinstance(m, dict) and m.get("role") == "system")]
        merged = ([{"role": "system", "content": prompt}] + sys_msgs + rest) if prompt else msgs
        return {"ok": True, "code": code, "name": grp.get("name"),
                "has_prompt": bool(prompt),
                "prompt": prompt,
                "before": msgs,
                "after": merged,
                "system_count": sum(1 for m in merged if isinstance(m, dict)
                                    and m.get("role") == "system")}

    # ---------------- 用量统计看板
    @r.get("/api/admin/stats")
    def admin_stats(days: int = 7, group: str = "", model: str = "",
                    u: dict = Depends(require_admin)):
        return portal.usage_stats(days, group, model)

    @r.get("/api/admin/model-health")
    def admin_model_health(u: dict = Depends(require_admin)):
        return {"models": portal.model_health()}

    # ---------------- 提示词模板库
    @r.get("/api/admin/prompts")
    def admin_prompts(u: dict = Depends(require_admin)):
        return {"prompts": portal.list_prompts()}

    @r.post("/api/admin/prompts")
    async def admin_prompt_save(req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        return portal.save_prompt(b.get("name") or "", b.get("content") or "",
                                  int(b.get("id") or 0))

    @r.delete("/api/admin/prompts/{pid}")
    def admin_prompt_del(pid: int, u: dict = Depends(require_admin)):
        return portal.delete_prompt(pid)

    # ---------------- 密钥模型白名单
    @r.get("/api/admin/keys/{kid}/models")
    def admin_key_models(kid: int, u: dict = Depends(require_admin)):
        return {"key_id": kid, "models": portal.key_model_limits(kid),
                "all": [{"model": m["model"], "name": m["name"]}
                        for m in portal.list_models(False)]}

    @r.post("/api/admin/keys/{kid}/models")
    async def admin_key_models_save(kid: int, req: Request,
                                    u: dict = Depends(require_admin)):
        b = await body(req)
        return {"ok": True, "models": portal.set_key_model_limits(kid, b.get("models") or [])}

    # ---------------- 用户限流
    @r.get("/api/admin/users/{uid}/limit")
    def admin_user_limit(uid: int, u: dict = Depends(require_admin)):
        return portal.user_limit(uid)

    @r.post("/api/admin/users/{uid}/limit")
    async def admin_user_limit_save(uid: int, req: Request,
                                     u: dict = Depends(require_admin)):
        b = await body(req)
        return {"ok": True, "limit": portal.set_user_limit(
            uid, int(b.get("rpm") or 0), float(b.get("daily_quota") or 0),
            b.get("note") or "")}

    @r.get("/api/admin/aliases")
    def admin_aliases(u: dict = Depends(require_admin)):
        return {"aliases": portal.list_aliases()}

    @r.post("/api/admin/aliases")
    async def admin_alias_save(req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        return portal.set_alias(b.get("alias") or "", b.get("model") or "")

    @r.delete("/api/admin/aliases/{alias}")
    def admin_alias_del(alias: str, u: dict = Depends(require_admin)):
        return portal.delete_alias(alias)

    @r.get("/api/admin/keys")
    def admin_keys(u: dict = Depends(require_admin)):
        with portal.conn() as c:
            rows = c.execute(
                "SELECT k.*, u.email FROM api_keys k LEFT JOIN users u ON u.id=k.user_id"
                " ORDER BY k.id DESC LIMIT 300").fetchall()
        return {"keys": [{
            "id": r["id"], "email": mask_email(r["email"] or ""), "name": r["name"],
            "masked": mask_key(r["key"]), "mode": r["mode"], "enabled": bool(r["enabled"]),
            "created_at": r["created_at"], "last_used_at": r["last_used_at"],
            "total_calls": r["total_calls"], "total_cost": round(r["total_cost"] or 0, 4),
        } for r in rows]}

    @r.delete("/api/admin/keys/{kid}")
    def admin_key_del(kid: int, u: dict = Depends(require_admin)):
        portal.delete_key(0, kid, True)
        return {"ok": True}

    @r.get("/api/admin/logs")
    def admin_logs(limit: int = 100, offset: int = 0, status: str = "", q: str = "",
                   u: dict = Depends(require_admin)):
        return portal.all_logs(limit, offset, status, q)

    @r.get("/api/admin/codes")
    def admin_codes(limit: int = 300, u: dict = Depends(require_admin)):
        return {"codes": portal.list_codes(limit)}

    @r.post("/api/admin/codes")
    async def admin_codes_new(req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        codes = portal.gen_codes(int(b.get("count") or 1), float(b.get("credits") or 0),
                                 b.get("batch") or "", b.get("note") or "")
        return {"ok": True, "codes": codes}

    @r.get("/api/admin/orders")
    def admin_orders(u: dict = Depends(require_admin)):
        return {"orders": portal.list_orders(None, 100)}

    @r.post("/api/admin/orders/{oid}/pay")
    def admin_order_pay(oid: int, u: dict = Depends(require_admin)):
        return portal.pay_order(oid)

    @r.get("/api/admin/gifts")
    def admin_gifts(u: dict = Depends(require_admin)):
        return {"gifts": portal.gift_admin()}

    @r.get("/api/admin/gift-claims")
    def admin_gift_claims(status: str = "pending", u: dict = Depends(require_admin)):
        return {"claims": portal.gift_claims(status)}

    @r.post("/api/admin/gift-claims/{cid}/review")
    async def admin_gift_review(cid: int, req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        return portal.review_gift_claim(cid, bool(b.get("approve", True)))

    @r.post("/api/admin/gifts/{gid}")
    async def admin_gift_update(gid: str, req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        portal.update_gift(gid, float(b["bonus"]) if "bonus" in b else None,
                           bool(b["enabled"]) if "enabled" in b else None)
        return {"ok": True}

    @r.get("/api/admin/models")
    def admin_models(u: dict = Depends(require_admin)):
        return {"models": portal.list_models(False)}

    @r.post("/api/admin/models/{model}")
    async def admin_model_update(model: str, req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        kw = {}
        if "price" in b:
            kw["price"] = float(b["price"])
        if "enabled" in b:
            kw["enabled"] = bool(b["enabled"])
        if "visible" in b:
            kw["visible"] = bool(b["visible"])
        portal.update_model(model, **kw)
        return {"ok": True}

    @r.post("/api/admin/models-scale")
    async def admin_models_scale(req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        return portal.scale_models(b.get("factor"))

    @r.post("/api/admin/models-reset")
    def admin_models_reset(u: dict = Depends(require_admin)):
        portal.reset_models()
        return {"ok": True}

    @r.get("/api/admin/channels")
    def admin_channels(u: dict = Depends(require_admin)):
        return {"channels": portal.channels()}

    @r.post("/api/admin/channels/{code}")
    async def admin_channel_update(code: str, req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        portal.update_channel(code, **b)
        return {"ok": True}

    @r.get("/api/admin/announcements")
    def admin_ann(u: dict = Depends(require_admin)):
        return {"announcements": portal.list_announcements(False)}

    @r.post("/api/admin/announcements")
    async def admin_ann_new(req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        aid = portal.add_announcement(b.get("title") or "公告", b.get("body") or "",
                                      b.get("level") or "info")
        return {"ok": True, "id": aid}

    @r.delete("/api/admin/announcements/{aid}")
    def admin_ann_del(aid: int, u: dict = Depends(require_admin)):
        portal.del_announcement(aid)
        return {"ok": True}

    @r.get("/api/admin/settings")
    def admin_settings(u: dict = Depends(require_admin)):
        return {"settings": portal.admin_settings()}

    @r.post("/api/admin/settings")
    async def admin_settings_set(req: Request, u: dict = Depends(require_admin)):
        b = await body(req)
        for k, v in (b.get("settings") or b).items():
            if k in DEFAULT_SETTINGS:
                portal.set_setting(k, str(v))
        return {"ok": True, "settings": portal.admin_settings()}

    return r
