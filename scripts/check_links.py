#!/usr/bin/env python3
"""信源可达性巡检：按 astro_monitor/data/sources.json 逐个探活，产出 data/links.csv。

判读口径（沿用 repo-playbook 04）：
- 200/204            → ok
- 401/403/405/429/449 → warn（反爬或限流，不是死链；DONKI 的 DEMO_KEY 就常在这里）
- 5xx                → warn（源站故障，隔周复看）
- 超时 / 连接失败     → warn（本机网络不可达 ≠ 链接死了；换条路能不能到才是判据）
- 404/410            → fail（唯一值得报警的一档）

巡检不进 push 触发，单独 schedule（每周一次，失败只出报告不阻断）。

用法：
  python3 scripts/check_links.py
  HTTP_PROXY=http://127.0.0.1:7890 HTTPS_PROXY=http://127.0.0.1:7890 python3 scripts/check_links.py
"""
import csv
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = os.path.join(ROOT, "astro_monitor", "data", "sources.json")
OUT_DIR = os.path.join(ROOT, "data")
OUT = os.path.join(OUT_DIR, "links.csv")

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
TIMEOUT = 12
WORKERS = 8

WARN_CODES = {401, 403, 405, 429, 449}


def classify(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    ctx = None
    try:
        import certifi  # 沙箱/容器里常见 CA 缺失
        ctx = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        ctx = ssl.create_default_context()
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as r:
            r.read(1)  # 只读一个字节，避免拉整份数据
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:  # 超时 / DNS / TLS
        return f"超时 {type(e).__name__}", 0, "warn"
    ms = int((time.time() - t0) * 1000)
    if code in (200, 204):
        return "200", ms, "ok"
    if code in WARN_CODES:
        return f"{code}反爬" if code in (403, 405, 449) else f"{code}限流", ms, "warn"
    if code >= 500:
        return f"{code}源站故障", ms, "warn"
    if code in (404, 410):
        return f"{code}", ms, "fail"
    return f"{code}", ms, "warn"


def main():
    if not os.path.exists(SOURCES):
        print("缺少 astro_monitor/data/sources.json")
        return 1
    sources = json.load(open(SOURCES, encoding="utf-8")).get("sources", [])
    targets = [(s["id"], s["name"], s["url"]) for s in sources
               if "127.0.0.1" not in s["url"] and "localhost" not in s["url"]]

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        results = list(ex.map(lambda t: classify(t[2]), targets))

    os.makedirs(OUT_DIR, exist_ok=True)
    rows, fails = [], 0
    for (sid, name, url), (status, ms, verdict) in zip(targets, results):
        fails += verdict == "fail"
        rows.append({"id": sid, "name": name, "url": url,
                     "status": status, "ms": ms, "verdict": verdict})
        mark = {"ok": "  ok ", "warn": " warn", "fail": " FAIL"}[verdict]
        print(f"{mark} {sid} {status:<10} {ms:>5}ms  {name}")

    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "name", "url", "status", "ms", "verdict"],
                           quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(rows)

    ok = sum(r["verdict"] == "ok" for r in rows)
    warn = sum(r["verdict"] == "warn" for r in rows)
    print(f"\n汇总 {len(rows)} 条：ok {ok} / warn {warn} / fail {fails} → {os.path.relpath(OUT, ROOT)}")
    print("ok 是同义反复，fail 才是信息。")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
