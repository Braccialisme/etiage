"""List fine imagery at each site: Wayback release, true capture date, resolution, lake level that day."""
import concurrent.futures as cf, datetime as dt, json, math, os, urllib.parse, urllib.request
cfg = json.load(urllib.request.urlopen("https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json"))
rel = sorted((v["itemTitle"][-11:-1], k, v["metadataLayerUrl"]) for k, v in cfg.items())
# Where the page asks for the capture date of whatever is on screen.
if os.path.exists("data/derived/imagery.json"):
    used = {o["release"] for v in json.load(open("data/derived/imagery.json")).values() for o in v}
    used.add(rel[-1][1])   # release numbers are not in date order; rel is
    json.dump({"latest": rel[-1][1], "urls": {k: cfg[k]["metadataLayerUrl"] for k in sorted(used, key=int)}}, open("data/derived/wayback_meta.json", "w"), indent=1)
lv = [(dt.date.fromisoformat(a), b) for a, b in json.load(open("data/derived/levels.json"))]
Z = 17

def level(d):
    b = [x for x in lv if x[0] <= d]; a = [x for x in lv if x[0] >= d]
    if not a or not b or (a[0][0] - b[-1][0]).days > 45: return None
    n = (a[0][0] - b[-1][0]).days
    return round(b[-1][1] + (a[0][1] - b[-1][1]) * ((d - b[-1][0]).days / n if n else 0), 1)

def get(url):
    for _ in range(3):
        try: return urllib.request.urlopen(url, timeout=40).read()
        except Exception as e: err = e
    return None

def site(s):
    n = 2 ** Z; x = int((s["lon"] + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(s["lat"]))) / math.pi) / 2 * n)
    out, seen = [], set()
    for date, k, meta in rel:
        t = get(f"https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/WMTS/1.0.0/default028mm/MapServer/tile/{k}/{Z}/{y}/{x}")
        if not t or hash(t) in seen: continue
        seen.add(hash(t))
        q = urllib.parse.urlencode({"f": "json", "where": "1=1", "returnGeometry": "false", "geometryType": "esriGeometryPoint",
            "inSR": 4326, "spatialRel": "esriSpatialRelIntersects", "outFields": "SRC_DATE2,SRC_RES,SRC_DESC,NICE_DESC",
            "geometry": json.dumps({"x": s["lon"], "y": s["lat"], "spatialReference": {"wkid": 4326}})})
        for layer in (6, 5, 7, 4):          # zoom 17 first, then neighbours
            j = get(f"{meta}/{layer}/query?{q}"); f = json.loads(j).get("features") if j else None
            if f: break
        if not f: continue
        a = f[0]["attributes"]; d = a.get("SRC_DATE2")
        if not d: continue
        d = dt.datetime.fromtimestamp(d / 1000, dt.timezone.utc).date()
        out.append({"release": k, "published": date, "date": str(d), "res": a["SRC_RES"], "sensor": a["SRC_DESC"], "by": a["NICE_DESC"], "level": level(d)})
    best = {}
    for o in out: best[(o["date"])] = o   # keep the latest release of each capture
    return s["name"], sorted(best.values(), key=lambda o: o["date"])

# Run with "mounds" to list imagery for the candidate mounds, kept in private/.
import os, sys
if "mounds" in sys.argv:
    M = json.load(open("private/mounds.json")); picks = json.load(open("private/mound_picks.json"))
    with cf.ThreadPoolExecutor(3) as ex: extra = dict(ex.map(site, [dict(name=n, lon=M[i]["lon"], lat=M[i]["lat"]) for i, n in ((int(k), v[0]) for k, v in picks.items())]))
    json.dump(extra, open("private/imagery_mounds.json", "w"), ensure_ascii=False, indent=1)
    for k, v in extra.items(): print(k, [(o["date"], o["level"], o["res"]) for o in v])
    sys.exit()
S = json.load(open("data/derived/sites.json"))["sites"]
with cf.ThreadPoolExecutor(12) as ex: R = dict(ex.map(site, [s for s in S if s["status"] in ("cyclic", "deep")]))
json.dump(R, open("data/derived/imagery.json", "w"), ensure_ascii=False, indent=1)
for k, v in R.items(): print(k, [(o["date"], o["level"], o["res"], o["sensor"]) for o in v])
