from .sharelink import OpenAPI
api = OpenAPI()
for t, n in [("SHOPPING_HOME", "쇼핑홈"), ("SHOPPING_DEALS", "특가지면"), ("FRESH_FOOD", "오아시스"), ("BEAUTY", "뷰티")]:
    try:
        print(f"{n}\t{api.issue_surface(t)}")
    except Exception as e:
        print(f"{n}\t실패 {e}")
