"""Test each photo's published date: does the shore it shows match the lake level that day?

The lake level is read off the photo by finding the level whose modelled water best matches
the photo's dark, blue-green pixels. Writes data/derived/date_check.json, which 05_build.py
uses to drop photos whose date cannot be right.
"""
import concurrent.futures as cf, io, json, math, urllib.request
import numpy as np
from PIL import Image
from rasterio.warp import transform
bed = np.load("data/derived/emergence10.npz")["z"]
bed = np.where(bed == 0, 0, bed)
Z, LV = 15, np.arange(291, 326.1, .5)

def tile(r, x, y):
    for _ in range(3):
        try: return Image.open(io.BytesIO(urllib.request.urlopen(f"https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/WMTS/1.0.0/default028mm/MapServer/tile/{r}/{Z}/{y}/{x}", timeout=40).read())).convert("RGB")
        except Exception: pass

def run(a):
    name, s, o = a
    n = 2 ** Z; fx = (s["lon"] + 180) / 360 * n; fy = (1 - math.asinh(math.tan(math.radians(s["lat"]))) / math.pi) / 2 * n
    x0, y0 = int(fx - .5), int(fy - .5); im = Image.new("RGB", (512, 512))
    for i in (0, 1):
        for j in (0, 1):
            t = tile(o["release"], x0 + i, y0 + j)
            if t is None: return None
            im.paste(t, (i * 256, j * 256))
    c = np.asarray(im, float)[::2, ::2]; X, Y = np.meshgrid(x0 + (np.arange(256) * 2 + 1) / 256, y0 + (np.arange(256) * 2 + 1) / 256)
    lon = X / n * 360 - 180; lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * Y / n))))
    e, nn = transform("EPSG:4326", "EPSG:32638", lon.ravel(), lat.ravel())
    col = ((np.array(e) - 268800) // 10).astype(int).clip(0, bed.shape[1] - 1); row = ((4087200 - np.array(nn)) // 10).astype(int).clip(0, bed.shape[0] - 1)
    b = bed[row, col].reshape(256, 256); wet = c[..., 0] < c[..., 1:].max(-1) - 3
    ok = [float((wet == (b < l)).mean()) for l in LV]; k = int(np.argmax(ok))
    at = float(np.interp(o["level"], LV, ok)) if o["level"] else None
    return dict(site=name, date=o["date"], release=o["release"], level=o["level"], read=float(LV[k]), fit=round(ok[k], 3), at=at and round(at, 3))

if __name__ == "__main__":
    img = json.load(open("data/derived/imagery.json")); D = json.load(open("data/derived/final.json"))
    P = {s["name"]: s for s in D["sites"] + D["mounds"]}
    jobs = [(n, P[n], o) for n, v in img.items() if n in P for o in v]
    with cf.ThreadPoolExecutor(12) as ex: R = [r for r in ex.map(run, jobs) if r]
    json.dump(R, open("data/derived/date_check.json", "w"), ensure_ascii=False, indent=1)
    for d in sorted({r["date"] for r in R}):
        g = [r for r in R if r["date"] == d]
        print(d, "annoncé", g[0]["level"], "n", len(g), "lu", sorted(r["read"] for r in g), "accord max", round(np.median([r["fit"] for r in g]), 2), "à la date", round(np.median([r["at"] or 0 for r in g]), 2))
    print(len(jobs), len(R))
