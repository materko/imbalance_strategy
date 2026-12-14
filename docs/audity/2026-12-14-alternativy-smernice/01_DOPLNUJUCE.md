# 01 — Doplňujúce úlohy (14. 12. 2026)

Toto sú doplňujúce úlohy zo schválenia zo 14. 12. 2026. Nič z nich nemení produkčné kritériá, register ani živé obchodovanie.

## 1. Vplyv BUG 01 na ORB15 a VoltBreak (pripomienka C8)

**Ako sa meralo:**
- Emulátor pred opravou (`96cbfe10e^:tradebot/adapters/multicharts/emulator.py`) a po nej.
- Profily a nastavenia sú tie isté ako v udalosti `robust` registra: fill v2, `skip_roll auto`, L po rokoch (`hyperopt.windows_for`).
- Porovnáva sa obchod po obchode.
- Do registra sa nič nezapísalo.

| stratégia (legacy) | trh, TF | obchody pred / po | zmenený čas výstupu | zmena ceny / PnL / PF | výstup pred vstupom pred / po | zmena dňa (UTC) |
|---|---|---|---|---|---|---|
| ORB15 `orb15` | MNQ 15m | 484 / 484 | 0 | žiadna (PF 1,3214) | 0 / 0 | 0 |
| ORB15 `orb15mgc` | MGC 5m | 479 / 479 | 2 (`force_exit` na konci okna, ≤ 4 min) | žiadna (PF 1,0259) | 0 / 0 | 0 |
| VoltBreak `voltbreaknet` | MNQ 1h | 432 / 432 | 0 | žiadna (PF 1,3314) | 0 / 0 | 0 |
| NOA EOD `noaneteod` (kontrola) | MNQ 5m | 504 / 504 | 394 (`session_end`) | žiadna (PF 1,3590) | 41 / 0 | 0 |

**Záver:**
- Pri ORB15 a VoltBreak oprava nemení nič okrem dvoch časov `force_exit` na konci okna (MGC).
- ORB15 MNQ ani VoltBreak nemajú výstup `session_end` uprostred baru, preto sa ich BUG 01 netýka.
- Odvodený záver kontroly C teraz platí ako **zmeraný**.

## 2. NOA: 504 proti 505 obchodom

**Ako sa meralo:**
- `noaneteod`, profil `SMERNICE_CS_EOD_NOA_1`, MNQ 5m, L 2019-05-05 – 2022-10-01.
- Kombinácie: fill v1 a v2 × rolovanie `off` a `auto` × celé L naraz alebo po rokoch.

| fill | rolovanie | celé L | po rokoch |
|---|---|---|---|
| v1 | off | 528 | 528 |
| v1 | auto | **505** | 505 |
| v2 | off | 527 | 527 |
| v2 | auto | **504** | 504 |

**Príčina:**
- Register má 504, čo je fill v2 s `skip_roll auto`.
- Kontrola B mala 505, čo je fill v1 (`tester.compare.csharp_backtest`) s vynechaním rolovania.
- Rozdiel **nespôsobilo rolovanie ani delenie po rokoch.** Spôsobili ho dva limitné vstupy, ktoré v1 vyplní dotykom ceny a v2 až po prejdení ceny o `pass`:
  - 25. 6. 2019 jeden obchod v v1 navyše;
  - 15. 10. 2019 tretí obchod dňa navyše v v1;
  - 20. 8. 2020 má v2 vďaka inému času plnenia o obchod viac.
- Spolu je to −1.

Tvrdenie „bez rolovania, preto 505“ v BUG 01 bolo nesprávne a je opravené.

## 3. Technický dlh: 7 neúspešných testov

Všetkých 7 testov padá aj na čistom kóde pred opravami BUG 01 a BUG 02. S kalibráciou ani s opravami nesúvisia a neopravujú sa v tejto úlohe.

| test | chyba | pravdepodobná príčina |
|---|---|---|
| `test_host_pull.py::test_obnova_po_prerusenom_checkoute` | očakáva „zhodné s origin/main“, dostane obnovu zámku a stash | test závisí od stavu skutočného klonu (lokálne zmeny `tester/audit.json`, `vaults.json`) |
| `test_live_journal.py::test_telegram_obchody_vykon_graf` | `IndexError` | zmenený formát správ Telegram pluginu |
| `test_live_journal.py::test_klavesnica_gombiky_obchody_vykon_graf_a_pohlady_hubu` | `TypeError: NoneType` | to isté |
| `test_live_journal.py::test_vykon_len_beziace_ucty` | `IndexError` | to isté |
| `test_live_journal.py::test_vykon_a_grafy_po_uctoch_aj_spolu` | text začína „Výkon · 30 dní“ namiesto očakávaného | to isté |
| `test_live_journal.py::test_grafy_idu_vlastnym_vlaknom_a_gombik_pod_grafom_posle_novu_spravu` | grafy sa neposlali (0 namiesto 3), timeout vlákna | to isté |
| `test_ninjatrader_tools.py::test_editor_bez_beziaceho_nt_a_generacia_z_logu` | `pywinauto` sa na macOS dá nainštalovať, ale nie načítať | test predpokladá Windows alebo neprítomnosť balíka |

Opravujú sa samostatnou developerskou úlohou: testy live journalu proti aktuálnemu pluginu, `host_pull` izolovaný od skutočného klonu a NinjaTrader test so skip mimo Windows.

## 4. 18 nečinných procesov Python

**Pôvod:** dva ručné testy automatu smernice, ktoré spustila relácia Claude Code:
- `python -c "from tester.smernica import job; print(job.run(Path('/private/tmp/claude-501/wfjob')))"`, spustený 6. 12. 2026 12:18;
- to isté s `.../sprwf`, spustený 7. 12. 2026 07:23.

Každý beh nechal tieto procesy, spolu 22:
- rodičovský proces (PID 87532, 26097);
- `resource_tracker` (87540, 26101);
- 9 nečinných pracovníkov `multiprocessing` (87759–87767, 26327–26335).

Rodičia s 0 % CPU čakajú na pool, ktorý už nič nerobí. Adresáre úloh v `/private/tmp/claude-501/` majú poslednú zmenu 11. a 12. 12.

**Stav:** pamäť spolu ~0,1 GB, CPU 0 %. S kalibráciou, hubom ani živým obchodovaním nesúvisia. **Neukončené**, čaká sa na schválenie (stačí `kill 87532 26097`, pracovníci skončia s nimi).

Osobitne beží aj `python3 -m http.server 8799` nad `.nightsearch/dash` (od 5. 12.). Je to zámerný server nástenky nočného hľadania, nie súčasť týchto 18.

## 5. Oprava p-hodnôt registra (BUG 02) a historické výsledky

Pôvodný (`96cbfe10e^`) a nový `tester/overfit.py` som porovnal na celom produkčnom registri. Register som len čítal.

| čo | rozsah | výsledok |
|---|---|---|
| `register_pvalues` | 795 hypotéz, 104 674 p-hodnôt | najväčší rozdiel 2,2e-16 (zaokrúhlenie) |
| `haircut_hl` na udalostiach `robust` | 1 690 udalostí; najväčšie t = 4,02 | najväčší rozdiel pomeru 1,4e-13; starý kód nespadol ani raz |
| stav ✅ 🟡 ⏳ ⚠ ❌ | — | haircut je len informácia (`rules.INFO`, `LEGACY_INFO`); `status_of_register` číta uloženú hodnotu a neprepočítava ju |

**Záver:**
- Oprava historické štatistické výsledky ani rozhodnutia **nezmenila**.
- Rozdiel vzniká až pri t > ~6 a v registri dnes taký prípad nie je.
- Uložené hodnoty `haircut_ratio` a `pf_live` ostávajú platné.
