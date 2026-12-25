"""Final site table from the 10 m lake-bed model, today's estimated level, photos and candidate mounds."""
import concurrent.futures as cf, datetime as dt, json, math, os, urllib.error, urllib.request
import numpy as np, shapefile
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.warp import transform
from scipy import ndimage as ndi
X0, Y1 = 264000 + 4800, 4100000 - 12800
z = np.load("data/derived/emergence10.npz")["z"]; zf = np.where(z == 0, 288, np.where(z > 900, 330, z))
O = json.load(open("data/outlines.json"))
if os.path.exists("private/outlines.json"): O["traced"].update(json.load(open("private/outlines.json")))
lv = [(dt.date.fromisoformat(a), b) for a, b in json.load(open("data/derived/levels.json"))]
toll = lambda P: [[round(a, 6), round(b, 6)] for a, b in zip(*transform("EPSG:32638", "EPSG:4326", *zip(*P)))]

# Level read from recent images, averaged per day over both tiles.
days = {}
for t in json.load(open("data/derived/today.json")):
    if t["date"] > str(lv[-1][0]) and t["cloud"] < 15 and t["miss"] < .04: days.setdefault(t["date"], []).append(t["level"])
est = [[d, round(float(np.mean(v)), 1)] for d, v in sorted(days.items())]
now = next(e for e in est if e[0] == "2026-12-23"); nd = dt.date.fromisoformat(now[0]); print("now", now, est)

def winter(y):
    s = dt.date(y, nd.month, nd.day); near = min(lv, key=lambda x: abs((x[0] - s).days))
    after = [b for a, b in lv if s <= a < dt.date(y + 1, 3, 15)]
    return min(after + [near[1]]) - near[1] if abs((near[0] - s).days) <= 20 and len(after) >= 3 else None
drops = {y: winter(y) for y in range(2002, 2026)}; drops = {y: round(d, 1) for y, d in drops.items() if d is not None}; print("drops", drops)
ymin = {}
for a, b in lv:
    if a.year >= 2009: ymin[a.year] = min(b, ymin.get(a.year, 999))

def stats(rings, step=2.5):
    P = [p for r in rings for p in r]; x0, y1 = min(p[0] for p in P) - 5, max(p[1] for p in P) + 5
    nx, ny = int((max(p[0] for p in P) + 5 - x0) / step), int((y1 - min(p[1] for p in P) + 5) / step); m = np.zeros((ny, nx), bool)
    for r in rings: m |= ~geometry_mask([{"type": "Polygon", "coordinates": [list(r) + [r[0]]]}], (ny, nx), from_origin(x0, y1, step, step))
    rr, cc = np.nonzero(m); X, Y = x0 + (cc + .5) * step, y1 - (rr + .5) * step
    v = ndi.map_coordinates(zf, [(Y1 - Y) / 10 - .5, (X - X0) / 10 - .5], order=1, mode="nearest"); return np.percentile(v, [10, 90]), len(v) * step * step / 1e4

polys = {x.record[0]: x.shape.points for x in shapefile.Reader("data/raw/titolo/sites_mosul_polys.shp").iterShapeRecords()}
img = json.load(open("data/derived/imagery.json")); out = []
for x in shapefile.Reader("data/raw/titolo/sites_mosul_points.shp").iterShapeRecords():
    n = x.record[1]; lon, lat = x.shape.points[0]; X, Y = (a[0] for a in transform("EPSG:4326", "EPSG:32638", [lon], [lat]))
    r, c = int((Y1 - Y) / 10), int((X - X0) / 10); s = dict(name=n, lon=round(lon, 6), lat=round(lat, 6), basis="unresolved" if n in O["unresolved"] else "point", why=O["unresolved"].get(n))
    inside = 0 <= r < z.shape[0] and 0 <= c < z.shape[1]; v = float(np.median(z[max(r - 1, 0):r + 2, max(c - 1, 0):c + 2])) if inside else 999
    s["status"] = "deep" if v == 0 else "shore" if v > 900 else "cyclic"; s["z"] = round(v, 1); rings = None
    if n in O["traced"]: rings, s["basis"] = O["traced"][n]["rings"], O["traced"][n]["basis"]
    elif n in O["published"]: rings, s["basis"] = [list(zip(*transform("EPSG:4326", "EPSG:32638", *zip(*polys[O["published"][n]]))))], "published"
    if rings:
        (lo, hi), ha = stats(rings); s.update(lo=round(float(lo), 1), z=round(float(hi), 1), ha=round(ha, 1), status="cyclic", rings=[toll(list(q) + [q[0]]) for q in rings])
        s["p_full"] = sum(now[1] + d < s["lo"] for d in drops.values()); s["years_full"] = [y for y in ymin if ymin[y] < s["lo"]]
    elif n in O["levels"]:
        s.update(O["levels"][n], status="cyclic"); s["p_full"] = sum(now[1] + d < s["lo"] for d in drops.values()); s["years_full"] = [y for y in ymin if ymin[y] < s["lo"]]
    if s["status"] == "cyclic": s["p_winter"] = sum(now[1] + d < s["z"] for d in drops.values()); s["years"] = [y for y in ymin if ymin[y] < s["z"]]
    s["photos"] = img.get(n, []); out.append(s)
# private/ is not published: candidate mounds and the outline of the Kemune excavations.
P = os.path.isdir("private"); mounds = []
if P:
    M = json.load(open("private/mounds.json")); im = json.load(open("private/imagery_mounds.json"))
    for i, (n, why) in json.load(open("private/mound_picks.json")).items():
        d = M[int(i)]
        mounds.append(dict(name=n, why=why, lon=d["lon"], lat=d["lat"], z=round(d["top"], 1), lo=d["base"], ha=round(d["ha"], 1), diam=d["diam"], rise=d["rise"], basis="mound?", status="mound", near=d["near"], dist=d["dist"], photos=[dict(o) for o in im[n]]))
K = next(s for s in out if s["name"] == "Kemune")

def probe(a):
    s, o = a
    for zz in (19, 18, 17, 16):
        N = 2 ** zz; x = int((s["lon"] + 180) / 360 * N); y = int((1 - math.asinh(math.tan(math.radians(s["lat"]))) / math.pi) / 2 * N)
        for _ in range(2):
            try:
                if len(urllib.request.urlopen(f"https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/WMTS/1.0.0/default028mm/MapServer/tile/{o['release']}/{zz}/{y}/{x}", timeout=20).read()) > 1500: o["maxz"] = zz; return
                break
            except urllib.error.HTTPError: break
            except Exception: pass
with cf.ThreadPoolExecutor(16) as ex: list(ex.map(probe, [(s, o) for s in out + mounds for o in s["photos"]]))
for s in out + mounds:
    s["photos"] = [{k: o[k] for k in ("release", "date", "res", "sensor", "level", "maxz")} for o in s["photos"] if o.get("maxz")]
ep = []
for e in O["kemune_episodes"]:
    v = [b for a, b in lv if e["from"] <= str(a) <= e["to"]]; ep.append(dict(label=e["label"], min=min(v), out=min(v) < K["lo"]))
full = dict(sites=out, mounds=mounds, est=est, now=now, winters=len(drops), ymin=ymin, episodes=ep)
if P: json.dump(full, open("private/final.json", "w"), ensure_ascii=False)
hide = lambda s: {k: v for k, v in s.items() if k != "rings" or s["name"] not in O["levels"]}
json.dump(dict(full, sites=[hide(s) for s in out], mounds=[]), open("data/derived/final.json", "w"), ensure_ascii=False)
for s in out + mounds:
    if s["status"] in ("cyclic", "mound"): print(s["name"], s["basis"], s["z"], s.get("lo"), s.get("p_winter"), [(p["date"][:4], p["maxz"]) for p in s["photos"]])
print({k: sum(s["status"] == k for s in out) for k in ("cyclic", "deep", "shore")}, ep)
