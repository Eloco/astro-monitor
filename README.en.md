# Astro Monitor

Two **single-file** astronomy pages: data is computed/fetched locally in Python and inlined into HTML; the pages reference **no external resources** and work offline after download.

| File | Contents |
| --- | --- |
| `天文事件监控台.html` | Event timeline: eclipses, planetary oppositions/elongations, alignments, meteor showers, space weather, near-Earth asteroids, fireballs |
| `全球天文地图.html` | Zoomable world map: live day/night terminator, eclipse centerlines, auroral oval, fireball sites, observatories, time machine |

Live (GitHub Pages, updated with the weekly snapshot): <https://eloco.github.io/astro-monitor/>

## Languages

The UI supports five languages: Chinese (zh), English (en), Japanese (ja), Arabic (ar, RTL), and Russian (ru). Use the selector in the top-right corner (saved in `localStorage`), or open a page with `?lang=en` / `?lang=ja` / `?lang=ar` / `?lang=ru`. First visits follow the browser language; anything outside the five falls back to English, and any missing string also falls back to English — Chinese never leaks into a non-Chinese UI.

## Regenerate

```bash
pip install -r requirements.txt
python3 astro_monitor/astro_monitor.py --render-only   # re-render from the existing snapshot
python3 astro_monitor/global_map.py
python3 scripts/validate.py
python3 scripts/check_calibration.py
```

Full documentation (data sources, calibration vs NASA, repository rules) is in the Chinese [README.md](README.md). Not an official project; not affiliated with NASA / NOAA / JPL. Code: MIT.
