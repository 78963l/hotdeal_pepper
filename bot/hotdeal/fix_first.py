from .store import db
with db() as con:
    con.execute("UPDATE posts SET price=10800, original_price=20000, discount_rate=46, price_source='slack' "
                "WHERE status='sent' AND name LIKE '맛꾼 메추리알%' AND price IS NULL")
print("ok")
