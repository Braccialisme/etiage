"""French reservoirs: on which clear Sentinel-2 dates is each drowned village out of the water?

The outline of the houses was traced by eye on the IGN 1950-1965 aerial photos (data/france.json).
For each clear date since 2017, measures the share of that outline that is dry, on 10 m pixels.
Writes data/derived/france_raw.json.
"""
import concurrent.futures as cf, json, os, urllib.request
import numpy as np, rasterio
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.warp import transform, transform_geom
from rasterio.windows import from_bounds
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="1", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif")
V = json.load(open("data/france.json"))["villages"]

def scenes(v):
    out, body = [], {"collections": ["sentinel-2-l2a"], "datetime": "2017-01-01T00:00:00Z/2026-12-25T00:00:00Z", "limit": 200,
        "intersects": {"type": "Point", "coordinates": [v["lon"], v["lat"]]}, "query": {"eo:cloud_cover": {"lt": 40}}}
    url = "https://earth-search.aws.element84.com/v1/search"
    while True:
        r = json.load(urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=90))
        out += r["features"]; n = [l for l in r["links"] if l["rel"] == "next"]
        if not n: break
        body = n[0]["body"]
    d = {}
    for f in out: d[f["properties"]["datetime"][:10]] = f      # one per day
    return d

N = 100   # window side in 10 m pixels

def read(href, v):
    with rasterio.open(href) as s:
        (x,), (y,) = transform("EPSG:4326", s.crs, [v["lon"]], [v["lat"]]); x, y = round(x, -1), round(y, -1); h = N * 5
        return s.read(1, window=from_bounds(x - h, y - h, x + h, y + h, s.transform), out_shape=(N, N), boundless=True, fill_value=0).astype(float), (s.crs, x - h, y + h)

def one(a):
    v, day, f = a
    try:
        A = f["assets"]; scl, (crs, x, y) = read(A["scl"]["href"], v)
        g = transform_geom("EPSG:4326", crs, {"type": "Polygon", "coordinates": [v["ring"]]})
        near = geometry_mask([g], (N, N), from_origin(x, y, 10, 10), invert=True)
        if np.isin(scl, (0, 1, 3, 8, 9, 10))[near].mean() > .05: return None
        g, s = read(A["green"]["href"], v)[0], read(A["swir16"]["href"], v)[0]
        wet = (g - s) / np.maximum(g + s, 1) > 0
        return dict(date=day, dry=round(float(1 - wet[near].mean()), 3), n=int(near.sum()), snow=round(float((scl == 11)[near].mean()), 2), id=f["id"], tci=A["visual"]["href"])
    except Exception as e: return dict(date=day, error=str(e)[:80])

R = {}
for v in V:
    sc = scenes(v)
    with cf.ThreadPoolExecutor(24) as ex: r = [x for x in ex.map(one, [(v, d, f) for d, f in sorted(sc.items())]) if x]
    ok = [x for x in r if "dry" in x]; R[v["name"]] = ok
    print(v["name"], "scenes", len(sc), "clear", len(ok), "errors", len(r) - len(ok), "out", sum(x["dry"] > .8 for x in ok), "partly", sum(.2 < x["dry"] <= .8 for x in ok), "pixels", ok[0]["n"], flush=True)
    json.dump(R, open("data/derived/france_raw.json", "w"))
