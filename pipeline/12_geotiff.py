"""Export the lake-bed model as a GeoTIFF, for GIS or a REM generator."""
import numpy as np, rasterio
from rasterio.transform import from_origin
z = np.load("data/derived/emergence10.npz")["z"].astype("f4")
z = np.where((z == 0) | (z > 900), -9999, z).astype("f4")   # always wet and never wet have no height
with rasterio.open("data/export/mosul_lakebed_10m.tif", "w", driver="GTiff", width=z.shape[1], height=z.shape[0], count=1, dtype="float32", crs="EPSG:32638",
                   transform=from_origin(268800, 4087200, 10, 10), nodata=-9999, compress="deflate", predictor=3, tiled=True) as d:
    d.write(z, 1); d.set_band_description(1, "height in m, DAHITI altimetry datum")
print("ok")
