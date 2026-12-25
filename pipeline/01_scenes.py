"""Choose clear Sentinel-2 dates spread over the full range of Mosul lake levels."""
import collections, datetime as dt, json, re, urllib.request

html = open("data/raw/dahiti_118.html", encoding="utf8").read()
raw = json.loads(re.search(r'data_water_level = JSON.parse\("(\[\[.*?\]\])"', html).group(1))
levels = [(dt.datetime.fromtimestamp(a / 1000, dt.timezone.utc).replace(tzinfo=None), v) for a, v in raw]
json.dump([[t.strftime("%Y-%m-%d"), round(v, 2)] for t, v in levels], open("data/derived/levels.json", "w"))


def level_at(t, max_gap=25):
    before = [x for x in levels if x[0] <= t]
    after = [x for x in levels if x[0] >= t]
    if not before or not after:
        return None
    b, a = before[-1], after[0]
    gap = (a[0] - b[0]).total_seconds()
    if gap > max_gap * 86400:
        return None
    return b[1] if gap == 0 else b[1] + (a[1] - b[1]) * (t - b[0]).total_seconds() / gap


def search(tile):
    url = "https://earth-search.aws.element84.com/v1/search"
    out, body = [], {"collections": ["sentinel-2-l2a"], "limit": 100,
        "datetime": "2016-06-01T00:00:00Z/2026-12-25T00:00:00Z",
        "query": {"eo:cloud_cover": {"lt": 5}, "grid:code": {"eq": "MGRS-" + tile},
                  "s2:nodata_pixel_percentage": {"lt": 60}}}
    while True:
        req = urllib.request.Request(url, json.dumps(body).encode(), {"content-type": "application/json"})
        j = json.load(urllib.request.urlopen(req, timeout=90))
        out += j["features"]
        nxt = [l for l in j["links"] if l["rel"] == "next"]
        if not nxt or not j["features"]:
            return out
        body = nxt[0]["body"]


by = {t: {} for t in ("38SKF", "38SLF")}
for t in by:
    for f in search(t):
        by[t].setdefault(f["properties"]["datetime"][:10], f)
    print(t, len(by[t]))
# Tiles are chosen independently: the per-pixel fit tolerates missing coverage.
out = []
for t in by:
    bins = collections.defaultdict(list)
    for d, f in by[t].items():
        lv = level_at(dt.datetime.fromisoformat(d) + dt.timedelta(hours=8))
        if lv is not None:
            p = f["properties"]
            bins[int(lv)].append((p["eo:cloud_cover"] + p["s2:nodata_pixel_percentage"] / 10, d, lv, f))
    n = []
    for b in sorted(bins):
        seen = set()
        for _, d, lv, f in sorted(bins[b], key=lambda c: c[:2]):
            if d[:4] in seen:
                continue
            seen.add(d[:4])
            a = f["assets"]
            out.append({"tile": t, "date": d, "level": round(lv, 2),
                        "green": a["green"]["href"], "swir16": a["swir16"]["href"],
                        "scl": a["scl"]["href"], "visual": a["visual"]["href"],
                        "boa": f["properties"].get("earthsearch:boa_offset_applied"),
                        "baseline": f["properties"].get("s2:processing_baseline")})
            n.append(round(lv))
            if len(seen) == 2:
                break
    print(t, len(n), n)
json.dump(out, open("data/derived/scenes.json", "w"), indent=1)
