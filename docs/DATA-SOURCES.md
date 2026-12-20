# 数据源登记

> 本文件由 `astro_monitor/data/sources.json` 生成，**不要手改**。
> 改数据源请改 json，再跑 `python3 scripts/gen_sources_doc.py`。

判真级别只用三个离散值：`official`（一手官方接口）、`mirror`（官方镜像 / CDN）、
`secondhand`（二手转述，只在前两者都不可用时使用，且必须写明原始页状态）。

可达性由 `scripts/check_links.py` 每周巡检一次，结果写 `data/links.csv`（不进版本库）。
`ok` 是同义反复，`fail`（仅 404/410）才是信息；403/429/超时一律记 warn —— 那是反爬或本机网络，不是死链。

| id | 数据源 | 级别 | 用途 | 使用者 | 已知的坑 |
|---|---|---|---|---|---|
| s01 | [NOAA SWPC 行星 Kp 指数](https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json) | 一手官方 | 地磁活动等级、极光带估算输入 | `astro_monitor.py` | 纯 JSON，无需鉴权；3 小时一格，滞后约 1 小时 |
| s02 | [NOAA SWPC Kp 预报](https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json) | 一手官方 | 未来 3 天 Kp 预测 | `astro_monitor.py` | 预测值，非观测 |
| s03 | [NOAA SWPC GOES X 射线通量](https://services.swpc.noaa.gov/json/goes/primary/xrays-1-day.json) | 一手官方 | 太阳耀斑等级（A/B/C/M/X） | `astro_monitor.py` | 1 分钟精度，取 0.1-0.8nm 通道 |
| s04 | [NOAA SWPC 太阳风](https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json) | 一手官方 | 太阳风速度、密度 | `astro_monitor.py` | DSCOVR/ACE 实时流，字段含 null 需过滤 |
| s05 | [NOAA SWPC 行星际磁场](https://services.swpc.noaa.gov/json/rtsw/rtsw_mag_1m.json) | 一手官方 | Bz 分量（南向 Bz 是地磁暴前兆） | `astro_monitor.py` | — |
| s06 | [NOAA SWPC 高能质子](https://services.swpc.noaa.gov/json/goes/primary/integral-protons-1-day.json) | 一手官方 | SEP 事件（质子耀斑）判据 | `astro_monitor.py` | 单位 pfu，>10 视为 S1 |
| s07 | [NOAA SWPC 警报流](https://services.swpc.noaa.gov/products/alerts.json) | 一手官方 | 官方警报原文（含发布时间与编号） | `astro_monitor.py` | 全文为纯文本，需按行切分 |
| s08 | [NASA DONKI CME](https://api.nasa.gov/DONKI/CME?startDate=2026-11-01&endDate=2026-12-31&api_key=DEMO_KEY) | 一手官方 | 日冕物质抛射事件 | `astro_monitor.py` | DEMO_KEY 有严格限流，常见 429（记 warn 不记 fail）；本地有 6 小时文件缓存兜底 |
| s09 | [NASA DONKI GST](https://api.nasa.gov/DONKI/GST?startDate=2026-11-01&endDate=2026-12-31&api_key=DEMO_KEY) | 一手官方 | 地磁暴事件记录 | `astro_monitor.py` | 同上，限流 |
| s10 | [NASA DONKI SEP](https://api.nasa.gov/DONKI/SEP?startDate=2026-11-01&endDate=2026-12-31&api_key=DEMO_KEY) | 一手官方 | 太阳高能粒子事件 | `astro_monitor.py` | DONKI/FLR 端点已下线（404），不要回退到它 |
| s11 | [JPL CNEOS 火球目录](https://ssd-api.jpl.nasa.gov/fireball.api?limit=20) | 一手官方 | 卫星监测的大气空爆事件（能量、高度、经纬度） | `global_map.py / astro_monitor.py` | 官方说明有 1-2 个月滞后，近期事件可能缺失，属正常 |
| s12 | [JPL CNEOS 近地小行星接近](https://ssd-api.jpl.nasa.gov/cad.api?date-min=now&date-max=%2B60&dist-max=0.05&limit=20&sort=date) | 一手官方 | 60 天内 0.05AU 内掠过的近地天体 | `astro_monitor.py` | — |
| s13 | [Natural Earth 1:50m 陆地（jsDelivr 镜像）](https://fastly.jsdelivr.net/npm/world-atlas@2/land-50m.json) | 官方镜像 | 地图陆地轮廓（topojson） | `tools/make_map.py` | cdn.jsdelivr.net 在本机 TLS 失败，必须用 fastly.jsdelivr.net；raw.githubusercontent.com 不可达 |
| s14 | [astronomy-engine（PyPI）](https://pypi.org/pypi/astronomy-engine/json) | 一手官方 | 日月行星位置、日月食解算引擎 | `全部脚本` | MIT；纯 Python 无星历文件依赖 |
| s15 | [NASA GSFC 日月食年表 2027](https://eclipse.gsfc.nasa.gov/OH/OH2027.html) | 一手官方 | 食带宽度、食甚时刻的外部对照基准 | `scripts/check_calibration.py` | Path Width 为食甚时刻地面最大宽度；页面为 HTML 表格，人工摘录进 calibration.json（2026-12-18 核） |
| s16 | [NASA GSFC 日月食年表 2028](https://eclipse.gsfc.nasa.gov/OH/OH2028.html) | 一手官方 | 同上，2028 两次食的宽度基准 | `scripts/check_calibration.py` | 同上 |

## 降级顺序

1. 同站新址 → 2. 同机构镜像 / 权威存档 → 3. 二手权威转述（注明原始页已失效）→ 4. 留空 + 说明。
**禁止**编一个看起来合理的 URL。
