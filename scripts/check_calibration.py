#!/usr/bin/env python3
"""食带宽度回归：拿 NASA 年表的 Path Width 当外部基准。

为什么要有这一步：页面上的「食带宽度」是全项目最容易被质疑的数字，
README 里也报了与 NASA 的对照。没有断言时，改一行几何代码就可能让数字
悄悄漂走，而人肉对表最容易漏。

规则：
- 基准值只存在 astro_monitor/data/calibration.json（唯一真相，含来源 URL）
- 每次运行都从 eclipse 节气重算，不读页面里已渲染的数字
- 偏差超过 tolerance_pct 判失败（退出码 1）

用法：python3 scripts/check_calibration.py [--verbose]
依赖：requirements.txt（astronomy-engine）
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "astro_monitor"))

try:
    import astronomy as ast  # noqa: E402
except ImportError:
    print("缺少 astronomy-engine，先 pip install -r requirements.txt")
    sys.exit(2)

import global_map as gm  # noqa: E402

DATA = os.path.join(ROOT, "astro_monitor", "data")
CAL = os.path.join(DATA, "calibration.json")
SNAP = os.path.join(DATA, "astro_data.json")


def main() -> int:
    cal = json.load(open(CAL, encoding="utf-8"))
    snap = json.load(open(SNAP, encoding="utf-8"))
    tol = float(cal.get("tolerance_pct", 4.0))

    events = [e for e in snap.get("events", []) if e.get("cat") == "eclipse"]
    problems, rows = [], []

    for case in cal["cases"]:
        day, nasa_km = case["date"], float(case["nasa_width_km"])
        hit = next((e for e in events if str(e.get("date", "")).startswith(day)), None)
        if hit is None:
            problems.append(f"{day} 快照里没有这次食，无法回归")
            continue
        t = ast.Time.Parse(hit["date"])
        ap = gm.axis_point(t, vec=True)
        if ap is None:
            problems.append(f"{day} 算不出中心线落点")
            continue
        km = gm.shadow_width(t, ap[2])
        dev = (km - nasa_km) / nasa_km * 100.0
        rows.append((day, case["title"], km, nasa_km, dev))
        if abs(dev) > tol:
            problems.append(f"{day} {case['title']} 实测 {km:.1f} km vs NASA {nasa_km:.0f} km，偏差 {dev:+.1f}% 超过 {tol}%")

    print(f"基准 {CAL}（tolerance {tol}%，retrieved {cal.get('retrieved_at')}）")
    for day, title, km, nasa_km, dev in rows:
        print(f"  {day}  {title}  本项目 {km:6.1f} km   NASA {nasa_km:5.0f} km   偏差 {dev:+5.1f}%")

    if problems:
        print(f"\n发现 {len(problems)} 个问题：")
        for p in problems:
            print(" -", p)
        return 1
    print(f"\n{len(rows)} 例全部在 {tol}% 内")
    return 0


if __name__ == "__main__":
    sys.exit(main())
