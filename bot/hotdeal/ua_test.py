"""모바일 브라우저로 열면 가격이 보이는지 확인."""
import re
from playwright.sync_api import sync_playwright
URL = "https://toss.shopping/_m/PPpT2v8"
UAS = {
 "android_chrome": "Mozilla/5.0 (Linux; Android 14; SM-S926N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36",
 "iphone_safari": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
 "kakao_inapp": "Mozilla/5.0 (Linux; Android 14; SM-S926N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36 KAKAOTALK 11.0.0",
}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    for k, ua in UAS.items():
        ctx = b.new_context(user_agent=ua, viewport={"width": 390, "height": 844}, is_mobile=True, locale="ko-KR")
        pg = ctx.new_page()
        pg.goto(URL, wait_until="networkidle", timeout=40000)
        txt = pg.inner_text("body")
        html = pg.content()
        won = re.findall(r"[\d,]{3,}\s*원", txt)
        keys = sorted(set(re.findall(r'"(\w*[Pp]rice\w*)"', html)))[:15]
        print(f"== {k}: url={pg.url[:70]}")
        print("   원 표기:", won[:8])
        print("   price 키:", keys)
        print("   '가격' 포함 줄:", [l for l in txt.splitlines() if "가격" in l][:5])
        ctx.close()
    b.close()
