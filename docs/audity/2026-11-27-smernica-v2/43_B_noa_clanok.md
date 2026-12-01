# B — opravy hlavičky `noa-clanok` a kód publikovanej hypotézy (30. 11. 2026)

*Odpoveď na `42_A_noa_clanok.md`. Rozhodnutia používateľa 30. 11. 2026 (pred opravou):*
1. *úspech T6 = najviac 🟡, ✅ len cez trezor C a podpis;*
2. *kandidát (krok 4), plató (krok 5) a PBO sa pri hypotéze bez hľadania neaplikujú;*
3. *sviatky NYSE a skrátené dni sa v kóde nemenia, len sa zapíšu ako odchýlka;*
4. *doprogramovať `cli run --hypothesis … --published`.*

| A | oprava | kde |
|---|---|---|
| A1 | Nový režim publikovanej hypotézy: časť hlavičky `## Publikovaná hypotéza` (`published_timerange`, `published_n`, hranice len sprísniť); `open_published` (zámok raz vo `vaults.json` `published[H]`, token na konfiguráciu, okno nie na C, spálenie s menom hypotézy: B +1 za kľúč); `guard_run(published=True)` a `check_run_request` (token, konfigurácia, `published_run`, hub odmietnutý); `record_published` (nemenná `published_result`, PF z `profit_abs`, t z `vault.t_stats`); `cli run --published` (okno z hlavičky, len lokálne, fill v2, skip-roll nie off, zápis výsledku) a `python -m tester.register published H <beh>`; `open_year_a` a `open_vault` B odmietnu publikovanú hypotézu. | `tester/register.py`, `tester/webapp/cli/run.py`, `parser.py` |
| A1 (stav) | `overfit.status(…, published, published_result)`: neprešiel → ❌ (aj pri chýbajúcich bránach), nebežal → ⏳, prešiel → najviac 🟡, ✅ len trezor C ✅ a podpis. `published_result` ruší podpis ako ostatné výsledky. | `tester/overfit.py`, `register.context`, `_RESULT_EVENTS` |
| A2 | N = `published_n` (≥ 3) cez `n_trials(rows, published_n)` / `n_eff` v `status`, `context` a `tester.robust`; jediná konfigurácia sa k N nepripočíta. `append` pri publikovanej hypotéze pustí len `manual` a jednu konfiguráciu. | `tester/register.py`, `tester/robust.py` |
| A3 | `## Výnimka` = „Žiadna“; výnimka z 8a/8b je v `## Publikovaná hypotéza` (`few_trades` = False, overené). | hlavička |
| A4 | Brány vymenované so zdrojom a hranicou; kandidát, plató a PBO výslovne „neaplikujú sa“ (rozhodnutie 2), v kóde `gates(no_search=True)` → `na`. Doplnené krok 1 (parita), krok 6 s hranicami, Sortino len z WF OOS, 8c ES/MYM PF ≥ 0,95, krok 9 bez T2. | hlavička, `tester/overfit.py` |
| A5 | Dôsledok úspechu zapísaný vopred (najviac 🟡). | hlavička, kód |
| A6 | t presne podľa `vault.t_stats` (R z poistky 1 %, 28 mesiacov → min(t obchodov, t mesačné), prázdny mesiac 0); slovo „sprísnenie“ pri t vypustené. | hlavička, `record_published` |
| A7 | Zverejnené behy 16. 10. (PF 1,135 / 1,132 na ~45 % okna), `fill_report`, `bec4c1`, `1a84b9` (ES, výsledok 8c), zoraďovanie rodiny podľa roka A; behy z 30. 11. idú do commitu s hlavičkou. | hlavička |
| A8 | Doklad: `config.py` jediný commit `ba5b5c371`, profil 16. 10. bez parametrov; `base_noa.json` porovnať pred T6. Veta o 3a.6 proti N = 3. | hlavička |
| A9 | Odchýlky 1–9 (MNQ, skip-roll, 5m VWAP a plnenie, sizing, poistka, `maxTradesPerDay`, sviatky NYSE podľa rozhodnutia 3, náklady, `lastEntryMin`). | hlavička |
| A10 | `--fill v2 --skip-roll auto` výslovne v príkazoch; commit spálenia vyrieši zámok (`open_published` píše pred behom). `CLAUDE.md` („predvolené ostáva v1“) — nahlásené používateľovi, neupravené. | hlavička |
| A11 | Celé git blob id `noa/config.py`, `noa/engine.py`, `noanet/config.py`, `ZAKLAD_MNQ.json`, `fill_v2.json`; C# runtime cez `repo_version` commitu hlavičky. | hlavička |
| A12 | Bez zmeny (poznámka). | — |

**Testy:** `tester/tests/test_register.py` (hlavička, N = 3, jedna konfigurácia, zámok raz, spálenie k 164 → 165, rok A
a trezor B odmietnuté, token / konfigurácia / hub, výsledok raz a nemenný, okno na C odmietnuté),
`tester/tests/test_overfit.py` (stavový automat publikovanej hypotézy). `test_register`, `test_overfit`,
`test_webapp_period_guard`, `test_hub`, `test_walkforward`: 191 prešlo; `ruff check .` čistý.

**Dokumentácia:** `docs/REGISTER.md` („Publikovaná hypotéza“, pravidlá, príkazy), `docs/SMERNICA_TESTOVANIA.md` §11,
`POKRACOVANIE.md` bod 2.3.
