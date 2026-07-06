import json
import time
import urllib.parse
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent
INPUT_PATH = ROOT / "stores_geocoded.json"
OUTPUT_PATH = ROOT / "stores_geocoded.json"
FAILURE_PATH = ROOT / "geocode_failures.json"
DELAY_SECONDS = 0.25
KOKUBUNJI_BOUNDS = {
    "min_lat": 35.66,
    "max_lat": 35.75,
    "min_lng": 139.40,
    "max_lng": 139.55,
}


def load_json(path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def search_gsi(query):
    url = "https://msearch.gsi.go.jp/address-search/AddressSearch?q=" + urllib.parse.quote(query)
    request = urllib.request.Request(url, headers={"User-Agent": "bunbun-kokubunji-local-map/0.1"})
    with urllib.request.urlopen(request, timeout=15) as response:
        results = json.loads(response.read().decode("utf-8"))
    if not results:
        return None
    lon, lat = results[0]["geometry"]["coordinates"]
    lat = float(lat)
    lon = float(lon)
    if not (
        KOKUBUNJI_BOUNDS["min_lat"] <= lat <= KOKUBUNJI_BOUNDS["max_lat"]
        and KOKUBUNJI_BOUNDS["min_lng"] <= lon <= KOKUBUNJI_BOUNDS["max_lng"]
    ):
        return None
    return {
        "lat": lat,
        "lng": lon,
        "geocodeDisplayName": results[0].get("properties", {}).get("title", ""),
        "geocodeSource": "GSI",
    }


def candidates(store):
    local = store["localAddress"]
    yield store["address"]
    parts = local.split()
    if len(parts) >= 2:
        yield f"東京都国分寺市{parts[0]} {parts[1]}"


def main():
    stores = load_json(INPUT_PATH, [])
    for store in stores:
        if store.get("geocodeSource") == "GSI":
            lat = store.get("lat")
            lng = store.get("lng")
            if not (
                isinstance(lat, (int, float))
                and isinstance(lng, (int, float))
                and KOKUBUNJI_BOUNDS["min_lat"] <= lat <= KOKUBUNJI_BOUNDS["max_lat"]
                and KOKUBUNJI_BOUNDS["min_lng"] <= lng <= KOKUBUNJI_BOUNDS["max_lng"]
            ):
                store["lat"] = None
                store["lng"] = None
                store["geocodeDisplayName"] = ""
    updated = 0
    for index, store in enumerate(stores, start=1):
        if store.get("lat") and store.get("lng"):
            continue
        result = None
        used_query = None
        for query in candidates(store):
            print(f"[{index}/{len(stores)}] {store['name']} -> {query}", flush=True)
            try:
                result = search_gsi(query)
            except Exception as exc:
                print(f"  error: {exc}", flush=True)
                result = None
            time.sleep(DELAY_SECONDS)
            used_query = query
            if result:
                break
        if result:
            store.update(result)
            store["geocodeQuery"] = used_query
            updated += 1
            save_json(OUTPUT_PATH, stores)

    save_json(OUTPUT_PATH, stores)
    failures = [store for store in stores if not store.get("lat") or not store.get("lng")]
    save_json(FAILURE_PATH, failures)
    geocoded = len(stores) - len(failures)
    print(f"gsi updated: {updated}")
    print(f"geocoded: {geocoded}/{len(stores)}")
    print(f"failures: {len(failures)}")


if __name__ == "__main__":
    main()
