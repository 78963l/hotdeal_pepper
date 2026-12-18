"""카톡 글 포맷 (한 글에 상품 한 개 — 키워드 알림이 잘 걸리도록)."""
from __future__ import annotations

from .config import cfg
from .scoring import Scored, deal_ends_today
from .unit_price import analyze as _unit_analyze, line as _unit_line

DISCLOSURE = "✱ 이 포스팅은 토스쇼핑 쉐어링크 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
FOOTER = "※ 가격·혜택은 게시 후 변동될 수 있습니다."


def _won(n: int) -> str:
    return f"{n:,}원"


def _about(n: int) -> str:
    """16,400 → '16,000원대'"""
    if n >= 10_000:
        return f"{n // 1000 * 1000:,}원대"
    return f"{n // 100 * 100:,}원대"


def tags(sc: Scored) -> str:
    it = sc.item
    t = ["🤖"]
    if it.lowest_30d:
        t.append("📉")
    if deal_ends_today(it):
        t.append("⏳")
    if it.oasis:
        t.append("🥬")
    return "".join(t)


def product_post(sc: Scored, memo: str = "") -> str:
    it = sc.item
    chili = "🌶️" * sc.spice
    lines = [DISCLOSURE, "", f"✅ {it.name}"]
    if it.price:                                      # 인증 후: 가격 형식
        if it.original_price and it.original_price > it.price:
            lines.append(f"└ 💰 평소가 {_about(it.original_price)}")
        rate = f" ({it.discount_rate}%↓)" if it.discount_rate else ""
        lines.append(f"└ {chili} 핫딜가 {_won(it.price)}{rate}")
        unit = _unit_line(_unit_analyze(it.name, it.price))   # 묶음 상품이면 개당 가격
        if unit:
            lines.append(f"└ {unit}")
        why = getattr(it, "ai_reason", "") or (getattr(it, "low_label", "") or ("30일 최저가" if it.lowest_30d else "")).replace("📉 ", "")
        if why:
            lines.append(f"└ 🤖 AI 분석 · {why}")
        if deal_ends_today(it):
            lines.append("└ ⏳ 오늘 자정 마감")
    else:                                             # 인증 전: 신호 형식
        head = []
        if deal_ends_today(it):
            head.append("⏳ 오늘 자정 마감 하루특가")
        elif "GOOD_PRICE" in it.tags:
            head.append("💸 최근 대비 최저가")
        elif "TRENDING" in it.tags:
            head.append("📈 오늘 판매 급상승")
        elif it.headline:
            head.append(it.headline)
        lines.append(f"└ {chili} " + (" · ".join(head) if head else ("지금 많이 사는 상품" if it.rating else "후추AI 추천 특가")))
        info = [f"⭐{it.rating} · 리뷰 {it.reviews:,}개"]
        if it.lowest_30d:
            info.append("📉 30일 최저가")
        if it.rating > 0:                 # Slack 수동 글은 평점 정보가 없음
            lines.append("└ 🤖 " + " · ".join(info))
        if it.views >= 10_000:
            lines.append(f"└ 👀 {it.views // 10_000}만 명이 본 상품")
    extra2 = []
    if it.cat_rank and it.cat_rank[1] <= 3:
        extra2.append(f"🏆 {it.cat_rank[0]} {it.cat_rank[1]}위")
    if "쿠폰 할인" in it.discounts:
        extra2.append("🎟️ 쿠폰 할인")
    if it.free_delivery:
        extra2.append("🚚 무료배송")
    if it.arrival:
        try:
            m, d = it.arrival[5:7], it.arrival[8:10]
            extra2.append(f"{int(m)}/{int(d)} 도착")
        except Exception:
            pass
    if extra2 and not it.price:                       # 가격 글은 간단하게 (평소가·핫딜가만)
        lines.append("└ " + " · ".join(extra2))
    if memo:
        lines.append(f"└ 📢 {memo}")
    lines += ["", it.short_url or "", ""]
    if not it.price:
        lines.append("※ 가격은 링크에서 확인해 주세요.")
    lines.append(FOOTER)
    return "\n".join(lines)


def night_post() -> str:
    return "\n".join([
        DISCLOSURE, "",
        "🌙 새벽배송 마감 전 장보기",
        "└ 지금 주문하면 내일 아침 문 앞에 도착해요",
        "", cfg.oasis_link, "", FOOTER,
    ])


def notice_body(posted: list[tuple[str, str, int]], day_label: str) -> str:
    """'오늘의 핫딜 모음' 공지 본문. posted = [(상품명, 링크, 🌶️수)]"""
    lines = [DISCLOSURE, "",
             "늦게 들어오신 분도 여기서 오늘 올라온 핫딜을 한눈에 볼 수 있어요.", "",
             f"[{day_label}]", ""]
    for name, url, sp in posted:
        lines += [f"{'🌶️' * sp} {name}", url, ""]
    lines += ["🥬 새벽배송 장보기", cfg.oasis_link, "", "※ 가격은 링크에서 확인해 주세요.", FOOTER]
    return "\n".join(lines)
