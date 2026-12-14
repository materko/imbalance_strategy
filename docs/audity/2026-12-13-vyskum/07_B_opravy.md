# 07 · Inžinier B · Opravy námietok A po kontrole C, 14. 12. 2026

Odpoveď na námietky [06_A_po_C.md](06_A_po_C.md). Testy opráv sú v `tester/tests/test_research_audit.py` (sekcia „námietky A po kontrole C“) a v `tester/tests/test_research_roll.py`.

## Opravy

| námietka | oprava (súbor:riadok) | test |
|---|---|---|
| A1 | Tabuľka `OLD_TICKS` (`tester/research/quality.py:27-34`): `btcusdt_binance` má tick 0,01 do 12. 5. 2022 vrátane. Kontrola ticku (`quality.py:152-165`) uzná starší tick len pre ceny v jeho období. Ostatné ceny mimo mriežky idú do podielu chýb ako doteraz (`error` nad 1 %). | `test_a1_tick_relief_only_for_btc_before_change`; `test_btc_old_finer_tick_is_warning_and_off_grid_is_error` má nové pole `on_finer_tick` (počet). |
| A2 | `tester/calendar_us.json:190-197`: blok FOMC má `cancelled` (2020-03-18 14:00) a `unscheduled` (2020-03-03 10:00, 2020-03-15 17:00); `_comment` opisuje, kto čo číta. `fomc_decisions` (`tester/research/features.py:1075-1090`) berie `dates` a `cancelled`. Fill v2, spread a `tester.calendar` čítajú len `dates`. | `test_minutes_to_fomc_counts_to_next_scheduled_decision` (2015–2020: 48 dátumov, 8 v každom roku 2010–2026); `test_a2_fomc_plan_for_research_and_actual_for_fill_v2`. |
| A3 | `threshold_errors` odmietne NaN a nekonečno v `criteria`, `stability` a `min_effect` (`tester/research/hypothesis.py:81-106`). `REQUIRED_BASELINES` a `required_baselines` (`hypothesis.py:110-118`) žiadajú `circular_shift` aj `unconditional`; volá ich `hy.validate` aj `task.validate` (`tester/research/task.py:102-105`). `docs/VYSKUM.md`, „Rozhodnutie“: veta o plató pri jednom variante. | `test_a3_thresholds_reject_nan_inf_and_need_unconditional`, `test_a3_committed_hypotheses_pass_validate`; úlohy a šablóny knižnice overia `test_example_task_is_valid` a test šablón v `test_research_stage2.py`. |
| A4 | Premenná má voliteľné `roll_history` (`features.py:46-51`). `prev_day_*` a `day_gap` majú 2 900 minút, `prev_week_*` 14 000 minút (`features.py:933-980`, `325`). `hy.history(..., roll=True)` ju berie (`hypothesis.py:341-366`). Engine posiela `roll_in_warmup` dlhšie okno `rwarm` (`tester/research/engine.py:264-271`). Zahriatie skenera a kontrolných vzoriek ostáva `history`, takže pool kontrolných vzoriek sa nemení. | `test_a4_prev_day_roll_window_reaches_previous_day_start`; `test_day_feature_history_is_in_minutes` bez zmeny. |
| A5 | `without_jump` počíta `outcome.roll_switches` (`quality.py:185-187`). | `test_a5_without_jump_uses_engine_rule` (`jump` „x“ a −1 sú 2 rolovania bez `jump`). |
| A6 | Veta o mimoriadnych zatvoreniach NYSE v `_month_position`, `trading_day_of_month`, `trading_days_to_month_end` a `trading_days_to_holiday` (`features.py:990`, `1024`, `1033`, `1043`) a v `docs/VYSKUM.md`, „Konfigurácia hypotézy“. | bez testu (text) |
| A7 | Testy odhalili chybu: bar cez prepnutie pri TF nezarovnanom na 00:00 UTC (napríklad 13m) delil high a low celého baru skokom podľa close. `path_prices` teraz berie high a low takého baru z 1m sviečok, každú so svojím delitelom (`tester/research/outcome.py:293-315`). Pri TF zarovnanom na 00:00 UTC (1m až D1 deliteľné 1 440) sa nič nemení. | `test_a7_matched_baselines_keep_size_on_clusters` (3 vzorky); `test_adjust_on_higher_tf_equals_series_without_roll` (30m, 13m); `test_two_rolls_in_horizon_multiply_jumps`; `test_barriers_with_latency_use_adjusted_1m` (30m, 13m). Bez opravy `outcome.py` padnú oba prípady 13m. |

## A2 · Overenie kalendára FOMC

- Zdroj: `federalreserve.gov/monetarypolicy/fomchistorical<rok>.htm`, 2010 až 2020, čítané 14. 12. 2026.
- Plánované zasadnutia 2010 až 2019 sa zhodujú s `dates`: 8 v každom roku.
- Mimoriadne konferenčné hovory bez vyhlásenia o sadzbách (9. 5. 2010, 15. 10. 2010, 1. 8. 2011, 28. 11. 2011, 16. 10. 2013, 4. 3. 2014, 4. 10. 2019) v `dates` nie sú. To je správne.
- Rok 2020: plánované 28.–29. 1., 28.–29. 4., 9.–10. 6., 28.–29. 7., 15.–16. 9., 4.–5. 11., 15.–16. 12. sú v `dates`.
- Rok 2020: 17.–18. 3. je zrušené; je teraz v `cancelled`.
- Rok 2020: mimoriadne 2. 3. (vyhlásenie 3. 3. 10:00) a 15. 3. (vyhlásenie 17:00) sú teraz v `unscheduled`. V `dates` neboli.
- Notačné hlasovania 2020 (19. 3., 23. 3., 31. 3., 27. 8.) zoznam nemá.

## A2 · Porovnanie zoznamov pred a po

- Skript porovnal `fill.news_events_ms`, `fill.news_coverage_ms`, `spread.news_events` a `tester.calendar.events` pred zmenou a po nej (celé pokrytie 2010–2026).
- Výsledok: všetky štyri zoznamy sú zhodné (541 udalostí fill v2; FOMC 135, CPI 203, NFP 203; 531 dní anotácie).
- Výskum `fomc_decisions`: pribudol len 2020-03-18 18:00 UTC (136 namiesto 135).
- `unscheduled` okno správ fill v2 nečíta. Zaradenie by zmenilo výsledky behov, preto je to rozhodnutie používateľa.

## Zmena udalostí hypotéz v registri

Počty sú z tých istých krokov ako `engine` (Data Guard, sken, `roll_in_warmup`, `BarOutcomes`) na L. Register ani `task run` som nespustil. Staré počty sa zhodujú s udalosťou `done` v registri (`rs-prefomc-long` 136, `rs-gapfade-es` 2 343, `rs-imom-30m-full` 4 260, `rs-imom-30m-strong` 2 315).

| hypotéza | trh, variant | udalosti pred → po | príčina |
|---|---|---|---|
| `rs-prefomc-long` | ES | 84 → 85 | A2: pribudne signál 17. 3. 2020 17:30 UTC |
| `rs-prefomc-long` | MNQ, MYM | 26 → 27 | A2: ten istý signál |
| `rs-gapfade-es` | ES k 2, k 3 | 1 412 → 1 392, 931 → 915 | A4: rolovanie v predošlom dni |
| `rs-imom-30m`, `rs-imom-30m-full` | ES, MNQ, MYM | 2 605 → 2 563, 838 → 824, 817 → 803 | A4 |
| `rs-imom-30m-strong` | ES k 3, k 6 | 1 066 → 1 048, 312 → 306 | A4 |
| `rs-imom-30m-strong` | MNQ k 3, k 6 | 373 → 364, 118 → 115 | A4 |
| `rs-imom-30m-strong` | MYM k 3, k 6 | 353 → 345, 93 → 90 | A4 |

- A4 iba vylučuje udalosti; žiadna nepribudne. Vylúčené sú udalosti v deň po dni rolovania.
- `rs-imom-30m` má v registri 1 365 udalostí, teda starší beh pred opravou histórie v minútach; dnešný kód dá 4 260 ako `-full`.
- `config_sha` žiadnej hypotézy sa nemení (`test_existing_hypotheses_keep_config_sha` prejde).
- Ostatné hypotézy v registri premenné z A2 ani A4 nepoužívajú.
- Návrh: zopakovať `rs-prefomc-long` ako `rs-prefomc-long-r2`. 17. 3. 2020 bol deň veľkej volatility, takže jedna udalosť môže posunúť priemer.

## Návrh zmeny smernice (A3, rozhodnutie používateľa)

- §19.4, riadok „plató“: doplniť „Hypotéza s jedným variantom plató nemá; RESEARCH_CANDIDATE ho nepotrebuje.“
- Alternatíva: žiadať pre RESEARCH_CANDIDATE mriežku s najmenej dvoma susedmi primárneho parametra. Táto voľba zmení stav hypotéz bez mriežky na INCONCLUSIVE.
- §19.4, riadok „kontrolné vzorky“: doplniť „`unconditional` povinný“, lebo kód ho od tejto opravy žiada.

## Veľkosť testu na nule (A7)

- 1m náhodná prechádzka, 40 zhlukov po 10 udalostiach, horizont 10, 200 iterácií, jednostranne pri 0,05.
- 300 opakovaní so zhlukmi: `random` 0,073, `hour_matched` 0,073, `vol_matched` 0,070, `regime_matched` 0,070, `circular_shift` 0,080.
- 300 opakovaní bez zhlukov: všetky vzorky 0,023 až 0,037.
- Test má 120 opakovaní a prah 0,12 ako test `random`.

## Poznámky

- Pri overení dátumu ticku BTC som prečítal celý súbor `BTC_USDT_USDT-1m-futures.2022.feather` vrátane riadkov po konci L (1. 10. 2022). Spočítal som len mriežku ticku, bez výnosov a bez výsledkov.
- Oprava A7 v `path_prices` mení výsledok len pri `roll: adjust` a TF nezarovnanom na 00:00 UTC. Hypotézy s `adjust` v registri majú 15m, ktorý je zarovnaný.

## Kontrola

- `pytest -q -p no:cacheprovider tester/tests -k "research or calendar or fill_v2 or spread"`: 273 passed, 54 skipped (testy so skladom sviečok `data/tester` vo worktree chýbajú).
- `ruff check .`: bez chýb.
