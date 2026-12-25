"""Assemble the page. Data and rasters are embedded; the map library and fine imagery load from the web.

Writes site/index.html, and site/index.private.html when private/final.json exists.
"""
import base64, json, os
b64 = lambda p: base64.b64encode(open(p, "rb").read()).decode()
# Published dates that cannot be right: the lake in the photo is far higher than it was that day (13_check_dates.py).
BAD = {"2014-09-07", "2019-10-21"}

def build(src, dst):
    d = json.load(open(src))
    d["levels"] = json.load(open("data/derived/levels.json")); d["frame"] = json.load(open("data/derived/frame.json"))
    for s in d["sites"] + d["mounds"]: s["photos"] = [o for o in s["photos"] if o["date"] not in BAD]
    d["meta"] = json.load(open("data/derived/wayback_meta.json"))
    d["france"] = json.load(open("data/derived/france.json"))
    relief = json.load(open("data/derived/relief.json"))
    for v in d["france"]:
        if v["name"] in relief: v["relief"] = {"box": relief[v["name"]]["box"], "img": "data:image/webp;base64," + b64(relief[v["name"]]["file"])}
        if "low" in v: v["low"]["img"] = "data:image/jpeg;base64," + b64(v["low"].pop("file"))
    h = open("site/template.html", encoding="utf8").read()
    d["terrain"] = json.load(open("data/derived/terrain.json"))   # heights in site/assets/terrain.bin, loaded on demand
    for k, v in {"__DIGITS__": "data:font/woff2;base64," + b64("site/assets/Outfit-digits.woff2"), "__FONT__": "data:font/woff2;base64," + b64("site/assets/VG5000-Regular.woff2"),
                 "__LOW__": "data:image/webp;base64," + b64("site/assets/low.webp"), "__BED__": "data:image/png;base64," + b64("site/assets/bed.png"),
                 "__NSCENES__": str(len(json.load(open("data/derived/scenes.json")))), "__DATA__": json.dumps(d, ensure_ascii=False, separators=(",", ":"))}.items():
        assert k in h; h = h.replace(k, v)
    open(dst, "w", encoding="utf8").write(h); print(dst, len(h) // 1024, "KB")

build("data/derived/final.json", "site/index.html")
if os.path.exists("private/final.json"): build("private/final.json", "site/index.private.html")
