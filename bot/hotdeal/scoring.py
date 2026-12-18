"""핫딜 선별과 🌶️ 등급.

가격이 있으면(인증 후) 할인율 중심, 없으면 하루특가·30일 최저가·평점·리뷰·조회수로 매긴다.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .config import cfg
from .sharelink import Item

KST = timezone(timedelta(hours=9))


def now() -> datetime:
    return datetime.now(KST)


def deal_ends_today(it: Item, t: datetime | None = None) -> bool:
    if not it.deal_end_at:
        return False
    try:
        end = datetime.fromisoformat(it.deal_end_at.replace("Z", ""))
    except ValueError:
        return False
    t = (t or now()).replace(tzinfo=None)
    return t < end <= t + timedelta(hours=24)


@dataclass
class Scored:
    item: Item
    spice: int          # 1~4
    score: float        # 정렬용
    reject: str = ""    # 비어 있으면 통과


def reject_reason(it: Item) -> str:
    if it.sold_out:
        return "품절"
    if it.adult:
        return "성인 상품"
    if not it.link_ok:
        return "링크 발급 불가"
    if it.rating < cfg.min_rating:
        return f"평점 {it.rating} (기준 {cfg.min_rating}↑)"
    if it.reviews < cfg.min_reviews:
        return f"리뷰 {it.reviews:,}개 (기준 {cfg.min_reviews}↑)"
    if it.discount_rate is not None and it.discount_rate < 10:
        return f"할인 {it.discount_rate}%뿐"
    return ""


def score(it: Item) -> Scored:
    r = reject_reason(it)
    if it.discount_rate is not None:                       # 가격 있음 (인증 후)
        d = it.discount_rate
        spice = 4 if d >= 50 else 3 if d >= 35 else 2 if d >= 20 else 1
        if it.lowest_30d and spice < 4:
            spice += 1
        s = d + (10 if deal_ends_today(it) else 0) + (5 if it.lowest_30d else 0)
    else:                                                  # 가격 없음
        pts = 0
        pts += 2 if deal_ends_today(it) else 0
        pts += 2 if it.lowest_30d else 0
        pts += 1 if it.rating >= 4.8 else 0
        pts += 1 if it.reviews >= 10_000 else 0
        pts += 1 if it.views >= 100_000 else 0
        pts += 2 if "GOOD_PRICE" in it.tags else 0        # 최근 대비 가격 혜택이 좋은 상품
        pts += 1 if "TRENDING" in it.tags else 0          # 평소 대비 판매 급상승
        pts += 1 if "HIGH_CONVERSION" in it.tags else 0   # 구매 전환율 높음
        pts += 1 if "BEST_SELLING" in it.tags and it.rank <= 20 else 0
        spice = 4 if pts >= 7 else 3 if pts >= 5 else 2 if pts >= 3 else 1
        s = pts * 10 + min(it.views, 500_000) / 50_000 - it.rank * 0.1
    return Scored(it, spice, s, r)
