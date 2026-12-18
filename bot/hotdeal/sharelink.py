"""쉐어링크 데이터/링크.

- 랭킹(공개): sharelink.toss.im/api-public/... 큐레이션 섹션 (가격 없음)
- Open API: 토큰 발급, 링크 발급(키만 있으면 됨), 상품 상세(가격, 인증 필요)
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Optional

from .config import cfg

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
CURATION_URL = "https://sharelink.toss.im/api-public/v3/shopping/sharelink/curation-sections"
OPENAPI = "https://sharelink.toss.im/openapi"
TOKEN_URL = "https://oauth2.cert.toss.im/token"


class SharelinkError(RuntimeError):
    pass


@dataclass
class Item:
    taca_item_id: int
    product_id: int
    name: str
    headline: str
    rating: float
    reviews: int
    sold_out: bool
    section: str                      # TODAY_DEAL 등
    rank: int
    deal_end_at: Optional[str]        # "2026-12-19T00:00:00"
    lowest_30d: bool
    views: int
    oasis: bool
    adult: bool
    link_ok: bool
    # 가격 (인증 후에만 채워짐)
    price: Optional[int] = None
    original_price: Optional[int] = None
    discount_rate: Optional[int] = None
    short_url: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    # 상세(v2/products)에서 채우는 정보
    commission: Optional[int] = None      # 수수료율 % (3 또는 5)
    discounts: list[str] = field(default_factory=list)   # 선착순특가, 쿠폰 할인 …
    free_delivery: bool = False
    arrival: Optional[str] = None         # 도착 예정일 YYYY-MM-DD
    cat_rank: Optional[tuple] = None      # (카테고리명, 순위)
    remaining: Optional[int] = None
    unit_text: str = ""                   # 1팩당 690원
    low_label: str = ""                   # 📉 최근 14일 중 최저가 (직접 쌓은 가격 기록 기준)
    ai_reason: str = ""                   # 🤖 AI 분석 한 줄 (왜 골랐는지)


def _req(url: str, *, method="GET", data: bytes | None = None, headers: dict | None = None, timeout=20) -> dict:
    h = {"User-Agent": UA, "Accept": "application/json"}
    h.update(headers or {})
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:300]
        raise SharelinkError(f"HTTP {e.code} {url}: {body}") from None


# ---------- 랭킹 (공개) ----------
def parse_items(items: list, code: str) -> list[Item]:
    out: list[Item] = []
    if True:
        for it in items:
            taca = it.get("taca") or {}
            pv = taca.get("productView") or {}
            dc = taca.get("displayContext") or {}
            if not pv.get("tacaItemId"):
                continue
            out.append(Item(
                taca_item_id=int(pv["tacaItemId"]),
                product_id=int(pv.get("productId") or it.get("productId") or 0),
                name=pv.get("displayName", "").strip(),
                headline=(pv.get("headlineText") or "").strip(),
                rating=float(pv.get("reviewScore") or 0),
                reviews=int(pv.get("reviewCount") or 0),
                sold_out=bool(pv.get("isSoldOut")),
                section=code,
                rank=int(it.get("rank") or 999),
                deal_end_at=pv.get("epicDealEndAt"),
                lowest_30d=bool(dc.get("isLowestPriceIn30Days") or it.get("hasMinPrice30dBadge")),
                views=int(dc.get("pageViewCount") or 0),
                oasis=(pv.get("partnerMallType") == "OASIS"),
                adult=bool(pv.get("isAdultProduct")),
                link_ok=bool((it.get("linkIssueAvailability") or {}).get("available", True)),
                tags=[code],
            ))
    return out


def parse_curation(j: dict) -> list[Item]:
    if j.get("resultType") != "SUCCESS":
        raise SharelinkError(f"랭킹 조회 실패: {str(j)[:300]}")
    out: list[Item] = []
    for sec in j["success"].get("sections", []):
        out += parse_items(sec.get("items", []), sec.get("sectionCode", ""))
    return out


# 섹션별로 더 깊게 가져올 개수 (섹션 전체 목록 API: curation-sections/{CODE}/items)
DEEP_SECTIONS = {"GOOD_PRICE": 160, "BEST_SELLING": 60, "TRENDING": 40, "HIGH_CONVERSION": 40}


def _fetch_section(ctx, code: str, limit: int) -> list[Item]:
    out: list[Item] = []
    cursor = None
    while len(out) < limit:
        q = {"size": 20}
        if cursor:
            q["nextCursor"] = cursor
        r = ctx.request.get(f"{CURATION_URL}/{code}/items?{urllib.parse.urlencode(q)}", headers={"Referer": BEST_PAGE})
        j = r.json()
        if j.get("resultType") != "SUCCESS":
            break
        succ = j["success"]
        items = succ.get("items") or []
        out += parse_items(items, code)
        cursor = (succ.get("paging") or {}).get("nextCursor") or succ.get("nextCursor")
        if not cursor or not items:
            break
    return out[:limit]


import threading
BROWSER_LOCK = threading.Lock()   # 전용 크롬 프로필은 한 번에 하나만 열 수 있음
PROFILE_DIR = cfg.db_path.parent / "browser_profile"
BEST_PAGE = "https://sharelink.toss.im/links/best-ranking"


def _browser(headless: bool):
    """로그인 세션을 보관하는 전용 크롬 프로필 (data/browser_profile)."""
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        ctx = pw.chromium.launch_persistent_context(str(PROFILE_DIR), channel="chrome", headless=headless)
    except Exception:
        ctx = pw.chromium.launch_persistent_context(str(PROFILE_DIR), headless=headless)
    return pw, ctx


def login() -> None:
    """크롬 창을 띄워 사람이 쉐어링크에 직접 로그인한다. 세션은 프로필에 남는다."""
    pw, ctx = _browser(headless=False)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(BEST_PAGE)
    print("열린 크롬 창에서 쉐어링크에 로그인하세요. 베스트 랭킹이 보이면 이 창에서 Enter.")
    input()
    ok = _fetch_with_browser(ctx)
    print(f"확인: 랭킹 {len(ok)}개 읽음" if ok else "아직 로그인이 안 된 것 같아요")
    ctx.close(); pw.stop()


def _fetch_with_browser(ctx, size: int = 50) -> list[Item]:
    q = urllib.parse.urlencode({"surface": "BEST_RANKING", "moduleVersion": 2, "size": size})
    r = ctx.request.get(f"{CURATION_URL}?{q}", headers={"Referer": BEST_PAGE})
    j = r.json()
    if r.status == 401 or j.get("resultType") != "SUCCESS":
        raise SharelinkError("쉐어링크 로그인이 만료됐어요. L_sharelink_login.bat 으로 다시 로그인해 주세요.")
    items = parse_curation(j)
    for code, lim in DEEP_SECTIONS.items():
        try:
            items += _fetch_section(ctx, code, lim)
        except Exception:
            pass
    return items


def fetch_ranking(size: int = 50) -> list[Item]:
    """로그인 세션(전용 크롬 프로필)으로 랭킹을 읽는다. 창은 띄우지 않는다."""
    with BROWSER_LOCK:
        pw, ctx = _browser(headless=True)
        try:
            return _fetch_with_browser(ctx, size)
        finally:
            ctx.close(); pw.stop()


# ---------- Open API ----------
class OpenAPI:
    def __init__(self) -> None:
        if not (cfg.access_key and cfg.secret_key and cfg.publisher_id):
            raise SharelinkError(".env 에 SHARELINK_ACCESS_KEY / SECRET_KEY / PUBLISHER_ID 를 넣어주세요")
        self._tok: Optional[str] = None
        self._exp = 0.0

    def token(self) -> str:
        if self._tok and time.time() < self._exp - 120:
            return self._tok
        body = urllib.parse.urlencode({
            "grant_type": "client_credentials", "client_id": cfg.access_key,
            "client_secret": cfg.secret_key, "scope": "sharelink:read sharelink:write",
        }).encode()
        j = _req(TOKEN_URL, method="POST", data=body,
                 headers={"Content-Type": "application/x-www-form-urlencoded"})
        self._tok = j["access_token"]
        self._exp = time.time() + int(j.get("expires_in", 3600))
        return self._tok

    def _h(self) -> dict:
        return {"Authorization": f"Bearer {self.token()}"}

    def issue_link(self, taca_item_id: int) -> str:
        data = json.dumps({"tacaItemId": taca_item_id, "publisherId": cfg.publisher_id}).encode()
        j = _req(f"{OPENAPI}/links", method="POST", data=data,
                 headers={**self._h(), "Content-Type": "application/json"})
        if j.get("resultType") != "SUCCESS":
            raise SharelinkError(f"링크 발급 실패: {j.get('error')}")
        return j["success"]["shortUrl"]

    def issue_link_taca(self, taca_id: int) -> str:
        data = json.dumps({"tacaId": taca_id, "publisherId": cfg.publisher_id}).encode()
        j = _req(f"{OPENAPI}/links", method="POST", data=data,
                 headers={**self._h(), "Content-Type": "application/json"})
        if j.get("resultType") != "SUCCESS":
            raise SharelinkError(f"링크 발급 실패: {j.get('error')}")
        return j["success"]["shortUrl"]

    def issue_surface(self, landing_type: str) -> str:
        """지면 링크: SHOPPING_HOME / SHOPPING_DEALS / FRESH_FOOD / BEAUTY"""
        data = json.dumps({"landingType": landing_type, "publisherId": cfg.publisher_id}).encode()
        j = _req(f"{OPENAPI}/links", method="POST", data=data,
                 headers={**self._h(), "Content-Type": "application/json"})
        if j.get("resultType") != "SUCCESS":
            raise SharelinkError(f"지면 링크 실패: {j.get('error')}")
        return j["success"]["shortUrl"]

    def prices(self, ids: list[int]) -> dict[int, dict]:
        """상품 상세(가격). 인증 전이면 빈 dict."""
        if not ids:
            return {}
        q = urllib.parse.urlencode({"tacaItemIds": ",".join(map(str, ids[:30]))})
        j = _req(f"{OPENAPI}/products/detail?{q}", headers=self._h())
        if j.get("resultType") != "SUCCESS":
            code = (j.get("error") or {}).get("errorCode")
            if code == "SHARELINK_OPENAPI_PARTNER_NOT_AUTHORIZED":
                return {}
            raise SharelinkError(f"상품 상세 실패: {j.get('error')}")
        return {int(x["tacaItemId"]): x for x in j["success"].get("items", [])}


PUSH_URL = "https://sharelink.toss.im/api-public/v3/shopping/sharelink/push/pdp-landing"


def send_price_push(taca_item_id: int) -> bool:
    """웹의 '앱에서 가격 보기' 와 같은 동작: 본폰 토스 앱으로 상품 페이지 푸시를 보낸다."""
    with BROWSER_LOCK:
        pw, ctx = _browser(headless=True)
        try:
            r = ctx.request.post(PUSH_URL, data=json.dumps({"tacaItemId": taca_item_id}),
                                 headers={"Content-Type": "application/json", "Referer": BEST_PAGE})
            return r.ok and r.json().get("resultType") == "SUCCESS"
        finally:
            ctx.close(); pw.stop()


DETAIL_URL = "https://sharelink.toss.im/api-public/v3/shopping/sharelink/v2/products/{}"


def enrich(items: list[Item]) -> None:
    """상위 후보의 수수료율·쿠폰·배송·카테고리 순위를 채운다 (로그인 세션 필요)."""
    if not items:
        return
    with BROWSER_LOCK:
        pw, ctx = _browser(headless=True)
        try:
            for it in items:
                try:
                    j = ctx.request.get(DETAIL_URL.format(it.taca_item_id), headers={"Referer": BEST_PAGE}).json()
                    s = j.get("success") or {}
                    it.commission = s.get("commissionRate")
                    it.discounts = [d.get("title") for d in (s.get("discountInfo") or []) if d.get("title")]
                    dp = ((s.get("deliveryInfo") or {}).get("deliveryPolicy") or {})
                    it.free_delivery = dp.get("deliveryFeeType") == "FREE"
                    it.arrival = (s.get("deliveryInfo") or {}).get("arrivalDate")
                    cr = s.get("categoryRanking") or {}
                    if cr.get("rank"):
                        it.cat_rank = (cr.get("categoryName"), cr.get("rank"))
                    st = ((s.get("productInfo") or {}).get("stock") or {})
                    it.remaining = st.get("remainingQuantity")
                    if st.get("isSoldOut"):
                        it.sold_out = True
                except Exception:
                    continue
        finally:
            ctx.close(); pw.stop()
