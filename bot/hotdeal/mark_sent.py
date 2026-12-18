from . import store
with store.db() as con:
    store.log_post(con, "deal", 1408829939, "농심 신라면, 120g, 20개", "https://toss.shopping/_m/t3dpKHMs", 3, "sent", "흐름 테스트로 게시")
print("기록 완료")
