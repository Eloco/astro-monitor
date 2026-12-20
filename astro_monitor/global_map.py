#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全球天文地图 · 数据与页面生成
=================================
在 astro_monitor.py 产出的 astro_data.json 基础上，额外计算：
  1. 日食「中心线」——沿日食全程按 2 分钟采样日月光轴与地球椭球的交点，
     得到真实的食带中心轨迹（含食带宽度的量级估算）
  2. 全球观测台站、主要城市的坐标点位
  3. 地图底图（Natural Earth 50m）路径

输出：全球天文地图.html（单文件，数据内联）
用法：python3 global_map.py [--out ../全球天文地图.html]
"""
import json
import math
import os
import sys
import argparse

import astronomy as ast

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
AU_KM = 149597870.7
R_EARTH_AU = 6378.14 / AU_KM
R_SUN_KM, R_MOON_KM = 695700.0, 1737.4


# ---------------------------------------------------------------- 日食中心线
def axis_point(t, vec=False):
    """日月影轴与地球表面的交点（近地侧）。vec=True 时额外返回 EQJ 单位向量"""
    s_ = ast.GeoVector(ast.Body.Sun, t, True)
    m_ = ast.GeoVector(ast.Body.Moon, t, True)
    ux, uy, uz = m_.x - s_.x, m_.y - s_.y, m_.z - s_.z
    n = math.sqrt(ux * ux + uy * uy + uz * uz)
    ux, uy, uz = ux / n, uy / n, uz / n
    c = m_.x * ux + m_.y * uy + m_.z * uz
    mm = m_.x ** 2 + m_.y ** 2 + m_.z ** 2
    disc = c * c - mm + R_EARTH_AU ** 2
    if disc <= 0:
        return None
    ss = -c - math.sqrt(disc)
    px_, py_, pz_ = m_.x + ss * ux, m_.y + ss * uy, m_.z + ss * uz
    r = math.sqrt(px_ * px_ + py_ * py_ + pz_ * pz_)
    rot = ast.Rotation_EQJ_EQD(t)
    R = rot.rot
    ex = R[0][0] * px_ + R[0][1] * py_ + R[0][2] * pz_
    ey = R[1][0] * px_ + R[1][1] * py_ + R[1][2] * pz_
    ez = R[2][0] * px_ + R[2][1] * py_ + R[2][2] * pz_
    lat = math.degrees(math.asin(ez / r))
    lon = math.degrees(math.atan2(ey, ex)) - ast.SiderealTime(t) * 15
    lon = ((lon + 180) % 360) - 180
    if vec:
        return lat, lon, (px_ / r, py_ / r, pz_ / r)
    return lat, lon


def shadow_width(t, peak_vec, half_fn=None):
    """在食甚时刻测算食带（本影/伪本影）在半宽方向上的真实地面宽度（km）"""
    s_ = ast.GeoVector(ast.Body.Sun, t, True)
    m_ = ast.GeoVector(ast.Body.Moon, t, True)
    # 路径切向
    p1 = axis_point(t.AddDays(-2 / 1440), vec=True)
    p2 = axis_point(t.AddDays(2 / 1440), vec=True)
    if not p1 or not p2:
        return 0.0
    a, b = p1[2], p2[2]
    tx, ty, tz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    nx, ny, nz = peak_vec
    # 交叉方向 = n × t
    cx, cy, cz = ny * tz - nz * ty, nz * tx - nx * tz, nx * ty - ny * tx
    cn = math.sqrt(cx * cx + cy * cy + cz * cz) or 1.0
    cx, cy, cz = cx / cn, cy / cn, cz / cn

    def diff(km):
        th = km / 6378.14
        qx = nx * math.cos(th) + cx * math.sin(th)
        qy = ny * math.cos(th) + cy * math.sin(th)
        qz = nz * math.cos(th) + cz * math.sin(th)
        dx, dy, dz = qx * R_EARTH_AU, qy * R_EARTH_AU, qz * R_EARTH_AU
        mx, my, mz = m_.x - dx, m_.y - dy, m_.z - dz
        sx, sy, sz = s_.x - dx, s_.y - dy, s_.z - dz
        dm = math.sqrt(mx * mx + my * my + mz * mz)
        ds = math.sqrt(sx * sx + sy * sy + sz * sz)
        # 视半径差（弧度）
        dr = R_MOON_KM / (dm * AU_KM) - R_SUN_KM / (ds * AU_KM)
        # 日月视中心角距
        cosg = (mx * sx + my * sy + mz * sz) / (dm * ds)
        gam = math.acos(max(-1.0, min(1.0, cosg)))
        return gam - abs(dr)   # <0 表示在该点位于食带内部

    d0 = diff(0.0)
    if abs(d0) < 1e-7:
        return 0.0
    lo, hi = 0.0, 5.0
    while hi < 8000 and diff(hi) * d0 > 0:
        lo, hi = hi, hi * 1.7
    if hi >= 8000:
        return 0.0
    for _ in range(48):
        mid = (lo + hi) / 2
        if diff(mid) * d0 > 0:
            lo = mid
        else:
            hi = mid
    return round(hi * 2, 1)


def eclipse_path(peak_time, hours=5.0, step_min=2.0):
    pts = []
    n = int(hours * 60 / step_min)
    for i in range(-n, n + 1):
        t = peak_time.AddDays(i * step_min / 1440.0)
        p = axis_point(t)
        if p:
            lat, lon = p
            if pts and abs(lon - pts[-1][1]) > 180:  # 避免跨换日线连线
                pts.append(None)
            pts.append((round(lat, 2), round(lon, 2)))
    seq = []
    for p in pts:
        if p is None:
            if seq and seq[-1] is not None:
                seq.append(None)
            continue
        seq.append([p[0], p[1]])
    return seq


# ---------------------------------------------------------------- 点位数据
OBSERVATORIES = [
    ("冒纳凯亚 Maunakea", 19.82, -155.47, "夏威夷 · 顶级台址"),
    ("帕瑞纳 VLT", -24.63, -70.40, "智利 · 甚大望远镜"),
    ("ALMA 毫米波阵", -23.02, -67.75, "智利 · 亚毫米波"),
    ("拉西拉 La Silla", -29.26, -70.73, "智利 · ESO"),
    ("托洛洛山 CTIO", -30.17, -70.82, "智利 · 4m 望远镜"),
    ("帕洛马 Palomar", 33.36, -116.86, "美国 · 5m 海尔"),
    ("基特峰 KPNO", 31.96, -111.60, "美国 · 4m Mayall"),
    ("加那利 ORM", 28.76, -17.89, "西班牙 · 10.4m GTC"),
    ("南非 SALT", -32.38, 20.81, "南非 · 11m 光学"),
    ("赛丁泉 Siding Spring", -31.27, 149.06, "澳大利亚"),
    ("兴隆观测站", 40.39, 117.58, "河北 · LAMOST"),
    ("丽江高美古", 26.70, 100.03, "云南 · 2.4m"),
    ("阿里天文台", 32.32, 80.03, "西藏 · 原初引力波"),
    ("冷湖赛什腾", 38.60, 93.90, "青海 · 世界级台址"),
    ("南山观测站", 43.47, 87.18, "新疆 · 26m 射电"),
    ("FAST 天眼", 25.65, 106.86, "贵州 · 500m 射电"),
    ("紫金山天文台", 32.07, 118.82, "南京 · 中国现代天文起点"),
    ("IceCube 冰立方", -90.0, 0.0, "南极 · 中微子"),
]

CITIES = [
    ("北京", 39.90, 116.41), ("上海", 31.23, 121.47), ("乌鲁木齐", 43.83, 87.62),
    ("香港", 22.32, 114.17), ("东京", 35.68, 139.69), ("新加坡", 1.35, 103.82),
    ("悉尼", -33.87, 151.21), ("迪拜", 25.20, 55.27), ("莫斯科", 55.76, 37.62),
    ("伦敦", 51.51, -0.13), ("巴黎", 48.86, 2.35), ("柏林", 52.52, 13.40),
    ("马德里", 40.42, -3.70), ("开罗", 30.04, 31.24), ("开普敦", -33.92, 18.42),
    ("纽约", 40.71, -74.01), ("洛杉矶", 34.05, -118.24), ("墨西哥城", 19.43, -99.13),
    ("圣保罗", -23.55, -46.63), ("布宜诺斯艾利斯", -34.60, -58.38),
    ("檀香山", 21.31, -157.86), ("雷克雅未克", 64.15, -21.94), ("伊斯坦布尔", 41.01, 28.98),
]


def build(out_path):
    with open(os.path.join(DATA, "astro_data.json"), encoding="utf-8") as f:
        base = json.load(f)
    with open(os.path.join(DATA, "world_paths50.json"), encoding="utf-8") as f:
        land = json.load(f)

    eclipses = []
    for e in base["events"]:
        if e["cat"] != "eclipse" or e.get("sub") != "solar":
            continue
        if e.get("lat") is None:
            continue
        t = ast.Time.Parse(e["date"])
        path, w = [], 0.0
        if "偏食" not in e["title"]:
            path = eclipse_path(t)
            ap = axis_point(t, vec=True)
            if ap:
                w = shadow_width(t, ap[2])
        eclipses.append({
            "title": e["title"], "kind": e["title"], "date": e["date"],
            "peak": [round(e["lat"], 2), round(e["lon"], 2)],
            "obsc": e["obscuration"], "path": path,
            "width_km": round(w, 1),
            "kindKey": "annular" if "环" in e["title"] else ("hybrid" if "全环" in e["title"] else "total"),
        })

    fire = []
    for f in (base.get("impact", {}).get("fireballs") or []):
        if f.get("lat") is None or f.get("lon") is None:
            continue
        lat = -abs(f["lat"]) if f.get("lat_dir") == "S" else abs(f["lat"])
        lon = -abs(f["lon"]) if f.get("lon_dir") == "W" else abs(f["lon"])
        fire.append({"date": f["date"], "lat": round(lat, 2), "lon": round(lon, 2),
                     "energy": f.get("energy"), "impact_e": f.get("impact_e"),
                     "alt": f.get("alt"), "vel": f.get("vel")})

    payload = {
        "generated_at": base["generated_at"],
        "land": land,
        "eclipses": eclipses,
        "fireballs": fire,
        "obs": [{"n": n, "lat": la, "lon": lo, "d": d} for n, la, lo, d in OBSERVATORIES],
        "cities": [{"n": n, "lat": la, "lon": lo} for n, la, lo in CITIES],
        "sw": {
            "kp": base.get("space_weather", {}).get("kp_now"),
            "level": base.get("space_weather", {}).get("kp_level"),
            "xray": base.get("space_weather", {}).get("xray_class"),
            "wind": (base.get("space_weather", {}).get("wind_now") or {}).get("speed"),
        },
        "counts": {"events": len(base["events"]), "eclipses": len(eclipses),
                   "fireballs": len(fire)},
    }

    tpl = os.path.join(ROOT, "map_template.html")
    if not os.path.exists(tpl):
        sys.exit("缺少 map_template.html")
    html = open(tpl, encoding="utf-8").read().replace("__MAP_DATA__", json.dumps(payload, ensure_ascii=False))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"日食 {len(eclipses)} 条（其中带中心线 "
          f"{sum(1 for e in eclipses if e['path'])} 条）· 火球 {len(fire)} · 输出 {out_path}")
    for e in eclipses[:6]:
        print(" ", e["date"][:10], e["title"], "轨迹点", len([p for p in e["path"] if p]),
              "带宽", e["width_km"], "km")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(ROOT), "全球天文地图.html"))
    build(ap.parse_args().out)
