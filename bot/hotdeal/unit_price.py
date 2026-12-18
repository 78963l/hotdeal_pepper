"""묶음 상품 개당 가격 분석.

상품명에서 수량을 읽어 개당 가격과 100ml/100g당 가격을 계산한다.

    >>> line(analyze("코카콜라 제로 355ml x 24캔", 10900))
    '🧮 개당 454원 (24개) · 100ml당 128원'
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# 개수 단위 (숫자 뒤)
COUNT_UNITS = [
    "개입", "개", "입", "캔", "병", "팩", "봉", "봉지", "롤", "매", "장", "포", "구",
    "알", "정", "박스", "box", "ea", "EA", "세트", "족", "켤레", "통", "컵",
    "스틱", "캡슐", "티백", "봉입", "번들", "묶음", "T",
]
# 묶음(바깥) 단위: "30롤 x 3팩"처럼 곱한다
PACK_UNITS = {"팩", "박스", "box", "세트", "묶음", "번들", "봉", "통"}
# 한 팩 안의 낱장·낱알: 팩 단위와 같이 나오면 팩 개수로 센다 (물티슈 100매 10팩 → 10개)
SHEET_UNITS = {"매", "장", "정", "알", "포"}

_COUNT_ALT = "|".join(re.escape(u) for u in sorted(COUNT_UNITS, key=len, reverse=True))
_MUL_RE = re.compile(rf"(\d+)\s*({_COUNT_ALT})\s*[xX×*]\s*(\d+)\s*({_COUNT_ALT})?")
_VOL_MUL_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:ml|l|g|kg)\s*[xX×*]\s*(\d+)", re.I)
_ALL_RE = re.compile(rf"(\d+)\s*({_COUNT_ALT})(?![가-힣])")
_PLUS_RE = re.compile(r"(\d+)\s*\+\s*(\d+)(?!\s*(?:ml|g|kg|l))", re.I)
_VOLUME_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(ml|mL|ML|l|L|리터)(?![a-zA-Z])")
_WEIGHT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(g|G|kg|KG|Kg|그램|킬로)(?![a-zA-Z])")


@dataclass
class UnitPrice:
    count: float
    basis: str
    per_unit: int
    per_100: int | None = None
    per_100_unit: str | None = None   # "ml" | "g"


def _count(title: str) -> tuple[float, str] | None:
    t = title.replace(",", "")
    plus = _PLUS_RE.search(t)

    m = _MUL_RE.search(t)
    if m:
        a, b = int(m.group(1)), int(m.group(3))
        if m.group(2) in SHEET_UNITS and b > 1:
            return b, f"{b}{m.group(4) or '개'} ({a}{m.group(2)}씩)"
        if a > 0 and b > 0:
            return a * b, f"{a}{m.group(2)} × {b}{m.group(4) or ''}"

    m = _VOL_MUL_RE.search(t)
    if m and int(m.group(1)) > 1:
        n = int(m.group(1))
        return n, f"{n}개"

    found = [(int(x.group(1)), x.group(2)) for x in _ALL_RE.finditer(t)]
    found = [(n, u) for n, u in found if 0 < n < 10000]

    if len(found) >= 2:
        sheet = next(((n, u) for n, u in found if u in SHEET_UNITS), None)
        pack = next(((n, u) for n, u in found if u not in SHEET_UNITS and n > 1), None)
        if sheet and pack:
            return pack[0], f"{pack[0]}{pack[1]} ({sheet[0]}{sheet[1]}씩)"
        inner = next(((n, u) for n, u in found if u not in PACK_UNITS), None)
        outer = next(((n, u) for n, u in found if u in PACK_UNITS and (n, u) != inner), None)
        if inner and outer and inner[0] > 1 and outer[0] > 1:
            return inner[0] * outer[0], f"{inner[0]}{inner[1]} × {outer[0]}{outer[1]}"

    if found:
        n, u = max(found, key=lambda x: x[0])
        if n > 1:
            if plus:
                base, bonus = int(plus.group(1)), int(plus.group(2))
                return n * (base + bonus) / base, f"{n}{u} {plus.group(0)}"
            return n, f"{n}{u}"

    if plus:
        n = int(plus.group(1)) + int(plus.group(2))
        return n, plus.group(0).replace(" ", "")
    return None


def _size(title: str) -> tuple[str, float] | None:
    v = _VOLUME_RE.search(title)
    if v:
        n = float(v.group(1))
        return "ml", n * 1000 if v.group(2) in ("l", "L", "리터") else n
    w = _WEIGHT_RE.search(title)
    if w:
        n = float(w.group(1))
        return "g", n * 1000 if w.group(2) in ("kg", "KG", "Kg", "킬로") else n
    return None


def analyze(title: str, price: int | None) -> UnitPrice | None:
    """묶음이 아니거나 수량을 못 읽으면 None."""
    if not title or not price or price <= 0:
        return None
    c = _count(title)
    if not c or c[0] <= 1:
        return None
    count, basis = c
    r = UnitPrice(count=count, basis=basis, per_unit=round(price / count))
    s = _size(title)
    if s and s[1] > 0:
        r.per_100 = round(price / (s[1] * count) * 100)
        r.per_100_unit = s[0]
    return r


def line(r: UnitPrice | None) -> str:
    """카톡 글에 넣을 한 줄. 묶음이 아니면 빈 문자열."""
    if not r:
        return ""
    cnt = int(r.count) if float(r.count).is_integer() else r.count
    out = f"🧮 개당 {r.per_unit:,}원 ({cnt}개)"
    if r.per_100:
        out += f" · 100{r.per_100_unit}당 {r.per_100:,}원"
    return out
