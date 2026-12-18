"""Slack 으로 직접 올리기.

#toss_check 에 이렇게 쓰면 (스레드 말고 새 메시지):
    올려 https://toss.shopping/... 7660 16000 장바구니에 2개 담으면 쿠폰 적용
- 링크: 토스 앱에서 '공유' 로 복사한 상품 링크 아무거나 (남의 쉐어링크여도 됨)
- 숫자: 할인가 정가 (정가 생략 가능)
- 그 뒤 글: 메모 줄로 붙음 (생략 가능)
봇이 상품을 확인해 **내 쉐어링크로 다시 발급** 한 뒤 카톡방에 올리고, 결과를 스레드로 알려 준다.
"""
from __future__ import annotations

import re
import threading
import time
import urllib.parse

from . import compose, sharelink, slack, store
from .config import cfg
from .scoring import Scored, now, score

LINK_RE = re.compile(r"https?://[^\s>|]+")
TRIGGER = ("올려", "/올려", "!올려")
_seen: set[str] = set()
kakao_lock = threading.Lock()


def resolve(url: str) -> tuple[int, str]:
    """상품 링크 → (tacaId, 상품명). 브라우저로 열어 최종 주소와 제목을 읽는다."""
    with sharelink.BROWSER_LOCK:
        pw, ctx = sharelink._browser(headless=True)
        try:
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(1500)
            final = page.url
            title = (page.title() or "").replace("| 토스쇼핑", "").strip()
        finally:
            ctx.close(); pw.stop()
    m = re.search(r"/t/(\d+)", final) or re.search(r"tacaId=(\d+)", final)
    if not m:
        raise ValueError(f"토스쇼핑 상품 링크가 아니에요: {final[:80]}")
    return int(m.group(1)), title


def handle(api: sharelink.OpenAPI, text: str, ts: str, log) -> None:
    body = text
    for t in TRIGGER:
        body = body.replace(t, " ", 1) if body.strip().startswith(t) else body
    links = LINK_RE.findall(body)
    if not links:
        slack.post("❓ 링크를 못 찾았어요. `올려 링크 할인가 정가 메모` 형식으로 보내 주세요", ts)
        return
    url = links[0]
    rest = LINK_RE.sub(" ", body)
    nums = re.findall(r"\d[\d,]*", rest)
    price = slack.parse_price(" ".join(nums[:2])) if nums else None
    memo = rest
    for n in nums[:2]:
        memo = memo.replace(n, " ", 1)
    memo = re.sub(r"\s+", " ", memo.replace("원", " ")).strip()

    slack.post("🔎 상품 확인 중…", ts)
    taca_id, name = resolve(url)
    short = api.issue_link_taca(taca_id)
    it = sharelink.Item(taca_item_id=taca_id, product_id=0, name=name or "토스쇼핑 특가", headline="",
                        rating=0, reviews=0, sold_out=False, section="MANUAL", rank=0,
                        deal_end_at=None, lowest_30d=False, views=0, oasis=False, adult=False, link_ok=True)
    it.short_url = short
    if price:
        it.price, it.original_price = price
        if price[1]:
            it.discount_rate = round((1 - price[0] / price[1]) * 100)
    sc = score(it)
    sc.reject = ""
    if not it.discount_rate:
        sc.spice = 3
    text_out = compose.product_post(sc, memo=memo)
    with store.db() as con:
        if store.posted_today(con, taca_id):
            slack.post("⚠️ 오늘 이미 올린 상품이라 건너뛸게요", ts)
            return
    with kakao_lock:
        from . import kakao
        res = kakao.send(text_out)
    with store.db() as con:
        store.log_post(con, "manual", taca_id, it.name, short, sc.spice, "dry" if cfg.dry_run else "sent", res,
                       it.price, it.original_price, it.discount_rate, "manual")
    log(f"수동 게시: {it.name} ({res})")
    slack.post(f"✅ 카톡방에 올렸어요\n```{text_out}```", ts)


def watch(api: sharelink.OpenAPI, log, stop: threading.Event) -> None:
    """#toss_check 새 메시지를 20초마다 확인."""
    oldest = str(time.time())
    while not stop.is_set():
        try:
            msgs = slack._call("conversations.history",
                               {"channel": cfg.slack_channel, "oldest": oldest, "limit": 20}, post=False)["messages"]
            for m in sorted(msgs, key=lambda x: float(x["ts"])):
                oldest = max(oldest, m["ts"])
                if m.get("bot_id") or m.get("thread_ts", m["ts"]) != m["ts"] or m["ts"] in _seen:
                    continue
                _seen.add(m["ts"])
                txt = (m.get("text") or "").strip()
                if not txt.startswith(TRIGGER):
                    continue
                try:
                    handle(api, txt, m["ts"], log)
                except Exception as e:
                    log(f"수동 게시 실패: {e}")
                    try:
                        slack.post(f"❌ 실패했어요: {e}", m["ts"])
                    except Exception:
                        pass
        except Exception as e:
            log(f"Slack 확인 오류: {e}")
        stop.wait(20)
