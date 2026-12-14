# 06 · Prokurátor A · Námietky po kontrole C, 14. 12. 2026

Námietky A k stavu po kontrole C ([04_C_kontrola.md](04_C_kontrola.md)). Zápis je stručný a drží zadanie A.

## Námietky

| námietka | závažnosť | čo je zle | čo A žiada |
|---|---|---|---|
| A1 úľava ticku | stredná | `tester/research/quality.py` ~143-151: ceny na 10× jemnejšej mriežke dajú `warning` pre každý trh a celý rad. | Úľava platí len pre BTCUSDT Binance s tickom 0,01 do 12. 5. 2022 vrátane. Údaj je v dátach. Mimo okna je `error`. Testy: ES o pol ticku `error`, BTC pred 12. 5. 2022 na 0,01 `warning`, BTC po ňom na 0,01 `error`. |
| A2 FOMC 18. 3. 2020 | stredná | `tester/calendar_us.json` nemá plánované zasadnutie 18. 3. 2020 (zrušené 15. 3. 2020). | Výskum (`minutes_to_fomc`) číta plán známy vopred. Okno správ fill v2, spread a `tester.calendar` čítajú skutočné vyhlásenia. Výsledok fill v2 a spreadu sa nezmení. Test počtu dátumov 2015–2020 a test zoznamov. Overiť roky 2010–2020. |
| A3 prahy a vzorky | stredná | `threshold_errors` prijme NaN a nekonečno. `baseline.methods` nežiada `unconditional`. | Odmietnuť NaN a nekonečno (`math.isfinite`). Žiadať `unconditional` popri `circular_shift` v hypotéze aj v úlohe. Plató pri jednom variante opísať v `docs/VYSKUM.md`; zmenu smernice len navrhnúť. |
| A4 zahriatie predošlého obdobia | nízka | `tester/research/features.py` ~935-967: história `prev_day_*` a `prev_week_*` nepokryje rolovanie vnútri predošlého dňa CME. | Predĺžiť históriu alebo počítať `roll_in_warmup` od začiatku predošlého obdobia. `config_sha` sa nezmení. Zmerať zmenu udalostí hypotéz v registri. |
| A5 `without_jump` | nízka | `quality.py` ~171 počíta `jump` inak ako engine. | Počítať cez `outcome.roll_switches`. |
| A6 mimoriadne zatvorenia NYSE | nízka | 5. 12. 2018 a 9. 1. 2025 nie sú sviatky premenných. | Jedna veta v docstringu `trading_day_*`, `trading_days_to_holiday` a v `docs/VYSKUM.md`. |
| A7 testy | nízka | Chýbajú testy veľkosti a rolovania. | Veľkosť testu na nule pre `hour_matched`, `vol_matched`, `regime_matched` so zhlukmi. Rolovanie: `adjust` na vyššom TF, bar cez prepnutie pri TF nezarovnanom na 00:00 UTC, dve rolovania v horizonte, bariéry z 1m pri `latency`. |
