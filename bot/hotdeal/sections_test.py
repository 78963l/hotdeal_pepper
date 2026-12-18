import json, urllib.parse
from . import sharelink as S
with S.BROWSER_LOCK:
    pw, ctx = S._browser(headless=True)
    try:
        q = urllib.parse.urlencode({"surface": "BEST_RANKING", "moduleVersion": 2, "size": 50})
        j = ctx.request.get(f"{S.CURATION_URL}?{q}", headers={"Referer": S.BEST_PAGE}).json()
        for s in j["success"]["sections"]:
            extra = {k: v for k, v in s.items() if k not in ("items", "titleSegments", "tabs")}
            print(s["sectionCode"], len(s["items"]), json.dumps(extra, ensure_ascii=False)[:300])
            print("   tabs:", [t.get("tabCode") or t for t in s.get("tabs", [])][:10])
        # promotion 페이지가 부르는 API 찾기
        page = ctx.new_page()
        urls = []
        page.on("request", lambda r: urls.append(r.method + " " + r.url) if "api" in r.url else None)
        page.goto("https://sharelink.toss.im/links/best-ranking/promotion?sectionCode=BEST_SELLING", wait_until="networkidle")
        page.wait_for_timeout(2000)
        print("--- promotion API ---")
        for u in urls:
            if "maintenance" not in u: print(u[:250])
    finally:
        ctx.close(); pw.stop()
