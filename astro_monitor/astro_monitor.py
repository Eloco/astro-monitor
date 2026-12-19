#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全球天文事件监控 · 数据引擎
=================================
- 可计算的天象：日食 / 月食 / 月相 / 行星合 / 行星连珠 / 大距 / 冲日 / 超级月亮
- 流星雨：IMO 年度表（radi ant、ZHR、峰值日）
- 实时空间天气：NOAA SWPC（Kp、X 射线耀斑、太阳风速度/密度/Bz、质子通量、警报）
- 空间天气事件：NASA DONKI（CME、耀斑）
- 撞击/火球：NASA JPL Fireball API、JPL CAD 近地小行星掠近数据

输出：astro_monitor/data/astro_data.json  +  内联数据的单文件 HTML 仪表盘

用法：
    python3 astro_monitor.py                 # 采集+计算+生成仪表盘
    python3 astro_monitor.py --offline       # 只用天文计算，跳过网络数据
    python3 astro_monitor.py --out ../xxx.html
"""
import argparse
import json
import math
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    import astronomy as ast
except ImportError:
    sys.exit("需要先安装：python3 -m pip install astronomy-engine")

UTC = timezone.utc
ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "data")
UA = {"User-Agent": "astro-monitor/1.0 (+personal observatory dashboard)"}

PLANETS = [
    ("Mercury", "水星"), ("Venus", "金星"), ("Mars", "火星"),
    ("Jupiter", "木星"), ("Saturn", "土星"), ("Uranus", "天王星"),
    ("Neptune", "海王星"),
]
BODY_CN = {"Sun": "太阳", "Moon": "月球"}
BODY_CN.update({k: v for k, v in PLANETS})


# ---------------------------------------------------------------- 工具函数
def _ssl_ctx():
    import ssl
    for cafile in (None,):
        try:
            import certifi  # noqa: F401
            return ssl.create_default_context(cafile=certifi.where())
        except Exception:  # noqa: BLE001
            pass
    try:
        return ssl.create_default_context()
    except Exception:  # noqa: BLE001
        return ssl._create_unverified_context()  # noqa: SLF001


SSL_CTX = _ssl_ctx()


DONKI_CACHE = os.path.join(DATA_DIR, "cache_donki.json")


def cached_donki(url, ttl_h=6):
    """DONKI 用 DEMO_KEY 容易 429，做一层文件缓存"""
    key = url
    cache = {}
    if os.path.exists(DONKI_CACHE):
        try:
            cache = json.load(open(DONKI_CACHE, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            cache = {}
    ent = cache.get(key)
    if ent and time.time() - ent.get("t", 0) < ttl_h * 3600:
        return ent["v"]
    v = fetch_json(url)
    if v is not None:
        cache[key] = {"t": time.time(), "v": v}
        os.makedirs(DATA_DIR, exist_ok=True)
        json.dump(cache, open(DONKI_CACHE, "w", encoding="utf-8"), ensure_ascii=False)
        return v
    return ent["v"] if ent else None


def fetch_json(url, timeout=15, retries=2):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:  # noqa: BLE001
            last = e
            if i < retries:
                time.sleep(1.5 * (i + 1))
    print(f"  [warn] {url} -> {last}", file=sys.stderr)
    return None


def T(x):
    """统一转成 astronomy Time（接口有时返回 datetime）"""
    if isinstance(x, ast.Time):
        return x
    if isinstance(x, datetime):
        if x.tzinfo is not None:
            x = x.astimezone(UTC).replace(tzinfo=None)
        return ast.Time.Make(x.year, x.month, x.day, x.hour, x.minute,
                             x.second + x.microsecond / 1e6)
    return x


def iso(t):
    """astronomy Time / datetime -> ISO8601 UTC 字符串"""
    return T(t).Utc().strftime("%Y-%m-%dT%H:%M:%SZ")


def jd_round(t):
    return round(T(t).ut, 5)


def unitvec(body, t):
    v = ast.GeoVector(body, t, True)
    n = math.sqrt(v.x ** 2 + v.y ** 2 + v.z ** 2)
    return (v.x / n, v.y / n, v.z / n)


def separation(b1, b2, t, cache):
    k1, k2 = (b1, t.ut), (b2, t.ut)
    v1 = cache.get(k1) or cache.setdefault(k1, unitvec(b1, t))
    v2 = cache.get(k2) or cache.setdefault(k2, unitvec(b2, t))
    d = max(-1.0, min(1.0, v1[0] * v2[0] + v1[1] * v2[1] + v1[2] * v2[2]))
    return math.degrees(math.acos(d))


def body_of(name):
    return getattr(ast.Body, name)


# ---------------------------------------------------------------- 日月食
def collect_eclipses(years=10):
    out = []
    t = ast.Time.Now()
    end = ast.Time.Make(t.Utc().year + years, 1, 1, 0, 0, 0)

    cur = t
    while cur.ut < end.ut:
        e = ast.SearchGlobalSolarEclipse(cur)
        cur = T(e.peak).AddDays(1)
        if cur.ut > end.ut:
            break
        kind = {
            "total": "日全食", "annular": "日环食", "partial": "日偏食",
            "annular_total": "全环食（混合食）",
        }.get(str(e.kind).split(".")[-1].lower(), str(e.kind))
        obsc = e.obscuration if e.obscuration is not None else 0.0
        lat_s = f"{e.latitude:+.2f}°" if e.latitude is not None else "—"
        lon_s = f"{e.longitude:+.2f}°" if e.longitude is not None else "—"
        out.append({
            "date": iso(e.peak), "jd": jd_round(e.peak), "cat": "eclipse",
            "sub": "solar", "title": f"{kind}",
            "detail": f"最大食点 {lat_s}, {lon_s} · 食分 {obsc:.2f}",
            "kind": kind,
            "lat": round(e.latitude, 3) if e.latitude is not None else None,
            "lon": round(e.longitude, 3) if e.longitude is not None else None,
            "obscuration": round(obsc, 3),
            "saros": getattr(e, "saros", None), "weight": 3,
        })

    cur = t
    while cur.ut < end.ut:
        e = ast.SearchLunarEclipse(cur)
        cur = T(e.peak).AddDays(1)
        if cur.ut > end.ut:
            break
        kind = {"total": "月全食", "partial": "月偏食", "penumbral": "半影月食"}.get(
            str(e.kind).split(".")[-1].lower(), str(e.kind))
        extra = ""
        if kind == "月全食":
            extra = f" · 全食持续 {e.total_minutes:.0f} 分钟" if getattr(e, "total_minutes", 0) else ""
        if kind == "半影月食":
            extra = " · 半影食，肉眼几乎不可见"
        out.append({
            "date": iso(e.peak), "jd": jd_round(e.peak), "cat": "eclipse",
            "sub": "lunar", "title": f"{kind}",
            "detail": f"食分 {e.obscuration:.2f}{extra}", "kind": kind,
            "obscuration": round(e.obscuration, 3), "weight": 3,
        })
    return out


# ---------------------------------------------------------------- 月相 / 近地点
def collect_moon(months=18):
    out = []
    t = ast.Time.Now()
    end = t.AddDays(months * 30.4)
    cur = t
    names = ["新月", "上弦月", "满月", "下弦月"]
    while True:
        q = ast.SearchMoonQuarter(cur)
        if q.time.ut > end.ut:
            break
        cur = q.time.AddDays(1)
        out.append({
            "date": iso(q.time), "jd": jd_round(q.time), "cat": "moon",
            "title": names[q.quarter],
            "detail": "", "weight": 1, "quarter": q.quarter,
        })

    # 近地点 / 超级月亮
    cur = t
    while True:
        ap = ast.SearchLunarApsis(cur)
        if ap.time.ut > end.ut:
            break
        cur = ap.time.AddDays(1)
        if ap.kind == 0 and ap.dist_km < 357500:
            # 找最近的满月，判断是否超级月亮
            near = min((x for x in out if x["quarter"] == 2),
                       key=lambda x: abs(x["jd"] - jd_round(ap.time)), default=None)
            sup = near and abs(near["jd"] - jd_round(ap.time)) < 1.6
            out.append({
                "date": iso(ap.time), "jd": jd_round(ap.time), "cat": "moon",
                "title": "超级月亮" if sup else "月球近地点",
                "detail": f"地月距离 {ap.dist_km:,.0f} km" + ("（满月同期，视直径偏大）" if sup else ""),
                "weight": 2 if sup else 1,
            })
    for x in out:
        if x["title"] == "超级月亮":
            x["weight"] = 3
    return out


# ---------------------------------------------------------------- 行星合 / 连珠
def collect_planet_events(years=3, step_h=6.0):
    cache = {}
    t0 = ast.Time.Now()
    end = t0.AddDays(365.25 * years)
    n = int(365.25 * years * 24 / step_h)
    times = [t0.AddDays(i * step_h / 24.0) for i in range(n + 1)]
    lons = {name: [] for name, _ in PLANETS}
    for t in times:
        for name, _ in PLANETS:
            lons[name].append(ast.EclipticLongitude(body_of(name), t))

    # --- 星体合（角距极小值）
    events = []
    pairs = [(a, b) for i, (a, _) in enumerate(PLANETS) for b, _ in PLANETS[i + 1:]]
    pairs.append(("Moon", "Venus")); pairs.append(("Moon", "Jupiter"))
    pairs.append(("Moon", "Mars")); pairs.append(("Moon", "Saturn"))
    thresholds = {("Mercury", "Venus"): 5.0, ("Moon", "Venus"): 5.0,
                  ("Moon", "Jupiter"): 5.0, ("Moon", "Mars"): 5.0, ("Moon", "Saturn"): 5.0}
    for a, b in pairs:
        th = thresholds.get((a, b), 3.0)
        ba, bb = body_of(a), body_of(b)
        seps = [separation(ba, bb, t, cache) for t in times]
        i = 1
        while i < len(seps) - 1:
            if seps[i] < th and seps[i] <= seps[i - 1] and seps[i] <= seps[i + 1]:
                # 抛物线细化极小
                lo, hi = times[i - 1], times[i + 1]
                best_t, best_s = times[i], seps[i]
                for _ in range(24):
                    m1 = lo.AddDays((hi.ut - lo.ut) * 1 / 3)
                    m2 = lo.AddDays((hi.ut - lo.ut) * 2 / 3)
                    s1, s2 = separation(ba, bb, m1, cache), separation(ba, bb, m2, cache)
                    if s1 < s2:
                        hi, best_t, best_s = m2, m1, s1
                    else:
                        lo, best_t, best_s = m1, m2, s2
                events.append({
                    "date": iso(best_t), "jd": jd_round(best_t), "cat": "conj",
                    "title": f"{BODY_CN.get(a, a)} 合 {BODY_CN.get(b, b)}",
                    "detail": f"角距 {best_s:.2f}°", "sep": round(best_s, 3),
                    "weight": 3 if best_s < 1.0 else 2 if best_s < 2.0 else 1,
                })
                i += 1
            i += 1

    # --- 连珠（多星黄经聚束）：对 k=3..7 求「k 颗行星最小黄经跨度」
    align_bodies = ["Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]
    LIMITS = {3: 12.0, 4: 22.0, 5: 32.0, 6: 45.0, 7: 60.0}
    best_k, best_span, best_members = [], [], []
    for k in range(len(times)):
        ls = sorted((lons[b][k] % 360, b) for b in align_bodies)
        vals = [x[0] for x in ls]
        n = len(vals)
        rec = (0, 360.0, None)
        for size in (3, 4, 5, 6, 7):
            cand = (360.0, None)
            for i in range(n):
                idx = [(i + j) % n for j in range(size)]
                span = (vals[idx[-1]] - vals[idx[0]]) % 360
                if span < cand[0]:
                    cand = (span, [ls[j][1] for j in idx])
            if cand[0] <= LIMITS[size] and size > rec[0]:
                rec = (size, cand[0], cand[1])
        best_k.append(rec[0]); best_span.append(rec[1]); best_members.append(rec[2])

    i = 0
    while i < len(times):
        if best_k[i] >= 3:
            j = i
            while j + 1 < len(times) and best_k[j + 1] == best_k[i]:
                j += 1
            kk = min(range(i, j + 1), key=lambda x: best_span[x])
            span = best_span[kk]
            members = best_members[kk] or []
            desc = " · ".join(f"{BODY_CN[b]} {lons[b][kk] % 360:.0f}°" for b in members)
            events.append({
                "date": iso(times[kk]), "jd": jd_round(times[kk]), "cat": "align",
                "title": f"{best_k[kk]} 星连珠（黄经跨度 {span:.0f}°）",
                "detail": desc,
                "span": round(span, 1), "planets": [BODY_CN[b] for b in members],
                "window_start": iso(times[i]), "window_end": iso(times[j]),
                "weight": 3 if best_k[kk] >= 5 else 2,
            })
            i = j + 1
        else:
            i += 1

    # --- 冲日 / 大距 / 合日
    sun_lon = [ast.SunPosition(t).elon for t in times]
    for name, cn in PLANETS:
        ba = body_of(name)
        el = [ast.AngleFromSun(ba, t) for t in times]
        dif = [((lons[name][i] - sun_lon[i] + 180) % 360) - 180 for i in range(len(times))]
        for i in range(1, len(el) - 1):
            is_max = el[i] > el[i - 1] and el[i] >= el[i + 1]
            is_min = el[i] < el[i - 1] and el[i] <= el[i + 1]
            if name in ("Mercury", "Venus"):
                if is_max and el[i] > 12:
                    west = dif[i] < 0
                    events.append({
                        "date": iso(times[i]), "jd": jd_round(times[i]), "cat": "planet",
                        "title": f"{cn}{'西' if west else '东'}大距",
                        "detail": f"日距角 {el[i]:.1f}° · " + ("黎明前东方低空可见" if west else "日落后西方低空可见"),
                        "weight": 2,
                    })
                if is_min:
                    inf = abs(dif[i]) < 90
                    events.append({
                        "date": iso(times[i]), "jd": jd_round(times[i]), "cat": "planet",
                        "title": f"{cn}{'下合' if inf else '上合'}",
                        "detail": f"日距角 {el[i]:.1f}° · 位于太阳" + ("前方，通常不可观测" if inf else "背后，不可观测"),
                        "weight": 1,
                    })
            else:
                if is_max and el[i] > 150:
                    events.append({
                        "date": iso(times[i]), "jd": jd_round(times[i]), "cat": "planet",
                        "title": f"{cn}冲日",
                        "detail": f"日距角 {el[i]:.1f}° · 整夜可见，全年最亮最近",
                        "weight": 3 if name in ("Jupiter", "Saturn", "Mars") else 1,
                    })
                if is_min and el[i] < 15:
                    events.append({
                        "date": iso(times[i]), "jd": jd_round(times[i]), "cat": "planet",
                        "title": f"{cn}合日",
                        "detail": f"日距角 {el[i]:.1f}° · 位于太阳背后，不可观测",
                        "weight": 0,
                    })
    return events


# ---------------------------------------------------------------- 流星雨
METEOR_SHOWERS = [
    # (名称, 峰值月, 峰值日, 母体, ZHR, 天顶辐射点, 活跃期)
    ("象限仪座", 1, 4, "小行星 2003 EH1", 110, "牧夫座·天龙座交界", "12/28 - 1/12"),
    ("天琴座", 4, 22, "彗星 C/1861 G1 Thatcher", 18, "天琴座", "4/16 - 4/25"),
    ("宝瓶座 η", 5, 6, "哈雷彗星", 50, "宝瓶座", "4/19 - 5/28"),
    ("南宝瓶座 δ", 7, 30, "彗星 96P/Machholz", 25, "宝瓶座", "7/12 - 8/23"),
    ("英仙座", 8, 12, "彗星 109P/Swift-Tuttle", 100, "英仙座", "7/17 - 8/24"),
    ("天龙座", 10, 8, "彗星 21P/Giacobini-Zinner", 10, "天龙座", "10/6 - 10/10"),
    ("猎户座", 10, 21, "哈雷彗星", 20, "猎户座", "10/2 - 11/7"),
    ("南金牛座", 11, 5, "彗星 2P/Encke", 5, "金牛座", "9/10 - 11/20"),
    ("北金牛座", 11, 12, "小行星 2004 TG10", 5, "金牛座", "10/13 - 12/2"),
    ("狮子座", 11, 17, "彗星 55P/Tempel-Tuttle", 15, "狮子座", "11/6 - 11/30"),
    ("双子座", 12, 14, "小行星 3200 Phaethon", 150, "双子座", "12/4 - 12/20"),
    ("小熊座", 12, 22, "彗星 8P/Tuttle", 10, "小熊座", "12/17 - 12/26"),
]


def collect_meteors(years=2):
    out = []
    now = datetime.now(UTC)
    for y in range(now.year, now.year + years):
        for name, mo, d, parent, zhr, radiant, active in METEOR_SHOWERS:
            dt = datetime(y, mo, d, 12, 0, tzinfo=UTC)
            if dt < now - timedelta(days=2):
                continue
            # 峰值夜月相
            t = ast.Time.Make(y, mo, d, 12, 0, 0)
            ill = ast.Illumination(ast.Body.Moon, t)
            moon_pct = round(ill.phase_fraction * 100)
            out.append({
                "date": dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "jd": round(t.ut, 5), "cat": "meteor",
                "title": f"{name}流星雨极大",
                "detail": f"ZHR≈{zhr} · 辐射点 {radiant} · 母体 {parent} · 峰值夜月光 {moon_pct}%",
                "zhr": zhr, "moon": moon_pct,
                "weight": 3 if zhr >= 80 else 2 if zhr >= 20 else 1,
            })
    return out


# ---------------------------------------------------------------- 实时空间天气
def kp_class(kp):
    if kp >= 9:
        return "G5 极端"
    for th, lab in ((8, "G4 严重"), (7, "G3 强"), (6, "G2 中等"), (5, "G1 小")):
        if kp >= th:
            return lab
    return "平静"


def flare_class(flux):
    if flux is None:
        return "—"
    if flux >= 1e-4:
        return "X" + f"{flux/1e-4:.1f}"
    if flux >= 1e-5:
        return "M" + f"{flux/1e-5:.1f}"
    if flux >= 1e-6:
        return "C" + f"{flux/1e-6:.1f}"
    if flux >= 1e-7:
        return "B" + f"{flux/1e-7:.1f}"
    return "A" + f"{flux/1e-8:.1f}"


def collect_space_weather():
    sw = {"ok": False, "fetched_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}

    kp = fetch_json("https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json")
    kpf = fetch_json("https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json")
    xray = fetch_json("https://services.swpc.noaa.gov/json/goes/primary/xrays-1-day.json")
    wind = fetch_json("https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json")
    mag = fetch_json("https://services.swpc.noaa.gov/json/rtsw/rtsw_mag_1m.json")
    proton = fetch_json("https://services.swpc.noaa.gov/json/goes/primary/integral-protons-1-day.json")
    alerts = fetch_json("https://services.swpc.noaa.gov/products/alerts.json")

    if kp:
        sw["ok"] = True
        series = [(r["time_tag"], float(r["Kp"])) for r in kp if r.get("Kp") is not None]
        sw["kp_series"] = series[-40:]
        sw["kp_now"] = round(series[-1][1], 2)
        sw["kp_max24"] = round(max(v for ts, v in series if ts >= (datetime.now(UTC) - timedelta(days=1)).strftime("%Y-%m-%dT%H")), 2)
        sw["kp_level"] = kp_class(sw["kp_now"])
    if kpf:
        pred = [(r["time_tag"], float(r["kp"])) for r in kpf
                if r.get("observed") == "predicted" and r.get("kp") is not None]
        sw["kp_forecast"] = pred[:24]
        sw["kp_forecast_max"] = round(max((v for _, v in pred[:24]), default=0), 2)
    if xray:
        long_band = [r for r in xray if r.get("energy") == "0.1-0.8nm" and r.get("flux")]
        if long_band:
            sw["xray_series"] = [(r["time_tag"][:16] + "Z", r["flux"]) for r in long_band[-400:]]
            cur = long_band[-1]["flux"]
            sw["xray_now"] = cur
            sw["xray_class"] = flare_class(cur)
            mx = max(long_band[-288:], key=lambda r: r["flux"])  # 过去 24h（5min 采样）
            sw["xray_24h_max"] = {"flux": mx["flux"], "class": flare_class(mx["flux"]), "time": mx["time_tag"][:16] + "Z"}
            # 识别 M/X 级爆发
            bursts = []
            for i in range(1, len(long_band)):
                f = long_band[i]["flux"]
                if f >= 1e-6 and f > long_band[i - 1]["flux"] * 1.15:
                    if not bursts or (datetime.fromisoformat(long_band[i]["time_tag"].replace("Z", "+00:00")) -
                                      datetime.fromisoformat(bursts[-1]["time"].replace("Z", "+00:00"))).total_seconds() > 3 * 3600:
                        bursts.append({"time": long_band[i]["time_tag"][:16] + "Z", "class": flare_class(f), "flux": f})
            sw["flares_24h"] = bursts[-8:]
    if wind:
        rows = [r for r in wind if r.get("proton_speed")]
        if rows:
            sw["wind_series"] = [(r["time_tag"][:16] + "Z", round(r["proton_speed"], 1)) for r in rows[-360:]]
            last = rows[-1]
            sw["wind_now"] = {"speed": round(last["proton_speed"], 1),
                              "density": round(last.get("proton_density") or 0, 2),
                              "temp": round((last.get("proton_temperature") or 0) / 1000, 1)}
    if mag:
        rows = [r for r in mag if r.get("bz_gsm") is not None]
        if rows:
            last = rows[-1]
            sw["mag_now"] = {"bt": round(last["bt"], 2), "bz": round(last["bz_gsm"], 2)}
            sw["bz_series"] = [(r["time_tag"][:16] + "Z", round(r["bz_gsm"], 2)) for r in rows[-360:]]
    if proton:
        rows = [r for r in proton if r.get("energy") == ">=10 MeV"]
        if rows:
            sw["proton_10mev"] = round(rows[-1]["flux"], 3)
    if alerts:
        items = []
        for a in alerts[-14:]:
            msg = (a.get("message") or "").replace("\r", "")
            lines = [ln.strip() for ln in msg.split("\n") if ln.strip()]
            code = next((ln for ln in lines if ln.startswith("Space Weather Message Code")), "")
            body = next((ln for ln in lines if ln.startswith(("ALERT", "WARNING", "WATCH", "SUMMARY", "EXTENDED"))), "")
            items.append({"time": a.get("issue_datetime", "")[:16] + "Z" if a.get("issue_datetime") else "",
                          "code": code.split(":")[-1].strip(), "text": body[:120]})
        sw["alerts"] = list(reversed(items))
    return sw


def collect_donki(days=10):
    end = datetime.now(UTC).date()
    start = end - timedelta(days=days)
    q = f"startDate={start}&endDate={end}&api_key=DEMO_KEY"
    out = {"cme": [], "gst": [], "sep": []}
    cme = cached_donki(f"https://api.nasa.gov/DONKI/CME?{q}")
    if cme:
        for c in cme[-10:]:
            an = (c.get("cmeAnalyses") or [{}])[0]
            out["cme"].append({
                "time": c.get("startTime", "").replace("T", " ").replace("Z", " UTC"),
                "source": c.get("sourceLocation") or "—",
                "speed": an.get("speed"),
                "type": an.get("type") or "—",
                "note": (c.get("note") or "")[:160],
            })
    gst = cached_donki(f"https://api.nasa.gov/DONKI/GST?startDate={end - timedelta(days=30)}&endDate={end}&api_key=DEMO_KEY")
    if gst:
        for g in gst[-8:]:
            kps = [a.get("kpIndex") for a in (g.get("allKpIndex") or []) if a.get("kpIndex") is not None]
            out["gst"].append({
                "time": (g.get("startTime") or "").replace("T", " ").replace("Z", " UTC"),
                "kp_max": max(kps) if kps else None,
            })
    sep = cached_donki(f"https://api.nasa.gov/DONKI/SEP?{q}")
    if sep:
        for s in sep[-6:]:
            out["sep"].append({"time": (s.get("eventTime") or "").replace("T", " ").replace("Z", " UTC")})
    return out


def collect_impact(limit=18):
    out = {"fireballs": [], "neos": []}
    fb = fetch_json(f"https://ssd-api.jpl.nasa.gov/fireball.api?limit={limit}")
    if fb and fb.get("data"):
        for row in fb["data"]:
            d = dict(zip(fb["fields"], row))
            lat = d.get("lat"); lon = d.get("lon")
            out["fireballs"].append({
                "date": d.get("date", ""),
                "energy": float(d["energy"]) if d.get("energy") else None,
                "impact_e": float(d["impact-e"]) if d.get("impact-e") else None,
                "lat": float(lat) if lat else None,
                "lon": float(lon) if lon else None,
                "lat_dir": d.get("lat-dir", ""), "lon_dir": d.get("lon-dir", ""),
                "alt": float(d["alt"]) if d.get("alt") else None,
                "vel": float(d["vel"]) if d.get("vel") else None,
            })
    url = ("https://ssd-api.jpl.nasa.gov/cad.api?date-min=now&date-max=%2B60"
           "&dist-max=0.05&limit=" + str(limit) + "&sort=date")
    neos = fetch_json(url)
    if neos and neos.get("data"):
        for row in neos["data"]:
            d = dict(zip(neos["fields"], row))
            out["neos"].append({
                "des": d.get("des"), "date": d.get("cd"),
                "dist_au": round(float(d["dist"]), 6),
                "dist_ld": round(float(d["dist"]) * 389.17, 2),  # 1 AU = 389.17 地月距
                "v_rel": round(float(d["v_rel"]), 2),
                "h": round(float(d["h"]), 1) if d.get("h") else None,
                "size_m": round(1329000 * 10 ** (-float(d["h"]) / 5), 1) if d.get("h") else None,
            })
    return out


# ---------------------------------------------------------------- 汇总
def build(offline=False):
    t = ast.Time.Now()
    print("· 计算日月食（10 年）…")
    ecl = collect_eclipses(10)
    print("· 计算月相与近地点…")
    moon = collect_moon(18)
    print("· 扫描行星合 / 连珠 / 冲日 / 大距（3 年，6 小时步长）…")
    planet = collect_planet_events(3)
    print("· 生成流星雨表…")
    mete = collect_meteors(2)

    events = [e for e in ecl + moon + planet + mete if e["jd"] >= t.ut - 0.5]
    events.sort(key=lambda x: x["jd"])

    sw, donki, impact = {}, {}, {}
    if not offline:
        print("· 抓取 NOAA 空间天气…")
        sw = collect_space_weather()
        print("· 抓取 NASA DONKI（CME / GST / SEP）…")
        donki = collect_donki(10)
        if not any(donki.values()):  # DEMO_KEY 常见 429，回退到上一次快照
            prev = os.path.join(DATA_DIR, "astro_data.json")
            if os.path.exists(prev):
                try:
                    old = json.load(open(prev, encoding="utf-8"))
                    if old.get("donki"):
                        donki = old["donki"]
                        print("  [info] DONKI 限流，沿用上次快照")
                except Exception:  # noqa: BLE001
                    pass
        print("· 抓取 JPL 火球与近地小行星…")
        impact = collect_impact(18)

    # 当前天体位置（黄经）
    sky = []
    for name, cn in [("Sun", "太阳"), ("Moon", "月球")] + [(n, c) for n, c in PLANETS]:
        lon = ast.SunPosition(t).elon if name == "Sun" else ast.EclipticLongitude(body_of(name), t)
        sky.append({"name": cn, "lon": round(lon % 360, 2)})
    ill = ast.Illumination(ast.Body.Moon, t)

    data = {
        "sky_now": sky,
        "moon_now": {"fraction": round(ill.phase_fraction, 3),
                     "phase_angle": round(ill.phase_angle, 1),
                     "age_days": round((ill.phase_angle % 360) / 360 * 29.53, 1)},
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "jd_now": round(t.ut, 5),
        "engine": "astronomy-engine + NOAA SWPC + NASA DONKI/JPL",
        "counts": {
            "events": len(events),
            "eclipse": sum(1 for e in events if e["cat"] == "eclipse"),
            "align": sum(1 for e in events if e["cat"] == "align"),
            "conj": sum(1 for e in events if e["cat"] == "conj"),
            "meteor": sum(1 for e in events if e["cat"] == "meteor"),
        },
        "events": events,
        "space_weather": sw,
        "donki": donki,
        "impact": impact,
    }
    mp = os.path.join(DATA_DIR, "world_paths.json")
    if os.path.exists(mp):
        data["map"] = json.load(open(mp, encoding="utf-8"))
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, "astro_data.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"· 数据已写入 {path}（{len(events)} 个事件）")
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--render-only", action="store_true",
                    help="只按现有 data/astro_data.json 重新渲染页面，不采集、不改快照")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(ROOT), "天文事件监控台.html"))
    args = ap.parse_args()
    if args.render_only:
        snap = os.path.join(DATA_DIR, "astro_data.json")
        with open(snap, encoding="utf-8") as f:
            data = json.load(f)
        print(f"· 复用快照 {snap}（generated_at={data.get('generated_at')}）")
    else:
        data = build(args.offline)
    tpl = os.path.join(ROOT, "dashboard_template.html")
    if os.path.exists(tpl):
        with open(tpl, encoding="utf-8") as f:
            html = f.read()
        html = html.replace("__ASTRO_DATA__", json.dumps(data, ensure_ascii=False))
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"· 仪表盘已生成 {args.out}")


if __name__ == "__main__":
    main()
