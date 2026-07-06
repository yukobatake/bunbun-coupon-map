# ぶんぶん商品券 対象店舗マップ

国分寺市「ぶんぶん商品券」の対象店舗を地図で確認するための非公式な静的サイトです。

## Site

This repository is intended to run on GitHub Pages. Open `index.html` or publish the repository root with GitHub Pages.

## Data Source

- Source PDF: https://kokubunji2026.com/common/images/store_list.pdf
- Source site: https://kokubunji2026.com/list/
- Extracted stores: 550
- Geocoded stores: 550
- Last generated: 2026-07-07

## Notes

- This is not an official Kokubunji City site.
- Store information may change. Check the official campaign site for authoritative details.
- The map uses Leaflet and OpenStreetMap tiles.
- The store coordinates were generated from the PDF addresses using Nominatim and GSI address search. Some pins may be approximate, especially where multiple shops share the same building address.

## Local Development

```sh
python3 -m http.server 5173
```

Then open:

```text
http://localhost:5173/
```

## Update Data

The scripts in `scripts/` document the extraction and geocoding workflow used to produce `stores_geocoded.json`.

