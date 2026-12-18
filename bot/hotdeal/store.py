"""SQLite: 발급한 링크 캐시, 게시 기록."""
from __future__ import annotations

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


def log_post(con, kind, tid, name, url, spice, status, note="",
             price=None, original_price=None, discount_rate=None, price_source="none") -> None:
    con.execute("INSERT INTO posts(at,kind,taca_item_id,name,url,spice,status,note,price,original_price,discount_rate,price_source)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (now().isoformat(), kind, tid, name, url, spice, status, note,
                 price, original_price, discount_rate, price_source))


def posted_today(con, tid: int) -> bool:
    day = now().strftime("%Y-%m-%d")
    return con.execute("SELECT 1 FROM posts WHERE taca_item_id=? AND substr(at,1,10)=? AND status='sent'",
                       (tid, day)).fetchone() is not None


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
