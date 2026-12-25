"""Local relief of drowned ground from the IGN LiDAR HD terrain model, where the plane flew at low water.

IGN's own hillshade hides features this flat. Here each point is shown against the average height within about 8 m:
light is higher, dark is lower. Parts that were water during the flight are transparent.
Writes site/assets/relief_nuisement.webp and data/derived/relief.json.
"""
import json, math, urllib.parse, urllib.request
import numpy as np
from PIL import Image
from rasterio.io import MemoryFile
from rasterio.features import rasterize
from rasterio.transform import from_bounds, from_origin
from rasterio.warp import Resampling, reproject, transform
from scipy import ndimage as nd
WATER, TOP, SIGMA, SPAN = 134.05, 137.95, 16, .12   # lake level that day; the strips above TOP come from another flight, with the lake high
v = next(v for v in json.load(open("data/france.json"))["villages"] if v["name"] == "Nuisement")
(x,), (y,) = transform("EPSG:4326", "EPSG:2154", [v["lon"]], [v["lat"]]); x, y = round(x), round(y) + 60; h = 450
q = urllib.parse.urlencode(dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS="IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93", STYLES="",
    CRS="EPSG:2154", BBOX=f"{x-h},{y-h},{x+h},{y+h}", WIDTH=4 * h, HEIGHT=4 * h, FORMAT="image/geotiff"))   # 0.5 m
with MemoryFile(urllib.request.urlopen("https://data.geopf.fr/wms-r?" + q, timeout=180).read()) as m, m.open() as d: z = d.read(1).astype(float)
z = np.where(z < -100, WATER, z)
# Shoreline traced by hand (Lambert-93): around it the model only holds flat triangles drawn across water.
SHORE = [(828465, 6834575), (828467, 6834400), (828436, 6834347), (828378, 6834276), (828332, 6834207), (828294, 6834151), (828268, 6834104), (828261, 6834051), (828301, 6834014), (828385, 6833962), (828508, 6833924), (828617, 6833895), (828630, 6833931), (828600, 6833965), (828560, 6833998), (828546, 6834052), (828512, 6834089), (828483, 6834144), (828486, 6834202), (828501, 6834249), (828535, 6834285), (828586, 6834359), (828621, 6834398), (828646, 6834451), (828652, 6834503), (828628, 6834552), (828611, 6834578)]
ok = rasterize([({"type": "Polygon", "coordinates": [SHORE + SHORE[:1]]}, 1)], z.shape, transform=from_origin(x - h, y + h, .5, .5)).astype(bool) & (z > WATER) & (z < TOP)
ok = nd.binary_fill_holes(nd.binary_opening(ok, iterations=3))
# Averages use ground only, so the shore does not bend the picture.
w = nd.gaussian_filter(ok.astype(float), SIGMA); r = np.where(ok, z - nd.gaussian_filter(np.where(ok, z, 0), SIGMA) / np.maximum(w, 1e-6), 0)
g = .5 + .5 * np.tanh(r / SPAN); lo, hi = np.array([12, 14, 18]), np.array([255, 244, 226]); rgb = lo + (hi - lo) * g[..., None] ** .9
a = np.clip(nd.gaussian_filter(ok.astype(float), 2) * 2 - 1, 0, 1) * 255; src = np.dstack([rgb, a]).astype("u1").transpose(2, 0, 1)
(X,), (Y,) = transform("EPSG:2154", "EPSG:3857", [x], [y]); H = (h - 12) / math.cos(math.radians(v["lat"])); n = 1500
out = np.zeros((4, n, n), "u1"); reproject(src, out, src_transform=from_origin(x - h, y + h, .5, .5), src_crs="EPSG:2154", dst_transform=from_bounds(X - H, Y - H, X + H, Y + H, n, n), dst_crs="EPSG:3857", resampling=Resampling.cubic)
f = "site/assets/relief_nuisement.webp"; Image.fromarray(out.transpose(1, 2, 0)).save(f, quality=80, method=6)
(we, e), (s, no) = transform("EPSG:3857", "EPSG:4326", [X - H, X + H], [Y - H, Y + H])
json.dump({"Nuisement": {"file": f, "box": [round(k, 6) for k in (we, s, e, no)]}}, open("data/derived/relief.json", "w"), indent=1)
print("ground", round(ok.sum() / 4 / 1e4, 1), "ha, heights", z[ok].min().round(2), z[ok].max().round(2))
