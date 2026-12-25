"""French villages: drop false "dry" dates caused by cloud, count by year and month, and cut out the lowest-water image.

A dry reading counts only if the nearest clear dates before and after, within 40 days, are also dry (median of the three).
"submerged" in data/france.json: every dry reading left was checked by eye and is cloud or shadow, so all count as wet.
Writes data/derived/france.json and site/assets/fr_*.jpg.
"""
import datetime as dt, json, math, statistics as st
import numpy as np, rasterio
from PIL import Image
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling, transform
R = json.load(open("data/derived/france_raw.json")); V = json.load(open("data/france.json"))["villages"]
day = lambda s: dt.date.fromisoformat(s)
for v in V:
    r = sorted(R[v["name"]], key=lambda x: x["date"]); ok = []
    for i, x in enumerate(r):
        near = [r[j]["dry"] for j in (i - 1, i + 1) if 0 <= j < len(r) and abs((day(r[j]["date"]) - day(x["date"])).days) <= 40]
        if near: ok.append((x, st.median([x["dry"], *near]) if len(near) == 2 else min(x["dry"], *near)))
    if v.get("submerged"): ok = [(x, 0) for x, _ in ok]
    D = [(x["date"], d) for x, d in ok]
    v["n"], v["out"] = len(D), sum(d > .5 for _, d in D)
    v["years"] = {str(y): [sum(a[:4] == str(y) for a, _ in D), sum(a[:4] == str(y) and d > .5 for a, d in D), round(max([d for a, d in D if a[:4] == str(y)] or [0]), 2)] for y in range(2017, 2027)}
    v["months"] = [[sum(int(a[5:7]) == m for a, _ in D), sum(int(a[5:7]) == m and d > .5 for a, d in D)] for m in range(1, 13)]
    v["max"] = round(max(d for _, d in D), 2)
    k = 2950; lat = k / 111320; lon = lat / math.cos(math.radians(v["lat"]))
    v["box"] = [[round(v["lon"] - lon, 6), round(v["lat"] - lat, 6)], [round(v["lon"] + lon, 6), round(v["lat"] + lat, 6)]]   # pan limit
    if v["max"] > .2:
        x = max(ok, key=lambda q: (round(q[1], 2), q[0]["dry"], q[0]["date"]))[0]
        X, Y = (a[0] for a in transform("EPSG:4326", "EPSG:3857", [v["lon"]], [v["lat"]])); h = 3000 / math.cos(math.radians(v["lat"])); n = 600
        out = np.zeros((3, n, n), "uint8"); T = from_bounds(X - h, Y - h, X + h, Y + h, n, n)
        with rasterio.open(x["tci"]) as s:
            for b in (1, 2, 3): reproject(rasterio.band(s, b), out[b - 1], dst_transform=T, dst_crs="EPSG:3857", resampling=Resampling.cubic)
        f = f"site/assets/fr_{v['lake'][0].lower()}_{v['name'].split()[0].lower()}.jpg"
        hi = max(np.percentile(out, 99), 60); Image.fromarray(np.clip(out * (235 / hi), 0, 255).astype("uint8").transpose(1, 2, 0)).save(f, quality=76, optimize=True)
        (w, e), (so, no) = transform("EPSG:3857", "EPSG:4326", [X - h, X + h], [Y - h, Y + h])
        v["low"] = {"date": x["date"], "dry": x["dry"], "file": f, "box": [round(q, 6) for q in (w, so, e, no)]}
    print(v["name"], v["n"], v["out"], v["max"], v.get("low", {}).get("date"), {k: a[1] for k, a in v["years"].items()}, [f"{b}/{a}" for a, b in v["months"]])
json.dump(V, open("data/derived/france.json", "w"), ensure_ascii=False, indent=1)
