"""SQLite: 발급한 링크 캐시, 게시 기록."""
from __future__ import annotations

import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

from .config import cfg
from .scoring import now

SCHEMA = """
CREATE TABLE IF NOT EXISTS links (taca_item_id INTEGER PRIMARY KEY, short_url TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, kind TEXT,
  taca_item_id INTEGER, name TEXT, url TEXT, spice INTEGER, status TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS price_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT, taca_item_id INTEGER, at TEXT, price INTEGER, original_price INTEGER);
CREATE INDEX IF NOT EXISTS ix_price_history ON price_history(taca_item_id, at);
"""


EXTRA_COLS = {"price": "INTEGER", "original_price": "INTEGER", "discount_rate": "INTEGER", "price_source": "TEXT"}


@contextmanager
def db():
    cfg.db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(cfg.db_path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    have = {r["name"] for r in con.execute("PRAGMA table_info(posts)")}
    for c, t in EXTRA_COLS.items():
        if c not in have:
            con.execute(f"ALTER TABLE posts ADD COLUMN {c} {t}")
    if "unit" not in {r["name"] for r in con.execute("PRAGMA table_info(price_history)")}:
        con.execute("ALTER TABLE price_history ADD COLUMN unit TEXT")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def cached_link(con, tid: int) -> str | None:
    r = con.execute("SELECT short_url FROM links WHERE taca_item_id=?", (tid,)).fetchone()
    return r["short_url"] if r else None


def save_link(con, tid: int, url: str) -> None:
    con.execute("INSERT OR REPLACE INTO links VALUES(?,?,?)", (tid, url, now().isoformat()))


def recently_posted(con, tid: int) -> bool:
    since = (now() - timedelta(days=cfg.repost_days)).isoformat()
    return con.execute("SELECT 1 FROM posts WHERE taca_item_id=? AND at>=? AND status='sent'",
                       (tid, since)).fetchone() is not None


_UNIT = re.compile(r"\s*[\d.,]+\s*(개입|개|입|팩|봉|병|캔|박스|box|세트|매|롤|장|구|족|ea|g|kg|ml|l|mL|L|L|매입)\b", re.I)


def product_key(name: str | None) -> str:
    """용량·개수만 다른 같은 상품을 하나로 묶는 키.
    '페스츄리 바비큐 오징어, 200g, 3개' 와 '…, 200g, 4개' → '페스츄리바비큐오징어'"""
    if not name:
        return ""
    base = name.split(",")[0]                      # 토스 상품명은 '이름, 용량, 개수' 형태
    base = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", base)   # (대용량) [특가] 같은 괄호
    base = _UNIT.sub(" ", base)
    base = re.sub(r"(?<![a-zA-Z])[xX×*](?![a-zA-Z])", " ", base)   # 120g x 5 의 x
    return re.sub(r"[^0-9a-zA-Z가-힣]", "", base).lower()


def posted_keys(con, days: int) -> dict[str, int]:
    """최근 N일 동안 실제로 올린 상품 키별 횟수 (변형 상품 포함)."""
    since = (now() - timedelta(days=days)).isoformat()
    out: dict[str, int] = {}
    for r in con.execute("SELECT name FROM posts WHERE at>=? AND status IN ('sent','repost') "
                         "AND kind IN ('deal','midnight','manual','repost')", (since,)):
        k = product_key(r["name"])
        if k:
            out[k] = out.get(k, 0) + 1
    return out


def failed_today(con, tid: int) -> int:
    day = now().strftime("%Y-%m-%d")
    return con.execute("SELECT COUNT(*) FROM posts WHERE taca_item_id=? AND substr(at,1,10)=? AND status='failed'",
                       (tid, day)).fetchone()[0]


def log_post(con, kind, tid, name, url, spice, status, note="",
             price=None, original_price=None, discount_rate=None, price_source="none") -> None:
    con.execute("INSERT INTO posts(at,kind,taca_item_id,name,url,spice,status,note,price,original_price,discount_rate,price_source)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (now().isoformat(), kind, tid, name, url, spice, status, note,
                 price, original_price, discount_rate, price_source))


def posted_today(con, tid: int, name: str | None = None) -> bool:
    day = now().strftime("%Y-%m-%d")
    if con.execute("SELECT 1 FROM posts WHERE taca_item_id=? AND substr(at,1,10)=? AND status='sent'",
                   (tid, day)).fetchone():
        return True
    k = product_key(name)                          # 개수만 다른 같은 상품도 오늘 올렸으면 막음
    return bool(k) and any(product_key(r["name"]) == k for r in con.execute(
        "SELECT name FROM posts WHERE substr(at,1,10)=? AND status='sent'", (day,)))


def sent_today(con, kind: str | None = None) -> list[sqlite3.Row]:
    day = now().strftime("%Y-%m-%d")
    q = "SELECT * FROM posts WHERE status='sent' AND substr(at,1,10)=?"
    args = [day]
    if kind:
        q += " AND kind=?"
        args.append(kind)
    return con.execute(q + " ORDER BY at", args).fetchall()


def last_sent_at(con) -> datetime | None:
    r = con.execute("SELECT at FROM posts WHERE status='sent' AND kind='deal' ORDER BY at DESC LIMIT 1").fetchone()
    return datetime.fromisoformat(r["at"]) if r else None


def add_price(con, tid: int, price: int, original_price: int | None, unit: str = "") -> None:
    """본폰 앱(또는 수동)으로 확인한 가격을 기록. 7·14·30일 최저가 계산에 쓴다."""
    con.execute("INSERT INTO price_history(taca_item_id, at, price, original_price, unit) VALUES(?,?,?,?,?)",
                (tid, now().isoformat(), price, original_price, unit))


def recent_price(con, tid: int, hours: int):
    """최근 N시간 안에 받은 가격이 있으면 (판매가, 정가, 단위). 같은 상품을 Slack에 다시 묻지 않으려고."""
    since = (now() - timedelta(hours=hours)).isoformat()
    r = con.execute("SELECT price, original_price, unit FROM price_history WHERE taca_item_id=? AND at>=? "
                    "ORDER BY at DESC LIMIT 1", (tid, since)).fetchone()
    return (r["price"], r["original_price"], r["unit"] or "") if r else None


def history_low(con, tid: int, days: int) -> tuple[int | None, int, str | None]:
    """최근 N일 기록의 (최저가, 기록 수, 가장 오래된 기록 시각)."""
    since = (now() - timedelta(days=days)).isoformat()
    r = con.execute("SELECT MIN(price) AS lo, COUNT(*) AS n, MIN(at) AS first FROM price_history "
                    "WHERE taca_item_id=? AND at>=?", (tid, since)).fetchone()
    return r["lo"], r["n"], r["first"]
