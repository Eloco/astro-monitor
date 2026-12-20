# 天文事件监控 · Astro Monitor

两个**单文件**天文可视化页面：数据由 Python 在本地计算/抓取后内联进 HTML，页面本身**不引用任何外部资源**（无 CDN、无外部字体、无统计脚本），下载后离线可看。

| 文件 | 内容 |
| --- | --- |
| `天文事件监控台.html` | 事件时间线：日月食、行星冲日/大距、行星连珠、流星雨、空间天气、近地小行星、火球 |
| `全球天文地图.html` | 可缩放世界地图：实时昼夜分界线、日食带中心线、极光带、火球落点、观测台站、时间机器 |

在线看（GitHub Pages，随每周快照自动更新）：<https://eloco.github.io/astro-monitor/>

![布局示意](docs/map.png)

## 全球天文地图做了什么

- **实时昼夜分界**：按查看时刻解算太阳直射点（赤纬、均时差），逐经度解 `tanφ = -cosH / tanδ` 得到晨昏线，夜半球压暗、直射点带光晕
- **日食带**：每场日食沿食甚 ±5 小时、2 分钟步长解日月影轴与地球椭球的交点，得到中心线轨迹；食带宽度用「日月视半径差 vs 视中心角距」在横截方向上二分求零点，`宽度 = 2 × 半宽`
- **极光带**：按当前 Kp 的经验纬度带 `67 - 2.6·Kp` 估算，Kp 越高向赤道扩张（经验值，不是真实卵形边界）
- **火球**：JPL CNEOS 卫星空爆目录，圆圈大小按当量开方缩放
- 滚轮/拖拽缩放、`+/-` 按钮、时间机器（±24 小时）、24 小时演示动画、图层面板、点选详情

### 食带宽度与 NASA 的对照

基准值取自 NASA GSFC 日月食年表页的 Path Width（食甚时刻地面最大宽度），
存在 `astro_monitor/data/calibration.json`，由 `scripts/check_calibration.py` 每次从节气重算比对，偏差 >4% 让 CI 失败：

| 日期 | 类型 | 本项目 | NASA | 偏差 |
| --- | --- | ---: | ---: | ---: |
| 2027-02-06 | 日环食 | 277.8 km | 282 km | −1.5% |
| 2027-08-02 | 日全食（埃及） | 260.9 km | 258 km | +1.1% |
| 2028-01-26 | 日环食 | 324.5 km | 323 km | +0.5% |
| 2028-07-22 | 日全食（澳洲） | 235.1 km | 230 km | +2.2% |

来源：[NASA 2027 年食表](https://eclipse.gsfc.nasa.gov/OH/OH2027.html)、[NASA 2028 年食表](https://eclipse.gsfc.nasa.gov/OH/OH2028.html)（2026-12-18 核）。
四例最大偏差 2.2%，只在食甚点对照；沿食带两端 Google/NASM 未对照，边缘仍可能有公里级误差。

## 重新生成

```bash
pip install -r requirements.txt          # 版本已锁定
python3 astro_monitor/astro_monitor.py   # 抓空间天气 + 算天象 → astro_data.json，并生成 天文事件监控台.html
python3 astro_monitor/global_map.py      # 读 astro_data.json → 生成 全球天文地图.html
python3 scripts/validate.py              # 结构与页面卫生，提交前必跑
python3 scripts/check_calibration.py     # 食带宽度回归（对照 NASA）
```

只改了模板、想按现有快照重渲染（不重新抓数据）：

```bash
python3 astro_monitor/astro_monitor.py --render-only
python3 astro_monitor/global_map.py
```

- `--offline` 跳过全部网络请求，只用天文计算（**会重写快照里的空间天气为离线态**，只想重渲染页面请用 `--render-only`）
- 依赖：`pip install -r requirements.txt`（astronomy-engine + certifi）
- 仓库里的 `refresh` workflow 每周一 12:00（北京时间）自动跑一遍上面两条命令，有变化就提交
- `astro_monitor/data/` 下的 `world_paths*.json` 由 `tools/make_map.py` 从 Natural Earth topojson 转换而来

## 发布到线上

仓库与线上是两条通道，别混：

| 通道 | 谁驱动 | 什么时候更新 |
|---|---|---|
| GitHub Pages（<https://eloco.github.io/astro-monitor/>） | `refresh` workflow 提交后自动重建 | 每周一快照刷新后 |
| 镜像站两页 | 需在本机跑 `./scripts/publish_online.sh` | 手动，或用 `scripts/launchd/` 里的定时任务 |

`./scripts/publish_online.sh` 会先跑 `validate.py` 与 `check_calibration.py`，再拒绝发布有未提交改动的成品页，
然后逐页 `+deploy` 并轮询到 `finished`；`--dry-run` 只过门禁不发。
定时发布模板（周一 12:10，需本机有 lark-cli 登录态）：

```bash
cp scripts/launchd/com.eloco.astro-monitor.publish.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.eloco.astro-monitor.publish.plist
```

## 数据来源

逐条登记在 **[docs/DATA-SOURCES.md](docs/DATA-SOURCES.md)**（含判真级别、使用者、已知的坑），
唯一真相是 `astro_monitor/data/sources.json`，那份 md 由脚本生成。

- 空间天气：NOAA SWPC（Kp 指数、X 射线通量、太阳风、质子通量、警报流）
- 太阳活动与近地天体：NASA DONKI（CME / GST / SEP）、JPL CNEOS Fireball、JPL CAD
- 天文解算：[astronomy-engine](https://github.com/cosinekitty/astronomy)（MIT）
- 陆地轮廓：Natural Earth 1:50m（public domain）

## 仓库纪律

**规则写进脚本，不写进自觉**。

| 命令 | 管什么 | 何时跑 |
|---|---|---|
| `python3 scripts/validate.py` | 快照结构、计数一致、信源字段纪律、页面卫生（无本机路径/密钥/白名单外域名）、五语言 i18n 门禁 | 每次提交，CI 跑 |
| `python3 scripts/check_calibration.py` | 食带宽度对照 NASA 基准（`data/calibration.json`），偏差 >4% 失败 | 每次提交，CI 跑 |
| `python3 scripts/check_links.py` | 16 个上游端点的可达性，结果 `data/links.csv`（派生物，不进库） | 每周一，CI `links` |
| `python3 scripts/gen_sources_doc.py` | 由 `sources.json` 重生成 `docs/DATA-SOURCES.md` | 改信源后，CI 校验一致性 |

几条约定：

- **判真分级只允许三个离散值**：`official` / `mirror` / `secondhand`，不写自由文本
- **死链三档降级**：同站新址 → 同机构镜像 → 二手转述（注明原始页已失效）；都没有就留空 + 写原因，**绝不编 URL**
- **404 才算 fail**：403/429/超时是反爬或本机网络，只记 warn
- 两页 HTML 是**派生物**，由 `astro_monitor/*.py` 生成，不手改；改完数据要重新生成，`validate.py` 会抓「改了 JSON 忘了重建」

## 语言 / Languages

界面支持五种语言：中文（zh）、English（en）、日本語（ja）、العربية（ar，RTL）、Русский（ru）。
右上角选择器切换，选择记在浏览器 `localStorage`；也可用 URL 参数直达，如 `?lang=en`、`?lang=ja`、`?lang=ar`、`?lang=ru`。
首次访问按浏览器语言匹配，不在五种之内回退英文；某条文案缺失时同样回退英文，不会把中文漏进非中文界面。
数据快照仍以中文为 canonical 形式存储，事件标题/说明、城市与台站名在页面渲染层按语言翻译。
简版说明：[English](README.en.md) · [日本語](README.ja.md) · [العربية](README.ar.md) · [Русский](README.ru.md)

## 说明

- 页面是**生成时快照**，不自动刷新；顶部有一个「数据 N 前」的实时相对时间，用来提醒快照有多旧。要更新就重跑生成脚本
- 上游抓取失败时不会伪造数据：快照里 `space_weather.ok=false`，页面按缺项显示，不清零、不沿用旧值冒充最新
- 所有天象为**计算预测**；食带宽度、极光带位置是几何/经验估算，可用于观测规划，不作专业授时或精密星历依据
- 火球目录有约 1–2 个月的发布滞后，近期为空属正常，不代表没有事件
- 界面五语言（见下）；无后端、无统计、无 Cookie、无字号字体外链，页面不发任何外部请求
- 非官方项目，与 NASA / NOAA / JPL 无从属关系；数据以各机构原始页面为准

## License

代码 MIT（见 `LICENSE`）。天文数据归各数据源所有（NASA / NOAA / JPL 为美国联邦政府作品，公有领域），地图底图 Natural Earth 为公有领域，解算引擎 astronomy-engine 为 MIT。页面不再引用任何第三方字体或 CDN。
