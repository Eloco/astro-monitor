#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 world-atlas 的 land-110m topojson 转成等距圆柱投影的 SVG path 列表。
输出 data/world_paths.json : {"paths": ["M12 34 L...", ...], "w":1000, "h":500}
"""
import json
import os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "land-110m.json")
OUT = os.path.join(ROOT, "data", "world_paths.json")
URL = "https://fastly.jsdelivr.net/npm/world-atlas@2/land-110m.json"
W, H = 1000, 500


def ensure_src():
    if os.path.exists(SRC):
        return
    os.makedirs(os.path.dirname(SRC), exist_ok=True)
    req = urllib.request.Request(URL, headers={"User-Agent": "astro-monitor/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r, open(SRC, "wb") as f:
        f.write(r.read())


def main():
    ensure_src()
    d = json.load(open(SRC))
    tr = d["transform"]
    sx, sy = tr["scale"]
    tx, ty = tr["translate"]

    arcs = []
    for arc in d["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)

    def arc_pts(i):
        return list(reversed(arcs[~i])) if i < 0 else arcs[i]

    def ring(ids):
        pts = []
        for i in ids:
            c = arc_pts(i)
            if pts:
                c = c[1:]
            pts.extend(c)
        return pts

    def proj(lon, lat):
        return round((lon + 180) / 360 * W), round((90 - lat) / 180 * H)

    obj = d["objects"]["land"]
    geoms = obj.get("geometries") or [obj]
    polys = []
    for g in geoms:
        if g["type"] == "MultiPolygon":
            polys.extend(g["arcs"])
        elif g["type"] == "Polygon":
            polys.append(g["arcs"])
    paths = []
    for poly in polys:
        seg = []
        for pg in poly:
            pts = [proj(lo, la) for lo, la in ring(pg)]
            if len(pts) < 3:
                continue
            seg.append("M" + " ".join(f"{x} {y}" for x, y in pts) + "Z")
        if seg:
            paths.append("".join(seg))

    json.dump({"paths": paths, "w": W, "h": H}, open(OUT, "w"), separators=(",", ":"))
    print(f"land paths: {len(paths)}, size {os.path.getsize(OUT)/1024:.1f} KB")


if __name__ == "__main__":
    main()
