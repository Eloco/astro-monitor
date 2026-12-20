#!/usr/bin/env python3
"""结构校验器：每次提交跑一遍，规则不靠自觉。

检查四类东西：
1. 数据快照 astro_monitor/data/astro_data.json 的结构与内部一致性
2. 数据源登记表 astro_monitor/data/sources.json 的字段纪律
3. 两份成品 HTML 的「卫生」：不许出现本机绝对路径、密钥、白名单外的外部域名
4. HTML 内联快照与 JSON 快照的关键计数必须一致（防止改了数据忘了重新生成）
5. 五语言 i18n（zh/en/ja/ar/ru）：语言选择器、词典与英文回退齐全

用法：python3 scripts/validate.py
返回码 0 全绿，1 有问题。
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "astro_monitor", "data")
SNAP = os.path.join(DATA, "astro_data.json")
SOURCES = os.path.join(DATA, "sources.json")
PAGES = ["天文事件监控台.html", "全球天文地图.html"]
SIMPLE_PAGES = ["index.html"]  # GitHub Pages 入口：只查卫生，不查内联快照

# 页面里允许出现的外部域名（其余一律报错）
ALLOW_HOSTS = {
    "www.w3.org",            # SVG 命名空间，不是请求
}

KIND_KEYS = {"total", "annular", "hybrid", "partial"}
GRADES = {"official", "mirror", "secondhand"}
URL_RE = re.compile(r"https?://([^/\s\"'()<>]+)")

problems = []


def bad(msg):
    problems.append(msg)


def check_snapshot():
    if not os.path.exists(SNAP):
        bad("缺少 astro_monitor/data/astro_data.json，先跑 astro_monitor.py")
        return None
    d = json.load(open(SNAP, encoding="utf-8"))

    for key in ("generated_at", "events", "space_weather", "map", "counts"):
        if key not in d:
            bad(f"astro_data.json 缺字段：{key}")

    events = d.get("events", [])
    if d.get("counts", {}).get("events") != len(events):
        bad(f"counts.events={d.get('counts', {}).get('events')} 与实际 {len(events)} 条不符")

    dated = [e for e in events if e.get("date")]
    if len(dated) < len(events) * 0.95:
        bad(f"{len(events) - len(dated)} 条事件缺 date")

    cats = {e.get("cat") for e in events}
    if None in cats or "" in cats:
        bad("存在 cat 为空的事件")

    sw = d.get("space_weather", {})
    if sw.get("kp_now") is None and not sw.get("ok"):
        print("提示：空间天气为离线快照（sw.ok=false），跳过 Kp 范围检查")
    else:
        kp = sw.get("kp_now")
        if kp is not None and not (0 <= kp <= 9):
            bad(f"Kp={kp} 越界")

    mp = d.get("map", {})
    paths, w, h = mp.get("paths"), mp.get("w"), mp.get("h")
    if not paths:
        bad("map.paths 为空，底图没生成")
    else:
        # 仪表盘用 110m（1000x500），地图页用 50m（2000x1000），两套底图并存
        if (w, h) != (1000, 500):
            bad(f"仪表盘底图坐标系应为 1000x500，实际 {w}x{h}")
        if len(paths) < 100:
            bad(f"仪表盘底图轮廓只有 {len(paths)} 条，疑似损坏")

    imp = d.get("impact", {})
    for f in imp.get("fireballs", []):
        if not (-90 <= f.get("lat", 999) <= 90 and -180 <= f.get("lon", 999) <= 180):
            bad(f"火球坐标越界：{f.get('date')}")
        if (f.get("energy") or 0) <= 0:
            bad(f"火球能量非正：{f.get('date')}")
    print(f"快照  {len(events):4} 事件 · 火球 {len(imp.get('fireballs', []))} · 底图 {len(paths or [])} 条")
    return d


def check_sources():
    if not os.path.exists(SOURCES):
        bad("缺少 astro_monitor/data/sources.json")
        return
    src = json.load(open(SOURCES, encoding="utf-8")).get("sources", [])
    ids = [s.get("id") for s in src]
    if len(ids) != len(set(ids)):
        bad("sources.json 有重复 id")
    for s in src:
        sid = s.get("id", "?")
        u = s.get("url", "")
        if not re.match(r"^https?://", u):
            bad(f"sources.json {sid} url 不是 http(s)：{u[:50]}")
        if s.get("grade") not in GRADES:
            bad(f"sources.json {sid} grade 不在词表 {sorted(GRADES)}：{s.get('grade')!r}")
        for key in ("name", "purpose", "used_by"):
            if not (s.get(key) or "").strip():
                bad(f"sources.json {sid} 缺 {key}")
    print(f"信源  {len(src):4} 条登记")


def check_pages(snap):
    ej = None
    for name in SIMPLE_PAGES:
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            continue
        html = open(path, encoding="utf-8").read()
        if "/Users/" in html or "/home/" in html:
            bad(f"{name} 含本机绝对路径")
        for pat in ("ghp_", "AKIA", "api_key="):
            if pat in html:
                bad(f"{name} 含敏感串 {pat}")
        for m in re.finditer(r'(?:<link[^>]+href|<script[^>]+src|url\()\s*["\']?(https?://[^"\')\s>]+)', html):
            bad(f"{name} 含有外部资源引用：{m.group(1)[:80]}")
    for name in PAGES:
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            bad(f"缺少成品页 {name}")
            continue
        html = open(path, encoding="utf-8").read()

        if "/Users/" in html or "/home/" in html:
            bad(f"{name} 含本机绝对路径")
        # 单文件必须自包含：不许 <link>/<script src>/url() 拉外部资源
        for m in re.finditer(r'(?:<link[^>]+href|<script[^>]+src|url\()\s*["\']?(https?://[^"\')\s>]+)', html):
            bad(f"{name} 含有外部资源引用，破坏单文件自包含：{m.group(1)[:80]}")
        for pat in ("DEMO_KEY", "api_key=", "ghp_", "AKIA"):
            if pat in html:
                bad(f"{name} 含敏感串 {pat}")
        if re.search(r"\bnavigator\.geolocation\b", html):
            bad(f"{name} 调用了地理定位接口")

        hosts = set(URL_RE.findall(html))
        extra = {h for h in hosts if h not in ALLOW_HOSTS}
        if extra:
            bad(f"{name} 引用白名单外域名：{sorted(extra)}")

        m = re.search(r"const D = (\{.*?\});\n", html, re.S)
        if not m:
            bad(f"{name} 找不到内联快照 const D")
            continue
        try:
            inline = json.loads(m.group(1))
        except json.JSONDecodeError as e:
            bad(f"{name} 内联快照不是合法 JSON：{e}")
            continue
        n = len(inline.get("eclipses") or []) + len(inline.get("events") or [])
        if snap is not None and n == 0 and not inline.get("land"):
            bad(f"{name} 内联快照为空壳")
        if "地图" in name:
            ej = inline
    return ej


def check_inline_consistency(inline_map):
    """地图页内联的是 50m 底图（world_paths50.json），与仪表盘的 110m 不是同一份"""
    if inline_map is None:
        return
    ref = os.path.join(DATA, "world_paths50.json")
    if not os.path.exists(ref):
        bad("缺少 astro_monitor/data/world_paths50.json")
        return
    ref_paths = len(json.load(open(ref, encoding="utf-8")).get("paths", []))
    paths = len(inline_map.get("land", {}).get("paths", []) or [])
    if paths != ref_paths:
        bad(f"地图页内联底图 {paths} 条 ≠ world_paths50.json {ref_paths} 条，改完底图忘了重新生成")
    if inline_map.get("land", {}).get("w") != 2000:
        bad("地图页底图宽度应为 2000")


def check_i18n():
    """五语言门禁：选择器五档、词典五语言、英文回退，缺一即失败。"""
    for name in PAGES + SIMPLE_PAGES:
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            continue
        html = open(path, encoding="utf-8").read()
        if 'id="langSel"' not in html:
            bad(f"{name} 缺语言选择器 langSel")
        for lang in ("zh", "en", "ja", "ar", "ru"):
            if f'value="{lang}"' not in html:
                bad(f"{name} 语言选择器缺 {lang}")
            if f'"{lang}":' not in html and f"'{lang}':" not in html:
                bad(f"{name} i18n 词典缺 {lang}")
        if "I18N.en" not in html:
            bad(f"{name} 缺英文回退 I18N.en")
    print("i18n  zh/en/ja/ar/ru 五语言 + 英文回退")


def main():
    snap = check_snapshot()
    check_sources()
    inline_map = check_pages(snap)
    check_inline_consistency(inline_map)
    check_i18n()

    if problems:
        print(f"\n发现 {len(problems)} 个问题：")
        for p in problems[:50]:
            print(" -", p)
        return 1
    print("\n全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
