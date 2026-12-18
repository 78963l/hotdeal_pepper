"""후추AI 핫딜 봇 메인 루프.

규칙
- 07~22시: 매시 정각 랭킹이 갱신되면 확인 → 새 핫딜이 있고, 직전 글과 60~90분(랜덤) 넘게
  지났고, 하루 상한 이내면 3~25분 랜덤 대기 후 1개 게시
- 23시대: 🌙 새벽배송 마감 전 장보기 글 1개 (고정)
- 00~01시: 새로 열린 하루특가 중 최상위 1개 (고정)
- 02~07시: 쉼

실행:  python -m hotdeal.runner           (계속 실행)
       python -m hotdeal.runner --once    (지금 한 번만 후보 골라 게시 시도)
       python -m hotdeal.runner --preview (게시 없이 후보와 글만 출력)
"""
from __future__ import annotations

import argparse
import random
import sys
import time
import traceback
from datetime import timedelta

from . import compose, sharelink, slack, store
from .config import cfg
from .scoring import Scored, now, score

def log(msg: str) -> None:
    line = f"[{now():%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    cfg.log_dir.mkdir(parents=True, exist_ok=True)
    with open(cfg.log_dir / f"hotdeal_{now():%Y%m%d}.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def send_kakao(text: str) -> str:
    from . import kakao
    from .manual import kakao_lock
    with kakao_lock:                      # 자동 글과 Slack 수동 글이 동시에 폰을 만지지 않게
        return kakao.send(text)


# ---------- 후보 ----------
def candidates(api: sharelink.OpenAPI | None) -> list[Scored]:
    items = sharelink.fetch_ranking()
    # 같은 상품이 여러 섹션에 있으면 하나로
    uniq: dict[int, sharelink.Item] = {}
    for it in items:
        if it.taca_item_id in uniq:
            u = uniq[it.taca_item_id]
            u.tags = sorted(set(u.tags + it.tags))      # 여러 섹션에 걸치면 신호를 합친다
            u.lowest_30d = u.lowest_30d or it.lowest_30d
            u.deal_end_at = u.deal_end_at or it.deal_end_at
            u.views = max(u.views, it.views)
            u.rank = min(u.rank, it.rank)
        else:
            uniq[it.taca_item_id] = it
    items = list(uniq.values())

    if api and cfg.use_price_api:
        det = api.prices([i.taca_item_id for i in items])
        for it in items:
            d = det.get(it.taca_item_id)
            if d:
                it.price = d.get("displayPrice")
                it.original_price = d.get("originalPrice")
                it.discount_rate = d.get("discountRate")
                it.sold_out = it.sold_out or bool(d.get("isSoldOut"))

    with store.db() as con:
        out = []
        for it in items:
            sc = score(it)
            if not sc.reject and store.recently_posted(con, it.taca_item_id):
                sc.reject = f"{cfg.repost_days}일 내 게시함"
            out.append(sc)
    out.sort(key=lambda s: s.score, reverse=True)
    # 통과한 상위 12개만 상세 정보로 보강 → 수수료 5% 우대, 쿠폰·카테고리 1위 가점 후 재정렬
    top = [c for c in out if not c.reject][:12]
    try:
        sharelink.enrich([c.item for c in top])
    except Exception as e:
        log(f"상세 정보 보강 실패: {e}")
    for c in top:
        it = c.item
        if it.sold_out:
            c.reject = "품절"
            continue
        if it.commission == 5:
            c.score += 15
        if "쿠폰 할인" in it.discounts:
            c.score += 5
        if it.cat_rank and it.cat_rank[1] <= 3:
            c.score += 5
    out.sort(key=lambda s: (not s.reject, s.score), reverse=True)
    return out


def ensure_link(api: sharelink.OpenAPI, sc: Scored) -> str:
    with store.db() as con:
        url = store.cached_link(con, sc.item.taca_item_id)
        if not url:
            url = api.issue_link(sc.item.taca_item_id)
            store.save_link(con, sc.item.taca_item_id, url)
    sc.item.short_url = url
    return url


def post(kind: str, text: str, sc: Scored | None = None, price_source: str = "none") -> bool:
    tid = sc.item.taca_item_id if sc else None
    if tid:
        with store.db() as con:
            if store.posted_today(con, tid):
                log(f"오늘 이미 올린 상품이라 건너뜀: {sc.item.name}")
                return False
    name = sc.item.name if sc else kind
    url = sc.item.short_url if sc else cfg.oasis_link
    spice = sc.spice if sc else 0
    try:
        res = send_kakao(text)
        status = "dry" if cfg.dry_run else "sent"
        log(f"게시 {status}: {name} ({res})")
        ok = True
    except Exception as e:
        status, res, ok = "failed", str(e), False
        log(f"게시 실패: {name}: {e}")
    with store.db() as con:
        it = sc.item if sc else None
        store.log_post(con, kind, tid, name, url, spice, status, res,
                       it.price if it else None, it.original_price if it else None,
                       it.discount_rate if it else None, price_source)
    return ok


# ---------- 일정 ----------
# 사람들이 많이 보는 시간대엔 간격을 좁히고, 한산한 시간엔 넓힌다 (분 단위 최소~최대 간격)
PEAK_GAPS = {
    7: (8, 15), 8: (8, 15),              # 출근길
    12: (10, 18),                        # 점심
    18: (10, 18), 19: (10, 18),          # 퇴근길
    21: (8, 15), 22: (8, 15),            # 자기 전 쇼핑 + 새벽배송 주문 시간
}


def gap_range(h: int) -> tuple[int, int]:
    return PEAK_GAPS.get(h, (cfg.min_gap_min, cfg.max_gap_min))


def in_quiet(h: int) -> bool:
    return cfg.quiet_start <= h < cfg.quiet_end


def try_deal(api, *, force=False, preview=False, kind="deal") -> None:
    with store.db() as con:
        n_today = len(store.sent_today(con, "deal"))
        last = store.last_sent_at(con)
    t = now()
    if not force:
        if n_today >= cfg.max_posts_per_day:
            log(f"오늘 상한 {cfg.max_posts_per_day}개 도달 → 건너뜀")
            return
        lo, hi = gap_range(t.hour)
        gap = random.randint(lo, hi)
        if last and t - last < timedelta(minutes=gap):
            log(f"직전 글 {int((t - last).total_seconds() // 60)}분 전 → 건너뜀(간격 {gap}분)")
            return

    cands = candidates(api)
    ok = [c for c in cands if not c.reject]
    if preview:
        from collections import Counter
        tagc = Counter(t for c in cands for t in c.item.tags)
        print(f"후보 {len(cands)}개 (통과 {len(ok)}개) / 섹션별: {dict(tagc)}")
        for c in cands[:15]:
            mark = "✔" if not c.reject else "✘"
            print(f"{mark} {'🌶️' * c.spice:<8} {c.item.name[:40]:<40} {c.reject}")
    if not ok:
        log("새 핫딜 없음")
        return
    best = ok[0]
    if preview:
        best.item.short_url = "https://toss.shopping/_m/(발급예정)"
        print("\n--- 다음 글 미리보기 ---\n" + compose.product_post(best))
        return
    ensure_link(api, best)
    waited = 0
    src = "api" if best.item.price else "none"
    if slack.enabled() and best.spice >= cfg.slack_min_spice and best.item.price is None:
        log(f"Slack 가격 확인 요청: {best.item.name}")
        try:
            ok_push = sharelink.send_price_push(best.item.taca_item_id)
            log(f"토스 앱 가격보기 푸시 {'전송' if ok_push else '실패'}")
        except Exception as e:
            log(f"토스 푸시 오류: {e}")
        t0 = time.time()
        try:
            extra = "(⏳오늘 자정 마감)" if "자정" in compose.product_post(best) else ""
            p = slack.ask_price(best.item.name, best.item.short_url, best.spice, extra)
        except Exception as e:
            log(f"Slack 오류, 가격 없이 진행: {e}")
            p = None
        waited = int((time.time() - t0) // 60)
        if p:
            src = "slack"
            best.item.price, best.item.original_price = p
            best.item.unit_text = slack.last_unit
            if p[1]:
                best.item.discount_rate = round((1 - p[0] / p[1]) * 100)
                best = score(best.item) if best.item.short_url else best
    if not force:
        wait = max(0, random.randint(cfg.delay_min, cfg.delay_max) - waited)
        log(f"후보: {best.item.name} 🌶️{best.spice} → {wait}분 뒤 게시")
        time.sleep(wait * 60)
    post(kind, compose.product_post(best), best, src)


def loop(api) -> None:
    log(f"봇 시작 (DRY_RUN={cfg.dry_run}, 가격API={cfg.use_price_api})")
    if slack.enabled():
        import threading
        from . import manual
        threading.Thread(target=manual.watch, args=(api, log, threading.Event()), daemon=True).start()
        log("Slack 수동 올리기 감시 시작 (#toss_check 에 '올려 링크 가격')")
    while True:
        t = now()
        h = t.hour
        try:
            with store.db() as con:
                night_done = bool(store.sent_today(con, "night"))
                midnight_done = bool(store.sent_today(con, "midnight"))
            if h == 23 and not night_done and t.minute >= random.randint(5, 40):
                post("night", compose.night_post())
            elif h == 0 and not midnight_done and t.minute >= 3:
                try_deal(api, force=True, kind="midnight")   # 새 하루특가 오픈
            elif not in_quiet(h) and h != 0:
                try_deal(api)
        except Exception:
            log("오류:\n" + traceback.format_exc())
        # 다음 확인까지 대기 (2~4분 간격, 실제 게시 간격은 gap_range 가 결정)
        time.sleep(random.randint(120, 240))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--login", action="store_true")
    a = ap.parse_args()
    if a.login:
        sharelink.login()
        return
    try:
        api = sharelink.OpenAPI()
    except sharelink.SharelinkError as e:
        if not a.preview:
            sys.exit(str(e))
        api = None
    if a.preview:
        try_deal(api, force=True, preview=True)
    elif a.once:
        try_deal(api, force=True)
    else:
        loop(api)


if __name__ == "__main__":
    main()
