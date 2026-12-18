"""설정: .env 를 직접 읽는다 (python-dotenv 불필요)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env(ROOT / ".env")


def _b(name: str, default: bool) -> bool:
    v = os.getenv(name, "")
    return default if v == "" else v.lower() in ("1", "true", "yes", "on")


def _i(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except ValueError:
        return default


@dataclass(frozen=True)
class Cfg:
    access_key: str = os.getenv("SHARELINK_ACCESS_KEY", "")
    secret_key: str = os.getenv("SHARELINK_SECRET_KEY", "")
    publisher_id: str = os.getenv("SHARELINK_PUBLISHER_ID", "")
    # 상품 조회 API 인증을 받으면 1 로 바꾼다 → 가격(평소가/핫딜가)이 글에 붙는다
    use_price_api: bool = _b("SHARELINK_PRICE_API", False)

    android_serial: str = os.getenv("ANDROID_SERIAL", "")
    kakao_room_url: str = os.getenv("KAKAO_ROOM_URL", "https://open.kakao.com/o/g4FxJU1i")
    dry_run: bool = _b("KAKAO_DRY_RUN", True)      # 1 이면 입력까지만 하고 전송 안 함
    oasis_link: str = os.getenv("OASIS_LINK", "https://toss.shopping/_m/9Z39d3gg")

    # Slack 반자동 가격 확인 (토큰이 있으면 켜짐)
    slack_token: str = os.getenv("SLACK_BOT_TOKEN", "")
    slack_channel: str = os.getenv("SLACK_CHANNEL_ID", "")
    slack_bot_name: str = os.getenv("SLACK_BOT_NAME", "duri")
    slack_min_spice: int = _i("SLACK_MIN_SPICE", 3)   # 이 등급 이상만 가격을 물어봄
    slack_wait_min: int = _i("SLACK_WAIT_MINUTES", 7)
    precheck_n: int = _i("PRICE_PRECHECK", 3)            # 가격을 먼저 확인해 볼 후보 수
    precheck_wait_min: int = _i("PRICE_PRECHECK_WAIT", 3)  # 후보 하나당 가격 답장 대기(분)
    price_push_gap_sec: int = _i("PRICE_PUSH_GAP_SEC", 60)  # 본폰 가격 확인 알림 사이 최소 간격(초)
    price_cache_hours: int = _i("PRICE_CACHE_HOURS", 3)   # 이 시간 안에 가격을 받은 상품은 Slack에 다시 묻지 않음

    # 발송 규칙
    quiet_start: int = _i("QUIET_START_HOUR", 0)    # 00시(자정)부터
    quiet_end: int = _i("QUIET_END_HOUR", 7)        # 07시까지 쉼
    max_posts_per_day: int = _i("MAX_POSTS_PER_DAY", 60)
    min_gap_min: int = _i("MIN_GAP_MINUTES", 10)
    max_gap_min: int = _i("MAX_GAP_MINUTES", 18)
    delay_min: int = _i("POST_DELAY_MIN", 0)        # 후보 확정 후 랜덤 대기(분)
    delay_max: int = _i("POST_DELAY_MAX", 2)
    repost_days: int = _i("REPOST_DAYS", 2)         # 같은 상품(개수·용량 다른 것 포함) 재게시 금지 기간
    repeat_window_days: int = _i("REPEAT_WINDOW_DAYS", 30)  # 이 기간에 올린 횟수만큼 감점
    repeat_penalty: int = _i("REPEAT_PENALTY", 12)  # 1회당 감점
    pick_top_n: int = _i("PICK_TOP_N", 4)           # 상위 N개 중 랜덤으로 골라 매번 같은 1등만 나오지 않게
    pick_margin: int = _i("PICK_MARGIN", 15)        # 1등과 점수 차이가 이 안쪽인 후보만 랜덤 대상
    max_fail_per_day: int = _i("MAX_FAIL_PER_DAY", 2)  # 전송 실패가 이만큼 쌓인 상품은 오늘 제외

    # 필터
    min_rating: float = 4.6
    min_reviews: int = 500

    db_path: Path = ROOT / "data" / "hotdeal.db"
    log_dir: Path = ROOT / "logs"


cfg = Cfg()
