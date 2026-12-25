"""Compare predicted shorelines with fine imagery of known date. 2010 and 2014 predate every Sentinel-2 scene used."""
import concurrent.futures as cf, io, json, urllib.request
import numpy as np
from PIL import Image
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject, transform
from scipy import ndimage as ndi
M, ZM = 20037508.342789244, 16; s = 2 * M / 2 ** ZM
X0, Y1 = 264000 + 4800, 4100000 - 12800
z = np.load("data/derived/emergence10.npz")["z"]; z = np.where(z == 0, 288, np.where(z > 900, 332, z))
S = [q for q in json.load(open("data/derived/sites.json"))["sites"] if q["status"] in ("cyclic", "deep")]
I = json.load(open("data/derived/imagery.json"))
def tile(k, x, y):
    for _ in range(3):
        try: return Image.open(io.BytesIO(urllib.request.urlopen(f"https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/WMTS/1.0.0/default028mm/MapServer/tile/{k}/{ZM}/{y}/{x}", timeout=30).read())).convert("RGB")
        except Exception: pass
def one(a):
    q, o = a; H = 500
    X, Y = transform("EPSG:4326", "EPSG:32638", [q["lon"]], [q["lat"]]); cx, cy = round(X[0], -1), round(Y[0], -1)
    mx, my = transform("EPSG:32638", "EPSG:3857", [cx - H - 40, cx + H + 40], [cy - H - 40, cy + H + 40])
    a0, a1, b0, b1 = int((mx[0] + M) // s), int((mx[1] + M) // s), int((M - my[1]) // s), int((M - my[0]) // s)
    im = Image.new("RGB", ((a1 - a0 + 1) * 256, (b1 - b0 + 1) * 256))
    for x in range(a0, a1 + 1):
        for y in range(b0, b1 + 1):
            t = tile(o["release"], x, y)
            if t is None: return None
            im.paste(t, ((x - a0) * 256, (y - b0) * 256))
    A = np.zeros((3, 200, 200), "u1")
    reproject(np.array(im).transpose(2, 0, 1), A, src_transform=from_origin(-M + a0 * s, M - b0 * s, s / 256, s / 256), src_crs="EPSG:3857", dst_transform=from_origin(cx - H, cy + H, 5, 5), dst_crs="EPSG:32638", resampling=Resampling.average)
    r, g, b = A.astype("f4"); seen = (g - r > 6) & (r < 105)
    seen = ndi.binary_opening(ndi.median_filter(seen, 5), iterations=2)
    yy, xx = np.mgrid[0:200, 0:200]; X = cx - H + (xx + .5) * 5; Y = cy + H - (yy + .5) * 5
    v = ndi.map_coordinates(z, [(Y1 - Y) / 10 - .5, (X - X0) / 10 - .5], order=1, mode="nearest"); pred = v < o["level"]
    if not .08 < seen.mean() < .92 or not .08 < pred.mean() < .92: return None
    lakeish = v < 331
    edge = pred ^ ndi.binary_erosion(pred); d = ndi.distance_transform_edt(~edge) * 5
    sedge = (seen ^ ndi.binary_erosion(seen)) & lakeish; sedge[:2] = sedge[-2:] = False; sedge[:, :2] = sedge[:, -2:] = False
    if sedge.sum() < 40: return None
    e = d[sedge]
    # level that best explains the shoreline seen in the photo
    L = np.arange(290, 326, .2); c = [(seen[lakeish] != (v[lakeish] < l)).mean() for l in L]
    return dict(site=q["name"], date=o["date"], level=o["level"], agree=round(float((seen == pred)[lakeish].mean()), 3), med=round(float(np.median(e)), 1), p90=round(float(np.percentile(e, 90))), fit=round(float(L[int(np.argmin(c))]), 1))
jobs = [(q, o) for q in S for o in I.get(q["name"], []) if o["level"]]
with cf.ThreadPoolExecutor(12) as ex: R = [r for r in ex.map(one, jobs) if r]
json.dump(R, open("data/derived/shore_check.json", "w"), ensure_ascii=False, indent=1)
for y in sorted({r["date"] for r in R}):
    k = [r for r in R if r["date"] == y]; print(y, "lake", k[0]["level"], "n", len(k), "agree", round(np.mean([r["agree"] for r in k]), 3), "median offset m", np.median([r["med"] for r in k]), "p90", np.median([r["p90"] for r in k]), "photo level", np.median([r["fit"] for r in k]).round(1))
