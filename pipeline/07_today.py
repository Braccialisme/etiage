"""Estimate the lake level from the newest clear Sentinel-2 scenes, by matching the water mask to the lake-bed model."""
import importlib.util, json, urllib.request
import numpy as np
from rasterio.enums import Resampling
spec = importlib.util.spec_from_file_location("b", "pipeline/02b_water10.py")
b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b); w = b.w
Z = np.load("data/derived/emergence10.npz")["z"]
body = {"collections": ["sentinel-2-l2a"], "limit": 60, "datetime": "2026-10-25T00:00:00Z/2026-12-26T00:00:00Z",
        "query": {"grid:code": {"in": ["MGRS-38SKF", "MGRS-38SLF"]}, "eo:cloud_cover": {"lt": 60}}}
j = json.load(urllib.request.urlopen(urllib.request.Request("https://earth-search.aws.element84.com/v1/search", json.dumps(body).encode(), {"content-type": "application/json"}), timeout=60))
out = []
for f in sorted(j["features"], key=lambda f: f["properties"]["datetime"]):
    a = f["assets"]
    try:
        g = w.read(a["green"]["href"], Resampling.nearest).astype("f4"); s = w.read(a["swir16"]["href"], Resampling.bilinear).astype("f4"); c = w.read(a["scl"]["href"], Resampling.nearest)
    except Exception as e: print("skip", f["id"], e); continue
    ok = (g > 0) & (s > 0) & ~np.isin(c, [0, 1, 3, 8, 9, 10, 11]) & (Z > 300) & (Z < 326)
    if ok.sum() < 150000: continue
    wet = g > s; L = np.arange(300, 326, .1)
    hw, _ = np.histogram(Z[ok & wet], L); hd, _ = np.histogram(Z[ok & ~wet], L)
    cost = hw[::-1].cumsum()[::-1] + np.concatenate([[0], hd.cumsum()[:-1]])
    i = cost.argmin(); o = {"date": f["properties"]["datetime"][:10], "id": f["id"], "level": round(float(L[i]), 1), "miss": round(float(cost[i] / ok.sum()), 4), "km2": round(float(ok.sum() * 1e-4)), "cloud": round(f["properties"]["eo:cloud_cover"], 1)}
    out.append(o); print(o)
json.dump(out, open("data/derived/today.json", "w"), indent=1)
