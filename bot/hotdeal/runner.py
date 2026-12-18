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
from datetime import datetime, timedelta

from . import compose, sharelink, slack, store
from .config import cfg
from .scoring import Scored, deal_ends_today, now, score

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
        recent = store.posted_keys(con, cfg.repost_days)
        history = store.posted_keys(con, cfg.repeat_window_days)
        out = []
        for it in items:
            sc = score(it)
            key = store.product_key(it.name)
            if not sc.reject and store.recently_posted(con, it.taca_item_id):
                sc.reject = f"{cfg.repost_days}일 내 게시함"
            elif not sc.reject and key in recent:
                sc.reject = f"{cfg.repost_days}일 내 같은 상품(개수·용량만 다름) 게시함"
            elif not sc.reject and store.failed_today(con, it.taca_item_id) >= cfg.max_fail_per_day:
                sc.reject = "오늘 전송 실패 반복"
            n = history.get(key, 0)
            if n:
                sc.score -= n * cfg.repeat_penalty            # 자주 올린 스테디셀러는 뒤로
            out.append(sc)
    out.sort(key=lambda s: s.score, reverse=True)
    # 같은 상품의 개수·용량 변형이 함께 랭킹에 있으면 점수 높은 하나만 남김
    seen: set[str] = set()
    for c in out:
        if c.reject:
            continue
        k = store.product_key(c.item.name)
        if k in seen:
            c.reject = "같은 상품의 다른 구성이 더 높음"
        elif k:
            seen.add(k)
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


def pick(ok: list[Scored]) -> Scored:
    """1등과 점수가 비슷한 상위 몇 개 중에서 점수 비례로 랜덤 선택."""
    top = [c for c in ok[:max(1, cfg.pick_top_n)] if ok[0].score - c.score <= cfg.pick_margin]
    if len(top) <= 1:
        return ok[0]
    lo = min(c.score for c in top)
    return random.choices(top, weights=[c.score - lo + 5 for c in top])[0]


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
            if store.posted_today(con, tid, sc.item.name):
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
    7: (5, 10), 8: (5, 10),              # 출근길
    12: (6, 12),                         # 점심
    18: (6, 12), 19: (6, 12),            # 퇴근길
    21: (5, 10), 22: (5, 10),            # 자기 전 쇼핑 + 새벽배송 주문 시간
}


def gap_range(h: int) -> tuple[int, int]:
    return PEAK_GAPS.get(h, (cfg.min_gap_min, cfg.max_gap_min))


def in_quiet(h: int) -> bool:
    return cfg.quiet_start <= h < cfg.quiet_end



def _own_lows(tid: int, price: int) -> tuple[str, int]:
    """직접 쌓은 가격 기록으로 7·14·30일 최저가 여부. (글 표시 문구, 가산점)"""
    best_label, bonus = "", 0
    with store.db() as con:
        for days, pts in ((30, 12), (14, 9), (7, 6)):
            lo, n, first = store.history_low(con, tid, days)
            # 이전 기록이 있고, 그 기간을 어느 정도 덮을 때만 인정 (기록 1개로 '최저가'라 하지 않음)
            if not lo or n < 2 or not first:
                continue
            span = (now() - datetime.fromisoformat(first)).days
            if price <= lo and span >= days * 0.8:   # 기록이 그 기간을 거의 덮을 때만 "N일 중 최저가"
                return f"📉 최근 {days}일 중 최저가", pts
    return best_label, bonus


def _ai_reason(it, n: int, got: list) -> str:
    """왜 이 상품을 골랐는지 한 줄. 가장 강한 근거 하나만."""
    if it.low_label:
        return it.low_label.replace("📉 ", "")                 # 최근 14일 중 최저가
    if it.lowest_30d:
        return "30일 최저가"
    if n >= 2 and all(it.discount_rate >= g[0].item.discount_rate for g in got):
        return f"후보 {n}개 가격 비교 → 할인율 1위"
    if "TRENDING" in it.tags:
        return "오늘 판매 급상승"
    if "BEST_SELLING" in it.tags and it.rank and it.rank <= 20:
        return f"판매 베스트 {it.rank}위"
    if it.reviews >= 10_000:
        return f"리뷰 {it.reviews // 10_000}만 개 · ⭐{it.rating}"
    return ""


_last_price_ask = 0.0   # 마지막 본폰 가격 확인(답 받은) 시각


def precheck_prices(api, pool: list) -> "Scored | None":
    """점수 상위 후보들의 가격을 본폰 앱으로 차례로 받아 보고, 가장 싸진(할인율 큰) 상품을 고른다."""
    global _last_price_ask
    got = []
    for c in pool:
        it = c.item
        try:
            ensure_link(api, c)
        except Exception as e:
            log(f"링크 발급 실패, 후보 제외: {it.name}: {e}")
            continue
        with store.db() as con:
            cached = store.recent_price(con, it.taca_item_id, cfg.price_cache_hours)
        if cached:                                   # 최근에 받은 가격이 있으면 Slack에 다시 묻지 않음
            sale, orig, unit = cached
            ts = None
            log(f"가격 비교 후보(최근 가격 재사용): {it.name}")
        else:
            gap = cfg.price_push_gap_sec - (time.time() - _last_price_ask)
            if gap > 0:                              # 본폰이 앞 알림을 처리할 시간을 줌
                log(f"본폰 알림 간격 {int(gap)}초 대기")
                time.sleep(gap)
            log(f"가격 비교 후보: {it.name}")
            try:
                log(f"토스 앱 가격보기 푸시 {'전송' if sharelink.send_price_push(it.taca_item_id) else '실패'}")
            except Exception as e:
                log(f"토스 푸시 오류: {e}")
            try:
                extra = "(⏳오늘 자정 마감)" if deal_ends_today(it) else ""
                p = slack.ask_price(it.name, it.short_url, c.spice, extra, wait_min=cfg.precheck_wait_min, confirm=False)
            except Exception as e:
                log(f"Slack 오류: {e}")
                p = None
            ts = slack.last_ts
            _last_price_ask = time.time()
            if not p:
                continue
            (sale, orig), unit = p, slack.last_unit
        it.price, it.original_price, it.unit_text = sale, orig, unit
        it.discount_rate = round((1 - sale / orig) * 100) if orig and orig > sale else 0
        label, bonus = _own_lows(it.taca_item_id, sale)
        if not cached:
            with store.db() as con:
                store.add_price(con, it.taca_item_id, sale, orig, unit)
        it.low_label = label
        sc = score(it)
        sc.score += bonus + (15 if it.commission == 5 else 0)
        got.append((sc, ts))
        log(f"  → {sale:,}원 / {orig or '-'} ({it.discount_rate}%↓) {label} 점수 {sc.score:.0f}")
    if not got:
        log("가격 받은 후보가 없어 가격 없이 진행")
        return None
    got.sort(key=lambda x: (not x[0].reject, x[0].score), reverse=True)
    win = got[0][0]
    win.item.ai_reason = _ai_reason(win.item, len(got), got)
    for sc, ts in got:
        if not ts:                                   # 재사용한 가격은 Slack 스레드가 없음
            continue
        try:
            if sc is win:
                slack.post(f"🏆 이걸로 올려요 · {sc.item.discount_rate}%↓ {sc.item.low_label}".strip(), ts)
            else:
                slack.post(f"⏭️ 이번엔 패스 · {sc.item.discount_rate}%↓ (더 싼 후보가 있어요)", ts)
        except Exception:
            pass
    return win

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
    best = ok[0] if preview else pick(ok)
    if preview:
        best.item.short_url = "https://toss.shopping/_m/(발급예정)"
        print("\n--- 다음 글 미리보기 ---\n" + compose.product_post(best))
        return
    waited = 0
    src = "api" if best.item.price else "none"
    if slack.enabled() and best.item.price is None:
        t0 = time.time()
        pool = [c for c in ok if c.spice >= cfg.slack_min_spice][:max(1, cfg.precheck_n)]
        if pool:
            picked = precheck_prices(api, pool)
            if picked:
                best, src = picked, "slack"
        waited = int((time.time() - t0) // 60)
    ensure_link(api, best)
    if not force:
        wait = max(0, random.randint(cfg.delay_min, cfg.delay_max) - waited)
        log(f"후보: {best.item.name} 🌶️{best.spice} → {wait}분 뒤 게시")
        time.sleep(wait * 60)
    post(kind, compose.product_post(best), best, src)



def repost_worker(interval_sec: int = 60) -> None:
    """data/repost_queue.json 에 쌓인 지난 핫딜을 1분에 하나씩 다시 올린다 (게시 간격·중복 계산에는 안 들어감)."""
    import json
    from pathlib import Path
    qf = Path("data/repost_queue.json")
    while True:
        try:
            q = json.loads(qf.read_text(encoding="utf-8")) if qf.exists() else []
        except Exception as e:
            log(f"재게시 목록 읽기 실패: {e}")
            q = []
        if not q:
            time.sleep(30)
            continue
        if Path("data/PAUSE").exists() and Path("data/PAUSE").read_text(encoding="utf-8", errors="ignore").strip().lower().startswith("pause"):
            time.sleep(20)
            continue
        item = q[0]
        try:
            res = send_kakao(item["text"])
            log(f"재게시: {item['name']} ({res}) · 남은 {len(q) - 1}개")
            st = "repost"
        except Exception as e:
            res, st = str(e), "repost_failed"
            log(f"재게시 실패: {item['name']}: {e}")
        with store.db() as con:
            store.log_post(con, "repost", item.get("tid"), item["name"], item.get("url"), item.get("spice") or 0, st, res)
        if st == "repost":
            qf.write_text(json.dumps(q[1:], ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(interval_sec)

def loop(api) -> None:
    log(f"봇 시작 (DRY_RUN={cfg.dry_run}, 가격API={cfg.use_price_api})")
    if slack.enabled():
        import threading
        from . import manual
        threading.Thread(target=manual.watch, args=(api, log, threading.Event()), daemon=True).start()
        log("Slack 수동 올리기 감시 시작 (#toss_check 에 '올려 링크 가격')")
    import threading as _th
    _th.Thread(target=repost_worker, daemon=True).start()
    from pathlib import Path
    paused = False
    while True:
        pf = Path("data/PAUSE")              # 방 이전 등 작업 중엔 잠시 멈춤: 파일 내용이 pause 로 시작하면 멈춤
        if pf.exists() and pf.read_text(encoding="utf-8", errors="ignore").strip().lower().startswith("pause"):
            if not paused:
                log("일시정지 (data/PAUSE 있음)")
                paused = True
            time.sleep(20)
            continue
        if paused:
            log("일시정지 해제")
            paused = False
        t = now()
        h = t.hour
        try:
            with store.db() as con:
                night_done = bool(store.sent_today(con, "night"))
                midnight_done = bool(store.sent_today(con, "midnight"))
            if h == 23 and not night_done and t.minute >= random.randint(5, 40):
                post("night", compose.night_post())
            elif h == 0 and not in_quiet(0) and not midnight_done and t.minute >= 3:   # 자정 휴식이면 건너뜀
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
