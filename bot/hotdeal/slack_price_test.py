from . import slack
ts = slack.post("🧪 [본폰 화면 읽기 테스트] 숨 시그니처 물티슈, 63gsm, 70매, 10팩")
slack.post("가격: 6900 14900\n└ 할인율 53% · 1팩당 690원 · 무료배송 · 선착순특가 · 하루 최대 1개\n(본폰 토스 화면에서 자동으로 읽은 값)", ts)
print("ok", ts)
