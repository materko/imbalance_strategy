# 84_C — kontrola `cli hyperopt --hypothesis` (C, 5. 12. 2026)

**Verdikt: commit ÁNO** (bez `tester/audit.json` — nesúvisí, iná zmena z 26. 11.).

## Vlastné dôkazy
- ruff čistý; pytest 282 passed (test_hyperopt_hypothesis + hyperopt*/native_hyperopt/native_modes/register/hub*).
- Suchý beh 4 príkazov B (hyperopt zastavený hneď za bránou): všetky prejdú; rozpočet 300, jeden beh ≤ 90
  (structure, vwapop, fvgpolarity) / 120 (vwapdrift) vrátane susedov → spolu 270 / 270 / 270 / 240 ≤ 300; voľné polia 5
  (4 + TF). Zlé zadania odmietnuté: `--windows 20250904-20260904` (rok A), 290 epoch + 30 susedov, driftAtr mimo mriežky.
- `--windows ref` = `ho.windows_for` = presne `rg.l_windows` (ES, MNQ, MGC, BTC overené). Hub `_period_check`:
  L → OK; L+A → 422 (`search_problem`); L bez roka, prázdne okná, WF, 400 epoch → 422.
- Fill: es/mnq/mgc/mym/6e databento → v2; PythonRunner berie `fill_resolve` (default v2) a `skip_roll` auto.

## Body 1–4
1. Okná: len L po rokoch, lokálne (`_check_hypothesis` + `search_problem`) aj hub. Trezor/rok A/C nedosiahnuteľné. ✔
2. Register: epochy `hyperopt`, susedia `plateau` (n1…), `skipped` (RR/odmietnutý config) nejdú; idempotentné (run, epoch,
   zdroj); rozpočet počíta odlišné configy (`_configs`), takže opakovaná TPE epocha / sused rovný epoche rozpočet
   nenafúkne. Parametre/rozsahy/krok/jednotka len z „## Mriežka“, väzby z hlavičky vynútené. ✔
   Výhrady (neblokujú): (a) rozpočet sa nerezervuje pri zadaní — **paralelné** zadania by ho obišli; for-cyklus B je
   sekvenčný (CLI čaká na koniec a zapíše), tak spúšťať len tak; (b) zápis robí len čakajúce CLI — keď sa preruší,
   pokusy sa do registra nedostanú (dopísať ručne cez `record_hyperopt` z behu v histórii, kým nepôjde ďalší beh).
3. PythonRunner = `emulate` + `rows_from_trades`, fill v2, skip-roll auto; `make_runner` volí C# ak je jadro, WF ostáva
   NativeRunner. C# cesta nezmenená (`run_summary` = `summary_of`); jediná regresia: každý beh teraz počíta aj mesačný
   PnL (`rows_from_trades`) — mierne pomalšie bežné natívne hyperopty, výsledky rovnaké. ✔
4. Hub: `server.py` nie je plugin → na hube `git pull` + **reštart `tester.hub serve`**; agenti, ktorí budú počítať,
   `git pull` + reštart agenta (`native_hyperopt`, `hyperopt`, `hyperopt_job` nie sú pluginy). Starý agent: stratégie bez
   C# jadra (všetky 4) spadnú hneď (bezpečné), väzby by ignoroval — preto pred štartom overiť pull na všetkých agentoch.
   Mimo L to nič nepovolí (brána hubu je len prísnejšia). ✔

## Bod 5 — mnq-vwapdrift
MNQ 1m dáta 2019Q2–2022Q4 sú úplné (~85–90 tis. barov/štvrťrok) → 0 obchodov v 2021 a 1. pol. 2020 nie je dierou dát,
ale logikou/defaultmi stratégie (napr. podmienka driftu/VWAP, `closeAtSessionEnd`). **Nepúšťať hyperopt, najprv preveriť**:
jeden `cli run` ZAKLAD_MNQ na okne 20200505-20210505 a 20210505-20220505 (fill v2, `--note`), skontrolovať, prečo nevzniká
signál (a kresby proti sviečkam). Kým to nie je vysvetlené, 240 pokusov by sa minulo na stratégiu, ktorú krok 3 (≥ 75
obch/rok) zhodí, a spálilo by rozpočet hypotézy.

## Poradie spustenia (Mac mini, po commite, hub reštartovaný, agenti pullnutí)
Sekvenčne, nie paralelne (rozpočet sa nerezervuje):
1. es-structure 3m, 5m, 15m (plan-done 0–2)
2. es-vwapop 3m, 5m, 15m (3–5)
3. mnq-fvgpolarity 5m, 15m, 30m (6–8)
4. mnq-vwapdrift 3m, 5m (9–10) — **až po vysvetlení 0 obchodov** (inak vynechať a `--plan-total 9`).
