# B3 — opravy po kontrole C2 `noa-clanok` (1. 12. 2026)

*Odpoveď na `46_C_noa_clanok.md`.*

| D | oprava | kde |
|---|---|---|
| D1 (blokovala) | Krok 7 a 9: `tester.robust --profile noanet/ZAKLAD_MNQ --pair MNQ/USD --timeframe 5m` (holé `ZAKLAD_MNQ` by našlo profil IBS). Overené: `config_of` je zhodný s krokom 3. | hlavička, Postup 4 |
| D3 | `check_run_request` pustí beh publikovaného testu len so zámkom v HEAD na **každej** ceste (CLI, webapp API, `BacktestRunner.submit`); `lock_committed` sa dá podvrhnúť len v testoch. | `tester/register.py` |
| D4 | Pevný WF len s fill v2 a skip-roll nie off a s profilom a TF, ktoré dávajú **jedinú konfiguráciu z registra** (inak odmietne pred zámkom WF); `wf_result` nesie `config_id` a stav publikovanej hypotézy berie len WF tejto konfigurácie. | `tester/walkforward.py`, `register.context` |
| D5 | „Raz“ naprieč hypotézami počíta kópie rodiny ako jeden kľúč (`_family`: `noanet` ↔ predloha `noa`). | `open_published` |
| D6 | Spadnuté okno pevného WF = chyba, nie PnL 0. | `fixed_folds` |
| D7 | ~42 % okna T6; `--out tester/sweeps/wf_noa_clanok.json`; príklad v `docs/REGISTER.md` s `--fill v2 --skip-roll auto` a dvoma krokmi; `POKRACOVANIE.md` po 47_B. | hlavička, dokumentácia |
| D2 | Neopravené: vrátenie `vaults.json` a `.jsonl` na HEAD po behu je tá istá slabina ako pri trezore B (rieši ju postup — commit hneď po behu). Návrh na neskôr: pri otvorení zámku vyžadovať push a pri behu overiť zámok aj proti `origin`. | — |
| D8 | Neopravené (pohodlie): ručný beh inej konfigurácie na L sa odmietne až pri zápise do registra, nie pred behom. | — |

**Testy:** D3 (bez commitu zámku beh odmietnutý), D5 (pozretie kľúčom `noa` blokuje T6 `noanet`), D6 (spadnuté okno).
`test_register`, `test_overfit`, `test_walkforward`, `test_webapp_period_guard`, `test_hub`, `test_webapp`: 277 prešlo;
`ruff check .` čistý.
