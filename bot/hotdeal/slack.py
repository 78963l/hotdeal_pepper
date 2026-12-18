"""Slack 반자동 가격 확인.

봇이 후보를 #toss_check 에 올리면, 사람이 본폰에서 링크를 열어 가격을 보고
스레드에 "판매가 정가" (예: 7660 16000, 정가는 생략 가능) 로 답한다.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request

from .config import cfg

API = "https://slack.com/api/"
last_unit = ""   # 본폰 앱이 보낸 '단위:' (예: 1팩당 690원)


def enabled() -> bool:
    return bool(cfg.slack_token and cfg.slack_channel)


def _call(method: str, params: dict, post: bool = True) -> dict:
    h = {"Authorization": f"Bearer {cfg.slack_token}"}
    if post:
        req = urllib.request.Request(API + method, data=json.dumps(params).encode(),
                                     headers={**h, "Content-Type": "application/json; charset=utf-8"})
    else:
        req = urllib.request.Request(API + method + "?" + urllib.parse.urlencode(params), headers=h)
    with urllib.request.urlopen(req, timeout=20) as r:
        j = json.loads(r.read().decode())
    if not j.get("ok"):
        raise RuntimeError(f"Slack {method} 실패: {j.get('error')}")
    return j


def post(text: str, thread_ts: str | None = None) -> str:
    p = {"channel": cfg.slack_channel, "text": text, "unfurl_links": False}
    if cfg.slack_bot_name:                       # chat:write.customize 권한이 있으면 표시 이름 지정
        p["username"] = cfg.slack_bot_name
    if thread_ts:
        p["thread_ts"] = thread_ts
    return _call("chat.postMessage", p)["ts"]


def parse_price(text: str) -> tuple[int, int | None] | None:
    nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", text)]
    nums = [n for n in nums if n >= 100]
    if not nums:
        return None
    if len(nums) == 1:
        return nums[0], None
    sale, orig = min(nums[:2]), max(nums[:2])     # 순서 상관없이: 작은 값 = 할인가, 큰 값 = 정가
    if orig == sale or orig > sale * 10:          # 같거나 터무니없으면 다시 묻기
        return None
    return sale, orig


def ask_price(name: str, url: str, spice: int, extra: str = "") -> tuple[int, int | None] | None:
    """가격을 물어보고 답을 기다린다. 시간 안에 답이 없거나 '패스'면 None."""
    ts = post(f"{'🌶️' * spice} *{name}*{(' ' + extra) if extra else ''}\n{url}\n"
              f"👉 스레드에 답장: `할인가 정가` (예: `7660 16000`, 순서 상관없음, 정가 생략 가능)\n"
              f"   `패스` = 가격 없이 올리기 · {cfg.slack_wait_min}분 안에 답이 없으면 가격 없이 올라가요")
    end = time.time() + cfg.slack_wait_min * 60
    seen: set[str] = set()
    while time.time() < end:
        time.sleep(20)
        try:
            msgs = _call("conversations.replies", {"channel": cfg.slack_channel, "ts": ts}, post=False)["messages"]
        except Exception:
            continue
        for m in msgs[1:]:
            t0 = m.get("text", "")
            if m["ts"] in seen or (m.get("bot_id") and not t0.startswith("가격:")):   # 본폰 앱의 '가격:' 답장은 받음
                continue
            seen.add(m["ts"])
            t = m.get("text", "").strip()
            global last_unit
            um = re.search(r"단위:\s*(.+)", t)
            last_unit = um.group(1).strip() if um else ""
            if t.startswith("가격:"):
                t = t.split("\n", 1)[0][3:]
            if "패스" in t or t.lower() == "pass":
                post("👌 가격 없이 올릴게요", ts)
                return None
            p = parse_price(t)
            if p:
                post(f"✅ 판매가 {p[0]:,}원" + (f" / 정가 {p[1]:,}원" if p[1] else "") + " 으로 올릴게요", ts)
                return p
            post("❓ 숫자를 못 읽었어요. `7660 16000` 처럼 판매가 먼저 보내 주세요", ts)
    post("⏰ 답이 없어서 가격 없이 올릴게요", ts)
    return None
