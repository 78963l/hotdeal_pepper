"""쉐어링크 웹 화면 구조 조사용 (최초 1회).

1) 크롬 창이 뜨면 쉐어링크에 직접 로그인하세요. (로그인 정보는 이 PC의 data/browser_profile 에만 저장)
2) 왼쪽 메뉴 '링크 → 베스트 랭킹'으로 이동하고, 하루특가·카테고리도 한두 번 눌러 보세요.
3) 터미널로 돌아와 Enter 를 누르면, 그동안 페이지가 받아온 데이터와 화면을 data/debug 에 저장합니다.

저장된 파일 중 상품 목록이 담긴 JSON 과 스크린샷을 공유해 주시면 자동 수집 코드를 완성할게요.
※ 공유 전에 파일에 계좌·주민번호·전화번호 같은 개인정보가 없는지 꼭 확인하세요.
"""
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playwright.async_api import async_playwright  # noqa: E402

from app.config import ROOT, settings  # noqa: E402

OUT = ROOT / "data" / "debug" / datetime.now().strftime("%Y%m%d_%H%M%S")
KEEP_HOST_KEYWORDS = ("toss", "sharelink")


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "responses").mkdir(exist_ok=True)
    n = 0

    async with async_playwright() as pw:
        ctx = await pw.chromium.launch_persistent_context(
            str(settings.sharelink_profile_dir), headless=False, viewport={"width": 1400, "height": 900}
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()

        async def on_response(resp):
            nonlocal n
            try:
                ctype = resp.headers.get("content-type", "")
                if "json" not in ctype or not any(k in resp.url for k in KEEP_HOST_KEYWORDS):
                    return
                body = await resp.json()
                n += 1
                (OUT / "responses" / f"{n:03d}.json").write_text(
                    json.dumps({"url": resp.url, "status": resp.status, "body": body}, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
            except Exception:
                pass

        page.on("response", on_response)
        await page.goto(settings.sharelink_best_url)

        print("\n[1] 브라우저에서 로그인 → '링크 → 베스트 랭킹' 으로 이동해 주세요.")
        print("[2] 하루특가/카테고리도 몇 번 눌러 보세요.")
        await asyncio.to_thread(input, "[3] 다 됐으면 여기서 Enter ▶ ")

        await page.screenshot(path=str(OUT / "page.png"), full_page=True)
        (OUT / "page.html").write_text(await page.content(), encoding="utf-8")
        (OUT / "url.txt").write_text(page.url, encoding="utf-8")
        await ctx.close()

    print(f"\n저장 완료: {OUT}\nJSON 응답 {n}개, 스크린샷, HTML")


if __name__ == "__main__":
    asyncio.run(main())
