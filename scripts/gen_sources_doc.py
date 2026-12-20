#!/usr/bin/env python3
"""由 astro_monitor/data/sources.json 生成 docs/DATA-SOURCES.md。

唯一真相是 sources.json；这份 md 是派生物，改内容请改 json 再重新生成：
  python3 scripts/gen_sources_doc.py
CI 会校验两者一致（不一致 = 忘了重新生成）。
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "astro_monitor", "data", "sources.json")
OUT = os.path.join(ROOT, "docs", "DATA-SOURCES.md")

GRADE_ZH = {"official": "一手官方", "mirror": "官方镜像", "secondhand": "二手转述"}
HEAD = """# 数据源登记

> 本文件由 `astro_monitor/data/sources.json` 生成，**不要手改**。
> 改数据源请改 json，再跑 `python3 scripts/gen_sources_doc.py`。

判真级别只用三个离散值：`official`（一手官方接口）、`mirror`（官方镜像 / CDN）、
`secondhand`（二手转述，只在前两者都不可用时使用，且必须写明原始页状态）。

可达性由 `scripts/check_links.py` 每周巡检一次，结果写 `data/links.csv`（不进版本库）。
`ok` 是同义反复，`fail`（仅 404/410）才是信息；403/429/超时一律记 warn —— 那是反爬或本机网络，不是死链。

| id | 数据源 | 级别 | 用途 | 使用者 | 已知的坑 |
|---|---|---|---|---|---|
"""


def main():
    src = json.load(open(SRC, encoding="utf-8")).get("sources", [])
    lines = [HEAD]
    for s in src:
        note = (s.get("status_note") or "—").replace("|", "／")
        lines.append(
            f"| {s['id']} | [{s['name']}]({s['url']}) | {GRADE_ZH.get(s.get('grade'), s.get('grade'))} "
            f"| {s['purpose']} | `{s['used_by']}` | {note} |\n"
        )
    lines.append(
        "\n## 降级顺序\n\n"
        "1. 同站新址 → 2. 同机构镜像 / 权威存档 → 3. 二手权威转述（注明原始页已失效）→ 4. 留空 + 说明。\n"
        "**禁止**编一个看起来合理的 URL。\n"
    )
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    content = "".join(lines)
    old = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
    open(OUT, "w", encoding="utf-8").write(content)
    print(("更新 " if old != content else "无变化 ") + os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    main()
