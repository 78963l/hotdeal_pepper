"""카카오톡 발송 (USB 연결 부폰, uiautomator2).

⚠️ 비공식 자동화라 제재 위험이 있다. 우리 방에만, 사람 같은 간격으로 보낸다.
2026-12 Galaxy S24+ 에서 확인한 요소 ID:
  입력창 com.kakao.talk:id/message_edit_text / 전송 com.kakao.talk:id/send_button_layout
"""
from __future__ import annotations

import time

from .config import cfg
from .scoring import now

PKG = "com.kakao.talk"
INPUT = [{"resourceId": f"{PKG}:id/message_edit_text"}, {"className": "android.widget.EditText"}]
SEND = [{"resourceId": f"{PKG}:id/send_button_layout"}, {"resourceId": f"{PKG}:id/send"}, {"description": "전송"}]


class KakaoError(RuntimeError):
    pass


def _find(d, cands, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        for sel in cands:
            el = d(**sel)
            if el.exists:
                return el
        time.sleep(0.5)
    return None


def _shot(d, tag):
    cfg.log_dir.mkdir(parents=True, exist_ok=True)
    p = cfg.log_dir / f"kakao_{now():%Y%m%d_%H%M%S}_{tag}.png"
    try:
        d.screenshot(str(p))
    except Exception:
        pass
    return p


def _free_uiautomation(serial: str | None) -> None:
    """다른 도구(mobile-mcp 등)가 폰의 UiAutomation 을 잡고 있으면 풀어 준다."""
    import adbutils
    dev = adbutils.adb.device(serial) if serial else adbutils.adb.device()
    pkgs = dev.shell("pm list packages").splitlines()
    for line in pkgs:
        name = line.replace("package:", "").strip()
        if any(k in name.lower() for k in ("mobilenext", "devicekit", "mobilecli")):
            dev.shell(f"am force-stop {name}")
    # 화면 제어 에이전트(app_process, shell 권한)를 모두 종료 → uiautomator2 가 새로 띄움
    for line in dev.shell("ps -A -o USER,PID,NAME").splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0] == "shell" and parts[2] == "app_process":
            dev.shell(f"kill {parts[1]}")


def send(text: str) -> str:
    import uiautomator2 as u2
    d = None
    for attempt in range(2):
        try:
            d = u2.connect(cfg.android_serial or None)
            d.info
            break
        except Exception:
            if attempt:
                raise
            _free_uiautomation(cfg.android_serial or None)   # mobile-mcp 등과 충돌 시 정리 후 재시도
            time.sleep(3)
    d.screen_on()
    time.sleep(1)
    try:
        d.unlock()                         # 화면 잠금이 '스와이프/없음'일 때만 풀림 (패턴·PIN은 못 품)
    except Exception:
        d.swipe_ext("up", 0.8)
    time.sleep(1)
    if "keyguard" in (d.dump_hierarchy() or "") and "lockPatternView" in d.dump_hierarchy():
        raise KakaoError("부폰이 패턴 잠금 상태예요. 화면 잠금을 '없음'으로 바꿔 주세요.")
    d.open_url(cfg.kakao_room_url)          # 이미 참여한 방이면 바로 채팅방이 열림
    time.sleep(4)
    box = _find(d, INPUT)
    if box is None:
        raise KakaoError(f"입력창 없음. 스크린샷 {_shot(d, 'no_input')}")
    box.click()
    time.sleep(0.6)
    box.set_text(text)
    time.sleep(1.2)
    if cfg.dry_run:
        _shot(d, "dry")
        box.set_text("")                    # 드라이런: 입력만 확인하고 지움
        return "DRY_RUN(입력 확인 후 지움)"
    btn = _find(d, SEND, 5)
    if btn is None:
        raise KakaoError(f"전송 버튼 없음. 스크린샷 {_shot(d, 'no_send')}")
    btn.click()
    time.sleep(2)
    d.press("back")                          # 채팅방에서 나와 두기
    return "전송 완료"
