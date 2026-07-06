import json
import re
from pathlib import Path

import pdfplumber


ROOT = Path(__file__).resolve().parent
PDF_PATH = ROOT.parent / "data" / "store_list.pdf"
OUT_PATH = ROOT / "stores.json"
REPORT_PATH = ROOT / "extract_report.json"

TOWNS = [
    "東恋ヶ窪",
    "西恋ヶ窪",
    "西元町",
    "東元町",
    "東戸倉",
    "南町",
    "泉町",
    "本町",
    "本多",
    "富士本",
    "西町",
    "新町",
    "並木町",
    "北町",
    "戸倉",
    "日吉町",
    "内藤",
    "高木町",
    "光町",
]

CATEGORIES = [
    "生鮮食料品（肉・魚・青果・豆腐・乳製品・惣菜・弁当 等）",
    "飲食業（和食・中華・洋食・カフェ 等）",
    "車・二輪車・自転車・ガソリンスタンド",
    "趣味・花園芸・玩具・ペット関連",
    "衣料品・靴・雑貨・寝具",
    "電気製品・時計・メガネ・写真",
    "食料品（米・酒・茶 等）",
    "パン・和菓子・洋菓子",
    "コンビニエンスストア",
    "日用雑貨・燃料",
    "書籍・事務用品",
    "居酒屋・スナック",
    "住まい・環境・冠婚葬祭",
    "スーパーマーケット",
    "ドラッグストア",
    "薬・化粧品",
    "理容・美容",
    "健康・医療",
    "クリーニング",
    "その他",
]


def normalize(line: str) -> str:
    line = re.sub(r"\s+", " ", line).strip()
    # PDF text extraction occasionally merges the last address token into category text.
    line = line.replace("健室康・医療", " 健康・医療")
    return line


def split_store(line: str, line_no: int):
    line = normalize(line)
    category = None
    body = line
    for candidate in sorted(CATEGORIES, key=len, reverse=True):
        if body.endswith(candidate):
            category = candidate
            body = body[: -len(candidate)].strip()
            break
    if not category:
        return None, {"line": line_no, "raw": line, "reason": "category_not_found"}

    town_pattern = "|".join(re.escape(town) for town in sorted(TOWNS, key=len, reverse=True))
    match = re.search(rf"({town_pattern})\s+[0-9０-９]", body)
    if not match:
        return None, {"line": line_no, "raw": line, "reason": "address_not_found"}

    name = body[: match.start()].strip()
    local_address = body[match.start() :].strip()
    if not name or not local_address:
        return None, {"line": line_no, "raw": line, "reason": "empty_name_or_address"}

    return {
        "id": f"store-{line_no:04d}",
        "name": name,
        "localAddress": local_address,
        "address": f"東京都国分寺市{local_address}",
        "category": category,
        "source": "store_list.pdf",
        "sourceLine": line_no,
    }, None


def main():
    stores = []
    failures = []
    seen = set()
    line_no = 0

    with pdfplumber.open(PDF_PATH) as pdf:
        for page_index, page in enumerate(pdf.pages, start=1):
            text = page.extract_text(x_tolerance=1, y_tolerance=3) or ""
            for raw_line in text.splitlines():
                line_no += 1
                line = normalize(raw_line)
                if not line:
                    continue
                store, failure = split_store(line, line_no)
                if failure:
                    failures.append({**failure, "page": page_index})
                    continue
                key = (store["name"], store["localAddress"], store["category"])
                if key in seen:
                    continue
                seen.add(key)
                stores.append(store)

    OUT_PATH.write_text(json.dumps(stores, ensure_ascii=False, indent=2), encoding="utf-8")
    REPORT_PATH.write_text(
        json.dumps(
            {
                "source": str(PDF_PATH),
                "storeCount": len(stores),
                "failureCount": len(failures),
                "failures": failures,
                "categories": sorted({store["category"] for store in stores}),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"stores: {len(stores)}")
    print(f"failures: {len(failures)}")
    if failures[:10]:
        print(json.dumps(failures[:10], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
