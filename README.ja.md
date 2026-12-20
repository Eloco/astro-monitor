# Astro Monitor（天文モニター）

**単一ファイル**の天文ページ2枚：データはPythonでローカル計算・取得してHTMLに埋め込み、ページは**外部リソースを一切参照しません**。ダウンロード後はオフラインで閲覧できます。

| ファイル | 内容 |
| --- | --- |
| `天文事件监控台.html` | イベントタイムライン：日食・月食、惑星の衝・最大離角、惑星直列、流星群、宇宙天気、地球近傍小惑星、火球 |
| `全球天文地图.html` | ズーム可能な世界地図：昼夜境界線、日食中心線、オーロラ帯、火球落下点、観測所、タイムマシン |

オンライン（GitHub Pages、週次スナップショットで更新）：<https://eloco.github.io/astro-monitor/>

## 言語

UIは5言語対応：中国語（zh）、英語（en）、日本語（ja）、アラビア語（ar、RTL）、ロシア語（ru）。右上のセレクターで切替（`localStorage`に保存）、または `?lang=ja` のようにURLパラメータで直接開けます。初回はブラウザ言語に合わせ、5言語以外は英語にフォールバックします。欠けた文言も英語にフォールバックし、非中国語UIに中国語が漏れることはありません。

## 再生成

```bash
pip install -r requirements.txt
python3 astro_monitor/astro_monitor.py --render-only
python3 astro_monitor/global_map.py
python3 scripts/validate.py
python3 scripts/check_calibration.py
```

詳細（出典、NASAとの食帯幅比較、リポジトリ規則）は中国語の [README.md](README.md) を参照。非公式プロジェクトで、NASA / NOAA / JPLとは無関係です。コード：MIT。
