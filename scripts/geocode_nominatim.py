import json
import time
import urllib.parse
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent
INPUT_PATH = ROOT / "stores.json"
OUTPUT_PATH = ROOT / "stores_geocoded.json"
FAILURE_PATH = ROOT / "geocode_failures.json"
QUERY_CACHE_PATH = ROOT / "geocode_query_cache.json"

USER_AGENT = "bunbun-kokubunji-local-map/0.1 (local personal use)"
DELAY_SECONDS = 1.1


def load_json(path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def search_nominatim(query):
    params = urllib.parse.urlencode(
        {
            "format": "jsonv2",
            "q": query,
            "countrycodes": "jp",
            "limit": "1",
            "accept-language": "ja",
        }
    )
    request = urllib.request.Request(
        f"https://nominatim.openstreetmap.org/search?{params}",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        results = json.loads(response.read().decode("utf-8"))
    if not results:
        return None
    first = results[0]
    return {
        "lat": float(first["lat"]),
        "lng": float(first["lon"]),
        "geocodeDisplayName": first.get("display_name", ""),
        "geocodeSource": "Nominatim",
    }


def query_candidates(store):
    address = store["address"]
    local = store["localAddress"]
    # Try the exact address first, then a simpler address if building details confuse geocoding.
    candidates = [address]
    parts = local.split()
    if len(parts) >= 2:
        candidates.append(f"東京都国分寺市{parts[0]} {parts[1]}")
    candidates.append(f"{store['name']} {address}")
    seen = set()
    for candidate in candidates:
        if candidate not in seen:
            seen.add(candidate)
            yield candidate


def main():
    stores = load_json(INPUT_PATH, [])
    existing = load_json(OUTPUT_PATH, [])
    query_cache = load_json(QUERY_CACHE_PATH, {})
    by_id = {}
    source_by_id = {store["id"]: store for store in stores}
    for store in existing:
        source = source_by_id.get(store.get("id"))
        if (
            source
            and source.get("name") == store.get("name")
            and source.get("localAddress") == store.get("localAddress")
        ):
            by_id[store["id"]] = store
    by_address = {
        store.get("localAddress"): {
            "lat": store.get("lat"),
            "lng": store.get("lng"),
            "geocodeDisplayName": store.get("geocodeDisplayName", ""),
            "geocodeSource": store.get("geocodeSource", "Nominatim"),
            "geocodeQuery": store.get("geocodeQuery", ""),
        }
        for store in by_id.values()
        if store.get("localAddress") and store.get("lat") and store.get("lng")
    }
    failures = []

    for index, store in enumerate(stores, start=1):
        current = by_id.get(store["id"], store)
        if current.get("lat") and current.get("lng"):
            continue
        if store["localAddress"] in by_address:
            by_id[store["id"]] = {**store, **by_address[store["localAddress"]]}
            continue

        result = None
        used_query = None
        for query in query_candidates(store):
            print(f"[{index}/{len(stores)}] {store['name']} -> {query}", flush=True)
            if query in query_cache:
                result = query_cache[query]
            else:
                result = search_nominatim(query)
                query_cache[query] = result
                save_json(QUERY_CACHE_PATH, query_cache)
                time.sleep(DELAY_SECONDS)
            used_query = query
            if result:
                break

        if result:
            by_id[store["id"]] = {**store, **result, "geocodeQuery": used_query}
            by_address[store["localAddress"]] = result
        else:
            by_id[store["id"]] = {**store, "lat": None, "lng": None, "geocodeSource": "Nominatim"}
            failures.append(store)

        ordered = [by_id.get(store["id"], store) for store in stores]
        save_json(OUTPUT_PATH, ordered)
        save_json(FAILURE_PATH, failures)

    ordered = [by_id.get(store["id"], store) for store in stores]
    save_json(OUTPUT_PATH, ordered)
    save_json(FAILURE_PATH, [store for store in ordered if not store.get("lat") or not store.get("lng")])
    geocoded = sum(1 for store in ordered if store.get("lat") and store.get("lng"))
    print(f"geocoded: {geocoded}/{len(ordered)}")
    print(f"failures: {len(ordered) - geocoded}")


if __name__ == "__main__":
    main()
