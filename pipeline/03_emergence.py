"""Per pixel, find the lake level above which it is under water; then sample every site."""
import os, datetime as dt, json, importlib.util
import numpy as np, rasterio, shapefile
from rasterio.warp import transform
from scipy import ndimage as ndi

spec = importlib.util.spec_from_file_location("w", "pipeline/02_water.py")
w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
sc = sorted(json.load(open("data/derived/scenes.json")), key=lambda s: s["level"])
stack = [np.load(f"data/derived/masks/{s['tile']}_{s['date']}.npz")["m"] for s in sc]
lv = np.array([s["level"] for s in sc])

# Threshold k: every observation before k should be land, every one from k on should be water.
n = sum((m != 255).astype("i2") for m in stack)
nw = sum((m == 1).astype("i2") for m in stack)
cost = n - nw                      # k = 0: always water, errors are the land observations
best = cost.copy()
k_lo, k_hi = np.zeros(cost.shape, "i2"), np.zeros(cost.shape, "i2")
wet_after = nw.copy()              # water observations left above the threshold
wet_best = nw.copy()
for i, m in enumerate(stack):
    cost = cost + (m == 1) - (m == 0)
    wet_after = wet_after - (m == 1)
    better, tie = cost < best, cost == best
    best[better], k_lo[better], wet_best[better] = cost[better], i + 1, wet_after[better]
    k_hi[better | tie] = i + 1
# Ties come from dates where the tile had no data: centre the threshold between them.
edges = np.concatenate([[lv[0]], (lv[1:] + lv[:-1]) / 2, [lv[-1]]])
z = ((edges[k_lo] + edges[k_hi]) / 2).astype("f4")
z[k_lo == 0] = 0                   # under water in every observation
z[wet_best == 0] = 999             # never under water
err = best / np.maximum(n, 1)
z[(n < 10)] = 999
lab, _ = ndi.label(z < 330)
sizes = np.bincount(lab.ravel()); sizes[0] = 0
lake = lab == sizes.argmax()
z[~lake] = 999
np.savez_compressed("data/derived/emergence.npz", z=z, err=err.astype("f4"))
print("lake km2 max", lake.sum() * .0004, "always wet", (z == 0).sum() * .0004, "median err", np.median(err[lake]))

levels = [(dt.date.fromisoformat(a), b) for a, b in json.load(open("data/derived/levels.json"))]
last_t, last = levels[-1]
print("last level", last_t, last)

def winter(y, start=(11, 19)):
    """Level on the start date and the lowest level seen until 1 March."""
    s = dt.date(y, *start)
    near = min(levels, key=lambda x: abs((x[0] - s).days))
    after = [b for a, b in levels if s <= a < dt.date(y + 1, 3, 1)]
    return (near[1], min(after + [near[1]])) if abs((near[0] - s).days) < 25 and len(after) >= 4 else None

W = {y: winter(y) for y in range(2003, 2026)}
W = {y: v for y, v in W.items() if v}
print("winters", {y: (round(a, 1), round(b - a, 1)) for y, (a, b) in W.items()})
ymin = {}
for a, b in levels:
    if a.year >= 2009:
        ymin[a.year] = min(b, ymin.get(a.year, 999))

r = shapefile.Reader("data/raw/titolo/sites_mosul_points.shp")
sites = []
for x in r.iterShapeRecords():
    lon, lat = x.shape.points[0]
    X, Y = transform("EPSG:4326", "EPSG:32638", [lon], [lat])
    c, l = int((X[0] - w.X0) / 20), int((w.Y1 - Y[0]) / 20)
    inside = 0 <= c < w.W and 0 <= l < w.H
    s = {"name": x.record[1], "lon": round(lon, 5), "lat": round(lat, 5), "col": c, "row": l}
    if inside:
        v = float(z[l, c]); p = z[max(l - 3, 0):l + 4, max(c - 3, 0):c + 4]
        s["z"] = round(v, 1); s["err"] = round(float(err[l, c]), 3)
        q = np.where(p > 900, 330, np.where(p == 0, 288, p))
        s["lo"], s["hi"] = round(float(np.percentile(q, 10)), 1), round(float(np.percentile(q, 90)), 1)
        s["status"] = "deep" if v == 0 else "shore" if v > 900 else "cyclic"
    else:
        s["status"] = "outside"
    sites.append(s)
# Outlines, traced or published, replace the single point where we have one.
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
O = json.load(open("data/outlines.json"))
if os.path.exists("private/outlines.json"): O["traced"].update(json.load(open("private/outlines.json")))
polys = {x.record[0]: x.shape.points for x in shapefile.Reader("data/raw/titolo/sites_mosul_polys.shp").iterShapeRecords()}
zf = np.where(z == 0, 288, np.where(z > 900, 330, z))

def outline_levels(rings, step=5):
    P = [p for r in rings for p in r]
    x0, x1 = min(p[0] for p in P) - step, max(p[0] for p in P) + step
    y0, y1 = min(p[1] for p in P) - step, max(p[1] for p in P) + step
    nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    inside = np.zeros((ny, nx), bool)
    for r in rings:
        inside |= ~geometry_mask([{"type": "Polygon", "coordinates": [r + r[:1]]}], (ny, nx), from_origin(x0, y1, step, step))
    rr, cc = np.nonzero(inside)
    X, Y = x0 + (cc + .5) * step, y1 - (rr + .5) * step
    v = ndi.map_coordinates(zf, [(w.Y1 - Y) / 20 - .5, (X - w.X0) / 20 - .5], order=1)
    return v, len(v) * step * step / 1e4

for s in sites:
    n = s["name"]; s["basis"] = "unresolved" if n in O["unresolved"] else "point"
    if n in O["traced"]:
        rings, s["basis"] = [[tuple(p) for p in r] for r in O["traced"][n]["rings"]], O["traced"][n]["basis"]
    elif n in O["published"]:
        rings, s["basis"] = [list(zip(*transform("EPSG:4326", "EPSG:32638", *zip(*polys[O["published"][n]]))))], "published"
    else:
        rings = None
    if rings:
        v, ha = outline_levels(rings)
        s["z_point"] = s["z"]; s["ha"] = round(ha, 1)
        # z: first tenth of the outline is out. lo: nine tenths are out.
        s["lo"], s["mid"], s["hi"] = (round(float(a), 1) for a in np.percentile(v, [10, 50, 90]))
        s["z"] = s["hi"]; s["status"] = "cyclic"
        print("OUTLINE", n, s["basis"], s["ha"], "ha  point", s["z_point"], " starts", s["hi"], " half", s["mid"], " nearly all", s["lo"])
    if s["status"] == "cyclic":
        s["p_winter"] = round(float(np.mean([last + (b - a) < s["z"] for a, b in W.values()])), 3)
        s["years"] = [y for y in sorted(ymin) if ymin[y] < s["z"]]
        if rings:
            s["p_full"] = round(float(np.mean([last + (b - a) < s["lo"] for a, b in W.values()])), 3)
            s["years_full"] = [y for y in sorted(ymin) if ymin[y] < s["lo"]]

K = next(s for s in sites if s["name"] == "Kemune"); episodes = []
for e in O["kemune_episodes"]:
    v = [b for a, b in levels if dt.date.fromisoformat(e["from"]) <= a <= dt.date.fromisoformat(e["to"])]
    episodes.append({"label": e["label"], "min": min(v), "max": max(v), "out": min(v) < K["lo"], "old": min(v) < K.get("z_point", K["z"])})
    print("KEMUNE", episodes[-1])
json.dump({"episodes": episodes, "sites": sites, "last": [str(last_t), last], "winters": len(W), "ymin": ymin}, open("data/derived/sites.json", "w"), ensure_ascii=False, indent=1)
for s in sorted(sites, key=lambda s: (s["status"], s.get("z", 0))):
    print(s["status"], s["name"], s.get("z"), s.get("lo"), s.get("hi"), s.get("err"), s.get("p_winter"), len(s.get("years", [])))
