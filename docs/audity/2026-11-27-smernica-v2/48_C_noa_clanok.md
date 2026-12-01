# 48_C — kontrola C (kolo 3) opráv B3 `noa-clanok`

*Kontrolór C, 1. 12. 2026. Predmet: opravy z `47_B_noa_clanok.md` k nálezom D1–D8 z `46_C_noa_clanok.md`. Kontroloval
som necommitnutý diff a hlavičku `tester/register/noa-clanok.md`. Nič som neopravoval ani necommitoval. Sondy bežali
skriptami v scratchpade a do registra nič nezapísali: `lock_wf` aj `attempts` boli podvrhnuté a WF bežal s
`--dry-run`. `git status` je pred sondami aj po nich rovnaký.*

## D1–D8

| D | stav | overenie |
|---|---|---|
| D1 (blokovala) | **vyriešená** | Hlavička, Postup 4: `tester.robust --profile noanet/ZAKLAD_MNQ --pair MNQ/USD --timeframe 5m`. `robust` načíta profil cez `load_profile(p, engine=MULTICHARTS)` a kľúč cez `spec_for_config`. Sonda: kľúč `noanet`, `config_of` = `b6e65025559477be`. Beh kroku 3 (`bec4c1`, `attempt_of_run` → `_sole_config`) dá ten istý odtlačok. Holé `ZAKLAD_MNQ` by stále dalo `ibs`, ale v hlavičke už nie je. |
| D2 | otvorená, dohodnutá | Neopravené zámerne, rieši to postup (commit hneď po behu). Neblokuje. |
| D3 | **vyriešená** | `check_run_request` pri `published` volá `published_lock_committed` (alebo `lock_committed` z testu) pred `consume`. Na tom stojí každá cesta behu. Webapp API (`api/runs.py:27`, bez `consume`) teraz odmietne už pri zadaní, `runner.period_guard` (`runner.py:168`, `consume=True`) pri zaradení. Hub odmietne `published` ešte skôr (`local_peeks=False`). Nikto z nich `lock_committed` neposiela, takže sa použije skutočná kontrola proti HEAD. Test `test_register.py:500`. |
| D4 | **vyriešená** | `wf_config` sa číta len vo výraze `wf_config if fixed else None`, takže bežný WF s `--param` na NameError nespadne. Pokrýva to `test_wf_zapise_wf_result_s_fill_v2_a_out`. Kontrola `config_of(a.strategy, market, tf, pcfg)` dá `b6e65025559477be`, rovnako ako `_sole_config` kroku 3. `market` je `MNQ` a `market_of("MNQ/USD")` dá tiež `MNQ`. Parametre bez enginu a s `MULTICHARTS` (`fixed_folds`) sú zhodné. Sonda s `--dry-run`: `5m` aj bez `--timeframe` → 0. `3m`, `--fill v1`, `--skip-roll off` aj chýbajúci `--profile` → 2, vždy pred `lock_wf`. `--fill` vynechaný znamená `"default"`, a to je v2. `context` pri publikovanej hypotéze filtruje `wf_result` podľa `config_id`. |
| D5 | **vyriešená** | `_family`: `noanet` → {noa, noanet}, `noaneteod` → {noa, noaneteod}, `noa` → {noa}. `noa` nemá `base_key` ani `logic_of`, takže rodina sa nerozlieva na iné stratégie. Pozretia sa filtrujú podľa trhu. Test „pozrel“ s kľúčom `noa` prejde. |
| D6 | **vyriešená** | `fixed_folds` pri `"error"` v ktoromkoľvek okne vyhodí `RuntimeError` pred foldmi aj pred `wf_result`. Test `test_pevny_walk_forward_spadnute_okno_nie_je_nula`. |
| D7 | **vyriešená** | ~42 %; `--out tester/sweeps/wf_noa_clanok.json` (dátový adresár podľa `DIRECTORIES.md`); `REGISTER.md` má v príklade `--fill v2 --skip-roll auto` a dva kroky; `POKRACOVANIE.md` siaha po `47_B`. |
| D8 | otvorená, dohodnutá | Ide len o pohodlie. Neblokuje. |

## Nové nálezy

| E | BLOKUJE | popis | návrh |
|---|---|---|---|
| E1 | nie | Kontrolu konfigurácie v `walkforward.main` (D4) ani filter `wf_result` podľa `config_id` v `context` nepokrýva žiadny unit test. Overil som ich len sondou. | Doplniť test: `main --dry-run` s iným TF vráti 2 a `wf_result` inej konfigurácie sa do stavu nezapočíta. Stačí pred krokom 6. |
| E2 | nie | `config_of` viaže trh, nie zdroj dát. Na `MNQ` sa mapujú `mnq`, `mnq_databento` aj `nas100_dukascopy`, takže pevný WF s `--instrument nas100_dukascopy` by kontrolou D4 prešiel. Hlavička menuje `mnq_databento`. | Pri publikovanej hypotéze porovnať nástroj WF s nástrojom behu kroku 3, alebo nástroj zapísať do zámku WF. Nie je to podmienkou commitu. |
| E3 | nie | Vo `fixed_folds` je vetva `if "error" not in r` po D6 mŕtva. | Kozmetika. |

## Testy a lint

- `pytest -q test_register test_overfit test_walkforward test_webapp_period_guard test_hub test_webapp`: **277 passed**,
  2 varovania (deprecation starlette/anyio).
- `ruff check .`: **All checks passed**.
- `header_problems` je `[]`. `header_published` = {20240601-20260904, n 3, pf_min 1,10, t_min 2,0, trades_min 200}.

## Verdikt

**Áno, pripravené na schválenie a commit.** D1 je opravená, D3–D7 sú správne a cesty webapp a hubu nerozbili. D2 a D8
ostávajú otvorené podľa dohody. E1–E3 neblokujú. Test E1 odporúčam doplniť pred krokom 6.
