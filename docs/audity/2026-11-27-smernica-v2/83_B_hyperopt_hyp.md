# 83_B — `cli hyperopt --hypothesis` (B, 5. 12. 2026)
1. Pred štartom (lokálne aj --remote) `register.check_hyperopt`: commitnutá hlavička, trh páru v „## Trhy“, `--profile` = súbor z „## Východisko“ (bez --set), TF a `--param` len z „## Mriežka“ (rozsah, krok, jednotka), ≤ 5 voľných polí (aj s doterajšími pokusmi), `--epochs` + susedia `--select plateau` (5 × 2 × počet knobov) ≤ 300 − konfigurácie registra; `--windows ref` povinné; `--seeds`, `--continue`, WF, `--suggested`, `--fill v1` odmietnuté.
2. Väzby: `--tie CIEL=ZDROJ` (cieľ = zdroj v `hyperopt.overrides`, platí aj pre víťaza a overenie) a `--rr TP/SL` (config mimo 0,5–2,0 = ValueError, epocha `skipped`, nespustí sa, do registra nejde); väzbu z hlavičky („= `x`“ / „spolu so `x`“) a „Väzba RR“ CLI vyžaduje.
3. Po dobehnutí `register.record_hyperopt`: epochy (zdroj hyperopt) + susedia plató (`neighbours.json`, zdroj plateau), params normalizované cez config, timerange L, mesačný PnL, fill/skip_roll; idempotentne podľa (run, epoch, zdroj). Zapisuje len zadávateľ (CLI), agent nie.
4. Mesačné výsledky: `_Evaluator` drží mesačný PnL (config × okno), `Epoch.monthly` (súčet okien L) ide do `epochs.json`.
5. Hub `_period_check`: hyperopt s hypotézou len s presne oknami L po rokoch, bez WF, ≤ 300 epoch.
6. BLOKÉR odstránený: structure/vwapop/fvgpolarity/vwapdrift NEMAJÚ C# jadro — natívny hyperopt ich odmietal. Pridaný `PythonRunner` (Python `emulate` v procesoch, fill v2, skip-roll auto; test = zhoda s `emulate`); `make_runner` volí C#/Python, WF ostáva len C#. Pomalšie.
7. POZOR pre C: ZAKLAD_MNQ vwapdrift dal na Python emulátore 0 obchodov v 2021 aj 1. pol. 2020 (krok 3 asi ❌ alebo chyba stratégie/dát) — over pred hyperoptom.
8. TF je voľné pole, hyperopt beží na jednom TF → jeden beh na TF; epochy zvolené tak, aby hyperopt + vnútorné plató ≤ ~270 a ostalo na ZAKLAD a krok 5.
9. Testy: `tester/tests/test_hyperopt_hypothesis.py` (13), dotknuté hyperopt/register/hub testy 567 zelené; ruff čistý.

## Príkazy (Mac mini, z koreňa, po commite; spolu 11 jobov na hube)
```
PY=.venv/bin/python
for i_tf in "0 3m" "1 5m" "2 15m"; do set -- $i_tf
$PY -m tester.webapp.cli hyperopt --hypothesis es-structure --strategy structure --profile tradebot/strategies/structure/configs/ZAKLAD_ES.json --pair ES/USD --timeframe $2 --timerange 20150101-20250904 --windows ref --select plateau --epochs 60 --param swingLeft=3:8:1 --param minSwingSize=0:1:0.25 --param rrRatio=1:2:0.25 --tie swingRight=swingLeft --remote --plan-total 11 --plan-done $1 --note "es-structure hyperopt $2 (krok 4)"; done
for i_tf in "3 3m" "4 5m" "5 15m"; do set -- $i_tf
$PY -m tester.webapp.cli hyperopt --hypothesis es-vwapop --strategy vwapop --profile tradebot/strategies/vwapop/configs/ZAKLAD_ES.json --pair ES/USD --timeframe $2 --timerange 20150101-20250904 --windows ref --select plateau --epochs 50 --param driftAtr=0:0.3:0.05 --param tolAtr=0.05:0.3:0.05 --param slAtr=0.3:1:0.1 --param rr=0.5:2:0.25 --remote --plan-total 11 --plan-done $1 --note "es-vwapop hyperopt $2 (krok 4)"; done
for i_tf in "6 5m" "7 15m" "8 30m"; do set -- $i_tf
$PY -m tester.webapp.cli hyperopt --hypothesis mnq-fvgpolarity --strategy fvgpolarity --profile tradebot/strategies/fvgpolarity/configs/ZAKLAD_MNQ.json --pair MNQ/USD --timeframe $2 --timerange 20190505-20221001 --windows ref --select plateau --epochs 50 --param slPoints=10:40:5 --param fvgMinSize=0:10:2.5 --param fvgMaxSize=0,30,60,100 --param tpLevel=near,far --remote --plan-total 11 --plan-done $1 --note "mnq-fvgpolarity hyperopt $2 (krok 4)"; done
for i_tf in "9 3m" "10 5m"; do set -- $i_tf
$PY -m tester.webapp.cli hyperopt --hypothesis mnq-vwapdrift --strategy vwapdrift --profile tradebot/strategies/vwapdrift/configs/ZAKLAD_MNQ.json --pair MNQ/USD --timeframe $2 --timerange 20190505-20221001 --windows ref --select plateau --epochs 90 --param slPointsLong=60:100:10 --param tpPointsLong=40:80:10 --param tpPointsShort=40:80:10 --tie slPointsShort=slPointsLong --rr tpPointsLong/slPointsLong --rr tpPointsShort/slPointsShort --remote --plan-total 11 --plan-done $1 --note "mnq-vwapdrift hyperopt $2 (krok 4)"; done
```
Súbory: tester/webapp/cli/{hyperopt,parser}.py, tester/register.py, tester/hyperopt.py, tester/native_hyperopt.py, tester/webapp/hyperopt_job.py, tester/hub/server.py, tester/tests/test_hyperopt_hypothesis.py, docs/REGISTER.md.
