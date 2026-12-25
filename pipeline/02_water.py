"""Read the AOI from each scene and store a 20 m water mask (1 water, 0 land, 255 no data)."""
import concurrent.futures as cf, json, os
import numpy as np, rasterio
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin

# UTM 38N window around the lake, 20 m pixels
X0, Y1, W, H = 264000, 4100000, 3150, 2450
T = from_origin(X0, Y1, 20, 20)
os.makedirs("data/derived/masks", exist_ok=True)
os.environ.update(AWS_NO_SIGN_REQUEST="YES", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                  GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2")


def read(url, rs):
    with rasterio.open(url) as src, WarpedVRT(src, crs="EPSG:32638", transform=T, width=W, height=H,
                                             resampling=rs, nodata=0) as v:
        return v.read(1)


def run(s):
    out = f"data/derived/masks/{s['tile']}_{s['date']}.npz"
    if os.path.exists(out):
        return
    g = read(s["green"], Resampling.average).astype("f4")
    w = read(s["swir16"], Resampling.nearest).astype("f4")
    c = read(s["scl"], Resampling.nearest)
    off = 0 if s["boa"] or float(s["baseline"]) < 4 else 1000
    bad = (g == 0) | (w == 0) | np.isin(c, [0, 1, 3, 8, 9, 10, 11])
    g, w = np.maximum(g - off, 1), np.maximum(w - off, 1)
    m = ((g - w) / (g + w) > 0).astype("u1")
    m[bad] = 255
    np.savez_compressed(out, m=m)
    return s["tile"], s["date"], s["level"], round(float((m == 1).sum() * 0.0004), 1), round(float(bad.mean()), 2)


if __name__ == "__main__":
    sc = json.load(open("data/derived/scenes.json"))
    with cf.ThreadPoolExecutor(10) as ex:
        for r in sorted((x for x in ex.map(run, sc) if x), key=lambda r: (r[0], r[2])):
            print(*r)
