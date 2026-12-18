"""python -m hotdeal.unit_price_test"""
from .unit_price import analyze, line

CASES = [
    ("코카콜라 제로 355ml 24캔", 10900, 24, 454),
    ("코카콜라 제로 355ml x 24캔", 10900, 24, 454),
    ("코카콜라 제로제로 350ml*24", 15800, 24, 658),
    ("삼다수 2L x 6병", 6600, 6, 1100),
    ("깨끗한나라 화장지 30롤 x 3팩", 29900, 90, 332),
    ("크리넥스 물티슈 100매 10팩", 15900, 10, 1590),
    ("물티슈 70매 x 10팩", 12900, 10, 1290),
    ("신라면 120g 40개입", 28900, 40, 722),
    ("진라면 순한맛 5개입 x 8봉", 25900, 40, 648),
    ("햇반 210g x 24개", 21900, 24, 912),
    ("동원참치 라이트 150g 10캔", 17900, 10, 1790),
    ("계란 30구", 6990, 30, 233),
    ("비비고 왕교자 1.05kg 2봉", 14900, 2, 7450),
    ("다우니 섬유유연제 2L 1+1", 19900, 2, 9950),
    ("맥심 모카골드 커피믹스 12g 180T", 24900, 180, 138),
    ("다이슨 무선청소기 V15", 899000, None, None),
    ("페리오 치약 100g", 2900, None, None),
]

if __name__ == "__main__":
    fail = 0
    for title, price, cnt, per in CASES:
        r = analyze(title, price)
        got = (r.count, r.per_unit) if r else (None, None)
        ok = got == (cnt, per)
        fail += not ok
        print(("✅" if ok else "❌"), title, f"{price:,}원 →", line(r) or "(묶음 아님)",
              "" if ok else f"  기대: {cnt}개 {per}원 / 결과: {got}")
    print("\n모두 통과" if not fail else f"\n{fail}개 실패")
    raise SystemExit(1 if fail else 0)
