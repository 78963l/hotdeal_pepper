"""부핸드폰 연결·카톡 화면 구조 확인용 (2주차).

python scripts/kakao_check.py dump   # 지금 폰 화면의 스크린샷 + UI 구조(XML)를 logs/ 에 저장
python scripts/kakao_check.py test   # 장보기방을 열고 '테스트' 입력까지 (KAKAO_DRY_RUN=1 이면 전송 안 함)
"""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import sender_kakao  # noqa: E402
from app.config import settings  # noqa: E402


def dump() -> None:
    import uiautomator2 as u2

    d = u2.connect(settings.android_serial or None)
    print("연결됨:", d.info.get("productName"), d.info.get("sdkInt"))
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    d.screenshot(str(settings.log_dir / f"dump_{stamp}.png"))
    (settings.log_dir / f"dump_{stamp}.xml").write_text(d.dump_hierarchy(), encoding="utf-8")
    print("저장:", settings.log_dir)


def test() -> None:
    print(sender_kakao.send("테스트 메시지입니다 (자동화 점검)"))


if __name__ == "__main__":
    {"dump": dump, "test": test}.get(sys.argv[1] if len(sys.argv) > 1 else "dump", dump)()
