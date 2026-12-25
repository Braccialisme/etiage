"""Emergence level at 10 m, by rows to stay light on memory."""
import json
import numpy as np
from scipy import ndimage as ndi
sc = sorted(json.load(open("data/derived/scenes.json")), key=lambda s: s["level"])
lv = np.array([s["level"] for s in sc])
st = np.stack([np.load(f"data/derived/masks10/{s['tile']}_{s['date']}.npz")["m"] for s in sc])
edges = np.concatenate([[lv[0]], (lv[1:] + lv[:-1]) / 2, [lv[-1]]])
Z = np.empty(st.shape[1:], "f4"); E = np.empty_like(Z)
for r in range(0, Z.shape[0], 200):
    b = st[:, r:r + 200]; wet, dry = (b == 1), (b == 0)
    n, nw = (wet | dry).sum(0), wet.sum(0)
    dc = np.cumsum(wet.astype("i2") - dry.astype("i2"), 0, dtype="i2")
    cost = np.concatenate([np.zeros((1,) + dc.shape[1:], "i2"), dc]) + (n - nw).astype("i2")
    best = cost.min(0); tie = cost == best
    lo = tie.argmax(0); hi = len(sc) - tie[::-1].argmax(0)
    after = nw - np.concatenate([np.zeros((1,) + dc.shape[1:], "i2"), np.cumsum(wet, 0, dtype="i2")])[lo, np.arange(lo.shape[0])[:, None], np.arange(lo.shape[1])]
    z = ((edges[lo] + edges[hi]) / 2).astype("f4"); z[lo == 0] = 0; z[after == 0] = 999; z[n < 10] = 999
    Z[r:r + 200] = z; E[r:r + 200] = best / np.maximum(n, 1)
lab, _ = ndi.label(Z < 330); sz = np.bincount(lab.ravel()); sz[0] = 0
Z[lab != sz.argmax()] = 999
np.savez_compressed("data/derived/emergence10.npz", z=Z, err=E)
print(Z.shape, "km2", (Z < 330).sum() * 1e-4, "median err", np.median(E[Z < 330]))
