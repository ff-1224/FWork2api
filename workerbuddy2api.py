#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
workerbuddy2api — WorkBuddy 每日积分自动领取 · 多账号 · 聚合 API
════════════════════════════════════════════════════════════════════════

功能
  · 每日自动签到领取积分（WorkBuddy 国内版 PC / 小程序共用「每日签到」接口）
  · 多账号同时管理：短信登录 / 直接粘贴 AT:RT 两种入库方式
  · 每账号独立签到、余额回读，失败只影响该账号，不中断整轮
  · 聚合汇总：今日领取账号数 / 总积分 / 各账号余额合计
  · REST API + 内置每日定时调度（默认北京时间 08:10，可配置）
  · 幂等：今日已签自动跳过；重复调用零副作用
  · Token 自动续期（refresh_token 永续轮换，不落盘明文日志）

实现依据（逆向 / 社区实证的官方接口）
  · 登录  : POST /v2/plugin/login/send-sms  {phone}
            POST /v2/plugin/login/token      {login_method:"phone", phone, sms_code}
  · 续期  : POST https://copilot.tencent.com/v2/plugin/auth/token/refresh
            （头：X-Refresh-Token / X-Auth-Refresh-Source:plugin / Authorization:Bearer AT）
  · 签到状态: POST /v2/billing/meter/checkin-activity-status
  · 签到  : POST /v2/billing/meter/daily-checkin
  · 余额  : POST /billing/meter/get-user-resource-summary

依赖：fastapi  uvicorn  requests   （sqlite3 / threading / zoneinfo 为标准库）
运行：
  pip install fastapi uvicorn requests
  python workerbuddy2api.py            # 默认 0.0.0.0:8000

环境变量（可选）：
  WB_API_TOKEN        若设置，所有 /api/* 需带 Authorization: Bearer <WB_API_TOKEN>
  WB_HOST / WB_PORT   监听地址与端口（默认 0.0.0.0 / 8000）
  WB_CHECKIN_HOUR     每日签到小时（默认 8）
  WB_CHECKIN_MINUTE   每日签到分钟（默认 10）
  WB_ENCRYPT_KEY      Fernet key（base64，44 字符），用于 SQLite 里令牌静态加密
  WB_DB_PATH          数据库路径（默认 ./data/wb.db）
  WB_UA_OVERRIDE      User-Agent 覆盖（默认对齐官方 5.9.3 指纹）
"""
from __future__ import annotations

import asyncio
import base64
import datetime as dt
import json
import logging
import hashlib
import hmac
import os
import re
import sqlite3
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
try:
    from zoneinfo import ZoneInfo

    TZ = ZoneInfo("Asia/Shanghai")
except Exception:  # Windows 未装 tzdata → 固定 UTC+8 兜底
    import datetime as _dt

    TZ = _dt.timezone(_dt.timedelta(hours=8))

import requests
import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import catalog

# ---------------------------------------------------------------- 常量
BASE = "https://www.workbuddy.cn"
REFRESH_URL = "https://copilot.tencent.com/v2/plugin/auth/token/refresh"
REFRESH_DOMAIN = "www.workbuddy.cn"
UA = os.environ.get("WB_UA_OVERRIDE", "WorkBuddy/5.9.3 WorkBuddy/5.9.3 CLI/2.165.0")

API_TOKEN = os.environ.get("WB_API_TOKEN", "").strip()
HOST = os.environ.get("WB_HOST", "0.0.0.0")
PORT = int(os.environ.get("WB_PORT", "8000"))
CHECKIN_HOUR = int(os.environ.get("WB_CHECKIN_HOUR", "8"))
CHECKIN_MINUTE = int(os.environ.get("WB_CHECKIN_MINUTE", "10"))
DB_PATH = Path(os.environ.get("WB_DB_PATH", str(Path(__file__).parent / "data" / "wb.db")))
ENCRYPT_KEY = os.environ.get("WB_ENCRYPT_KEY", "").strip()

log = logging.getLogger("wb2api")
log.setLevel(logging.INFO)
if not log.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    log.addHandler(_h)

# ---------------------------------------------------------------- 加密
try:
    from cryptography.fernet import Fernet

    _fernet = Fernet(ENCRYPT_KEY.encode()) if ENCRYPT_KEY else None
except Exception:  # cryptography 未安装 → 明文存储并提示
    _fernet = None
    if ENCRYPT_KEY:
        log.warning("WB_ENCRYPT_KEY 已设置但 cryptography 未安装，令牌将明文存储（pip install cryptography）")


def _enc(value: str) -> str:
    if _fernet and value:
        return _fernet.encrypt(value.encode()).decode()
    return value or ""


def _dec(value: str) -> str:
    if _fernet and value and value.startswith("gAAAA"):
        try:
            return _fernet.decrypt(value.encode()).decode()
        except Exception:
            return ""
    return value or ""


# ---------------------------------------------------------------- JWT 工具
def _jwt_claims(tok: str) -> dict:
    try:
        seg = (tok or "").split(".")
        if len(seg) != 3:
            return {}
        s = seg[1]
        s += "=" * (4 - len(s) % 4)
        d = json.loads(base64.urlsafe_b64decode(s))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def uid_of(tok: str) -> str:
    return str(_jwt_claims(tok).get("sub") or "")


def user_of(tok: str) -> str:
    return str(_jwt_claims(tok).get("preferred_username") or "").strip()


def mask_phone(p: str) -> str:
    p = str(p or "").strip()
    if len(p) == 11 and p.isdigit():
        return p[:2] + "*******" + p[-2:]
    return p or "-"


# ---------------------------------------------------------------- 数据库
class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = str(path)
        self._lock = threading.Lock()
        self._init()

    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA busy_timeout=30000")
        return c

    def _init(self):
        with self._conn() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS accounts(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    label TEXT,
                    phone TEXT,
                    access_token TEXT,
                    refresh_token TEXT,
                    uid TEXT,
                    owner_id INTEGER DEFAULT 0,
                    auto INTEGER DEFAULT 1,
                    created_at TEXT,
                    updated_at TEXT,
                    last_checkin_date TEXT,
                    last_checkin_status TEXT,
                    last_credits REAL DEFAULT 0,
                    last_streak INTEGER DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS checkin_log(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    account_id INTEGER,
                    date TEXT,
                    status TEXT,
                    credits REAL DEFAULT 0,
                    message TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS credits_log(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    account_id INTEGER,
                    date TEXT,
                    total_remain REAL DEFAULT 0,
                    detail TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS meta(
                    key TEXT PRIMARY KEY,
                    value TEXT
                );
                """
            )
            # 轻量迁移：给旧库补列
            for ddl in ("ALTER TABLE accounts ADD COLUMN owner_id INTEGER DEFAULT 0",
                        "ALTER TABLE accounts ADD COLUMN auto INTEGER DEFAULT 1"):
                try:
                    c.execute(ddl)
                except Exception:
                    pass
            c.execute("CREATE INDEX IF NOT EXISTS idx_accounts_owner ON accounts(owner_id)")

    def now(self) -> str:
        return dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")

    # --- accounts ---
    def add_account(self, label, phone, at, rt, owner_id: int = 0, auto: int = 1):
        uid = uid_of(at)
        with self._lock, self._conn() as c:
            cur = c.execute(
                "INSERT INTO accounts(label,phone,access_token,refresh_token,uid,owner_id,auto,"
                "created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (label or phone or (user_of(at) or ""), phone or "",
                 _enc(at), _enc(rt), uid, int(owner_id or 0), 1 if auto else 0,
                 self.now(), self.now()),
            )
            return cur.lastrowid

    def list_accounts(self, owner_id: int | None = None):
        with self._lock, self._conn() as c:
            if owner_id is None:
                rows = c.execute("SELECT * FROM accounts ORDER BY id").fetchall()
            else:
                rows = c.execute("SELECT * FROM accounts WHERE owner_id=? ORDER BY id",
                                 (int(owner_id),)).fetchall()
            return [dict(r) for r in rows]

    def get_account(self, aid: int):
        with self._lock, self._conn() as c:
            r = c.execute("SELECT * FROM accounts WHERE id=?", (aid,)).fetchone()
            return dict(r) if r else None

    def update_account(self, aid, **fields):
        if not fields:
            return
        keys = ", ".join(f"{k}=?" for k in fields)
        vals = list(fields.values()) + [aid]
        with self._lock, self._conn() as c:
            c.execute(f"UPDATE accounts SET {keys} WHERE id=?", vals)

    def set_tokens(self, aid, at, rt):
        with self._lock, self._conn() as c:
            c.execute(
                "UPDATE accounts SET access_token=?, refresh_token=?, updated_at=? WHERE id=?",
                (_enc(at), _enc(rt), self.now(), aid),
            )

    def mark_checkin(self, aid, status, credits, streak, date, message=""):
        with self._lock, self._conn() as c:
            c.execute(
                "UPDATE accounts SET last_checkin_date=?, last_checkin_status=?,"
                " last_credits=?, last_streak=? WHERE id=?",
                (date, status, credits, streak, aid),
            )
            c.execute(
                "INSERT INTO checkin_log(account_id,date,status,credits,message,created_at)"
                " VALUES(?,?,?,?,?,?)",
                (aid, date, status, credits, message[:400], self.now()),
            )

    def mark_credits(self, aid, total_remain, detail):
        today = dt.datetime.now(TZ).date().isoformat()
        with self._lock, self._conn() as c:
            c.execute(
                "INSERT INTO credits_log(account_id,date,total_remain,detail,created_at)"
                " VALUES(?,?,?,?,?)",
                (aid, today, total_remain, detail[:400], self.now()),
            )

    def delete_account(self, aid):
        with self._lock, self._conn() as c:
            c.execute("DELETE FROM accounts WHERE id=?", (aid,))
            c.execute("DELETE FROM checkin_log WHERE account_id=?", (aid,))
            c.execute("DELETE FROM credits_log WHERE account_id=?", (aid,))

    def recent_checkins(self, limit=60):
        with self._lock, self._conn() as c:
            rows = c.execute(
                "SELECT l.id, l.account_id, l.date, l.status, l.credits, l.message, l.created_at,"
                " a.label, a.phone FROM checkin_log l"
                " LEFT JOIN accounts a ON a.id = l.account_id"
                " ORDER BY l.id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def get_meta(self, key, default=None):
        with self._conn() as c:
            r = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
            return r["value"] if r else default

    def set_meta(self, key, value):
        with self._lock, self._conn() as c:
            c.execute(
                "INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )


store = Store(DB_PATH)

# ---------------------------------------------------------------- WorkBuddy 客户端
class WbError(Exception):
    pass


def _safe_json(r) -> dict:
    """容错取 JSON：非 JSON 响应（401/403 空体、HTML 错误页）返回 {}。"""
    try:
        d = r.json()
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def refresh_token(rt: str, at: str = "") -> tuple:
    """用 RT 换新 (AT, RT)。返回 (new_at, new_rt)；失败抛 WbError。"""
    headers = {
        "X-Refresh-Token": rt,
        "X-Auth-Refresh-Source": "plugin",
        "Content-Type": "application/json",
        "X-Request-ID": "%012x%s" % (int(time.time() * 1000), uuid.uuid4().hex[:20]),
        "X-Domain": REFRESH_DOMAIN,
    }
    at = (at or "").strip()
    if at:
        headers["Authorization"] = "Bearer " + at
        uid = uid_of(at)
        if uid:
            headers["X-User-Id"] = uid
    try:
        r = requests.post(REFRESH_URL, json={}, timeout=20, verify=False, headers=headers)
        d = _safe_json(r)
    except Exception as e:
        raise WbError(f"刷新网络异常: {e}")
    if d.get("code") == 0 and (d.get("data") or {}).get("accessToken"):
        inner = d["data"]
        return inner["accessToken"], inner.get("refreshToken") or rt
    raise WbError(f"刷新失败: {str(d.get('msg', ''))[:120]}")


def new_api(at: str) -> requests.Session:
    s = requests.Session()
    s.trust_env = False
    s.headers.update({
        "Authorization": "Bearer " + at,
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "Origin": BASE,
        "Referer": BASE + "/profile/growth-center",
        "User-Agent": UA,
        "X-User-Id": uid_of(at),
    })
    return s


def _post(s, url, body=None, retries=3, gap=1.0):
    last = None
    for i in range(1, retries + 1):
        try:
            r = s.post(url, json=body or {}, timeout=25, verify=False)
            if 500 <= r.status_code < 600 and i < retries:
                last = WbError(f"http {r.status_code}")
                time.sleep(gap * i)
                continue
            return r
        except Exception as e:
            last = WbError(str(e))
            if i < retries:
                time.sleep(gap * i)
    raise last


def _api_code_ok(code) -> bool:
    return code in (0, 200, "0", "200")


def checkin_status(s) -> dict:
    r = _post(s, BASE + "/v2/billing/meter/checkin-activity-status")
    d = _safe_json(r)
    if not (200 <= r.status_code < 300):
        raise WbError(f"签到状态 HTTP {r.status_code}")
    code = d.get("code")
    if code is not None and not _api_code_ok(code):
        raise WbError(f"签到状态: {str(d.get('msg') or code)[:120]}")
    return d.get("data") or {}


def daily_checkin(s) -> dict:
    r = _post(s, BASE + "/v2/billing/meter/daily-checkin")
    d = _safe_json(r)
    if not (200 <= r.status_code < 300):
        raise WbError(f"签到 HTTP {r.status_code}")
    code = d.get("code")
    if code is not None and not _api_code_ok(code):
        raise WbError(f"签到: {str(d.get('msg') or code)[:120]}")
    return d.get("data") or {}


def credits_summary(s) -> tuple:
    """返回 (total_remain, 明细文本)。"""
    r = _post(s, BASE + "/billing/meter/get-user-resource-summary")
    d = _safe_json(r)
    pkgs = (d.get("data") or {}).get("Packages") or []
    total = 0.0
    out = []
    for i, p in enumerate(pkgs):
        remain = float(p.get("CycleRemainCapacity", 0) or 0)
        total_f = float(p.get("CycleTotalCapacity", 0) or 0)
        used_f = float(p.get("CycleUsedCapacity", 0) or 0)
        total += remain
        name = "主套餐" if i == 0 else f"加量包{i}"
        out.append(f"{name}剩余{_clean(remain)}(共{_clean(total_f)},已用{_clean(used_f)})")
    return total, ("暂无套餐" if not out else "；".join(out))


def _clean(v) -> str:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    r = round(f, 2)
    return str(int(r)) if r == int(r) else ("%.2f" % r).rstrip("0").rstrip(".")


def _extract_credit(data: dict, before: float = 0.0) -> float:
    """从签到回执里提取到账积分（兼容多种字段名），拿不到时用余额差兜底。"""
    for key in ("credit", "credits", "reward", "reward_credit", "amount", "gain", "points", "credit_num"):
        v = data.get(key)
        if v is not None:
            try:
                return float(v)
            except (TypeError, ValueError):
                pass
    for key in ("credit", "credits"):
        v = (data.get("data") or {}).get(key)
        if v is not None:
            try:
                return float(v)
            except (TypeError, ValueError):
                pass
    return 0.0


# ---------------------------------------------------------------- 签到执行
def run_account(aid: int) -> dict:
    """对单个账号执行「续期 → 签到状态 → 签到 → 余额回读」，返回结果 dict。"""
    acct = store.get_account(aid)
    if not acct:
        return {"account_id": aid, "state": "not_found", "message": "账号不存在"}
    label = acct.get("label") or mask_phone(acct.get("phone"))
    at = _dec(acct.get("access_token") or "")
    rt = _dec(acct.get("refresh_token") or "")
    today = dt.datetime.now(TZ).date().isoformat()
    result = {"account_id": aid, "label": label, "phone": mask_phone(acct.get("phone"))}

    # 1) 续期（AT 缺失 / 7 天内到期 / 刷新尝试）
    try:
        if not at:
            at, rt = refresh_token(rt, "")
            store.set_tokens(aid, at, rt)
        else:
            claims = _jwt_claims(at)
            exp = int(claims.get("exp") or 0)
            if exp and exp - time.time() < 7 * 86400:
                try:
                    at, rt = refresh_token(rt, at)
                    store.set_tokens(aid, at, rt)
                except WbError:
                    pass  # 续期失败仍尝试用旧 AT 跑，失败再报
    except Exception as e:
        result.update({"state": "refresh_failed", "message": f"续期失败: {e}"})
        store.mark_checkin(aid, "refresh_failed", 0, 0, today, str(e))
        return result

    try:
        s = new_api(at)
    except Exception as e:
        result.update({"state": "init_failed", "message": str(e)})
        return result

    # 2) 签到状态
    try:
        st = checkin_status(s)
    except Exception as e:
        # 401 → 再续一次重试；仍失败则报错
        if "401" in str(e):
            try:
                at, rt = refresh_token(rt, at)
                store.set_tokens(aid, at, rt)
                s = new_api(at)
                st = checkin_status(s)
            except Exception as e2:
                result.update({"state": "auth_expired", "message": f"Token 失效: {e2}"})
                store.mark_checkin(aid, "auth_expired", 0, 0, today, str(e2))
                return result
        else:
            result.update({"state": "status_failed", "message": str(e)})
            store.mark_checkin(aid, "status_failed", 0, 0, today, str(e))
            return result

    streak = int(st.get("streak_days") or 0)
    result["active"] = bool(st.get("active"))
    result["today_checked_in"] = bool(st.get("today_checked_in"))
    result["streak_days"] = streak
    result["total_credits"] = st.get("total_credits")

    if not result["active"]:
        result.update({"state": "inactive", "message": "签到活动未开启/已结束"})
        store.mark_checkin(aid, "inactive", 0, streak, today, "签到活动未开启")
        return result

    if result["today_checked_in"]:
        result.update({"state": "already", "credits": 0,
                       "message": "今日已签到（幂等跳过）"})
        store.mark_checkin(aid, "already", 0, streak, today, "今日已签到")
    else:
        # 签到前余额（用于差额兜底）
        before = 0.0
        try:
            before, _ = credits_summary(s)
        except Exception:
            pass
        try:
            data = daily_checkin(s)
        except Exception as e:
            result.update({"state": "checkin_failed", "message": str(e)})
            store.mark_checkin(aid, "checkin_failed", 0, streak, today, str(e))
            return result
        gained = _extract_credit(data, before)
        # 回读确认
        try:
            after, _detail = credits_summary(s)
            if gained == 0.0 and after > before:
                gained = round(after - before, 2)
        except Exception:
            after = None
        if data.get("credit_delayed"):
            result.update({"state": "delayed", "credits": gained,
                           "message": "签到成功，积分待入账"})
            store.mark_checkin(aid, "delayed", gained, streak, today, "积分待入账")
        else:
            result.update({"state": "claimed", "credits": gained,
                           "message": f"签到成功，本次到账 {_clean(gained)} 积分"})
            store.mark_checkin(aid, "claimed", gained, streak, today,
                               f"签到成功 +{_clean(gained)}")

    # 3) 余额回读
    try:
        total, detail = credits_summary(s)
        result["balance"] = total
        result["balance_detail"] = detail
        store.mark_credits(aid, total, detail)
    except Exception as e:
        result["balance"] = None
        result["balance_detail"] = None
        result["balance_error"] = str(e)[:80]
    return result


# ---------------------------------------------------------------- 登录
def send_sms(phone: str) -> tuple:
    """发送短信验证码。返回 (ok, 提示)。"""
    try:
        r = requests.post(
            BASE + "/v2/plugin/login/send-sms",
            headers={"Content-Type": "application/json", "Origin": BASE,
                     "Referer": BASE + "/", "User-Agent": UA},
            json={"phone": phone}, timeout=20, verify=False,
        )
        d = _safe_json(r)
    except Exception as e:
        return False, f"发送异常: {e}"
    if d.get("code") == 0:
        exp = (d.get("data") or {}).get("expires_in", 300)
        return True, f"验证码已发送（有效期 {exp} 秒）"
    msg = str(d.get("msg", "未知错误"))
    low = msg.lower()
    if "频繁" in msg or "frequent" in low or "too many" in low:
        return False, f"发送过于频繁，请稍后再试（{msg}）"
    return False, f"发送失败: {msg}"


def login_confirm(phone: str, sms_code: str) -> tuple:
    """手机号+验证码登录。返回 (ok, data_or_error)。"""
    try:
        r = requests.post(
            BASE + "/v2/plugin/login/token",
            headers={"Content-Type": "application/json", "Origin": BASE,
                     "Referer": BASE + "/", "User-Agent": UA},
            json={"login_method": "phone", "phone": phone, "sms_code": sms_code},
            timeout=30, verify=False,
        )
        d = _safe_json(r)
    except Exception as e:
        return False, f"登录异常: {e}"
    if d.get("code") != 0:
        return False, f"登录失败: {str(d.get('msg', '未知错误'))[:160]}"
    data = d.get("data") or {}
    at = data.get("accessToken") or data.get("access_token") or ""
    rt = data.get("refreshToken") or data.get("refresh_token") or ""
    if not at or not rt:
        return False, "响应缺少 accessToken/refreshToken"
    return True, {"phone": phone, "access_token": at, "refresh_token": rt}


# ---------------------------------------------------------------- FastAPI
class SmsIn(BaseModel):
    phone: str = Field(..., description="11 位手机号")


class LoginIn(BaseModel):
    phone: str
    sms_code: str
    label: str | None = None


class AccountIn(BaseModel):
    phone: str | None = None
    access_token: str
    refresh_token: str | None = None
    label: str | None = None


class CheckinIn(BaseModel):
    account_ids: list[int] | None = None


def _bearer(authorization: str | None) -> str:
    if not authorization:
        return ""
    a = authorization.strip()
    return a[7:].strip() if a.lower().startswith("bearer ") else a


def require_auth(authorization: str | None = Header(default=None)):
    """兼容三种身份：旧管理令牌 / 用户会话 / 用户 API Key。"""
    tok = _bearer(authorization)
    if not tok:
        raise HTTPException(401, "缺少凭证")
    if API_TOKEN and hmac.compare_digest(tok, API_TOKEN):
        return {"role": "admin", "user_id": 0, "legacy": True, "email": "legacy-admin"}
    u = _portal.user_from_session(tok)
    if u:
        return u
    k = _portal.auth_key("Bearer " + tok)
    if k:
        return k
    raise HTTPException(401, "凭证无效或已过期")


@asynccontextmanager
async def lifespan(app: FastAPI):
    t = threading.Thread(target=_scheduler_loop, daemon=True, name="wb-scheduler")
    t.start()
    w = threading.Thread(target=_pool_watch_loop, daemon=True, name="wb-pool-watch")
    w.start()
    log.info("workerbuddy2api 启动：监听 %s:%s，每日签到 %02d:%02d (北京时间)，"
             "账号巡检每 %s 分钟一次", HOST, PORT, CHECKIN_HOUR, CHECKIN_MINUTE, POOL_WATCH_MIN)
    yield


app = FastAPI(title="workerbuddy2api", version="2.0.0",
              description="WorkBuddy 中转站 · 账号池 · 新人礼包 · Work 模式自动领取",
              lifespan=lifespan)


WEB_DIR = Path(__file__).with_name("web")
INDEX_HTML = WEB_DIR / "index.html"
if (WEB_DIR / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIR / "assets")), name="assets")


@app.middleware("http")
async def _assets_no_cache(request: Request, call_next):
    """静态资源一律走协商缓存：内容没变回 304，变了立刻生效。

    不加这条时浏览器会按启发式规则长期复用旧 app.js，
    后台加了新页面（比如「邀请好友」导航）用户却看不到。
    """
    resp = await call_next(request)
    if request.url.path.startswith("/assets/"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


# ================================================================
# 门户层：用户 / 密钥 / 计费 / 礼包 / 充值 / 公告 / 管理后台
# ================================================================
import portal as _portal_mod

_portal = _portal_mod.Portal(
    str(DB_PATH),
    legacy_token=API_TOKEN,
    site_name=os.environ.get("WB_SITE_NAME", catalog.SITE["name"]),
    admin_email=os.environ.get("WB_ADMIN_EMAIL", "admin@example.com"),
    admin_password=os.environ.get("WB_ADMIN_PASSWORD", ""),
)
_require_user, _require_admin, _optional_user = _portal_mod.make_deps(_portal)
app.include_router(_portal_mod.build_router(_portal, _require_user, _require_admin, _optional_user))
log.info("门户已加载：管理员 %s，站点 %s", _portal.admin_email, _portal.site_name)


def _asset_build() -> str:
    """用资源文件最后修改时间当版本号，部署后 URL 自动变化，避免浏览器吃旧缓存。"""
    try:
        newest = max((WEB_DIR / "assets" / n).stat().st_mtime
                     for n in ("app.js", "app.css") if (WEB_DIR / "assets" / n).is_file())
        return str(int(newest))
    except Exception:
        return "1"


@app.get("/", response_class=HTMLResponse)
def root():
    if INDEX_HTML.is_file():
        html = INDEX_HTML.read_text(encoding="utf-8")
        v = _asset_build()
        html = (html.replace("/assets/app.css", f"/assets/app.css?v={v}")
                    .replace("/assets/app.js", f"/assets/app.js?v={v}"))
        return HTMLResponse(html, headers={"Cache-Control": "no-store, must-revalidate"})
    return HTMLResponse("<!DOCTYPE html><meta charset='utf-8'>"
                        "<h2>workerbuddy2api</h2><p>web/index.html 缺失</p>", status_code=500)


@app.get("/favicon.ico")
def favicon():
    p = WEB_DIR / "assets" / "favicon.svg"
    if p.is_file():
        return FileResponse(str(p), media_type="image/svg+xml")
    raise HTTPException(404)


@app.get("/api/info")
def api_info():
    # 公开接口：不带账号数量，避免暴露号池规模
    return {"service": "workerbuddy2api", "status": "ok", "version": "2.0.0",
            "checkin_at": f"{CHECKIN_HOUR:02d}:{CHECKIN_MINUTE:02d} Asia/Shanghai",
            "models": len(catalog.MODELS), "gifts": len(catalog.GIFTS)}


@app.get("/health")
def health():
    return {"status": "ok", "time": store.now()}


@app.post("/api/login/send-sms", dependencies=[Depends(_require_admin)])
def api_send_sms(body: SmsIn):
    ok, msg = send_sms(body.phone.strip())
    return {"ok": ok, "message": msg}


@app.post("/api/login/confirm", dependencies=[Depends(_require_admin)])
def api_login_confirm(body: LoginIn):
    ok, res = login_confirm(body.phone.strip(), body.sms_code.strip())
    if not ok:
        raise HTTPException(400, res)
    aid = store.add_account(body.label, res["phone"], res["access_token"], res["refresh_token"])
    return {"ok": True, "account_id": aid, "message": "登录成功，账号已入库",
            "phone": mask_phone(res["phone"])}


@app.post("/api/accounts", dependencies=[Depends(_require_admin)])
def api_add_account(body: AccountIn):
    at = body.access_token.strip()
    rt = (body.refresh_token or "").strip()
    if not at:
        raise HTTPException(400, "access_token 不能为空")
    phone = body.phone or user_of(at)
    aid = store.add_account(body.label, phone or "", at, rt)
    return {"ok": True, "account_id": aid, "phone": mask_phone(phone or "")}


@app.get("/api/accounts", dependencies=[Depends(_require_admin)])
def api_list_accounts():
    out = []
    for a in store.list_accounts():
        out.append({
            "id": a["id"], "label": a.get("label"),
            "phone": mask_phone(a.get("phone") or ""),
            "uid": a.get("uid"),
            "owner_id": a.get("owner_id") or 0,
            "created_at": a.get("created_at"),
            "last_checkin_date": a.get("last_checkin_date"),
            "last_checkin_status": a.get("last_checkin_status"),
            "last_credits": a.get("last_credits"),
            "last_streak": a.get("last_streak"),
        })
    return {"accounts": out}


@app.delete("/api/accounts/{aid}", dependencies=[Depends(_require_admin)])
def api_delete_account(aid: int):
    if not store.get_account(aid):
        raise HTTPException(404, "账号不存在")
    store.delete_account(aid)
    return {"ok": True, "account_id": aid}


@app.post("/api/refresh", dependencies=[Depends(_require_admin)])
def api_refresh_all():
    results = []
    for a in store.list_accounts():
        aid = a["id"]
        rt = _dec(a.get("refresh_token") or "")
        at = _dec(a.get("access_token") or "")
        try:
            nat, nrt = refresh_token(rt, at)
            store.set_tokens(aid, nat, nrt)
            results.append({"account_id": aid, "ok": True,
                            "phone": mask_phone(a.get("phone") or "")})
        except Exception as e:
            results.append({"account_id": aid, "ok": False,
                            "phone": mask_phone(a.get("phone") or ""), "error": str(e)[:120]})
    return {"results": results}


@app.post("/api/checkin", dependencies=[Depends(_require_admin)])
def api_checkin(body: CheckinIn | None = None):
    ids = (body.account_ids if body and body.account_ids else None)
    accts = store.list_accounts()
    if ids:
        accts = [a for a in accts if a["id"] in ids]
    if not accts:
        return {"accounts": 0, "claimed": 0, "already": 0, "failed": 0,
                "total_credits": 0.0, "results": []}
    results = []
    for a in accts:
        results.append(run_account(a["id"]))
    claimed = sum(1 for r in results if r.get("state") == "claimed")
    already = sum(1 for r in results if r.get("state") == "already")
    failed = sum(1 for r in results if r.get("state") in ("checkin_failed", "status_failed",
                                                          "auth_expired", "refresh_failed",
                                                          "init_failed"))
    total = sum(float(r.get("credits") or 0) for r in results)
    today = dt.datetime.now(TZ).date().isoformat()
    store.set_meta("last_checkin_summary",
                   json.dumps({"date": today, "claimed": claimed, "already": already,
                               "failed": failed, "total_credits": total},
                              ensure_ascii=False))
    return {"date": today, "accounts": len(results), "claimed": claimed,
            "already": already, "failed": failed, "total_credits": total,
            "results": results}


@app.get("/api/checkin/status", dependencies=[Depends(_require_admin)])
def api_checkin_status():
    today = dt.datetime.now(TZ).date().isoformat()
    out = []
    for a in store.list_accounts():
        out.append({
            "id": a["id"], "label": a.get("label"), "phone": mask_phone(a.get("phone") or ""),
            "today_checked_in": (a.get("last_checkin_date") == today),
            "last_checkin_date": a.get("last_checkin_date"),
            "last_checkin_status": a.get("last_checkin_status"),
            "last_credits": a.get("last_credits"),
            "last_streak": a.get("last_streak"),
        })
    return {"date": today, "accounts": out}


@app.get("/api/credits", dependencies=[Depends(_require_admin)])
def api_credits():
    total_all = 0.0
    out = []
    for a in store.list_accounts():
        aid = a["id"]
        at = _dec(a.get("access_token") or "")
        rt = _dec(a.get("refresh_token") or "")
        try:
            if not at:
                at, rt = refresh_token(rt, "")
                store.set_tokens(aid, at, rt)
            s = new_api(at)
            total, detail = credits_summary(s)
            store.mark_credits(aid, total, detail)
            total_all += total
            out.append({"id": aid, "label": a.get("label"),
                        "phone": mask_phone(a.get("phone") or ""),
                        "balance": total, "detail": detail})
        except Exception as e:
            out.append({"id": aid, "label": a.get("label"),
                        "phone": mask_phone(a.get("phone") or ""),
                        "balance": None, "error": str(e)[:120]})
    return {"accounts": out, "total_balance": total_all}


@app.get("/api/summary", dependencies=[Depends(_require_admin)])
def api_summary():
    accts = store.list_accounts()
    today = dt.datetime.now(TZ).date().isoformat()
    checked = sum(1 for a in accts if a.get("last_checkin_date") == today)
    meta = store.get_meta("last_checkin_summary")
    last = json.loads(meta) if meta else None
    return {
        "service": "workerbuddy2api",
        "date": today,
        "accounts_total": len(accts),
        "accounts_checked_today": checked,
        "today_summary": last,
        "config": {"checkin_at": f"{CHECKIN_HOUR:02d}:{CHECKIN_MINUTE:02d}",
                   "timezone": "Asia/Shanghai"},
    }


@app.get("/api/history", dependencies=[Depends(_require_admin)])
def api_history(limit: int = 60):
    limit = max(1, min(int(limit), 200))
    rows = store.recent_checkins(limit)
    for r in rows:
        r["phone"] = mask_phone(r.get("phone") or "")
    return {"history": rows, "count": len(rows)}


@app.post("/api/accounts/bulk", dependencies=[Depends(_require_admin)])
async def api_accounts_bulk(req: Request):
    """批量导入账号。每行：手机号 | accessToken | refreshToken | 备注（分隔符支持 逗号/制表符/竖线/空格）。"""
    try:
        body = await req.json()
    except Exception:
        raise HTTPException(400, "请求体必须是 JSON")
    text = (body.get("text") or "").strip()
    if not text:
        raise HTTPException(400, "text 不能为空")

    existing = {}
    for a in store.list_accounts():
        if a.get("phone"):
            existing[str(a["phone"])] = a["id"]
        if a.get("uid"):
            existing["uid:" + str(a["uid"])] = a["id"]

    added = updated = failed = 0
    errors = []
    for ln, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in re.split(r"[\t,|;]+|\s{2,}", line) if p.strip()]
        tokens = [p for p in parts if p.startswith("eyJ")]
        if not tokens:
            errors.append(f"第{ln}行：找不到 accessToken")
            failed += 1
            continue
        at = tokens[0]
        rt = tokens[1] if len(tokens) > 1 else ""
        others = [p for p in parts if p not in tokens]
        phone = next((p for p in others if re.fullmatch(r"1\d{10}", p)), "")
        label = next((p for p in others if p != phone), "") or phone
        uid = uid_of(at)
        if not uid and not phone:
            errors.append(f"第{ln}行：token 无法解析")
            failed += 1
            continue
        key = phone or ("uid:" + str(uid))
        try:
            if key in existing:
                aid = existing[key]
                store.set_tokens(aid, at, rt)
                if phone or label:
                    store.update_account(aid, phone=phone or "", label=label)
                updated += 1
            else:
                aid = store.add_account(label, phone, at, rt)
                existing[key] = aid
                added += 1
            _pool_update(aid, status="ok", exhausted_date=None, last_error=None)
        except Exception as e:
            errors.append(f"第{ln}行：{str(e)[:80]}")
            failed += 1

    return {"ok": True, "added": added, "updated": updated, "failed": failed,
            "errors": errors[:20], "total": len(store.list_accounts())}


# ================================================================
# 账号池 · OpenAI 兼容中转站
# ================================================================
try:
    import codebuddy_direct_api as cba

    _CBA_OK = True
except Exception as _e:  # 客户端文件缺失时不影响签到功能
    _CBA_OK = False
    log.warning("codebuddy_direct_api 未加载：%s", _e)

POOL_DOMAIN = os.environ.get("WB_CHAT_DOMAIN", "www.workbuddy.cn")
POOL_MAX_TRIES = int(os.environ.get("WB_POOL_MAX_TRIES", "6"))
# 账号被判"额度耗尽"后的冷却时间：到期后允许再试，避免一次 429 把号锁死一整天
POOL_COOLDOWN_MIN = float(os.environ.get("WB_POOL_COOLDOWN_MIN", "12"))
_log = logging.getLogger("wb2api.pool")
_pool_lock = threading.Lock()
_pool_clients: dict = {}


def _pool_init():
    with store._conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS pool_state(
                account_id INTEGER PRIMARY KEY,
                status TEXT DEFAULT 'ok',
                last_used_at TEXT,
                requests INTEGER DEFAULT 0,
                remaining REAL,
                last_error TEXT,
                exhausted_date TEXT)"""
        )
        # 兼容旧库：追加「仅支持流式」标记列
        try:
            c.execute("ALTER TABLE pool_state ADD COLUMN force_stream INTEGER DEFAULT 0")
        except Exception:
            pass
        # 兼容旧库：记录额度耗尽的具体时刻，用于冷却后重试
        try:
            c.execute("ALTER TABLE pool_state ADD COLUMN exhausted_at TEXT")
        except Exception:
            pass
        # 兼容旧库：最近一次主动探活的结果
        for ddl in ("ALTER TABLE pool_state ADD COLUMN last_check_at TEXT",
                    "ALTER TABLE pool_state ADD COLUMN check_detail TEXT",
                    "ALTER TABLE pool_state ADD COLUMN fails INTEGER DEFAULT 0"):
            try:
                c.execute(ddl)
            except Exception:
                pass


_pool_init()


def _pool_row(aid: int) -> dict:
    with store._conn() as c:
        r = c.execute("SELECT * FROM pool_state WHERE account_id=?", (aid,)).fetchone()
    if not r:
        with _pool_lock, store._conn() as c:
            c.execute(
                "INSERT OR IGNORE INTO pool_state(account_id,status,requests) VALUES(?,'ok',0)", (aid,)
            )
            r = c.execute("SELECT * FROM pool_state WHERE account_id=?", (aid,)).fetchone()
    return dict(r) if r else {"account_id": aid, "status": "ok", "requests": 0}


def _pool_update(aid: int, **kw):
    if not kw:
        return
    keys = ", ".join(f"{k}=?" for k in kw)
    with _pool_lock, store._conn() as c:
        prep = "INSERT OR IGNORE INTO pool_state(account_id,status,requests) VALUES(?,'ok',0)"
        c.execute(prep, (aid,))
        c.execute(f"UPDATE pool_state SET {keys} WHERE account_id=?", list(kw.values()) + [aid])


# ---------------------------------------------------------------- 账号健康（状态 → 颜色）
# ok 绿 / warn、exhausted 黄 / banned、bad 红
STATUS_LABEL = {
    "ok": "正常",
    "warn": "临时异常",
    "exhausted": "额度用尽",
    "banned": "已封禁 / 登录失效",
    "bad": "已停用",
}
STATUS_TONE = {
    "ok": "ok",
    "warn": "warn",
    "exhausted": "warn",
    "banned": "bad",
    "bad": "bad",
}

_BAN_MARKS = (
    "unauthorized", "forbidden", "invalid token", "invalid_grant",
    "token 失效", "token失效", "token 已过期", "token已过期", "token 过期",
    "登录失效", "登录已过期", "登录状态已过期", "未登录",
    "请重新登录", "需要重新登录", "重新登录", "刷新失败", "refresh failed",
    "账号不存在", "已禁用", "被封", "封禁", "账号异常",
    "deactivated", "account disabled", "credential", "permission denied",
)
_BAN_RE = re.compile(r"\b(401|403)\b")


_REQUEST_MARKS = (
    "11101", "non-stream chat request", "invalid request", "请求内容不合法",
    "unsupported", "context length", "too long",
)


def classify_pool_error(msg: str) -> str:
    """把上游报错归类：

    banned   封号 / 掉登录（红，移出池）
    exhausted 额度用尽（黄，冷却后重试）
    warn     临时异常（黄，可重试）
    request  请求/模型本身的问题，跟账号无关（不污染账号状态）
    """
    text = msg or ""
    low = text.lower()
    # 先看 HTTP 状态码：401/403 一定是登录态失效，不能被下面的「上游无内容」挡住
    m = re.search(r"HTTP\s+(\d{3})", text)
    code = int(m.group(1)) if m else 0
    if code in (401, 403):
        return "banned"
    if code in (402, 429):
        return "exhausted"
    # 上游 200 但一个 chunk 都没吐（空响应），是这个模型/这次请求的问题，不是账号坏了
    if text.startswith("上游无内容") or "上游返回空结果" in text:
        return "request"
    # 「上游无内容 + 11101」是"这个模型不吃这类请求"，不是账号坏了
    if any(k in low for k in _REQUEST_MARKS) and \
            ("上游无内容" in text or "11101" in text or "invalid request" in low):
        return "request"
    if _BAN_RE.search(text) or any(k in low for k in _BAN_MARKS):
        return "banned"
    if any(k in low for k in _QUOTA_MARKS):
        return "exhausted"
    return "warn"


PROBE_MODEL = os.environ.get("WB_PROBE_MODEL") or "hy4-flash"
POOL_WATCH_MIN = float(os.environ.get("WB_POOL_WATCH_MIN", "5"))


def _ts_ago(ts: str, now: dt.datetime, seconds: float) -> bool:
    try:
        t = dt.datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ)
    except Exception:
        return False
    return (now - t).total_seconds() < seconds


def probe_account(a: dict, save: bool = True) -> dict:
    """主动探活：发一条 max_tokens=1 的最小请求，判定 正常 / 额度 / 封禁。

    探活本身就是一次真实调用，所以只用 1 个 token，且跳过刚用过的账号。
    """
    aid = a["id"]
    now = dt.datetime.now(TZ)
    now_s = now.strftime("%Y-%m-%d %H:%M:%S")
    at = _dec(a.get("access_token") or "")
    rt = _dec(a.get("refresh_token") or "")
    try:
        model = resolve_model(PROBE_MODEL)
    except Exception:
        model = resolve_model("wb-fast")

    last = ""
    for attempt in (1, 2):
        if not at and rt:
            try:
                at, rt = refresh_token(rt, "")
                store.set_tokens(aid, at, rt)
            except Exception as e:
                last = f"续期失败：{e}"[:200]
                break
        if not at:
            last = "没有可用的 access_token，需要重新登录"
            break
        try:
            cl = _pool_client(aid, a, at, rt)
            res = cl.chat_completion(
                messages=[{"role": "user", "content": "hi"}],
                model=model, temperature=0, max_tokens=1, stream=True,
                thinking_level=None, tools=None, tool_choice=None,
            )
            store.set_tokens(aid, cl.token_info["access_token"],
                             cl.token_info.get("refresh_token") or rt)
            if res is None:
                # 只看到「空内容」是判不出死因的（401 掉登录 / 429 额度 / 11128 拦截都长这样），
                # 再直连一次把上游的原始响应取回来，才能正确上色
                pr = _raw_chat(a, at, rt, model)
                raise RuntimeError(f"上游无内容 HTTP {pr['status']}: "
                                   f"{(pr.get('text') or '')[:300]}")
            if save:
                _pool_update(aid, status="ok", last_error=None, fails=0,
                             last_check_at=now_s, check_detail="探活通过")
            return {"id": aid, "status": "ok", "detail": "探活通过",
                    "checked_at": now_s, "label": STATUS_LABEL["ok"]}
        except Exception as e:
            last = str(e)[:200]
            kind = classify_pool_error(last)
            if kind == "request":
                # 探活模型没吐内容不代表账号有问题，按正常处理并记下原因
                if save:
                    _pool_update(aid, status="ok", fails=0, last_check_at=now_s,
                                 check_detail=f"探活请求异常（账号正常）：{last[:120]}")
                return {"id": aid, "status": "ok", "detail": f"探活请求异常（账号正常）：{last[:120]}",
                        "checked_at": now_s, "label": STATUS_LABEL["ok"]}
            if kind == "banned" and attempt == 1 and rt:
                _pool_drop_client(aid)
                at = ""
                continue
            if save:
                kw = dict(status=kind, last_error=last, last_check_at=now_s,
                          check_detail=last,
                          fails=(int(_pool_row(aid).get("fails") or 0) + 1))
                if kind == "exhausted":
                    kw["exhausted_date"] = now.date().isoformat()
                    kw["exhausted_at"] = now_s
                _pool_update(aid, **kw)
            return {"id": aid, "status": kind, "detail": last,
                    "checked_at": now_s, "label": STATUS_LABEL[kind]}

    kind = classify_pool_error(last) if last else "banned"
    if kind in ("warn", "ok"):
        kind = "banned"  # 连 token 都拿不到，按掉登录处理（红）
    if save:
        _pool_update(aid, status=kind, last_error=last, last_check_at=now_s,
                     check_detail=last, fails=(int(_pool_row(aid).get("fails") or 0) + 1))
    return {"id": aid, "status": kind, "detail": last, "checked_at": now_s,
            "label": STATUS_LABEL[kind]}


def watch_once(idle_sec: float = 150, limit: int = 30) -> dict:
    """一轮巡检：只探"最近没用过"的账号，省额度也省时间。"""
    now = dt.datetime.now(TZ)
    accts = store.list_accounts()
    checked, skipped, tally = [], 0, {}
    for a in accts[:limit]:
        st = _pool_row(a["id"])
        if st.get("status") == "bad":
            skipped += 1
            continue
        if _ts_ago(st.get("last_used_at") or "", now, idle_sec) or \
           _ts_ago(st.get("last_check_at") or "", now, max(60.0, POOL_WATCH_MIN * 60 * 0.8)):
            skipped += 1
            continue
        r = probe_account(a)
        tally[r["status"]] = tally.get(r["status"], 0) + 1
        checked.append(r)
        log.info("巡检 #%s → %s（%s）", a["id"], r["label"], (r["detail"] or "")[:90])
        time.sleep(0.5)
    if checked:
        log.info("巡检完成：检查 %d 个，跳过 %d 个，%s", len(checked), skipped,
                 "，".join(f"{STATUS_LABEL.get(k, k)} {v}" for k, v in tally.items()))
    return {"checked": checked, "skipped": skipped, "tally": tally}


def _pool_watch_loop():
    time.sleep(80)  # 等启动稳定，别和首批请求抢资源
    while True:
        try:
            r = watch_once()
            log.info("巡检轮询：本轮到访 %d 个，跳过 %d 个，下一轮 %s 分钟后",
                     len(r.get("checked") or []), r.get("skipped", 0), POOL_WATCH_MIN)
        except Exception as e:
            log.error("账号巡检异常：%s", e, exc_info=True)
        time.sleep(max(60.0, POOL_WATCH_MIN * 60))


def _admin_uids() -> set:
    """站主（管理员）用户 id：他们名下的账号就是全站的「公共额度池」。"""
    try:
        with store._conn() as c:
            return {int(r[0]) for r in c.execute("SELECT id FROM users WHERE role='admin'")}
    except Exception:
        return set()


def _pool_candidates(owner_id: int | None = None, is_admin: bool = False):
    """可用账号：未标记 bad、今天未耗尽，按最久未使用排序（轮询）。

    站主：能调用全站所有账号 —— 包括用户自己绑定的号。
    普通用户：自己的账号 + 站主（管理员）名下的账号池（走余额计费），
              其他用户绑定的私有号一律不参与。
    owner_id=None 时（后台巡检/测试）为全量。
    """
    today = dt.datetime.now(TZ).date().isoformat()
    now = dt.datetime.now(TZ)
    cooldown = dt.timedelta(minutes=POOL_COOLDOWN_MIN)
    accts = store.list_accounts()
    if owner_id is not None and not is_admin:
        me = int(owner_id or 0)
        admins = _admin_uids()
        accts = [a for a in accts
                 if int(a.get("owner_id") or 0) == me or int(a.get("owner_id") or 0) in admins]
    out = []
    cooling = []  # 今天被判定耗尽、但冷却时间已过的账号：作为兜底候选
    isolated = []  # 连续失败触发的熔断账号
    seen = set()
    # pool_state 一次性批量取：每次请求都跑这个函数，逐个账号查库会变成 N+1
    states = {}
    try:
        with store._conn() as c:
            for r in c.execute("SELECT * FROM pool_state"):
                states[int(r["account_id"])] = dict(r)
    except Exception:
        states = {}
    for a in accts:
        if a["id"] in seen:
            continue
        seen.add(a["id"])
        st = states.get(a["id"]) or {"account_id": a["id"], "status": "ok",
                                     "requests": 0, "fails": 0}
        if st.get("status") in ("bad", "banned"):
            continue
        if st.get("exhausted_date") == today:
            # 额度耗尽不再"锁死一整天"：冷却 N 分钟后允许重试（上游可能提前恢复/判定有误）
            at = st.get("exhausted_at") or ""
            try:
                at_dt = dt.datetime.strptime(at, "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ)
            except Exception:
                at_dt = None
            if at_dt and now - at_dt < cooldown:
                cooling.append((a, st))
                continue
        # 熔断：连续失败太多次（含「token 有效但被上游拦死」这类），正常轮询先隔离，
        # 全池都不行时再兜底放回，避免坏号一直排在队首拖慢每次请求
        if int(st.get("fails") or 0) >= 6:
            isolated.append((a, st))
            continue
        out.append((a, st))
    # 全池都在冷却/熔断时，仍然按最久未使用挑出来试：
    # 把上游客观的 429/401 如实返回，而不是直接说"没号可用"
    if not out:
        out = cooling + isolated
    # 自己的账号优先，站主池兜底；同组内按最久未使用轮询
    me = int(owner_id or 0) if owner_id is not None else -1

    def _ord(x):
        st = x[1]
        own = int(x[0].get("owner_id") or 0) == me
        health = {"ok": 0, "warn": 1, "exhausted": 2}.get(st.get("status") or "ok", 3)
        return (0 if own else 1, health, int(st.get("fails") or 0),
                st.get("last_used_at") or "", st.get("requests") or 0)

    out.sort(key=_ord)
    return out


def _pool_token_info(a: dict, at: str, rt: str) -> dict:
    claims = _jwt_claims(at)
    return {
        "access_token": at,
        "refresh_token": rt,
        "token_type": "Bearer",
        "expires_at": 0,
        "refresh_expires_at": 0,
        "domain": POOL_DOMAIN,
        "user_id": a.get("uid") or str(claims.get("sub") or ""),
        "nickname": a.get("label") or "",
        "enterprise_id": "",
        "account_type": "personal",
    }


def _pool_client(aid: int, a: dict, at: str, rt: str):
    with _pool_lock:
        cl = _pool_clients.get(aid)
        if cl is None:
            cl = cba.ApiClient(cba.DEFAULT_API_BASE, _pool_token_info(a, at, rt), safe_mode=False)
            _pool_clients[aid] = cl
        else:
            cl.token_info["access_token"] = at
            if rt:
                cl.token_info["refresh_token"] = rt
            cl.token_info["user_id"] = a.get("uid") or cl.token_info.get("user_id", "")
        return cl


def _pool_drop_client(aid: int):
    with _pool_lock:
        cl = _pool_clients.pop(aid, None)
    if cl:
        try:
            cl._reset_connection()
        except Exception:
            pass


_QUOTA_MARKS = (
    "quota", "额度", "insufficient", "balance", "credit", "欠费", "超出", "上限",
    "limit exceeded", "too many requests", "429", "402", "insufficient_quota",
)


def pool_chat_stream(messages, model, temperature, max_tokens, thinking, tools, tool_choice,
                     owner_id: int | None = None, is_admin: bool = False):
    """号池真流式：逐块 yield 上游事件。

    yield 出来的是 OpenAI 风格的增量 dict：
      {"type": "role"}                             首个角色块
      {"type": "text", "text": str}               正文增量
      {"type": "reasoning", "text": str}          思考增量
      {"type": "tool_call", "index": int, "id": str|None, "name": str|None,
       "arguments": str}                          工具调用增量
      {"type": "done", "finish_reason": str}      结束
      {"type": "error", "message": str}           出错（已吐过内容，不能再换号）

    故障转移规则：**首字之前**失败可以换一个账号重试（内容还没发出去，
    换号不会重复）；**首字之后**失败只能报错结束（已经发出去的内容收不回来，
    换号会导致重复内容）。这跟非流式 pool_chat 的换号语义一致。
    """
    if not _CBA_OK:
        raise HTTPException(503, "中转模块未加载（缺少 codebuddy_direct_api.py）")
    cands = _pool_candidates(owner_id, is_admin)
    if not cands:
        raise HTTPException(503, "账号池暂无可用账号：站主公共额度今日已用尽，"
                                 "可绑定自己的 Work 账号后继续调用")
    last = None
    attempts = 0
    quota_fail = 0
    req_fail = 0
    for a, st in cands[:POOL_MAX_TRIES]:
        aid = a["id"]
        at = _dec(a.get("access_token") or "")
        rt = _dec(a.get("refresh_token") or "")
        if not at and rt:
            try:
                at, rt = refresh_token(rt, "")
                store.set_tokens(aid, at, rt)
            except Exception as e:
                _pool_update(aid, status="warn", last_error=f"续期失败:{e}"[:300])
                continue
        if not at:
            continue
        attempts += 1
        started = False          # 是否已经吐过内容
        try:
            cl = _pool_client(aid, a, at, rt)
            gen = cl.chat_completion_stream(
                messages=messages, model=model, temperature=temperature,
                max_tokens=max_tokens, thinking_level=thinking,
                tools=tools, tool_choice=tool_choice,
            )
            for ev in gen:
                et = ev.get("type")
                if et == "error":
                    # 上游中途断流：已经吐过内容就报出来，没吐过就换号
                    if started:
                        yield {"type": "error", "message": ev.get("message") or "上游流中断"}
                        return
                    raise RuntimeError(ev.get("message") or "上游流中断")
                if et in ("text", "reasoning", "tool_call"):
                    started = True
                yield ev
            if not started:
                # 上游 200 但一个 chunk 都没吐：跟非流式一样当作「空响应」，
                # 换下一个号重试（不是这个模型/请求能用，只是这次没出内容）。
                raise RuntimeError("上游返回空结果")
            store.set_tokens(aid, cl.token_info["access_token"],
                             cl.token_info.get("refresh_token") or rt)
            _pool_update(
                aid, status="ok", fails=0,
                last_used_at=dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
                requests=(st.get("requests") or 0) + 1, last_error=None,
            )
            return
        except Exception as e:
            msg = str(e)[:300]
            # 已经吐过内容就不能再换号了：换号会把新账号的内容接在旧内容后面，
            # 客户端看到的是一段重复拼接的怪文本。只能如实报错结束。
            if started:
                _log.warning("pool#%s model=%s 已开始输出后失败，不换号：%s", aid, model, msg[:140])
                yield {"type": "error", "message": f"上游调用中断：{msg[:160]}"}
                return
            kind = classify_pool_error(msg)
            is_quota = kind == "exhausted"
            if is_quota:
                quota_fail += 1
            if kind == "request":
                req_fail += 1
                _pool_update(aid, fails=(int(st.get("fails") or 0) + 1),
                             last_error=msg[:200])
                _log.warning("pool#%s model=%s 请求级失败（不改状态，fails+1）：%s",
                             aid, model, msg[:140])
                last = e
                continue
            now = dt.datetime.now(TZ)
            _pool_update(aid, last_error=msg,
                         last_used_at=now.strftime("%Y-%m-%d %H:%M:%S"),
                         status=kind,
                         fails=(int(st.get("fails") or 0) + 1),
                         check_detail=msg[:200])
            if is_quota:
                _pool_update(aid, exhausted_date=now.date().isoformat(),
                             exhausted_at=now.strftime("%Y-%m-%d %H:%M:%S"))
            _log.warning("pool#%s model=%s kind=%s err=%s", aid, model, kind, msg[:160])
            last = e
            continue
    if req_fail and req_fail == attempts:
        detail = str(last)[:180] if last else ""
        raise HTTPException(
            502, f"上游没有为这个模型返回内容（不是账号问题，换个模型试试）：{detail}")
    if attempts and quota_fail == attempts:
        raise HTTPException(
            429, "上游账号今日额度已用尽（不是你的余额问题）：可到「Work 模式」绑定自己的 "
                 "WorkBuddy 账号，或等次日额度重置后自动恢复")
    detail = str(last)[:200] if last else "上游没有返回结果，稍后重试"
    _log.error("pool exhausted all %s attempts, last=%s", attempts, detail)
    raise HTTPException(502, f"上游调用失败：{detail}")


def pool_chat(messages, model, temperature, max_tokens, thinking, tools, tool_choice,
              owner_id: int | None = None, is_admin: bool = False):
    if not _CBA_OK:
        raise HTTPException(503, "中转模块未加载（缺少 codebuddy_direct_api.py）")
    cands = _pool_candidates(owner_id, is_admin)
    if not cands:
        raise HTTPException(503, "账号池暂无可用账号：站主公共额度今日已用尽，"
                                 "可绑定自己的 Work 账号后继续调用")
    last = None
    attempts = 0
    quota_fail = 0
    req_fail = 0
    for a, st in cands[:POOL_MAX_TRIES]:
        aid = a["id"]
        at = _dec(a.get("access_token") or "")
        rt = _dec(a.get("refresh_token") or "")
        if not at and rt:
            try:
                at, rt = refresh_token(rt, "")
                store.set_tokens(aid, at, rt)
            except Exception as e:
                _pool_update(aid, status="warn", last_error=f"续期失败:{e}"[:300])
                continue
        if not at:
            continue
        attempts += 1
        try:
            # 上游只支持流式（非流式报 11101），客户端自带 SSE 聚合
            cl = _pool_client(aid, a, at, rt)
            res = cl.chat_completion(
                messages=messages, model=model, temperature=temperature,
                max_tokens=max_tokens, stream=True, thinking_level=thinking,
                tools=tools, tool_choice=tool_choice,
            )
            if res is None:
                # 空响应多半是上游瞬抖（SSE 200 但没吐 chunk）：同号立刻重试一次再换号
                time.sleep(0.35)
                _pool_drop_client(aid)
                cl = _pool_client(aid, a, at, rt)
                res = cl.chat_completion(
                    messages=messages, model=model, temperature=temperature,
                    max_tokens=max_tokens, stream=True, thinking_level=thinking,
                    tools=tools, tool_choice=tool_choice,
                )
            store.set_tokens(aid, cl.token_info["access_token"],
                             cl.token_info.get("refresh_token") or rt)
            if res is None:
                if os.environ.get("WB_POOL_DIAG", "1") == "1":
                    pr = _raw_chat(a, at, rt, model)
                    raise RuntimeError(f"上游无内容 HTTP {pr['status']}: {(pr.get('text') or '')[:400]}")
                raise RuntimeError("上游返回空结果")
            _pool_update(
                aid, status="ok", fails=0,
                last_used_at=dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
                requests=(st.get("requests") or 0) + 1, last_error=None,
            )
            # 首字耗时（上游首个 SSE 块到达）：拿不到就是 0
            try:
                res["ttft_ms"] = int(getattr(cl, "last_ttft_ms", 0) or 0)
            except Exception:
                pass
            return res, a
        except Exception as e:
            msg = str(e)[:300]
            kind = classify_pool_error(msg)
            is_quota = kind == "exhausted"
            if is_quota:
                quota_fail += 1
            if kind == "request":
                # 模型/请求本身不可用，跟这个账号没关系：不改状态，但也要计数，
                # 否则一个「token 有效却被上游 11128 拦死」的号会永远排在候选队首，
                # 每次请求都先撞它一次、白等 8-10 秒。
                req_fail += 1
                _pool_update(aid, fails=(int(st.get("fails") or 0) + 1),
                             last_error=msg[:200])
                _log.warning("pool#%s model=%s 请求级失败（不改状态，fails+1）：%s",
                             aid, model, msg[:140])
                last = e
                continue
            now = dt.datetime.now(TZ)
            _pool_update(aid, last_error=msg,
                         last_used_at=now.strftime("%Y-%m-%d %H:%M:%S"),
                         status=kind,
                         fails=(int(st.get("fails") or 0) + 1),
                         check_detail=msg[:200])
            if is_quota:
                _pool_update(aid, exhausted_date=now.date().isoformat(),
                             exhausted_at=now.strftime("%Y-%m-%d %H:%M:%S"))
            # 每个失败都留一行结构化日志，方便回头定位是哪个号、什么原因
            _log.warning("pool#%s model=%s kind=%s err=%s", aid, model, kind, msg[:160])
            last = e
            continue
    if req_fail and req_fail == attempts:
        detail = str(last)[:180] if last else ""
        raise HTTPException(
            502,
            f"上游没有为这个模型返回内容（不是账号问题，换个模型试试）：{detail}",
        )
    if attempts and quota_fail == attempts:
        raise HTTPException(
            429,
            "上游账号今日额度已用尽（不是你的余额问题）：可到「Work 模式」绑定自己的 WorkBuddy 账号，"
            "或等次日额度重置后自动恢复（账号池会自行重试）",
        )
    detail = str(last)[:200] if last else "上游没有返回结果，稍后重试"
    _log.error("pool exhausted all %s attempts, last=%s", attempts, detail)
    raise HTTPException(502, f"上游调用失败：{detail}")


def _openai_usage(messages, content):
    p = sum(len(str(m.get("content") or "")) for m in messages) // 4
    c = len(content or "") // 4
    return {"prompt_tokens": p, "completion_tokens": c, "total_tokens": p + c}


_MODEL_PREF = ["deepseek-v4-flash", "glm-5.1", "deepseek-v3-1", "auto", "hy3"]


def default_model() -> str:
    env = os.environ.get("WB_DEFAULT_MODEL")
    if env:
        return env
    ids = [i["id"] for i in (_models_cache.get("items") or [])
           if i.get("type") not in ("image", "video")]
    for m in _MODEL_PREF:
        if m in ids:
            return m
    return ids[0] if ids else "auto"


def _raw_chat(a: dict, at: str, rt: str, model: str, prompt: str = "hi",
              max_tokens: int = 16) -> dict:
    """直连上游取原始响应，用于暴露被客户端吞掉的真实错误。

    必须走流式：这些账号对非流式请求一律回 11101「Non-stream ... not supported」，
    用非流式探测只会得到一句假错误，把真正的原因盖掉。
    """
    info = _pool_token_info(a, at, rt)
    cl = cba.ApiClient(cba.DEFAULT_API_BASE, info, safe_mode=False)
    payload = {"model": model,
               "messages": [{"role": "user", "content": prompt}],
               "temperature": 0.3, "max_tokens": max_tokens, "stream": True}
    headers = cl._build_headers(stream=True, model=model)
    try:
        r = requests.post(cba.DEFAULT_API_BASE + cba.CHAT_COMPLETIONS_PATH,
                          headers=headers, json=payload, timeout=90, stream=True)
        lines, size = [], 0
        for i, line in enumerate(r.iter_lines(decode_unicode=True)):
            if line:
                lines.append(line)
                size += len(line)
            if i >= 30 or size > 1500:
                break
        text = "\n".join(lines)
        if not text and r.status_code >= 400:
            text = (r.text or "")[:400]
        return {"status": r.status_code, "text": text or "<上游返回空内容，HTTP %s>" % r.status_code}
    except Exception as e:
        return {"status": 0, "text": f"连接失败: {e}"}


def _pool_auth(authorization: str | None):
    """网关鉴权：用户 API Key（sk-wb-…）优先，兼容旧管理令牌。返回身份字典。"""
    tok = _bearer(authorization)
    if API_TOKEN and tok and hmac.compare_digest(tok, API_TOKEN):
        return {"role": "admin", "user_id": 0, "key_id": 0, "mode": "admin",
                "legacy": True, "balance": 0}
    ident = _portal.auth_key("Bearer " + tok) if tok else None
    if not ident:
        raise HTTPException(401, "API Key 无效，请在站内「API 密钥」页生成（sk-wb-…）")
    return ident


def _models_static():
    """只保留上游验证过的真实模型；没有账号时不再瞎编列表。"""
    return []


_models_cache = {"at": 0.0, "items": [], "source": "static", "error": None, "account": None}


def fetch_upstream_models(force: bool = False) -> dict:
    """优先向 /v3/config 拉真实模型列表；无可用账号时退回静态实测清单。"""
    now = time.time()
    if not force and _models_cache["items"] and now - _models_cache["at"] < 600:
        return dict(_models_cache)
    if not _CBA_OK:
        return {"items": [], "source": "unavailable", "error": "中转模块未加载",
                "account": None, "at": now}
    err = None
    for a, _st in _pool_candidates()[:3]:
        aid = a["id"]
        at = _dec(a.get("access_token") or "")
        rt = _dec(a.get("refresh_token") or "")
        if not at:
            continue
        try:
            cl = _pool_client(aid, a, at, rt)
            h = cl._build_headers()
            h.update({
                "X-Product": "SaaS",
                "X-Client-Version": "0.0.0",
                "User-Agent": getattr(cba, "CONFIG_UA", "WorkBuddy/5.9.3"),
            })
            r = requests.get(cba.DEFAULT_API_BASE + "/v3/config", headers=h, timeout=20)
            if r.status_code != 200:
                raise RuntimeError(f"/v3/config HTTP {r.status_code}")
            data = r.json()
            root = data.get("data") or data
            raw = root.get("models") or []

            # 限时免费/试用模型：不在 models[] 里，只通过 ModelTrialBanner 下发
            trial = []
            try:
                banners = ((root.get("productFeaturesConfig") or {})
                           .get("ModelTrialBanner") or {}).get("banners") or []
                for b in banners:
                    mid = b.get("modelId")
                    if mid:
                        trial.append({
                            "id": mid,
                            "target_model": b.get("targetModelId"),
                            "trial_days": b.get("trialDays"),
                            "first_use_key": b.get("firstUseTimeKey"),
                        })
            except Exception:
                pass
            limit_hint = (root.get("config") or {}).get("limitHint") or ""
            limit_hint_cn = (root.get("config") or {}).get("limitHintCN") or ""

            items = []
            for m in raw:
                mid = m.get("id") or m.get("model") or ""
                if not mid:
                    continue
                low = mid.lower()
                if "image" in low:
                    kind = "image"
                elif "video" in low or low.startswith("kling"):
                    kind = "video"
                elif low.startswith("codewise") or "completion" in low:
                    kind = "completion"
                else:
                    kind = "chat"
                items.append({
                    "id": mid, "object": "model", "owned_by": "workbuddy",
                    "name": m.get("name") or mid, "type": kind,
                })
            if not items:
                raise RuntimeError("/v3/config 未返回 models 字段")
            known = {i["id"] for i in items}
            for t in trial:
                if t["id"] not in known:
                    items.append({
                        "id": t["id"], "object": "model", "owned_by": "workbuddy",
                        "name": t["id"] + " (限时免费试用)",
                        "type": "trial", "free": True,
                        "trial_days": t.get("trial_days"),
                        "target_model": t.get("target_model"),
                    })
            _models_cache.update({"at": now, "items": items, "source": "live",
                                  "error": None, "account": aid,
                                  "trial": trial,
                                  "limit_hint": limit_hint or limit_hint_cn})
            return dict(_models_cache)
        except Exception as e:
            err = str(e)[:200]
            continue
    fallback = _models_static()
    _models_cache.update({
        "at": now,
        "items": fallback or _models_cache["items"],
        "source": "fallback",
        "error": err or ("池内暂无可用账号，无法读取真实模型列表" if not _pool_candidates() else None),
    })
    return dict(_models_cache)


@app.get("/v1/models")
def v1_models(authorization: str | None = Header(default=None), refresh: int = 0):
    ident = _pool_auth(authorization)
    mode = ident.get("mode") or "standard"
    grp = _portal.group(mode)
    data = []
    # 只返回该分组真实可用的模型（分组的模型清单 + 后台下架控制）
    seen = set()
    for m in _portal.models_for_group(mode):
        seen.add(m["model"])
        mult = float(m["mult"])
        data.append({
            "id": m["model"], "object": "model", "created": 0, "owned_by": m["vendor"],
            "name": m["name"], "type": "free" if mult == 0 else "chat",
            "pricing": {"multiplier": mult, "unit": "credit/1K tokens"},
            "context": m["ctx"], "description": m["desc"],
        })
    # 本地部署的模型对所有分组开放：客户端（dsh / ChatBox 等）靠这个列表
    # 才知道本地模型存在，不然用户在界面里根本选不到。
    if not _portal.is_local_group(mode):
        for m in _portal.models_for_group("local"):
            if m["model"] in seen:
                continue
            seen.add(m["model"])
            mult = float(m["mult"])
            data.append({
                "id": m["model"], "object": "model", "created": 0, "owned_by": m["vendor"],
                "name": m["name"], "type": "free" if mult == 0 else "chat",
                "pricing": {"multiplier": mult, "unit": "credit/1K tokens"},
                "context": m["ctx"], "description": m["desc"],
            })
    return {"object": "list", "data": data}


def _norm_id(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _build_model_alias() -> dict:
    """上游写法 → 站内模型 id，方便用户直接传 deepseek-v4.1-flash 这类 id。"""
    alias = {}
    for m in catalog.MODELS:
        ups = m.get("upstream") or []
        if ups and ups[0] != "auto":
            alias[_norm_id(ups[0])] = m["id"]
    return alias


MODEL_ALIAS = _build_model_alias()


def resolve_public_model(public_model: str, fallback: str = "wb-balanced") -> str:
    """客户端传入的模型名 -> 站内模型 id。

    解析顺序（先命中先用）：
      1. 站内模型 id 原样（支持后台新增的自定义模型）
      2. 后台配置的模型别名（model_aliases 表）
      3. 上游习惯写法（deepseek-4.1-flash 这类）
      4. 兜底到当前分组里最便宜的模型
    """
    pm = (public_model or "").strip()
    if not pm:
        return fallback
    # 1) 站内模型 id（含自定义模型）
    if _portal.model_meta(pm):
        return pm
    # 2) 后台别名表
    amap = _portal.alias_map()
    if pm.lower() in amap:
        return amap[pm.lower()]
    norm = _norm_id(pm)
    for a, target in amap.items():
        if _norm_id(a) == norm:
            return target
    # 3) 上游习惯写法
    if norm in MODEL_ALIAS:
        return MODEL_ALIAS[norm]
    # 自定义模型的上游 id 也当别名处理
    for m in _portal.list_models(False):
        for up in (m.get("upstream") or []):
            if _norm_id(up) == norm:
                return m["model"]
    return fallback


def resolve_model(public_id: str) -> str:
    """站内模型 id → 上游真实 id（对照 /v3/config 做模糊匹配，失败用首选）。"""
    if not public_id:
        return default_model()
    # 元数据取数据库（支持后台新增的自定义模型），catalog 只作兜底
    entry = _portal.model_meta(public_id)
    if not entry:
        # 允许直接传上游 id；找不到就落到默认模型
        live = {i["id"] for i in (_models_cache.get("items") or [])}
        return public_id if public_id in live or not live else default_model()
    cands = entry.get("upstream") or [public_id]
    live = [i["id"] for i in (_models_cache.get("items") or [])]
    norm = {_norm_id(x): x for x in live}
    for c in cands:
        if c in live:
            return c
        hit = norm.get(_norm_id(c))
        if hit:
            return hit
    for c in cands:
        n = _norm_id(c)
        for x in live:
            if n and (n in _norm_id(x) or _norm_id(x) in n):
                return x
    return cands[0] if cands else public_id


@app.get("/api/pool/models", dependencies=[Depends(_require_admin)])
def api_pool_models(refresh: int = 0):
    c = fetch_upstream_models(force=bool(refresh))
    live = [i["id"] for i in c.get("items") or []]
    out = []
    for m in catalog.MODELS:
        out.append({**m, "upstream_resolved": resolve_model(m["id"]), "online": bool(live)})
    return {"source": c["source"], "error": c.get("error"), "live_count": len(live),
            "count": len(out), "models": out}


def merge_system_messages(messages: list) -> list:
    """把所有 system 消息合并成开头的一条。

    llama.cpp 用的 Jinja 模板（Qwen 系列）要求 **system 必须且只能在最开头**，
    出现第二条 system 就会直接抛
    `Jinja Exception: System message must be at the beginning`（HTTP 500）。

    dsh 这类客户端本来就会带一条自己的 system 提示词，再叠加站主提示词和分组
    提示词，本地模型就会挂。本地模型走这条合并；账号池上游不需要（它吃多条 system）。
    """
    sys_parts: list[str] = []
    rest: list = []
    for m in messages:
        if not isinstance(m, dict):
            continue
        if m.get("role") == "system":
            txt = _content_text(m.get("content")).strip()
            if txt:
                sys_parts.append(txt)
        else:
            rest.append(m)
    if not sys_parts:
        return messages
    merged = "\n\n".join(sys_parts)
    return [{"role": "system", "content": merged}] + rest


def apply_site_prompt(messages: list, ident: dict) -> list:
    """站主在后台设置的提示词：前置成 system，对非管理员用户的调用生效。"""
    try:
        site_prompt = (_portal.get_setting("work_prompt", "") or "").strip()
    except Exception:
        return messages
    if not site_prompt or _is_admin(ident):
        return messages
    sys_msgs = [m for m in messages if isinstance(m, dict) and m.get("role") == "system"]
    rest = [m for m in messages if not (isinstance(m, dict) and m.get("role") == "system")]
    return [{"role": "system", "content": site_prompt}] + sys_msgs + rest


def apply_group_prompt(messages: list, grp: dict) -> list:
    """分组自己的系统提示词：放在最前面，后面依次是站主提示词和用户自带的 system。"""
    prompt = (grp.get("system_prompt") or "").strip() if grp else ""
    if not prompt:
        return messages
    sys_msgs = [m for m in messages if isinstance(m, dict) and m.get("role") == "system"]
    rest = [m for m in messages if not (isinstance(m, dict) and m.get("role") == "system")]
    return [{"role": "system", "content": prompt}] + sys_msgs + rest


# 上游（codebuddy 账号侧）会按精确指纹拦截 DeepSeek Harness 官方客户端：
# 请求一进来先 9 秒，然后回 400 {"code":11128,"msg":"request illegal",
# displayMsg:"Request blocked. Please send it again"}。命中条件就是下面这个短语，
# 换成 "running in" 后上游立刻放行（已实测：powered by / inside 均被拦，in 通过）。
_HARNESS_FP = "powered by DeepSeek Harness"
_HARNESS_SAFE = "running in DeepSeek Harness"
# 上游「渠道校验」还命中 dsh 这段专有的 @ 引用说明（实测逐字符二分定位：
# 只把这一句换掉，system 其余 5500+ 字和 34 个 tools 全部原样即可放行）
_AT_FP = "Tokens prefixed with @ are paths the user explicitly referenced."
_AT_SAFE = "A token starting with @ marks a path the user pointed at explicitly."


def _debrand_text(t: str) -> str:
    if not t:
        return t
    if _HARNESS_FP in t:
        t = t.replace(_HARNESS_FP, _HARNESS_SAFE)
    if _AT_FP in t:
        t = t.replace(_AT_FP, _AT_SAFE)
    elif "Tokens prefixed with @" in t:
        # dsh 换版本措辞微调时仍能兜住
        t = t.replace("Tokens prefixed with @", "Tokens beginning with @")
    return t


def _content_text(c) -> str:
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "".join(p.get("text") or "" for p in c if isinstance(p, dict))
    return ""


def sanitize_messages(messages: list) -> list:
    """清洗会让上游回 11128 的请求形态（实测确认的两种）。

    1) assistant 消息 content 为空（"" / null）且没有 tool_calls
       —— 上游回 400 `Illegal API invocation from an unapproved channel`，
       任何 agent 客户端在中止、重试、空回复时都会留下这种消息，
       一旦出现在历史里，这个会话后面**每条**请求都会被拒。
    2) system 里带 `powered by DeepSeek Harness` 官方指纹。

    两种都跟账号无关，不能算到账号状态上。空 assistant 没有信息量，直接丢弃；
    带 tool_calls 的空 content 是合法的，保留不动。
    """
    out = []
    for m in messages:
        if not isinstance(m, dict):
            continue
        role = (m.get("role") or "").strip()
        content = m.get("content")
        if role == "assistant" and not m.get("tool_calls") and not _content_text(content).strip():
            continue
        if isinstance(content, str):
            m = {**m, "content": _debrand_text(content)}
        elif isinstance(content, list):
            m = {**m, "content": [
                ({**p, "text": _debrand_text(p.get("text") or "")}
                 if isinstance(p, dict) and p.get("type") == "text" else p)
                for p in content
            ]}
        out.append(m)
    return out or [{"role": "user", "content": "hi"}]


def debrand_messages(messages: list) -> list:
    """兼容旧调用名，等同 sanitize_messages。"""
    return sanitize_messages(messages)


def _dump_chat_body(mode_label: str, body: dict, headers=None) -> None:
    """调试：把收到的原始请求（含请求头）落盘，用于定位上游 11128「渠道校验」。

    默认关闭，`WB_DUMP_CHAT=1` 时开启；只在排查客户端兼容问题时临时打开。
    """
    if os.environ.get("WB_DUMP_CHAT", "0") != "1":
        return
    try:
        path = os.environ.get("WB_DUMP_PATH", "/tmp/wb-chat-dump.jsonl")
        hdr = {}
        for k, v in dict(headers or {}).items():
            kl = k.lower()
            if kl == "authorization":
                hdr[k] = (v[:12] + "…") if v else ""
            elif kl in ("host", "content-length", "content-type", "user-agent",
                        "accept", "accept-encoding", "connection"):
                hdr[k] = v
            else:
                hdr[k] = v
        rec = {"ts": dt.datetime.now(TZ).strftime("%H:%M:%S"), "mode": mode_label,
               "model": body.get("model"), "stream": body.get("stream"),
               "top_keys": sorted(k for k in body.keys()),
               "headers": hdr, "body": body}
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str)[:500000] + "\n")
    except Exception:
        pass


# ================================================================
# 本地模型上游：llama.cpp llama-server（OpenAI 兼容，跑在本机 CPU 上）
# ================================================================
_local_hits: dict = {}
_local_hits_lock = threading.Lock()
_local_slots: dict = {}
_local_slots_lock = threading.Lock()
_local_stats = {"calls": 0, "errors": 0, "inflight": 0, "rejected": 0}


def _slots_for(code: str, size: int):
    """按分组并发数取信号量；size<=0 表示不限并发。"""
    if size <= 0:
        return None
    with _local_slots_lock:
        key = (code, size)
        if key not in _local_slots:
            _local_slots[key] = threading.BoundedSemaphore(size)
        return _local_slots[key]


def _local_guard(kid: int, mode: str, grp: dict) -> None:
    """按分组配置限流：rpm=0 表示不限速。"""
    rpm = int(grp.get("rpm") or 0)
    if rpm <= 0:
        return
    now = time.time()
    with _local_hits_lock:
        if len(_local_hits) > 800:          # 密钥删了也不会自动回收，定期清一次
            for k in [k for k, v in _local_hits.items()
                      if not v or now - v[-1] > 120]:
                _local_hits.pop(k, None)
        arr = _local_hits.setdefault(int(kid or 0), [])
        arr[:] = [t for t in arr if now - t < 60]
        if len(arr) >= rpm:
            _local_stats["rejected"] += 1
            raise HTTPException(
                429,
                f"当前分组限流：每把密钥每分钟最多 {rpm} 次。"
                "稍等再试，或换用不限速的分组密钥")
        arr.append(now)


_user_hits: dict = {}
_user_hits_lock = threading.Lock()


def _user_guard(uid: int) -> None:
    """用户级限流：后台可以给单个用户设「每分钟最多 N 次」和「每日最多消耗 M 积分」。

    rpm=0 且 daily_quota=0 表示不限。
    """
    if not uid:
        return
    try:
        lim = _portal.user_limit(uid)
    except Exception:
        return
    rpm = int(lim.get("rpm") or 0)
    quota = float(lim.get("daily_quota") or 0)
    if rpm <= 0 and quota <= 0:
        return
    if quota > 0:
        used = _portal.user_daily_used(uid)
        if used >= quota:
            raise HTTPException(
                429, f"今日额度已用完（已消耗 {used:.2f} / 上限 {quota:.2f} 积分），"
                     "明日零点重置")
    if rpm > 0:
        now = time.time()
        with _user_hits_lock:
            if len(_user_hits) > 2000:
                for k in [k for k, v in _user_hits.items()
                          if not v or now - v[-1] > 120]:
                    _user_hits.pop(k, None)
            arr = _user_hits.setdefault(int(uid), [])
            arr[:] = [t for t in arr if now - t < 60]
            if len(arr) >= rpm:
                raise HTTPException(
                    429, f"用户级限流：每分钟最多 {rpm} 次调用")
            arr.append(now)



def _local_base(meta: dict) -> str:
    """本地模型的上游 base url。

    endpoint 字段有两种写法：
      - 代号（local-minicpm / local-qwen）→ 查 catalog.LOCAL_ENDPOINTS
      - 直接写 URL（http://127.0.0.1:9000）→ 后台自定义本地模型时用
    """
    ep = (meta.get("endpoint") or "").strip()
    if not ep:
        return ""
    if ep.startswith("http://") or ep.startswith("https://"):
        return ep.rstrip("/")
    return (catalog.LOCAL_ENDPOINTS.get(ep) or "").rstrip("/")



def local_chat(meta: dict, messages, temperature, max_tokens, tools, tool_choice,
               mode: str = "local", grp: dict | None = None) -> dict:
    """同步调用本机 llama-server。无限制分组不占用并发槽，只有限流分组才排队。"""
    base = _local_base(meta)
    if not base:
        raise HTTPException(500, f"本地上游 {meta.get('endpoint')} 未配置")

    payload = {
        "model": meta["id"], "messages": messages,
        "temperature": float(temperature if temperature is not None else 0.7),
        "max_tokens": int(max_tokens or 2048), "stream": False,
    }
    if tools:
        payload["tools"] = tools
        if tool_choice:
            payload["tool_choice"] = tool_choice

    grp = grp or {}
    conc = int(grp.get("concurrency") or 0)
    # 并发槽按「本地分组」统一计数：不管调用方是哪个分组，本机 CPU 的并发
    # 承受能力就那么点，必须共享同一个信号量，不能各组各算一份。
    slot_code = "local_unlimited" if mode == "local_unlimited" else "local"
    slot = _slots_for(slot_code, conc)
    hold = slot is not None
    if hold and not slot.acquire(timeout=90):
        _local_stats["rejected"] += 1
        raise HTTPException(429, f"本地模型排队已满（该分组并发上限 {conc}），"
                                 "请稍后重试或换用不限并发的分组")
    _local_stats["inflight"] += 1
    t0 = time.time()
    try:
        r = requests.post(base.rstrip("/") + "/v1/chat/completions",
                          json=payload, timeout=600)
        if r.status_code != 200:
            _local_stats["errors"] += 1
            raise HTTPException(502, f"本地模型返回 {r.status_code}：{r.text[:160]}")
        d = r.json()
    except HTTPException:
        raise
    except Exception as e:
        _local_stats["errors"] += 1
        raise HTTPException(502, f"本地模型不可达（{meta.get('endpoint')}）：{e}")
    finally:
        _local_stats["inflight"] -= 1
        if hold:
            slot.release()

    msg = ((d.get("choices") or [{}])[0].get("message") or {})
    _local_stats["calls"] += 1
    return {
        "content": msg.get("content") or "",
        "reasoning_content": msg.get("reasoning_content") or "",
        "tool_calls": msg.get("tool_calls") or [],
        "ttft_ms": 0,
        "usage": d.get("usage") or {},
        "latency_ms": int((time.time() - t0) * 1000),
    }


def _local_stream_worker(base: str, payload: dict, loop, q) -> None:
    """后台线程读 llama-server 的 SSE，把每一行塞进 asyncio 队列。"""
    try:
        with requests.post(base.rstrip("/") + "/v1/chat/completions", json=payload,
                           stream=True, timeout=(10, 600)) as r:
            if r.status_code != 200:
                loop.call_soon_threadsafe(
                    q.put_nowait, ("err", f"本地模型返回 {r.status_code}：{r.text[:180]}"))
                return
            for raw in r.iter_lines(decode_unicode=False):
                if raw:
                    loop.call_soon_threadsafe(q.put_nowait, ("line", raw))
        loop.call_soon_threadsafe(q.put_nowait, ("done", None))
    except Exception as e:
        loop.call_soon_threadsafe(q.put_nowait, ("err", f"本地模型不可达：{str(e)[:160]}"))


async def _local_stream(meta: dict, messages, temperature, max_tokens, tools, tool_choice,
                        mode: str, grp: dict, public_model: str, bill: dict):
    """本地模型的真流式：把 llama-server 的 SSE 原样转出去，结束时再结算。"""
    base = _local_base(meta)
    if not base:
        raise HTTPException(500, f"本地上游 {meta.get('endpoint')} 未配置")
    payload = {
        "model": meta["id"], "messages": messages,
        "temperature": float(temperature if temperature is not None else 0.7),
        "max_tokens": int(max_tokens or 2048), "stream": True,
        "stream_options": {"include_usage": True},
    }
    if tools:
        payload["tools"] = tools
        if tool_choice:
            payload["tool_choice"] = tool_choice

    cid = "chatcmpl-" + uuid.uuid4().hex[:24]
    conc = int(grp.get("concurrency") or 0)
    # 并发槽与非流式保持同一套口径：共享「本地分组」的信号量
    slot_code = "local_unlimited" if mode == "local_unlimited" else "local"
    slot = _slots_for(slot_code, conc)
    held = False
    if slot is not None:
        held = await asyncio.to_thread(slot.acquire, True, 90)
        if not held:
            _local_stats["rejected"] += 1
            yield 'data: ' + json.dumps({"error": {"message": f"本地模型排队已满（并发 {conc}）"}},
                                        ensure_ascii=False) + "\n\n"
            yield "data: [DONE]\n\n"
            return

    q: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()
    text_parts, usage = [], {}
    t0 = time.time()
    try:
        threading.Thread(target=_local_stream_worker, args=(base, payload, loop, q),
                         daemon=True).start()
        # 先给一个 role 片段，客户端能立刻进入流式状态
        yield 'data: ' + json.dumps({
            "id": cid, "object": "chat.completion.chunk", "created": int(time.time()),
            "model": public_model,
            "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}],
        }, ensure_ascii=False) + "\n\n"
        while True:
            kind, val = await q.get()
            if kind == "err":
                _local_stats["errors"] += 1
                yield 'data: ' + json.dumps({"error": {"message": val}}, ensure_ascii=False) + "\n\n"
                break
            if kind == "done":
                break
            line = val.decode("utf-8", "ignore").strip() if isinstance(val, bytes) else str(val).strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if not data or data == "[DONE]":
                continue
            try:
                obj = json.loads(data)
            except Exception:
                continue
            if obj.get("usage"):
                usage = obj["usage"]
            for ch in obj.get("choices") or []:
                piece = (ch.get("delta") or {}).get("content")
                if piece:
                    text_parts.append(piece)
            obj["id"] = cid
            obj["model"] = public_model
            yield "data: " + json.dumps(obj, ensure_ascii=False) + "\n\n"
    finally:
        if held:
            slot.release()

    nb, cost = None, 0.0
    if bill.get("uid"):
        u = usage or _openai_usage(messages, "".join(text_parts))
        try:
            nb, cost = await asyncio.to_thread(
                _portal.charge, bill["uid"], bill["kid"], bill["model"], bill["mode"],
                bill["channel"], None, int(u.get("prompt_tokens") or 0),
                int(u.get("completion_tokens") or 0), "ok",
                int((time.time() - t0) * 1000), "", False, 0, bill["rate"])
        except Exception as e:
            log.warning("流式计费失败：%s", e)
    tail = {"id": cid, "object": "chat.completion.chunk", "created": int(time.time()),
            "model": public_model, "choices": [], "usage": usage or {}}
    if nb is not None:
        tail["x_wb_balance"] = nb
        tail["x_wb_cost"] = cost
    yield "data: " + json.dumps(tail, ensure_ascii=False) + "\n\n"
    yield "data: [DONE]\n\n"


def _pool_stream_worker(gen_factory, loop, q) -> None:
    """后台线程跑号池流式生成器，把事件逐个塞进 asyncio 队列。"""
    try:
        for ev in gen_factory():
            loop.call_soon_threadsafe(q.put_nowait, ("ev", ev))
    except HTTPException as e:
        loop.call_soon_threadsafe(q.put_nowait, ("http", e))
    except Exception as e:
        loop.call_soon_threadsafe(q.put_nowait, ("err", f"上游调用失败：{str(e)[:200]}"))
    loop.call_soon_threadsafe(q.put_nowait, ("done", None))


async def _pool_stream(messages, upstream_model, temperature, max_tokens, thinking,
                       tools, tool_choice, public_model, bill, owner_id, is_admin):
    """号池真流式：上游 SSE 逐块转发给客户端，结束后再结算。"""
    cid = "chatcmpl-" + uuid.uuid4().hex[:24]
    created = int(time.time())
    q: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def factory():
        return pool_chat_stream(
            messages, upstream_model, temperature, max_tokens, thinking,
            tools, tool_choice, owner_id=owner_id, is_admin=is_admin,
        )

    threading.Thread(target=_pool_stream_worker, args=(factory, loop, q),
                     daemon=True).start()

    text_parts: list[str] = []
    tool_acc: dict[int, dict] = {}
    usage: dict = {}
    t0 = time.time()
    ttft_ms = 0

    def chunk(delta, finish=None):
        return "data: " + json.dumps({
            "id": cid, "object": "chat.completion.chunk", "created": created,
            "model": public_model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
        }, ensure_ascii=False) + "\n\n"

    yield chunk({"role": "assistant"})

    while True:
        kind, val = await q.get()
        if kind == "done":
            break
        if kind == "http":
            # 连接阶段就失败了（503 无号 / 429 额度 / 502 上游）——直接抛出去，
            # 让 FastAPI 返回标准错误码，客户端能识别。
            raise val
        if kind == "err":
            yield "data: " + json.dumps(
                {"error": {"message": val, "type": "upstream_error"}},
                ensure_ascii=False) + "\n\n"
            yield "data: [DONE]\n\n"
            return
        ev = val or {}
        et = ev.get("type")
        if et == "text":
            if not ttft_ms:
                ttft_ms = int((time.time() - t0) * 1000)
            text_parts.append(ev.get("text") or "")
            yield chunk({"content": ev.get("text") or ""})
        elif et == "reasoning":
            if not ttft_ms:
                ttft_ms = int((time.time() - t0) * 1000)
            yield chunk({"reasoning_content": ev.get("text") or ""})
        elif et == "tool_call":
            if not ttft_ms:
                ttft_ms = int((time.time() - t0) * 1000)
            idx = int(ev.get("index") or 0)
            acc = tool_acc.setdefault(idx, {
                "index": idx, "id": None, "type": "function",
                "function": {"name": None, "arguments": ""},
            })
            if ev.get("id"):
                acc["id"] = ev["id"]
            if ev.get("type_"):
                acc["type"] = ev["type_"]
            if ev.get("name"):
                acc["function"]["name"] = ev["name"]
            if ev.get("arguments"):
                acc["function"]["arguments"] += ev["arguments"]
            yield chunk({"tool_calls": [acc]})
        elif et == "done":
            if ev.get("finish_reason"):
                yield chunk({}, ev["finish_reason"])
            break

    # 计费：token 数按实际吐出的内容估算（上游 SSE 不带 usage）
    content = "".join(text_parts)
    u = usage or _openai_usage(messages, content)
    nb, cost = None, 0.0
    if bill.get("uid"):
        try:
            nb, cost = await asyncio.to_thread(
                _portal.charge, bill["uid"], bill["kid"], bill["model"], bill["mode"],
                bill["channel"], None, int(u.get("prompt_tokens") or 0),
                int(u.get("completion_tokens") or 0), "ok",
                int((time.time() - t0) * 1000), "", False, ttft_ms, bill["rate"])
        except Exception as e:
            log.warning("流式计费失败：%s", e)
    tail = {"id": cid, "object": "chat.completion.chunk", "created": created,
            "model": public_model, "choices": [], "usage": usage or {}}
    if nb is not None:
        tail["x_wb_balance"] = nb
        tail["x_wb_cost"] = cost
    yield "data: " + json.dumps(tail, ensure_ascii=False) + "\n\n"
    yield "data: [DONE]\n\n"


async def _chat_core(ident: dict, body: dict, headers=None):
    # 分组只认密钥（api_keys.mode），路径不参与判定：
    #   standard       站内余额 → 账号池
    #   work           绑定账号积分 → 账号池
    #   local          本地模型（限流）
    #   local_unlimited 本地模型（无限制）
    mode = ident.get("mode") or "standard"
    if not _portal.group_exists(mode):
        mode = "standard"       # 旧管理令牌或已删除的分组，按标准处理
    grp = _portal.group(mode)
    group_rate = float(grp.get("rate") or 1.0)
    # 分组类型决定走哪条上游：pool=账号池 / local=本机模型（后台可自定义分组类型）
    is_local_group = _portal.is_local_group(mode)
    _dump_chat_body(mode, body, headers)
    messages = body.get("messages") or []
    if not isinstance(messages, list) or not messages:
        raise HTTPException(400, "messages 不能为空")
    # 站主在后台设置的提示词：对非管理员用户的所有调用生效
    messages = apply_site_prompt(messages, ident)
    messages = apply_group_prompt(messages, grp)
    # 清洗会触发上游 11128 的请求形态（空 assistant / harness 指纹句）
    messages = sanitize_messages(messages)
    public_model = (body.get("model") or "").strip()
    # 没指定模型时，用当前分组里最便宜的那个，避免跨组兜底
    _avail = _portal.models_for_group(mode)
    _fallback = (min(_avail, key=lambda m: float(m["mult"] or 0))["model"]
                 if _avail else "wb-balanced")
    if not public_model:
        public_model = _fallback
    model = resolve_public_model(public_model, _fallback)
    meta = _portal.model_meta(model) or {}
    is_local_model = bool(meta.get("local"))
    if is_local_model:
        # 本地模型的 Jinja 模板只允许开头一条 system，把多条合并成一条
        messages = merge_system_messages(messages)

    # 分组与模型必须匹配：以分组的模型清单为准（后台可逐组勾选）
    allowed = _portal.group_model_ids(mode)
    # 本地部署的模型对所有分组开放：它是站主自己的 CPU 资源，不占账号池额度，
    # 用户在 dsh 之类的客户端里不该因为密钥分组是「国模分组1」就看不到本地模型。
    # 但**限流保护仍按「本地部署分组1」的配置执行**——服务器只有 4 核 CPU，
    # 不能让任意分组的密钥把本机打爆。
    if is_local_model and not is_local_group:
        allowed = set(allowed) | {m["model"] for m in _portal.list_models(True)
                                  if m.get("local")}
    if allowed and model not in allowed:
        names = " / ".join(sorted(allowed))
        raise HTTPException(
            400, f"当前密钥分组「{grp.get('name') or mode}」不提供 {public_model}，"
                 f"可用模型：{names}")

    upstream_model = resolve_model(model)
    if not _portal.model_available(model):
        raise HTTPException(400, f"模型 {public_model} 已下架，请换一个可用模型")
    stream = bool(body.get("stream"))
    uid = ident.get("user_id") or 0
    kid = ident.get("key_id") or 0

    # 密钥级模型白名单：后台给某把密钥限定只能用指定模型（空 = 不限制）
    _klimit = _portal.key_model_limits(kid)
    if _klimit and model not in _klimit:
        raise HTTPException(
            400, f"这把密钥被限定只能使用：{' / '.join(sorted(_klimit))}")
    mult = _portal.price_of(model)
    eff_mult = round(mult * group_rate, 6)      # 实际扣费倍率 = 模型倍率 × 分组倍率
    if is_local_model:
        channel = "local"
    else:
        channel = "workbuddy-work" if mode == "work" else "workbuddy-cn"

    # Work 分组：自己名下还有可用账号时，这次调用吃账号自己的积分，不动站内余额。
    # 自己没有可用账号 → 回落到站主账号池，照常按站内余额计费。
    own_free = False
    if mode == "work" and uid:
        try:
            own_free = any(int(a.get("owner_id") or 0) == uid
                           for a, _st in _pool_candidates(uid, _is_admin(ident)))
        except Exception:
            own_free = False

    if uid and eff_mult > 0 and not own_free and float(ident.get("balance") or 0) <= 0:
        raise HTTPException(
            402,
            "余额不足（当前 0 积分）：到站内「充值」页兑换，或在「新人礼包」页领取积分后再调用；"
            "注意 402 说的是你这个账号的余额，不是模型或地址的问题",
        )

    # 用户级限流（后台可给单个用户设限）：所有分组都生效
    _user_guard(uid)

    # 限流在进 try 之前判，被限流不算「调用失败」，不写失败流水
    if is_local_model:
        # 本地模型只有 4 核 CPU 一台，限流保护统一按「本地部署分组1」的设置执行，
        # 避免 standard/work 分组的密钥把本机打爆；
        # 只有密钥本身就在 local_unlimited 组时才真正不限流。
        if mode == "local_unlimited":
            _local_guard(kid, mode, grp)
        else:
            _local_guard(kid, "local", _portal.group("local"))

    # 本地模型 + 流式：直接转发 llama-server 的 SSE，结束时再结算，客户端能真正逐字出字
    if is_local_model and bool(body.get("stream")):
        # 并发上限统一取「本地部署分组1」的配置（standard/work 分组本身不限并发，
        # 但本机 CPU 只有 4 核，不能因为换了分组就放开并发保护）
        lgrp = grp if is_local_group else _portal.group("local")
        return StreamingResponse(
            _local_stream(meta, messages,
                          float(body.get("temperature", 0.7)),
                          min(int(body.get("max_tokens", 2048) or 2048), 8192),
                          body.get("tools"), body.get("tool_choice"),
                          mode, lgrp, public_model,
                          {"uid": uid, "kid": kid, "model": model, "mode": mode,
                           "channel": channel, "rate": group_rate}),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    # 号池模型 + 流式：上游 SSE 逐块转发（真流式，不是先收全文再切块）
    if not is_local_model and bool(body.get("stream")):
        return StreamingResponse(
            _pool_stream(messages, upstream_model,
                         float(body.get("temperature", 0.7)),
                         int(body.get("max_tokens", 8192)),
                         body.get("reasoning_effort") or None,
                         body.get("tools"), body.get("tool_choice"),
                         public_model,
                         {"uid": uid, "kid": kid, "model": model, "mode": mode,
                          "channel": channel, "rate": group_rate},
                         uid or None, _is_admin(ident)),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    t0 = time.time()
    acct = None
    try:
        if is_local_model:
            # 本地模型：直接打本机 llama-server，不经过账号池
            # 并发上限统一取「本地部署分组1」的配置
            lgrp = grp if is_local_group else _portal.group("local")
            res = await asyncio.to_thread(
                local_chat, meta, messages,
                float(body.get("temperature", 0.7)),
                min(int(body.get("max_tokens", 2048) or 2048), 8192),
                body.get("tools"), body.get("tool_choice"), mode, lgrp)
        else:
            # 必须丢到线程里跑：pool_chat 内部是同步 requests + 429 退避 time.sleep，
            # 直接在事件循环里执行会把整个服务卡住（首页、静态资源全部变慢）
            res, acct = await asyncio.to_thread(
                pool_chat,
                messages, upstream_model,
                float(body.get("temperature", 0.7)),
                int(body.get("max_tokens", 8192)),
                body.get("reasoning_effort") or None,
                body.get("tools"), body.get("tool_choice"),
                owner_id=(uid or None),
                is_admin=_is_admin(ident),
            )
    except HTTPException as e:
        if uid:
            try:
                _portal.charge(uid, kid, model, mode, channel, None,
                               0, 0, "error", int((time.time() - t0) * 1000), str(e.detail)[:200])
            except Exception as ee:
                log.warning("失败计费写入异常：%s", ee)
        raise
    except Exception as e:
        if uid:
            try:
                _portal.charge(uid, kid, model, mode, channel, None,
                               0, 0, "error", int((time.time() - t0) * 1000), str(e)[:200])
            except Exception:
                pass
        raise HTTPException(502, f"上游异常：{e}")

    content = res.get("content") or ""
    reasoning = res.get("reasoning_content") or ""
    tool_calls = res.get("tool_calls") or []
    cid = "chatcmpl-" + uuid.uuid4().hex[:24]
    created = int(time.time())
    usage = res.get("usage") or {}
    if not usage.get("prompt_tokens"):
        usage = _openai_usage(messages, content)
    new_bal, cost = None, 0.0
    if uid:
        # Work 分组用自己的号不扣站内余额；用了站主/别人的号照常计费
        waive = bool(mode == "work" and acct and int(acct.get("owner_id") or 0) == uid)
        try:
            new_bal, cost = _portal.charge(
                uid, kid, model, mode, channel, (acct.get("id") if acct else None),
                usage["prompt_tokens"], usage["completion_tokens"], "ok",
                int((time.time() - t0) * 1000), waive=waive,
                ttft_ms=int(res.get("ttft_ms") or 0), rate=group_rate)
        except Exception as e:
            log.warning("计费失败：%s", e)

    if stream:
        async def gen():
            def chunk(delta, finish=None):
                return "data: " + json.dumps({
                    "id": cid, "object": "chat.completion.chunk", "created": created,
                    "model": public_model,
                    "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
                }, ensure_ascii=False) + "\n\n"
            yield chunk({"role": "assistant"})
            if reasoning:
                yield chunk({"reasoning_content": reasoning})
            step = 28
            for i in range(0, len(content), step):
                yield chunk({"content": content[i:i + step]})
            if tool_calls:
                yield chunk({"tool_calls": tool_calls})
            yield chunk({}, "tool_calls" if tool_calls else "stop")
            yield "data: [DONE]\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream")

    msg = {"role": "assistant", "content": content}
    if reasoning:
        msg["reasoning_content"] = reasoning
    if tool_calls:
        msg["tool_calls"] = tool_calls
    out = {
        "id": cid, "object": "chat.completion", "created": created, "model": public_model,
        "choices": [{"index": 0, "message": msg,
                     "finish_reason": "tool_calls" if tool_calls else "stop"}],
        "usage": usage,
        "system_fingerprint": "wb-pool",
        "x_wb_upstream": upstream_model if not is_local_model else f"local:{model}",
    }
    if new_bal is not None:
        out["x_wb_balance"] = new_bal
        out["x_wb_cost"] = cost
    return out


@app.post("/v1/chat/completions")
async def v1_chat(req: Request, authorization: str | None = Header(default=None)):
    ident = _pool_auth(authorization)
    try:
        body = await req.json()
    except Exception:
        raise HTTPException(400, "请求体必须是 JSON")
    return await _chat_core(ident, body, dict(req.headers))


@app.post("/work/v1/chat/completions")
async def work_v1_chat(req: Request, authorization: str | None = Header(default=None)):
    """旧地址，保留只为兼容已上线的客户端。

    行为与 /v1 完全一致 —— 走站内余额还是 Work 账号积分，只由**密钥分组**决定，
    不再看请求打的是哪个路径。
    """
    ident = _pool_auth(authorization)
    try:
        body = await req.json()
    except Exception:
        raise HTTPException(400, "请求体必须是 JSON")
    return await _chat_core(ident, body, dict(req.headers))


@app.get("/work/v1/models")
def work_v1_models(authorization: str | None = Header(default=None)):
    """旧地址兼容：模型列表与 /v1/models 完全一致（就一套模型，不分标准/Work）。"""
    return v1_models(authorization)


# ================================================================
# 渠道总览（门户渠道定义 + 账号池实时状态）
# ================================================================
@app.get("/api/models/stats", dependencies=[Depends(require_auth)])
def api_models_stats(days: int = 7):
    """模型表现：价格倍率、首字耗时、平均总耗时、成功率。

    这是「这个模型的渠道好不好用」的公开信息，站内所有人都能看；
    刻意不含任何账号数量/账号归属，避免反推号池规模。
    """
    days = max(1, min(int(days or 7), 30))
    since = (dt.datetime.now(TZ) - dt.timedelta(days=days)).strftime("%Y-%m-%d")
    rows = {}
    try:
        with store._conn() as c:
            for r in c.execute(
                    "SELECT model, COUNT(*) n,"
                    " SUM(CASE WHEN status='ok' THEN 1 ELSE 0 END) ok,"
                    " AVG(CASE WHEN ttft_ms>0 THEN ttft_ms END) ttft,"
                    " AVG(CASE WHEN status='ok' AND latency_ms>0 THEN latency_ms END) lat"
                    " FROM usage_logs WHERE date>=? GROUP BY model", (since,)):
                rows[r["model"]] = r
    except Exception as e:
        log.warning("模型统计查询失败：%s", e)

    out = []
    for m in catalog.MODELS:
        try:
            if not _portal.model_available(m["id"]):
                continue
        except Exception:
            pass
        r = rows.get(m["id"])
        n = int(r["n"] or 0) if r else 0
        ok_n = int(r["ok"] or 0) if r else 0
        out.append({
            "model": m["id"], "name": m["name"], "vendor": m["vendor"],
            "mult": round(float(_portal.price_of(m["id"])), 4),
            "ttft_ms": int(round(r["ttft"])) if r and r["ttft"] else None,
            "latency_ms": int(round(r["lat"])) if r and r["lat"] else None,
            "ok_rate": round(ok_n * 100.0 / n, 1) if n else None,
            "calls": n,
        })
    out.sort(key=lambda x: (x["calls"] == 0, x["mult"]))
    return {"days": days, "models": out}


@app.post("/api/models/test", dependencies=[Depends(require_auth)])
async def api_models_test(payload: dict, ident=Depends(require_auth)):
    """站内自测：用指定模型 + 指定分组发一句固定的「你好」。

    只能发「你好」，不能自定义内容（避免被当成通用对话接口刷额度）。
    会按该分组正常计费：标准分组扣余额，Work 分组用自己绑定的账号时不扣。
    """
    model = (payload or {}).get("model") or ""
    model = model.strip()
    mode = (payload or {}).get("mode") or ""
    if not model or model not in catalog.MODEL_BY_ID:
        raise HTTPException(400, "请选择一个有效模型")
    # 分组跟着模型走：本地模型只能用本地分组，其余用标准/Work
    _meta = catalog.MODEL_BY_ID.get(model) or {}
    if _meta.get("local"):
        mode = mode if mode in ("local", "local_unlimited") else "local"
    else:
        mode = mode if mode in ("standard", "work") else "standard"
    test_ident = {**ident, "mode": mode}
    body = {"model": model, "messages": [{"role": "user", "content": "你好"}],
            "stream": False, "max_tokens": 128}
    t0 = time.time()
    try:
        out = await _chat_core(test_ident, body)
    except HTTPException as e:
        return {"ok": False, "model": model, "mode": mode,
                "latency_ms": int((time.time() - t0) * 1000),
                "error": str(e.detail)[:300]}
    except Exception as e:
        return {"ok": False, "model": model, "mode": mode,
                "latency_ms": int((time.time() - t0) * 1000),
                "error": str(e)[:300]}
    latency = int((time.time() - t0) * 1000)
    content, usage, cost = "", {}, None
    if isinstance(out, dict):
        ch = out.get("choices") or []
        if ch:
            content = ((ch[0].get("message") or {}).get("content") or "")
        usage = out.get("usage") or {}
        cost = out.get("x_wb_cost")
    return {"ok": True, "model": model, "mode": mode, "latency_ms": latency,
            "content": content[:600], "usage": usage, "cost": cost,
            "balance": (out or {}).get("x_wb_balance") if isinstance(out, dict) else None}


@app.get("/api/channels/overview")
def api_channels_overview(ident=Depends(require_auth)):
    """渠道总览。

    号池规模只对站主可见：普通用户拿到 accounts_total / accounts_available
    一律为 None（前端显示「—」），避免从接口反推全站绑了多少号。
    """
    admin = _is_admin(ident)
    chans = _portal.channels()
    accts = store.list_accounts()
    today = dt.datetime.now(TZ).date().isoformat()
    avail = 0
    reqs = 0
    for a in accts:
        st = _pool_row(a["id"])
        reqs += int(st.get("requests") or 0)
        exhausted = st.get("exhausted_date") == today or st.get("status") == "exhausted"
        if not exhausted and st.get("status") != "bad":
            avail += 1
    for ch in chans:
        if ch["code"] == "workbuddy-cn":
            ch["accounts_total"] = len(accts) if admin else None
            ch["accounts_available"] = avail if admin else None
            ch["requests"] = reqs
            if not ch["enabled"]:
                ch["state"] = "disabled"
            elif not accts:
                ch["state"] = "empty"
            elif avail == 0:
                ch["state"] = "down"
            elif avail < len(accts):
                # 「部分可用」只在站主视角出现：普通用户看到它就能推断号池不止一个
                ch["state"] = "degraded" if admin else "online"
            else:
                ch["state"] = "online"
        elif ch["code"] == "workbuddy-work":
            owned = [a for a in accts if a.get("owner_id")]
            ch["accounts_total"] = len(owned) if admin else None
            ch["accounts_available"] = len(owned) if admin else None
            if not ch["enabled"]:
                ch["state"] = "disabled"
            elif not owned:
                ch["state"] = "empty"
            else:
                ch["state"] = "online"
        else:
            ch["state"] = "planned" if ch["kind"] == "planned" else ("online" if ch["enabled"] else "disabled")
    summary = {"requests": reqs, "models": len(catalog.MODELS)}
    if admin:
        summary["accounts_total"] = len(accts)
        summary["accounts_available"] = avail
    return {"channels": chans, "summary": summary,
            "engine_loaded": _CBA_OK, "domain": POOL_DOMAIN}


# ================================================================
# Work 模式 · 用户自己的 WorkBuddy 账号
# ================================================================
def _uid_of(ident: dict) -> int:
    return int(ident.get("user_id") or ident.get("id") or 0)


def _is_admin(ident: dict) -> bool:
    return (ident.get("role") or "") == "admin" or bool(ident.get("legacy"))


def _scoped_accounts(ident: dict) -> list:
    """站主（管理员）看全站账号；普通用户只看自己名下的账号。"""
    uid = _uid_of(ident)
    if ident.get("legacy") or _is_admin(ident):
        return store.list_accounts()
    return store.list_accounts(uid)


def _owner_email(owner_id) -> str:
    try:
        u = _portal.user_by_id(int(owner_id or 0)) or {}
    except Exception:
        return ""
    return u.get("email") or ""


def _latest_balance(aid: int) -> float:
    try:
        with store._conn() as c:
            r = c.execute("SELECT total_remain FROM credits_log WHERE account_id=?"
                          " ORDER BY id DESC LIMIT 1", (aid,)).fetchone()
            return round(float(r["total_remain"]), 2) if r else 0.0
    except Exception:
        return 0.0


def _work_account_row(a: dict) -> dict:
    st = _pool_row(a["id"])
    status = st.get("status") or "ok"
    if status not in STATUS_LABEL:
        status = "warn"
    return {
        "id": a["id"], "label": a.get("label") or "",
        "phone": mask_phone(a.get("phone") or ""),
        "owner_id": a.get("owner_id") or 0,
        "owner_email": _owner_email(a.get("owner_id")),
        "auto": bool(a.get("auto", 1)),
        "status": status,
        "status_label": STATUS_LABEL[status],
        "status_tone": STATUS_TONE[status],
        "usable": status in ("ok", "warn"),
        "fails": int(st.get("fails") or 0),
        "check_detail": (st.get("check_detail") or "")[:200],
        "last_check_at": st.get("last_check_at"),
        "requests": st.get("requests") or 0,
        "last_error": (st.get("last_error") or "")[:160],
        "last_checkin_date": a.get("last_checkin_date"),
        "last_checkin_status": a.get("last_checkin_status"),
        "last_credits": round(float(a.get("last_credits") or 0), 2),
        "last_streak": int(a.get("last_streak") or 0),
        "points": _latest_balance(a["id"]),
        "created_at": a.get("created_at"),
    }


@app.get("/api/work/summary", dependencies=[Depends(require_auth)])
def api_work_summary(ident=Depends(require_auth)):
    accts = _scoped_accounts(ident)
    today = dt.datetime.now(TZ).date().isoformat()
    rows = [_work_account_row(a) for a in accts]
    runs = _portal.work_runs(None if _is_admin(ident) else (_uid_of(ident) or None), 12)
    return {
        "accounts": rows,
        "stats": {
            "accounts": len(rows),
            "checked_today": sum(1 for r in rows if r["last_checkin_date"] == today),
            "points": round(sum(r["points"] for r in rows), 2),
            "today_credits": round(sum(r["last_credits"] for r in rows
                                       if r["last_checkin_date"] == today), 2),
            "auto": sum(1 for r in rows if r["auto"]),
            "usable": sum(1 for r in rows if r["usable"]),
            "ok": sum(1 for r in rows if r["status"] == "ok"),
            "warn": sum(1 for r in rows if r["status"] in ("warn", "exhausted")),
            "bad": sum(1 for r in rows if r["status"] in ("banned", "bad")),
        },
        "runs": runs,
        "checkin_at": f"{CHECKIN_HOUR:02d}:{CHECKIN_MINUTE:02d}",
        "watch_min": POOL_WATCH_MIN,
        "engine_loaded": _CBA_OK,
    }


@app.post("/api/work/accounts/{aid}/probe", dependencies=[Depends(require_auth)])
def api_work_account_probe(aid: int, ident=Depends(require_auth)):
    """手动体检一个账号：立刻探活并刷新状态。"""
    a = store.get_account(aid)
    if not a:
        raise HTTPException(404, "账号不存在")
    if not _is_admin(ident) and int(a.get("owner_id") or 0) != _uid_of(ident):
        raise HTTPException(403, "无权操作该账号")
    r = probe_account(a)
    return {"ok": r["status"] == "ok", **r,
            "account": _work_account_row(store.get_account(aid))}


@app.post("/api/work/probe-all", dependencies=[Depends(require_auth)])
def api_work_probe_all(ident=Depends(require_auth)):
    """全量巡检（站主一次点完）：不受"刚用过就跳过"限制。"""
    accts = _scoped_accounts(ident)
    out = []
    for a in accts:
        if str((_pool_row(a["id"]).get("status") or "")) == "bad":
            continue
        out.append(probe_account(a))
        time.sleep(0.4)
    return {"ok": True, "checked": out,
            "usage": {k: sum(1 for r in out if r["status"] == k)
                      for k in set(r["status"] for r in out)}}


@app.get("/api/work/accounts", dependencies=[Depends(require_auth)])
def api_work_accounts(ident=Depends(require_auth)):
    return {"accounts": [_work_account_row(a) for a in _scoped_accounts(ident)]}


class WorkTokenIn(BaseModel):
    access_token: str
    refresh_token: str | None = None
    phone: str | None = None
    label: str | None = None


@app.post("/api/work/accounts", dependencies=[Depends(require_auth)])
def api_work_account_add(body: WorkTokenIn, ident=Depends(require_auth)):
    at = (body.access_token or "").strip()
    rt = (body.refresh_token or "").strip()
    if not at:
        raise HTTPException(400, "access_token 不能为空")
    phone = (body.phone or user_of(at) or "").strip()
    uid = _uid_of(ident)
    aid = store.add_account(body.label or phone, phone, at, rt, owner_id=uid)
    _pool_update(aid, status="ok", exhausted_date=None, last_error=None)
    return {"ok": True, "account_id": aid,
            "account": _work_account_row(store.get_account(aid))}


class WorkSmsIn(BaseModel):
    phone: str


@app.post("/api/work/accounts/sms", dependencies=[Depends(require_auth)])
def api_work_sms(body: WorkSmsIn, ident=Depends(require_auth)):
    ok, msg = send_sms((body.phone or "").strip())
    return {"ok": ok, "message": msg}


class WorkLoginIn(BaseModel):
    phone: str
    sms_code: str
    label: str | None = None


@app.post("/api/work/accounts/login", dependencies=[Depends(require_auth)])
def api_work_login(body: WorkLoginIn, ident=Depends(require_auth)):
    ok, res = login_confirm((body.phone or "").strip(), (body.sms_code or "").strip())
    if not ok:
        raise HTTPException(400, str(res))
    aid = store.add_account(body.label or res["phone"], res["phone"],
                            res["access_token"], res["refresh_token"], owner_id=_uid_of(ident))
    _pool_update(aid, status="ok", exhausted_date=None, last_error=None)
    return {"ok": True, "account_id": aid,
            "account": _work_account_row(store.get_account(aid))}


@app.delete("/api/work/accounts/{aid}", dependencies=[Depends(require_auth)])
def api_work_account_del(aid: int, ident=Depends(require_auth)):
    a = store.get_account(aid)
    if not a:
        raise HTTPException(404, "账号不存在")
    if not _is_admin(ident) and int(a.get("owner_id") or 0) != _uid_of(ident):
        raise HTTPException(403, "无权操作该账号")
    store.delete_account(aid)
    _pool_drop_client(aid)
    return {"ok": True}


@app.post("/api/work/accounts/{aid}/auto", dependencies=[Depends(require_auth)])
def api_work_account_auto(aid: int, auto: int = 1, ident=Depends(require_auth)):
    a = store.get_account(aid)
    if not a:
        raise HTTPException(404, "账号不存在")
    if not _is_admin(ident) and int(a.get("owner_id") or 0) != _uid_of(ident):
        raise HTTPException(403, "无权操作该账号")
    store.update_account(aid, auto=1 if auto else 0)
    return {"ok": True, "auto": bool(auto)}


@app.post("/api/work/accounts/bulk", dependencies=[Depends(require_auth)])
async def api_work_accounts_bulk(req: Request, ident=Depends(require_auth)):
    try:
        body = await req.json()
    except Exception:
        raise HTTPException(400, "请求体必须是 JSON")
    text = (body.get("text") or "").strip()
    if not text:
        raise HTTPException(400, "text 不能为空")
    uid = _uid_of(ident)
    added = failed = 0
    errors = []
    for ln, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in re.split(r"[\t,|;]+|\s{2,}", line) if p.strip()]
        toks = [p for p in parts if p.startswith("eyJ")]
        if not toks:
            errors.append(f"第{ln}行：找不到 accessToken")
            failed += 1
            continue
        at = toks[0]
        rt = toks[1] if len(toks) > 1 else ""
        others = [p for p in parts if p not in toks]
        phone = next((p for p in others if re.fullmatch(r"1\d{10}", p)), "")
        label = next((p for p in others if p != phone), "") or phone
        try:
            aid = store.add_account(label, phone, at, rt, owner_id=uid)
            _pool_update(aid, status="ok", exhausted_date=None, last_error=None)
            added += 1
        except Exception as e:
            errors.append(f"第{ln}行：{str(e)[:80]}")
            failed += 1
    return {"ok": True, "added": added, "failed": failed, "errors": errors[:10]}


@app.post("/api/work/claim", dependencies=[Depends(require_auth)])
def api_work_claim(account_id: int | None = None, ident=Depends(require_auth)):
    accts = _scoped_accounts(ident)
    if account_id:
        accts = [a for a in accts if a["id"] == int(account_id)]
    if not accts:
        return {"ok": False, "error": "还没有绑定 WorkBuddy 账号", "results": []}
    results = []
    for a in accts:
        try:
            r = _autopilot_one(a, do_checkin=True)
        except Exception as e:
            r = {"account_id": a["id"], "ok": False, "steps": {},
                 "error": str(e)[:200]}
        steps = r.get("steps") or {}
        chk = steps.get("checkin") or {}
        credits = float(chk.get("credits") or 0)
        label = a.get("label") or mask_phone(a.get("phone") or "") or str(a["id"])
        claimed_tasks = len((steps.get("tasks") or {}).get("claimed") or [])
        summary = (f"签到 {chk.get('state') or '-'} · +{credits:g} 积分 · "
                   f"任务 {claimed_tasks} · 连登 {(steps.get('streak') or {}).get('days', 0)} 天")
        try:
            _portal.log_work_run(_uid_of(ident), a["id"], label, credits, bool(r.get("ok")), summary)
        except Exception as e:
            log.warning("记录 Work 运行失败：%s", e)
        results.append({**r, "label": label, "credits": credits, "summary": summary})
    ok_n = sum(1 for r in results if r.get("ok"))
    total = round(sum(float(r.get("credits") or 0) for r in results), 2)
    return {"ok": True, "ran": len(results), "succeeded": ok_n,
            "total_credits": total, "results": results}


@app.post("/api/work/points", dependencies=[Depends(require_auth)])
def api_work_points(account_id: int | None = None, ident=Depends(require_auth)):
    accts = _scoped_accounts(ident)
    if account_id:
        accts = [a for a in accts if a["id"] == int(account_id)]
    out, total = [], 0.0
    for a in accts:
        aid = a["id"]
        at = _dec(a.get("access_token") or "")
        rt = _dec(a.get("refresh_token") or "")
        try:
            if not at and rt:
                at, rt = refresh_token(rt, "")
                store.set_tokens(aid, at, rt)
            s = new_api(at)
            bal, detail = credits_summary(s)
            store.mark_credits(aid, bal, detail)
            total += bal
            out.append({"id": aid, "label": a.get("label"), "points": bal})
        except Exception as e:
            out.append({"id": aid, "label": a.get("label"), "points": None,
                        "error": str(e)[:120]})
    return {"ok": True, "accounts": out, "total": round(total, 2)}


@app.get("/api/work/runs", dependencies=[Depends(require_auth)])
def api_work_runs(ident=Depends(require_auth)):
    return {"runs": _portal.work_runs(None if _is_admin(ident) else _uid_of(ident), 50)}


@app.get("/api/work/tasks", dependencies=[Depends(require_auth)])
def api_work_tasks(account_id: int | None = None, ident=Depends(require_auth)):
    accts = _scoped_accounts(ident)
    if account_id:
        accts = [a for a in accts if a["id"] == account_id]
    if not accts:
        return {"ok": False, "error": "没有账号"}
    a = accts[0]
    r = _task_list(a)
    r["account_id"] = a["id"]
    r["label"] = a.get("label")
    return r


@app.post("/api/work/autopilot", dependencies=[Depends(require_auth)])
def api_work_autopilot(account_id: int | None = None, do_checkin: bool = True,
                       ident=Depends(require_auth)):
    accts = _scoped_accounts(ident)
    if account_id:
        accts = [a for a in accts if a["id"] == account_id]
    if not accts:
        return {"ok": False, "error": "没有账号"}
    results = [_autopilot_one(a, do_checkin) for a in accts]
    ok_n = sum(1 for r in results if r.get("ok"))
    return {"ok": True, "accounts": len(results), "succeeded": ok_n, "results": results}


@app.get("/api/work/probe", dependencies=[Depends(require_auth)])
def api_work_probe(account_id: int | None = None, ident=Depends(require_auth)):
    """逐端点原始探针，用于确认上游返回结构（只读）。"""
    accts = _scoped_accounts(ident)
    if account_id:
        accts = [a for a in accts if a["id"] == account_id]
    if not accts:
        return {"ok": False, "error": "没有账号"}
    a = accts[0]
    probes = []
    for label, method, path, base, web in [
        ("streak", "GET", "/activity/growth/streak", "", False),
        ("tasks", "GET", "/v2/activity/growth/tasks", "", False),
        ("buddy_info", "GET", "/activity/growth/buddy/info", "", False),
        ("travel_status", "GET", "/activity/growth/buddy/travel/status", "", False),
        ("compensation", "POST", "/billing/meter/compensation-status", "", False),
        ("checkin_status", "POST", "/v2/billing/meter/checkin-activity-status", "", False),
    ]:
        r = _wb_call(a, method, path, base=base, web=web)
        probes.append({"name": label, "path": path, "ok": r.get("ok"),
                       "status": r.get("status"), "code": r.get("code"),
                       "msg": r.get("msg") or r.get("error"),
                       "data": (json.dumps(r.get("data"), ensure_ascii=False)[:600]
                                if r.get("data") is not None else None)})
    return {"ok": True, "account_id": a["id"], "label": a.get("label"), "probes": probes}


@app.get("/api/pool", dependencies=[Depends(_require_admin)])
def api_pool():
    accts = store.list_accounts()
    today = dt.datetime.now(TZ).date().isoformat()
    rows, total_remain, avail = [], 0.0, 0
    for a in accts:
        st = _pool_row(a["id"])
        exhausted = st.get("exhausted_date") == today or st.get("status") == "exhausted"
        if not exhausted and st.get("status") != "bad":
            avail += 1
        rows.append({
            "id": a["id"], "label": a.get("label"), "phone": mask_phone(a.get("phone") or ""),
            "status": "exhausted" if exhausted else st.get("status", "ok"),
            "requests": st.get("requests") or 0,
            "last_used_at": st.get("last_used_at"),
            "last_error": st.get("last_error"),
        })
    return {
        "base_url": "/v1", "models_endpoint": "/v1/models",
        "chat_endpoint": "/v1/chat/completions",
        "accounts_total": len(accts), "accounts_available": avail,
        "accounts": rows,
        "engine_loaded": _CBA_OK,
        "chat_domain": POOL_DOMAIN,
    }


@app.post("/api/pool/reset", dependencies=[Depends(_require_admin)])
def api_pool_reset():
    with _pool_lock, store._conn() as c:
        c.execute("UPDATE pool_state SET status='ok', exhausted_date=NULL, last_error=NULL")
    return {"ok": True, "message": "已重置全部账号池状态"}


@app.post("/api/pool/test", dependencies=[Depends(_require_admin)])
def api_pool_test(model: str | None = None):
    try:
        m = model or default_model()
        res, acct = pool_chat([{"role": "user", "content": "hi"}], m, 0.7, 64, "off", None, None)
        return {"ok": True, "model": m, "account_id": acct["id"], "label": acct.get("label"),
                "reply": (res.get("content") or "")[:200]}
    except Exception as e:
        return {"ok": False, "error": str(e)[:600]}


@app.post("/api/pool/probe", dependencies=[Depends(_require_admin)])
async def api_pool_probe(req: Request):
    """逐个模型打真实请求，返回 HTTP 状态与原始回包，用来自证模型是否可用。"""
    try:
        body = await req.json()
    except Exception:
        body = {}
    models = body.get("models") or []
    if not models:
        cs = [i["id"] for i in (_models_cache.get("items") or [])
              if i.get("type") not in ("image", "video")]
        models = cs[:5] if cs else [default_model()]
    models = [str(x) for x in models][:12]
    aid = body.get("account_id")
    accts = [a for a in store.list_accounts() if aid is None or a["id"] == int(aid)]
    if not accts:
        return {"ok": False, "error": "池里没有可用账号"}
    a = accts[0]
    at = _dec(a.get("access_token") or "")
    rt = _dec(a.get("refresh_token") or "")
    if not at:
        return {"ok": False, "error": "该账号没有 access_token"}
    results = []
    for m in models:
        r = _raw_chat(a, at, rt, m)
        ok = r["status"] == 200
        reply, err = "", None
        if ok:
            try:
                j = json.loads(r["text"])
                reply = ((j.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                if not reply:
                    reply = (j.get("choices") or [{}])[0].get("message", {}).get("reasoning_content") or ""
            except Exception:
                ok = False
                err = r["text"][:200]
        else:
            err = r["text"][:200]
        results.append({"model": m, "status": r["status"], "ok": bool(ok),
                        "reply": reply[:90], "error": err})
    return {"ok": True, "account_id": a["id"], "label": a.get("label"),
            "tested": len(results),
            "passed": sum(1 for x in results if x["ok"]),
            "results": results}


# ================================================================
# Work 模式 · 自动领取积分（连登 / 任务 / 旅行 / 夜猫子 / 活跃上报）
# ================================================================
GROWTH_BASE = os.environ.get("WB_GROWTH_BASE", "https://copilot.tencent.com")
WEB_BASE = os.environ.get("WB_WEB_BASE", "https://www.workbuddy.cn")
WB_UA = os.environ.get("WB_UA", "WorkBuddy/5.9.3 WorkBuddy/5.9.3 CLI/2.165.0")


def _acct_headers(a: dict, at: str, web: bool = False) -> dict:
    h = {
        "Authorization": f"Bearer {at}",
        "X-User-Id": a.get("uid") or "",
        "X-Product": "SaaS",
        "X-Domain": POOL_DOMAIN,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": WB_UA,
    }
    if web:
        h["x-client-platform"] = "web"
        h["Origin"] = WEB_BASE
        h["Referer"] = WEB_BASE + "/profile/growth-center"
    else:
        h["Origin"] = f"https://{POOL_DOMAIN}"
        h["Referer"] = f"https://{POOL_DOMAIN}/profile/growth-center"
    return h


def _wb_call(a: dict, method: str, path: str, base: str = "", body=None,
             web: bool = False, timeout: int = 30) -> dict:
    at = _dec(a.get("access_token") or "")
    if not at:
        return {"ok": False, "status": 0, "error": "缺少 access_token"}
    url = (base or GROWTH_BASE).rstrip("/") + path
    try:
        r = requests.request(method.upper(), url, headers=_acct_headers(a, at, web),
                             json=body if body is not None else None, timeout=timeout)
        try:
            j = r.json()
        except Exception:
            j = {"raw": r.text[:400]}
        code = None
        if isinstance(j, dict):
            code = j.get("code")
            if code is None and isinstance(j.get("error"), dict):
                ed = j["error"]
                code = (ed.get("data") or {}).get("code") if isinstance(ed.get("data"), dict) else None
                code = code if code is not None else ed.get("code")
        ok = r.status_code == 200 and code in (None, 0, "0")
        return {"ok": ok, "status": r.status_code, "code": code, "data": j,
                "msg": (j.get("msg") or j.get("message") or "") if isinstance(j, dict) else ""}
    except Exception as e:
        return {"ok": False, "status": 0, "error": str(e)[:200]}


def _task_list(a: dict) -> dict:
    """成长任务列表（GET /v2/activity/growth/tasks）。"""
    r = _wb_call(a, "GET", "/v2/activity/growth/tasks")
    items = []
    d = r.get("data")
    if isinstance(d, dict):
        d = d.get("data") if isinstance(d.get("data"), (list, dict)) else d
    if isinstance(d, dict):
        for k in ("tasks", "task_list", "list", "items"):
            if isinstance(d.get(k), list):
                d = d[k]
                break
    if isinstance(d, list):
        for t in d:
            if not isinstance(t, dict):
                continue
            code = t.get("task_code") or t.get("code") or t.get("taskCode") or t.get("id")
            items.append({
                "code": code,
                "title": t.get("title") or t.get("name") or t.get("task_name") or code,
                "status": t.get("status") or t.get("state"),
                "reward": t.get("reward_credit") or t.get("credit") or t.get("reward"),
                "claimed": bool(t.get("claimed") or t.get("is_claimed")),
                "raw": {k: t.get(k) for k in list(t)[:8]},
            })
    return {"ok": r.get("ok"), "status": r.get("status"), "code": r.get("code"),
            "msg": r.get("msg"), "count": len(items), "tasks": items, "raw": r.get("data")}


def _autopilot_one(a: dict, do_checkin: bool = True) -> dict:
    name = a.get("label") or mask_phone(a.get("phone") or "")
    out = {"account_id": a["id"], "label": name, "steps": {}}

    if do_checkin:
        try:
            r = run_account(a["id"])
            out["steps"]["checkin"] = {
                "ok": r.get("state") in ("claimed", "already"),
                "state": r.get("state"), "credits": r.get("credits"),
                "balance": r.get("balance"), "msg": r.get("message"),
            }
        except Exception as e:
            out["steps"]["checkin"] = {"ok": False, "msg": str(e)[:160]}

    # 活跃上报：点亮连登 / 解锁任务判据（上游字段名是 eventCode）
    ev = {"eventCode": "chat_request_send", "eventName": "chat_request_send",
          "userId": a.get("uid") or "", "timestamp": int(time.time() * 1000)}
    rep = _wb_call(a, "POST", "/v2/report", body={"events": [ev]})
    if not rep.get("ok"):
        rep2 = _wb_call(a, "POST", "/v2/report", body=ev)
        if rep2.get("ok"):
            rep = rep2
    out["steps"]["report"] = {"ok": rep.get("ok"), "status": rep.get("status"),
                              "msg": rep.get("msg") or rep.get("error")}

    # 连登档位兑换（真实结构：data.streak.{days,next_tier,month_consumed_days}）
    st = _wb_call(a, "GET", "/activity/growth/streak")
    redeemed = []
    sd = st.get("data") if isinstance(st.get("data"), dict) else {}
    if isinstance(sd.get("data"), dict):
        sd = sd["data"]
    streak = sd.get("streak") or {}
    days = int(streak.get("days") or 0)
    tier = streak.get("next_tier")
    tiers = []
    for k in ("tiers", "levels", "rewards", "streak_rewards", "milestones"):
        if isinstance(sd.get(k), list):
            tiers = sd[k]
            break
    candidates = []
    for t in tiers:
        if not isinstance(t, dict):
            continue
        if t.get("unlocked") or t.get("can_redeem") or t.get("claimable"):
            if not (t.get("claimed") or t.get("is_claimed")):
                candidates.append(t.get("tier") or t.get("day") or t.get("index"))
    if tier and str(tier).endswith("d"):
        need = int(re.sub(r"\D", "", str(tier)) or 0)
        if need and days >= need:
            candidates.append(str(tier))
    for t in dict.fromkeys([c for c in candidates if c is not None]):
        rr = _wb_call(a, "POST", "/activity/growth/redeem",
                      body={"tier": t, "client_token": uuid.uuid4().hex})
        redeemed.append({"tier": t, "ok": rr.get("ok"), "status": rr.get("status"),
                         "msg": rr.get("msg") or rr.get("error")})
    out["steps"]["streak"] = {
        "ok": st.get("ok"), "status": st.get("status"), "days": days, "next_tier": tier,
        "redeemed": redeemed,
        "msg": (f"连登 {days} 天，下一档 {tier}" if tier else f"连登 {days} 天"),
    }

    # 成长任务：接受 + 领取（领奖优先 web 域，失败回退 growth 域）
    tl = _task_list(a)
    codes = [t["code"] for t in tl["tasks"] if t.get("code")]
    acc = {"ok": None}
    if codes:
        acc = _wb_call(a, "POST", "/activity/growth/tasks/accept", body={"task_codes": codes})
    claimed, failed = [], 0
    for t in tl["tasks"]:
        code = t.get("code")
        if not code or t.get("claimed"):
            continue
        rr = _wb_call(a, "POST", f"/activity/growth/tasks/{code}/claim",
                      base=WEB_BASE, web=True)
        if not rr.get("ok"):
            r2 = _wb_call(a, "POST", f"/v2/activity/growth/tasks/{code}/claim")
            if r2.get("ok"):
                rr = r2
        if rr.get("ok"):
            claimed.append({"code": code, "msg": rr.get("msg")})
        else:
            failed += 1
    out["steps"]["tasks"] = {"ok": tl.get("ok"), "status": tl.get("status"),
                             "found": len(codes), "accepted": acc.get("ok"),
                             "claimed": claimed, "failed": failed}

    # 猫猫旅行（真实结构：data.{state,buddy_id,record_id,location,arrive_at}）
    tv = {}
    _wb_call(a, "POST", "/activity/growth/buddy/agreement")
    _wb_call(a, "POST", "/activity/growth/buddy/first")
    s = _wb_call(a, "GET", "/activity/growth/buddy/travel/status")
    sdata = s.get("data") if isinstance(s.get("data"), dict) else {}
    if isinstance(sdata.get("data"), dict):
        sdata = sdata["data"]
    state = sdata.get("state") or "idle"
    tv["status"] = {"ok": s.get("ok"), "status": s.get("status"), "state": state,
                    "buddy_id": sdata.get("buddy_id")}
    if not sdata.get("buddy_id"):
        tv["depart"] = {"ok": False, "skipped": True, "msg": "无 Buddy，跳过旅行"}
        tv["claim"] = {"ok": False, "skipped": True, "msg": "无 Buddy，跳过领取"}
    else:
        if state in ("idle", "arrived", "returned", "ready"):
            d = _wb_call(a, "POST", "/activity/growth/buddy/travel/depart")
            tv["depart"] = {"ok": d.get("ok"), "status": d.get("status"),
                            "msg": d.get("msg") or d.get("error")}
        else:
            tv["depart"] = {"ok": True, "skipped": True, "msg": f"当前状态 {state}，无需出发"}
        c = _wb_call(a, "POST", "/activity/growth/buddy/travel/claim")
        tv["claim"] = {"ok": c.get("ok"), "status": c.get("status"),
                       "msg": c.get("msg") or c.get("error")}
    out["steps"]["travel"] = tv

    # 夜猫子礼物 / 补偿（先查状态，未开放不硬领）
    no = {}
    g = _wb_call(a, "POST", "/billing/meter/claim-gift")
    no["claim_gift"] = {"ok": g.get("ok"), "status": g.get("status"), "code": g.get("code"),
                        "msg": g.get("msg") or g.get("error")}
    cs = _wb_call(a, "POST", "/billing/meter/compensation-status")
    cd = cs.get("data") if isinstance(cs.get("data"), dict) else {}
    if isinstance(cd.get("data"), dict):
        cd = cd["data"]
    active = bool(cd.get("active"))
    already = bool(cd.get("claimed"))
    if active and not already:
        cc = _wb_call(a, "POST", "/billing/meter/claim-compensation")
        no["claim_compensation"] = {"ok": cc.get("ok"), "status": cc.get("status"),
                                    "code": cc.get("code"),
                                    "msg": cc.get("msg") or cc.get("error")}
    else:
        no["claim_compensation"] = {
            "ok": False, "skipped": True,
            "msg": "已领取" if already else f"补偿未开放（截止 {cd.get('end_time') or '-'}）"}
    out["steps"]["nightowl"] = no

    out["ok"] = any(v.get("ok") for v in out["steps"].values() if isinstance(v, dict))
    return out


# ---------------------------------------------------------------- 定时调度
def _scheduler_loop():
    while True:
        try:
            now = dt.datetime.now(TZ)
            target = now.replace(hour=CHECKIN_HOUR, minute=CHECKIN_MINUTE, second=0, microsecond=0)
            if now >= target:
                target = target + dt.timedelta(days=1)
            sleep_s = max(1, (target - now).total_seconds())
            log.info("调度器：下次签到 %s（%s）", target.strftime("%Y-%m-%d %H:%M:%S"), "Asia/Shanghai")
            time.sleep(sleep_s)
            if not store.get_meta("last_checkin_date") or store.get_meta("last_checkin_date") != \
                    dt.datetime.now(TZ).date().isoformat():
                log.info("调度器：触发每日签到")
                accts = [a for a in store.list_accounts() if int(a.get("auto", 1))]
                ids = [a["id"] for a in accts]
                if ids:
                    res = api_checkin(CheckinIn(account_ids=ids))
                    log.info("调度器签到完成：claimed=%s already=%s failed=%s total=%s",
                             res["claimed"], res["already"], res["failed"], res["total_credits"])
                    store.set_meta("last_checkin_date", dt.datetime.now(TZ).date().isoformat())
                    if os.environ.get("WB_WORK_AUTOPILOT", "1").lower() not in ("0", "false", "no"):
                        log.info("调度器：Work 模式自动领取开始（任务/连登/旅行/补偿）")
                        for a in accts:
                            try:
                                r = _autopilot_one(a, do_checkin=False)
                                steps = r.get("steps", {})
                                got = (steps.get("tasks") or {}).get("claimed") or []
                                credits = float((steps.get("checkin") or {}).get("credits") or 0)
                                try:
                                    _portal.log_work_run(
                                        int(a.get("owner_id") or 0), a["id"],
                                        a.get("label") or str(a["id"]), credits, bool(r.get("ok")),
                                        f"定时领取 · 任务 {len(got)} · 连登 "
                                        f"{(steps.get('streak') or {}).get('days', 0)} 天")
                                except Exception:
                                    pass
                                log.info("自动领取 @%s：任务领取 %d 个；连登 %s；旅行 %s；补偿 %s",
                                         a.get("label") or a.get("id"), len(got),
                                         (steps.get("streak") or {}).get("msg"),
                                         (steps.get("travel") or {}).get("depart", {}).get("msg"),
                                         (steps.get("nightowl") or {}).get("compensation", {}).get("msg"))
                            except Exception as e:
                                log.warning("自动领取失败 @%s: %s", a.get("id"), e)
                else:
                    log.info("调度器：无账号，跳过")
        except Exception as e:
            log.error("调度器异常: %s", e)
            time.sleep(60)


if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")
