# 36_B2 — Inžinier B: opravy námietok A k fill v2 a skip-roll (33_A, 34_A, 32_A A7)

Dátum 29. 11. 2026. Nič som necommitoval, nič som nesťahoval a hub som nepoužil. Rozhodnutia používateľa, ktoré som
zapracoval:

- **A2 (33)**: limitka za trhom sa vyplní ako market so sklzom, rovnako ako živý EA.
- **fill v2 predvolený pre všetky behy** (29. 11.). v1 sa použije len výslovne.

Overenie:

- `ruff check .` prešiel.
- `python -m tradebot.adapters.csharp.build --force` prešiel.
- pythonnet je v `.venv`, takže testy parity už bežia (predtým sa preskakovali).
- `tester/tests/test_fill_v2.py`: 71 testov prešlo. Z toho 48 je parita v2 Python = C#, 2 sú parita skip-roll a 21 sú
  jednotkové a emulátorové testy.
- `test_csharp_backtest`, golden testy `test_golden_tv_binance` a `test_golden_tv_draw`, `test_webapp_multicharts`,
  `test_native_*`, `test_robust`, `test_mt5_static_host`, `test_lookahead`, `tradebot/tests` (emulátor, multicharts,
  registry, warmup, param_parity, entry_fills): prešli okrem dvoch testov, ktoré padajú na kontrole okien L v
  registri (pozri „Čo nešlo“). Výsledok celého `pytest` je na konci.

## 33_A (commit 3ac615dbe, fill v2)

| ID | čo a kde | ako overené |
|---|---|---|
| A1 | Limitka sa posudzuje „za trhom“ len pri **prvom odoslaní** `order_id`. Emulátor drží množinu `sent`, takže prvé odoslanie je prvá minúta prvého baru, v ktorom broker order dostal (`emulator.py`, `McEmulator.cs`). Ležiaca limitka, ktorú preskočí otvorenie baru, sa plní normálne na úrovni. Počty sú unikátne `order_id` (`rejected`, `limit_as_market`). Zamietnutý order runner zruší (`MCRunner.reject` / `McRunner.Reject`, množina `dead`). Ďalší ENTRY s tým istým id sa ignoruje, kým ho engine nezruší (CANCEL). | Testy `test_emulator_lezica_limitka_s_gapom_sa_plni_na_urovni`, `test_emulator_cfd_limitka_za_trhom_pri_prvom_odoslani_je_market`, `test_runner_zamietnuty_order_…`, `test_emulator_rolovanie_zamietne_vstup…`. Parita počtov Python = C# je v každom prípade v2. |
| A2 | Podľa rozhodnutia používateľa: CFD limitka za trhom pri prvom odoslaní (long P ≥ O+S, short P ≤ O) sa vyplní ako market. Nákup je `O+S+slip_mkt(+extra okna)`, predaj `O−slip_mkt`, náklad taker. `REJECT` z fill v2 zmizol. Upravené sú `fill.py` (`entry(..., first_send)`, `limit_crossed`) a `FillV2.cs` (`Entry(..., firstSend, …)`, `LimitCrossed`). Futures limitka sa na market nemení: plní sa na P bez zlepšenia, keďže EA rieši CFD. Opravené sú SMERNICA §3 aj ZADANIE U4b. | `test_cfd_vzorce_kazdy_riadok`, `test_cfd_doplnene_riadky`, parita. |
| A3 | `--fill` a `--skip-roll` pribudli v `native_hyperopt`, `walkforward` (aj do registra pokusov `rg.append` a do výstupného JSON), `hyperopt_job` (zo settings behu), `/api/native/backtests` (polia `fill`, `skip_roll`, odpoveď vracia efektívny `fill`) a `robust` (`--fill`, `--skip-roll`, `_robust.fill`). Checkup, matrix a trezor (`cli run --vault`) idú cez `_prepare`, kde je v2 predvolený a efektívny režim sa zapisuje do `settings.fill`. `NativeRunner(fill="default")` = v2 a `fill=None` = v1 výslovne. Plató ide z epoch hyperoptu, takže ide tiež na v2. `vault.py` a `plateau.py` som nemenil (nie sú moje); volajú cez tieto vstupy. | Testy native a webapp. Výpis „plnenie fill v2, skip-roll auto (N okien)“. |
| A4 | Parita v2 zahŕňa **všetky C# stratégie** (42 kľúčov `[TradeBotEngine]`, každý na svojom trhu, okno s rolovaním) a k tomu CFD US100 (orbnet, ibsentrynet), US500 (nyvaesnet), XAU (spravynet), US30 (noanet) a EURUSD (sdeurnet, spravyeurnet). Test kontroluje `assert py`, obchody, `fee_open/close`, `extra_cost`, `rejected`, `limit_as_market`, `roll_windows` a `ambiguous`. `run_python` vracia `meta` a `extra_cost`. Obe strany používajú tie isté okná rolovania (`_blocked`). | 48/48 prípadov parity prešlo, 0 nezhôd. |
| A5 | Doplnil som chýbajúce riadky: gap pri short limite futures, gap cez TP (plní sa TP), záporný okraj short TP, okraj short limitu CFD, gap long SL CFD, short stop vstup CFD (okraj aj gap) a okraj „za trhom“ (P == O+S, P == O). Pribudli emulátorové testy: SL+TP v jednej minúte, stop vstup a SL v tej istej minúte, session_end okno, swap cez emulátor, zamietnutie pri rolovaní a ležiaca limitka. | `test_fill_v2.py` |
| A6 | `coverage_warning` číta `coverage` z `calendar_us.json`. Keď beh CFD siaha mimo pokrytia, emulátor aj natívny beh vypíšu varovanie (pred 2021-01-01 alebo po 2026-12-31). Udalosť bez `time_et` sa už potichu neposunie na 08:30, ale vynechá sa. **Kalendár 2010–2020 som nedoplnil**: v repe nie je zdroj FOMC/CPI/NFP pred 2021 (ani `spravy/calendar.json`, ten má tiež až od 2021; ECB je od 2016) a sťahovať nesmiem. | `test_kalendar_sprav_pokrytie_varuje` |
| A7 | `fill_report`: metrika je teraz „TP, ktoré v1 vyplnil a v2 nie“ (prechod o tick, pri CFD o `pass_sell` alebo spread podľa okna) namiesto presnej rovnosti. Report má rozpad **v1 → v1 + náklad → v2** a stĺpce „odmietnuté“ (unikátne) a „limit → market“. Pri tom som našiel ďalšiu chybu: v reporte bol čas v ms zle pri CFD feather (ns), takže CFD TP sa nedali spárovať. Tu je teda druhý dôvod „0/298“. Opravené. **Report som regeneroval** (44 s lokálne): `docs/merania/2026-11-29-fill-v2.md`. Starý `2026-11-28-fill-v2.md` som nechal, závery sú prázdne. | Pozri tabuľku nižšie. |
| A8 | SMERNICA §3 riadky 199 a 238 sú aktualizované: v2 je predvolený, stav kódu, BTCUSD vylúčené. | — |
| A9 | `summarize` zapisuje `rejected_orders`, `limit_as_market` a `roll_windows`. `run_multicharts` a `native.run_record` pridávajú do súhrnu aj `fill` a `skip_roll`, takže sú v `run.json`. C# JSON vracia `limit_as_market` a `roll_windows` a `emulation_of` ich prenáša. | Parita `meta` = C#. |
| A10 | Výstup v čase (session_end, force_exit) berie okno CFD podľa **poslednej minúty baru** (`bar.time + step − 1 min`). Bar 15:57–16:00 NY je tak hlavná seansa (S), nie S×2. Platí v Pythone aj v C#. | `test_emulator_session_end_okno_podla_poslednej_minuty_baru` |
| A11 | v2: stop vstup vyplnený uprostred minúty, ktorej low/high je za SL, sa zavrie SL v tej istej minúte a minúta sa započíta medzi nerozhodnuteľné (konzervatívne). TP v tej minúte sa nepočíta. v1 je nezmenený, kvôli golden testom. | `test_emulator_stop_vstup_uprostred_minuty…`, parita |
| A12 | Swap: rollover 17:00 New York (DST, `ZoneInfo` / `TimeZoneInfo`), po–pi, v stredu ×3, platí `open < rollover ≤ close`. Python `FillModel.nights` aj C# `FillV2.Nights`. | `test_swap_noci_a_tabulka` (DST júl/január, víkend, streda), `test_emulator_swap_cfd`, parita `extra_cost` |
| A13 | BTCUSD CFD (`btc_dukascopy`) je v `fill_v2.json` **výslovne vylúčený** (`excluded`, s dôvodom: zmluva brokera v repe nie je, export je len bid). Výslovné v2 končí chybou, predvolený beh spadne na v1 s varovaním. Odhad som nevymýšľal. | `test_swap_noci_a_tabulka` |
| A14 | Zjednotené cez `_fees()` v Pythone (aj `rows_from_trades`) a `NetPnl` v C#: `fc = NaN → fo`, `ExtraCost` sa odpočíta vždy, zbytočný výraz zmizol. Pri v1 je výsledok rovnaký (golden testy prešli). | parita, golden |

**Predvolený fill v2** (doplnenie používateľa):

- `tradebot.core.fill.DEFAULT_MODE = "v2"` a `fill.resolve(mode, nástroj)` (efektívny režim).
- `cli run` / `checkup` / `matrix` (`--fill` default None → v2) a webapp `/api/settings` vždy zapíšu `settings.fill` = efektívny
  režim (len engine MultiCharts; pri Freqtrade sa nič nemení).
- Čítanie: `results.run_multicharts` a `native.run_record` pri chýbajúcom kľúči použijú v2.
- `NativeRunner` (natívne dávky, hyperopt, WF): predvolený v2. `robust`: predvolený v2.
- Hub nesie `settings`, takže agent počíta to isté.
- Nízkoúrovňové `emulate(fill=None)` ostáva v1, lebo na ňom stoja golden testy a jednotkové testy na syntetických
  nástrojoch. Volajú ho len vstupy vyššie, ktoré v2 dosadia.
- `lookahead` a `livesim` volajú `emulate` priamo, takže na v1 (fill tam nie je podstatný; skip-roll už áno, viď 34 A2).
- Testy parity v1 si v1 nastavujú samy: `test_native_hyperopt`, `test_native_modes` (`fill=None`, API `"fill": "v1"`).
- CLAUDE.md už vetu má (B3), preto som ho nemenil.

### Report v1 → v1+náklad → v2 (L trhu, natívny C#, skip-roll auto)

| stratégia | nástroj | PF v1 / v1+náklad / v2 | TP v1 nevyplnené v2 | odmietnuté | limit → market |
|---|---|---|---|---|---|
| ibsentrynet | MNQ | 0,97 / 0,89 / 0,82 | 8 % (44/524) | 0 | 0 |
| ibsentrynet | US100 | 1,08 / 0,91 / 0,77 | 35 % (104/298) | 0 | 12 |
| vwaporbnet | MNQ | 0,84 / 0,78 / 0,71 | 0 % (0/5) | 0 | 0 |
| noanet | MNQ | 1,30 / 1,25 / 1,20 | — | 76 (rolovanie) | 0 |
| nyvaesnet | US500 | 1,02 / 0,64 / 0,49 | 31 % (429/1378) | 0 | 0 |
| spravynet | XAU | 2,53 / 2,07 / 1,12 | 20 % (1/5) | 0 | 0 |

Pri US500 zje väčšinu edge už samotný náklad (1,02 → 0,64). Plnenie ho potom stiahne ešte o 0,15. Pri XAU je to naopak:
väčšia časť straty ide na plnenie (2,07 → 1,12). Obchodov je však len 33.

## 34_A (commit bf6c88651, skip-roll)

| ID | čo a kde | ako overené |
|---|---|---|
| A1 | Vstup v okne rolovania broker **zamietne**: runner order zruší, množina `dead` ho nepustí späť a po okne sa nevyplní. Oznámenie enginu je len to, že order nevyplnil; kontrakt `MarketContext` správu REJECTED nemá a meniť ho pre všetky stratégie som nechcel. Python aj C# rovnako. | `test_rolovanie_parita_python_csharp[noanet, tksnet]` na MNQ 2023: parita zapnuté aj vypnuté, nič v okne, **nič na konci okna** a **žiadny obchod navyše** oproti behu bez skip-roll. Syntetický test pre market vstup. |
| A2 | `emulate(skip_roll="auto")`: keď `blocked is None`, okná sa vyhodnotia priamo v emulátore (`rolls.resolve(…, spec.key, inst, cfg)`). `blocked=[]` alebo `skip_roll="off"` ich vypne. Všetky Python cesty (glsearch, gldash, lookahead, livesim, csharp_backtest) tak dávajú to isté ako C#. Počet okien ide do výsledku (`roll_windows`) a do súhrnu, `skip_roll` do súhrnu behu. `csharp_backtest.run_python/run_csharp` používajú tie isté okná na oboch stranách. | parita v1 aj v2 |
| A3 | `prior_session=True` pribudol pri asiasweep (cez polnoc, naked POC dní), ivb (priemer IB za N dní), mag7 (typDays), nocpon (SMA denných zavretí), orb15 (bias PDH/PDL, medián OR za dni), sigma (N dní), silverbullet (úrovne predošlého dňa), svp (POC predošlej seansy), tmr (piatok proti otvoreniu) a varev (VA predošlej seansy). Kópie a `…net` to dedia. Vrstvy podľa configu rieši `reads_prior_session(key, cfg)`: `spikeFilter`, `trendFilter` s `trendTF ≥ 1440`, polia `…TF`/`…Minutes` ≥ 1440 (crt, fibo, jss, nb, percoco, divergence, svp) a informatívne TF ≥ 1 deň. `NativeRunner` to vyhodnotí pre každý config zvlášť (`_inst_for`). Prešiel som všetky rodiny. IBS (`srLookbackDays` sú len kresby), nqprec, dailyopen, sweepengulf, wpr a ďalšie čítajú len predošlú sviečku alebo seansu dnes, takže príznak nemajú. Spolu 64 zo 154 kľúčov. | výpis `reads_prior_session` |
| A8 | `rolls_check`: kontroluje aj počet rollov za celý rok (4, MGC 5–6), hlási rolly bez skoku a pri probléme vracia **kód 1**. Na archíve hlási MGC návrat 1/2011 a rok 2011 s 8 rollmi. `dq_night_rolls.py` už používa `rolls_check.returns`, teda rok z dátumu. **Skoky pre MYM, MGC, 6E a posledný roll MNQ (2026-09-15) som nedoplnil**: `bento_import --rolls-only` potrebuje surový export Databento (obidva kontrakty v minúte rolovania). Ten na stroji nie je (hľadal som v `~`, `~/Downloads`, `data/`) a z front-month archívu sa skok presne vypočítať nedá. | `python -m tester.rolls_check` → kód 1 |
| A9 | Len dokumentácia a návrh v `docs/NINJATRADER.md` („Rolovanie futures: história vynecháva, naživo nie“). Správanie naživo som **nemenil**. | — |
| A10 | Okno je v čase burzy: od 18:00 NY predošlého kalendárneho dňa do 17:00 NY posledného dňa okna. Sviatky burzy (`tester.calendar.us_holidays`, voliteľne) sa za seansu nepočítajú. Okná sa zlučujú (`rolls.merge`, aj v C# `MergeRanges`). Cesta ide cez `paths.rolls_file` (`rolls.py` aj `bento_import --rolls-only`). | `test_rolovanie_okna_bez_vstupov…` (piatok → pondelok 17:00, Deň pamiatky, zlúčenie MGC 1/2011) |

## 32_A A7

`robust.robustness(fill=None → v2, skip_roll)` beží s fill v2. Náklad sa „2×“ na v2 počíta takto:

- futures: dvojnásobok nákladu strany z tabuľky (`cost_ticks`, BTC %);
- CFD: druhý beh so spread × 2 a províziou × 2.

Do `_robust` sa zapisuje `fill` a `skip_roll`. Pribudli prepínače `--fill` a `--skip-roll`. Overené `test_robust`.

## Čo nešlo / otvorené

- **Kalendár správ 2010–2020** (A6): v repe zdroj nie je a sťahovať nesmiem. Je tam len varovanie.
- **Skoky rollov MYM, MGC, 6E a MNQ 2026-09-15** (34 A8): treba surový export Databento a potom
  `./bento-import.sh <export> --rolls-only`.
- **BTCUSD CFD** je z v2 vylúčený, kým nebude zmluva brokera (U3).
- Správu „zamietnuté“ engine osobitne nedostane (kontrakt enginu). Order len zmizne a po CANCEL sa môže znova založiť.
- `test_native_hyperopt::test_webapp_queue_runs_native_hyperopt_into_history` a
  `test_native_modes::test_hyperopt_api_validates_native_only_options` padajú na kontrole okien L v registri (okno 2025
  na MNQ „mimo L“). Ide o súbežnú zmenu `tester/register.py` (nie moja). Testy treba posunúť na okno L.
- `vwaporbnet` / `vwaporbneteod` s profilom ZAKLAD_MNQ nemajú v 1–3/2025 žiadny obchod (stav už v HEAD). Okno v
  `test_csharp_backtest` a v parite v2 som preto posunul na 2021.
- Skip-roll naživo (A9) čaká na súhlas používateľa.

## Doplnok: úlohy z 37_B3 („Pre B2“)

1. **`tester/robust.py`**
   - **Prepínače:** `--hypothesis` je povinné. Zrušené sú `--legacy`, `--vault-status`, `--signed`, `--year-a-pf`,
     `--from-study`, `--trials`, `--n-eff` a `--pbo`. N, N_eff a PBO sa berú len z registra.
   - **DSR a haircut:** DSR počíta `overfit.dsr(sr, T, γ3, γ4, N, var_trials=overfit.trials_sr_variance(rows))`.
     Haircut počíta `overfit.haircut_hl(..., others=overfit.register_pvalues(rows))`.
   - **Zápis do registra:** výsledok ide cez `overfit.record_robust(h, rep, cost=…, extra={step3_pf, step3_trades,
     candidate, breakeven, cost, nulltest, t2, wr})`.
   - **Odkiaľ sú čísla:**
     - `candidate`: `overfit.candidate_ok` z PF a okien L po rokoch.
     - `breakeven`: `money.break_even_pct` z hrubého zisku.
     - `cost`: poplatky obchodov / objem v %. Pri v2 je spread a sklz už v cene plnenia.
     - `nulltest`: `tester.nulltest.compare`, percentil / 100 (`--nulltest N`, predvolene 1000 behov, 0 = nie).
     - `t2`: `robust._t2`. Podiel TP, pri ktorých TP leží na high/low minúty výstupu (do ½ ticku). PF po vyradení
       týchto dotykov a zhoršení každého SL o 1 tick.
   - **Stav:** berie sa z `overfit.status_of_register(h)`. `--save` zapíše `overfit.profile_view` do profilu ako
     `_robust`. `--dry-run` nezapisuje nič.
   - **WF a okná:** `from_hyperopt` starý WF (`mode walkforward`) odmietne chybou. `--windows` ide cez
     `register.check_windows(…, market_of(pair), "robust")`.
   - **Overenie:** smoke `noa ZAKLAD_ES` ES 2023 `--dry-run`. Výsledok: PF 1,29, kandidát áno, break-even 0,021 %
     proti nákladu 0,006 %, proti náhode 0,96, DSR 0,93, fill v2 a 66 okien rolovania.
2. **`tester/walkforward.py`**
   - Po behu zapíše do registra udalosť `wf_result` (`gates` bez denného radu, `mode: walkforward_v2`, `fill`,
     `skip_roll`, okná).
   - Stabilita v `wf_gates` platí aj pre áno/nie (každá zmena je skok) a pre voľby (o viac ako ½ poradia, hodnota mimo
     mriežky je skok).
   - T2 je v `robust` (pozri bod 1).
3. **Starý walk-forward pri trhu §1:**
   - `native_hyperopt --walk-forward` skončí chybou s odkazom na `tester.walkforward`.
   - `webapp/hyperopt_job` (mode `walkforward`) job odmietne (ValueError → job failed). Platí pre natívny aj
     Freqtrade beh.
   - Trhy mimo §1 (syntetické, akcie) ho môžu použiť ďalej.
4. Testy:
   - `test_robust.py` +3: stabilita bool a volieb, odmietnutie starého WF, T2.
   - `test_native_modes.py`: WF na NAS100 (podklad MNQ) sa očakáva odmietnutý, okno hyperoptu je v L MNQ.
   - `ruff` je čistý. `test_robust`, `test_overfit`, `test_register`, `test_native_*`: všetko prešlo okrem jedného
     testu, pozri nižšie.

**Nové otvorené (mimo mňa):**

- `test_native_modes::test_hyperopt_api_validates_native_only_options` padá. `/api/hyperopts` s
  `windows: ["2025-01-01"]` skončí výnimkou `ValueError` v `register._span` (volá ho `tester.hyperopt.search_problem`
  → `check_windows`) skôr, než API overí formát `YYYYMMDD` (`api/common.py`). Kontrolu formátu treba dať pred kontrolu
  L. Ide o súbory `api/hyperopt.py` alebo `tester/hyperopt.py` (B3 / webapp).

## Celý pytest (bez `test_csharp_parity_*`; tie bežia s pythonnet desiatky minút, moje zmeny sa ich netýkajú)

Výsledok: **5523 prešlo, 14 zlyhalo, 1308 preskočených (5:44)**.

| čo padá | prečo | týka sa môjho kódu? |
|---|---|---|
| `test_native_modes` (2) | 1 som opravil, 1 je vyššie (L pred formátom) | 1 opravený |
| `test_entry_confirm[asiasweepeur, ibsentryeur, ibsentrymym, ibsentrymymnet]` | config nemá `entryConfirm`; súbory stratégií sú nezmenené, stav HEAD | nie |
| `test_live_journal` (5), `test_hub::test_webapp_hub_form_endpoints` | súbežné živé zmeny iných B; hub test samostatne prejde | nie |
| `test_spravy_engine::test_kalendar_pokryva_buducnost` | RETAIL končí 2026-12-16 (dátum) | nie |
| `test_ninjatrader_tools` | pywinauto na macOS | nie |
| `test_host_pull` | git stav pracovného stromu | nie |

Testy v mojom rozsahu: `test_fill_v2` 71/71, `test_csharp_backtest` (vrátane golden v1 parity), golden
`test_golden_tv_*`, `test_webapp_multicharts`, `test_robust`, `tradebot/tests` emulátor a multicharts. Všetko prešlo.

## Zmenené súbory (moje)

- Jadro a emulátor: `tradebot/core/fill.py`, `tradebot/core/fill_v2.json`, `tradebot/core/rolls.py`,
  `tradebot/core/paths.py` (`rolls_file`), `tradebot/adapters/multicharts/emulator.py`,
  `tradebot/adapters/multicharts/runner.py`.
- C#: `TradeBot.Backtest/FillV2.cs`, `McEmulator.cs`, `NativeBacktest.cs`.
- Stratégie: `tradebot/strategies/__init__.py` (`reads_prior_session(key, cfg)`) a príznak v `__init__.py` pri 10
  rodinách.
- Tester: `tester/native.py`, `native_hyperopt.py`, `walkforward.py`, `robust.py`, `rolls_check.py`, `bento_import.py`.
- Webapp backend: `tester/webapp/results.py`, `hyperopt_job.py`, `api/native.py`, `api/settings.py`, `api/models.py`,
  `cli/parser.py`, `cli/run.py`.
- Porovnania: `tester/compare/csharp_backtest.py`, `compare/fill_report.py`.
- Testy: `test_fill_v2.py`, `test_csharp_backtest.py`, `test_native_hyperopt.py`, `test_native_modes.py`,
  `test_webapp_multicharts.py`.
- Dokumenty: `docs/SMERNICA_TESTOVANIA.md` §3, `.nightsearch/kritika/ZADANIE_IT.md` U4, `docs/NINJATRADER.md`,
  `docs/merania/2026-11-29-fill-v2.md`, `.nightsearch/kritika/dq_night_rolls.py`.

## Kolo 2 — opravy podľa `40_C2_fill_roll.md` (30. 11. 2026)

Overenie:
- `ruff check .` prešiel.
- `csharp.build --force` je OK.
- `pytest` prešiel: 238 testov (`test_fill_v2`, `test_csharp_backtest`, golden `test_golden_tv_binance` / `_draw`,
  `test_webapp_multicharts`, `test_robust`, `test_native_hyperopt`, `test_native_modes`, nový `test_walkforward`,
  `test_lookahead`, `test_mt5_static_host`, emulátor a multicharts v `tradebot/tests`).
- Parita v2 Python = C# ostáva 0 nezhôd. Overené je aj nové plnenie futures limitky za trhom a počet okien so
  zamietnutím.

| ID | čo a kde | ako overené |
|---|---|---|
| **C2-1** | `rolls.blocked_ranges`: dátum rollu na víkend alebo sviatok sa posunie na najbližší obchodný deň. Dátum je UTC deň nedeľného otvorenia 22:00 UTC. Začiatok okna ostáva 18:00 NY dňa pred dátumom. Nedeľný roll MYM 2019-06-16 tak dá okno so 18:00 do utorka 17:00 NY. Pred opravou to bolo len do pondelka. | Test `2019-06-16` v `test_rolovanie_okna_bez_vstupov_a_parita`. Report: noanet MNQ L má teraz 12 okien so zamietnutím (predtým 76 orderov bez rozpadu). |
| **C2-2** | `docs/MULTICHARTS.md` (blok Fill v2) prepísaný: v2 je predvolený a v1 len výslovne, CFD limitka za trhom = market ako EA, futures = marketable limit ako NT8, swap, okno skip-roll 18:00–17:00 NY, odkaz na nové meranie. README, AI_TESTING a SMERNICA §0 nechávam B3. **Pre B3: nový report je `docs/merania/2026-11-30-fill-v2.md`.** Súbor `2026-11-29-fill-v2.md` (necommitnutý, môj) som zmazal. | — |
| **C2-3** | `fill_report`: „v1 + náklad“ pri CFD berie spread **okna v čase nákupnej strany** (seansa, mimo seansy, otvorenie, správy) plus províziu. Sklz (aj sklz navyše pri otvorení a správach) ostáva v kroku „plnenie“. V hlavičke je to vysvetlené. Pod tabuľkou je varovanie o chýbajúcom okne správ (US500 pred 2021). Stĺpec „odmietnuté“ je „ordery / okná“. Starý `2026-11-28-fill-v2.md` je označený ako nahradený. Report je regenerovaný: `docs/merania/2026-11-30-fill-v2.md`. | Výsledok: spravynet XAU v1+náklad 2,07 → **1,59** (správy), US100 0,91 → 0,82, US500 ostáva 0,64. |
| **C2-4** | Sviatky sú teraz v jadre (`rolls._holidays`), takže závislosť od `tester.calendar` je preč. CME zatvára na Nový rok, Veľký piatok a Vianoce. Skrátenú seansu bez vlastného zúčtovania majú MLK, Presidents, Memorial, Juneteenth (od 2022), July 4, Labor Day a Thanksgiving. Tabuľka sviatkov CME v repe nie je, preto sú to pravidlá. Skrátená seansa sa za plnú nepočíta, takže okno sa len predĺži, čo je konzervatívne. Od NYSE (`us_holidays`) sa líši len v tom, že 31. 12., keď 1. 1. padne na sobotu, nie je sviatok (CME vtedy obchoduje). | Test (Veľký piatok, Thanksgiving, Juneteenth 2021/2024, 31. 12. 2021) |
| **C2-5** | Nový `tester/tests/test_walkforward.py` (3 testy). Overuje udalosť `wf_result` s `mode: walkforward_v2`, `fill: v2` a `skip_roll` v registri aj v `--out`. Ďalej výslovné v1 a off, skok parametra → `stable_ok` false, a že nástroj mimo §1 je odmietnutý. C# a register sú nahradené. | 3/3 |
| **C2-6** | `swap_triple_weekday` je na nástroj vo `fill_v2.json` (predvolene 2 = streda, FX). Komentár hovorí, že indexy a kovy treba doplniť z `SYMBOL_SWAP_ROLLOVER3DAYS` pred prvým nenulovým swapom. Python (`FillModel`) aj C# (`SwapTripleWeekday`). | Test: piatok ×3, round-trip `to_dict` / `from_dict`; parita `extra_cost` |
| **C2-7** | `tester/livesim.py` volá `emulate(..., skip_roll="off")` výslovne, lebo naživo sa rolovanie nevynecháva. Fill ostáva v1 s komentárom: porovnáva sa signál so živým behom, živý inštrument z `hello` nemá riadok v2 a skutočné plnenie nesú živé obchody. | — |
| **C2-8** | SMERNICA §1 (Rolovanie, bod 3): okno v kóde a kto „číta predošlú seansu“ (vymenované rodiny). Hraničné prípady bez príznaku sú `liquidity`, `sdzone`, `mtkzone`, `orb` a `ibs`, s dôvodom. Pravidlo: indikátor na TF grafu alebo intradennom HTF cez viac dní (EMA, ATR, zóny, swingy) príznak nemá, hodnota z uzavretého dňa alebo za N dní áno. Zmenu schvaľuje používateľ. Bod 4 o detektore je aktualizovaný (opravený). | — |
| **C2-9** | NT8 (`TradeBotLiveInstance.cs:1506`, `TradeBotStrategy.cs:1314`) posiela limitku bez úpravy (`OrderType.Limit`, `EnterLongLimit`). Burza ju za trhom vyplní hneď, nie horšie ako P. v2 je zjednotený: futures limitka za trhom pri **prvom odoslaní** sa plní `min(P, O + sklz)` pri nákupe a `max(P, O − sklz)` pri predaji, at-open, taker, počíta sa v `limit_as_market`. Ležiaca limitka ostáva na P. Python aj C#, SMERNICA §3 doplnená. | Testy riadkov, parita v2. Report ibsentrynet MNQ: 32 limitiek → market, PF v2 0,82 → 0,84. |
| **C2-10** | Nový počet `rejected_windows` (okná rolovania, v ktorých bol zamietnutý aspoň jeden vstup). Približuje počet signálov bez ohľadu na nové `order_id` každý bar. Je v Pythone aj C#, v JSON, `emulation_of`, súhrne behu (`rejected_roll_windows` vedľa `rejected_orders` s komentárom) aj v reporte (ordery / okná). | Parita `meta` = C# (`rejected_windows`), syntetický test |

Ďalšie:
- Test parity skip-roll som spresnil. Obchod navyše oproti behu off je povolený len vtedy, keď v behu off ešte držala
  pozícia otvorená v okne (závislosť od cesty, ako zistil C2 pri tks*). Fantómový vstup by takú pozíciu nemal.
- Po C2-1 to tksnet MNQ 2023 naozaj potrebuje: 3 také obchody, všetky kryté pozíciou z okna.

## Kolo 3 — `40_C2` C2-12 a C2-13 (30. 11. 2026)

| ID | čo a kde | ako overené |
|---|---|---|
| **C2-12** | Futures limitka sa za trhom pri prvom odoslaní počíta až od jedného ticku: long `P ≥ O + tick`, short `P ≤ O − tick`. Pri `P == O` je to limitka na úrovni a plní sa až pri prechode o tick (`L ≤ P − tick`). Zmenené v `tradebot/core/fill.py` (`limit_crossed`, `entry`) a v `FillV2.cs` (`LimitCrossed`, `Entry`). | V `test_fill_v2` pribudli riadky: `P == O` bez prechodu nič, s prechodom `(P, False)`, short `P == O` nič, okraj `O = P − tick` je za trhom. |
| **C2-13** | Podmienka `drzala` v teste parity skip-roll je `b.open < t.open <= b.close`, takže započíta aj vstup v minúte zatvorenia pozície z okna. | `test_rolovanie_parita_python_csharp[noanet, tksnet]` prešiel. |

Overenie:
- `ruff check .` prešiel, `csharp.build --force` OK.
- `pytest test_fill_v2 test_csharp_backtest test_golden_tv_binance test_golden_tv_draw test_csharp_parity_noa
  test_csharp_parity_ibsentry`: **142 prešlo**. Parita v2 Python = C# ostáva 0 nezhôd.
- Report `docs/merania/2026-11-30-fill-v2.md` je regenerovaný. Zmenil sa len stĺpec „limit → market“ pri ibsentrynet
  MNQ: 32 → **17**. PF a zisky ostali rovnaké, lebo v prípadoch `P == O` sa limitka v tej istej minúte aj tak vyplní
  na P.
