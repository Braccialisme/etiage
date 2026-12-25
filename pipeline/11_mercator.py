"""Warp the 10 m lake-bed model and the low-water photo to Web Mercator for the map."""
import importlib.util, json, os
import numpy as np, rasterio
from PIL import Image
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import Resampling, reproject, transform, transform_bounds
X0, Y1 = 264000 + 4800, 4100000 - 12800; z = np.load("data/derived/emergence10.npz")["z"]
# 1 = always water, 2 + (level - 288) * 6, 255 = never water
# Light smoothing for display only; site levels use the raw model.
from scipy import ndimage as ndi
f = ndi.gaussian_filter(ndi.median_filter(np.where(z > 900, 330, np.where(z == 0, 288, z)), 3), .8)
near = ndi.binary_dilation(z < 900, iterations=1)
e = np.where(~near, 255, np.where(ndi.binary_erosion(z == 0), 1, np.clip(2 + (f - 288) * 6, 2, 254))).round().astype("u1")
b = transform_bounds("EPSG:32638", "EPSG:3857", X0 + 900, Y1 - 34000 + 900, X0 + 56400 - 900, Y1 - 900); P = 12.5
W, H = int((b[2] - b[0]) / P), int((b[3] - b[1]) / P); T = from_origin(b[0], b[3], P, P); o = np.full((H, W), 255, "u1")
reproject(e, o, src_transform=from_origin(X0, Y1, 10, 10), src_crs="EPSG:32638", dst_transform=T, dst_crs="EPSG:3857", resampling=Resampling.bilinear, init_dest_nodata=False)
Image.fromarray(o).save("site/assets/bed.png", optimize=True)
q = 1.4; w, h = int(W / q), int(H / q); T2 = from_origin(b[0], b[3], W * P / w, H * P / h); rgb = np.zeros((3, h, w), "u1")
for s in sorted([s for s in json.load(open("data/derived/scenes.json")) if s["date"] == "2023-12-02"], key=lambda s: s["tile"], reverse=True):
    with rasterio.open(s["visual"]) as src, WarpedVRT(src, crs="EPSG:3857", transform=T2, width=w, height=h, resampling=Resampling.average, nodata=0) as v: a = v.read()
    m = (a > 0).all(0); rgb[:, m] = a[:, m]
# Fade the edge out so the photo melts into the live satellite background.
yy, xx = np.mgrid[:h, :w]; edge = np.minimum.reduce([xx, w - 1 - xx, yy, h - 1 - yy]) / (h * .1); a = np.clip(edge, 0, 1); a = (a * a * (3 - 2 * a) * 255).astype("u1")
Image.fromarray(np.dstack([rgb.transpose(1, 2, 0), a])).save("site/assets/low.webp", quality=72, method=6)
m = [b[0], b[3] - H * P, b[0] + W * P, b[3]]; lo = transform("EPSG:3857", "EPSG:4326", [m[0], m[2]], [m[1], m[3]])
json.dump(dict(date="2023-12-02", merc=m, west=lo[0][0], east=lo[0][1], south=lo[1][0], north=lo[1][1], w=W, h=H), open("data/derived/frame.json", "w")); print(W, H, w, h)
