"""텔레그램 없이 글이 어떻게 만들어지는지 미리 보기.

python scripts/preview.py            # 샘플 데이터
python scripts/preview.py manual     # data/manual_products.json
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.pipeline import build_post  # noqa: E402


async def main() -> None:
    source = sys.argv[1] if len(sys.argv) > 1 else "sample"
    made = await build_post(source)
    if made is None:
        print("올릴 특가가 없어요.")
        return
    post_id, text = made
    print(f"===== 글 #{post_id} =====\n{text}")


if __name__ == "__main__":
    asyncio.run(main())
