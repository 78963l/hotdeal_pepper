"""flow_test 결과 가격으로 숨 물티슈를 카톡방에 실제 게시"""
import re, sqlite3
from . import compose, kakao, sharelink
from .config import cfg
NAME = "숨 시그니처 물티슈, 63gsm, 70매, 10팩"
TACA = 1112440899
txt = open("data/flow_test.txt", encoding="utf-8").read()
m = re.search(r"받은 가격: \((\d+), (\d+|None)\)", txt)
if not m:
    raise SystemExit("flow_test 가격 없음")
sale = int(m.group(1)); orig = None if m.group(2) == "None" else int(m.group(2))
row = sqlite3.connect("data/hotdeal.db").execute("select short_url from links where taca_item_id=?", (TACA,)).fetchone()
url = row[0] if row else sharelink.OpenAPI().issue_link(TACA)
rate = f" ({round((1 - sale / orig) * 100)}%↓)" if orig and orig > sale else ""
lines = [compose.DISCLOSURE, "", f"✅ {NAME}"]
if orig and orig > sale:
    lines.append(f"└ 💰 평소가 {compose._about(orig)}")
lines += [f"└ 🌶️🌶️🌶️ 핫딜가 {compose._won(sale)}{rate}", "", url, "", compose.FOOTER]
text = "\n".join(lines)
print(text, flush=True)
print("카톡:", kakao.send(text), flush=True)
