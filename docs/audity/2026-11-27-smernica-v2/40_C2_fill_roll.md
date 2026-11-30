# 40_C2 — Kontrolór C: finálna kontrola B2 (fill v2, skip-roll) — 30. 11. 2026

Kontrolované: `36_B2_fill_roll.md` proti `33_A` (A1–A14 + rozhodnutie A2), `34_A` (A1, A2, A3, A8, A9, A10),
`32_A` A7 a „Pre B2“ z `37_B3`. Rozhodnutie používateľa: fill v2 predvolený všade, v1 len výslovne. Necommitovaný
`git diff`. V repozitári som nič neupravoval; skripty overenia sú v scratchpade (`c2/roll_check.py`, `roll_py.py`).

## Verdikt: **commitnúť NIE** — dve blokujúce veci (C2-1, C2-2), obe malé (niekoľko riadkov + test / text)

Po oprave C2-1 a C2-2 áno. Zvyšok je nálezom bez blokovania.

## Čo som spustil

| čo | výsledok |
|---|---|
| `ruff check .` | prešlo |
| `python -m tradebot.adapters.csharp.build --force` | OK (TradeBot.dll, Host.exe) |
| `pytest test_fill_v2 test_golden* test_csharp_backtest test_webapp_multicharts test_robust test_native_*` | **162 passed, 0 failed, 0 skipped** (golden v1 proti TV prechádzajú; test_native_modes, ktorý B2 hlásil ako padajúci, už prechádza) |
| `test_walkforward*.py` | **neexistuje** (pozri C2-5) |
| `pytest test_csharp_parity_noa / _mgc / _6e / _ibsentry` | **54 passed** |
| C# `FillV2.Nights` = Python `nights` (pythonnet, 3000 náhodných intervalov 2020–2026 + hranice 17:00 NY pri zmene DST a 4. 7.) | 0 rozdielov |
| skip-roll on/off, **všetkých 21 C# stratégií s prior_session** na svojom trhu 2021–2024, fill v2 | 0 obchodov chýba mimo okien, posledný obchod rovnaký, žiadny „fantómový“ zámok |
| to isté **nútene `on` na 19 C# stratégiách bez príznaku** (ibsentry, orb, wpr, mtkzone, mtkemas, spravy, sdeur, fibo, vwaporb…) | 0 chýba mimo okien, nikde sa order „nezasekol“ v `dead` |
| Python emulátor, 12 rodín (asiasweep, gap, ivb, mag7, nocpon, orb15, silverbullet, svp, tmr, varev, onbiasorb, sigma), MNQ 2022–2023 | 0 navyše, 0 chýba mimo okien, 0 vstupov v okne |

## Nálezy

| ID | súbor:riadok | BLOKUJE? | nález | čo urobiť |
|---|---|---|---|---|
| **C2-1** | `tradebot/core/rolls.py:87-101` (`blocked_ranges`) | **ÁNO** | Dátum v `rolls.json` je **UTC deň** (`bento_import.front_month`, `df["date"].dt.floor("D")`). Rolovanie s dátumom v **nedeľu** (prvá minúta nového kontraktu = nedeľa 18:00 NY) dá okno so 18:00 NY soboty do **pondelka 17:00 NY** — teda len 1 seansu (pondelok) namiesto „deň rolovania + 1 seansa“ (pondelok + utorok). Nedeľných rollov: MYM **14/30**, MNQ 8/30, ES 11/66, MGC 8/83. Overené aj na dátach (MYM 2019-06-16: prvé minúty v ne 22:00 UTC). Test `test_rolovanie_okna_bez_vstupov_a_parita` pokrýva len piatok. Dopad je malý (2020–2024 bez skip-roll v chýbajúcej utorkovej seanse: noamymnet 4, tksmymnet 11, noanet 5, sigmanet 5 obchodov), ale pravidlo §1/U5 je pri tretine až polovici rollov mikro indexov porušené a commit tvrdí opak. | V `blocked_ranges`: `if not _trading_day(d): d = _next_trading_day(d)` pred výpočtom konca (začiatok ostáva 18:00 NY predošlého kalendárneho dňa). Doplniť test s nedeľným dátumom (`2019-06-16` → ne 18:00 až ut 17:00). C# okná berie z Pythonu, parita sa nezmení. |
| **C2-2** | `README.md:200-206`, `docs/MULTICHARTS.md:193-198`, `tester/AI_TESTING.md:299`, `docs/SMERNICA_TESTOVANIA.md:33` | **ÁNO** (pravidlo CLAUDE.md „README musí sedieť“) | Texty stále hovoria opak rozhodnutí: README „**Predvolené ostáva v1** … kým v2 neschváliš“, „limitka za trhom sa neplní“ a odkaz na starý report `2026-11-28`; MULTICHARTS.md „predvolené ostáva v1“, „Limitka za trhom … sa neplní (MT5 10015)“; AI_TESTING riadok 299 „(predvolené v1)“; SMERNICA §0 bod 5 „Limit za trhom sa neplní.“ (§3 je opravený, súhrn nie). | Prepísať na: v2 predvolený (v1 len výslovne, golden/parita v1), CFD limitka za trhom pri prvom odoslaní = market so sklzom ako EA, skip-roll okno 18:00–17:00 NY; odkaz na `2026-11-29-fill-v2.md`; dátum v „Kde sme“. |
| C2-3 | `docs/merania/2026-11-29-fill-v2.md`, `tester/compare/fill_report.py:_cost_rows` | nie | Čísla dávajú zmysel a sedia s L (MNQ do 2022-10-01, ES 2015 – 2025-09, MGC 2023 – 2025-09). Trezor ani rok A sa nepoužili. Výhrady: (a) „v1 + náklad“ pri CFD pripočíta len S **hlavnej seansy**, takže krok „v1 + náklad → v2“ nie je „čisto plnenie“, ako píše hlavička: obsahuje aj S×2 mimo seansy, S×open a S×news so sklzom. Pri spravynet XAU (stratégia na správach, S×5 + 1,5 $) je to väčšina poklesu 2,07 → 1,12. (b) Riadok nyvaesnet US500 2015–2025 je 2015–2020 bez okna správ (kalendár až od 2021), report to neuvádza. (c) Starý `2026-11-28-fill-v2.md` (nafúknuté „odmietnuté“ podľa 33_A A1) ostáva bez poznámky, že ho nahrádza 11-29. | Do hlavičky reportu: CFD náklad = S seansy, okná sú v stĺpci v2; US500 pred 2021 bez správ. Do starého reportu jednu vetu „nahradený 2026-11-29“. Záver dopíše človek. |
| C2-4 | `tradebot/core/rolls.py:49-57` | nie | Jadro importuje `tester.calendar.us_holidays` (try/except), takže jadro závisí od testera. Sú to sviatky NYSE, nie CME (napr. MLK, Presidents' Day má Globex skrátenú seansu). Okno sa tým len predĺži, čo je konzervatívne. | Presunúť sviatky do `tradebot/core` alebo do dátového súboru cez `paths.py`. |
| C2-5 | `tester/tests/` | nie | `test_walkforward*.py` neexistuje. Zápis `wf_result` do registra, `fill`/`skip_roll` vo výstupe WF a stabilitu bool/choice v `wf_gates` testuje len nepriamo `test_robust` (3 testy). | Doplniť `test_walkforward.py`: malý plán na syntetike alebo krátkom okne. Overiť udalosť `wf_result` s `mode: walkforward_v2`, `fill: v2` a odmietnutie mimo L. |
| C2-6 | `tradebot/core/fill.py:_TRIPLE_WEEKDAY`, `FillV2.cs:Nights` | nie | Trojitý swap je napevno v stredu. To je FX konvencia. Indexové a kovové CFD majú u brokerov často piatok (`SYMBOL_SWAP_ROLLOVER3DAYS`). Dnes je všade `swap = 0`, takže sa to neprejaví. | Pred prvým nenulovým swapom dať deň trojitého swapu do `fill_v2.json` na nástroj. |
| C2-7 | `tester/livesim.py:221`, `tester/lookahead.py:94` | nie | Obe volajú `emulate()` bez `fill`, takže bežia na v1 a od tohto diffu so skip-roll `auto`. Lookahead je OK. Livesim porovnáva so živými obchodmi, ktoré rolovanie nevynechávajú (34_A A9). Keď `_live_instrument` spadne na historický inštrument (`hello` bez `tick_size`), simulácia pre Databento futures vynechá dni rolovania, ktoré živý beh obchoduje, a pribudnú „only_real“. Živý inštrument z `hello` rolls nemá, takže bežne sa to nestane. | V livesim výslovne `skip_roll="off"` (naživo sa rolovanie nevynecháva). Fill zvážiť podľa toho, čo má livesim porovnávať. |
| C2-8 | `tradebot/strategies/__init__.py` (`reads_prior_session`) | nie | 64/154 sedí, skontroloval som to. Zoznam pokrýva všetko, čo menuje §1 aj 34_A A3. V kóde som overil nocpon, sigma, ivb, asiasweep, tmr, silverbullet, svp, varev a aj to, že crt/fibo/jss/nb/percoco sa zapnú cez `…TF ≥ 1440` v configu. Hraničné prípady bez príznaku: `liquidity` (úrovne zo swingov 4h trvajú cez dni), `sdzone`/`mtkzone` (zóny z histórie), `orb` (EMA cez dni), `ibs` (`srLookbackDays`, len kresby). Smernica ich výslovne nemenuje, B2 rozhodol obhájiteľne. | Rozhodnutie „indikátor cez viac dní (EMA, zóny) = prior_session?“ dať do §1 výslovne. Kým nebude U5.2, inak to ostáva na odhade. |
| C2-9 | `tradebot/core/fill.py:233` (futures limit), `FillV2.cs` | nie | Futures limitka za trhom pri prvom odoslaní sa plní na P (horšie ako O). Na NT8 by sa vyplnila za trh. Je to konzervatívne a sedí s „zlepšenie sa nepočíta“, len to nie je zrkadlo živého NT8 ako pri CFD/EA. | Zapísať do §3 ako vedomú odchýlku, prípadne neskôr merať na deme. |
| C2-10 | `emulator.py` / `McEmulator.cs` (`rejected`) | nie | `rejected` = unikátne `order_id`. Sigma* posiela nové id každý bar, takže na MGC 2021–2024 vychádza 1209 „zamietnutých“ pri 66 obchodoch v okne. Číslo nemeria signály. | V súhrne behu ho popísať ako „zamietnuté ordery (id)“. Netreba ho používať ako metriku. |
| C2-11 | `docs/NINJATRADER.md` (A9), `rolls.json` MYM/MGC/6E (A8), kalendár 2010–2020 (A6), BTCUSD CFD (A13) | nie | Otvorené z B2, sú priznané a podložené (chýba surový export Databento alebo zdroj, sťahovať sa nesmie). Skip-roll naživo čaká na súhlas používateľa. | Nechať v zozname otvorených úloh. |

## Overenie bodov A (stručne)

**33_A**
- **A1 OK**: `sent`, odmietnutie a market len pri prvom odoslaní; ležiaca limitka s gapom sa plní na úrovni; počty sú
  unikátne id. Rovnako v Pythone aj v C#.
- **A2 OK**, podľa rozhodnutia: CFD long `P ≥ O+S` → `O+S+slip_mkt+extra`, short `P ≤ O` → `O−slip_mkt−extra`, taker
  náklad. `REJECT` zmizol.
- **A3 OK**: cli, checkup, matrix a sweep idú cez `_prepare`. Ďalej webapp `/api/settings`, `/api/native/backtests`,
  `hyperopt_job`, `native_hyperopt`, `walkforward`, `robust`, `run_record`, `run_multicharts`, hub (nesie `settings`) a
  trezor (`--vault` odmietne v1/off). Všetky dávajú v2 a efektívny `fill` zapisujú do `settings` aj súhrnu `run.json`.
- **A4 OK**: 48 prípadov, `assert py`, `rejected`, `limit_as_market`, `extra_cost`.
- **A5 OK.**
- **A6 OK** v rámci možností: varovanie áno, kalendár chýba.
- **A7 OK**, s výhradou C2-3.
- **A8 OK** v §3, ale §0 bod 5 nie (C2-2).
- **A9 OK**: `rejected_orders`, `limit_as_market`, `roll_windows`, `fill`, `skip_roll` v súhrne.
- **A10 OK**: `bar.time + step − 1 min`.
- **A11 OK** (konzervatívne).
- **A12 OK**: 17:00 NY, DST, streda ×3, Python = C# overené. Pozri C2-6.
- **A13 OK**: výslovne vylúčené.
- **A14 OK.**

**Plnenie v2:** strany bid/ask, sklz vždy proti obchodníkovi, gap `min/max(úroveň, O)`, limit/TP pri prechode o tick
(CFD: nákup o S, predaj o `pass_sell`), SL+TP v jednej minúte → SL a nerozhodnuteľná minúta. Riadok po riadku je
zhodné v `fill.py` a `FillV2.cs`.

**34_A**
- **A1 OK**: vstup v okne sa zamietne a order zruší. Žiadny obchod navyše na konci okna ani po ňom. Jediné „navyše“ v
  mojom meraní (tks*) sú závislé od cesty: v behu off držala pozícia z okna do stredy, takže utorňajší vstup
  nevznikol. Obchody mimo okien nechýbajú, takže fantómový stav nevzniká.
- **A2 OK**: `emulate(skip_roll="auto")`.
- **A3 OK**, s poznámkou C2-8.
- **A8 čiastočne**: `rolls_check` vracia kód 1, skoky chýbajú (dáta).
- **A9**: len dokumentácia.
- **A10 čiastočne**: okno je v čase NY, sviatky a zlúčenie sú OK, ale nedeľné dátumy nie (**C2-1**).

**32_A A7 OK**:
- robust ide predvolene na v2;
- 2× náklad je pri futures dvojnásobok `cost_ticks`, pri CFD druhý beh so S×2 a províziou×2 (sklz sa nezdvojuje, čo je
  v poriadku);
- `_robust.fill` a `skip_roll` sa zapisujú.

**37_B3 „Pre B2“ OK**:
- `--hypothesis` je povinné, zrušené prepínače zmizli;
- N, N_eff a PBO idú z registra, `record_robust` a stav z `status_of_register`;
- DSR berie `var_trials`, haircut `register_pvalues`;
- `from_hyperopt` odmietne `mode walkforward`;
- `--windows` ide cez `check_windows`;
- `wf_result` sa zapisuje s `walkforward_v2`;
- `native_hyperopt --walk-forward` a webapp `mode walkforward` na trhu §1 odmietnu.

---

## Kolo 2 — kontrola opráv B2 (30. 11. 2026)

### Verdikt: **commitnúť ÁNO**

C2-1 aj C2-3 až C2-10 sú opravené a overené. C2-2 (README, AI_TESTING, SMERNICA §0) podľa koordinátora robí B3 a
tu ho neposudzujem; `docs/MULTICHARTS.md` je opravený. Dve nové drobnosti (C2-12, C2-13) neblokujú.

### Čo som spustil

| čo | výsledok |
|---|---|
| `ruff check .` | prešlo |
| `csharp.build --force` | OK |
| pytest: `test_fill_v2`, `test_golden*`, `test_walkforward`, `test_csharp_backtest`, `test_csharp_parity_tks`, `_vwapadx`, `_mym`, `test_webapp_multicharts` | **157 prešlo**, 0 zlyhalo, 0 preskočených |
| súbory golden testov | v `git diff` nezmenené; v1 prechádza |
| okná `blocked_ranges` | 2019-06-16 (ne) → so 18:00 až ut 17:00 NY ✔<br>2025-03-14 (pi) → št 18:00 až po 17:00 ✔<br>2024-03-29 (Veľký piatok) → št 18:00 až ut 17:00 ✔<br>2023-12-31 (ne + Nový rok po) → so 18:00 až st 17:00 ✔<br>2021-12-31 (pi, CME obchoduje) → št 18:00 až po 17:00 ✔ |
| `rolls._holidays` proti `tester.calendar.us_holidays` 2010–2026 | líšia sa len 31. 12. 2010 a 2021 (sobotný Nový rok), ako B2 opísal ✔ |
| C# `SwapTripleWeekday` | prevod `(DayOfWeek + 6) % 7` = Python `weekday()` ✔ |
| skip-roll auto proti off, 21 C# stratégií s prior_session, 2021–2024, v2 | 0 obchodov chýba mimo okien a nikde nevznikol fantómový stav |

V poslednom riadku sú obchody navyše len pri tks*: es 13, mym 6, mnq 4, mgc 2. Všetky okrem jedného kryje pozícia
behu off otvorená v okne. Ten jeden (tksesnet 2024-03-15 14:00) je tiež závislý od cesty: pozícia off z okna sa
zavrela presne v tej minúte, `close_ms == open_ms`.

### Body

| ID | stav | poznámka |
|---|---|---|
| C2-1 | ✔ | Víkendový a sviatočný dátum sa posunie na obchodný deň, začiatok ostáva 18:00 NY dňa pred dátumom. Test 2019-06-16 je doplnený. |
| C2-2 | — | Robí B3. `MULTICHARTS.md` sedí. |
| C2-3 | ✔ | Report `2026-11-30-fill-v2.md` je v poriadku:<br>• CFD náklad je podľa okna;<br>• varovanie o kalendári pre US500 je pod tabuľkou;<br>• „ordery / okná“ (noanet 88 / 12 za ~13 rollov, sedí);<br>• obdobia sú L, bez trezoru a roku A;<br>• starý report je označený ako nahradený;<br>• čísla sú konzistentné (XAU v1+náklad 1,59 → v2 1,12, ibsentrynet MNQ 0,82 → 0,84 po C2-9).<br>Záver dopisuje človek. |
| C2-4 | ✔ | Sviatky CME sú v jadre ako pravidlá a jadro už nezávisí od testera. |
| C2-5 | ✔ | `test_walkforward.py` má 3 testy s mockom runnera. Overuje `wf_result`, `fill`/`skip_roll`, skok parametra a odmietnutie mimo §1. Na smoke test postačí. |
| C2-6 | ✔ | `swap_triple_weekday` je na nástroj v Pythone aj C#. |
| C2-7 | ✔ | Livesim má `skip_roll="off"` výslovne, v1 je zdôvodnené. |
| C2-8 | ✔ | Pravidlo je v §1. |
| C2-9 | ✔ (pozri C2-12) | Futures marketable limit pri prvom odoslaní: nákup `min(P, O+sklz)`, predaj `max(P, O−sklz)`. Vstup je at-open, náklad taker a počíta sa do `limit_as_market`. Ležiaca limitka ostáva na P. Python = C# (parita prechádza). |
| C2-10 | ✔ | `rejected_windows` je v Pythone, C#, JSON aj súhrne. Parita `meta` sedí. |
| Test parity skip-roll | ✔ | Podmienka nie je príliš voľná. Obchod navyše povolí len vtedy, keď v behu off ešte držala pozícia otvorená v okne. Fantóm s tým istým `order_id` nevznikne, lebo ho drží `dead`. Pozri C2-13. |

### Nové nálezy (neblokujú)

| ID | súbor:riadok | nález | návrh |
|---|---|---|---|
| C2-12 | `tradebot/core/fill.py` `limit_crossed` / `entry` (futures), `FillV2.cs:89, 134` | Hranica `P == O` sa berie ako marketable. Nákupná limitka presne na open (poslednom obchode) sa vyplní hneď na P bez prechodu o tick, hoci ask môže byť O + tick a v rade by nemusela dostať fill. Je to jediný optimistický okraj proti pravidlu „limit až pri prechode o tick“. Na ibsentrynet MNQ L je `limit_as_market` 29 z 1086 limitových obchodov a z nich len časť je `P == O`, takže dopad je malý. | Marketable pri futures až od `P ≥ O + tick` (long) / `P ≤ O − tick` (short). `P == O` nechať ako ležiacu limitku (`L ≤ P − pass`). Python aj C# + riadok testu. |
| C2-13 | `tester/tests/test_fill_v2.py` (`drzala`) | Podmienka má ostrú nerovnosť `b.open < t.open < b.close`. Prípad z tksesnet (pozícia off sa zavrela v tej istej minúte, v ktorej sa otvoril obchod auto) by test zbytočne zhodil. V testovanom okne tksnet MNQ 2023 sa to nestalo. | `t.open <= b.close`. Voliteľne dodať, že `order_id` obchodu navyše nie je medzi zamietnutými v okne. |

---

## Kolo 3 — kontrola opráv C2-12 a C2-13 (30. 11. 2026)

### Verdikt: **commitnúť ÁNO**

### Čo som overil

| čo | výsledok |
|---|---|
| `ruff check .` | prešlo |
| `csharp.build --force` | OK |
| pytest: `test_fill_v2`, `test_golden*`, `test_csharp_parity_noa`, `test_csharp_parity_ibsentry` | **119 prešlo**, 0 zlyhalo |
| súbory golden testov | bez zmeny v `git status`, v1 nezmenené |

### Body

- **C2-12 ✔** Futures limitka je za trhom až pri `P ≥ O + tick` (long) a `P ≤ O − tick` (short). Pri `P == O` sa
  plní ako ležiaca, teda pri `L ≤ P − pass`.
  - Pravidlo je zhodne v `fill.py` (`limit_crossed`, `entry`) aj v `FillV2.cs` (`LimitCrossed`, `Entry:134`).
  - CFD sa nemení.
  - Parita prechádza.
  - V reporte `2026-11-30-fill-v2.md` je teraz pri ibsentrynet MNQ limit → market 17 namiesto 32.
- **C2-13 ✔** `drzala` má teraz `b.open < t.open <= b.close`.

Nové chyby som nenašiel.
