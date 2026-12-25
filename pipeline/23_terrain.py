"""Terrain around Mosul Dam lake for the Relief tools: Copernicus DEM GLO-30, shifted to the lake's height reference.

The lakebed itself stays in site/assets/bed.png (10 m, 290-326 m); the page blends both. Heights are cut to 25 cm steps,
stored as row differences, high bytes then low bytes, zlib. Writes site/assets/terrain.bin and data/derived/terrain.json.
"""
import json, zlib
import numpy as np
import rasterio
from PIL import Image
from rasterio.merge import merge
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject, transform
Image.MAX_IMAGE_PIXELS = None
BOX, STEP, BASE = (42.25, 36.45, 43.2, 37.05), .25, 200   # west, south, east, north
n = "Copernicus_DSM_COG_10_N%02d_00_E%03d_00_DEM"
src = [rasterio.open("/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{0}/{0}.tif".format(n % t)) for t in ((36, 42), (36, 43), (37, 42), (37, 43))]
dem, tr = merge(src, bounds=[BOX[0] - .01, BOX[1] - .01, BOX[2] + .01, BOX[3] + .01])
(x0, x1), (y0, y1) = transform("EPSG:4326", "EPSG:3857", [BOX[0], BOX[2]], [BOX[1], BOX[3]])
w, h = round((x1 - x0) / 45), round((y1 - y0) / 45); z = np.zeros((h, w), "f4")   # 45 m of Mercator, about 36 m on the ground
reproject(dem[0], z, src_transform=tr, src_crs="EPSG:4326", dst_transform=from_bounds(x0, y0, x1, y1, w, h), dst_crs="EPSG:3857", resampling=Resampling.cubic)
# Height reference: compare with our lakebed just under its upper limit, dry in the years Copernicus was flown.
f = json.load(open("data/derived/frame.json")); bed = np.asarray(Image.open("site/assets/bed.png").convert("L")).astype("f4"); m = f["merc"]
b = np.full((h, w), np.nan, "f4"); reproject(np.where((bed > 2) & (bed < 253), 288 + (bed - 2) / 6, np.nan), b, src_transform=from_bounds(*m, bed.shape[1], bed.shape[0]), src_crs="EPSG:3857",
    dst_transform=from_bounds(x0, y0, x1, y1, w, h), dst_crs="EPSG:3857", src_nodata=np.nan, dst_nodata=np.nan, resampling=Resampling.average)
for lo in range(312, 326, 2):
    k = (b > lo) & (b < lo + 2); d = (z - b)[k]; print(lo, k.sum(), "difference", np.median(d).round(2), "spread", (np.percentile(d, 84) - np.percentile(d, 16)).round(2))
k = (b > 321.5) & (b < 325.5); shift = float(np.median((z - b)[k])); z -= shift
q = np.clip(np.round((z - BASE) / STEP), 0, 65535).astype("u2"); d = np.diff(q, axis=1, prepend=np.zeros((h, 1), "u2")).astype("u2")
raw = (d >> 8).astype("u1").tobytes() + (d & 255).astype("u1").tobytes(); out = zlib.compress(raw, 9); open("site/assets/terrain.bin", "wb").write(out)
json.dump(dict(merc=[x0, y0, x1, y1], w=w, h=h, base=BASE, step=STEP), open("data/derived/terrain.json", "w"))
print(w, h, "heights", z.min().round(1), z.max().round(1), "shift", round(shift, 2), len(out) // 1024, "KB")
