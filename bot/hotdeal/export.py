"""게시 기록을 엑셀에서 열 수 있는 CSV 로 내보낸다 → data/게시기록.csv"""
import csv
from .config import cfg
from .store import db

out = cfg.db_path.parent / "게시기록.csv"
with db() as con, open(out, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["날짜시각", "종류", "상품명", "tacaItemId", "쉐어링크", "할인가", "정가", "할인율%", "가격출처", "등급(🌶️)", "결과"])
    for r in con.execute("SELECT * FROM posts ORDER BY at DESC"):
        w.writerow([r["at"][:16].replace("T", " "), r["kind"], r["name"], r["taca_item_id"], r["url"],
                    r["price"], r["original_price"], r["discount_rate"], r["price_source"], r["spice"], r["status"]])
print("저장:", out)
