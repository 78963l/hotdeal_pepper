"""실전 흐름 테스트: Slack 질문 → 본폰 푸시 → 앱 스레드 답장 → 카톡방 실제 게시"""
from . import slack, sharelink, compose, kakao
NAME = "농심 신라면, 120g, 20개"
URL = "https://toss.shopping/_m/t3dpKHMs"
TACA = 1408829939
print("푸시:", sharelink.send_price_push(TACA), flush=True)
p = slack.ask_price(NAME, URL, 3)
print("받은 가격:", p, flush=True)
if p:
    sale, orig = p
    rate = f" ({round((1 - sale / orig) * 100)}%↓)" if orig and orig > sale else ""
    lines = [compose.DISCLOSURE, "", f"✅ {NAME}"]
    if orig and orig > sale:
        lines.append(f"└ 💰 평소가 {compose._about(orig)}")
    lines += [f"└ 🌶️🌶️🌶️ 핫딜가 {compose._won(sale)}{rate}", "", URL, "", compose.FOOTER]
    text = "\n".join(lines)
    print(text, flush=True)
    res = kakao.send(text)
    print("카톡:", res, flush=True)
    slack.post(f"📣 카톡방 게시: {res}", None)
