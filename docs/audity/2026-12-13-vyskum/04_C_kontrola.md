# 04 · Kontrolór C · Kontrola opráv B, 13. 12. 2026

Prečítal som nálezy A1 ([01_A1_data.md](01_A1_data.md)) a A2 ([02_A2_statistika.md](02_A2_statistika.md)), správu B ([03_B_opravy.md](03_B_opravy.md)), necommitnutý diff `tester/research`, `tester/tests` a `docs/VYSKUM.md` a nový súbor `tester/tests/test_research_audit.py`. Scenáre zlyhania som zopakoval na syntetických dátach (`_walk`, `_cfg`, `_run`, `_inst`) s registrom a výstupom v dočasnom adresári. Skripty sú v `%TEMP%/csim/`. Z archívu som čítal len `*.rolls.json` (dátumy kontraktov, bez cien). Register repozitára som nepoužil a nič som necommitol.

## Verdikty

Súčet: 20 × FIXED, 3 × PARTIAL, 1 × NOT FIXED, 2 × NEW DEFECT.

| nález | verdikt | dôkaz |
|---|---|---|
| A1.1 rolovanie bez `from` | FIXED | `roll_windows(rolls[1:])` proti `blocked_ranges`: ES 66/66, MNQ 30/30, MYM 30/30, MGC 83/82 (jadro zlúči jedno prekrytie), 6E 66/66. Kontrola `rolls` dá `error` pre futures > 100 dní bez rolovania (`quality.py:158-160`). |
| A1.2 signál pred časom informácie | FIXED | `csim/a12.py`: beh 5m, vstup 10:45 → signálny bar 10:00–11:00, vstup výskumu 11:00. Vstup 10:00 → bar 9:00–10:00, vstup 10:00. Beh bez `order_type` dá `SignalError` (`signals.py:61-63`). |
| A1.3 priamy `engine.run` obíde úlohu | NEW DEFECT | Scenár A je zatvorený: priamy beh `rs-bb` s `alpha 0.4` dá `ResearchError` a `rejected` (`engine.py:95-98`). Oprava zablokuje platnú hypotézu úlohy, pozri C.2. |
| A1.4 úloha nepripína pravidlá | PARTIAL | `csim/task_gates.py`: `stability.cost_check: 0.0` → porušenie. Úloha bez `primary_metric`, `family_id` alebo `baseline.seed` ich nepripína: `primary_metric: gross_atr@10` a `family_id: other` dajú `[]`. Pri `gross_*` metrike je kontrola nákladu vždy splnená. `entry` (aj `signal_close`) úloha nepripína. |
| A1.5 zmena konfigurácie medzi experimentmi | FIXED | `csim/task_gates.py`: druhý experiment `rs-n0` s `family_id: fam-renamed` alebo so `stability` dá `rejected`; tá istá konfigurácia prejde (`registry.py:70-83`). |
| A1.6 chyba načítania bez udalosti | FIXED | Načítanie je v bloku `try` (`engine.py:128-146`); `OSError`, `ValueError`, `KeyError` a `RegisterError` zapíšu `rejected`. Test `test_a1_3_a1_5_a1_6_engine_gates` to overí pre `OSError`. |
| A1.7 rolovanie v okne zahriatia | NOT FIXED | `csim/a17.py` (scenár A, skok +20 o 00:00 UTC dňa rolovania, `change(48) > 15` na 1h): 48 udalostí, 28 vylúčených, 20 udalostí ide do štatistiky (`n` 20 pri h 1 aj h 5). Príčina je v C.1. |
| A1.8 gap cez stop | FIXED | `csim/misc.py`: vstup 100, ATR 1, ďalší bar otvorí 97 → `exp_conservative` −3,0 (pred opravou −1,0). Short s gapom +3 tiež dá −3,0. Index stĺpca `td − 1` (`barrier.py:105`) zodpovedá 1-based `_first`. |
| A1.9 latencia a ceny pred vstupom | FIXED | `csim/misc.py`: TF 1h, latencia 30 min, špička 11:05, vstup 11:30 → MFE_h1 0,05 ATR (pred opravou 5,0); bariéra 1 ATR `p_fav_first` 0,0. `path_prices` (`outcome.py:176-215`) nemá posun o jeden bar pri `next_open`, `signal_close` ani latencii dlhšej ako TF. |
| A1.10 BTC vždy INVALID_DATA | FIXED | `test_a1_10_btc_quality_has_no_cme_errors` prejde; kontroly Globex dajú `info` mimo CME (`quality.py:98-131`). |
| A1.11 premenná ako reťazec | FIXED | `csim/task_gates.py`: `{"op": "gt", "args": ["rel_volume", 2]}` v úlohe `group:time` → `premenné mimo úlohy: rel_volume`. |
| A1.12 varianty mimo N rodiny | FIXED | `_ID` (`hypothesis.py:58`) žiada 2 znaky a koniec písmeno alebo číslicu; regulárny výraz `header_family` také ID nájde celé. `handoff` odmietne `rs-…` a meno s existujúcim `.jsonl` (`task.py:423-425`). Návrh uvedie všetky hypotézy rodiny a úlohy (`construct.related`). |
| A1.13 obdobie behu signálu | FIXED | `csim/a12.py`: beh MGC `20200101-20250101` (cez trezor B) → `SignalError … nie je celé v L trhu MGC`. |
| A1.14 `handoff` a `summary.json` | FIXED | `handoff` berie stav z udalosti `done` (`task.py:404-409`, `419`); `write_draft` bez `overwrite` existujúci návrh neprepíše (`construct.py:216-217`). Test s falošným `summary.json` prejde. |
| A1.15 verzia kódu a dát | FIXED | `guard._extra_files("ES")` → `fill_v2.json`, `ES_USD-1m.rolls.json`; BTC → `fill_v2.json`. `+dirty` sleduje `tester/research`, `tradebot/core`, `tester/register.py` (`registry.py:37-38`). |
| A2.1 HAC pri zhlukoch | FIXED | `csim/a21.py`, `csim/a21b.py`, nulový efekt, jednostranne pri 0,05: h 20, zhluky 10 → HAC 0,033, bootstrap 0,047 (300 opakovaní; A: 0,110 a 0,113). h 50, zhluky 5 → HAC 0,050, bootstrap 0,058 (1000 opakovaní; A: 0,090 a 0,087). |
| A2.2 vzorky bez zhlukov | PARTIAL | `circular_shift` je povinný (`hypothesis.py:475-476`, `task.py:103-104`), takže brána drží hladinu. p-hodnoty `random`, `hour_matched`, `vol_matched` a `regime_matched` v reporte ostávajú pri zhlukoch príliš malé; B to uvádza ako otvorené. |
| A2.3 kandidát bez kontrolnej vzorky | FIXED | `csim/misc.py`: `decide` len s `time_shift` a `unconditional` a so splnenou stabilitou → INCONCLUSIVE (`decision.py:60-61`). |
| A2.4 triviálne p pri `abs_atr`, `fvol` | NEW DEFECT | Scenár A je zatvorený: `_walk(seed=2)`, `abs_atr@10` → priemer 0,054, p 0,119, p_adj 0,326 (pred opravou p 0,0). Oprava zmení aj stĺpce udalostí, pozri C.4. |
| A2.5 COST_SENSITIVE z falošného gross | PARTIAL | Rodinná korekcia pred nákladmi je doplnená (`engine.py:346-350`). Brána kontrolnej vzorky pre stav COST_SENSITIVE chýba (`decision.py:45`). `csim/a25.py`, 200 behov bez efektu, náklad 0,01: COST_SENSITIVE 6 (A: 7); `circular_shift` p vo všetkých šiestich 0,06 až 0,43. |
| A2.6 filtre proti nule | FIXED | `csim/misc.py`, 3000 udalostí, rovnaký efekt 0,08 vo všetkých bunkách: návrh nemá žiadny riadok „kandidát“; bunky so všetkými udalosťami `p_diff` nemajú. |
| A2.7 chýbajúci kontrolný násobok | FIXED | `stability.rules` pridá `cost_check` a `delay_check` (`stability.py:35-44`); engine počíta aj posudzuje s tými istými pravidlami (`engine.py:206`, `355`). |
| A2.8 výber variantu pri zhode | FIXED | `best` triedi podľa stavu, plató, `p_decision` a priemeru (`decision.py:96-105`); engine `p_decision` a `mean_primary` zapíše pre každý riadok (`engine.py:362-363`). |
| A2.9 report a návrh | FIXED | Tabuľka vzoriek má `regime_matched` (`report.py:230`); krivky majú najlepší variant (`report.py:198`); riadok bariér má horizont. `csim/misc.py`: mriežka 9 variantov, najlepší `m 8` (za šiestym), report vznikne bez chyby. |
| A2.10 sila testu bez korekcie | FIXED | `required_n` pri `alpha / (m · c(m))`, pole `required_n_alpha` (`engine.py:330-336`). |
| A2.11 rodina bez `failed` | FIXED | `family_pvalues` berie `done` a `failed` s p-hodnotami a každú dvojicu (hypotéza, `config_sha`) raz (`registry.py:124-142`). `csim/task_gates.py`: dva experimenty `rs-n0` s tou istou konfiguráciou dajú v rodine 1 p-hodnotu. Chyba pri zápise reportu zapíše p-hodnoty do `failed` (`engine.py:176-181`). |

## Nové nálezy

### C.1 `roll_in_warmup` porovná len začiatok okna rolovania
- **Závažnosť:** stredná.
- **Súbor:riadok:** `tester/research/outcome.py:43-53`.
- **Čo je zle:** funkcia vráti True, len keď začiatok okna rolovania (`deň rolovania − 1 deň`) leží v zahriatí. Skok kontraktu je o 00:00 UTC dňa rolovania, teda deň po začiatku okna. Udalosť, ktorej zahriatie začína medzi začiatkom okna a skokom, ostane. Pri zahriatí kratšom ako 2 dni funkcia nevylúči nič navyše oproti `roll_h`.
- **Scenár zlyhania:** scenár A1.7 → udalosti 14. 1. 06:00 až 15. 1. 02:00 nesú skok z 13. 1. 00:00 v `change(48)` a idú do priemeru a p-hodnoty.
- **Dôkaz:** `csim/a17.py`: `events 20 roll_warmup_excluded 28 warmup 50`, `h 5 n used in stats 20`. Test `test_a1_7_roll_inside_warmup` skúša len udalosť vnútri okna, ktorú vylúči aj `roll_h`.
- **Návrh opravy:** vylúčiť udalosť, keď sa okno rolovania `[a, z]` prekryje so zahriatím `[ws, se]`: `searchsorted(z_sorted, ws, "left") < searchsorted(a_sorted, se, "right")`. Doplniť test so scenárom A1.7 cez `engine.run`.

### C.2 Priamy beh platnej hypotézy úlohy ju vyradí z `task run`
- **Závažnosť:** stredná.
- **Súbor:riadok:** `tester/research/engine.py:95-98`, `tester/research/task.py:274-277`.
- **Čo je zle:** odmietnutie priameho behu zapíše `rejected` s poľom `task` a s `config_sha`. `pending` počíta každú dvojicu (hypotéza, `config_sha`) z `rejected` ako vybavenú. Platná hypotéza úlohy, ktorú niekto omylom spustí cez `python -m tester.research run`, už do `task run` nepríde. To isté platí pre prechodnú chybu dát (A1.6, napríklad `OSError`).
- **Scenár zlyhania:** AI výskumník spustí `run rs-ok.json` → `rejected` → `task run` nespustí nič a hypotéza je v reporte úlohy medzi odmietnutými. Pomôže len zmena súboru (nový `config_sha`) a nový commit.
- **Dôkaz:** `csim/task_gates.py`: `pending after accidental direct run: []`, `task run result: []`, `usage iterations 0`.
- **Návrh opravy:** `pending` vynechá len odmietnutia z `task run` (udalosť s `task_sha`); odmietnutie bez `task_sha` hypotézu v `pending` nechá.

### C.3 `handoff` prenesie kandidáta experimentu bez úlohy
- **Závažnosť:** stredná.
- **Súbor:riadok:** `tester/research/task.py:412-425`.
- **Čo je zle:** `handoff` overí stav v registri a meno. Neoverí, že experiment patrí úlohe (`task`, `task_sha` v udalosti `started`). Hypotéza bez poľa `task` prejde `engine.run` s vlastnými prahmi (`alpha` do 0,5, ľubovoľné `min_effect`) a jej kandidát ide cez `task handoff` do `tester/register/`. To je tá istá cesta okolo pripnutých prahov ako v A1.3.
- **Scenár zlyhania:** hypotéza bez `task`, `criteria.alpha: 0.4`, `min_effect: -5` → RESEARCH_CANDIDATE → `task handoff rx-… es-x` vytvorí hlavičku.
- **Dôkaz:** kód; `handoff` číta len `_register_decision` (`task.py:404-409`) a pole `task` nečíta.
- **Návrh opravy:** `handoff` prijme len experiment s `task` a `task_sha` v udalosti `started`, alebo pri experimente bez úlohy vyžaduje výslovný prepínač a napíše to do návrhu.

### C.4 Stĺpce `abs_atr_h<h>` a `fvol_h<h>` udalostí nesú prebytok namiesto absolútnej hodnoty
- **Závažnosť:** nízka.
- **Súbor:riadok:** `tester/research/outcome.py:143`, `149`, `172`.
- **Čo je zle:** `values("abs_atr")` a `values("fvol")` odčítajú `centered_on`. `event_outcomes` z nich píše stĺpce `abs_atr_h<h>` a `fvol_h<h>` pre každý experiment, aj smerový. Meno stĺpca hovorí o absolútnom pohybe, hodnota je prebytok a je často záporná. Kontrolné vzorky odčítajú tú istú konštantu, takže excess a p-hodnoty sedia.
- **Scenár zlyhania:** AI výskumník číta `events.parquet` alebo skupiny obchodov a berie `abs_atr_h10` ako veľkosť pohybu.
- **Dôkaz:** `csim/misc.py`: `abs_atr_h10 min -1.593 share < 0 0.564`.
- **Návrh opravy:** stĺpce udalostí písať bez centrovania (alebo pod menom `abs_atr_excess_h<h>`) a centrovanie použiť len pre test primárnej metriky a rodinu.

### C.5 Cena `bar_kernel_var` a testu bunky proti zvyšku pri veľkom n
- **Závažnosť:** nízka.
- **Súbor:riadok:** `tester/research/stats.py:73`, `tester/research/regimes.py:81`.
- **Čo je zle:** `bar_kernel_var` robí jednu vektorovú operáciu cez n pre každý odstup do počtu udalostí v horizonte. `breakdown` volá `describe` aj pre zvyšok každej bunky, teda cez takmer všetky udalosti pre každú bunku.
- **Scenár zlyhania:** 1m TF, udalosť pri každom bare, horizont 1440 → jeden `describe` trvá 5,5 s. 100 000 udalostí, horizont 60 → `breakdown` trvá 9,3 s na variant; mriežka 40 variantov pridá asi 6 minút.
- **Dôkaz:** `csim/a21.py` a `csim/cost.py`: `n=500000 h=1440 bar_kernel_var 4.20 s, describe 5.51 s`; `n=100000 h=60: breakdown 9.3 s, one describe 0.15 s`.
- **Návrh opravy:** v `breakdown` počítať zvyšok len pre bunky, ktoré idú do návrhu filtra (kladný priemer, nie malé), a v `bar_kernel_var` sčítať krížové súčiny cez kumulatívne súčty v čase barov.

## Výsledok testov

- `.venv/Scripts/python.exe -m pytest -q tester/tests/test_research.py tester/tests/test_research_stage2.py tester/tests/test_research_task.py tester/tests/test_research_audit.py`: 167 passed in 20.43 s.
- `.venv/Scripts/python.exe -m ruff check .`: All checks passed!
- Testy B nepokrývajú scenár A1.7 (C.1), priamy beh platnej hypotézy úlohy (C.2) ani A2.5 na náhodných dátach.

## Opakovaná kontrola

B opravil body A1.7, C.2, C.3, C.4, zvyšok A1.4 a A2.5. Skripty sú `%TEMP%/csim/a17.py`, `recheck.py` a `a25.py`; dáta sú syntetické a register je v dočasnom adresári.

| bod | verdikt | dôkaz |
|---|---|---|
| A1.7 (C.1) | FIXED | `roll_in_warmup` porovná deň rolovania 00:00 UTC (`outcome.py:53`). `a17.py`: `events 0 roll_warmup_excluded 48`, `n` 0 pri h 1 aj h 5 (predtým 20). Hranica: signál pred skokom a udalosť so zahriatím po skoku ostanú; udalosť so skokom v zahriatí 50 barov sa vylúči (`[False, True, False]`). |
| C.2 | FIXED | `pending` berie len odmietnutia s `task_gate` (`task.py:286`). `recheck.py`: po priamom behu `pending` = `rs-ok.json`, `task run` → `rs-ok done INCONCLUSIVE`. Hypotéza mimo rozsahu úlohy sa pri druhom `task run` znova nespustí. |
| C.3 | FIXED | `handoff` odmietne experiment, ktorého udalosť `done` nemá `task` (`task.py:433`). `recheck.py`: `TaskError … nepatrí úlohe`. |
| C.4 | FIXED | `event_outcomes` píše `values(…, centered=False)` (`outcome.py:175`). `recheck.py`: `abs_atr_h10` min 0,0, priemer 1,647; štatistika ostáva centrovaná (priemer 0,054, p 0,119, `centered_on` 1,593). |
| A1.4 zvyšok | PARTIAL | `gross_atr@10`, `gross_pts@10` a `signal_close` dajú porušenie (`task.py:218-221`). Smerová hypotéza s `rel_pct@10` alebo `abs_atr@10` prejde `check_hypothesis` aj `hy.validate` s `[]`. Obe metriky nemajú náklad, takže kontrola nákladu vždy prejde a stav COST_SENSITIVE nevznikne. |
| A2.5 | FIXED | COST_SENSITIVE len pri `circular_shift` p < alpha (`decision.py:46-47`). `a25.py`, 200 behov bez efektu, náklad 0,01: `INCONCLUSIVE 176, NO_EDGE_DETECTED 22, UNSTABLE_EDGE 2`, COST_SENSITIVE 0 (predtým 6). Test `test_cost_sensitive_when_costs_eat_the_edge` prejde. |

### C.6 Odmietnutie z `engine.run` počas `task run` sa opakuje pri každom `task run`
- **Závažnosť:** nízka.
- **Súbor:riadok:** `tester/research/task.py:286`, `tester/research/engine.py:99-103`.
- **Čo je zle:** `pending` vynechá len odmietnutie s `task_gate`. Odmietnutie, ktoré zapíše `engine.run` (zmenené pripnuté pole, Data Guard, konfigurácia), `task_gate` nemá. Hypotéza ostane v `pending` a každý `task run` ju spustí znova a zapíše ďalšiu udalosť `rejected`. Pri chybe dát je opakovanie žiaduce; pri zmenenom pripnutom poli sa výsledok bez zmeny súboru nezmení.
- **Scenár zlyhania:** hypotéza `rs-pin` po prvom experimente zmení `family_id` → každý `task run` zapíše `rejected` a report úlohy má ďalší riadok v „Odmietnuté“. Rozpočet sa nemení.
- **Dôkaz:** `recheck.py`: tri `task run` → `[('rs-pin', 'rejected')]` trikrát; register `rs-pin` má 3 udalosti `rejected`.
- **Návrh opravy:** `engine.run` zapíše `task_gate` pri odmietnutí zo zmeny pripnutého poľa a z kontroly konfigurácie, keď beží s `register_extra["task_sha"]`; pri chybe dát pole nezapíše.

### C.7 Smerová hypotéza úlohy obíde kontrolu nákladu metrikou `rel_pct` alebo `abs_atr`
- **Závažnosť:** nízka.
- **Súbor:riadok:** `tester/research/task.py:218-219`, `tester/research/outcome.py:145-157`.
- **Čo je zle:** kontrola odmietne len predponu `gross_`. `rel_pct` a `abs_atr` náklad neodčítajú a `hy.validate` ich pri smerovej udalosti prijme.
- **Scenár zlyhania:** úloha bez `primary_metric` s trhmi ES a MNQ → smerová hypotéza s `primary_metric: rel_pct@10` a `relative_to: MNQ` → kontrola nákladu × 1,5 vždy prejde.
- **Dôkaz:** `recheck.py`: `A1.4 abs_atr@10 []`, `A1.4 rel_pct@10 []`; `hy.validate` vráti `[]` pre obe.
- **Návrh opravy:** pri smerovej hypotéze úlohy bez `primary_metric` prijať len metriky s nákladom (`net_*`, `cont_net_atr`, `rev_net_atr`), alebo úlohu bez `primary_metric` odmietnuť v `validate`.

### Výsledok testov po opakovanej oprave
- `.venv/Scripts/python.exe -m pytest -q tester/tests/test_research.py tester/tests/test_research_stage2.py tester/tests/test_research_task.py tester/tests/test_research_audit.py`: 170 passed in 23.57 s.
- `.venv/Scripts/python.exe -m ruff check .`: All checks passed!
