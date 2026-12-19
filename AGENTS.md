# AGENTS.md

给在这个仓库里动手的 AI Agent（和未来的自己）的规则。本项目按
[repo-playbook](https://github.com/Eloco/repo-playbook) 与
[repo-agent-playbook](https://github.com/Eloco/repo-agent-playbook) 的纪律维护：
**规则写进脚本，不写进自觉；结论要有证据；不编数据、不编 URL。**

## 仓库是什么

两个单文件 HTML 天文页面（`天文事件监控台.html`、`全球天文地图.html`）＋ 生成它们的
Python 引擎（`astro_monitor/`）。HTML 是**派生物**，不手改；改模板或数据后重跑生成脚本。

## 改之前

1. 先读 `README.md` 的「仓库纪律」和 `docs/DATA-SOURCES.md`，那里是信源与已知的坑。
2. 确认改动落在哪一类：数据（`data/*.json`）、模板（`*_template.html`）、引擎（`*.py`）、治理脚本（`scripts/`）、CI（`.github/workflows/`）。
3. 动几何/天文算法的，必须同时看 `scripts/check_calibration.py` 是否仍能通过。

## 必须遵守

- **页面自包含**：两份 HTML 不得出现 `<link href="http…">`、`<script src="http…">`、`url(http…)`。
  `scripts/validate.py` 会拦；外部域名白名单只剩 `www.w3.org`（SVG 命名空间，不是请求）。
- **不得泄漏本机信息**：页面、文档、提交里不许出现 `/Users/`、`/home/`、内网 IP、`ghp_`、`api_key=`、`DEMO_KEY`（后者只允许出现在 `astro_monitor.py` 的 URL 常量里，不进成品页）。
- **不调浏览器定位**：页面不得使用 `navigator.geolocation`；所有「当前位置」由用户点选或按时间解算。
- **数字只有一个来源**：食带宽度基准值只写在 `astro_monitor/data/calibration.json`（含 NASA 来源 URL），
  README 里的对照表必须与 `check_calibration.py` 的输出一致；改了算法就重跑并把新偏差写进 README。
- **信源只认 `sources.json`**：新增端点先登记（`official` / `mirror` / `secondhand` 三选一，写 `status_note` 说明坑），
  再 `python3 scripts/gen_sources_doc.py` 重生成 `docs/DATA-SOURCES.md`。死链三档降级，**绝不猜 URL**。
- **依赖锁版本**：`requirements.txt` 用 `==`；CI 里的 Action 固定到 40 位 commit SHA（注释保留版本号）。
- **失败要说出来**：上游抓不到就让字段缺项 / `space_weather.ok=false`，不要清零、不要把旧值包装成最新，
  也不要在页面里把「来源未更新」写成「数据正常」。

## 改之后（提交前）

```bash
python3 astro_monitor/astro_monitor.py --render-only   # 只改模板时
python3 astro_monitor/global_map.py
python3 scripts/validate.py            # 结构 + 页面卫生 + 派生物计数
python3 scripts/check_calibration.py   # 食带宽度 vs NASA
python3 scripts/gen_sources_doc.py && git diff --exit-code docs/DATA-SOURCES.md
```

全绿才提交。提交信息用 `feat:` / `fix:` / `chore:` / `data:` 前缀；
`data:` 只给定时快照刷新用。

## 发布

- 仓库更新 ≠ 线上更新。Pages 随 `main` 自动发布；豆包两页只在跑 `./scripts/publish_online.sh` 后更新。
- 交付时要区分三种状态：本地已改 / 已推送 / 已发布线上，不能把 `git push` 说成「已上线」。

## 不要做

- 不要把成品 HTML 改成引用 CDN、外部字体、地图瓦片或统计脚本。
- 不要把带国界/归属标注的底图换进来：现有地图只有陆地轮廓（Natural Earth `land`），不含任何国界、旗帜或行政区划；
  换成带边界的图源属于需要专项审查的变更，先跟维护者确认。
- 不要在城市/台站列表里加入可能被解读为立场表达的地区称谓；只加可核对的、来源明确的点位。
- 不要在 CI 里加需要密钥的步骤；本仓库所有工作流都是只读或仅 `contents: write` 的快照提交。
- 不要把「预测」「估算」写成「实测」「官方」。

## 状态口径

写文档时区分：**已实现**（代码在路径上）／**已验证**（脚本或 CI 跑过）／**已发布**（线上页面已更新）／**计划中**。
本地生成成功不等于线上已更新——线上两页由维护者另行发布。
