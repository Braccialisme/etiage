"""Same water masks at 10 m: 10 m green against SWIR1 resampled from 20 m."""
import concurrent.futures as cf, importlib.util, json, os
import numpy as np
from rasterio.enums import Resampling
from rasterio.transform import from_origin
spec = importlib.util.spec_from_file_location("w", "pipeline/02_water.py")
w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
C0, C1, R0, R1 = 240, 3060, 640, 2340
w.T, w.W, w.H = from_origin(w.X0 + C0 * 20, w.Y1 - R0 * 20, 10, 10), (C1 - C0) * 2, (R1 - R0) * 2
os.makedirs("data/derived/masks10", exist_ok=True)

def run(s):
    out = f"data/derived/masks10/{s['tile']}_{s['date']}.npz"
    if os.path.exists(out): return
    g = w.read(s["green"], Resampling.nearest).astype("f4")
    sw = w.read(s["swir16"], Resampling.bilinear).astype("f4")
    c = w.read(s["scl"], Resampling.nearest)
    off = 0 if s["boa"] or float(s["baseline"]) < 4 else 1000
    bad = (g == 0) | (sw == 0) | np.isin(c, [0, 1, 3, 8, 9, 10, 11])
    g, sw = np.maximum(g - off, 1), np.maximum(sw - off, 1)
    m = (g > sw).astype("u1"); m[bad] = 255
    np.savez_compressed(out, m=m)

if __name__ == "__main__":
    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(run, json.load(open("data/derived/scenes.json"))))
    print(len(os.listdir("data/derived/masks10")))
