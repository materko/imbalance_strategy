# 01 · Prokurátor A1 · Výskum udalostí: dáta, look-ahead, register, 13. 12. 2026

Prečítal som `tester/research/*.py` (guard, engine, features, hypothesis, scanner, outcome, barrier, baseline, regimes, stability, quality, signals, registry, task, construct, decision, crossmarket, `__main__`), háčiky v `tester/register.py` (`zones`, `check_search`, `append_event`, `research_variants`, `family_n`, `header_family`), `tradebot/core/paths.py`, `tradebot/core/rolls.py`, `tester/bento_import.py` (`front_month`), `tradebot/core/fill_v2.json` a zadanie (P0 až §22). Nespustil som žiadny backtest, `cli run` ani hyperopt. Snippety bežali na syntetických dátach s registrom v dočasnom adresári. Z archívu som čítal len `*.rolls.json` (dátumy kontraktov, bez cien).

## Nálezy

### A1.1 Rolovanie MYM, MGC a 6E sa vo výsledkoch nevylúči
- **Závažnosť:** kritická.
- **Súbor:** `tester/research/outcome.py:31-39` (`roll_windows`), `tester/research/quality.py:153-162`.
- **Čo je zle:** `roll_windows` berie len záznamy s kľúčom `from`. `rolls.json` trhov MYM, MGC a 6E kľúč `from` nemá, má len `date` a `contract`. Jadro (`tradebot.core.rolls.blocked_ranges`) berie každý záznam okrem prvého a `from` nepotrebuje.
- **Scenár zlyhania:** hypotéza na MGC (contango, skok pri každom rolovaní) → obchod cez deň rolovania nemá príznak `roll_h` → skok rozdielu kontraktov ide do priemeru a do p-hodnoty → long efekt môže byť len skok rolovania. Kontrola kvality hlási `rolls` ako `ok` a `max_jump_pct` None, takže chyba je tichá.
- **Dôkaz:**
  ```
  ES rolls.json 67 -> research roll_windows 66 | core blocked_ranges 66
  MNQ rolls.json 31 -> research roll_windows 29 | core blocked_ranges 30
  MYM rolls.json 31 -> research roll_windows 0 | core blocked_ranges 30
  MGC rolls.json 84 -> research roll_windows 0 | core blocked_ranges 82
  6E rolls.json 67 -> research roll_windows 0 | core blocked_ranges 66
  ```
  Záznamy MYM: `{'date': '2019-06-16', 'contract': 'MYMU9'}` (kľúče `date`, `contract`). Test `test_research.py:291` používa roll s `from`, preto chybu nevidí.
- **Návrh opravy:** okná rolovania odvodiť z každého záznamu okrem prvého (ako `blocked_ranges`) a kontrolu kvality nastaviť na `error`, keď trh futures nemá žiadne okno.

### A1.2 Import signálov stratégie posúva vstup pred čas informácie
- **Závažnosť:** kritická.
- **Súbor:** `tester/research/signals.py:63-69`.
- **Čo je zle:** signálny bar je posledný bar výskumu, ktorý sa zatvoril najneskôr v čase vstupu obchodu. Keď je TF behu jemnejší ako TF výskumu, obchod z prostriedku baru sa priradí baru, ktorý sa zatvoril skôr. Vstup výskumu `next_open` je potom pred okamihom, keď stratégia signál poznala. TF behu sa neporovnáva s TF výskumu. Starý beh bez `order_type` dá aj limitné a stop vstupy (`signals.py:55`), ktorých čas prezrádza budúcu cenu.
- **Scenár zlyhania:** beh stratégie na 5m, vstup market 10:45 → výskum na 1h priradí bar 9:00–10:00 → vstup výskumu 10:00 → výsledok obsahuje pohyb 10:00–10:45, ktorý signál stratégie spustil.
- **Dôkaz:**
  ```
  strategy entry 10:45; signal bar open 2020-03-02 09:00:00+00:00 close 2020-03-02 10:00:00+00:00
  research entry time 2020-03-02 10:00:00+00:00
  ```
- **Návrh opravy:** priradiť prvý bar výskumu so zatvorením ≥ čas vstupu (`searchsorted(ct, opened, side="left")`) a beh bez `order_type` odmietnuť, kým `include_non_market` nie je výslovne zapnutý.

### A1.3 Priamy `engine.run` obíde rozpočet a pripnuté prahy úlohy
- **Závažnosť:** vysoká.
- **Súbor:** `tester/research/engine.py:72-157`, `tester/research/registry.py:52-56`, `tester/research/task.py:201-217`, `tester/research/__main__.py:192-194`.
- **Čo je zle:** `python -m tester.research run <hypotéza>` volá `engine.run` bez `check_hypothesis` a bez kontroly rozpočtu. `registry._base` zapíše pole `task` z konfigurácie, takže `task.usage` beh započíta ako beh úlohy (aj bez `task_sha`). `stop_reason` a `handoff` takého kandidáta prijmú.
- **Scenár zlyhania:** úloha s rozpočtom 1 iterácia je vyčerpaná → AI výskumník spustí `run rs-b.json` s `task`, `min_effect: -5`, `alpha: 0.4` → beh prebehne, je kandidát a v reporte úlohy stojí ako kandidát úlohy.
- **Dôkaz:**
  ```
  after task run: 1 1 1 vyčerpané iterácie (1/1)
  check_hypothesis would say: ['`min_effect` hypotézy -5.0 ≠ úloha 0.0 (prahy pripína úloha)', '`criteria.alpha` hypotézy 0.4 ≠ úloha 0.05']
  direct run decision: RESEARCH_CANDIDATE
  usage now: 2 2 2 runs: [('rs-a', 'RESEARCH_CANDIDATE', 'b9a9684f1036267a'), ('rs-b', 'RESEARCH_CANDIDATE', None)]
  ```
  Kontrola zmeny úlohy (`task.py:286-288`) berie len behy s `task_sha`, takže po priamych behoch zmenu úlohy nezistí.
- **Návrh opravy:** `engine.run` odmietne konfiguráciu s `task`, ak ho nevolá `task.run` so zhodným `task_sha`, a `usage` počíta beh bez `task_sha` ako porušenie.

### A1.4 Úloha nepripína pravidlá stability, primárnu metriku, rodinu ani seed
- **Závažnosť:** vysoká.
- **Súbor:** `tester/research/task.py:149-190` (`check_hypothesis`), `tester/research/stability.py:35-36`.
- **Čo je zle:** úloha pripína `test`, `min_effect`, kľúče `criteria` a `baseline.methods`/`iterations`. Hypotéza smie voľne nastaviť `stability` (`cost_check`, `delay_check`, `years_positive_min`, plató), `primary_metric`, `family_id`, `baseline.seed`, `entry` a `barrier`. To sú pravidlá rozhodnutia RESEARCH_CANDIDATE. Spec §19 zakazuje meniť prahy po zistení výsledkov.
- **Scenár zlyhania:** náklad 1,0 → `net_atr` dá COST_SENSITIVE → hypotéza nastaví `stability.cost_check: 0.0` → RESEARCH_CANDIDATE a `check_hypothesis` vráti prázdny zoznam. Opakovanie s iným `baseline.seed` je nový `config_sha`, teda nová hypotéza v `pending`.
- **Dôkaz:**
  ```
  1.0 net COST_SENSITIVE check_hypothesis: []
  1.0 loose RESEARCH_CANDIDATE check_hypothesis: []
  ```
- **Návrh opravy:** úloha pripne `stability`, `primary_metric`, `family_id` a `baseline.seed` a `check_hypothesis` ich porovná ako `criteria`.

### A1.5 Konfigurácia hypotézy sa medzi experimentmi môže zmeniť a premenovanie rodiny zruší korekciu rodiny
- **Závažnosť:** vysoká.
- **Súbor:** `tester/research/engine.py:91-94`, `tester/research/engine.py:313-316`, `tester/research/registry.py:97-105`.
- **Čo je zle:** `engine.run` kontroluje len commit súboru. To isté `hypothesis_id` smie dostať iné `family_id`, `criteria`, `min_effect` alebo `stability` po prvom experimente. `family_pvalues` filtruje podľa `family_id` z aktuálnej konfigurácie, takže nová rodina nemá predchodcov.
- **Scenár zlyhania:** 6 experimentov v rodine `fam` → hypotéza `rs-n0` po výsledku premenuje rodinu na `fam-renamed` a commitne → `p_adj_family` klesne z 1,0 na surové p.
- **Dôkaz:**
  ```
  prior p in fam: 6
  fam p 0.7586745364827986 p_adj_family 1.0 INCONCLUSIVE
  fam-renamed p 0.7586745364827986 p_adj_family 0.7586745364827986 INCONCLUSIVE
  [('started', 'fam'), ('done', 'fam'), ('started', 'fam'), ('done', 'fam'), ('started', 'fam-renamed'), ('done', 'fam-renamed')]
  ```
- **Návrh opravy:** `engine.run` odmietne experiment, keď skorší `started` tej istej hypotézy má iné `family_id`, `test`, `min_effect`, `criteria` alebo `stability`.

### A1.6 Chyba pri načítaní dát nemá v registri žiadnu udalosť
- **Závažnosť:** stredná.
- **Súbor:** `tester/research/engine.py:98-140`, `tester/research/guard.py:58-62`.
- **Čo je zle:** načítanie (`load`, `guard.clip`) beží po bloku, ktorý zapisuje `rejected`, a pred `registry.start`. Chyba `archive_files` (chýba súbor), chyba čítania feather a `ValueError` z chybného `timerange` (`_d` nezdvihne `RegisterError`) neodídu do registra. Spec §3.2 chce evidovať aj neúspešné experimenty.
- **Scenár zlyhania:** chýbajúci ročný súbor trhu → `GuardError` → `task.run` vypíše „rejected“ → register je prázdny.
- **Dôkaz:**
  ```
  GuardError ES: v archíve nie sú 1m súbory
  OSError feather poškodený
  events: []
  ValueError time data '2016' does not match format '%Y%m%d'
  events: []
  ```
- **Návrh opravy:** načítanie dát a parsovanie obdobia dať do toho istého `try`, ktorý zapíše `rejected` (pred výpočtom) alebo `failed`.

### A1.7 Premenné nevidia rolovanie a udalosti zo skoku rolovania idú do štatistiky
- **Závažnosť:** stredná.
- **Súbor:** `tester/research/features.py` (celý modul, bez práce s rolovaním), `tester/research/outcome.py:59-66`.
- **Čo je zle:** okno ±1 deň vylúči len obchod cez skok. Premenná s dlhšou históriou (`change`, `dist_high`, `prev_week_high`, `highest`, ATR) nesie skok rozdielu kontraktov niekoľko dní. Signál spustený len skokom po okne do štatistiky prejde. Jadro to rieši blokovaním vstupov (`blocked_ranges`, `prior_session`).
- **Scenár zlyhania:** skok +20 bodov o 00:00 UTC dňa rolovania, udalosť `change(48) > 15` na 1h → 48 udalostí, 24 z nich mimo okna a v štatistike.
- **Dôkaz:**
  ```
  events fired by jump: 48 of which flagged roll: 24 eligible: 24
  first eligible event: 2020-03-16 00:00:00+00:00
  ```
- **Návrh opravy:** vylúčiť alebo označiť signálny bar, ktorého zahrievanie (`warm` v baroch) siaha cez deň rolovania.

### A1.8 Bariéra pri gape platí úroveň bariéry, nie cenu gapu
- **Závažnosť:** stredná.
- **Súbor:** `tester/research/barrier.py:107-109`.
- **Čo je zle:** zásah nepriaznivej bariéry vždy dá `-a`, aj keď bar otvoril za bariérou. „Konzervatívny“ odhad je potom optimistický pri stope cez víkend a cez správy. Fill v2 pri SL plní `min(SL, O) − slip`.
- **Scenár zlyhania:** vstup 100, ATR 1, ďalší bar otvorí 97 → bariéra 1 ATR zaplatí −1,0 → skutočný výsledok stopu je −3,1. Najlepšia kombinácia bariér ide do návrhu hlavičky (`construct.py:63-66`).
- **Dôkaz:**
  ```
  {'p_adv_first': 1.0, 'exp_conservative': -1.0, 'exp_optimistic': -1.0} real exit at stop would be -3.0999999999999943
  ```
- **Návrh opravy:** výplatu nepriaznivej bariéry počítať ako `min(bariéra, open baru zásahu)` v smere obchodu, rovnako ako fill v2.

### A1.9 Vstup s latenciou počíta MFE, MAE a bariéry aj z cien pred vstupom
- **Závažnosť:** stredná.
- **Súbor:** `tester/research/outcome.py:164-169`, `tester/research/barrier.py:52-56`.
- **Čo je zle:** bar vstupu sa berie celý (`pos >= jb`), aj jeho časť pred časom vstupu. Rozhodnutie poradia z 1m (`barrier.py:79`) začína od času vstupu, ale zásah len jednej bariéry na úrovni baru 1m nepoužije.
- **Scenár zlyhania:** TF 1h, latencia 30 min, špička v 11:05, vstup 11:30 → MFE 5 ATR → skutočné MFE po vstupe je 0,1 ATR.
- **Dôkaz:**
  ```
  entry 2020-03-02 11:30:00 MFE_h1 (ATR) 5.0 true MFE after entry ~0.1
  ```
- **Návrh opravy:** pre bar vstupu brať high a low z 1m sviečok od času vstupu.

### A1.10 Kontrola kvality dá BTC vždy INVALID_DATA
- **Závažnosť:** stredná.
- **Súbor:** `tester/research/quality.py:100-108`.
- **Čo je zle:** kontrola `dst` čaká prázdnu prestávku Globex 17:00–18:00 New York. BTC obchoduje 24/7, takže ~3 % barov je v prestávke a kontrola dá `error`. Každý experiment na BTC skončí INVALID_DATA, hoci BTC je trh §1.
- **Scenár zlyhania:** syntetické 1m BTC bez chýb → `has_errors True`.
- **Dôkaz:**
  ```
  Instrument(market='BTC', key='btcusdt_binance', tick_size=0.1, point_value=1.0, cost_side=0.0, cost_side_pct=0.06999999999999999, series='spot')
  warning trading_hours 27120
  error dst {'break_bars_dst': 0, 'break_bars_std': 2580}
  has_errors True
  ```
  Náklad BTC v percentách je správny (0,05 % taker + 0,02 % sklz na stranu). Pole `series` je `spot`, hoci kľúč je perpetual.
- **Návrh opravy:** kontroly Globex (`trading_hours`, `dst`, `missing_rth`, sviatky) pre trh mimo CME vynechať.

### A1.11 Obmedzenie premenných úlohy obíde premenná zapísaná ako reťazec
- **Závažnosť:** stredná.
- **Súbor:** `tester/research/task.py:130-146` (`_walk`).
- **Čo je zle:** `_walk` zbiera reťazce len z `PRICE_SOURCES`. `hypothesis.evaluate` (`hypothesis.py:141-142`) a `validate` prijmú ako uzol aj meno registrovanej premennej. Premenná mimo úlohy v tvare reťazca prejde.
- **Scenár zlyhania:** úloha `features: ["group:time"]` → udalosť `{"op": "gt", "args": ["rel_volume", 2]}` → `check_hypothesis` vráti prázdny zoznam.
- **Dôkaz:**
  ```
  dict node: ['premenné mimo úlohy: rel_volume']
  string node: [] validate: []
  ```
- **Návrh opravy:** `_walk` pridá každý reťazec, ktorý je v `ft.REGISTRY`.

### A1.12 Varianty výskumu sa do N rodiny nemusia započítať
- **Závažnosť:** stredná.
- **Súbor:** `tester/register.py:999` (`header_family`), `tester/register.py:1019-1020` (`family_n`), `tester/research/hypothesis.py:57` (`_ID`), `tester/research/construct.py:133`, `tester/research/task.py:376-405` (`handoff`).
- **Čo je zle:**
  - `handoff` smie dať hlavičke to isté meno ako hypotéze výskumu; `family_n` vlastné meno preskočí a varianty výskumu vypadnú.
  - `_ID` výskumu prijme `rs-a`, `rs-ab_` a `rs-1x-`; regulárny výraz `header_family` ich nenájde alebo ich oreže na iné meno.
  - Návrh hlavičky uvedie len hypotézu kandidáta, nie ostatné hypotézy tej istej úlohy alebo rodiny.
- **Scenár zlyhania:** 40 variantov výskumu `rs-xyz` → `handoff rx-… rs-xyz` → N rodiny 0.
- **Dôkaz:**
  ```
  handoff as es-cand: {'n': 40, 'parts': {'rs-xyz': 40}, 'missing': []}
  handoff as rs-x   : {'n': 0, 'parts': {}, 'missing': []}
  rs-a True []
  rs-ab_ True ['rs-ab']
  rs-1x- True ['rs-1x']
  ```
- **Návrh opravy:** `handoff` odmietne meno s `rs-` alebo s existujúcim `.jsonl`, `_ID` výskumu prevezme pravidlo `header_family` a návrh uvedie všetky hypotézy rodiny.

### A1.13 Import signálov číta beh bez kontroly jeho obdobia
- **Závažnosť:** nízka.
- **Súbor:** `tester/research/signals.py:33-50`.
- **Čo je zle:** obdobie behu sa nekontroluje. Na ES a MGC je trezor B pred L, takže stav pozície otvorenej v B rozhodne, ktoré vstupy v L vzniknú. Súbor `trades.json` behu na trezore alebo roku A sa načíta celý. Výsledky mimo L sa do výpočtu nedostanú (Frame má len bary L).
- **Scenár zlyhania:** beh MGC 2020–2025 → vstupy v januári 2023 závisia od pozície z decembra 2022 (trezor B).
- **Dôkaz:** neoverené snippetom; cesta kódu je bez kontroly `settings.timerange`.
- **Návrh opravy:** odmietnuť beh, ktorého obdobie nie je celé v L trhu (`rg.zones(timerange, trh) == ["L"]`).

### A1.14 `handoff` verí lokálnemu `summary.json` a `construct` prepíše upravený návrh
- **Závažnosť:** nízka.
- **Súbor:** `tester/research/task.py:383-385`, `tester/research/construct.py:193-194`.
- **Čo je zle:** stav kandidáta sa berie z `tester/research_runs/<exp>/summary.json` (gitignored), nie z udalosti `done` v registri. `write_draft` prepíše `header_draft.md` bez kontroly, takže druhé `construct` zmaže úpravy autora.
- **Scenár zlyhania:** ručne upravený `summary.json` so stavom RESEARCH_CANDIDATE → `handoff` prenesie návrh, ktorý register kandidátom neoznačil.
- **Dôkaz:** neoverené snippetom; cesta kódu je zrejmá z uvedených riadkov.
- **Návrh opravy:** `handoff` číta stav z udalosti `done` experimentu v registri a `write_draft` existujúci návrh neprepíše bez `--force`.

### A1.15 Verzia kódu a dát nezachytí zmenu nákladov ani rolovania
- **Závažnosť:** nízka.
- **Súbor:** `tester/research/registry.py:32-41`, `tester/research/guard.py:138-143`.
- **Čo je zle:** príznak `+dirty` sleduje len `tester/research`. `data_version` je SHA ročných súborov bez `fill_v2.json` a `rolls.json`. Zmena nákladu, rolovania, `tradebot/core/candles.py` alebo `tester/register.py` nezmení evidovanú verziu.
- **Scenár zlyhania:** úprava `fill_v2.json` medzi dvoma experimentmi → oba majú tú istú verziu dát a kódu → rozdiel výsledku sa nedá vysvetliť z registra.
- **Dôkaz:** neoverené snippetom; cesta kódu je zrejmá z uvedených riadkov.
- **Návrh opravy:** do `data_version` pridať SHA `fill_v2.json` a `rolls.json` a príznak `+dirty` rozšíriť na `tradebot/core` a `tester/register.py`.

## Overené a v poriadku

- `guard.check` dodrží hranice (koniec bez): ES `20150101-20250904` prejde, `…20250905` siaha do A; ES `20141231-…` a MGC `20221231-…` siahajú do B; 6E `…20211002` siaha do B; 6E `20160102-…` je `mimo`. Roky pred L odmietne (B na ES a MGC, `mimo` na ostatných).
- `load_1m` oreže každý ročný súbor hneď po čítaní. `engine.run` oreže aj výstup vlastného načítača (`engine.py:129`).
- Druhý trh (`market`, `other`, `relative_to`) prejde `guard.check` so svojím L. Obdobie je prienik L; `common_calendar` dá prienik všetkým trhom.
- `series_htf` berie bar vyššieho TF až po zatvorení (`merge_asof` dozadu na čase zatvorenia). `series_other` k tomu pridá toleranciu `stale_minutes`.
- `prev_day_*` a `prev_week_*` berú predošlú skupinu; `day_gap` berie open prvého baru dňa; opening range je známy až po konci okna; VWAP je kumulatívny v seanse; percentily a režimy sú kĺzavé; záporný `shift` sa odmietne.
- Vstup `next_open` je open ďalšieho baru, `signal_close` má príznak `theoretical`; zahrievanie dá NaN.
- Výsledok je `complete` len s barom výstupu v dátach, teda nikdy za koncom L. Okno rolovania ES a MNQ pokrýva prepnutie kontraktu o 00:00 UTC dňa rolovania (`bento_import.front_month`).
- Náklad futures je `(cost_ticks + slip_ticks) × tick` na stranu, náklad BTC `(taker + slip) × cena` na stranu; to zodpovedá market príkazu fill v2.
- Register: `started` je pred výpočtom, `done`, `failed` alebo `aborted` po ňom; chyba konfigurácie, commitu a Data Guard dá `rejected`. `research_variants` sčíta `variants_done` z `done`, `failed` a `aborted` a do rozpočtu 300 nejde.
- `task.run` odmietne zmenenú úlohu (pri behoch s `task_sha`), skontroluje rozpočet pred behom a zapíše `rejected`. `pending` porovná `config_sha`.
- `handoff` nevolá git, nezadá úlohu automatu a existujúcu hlavičku `.md` neprepíše; `pipeline.spec_of` len číta.
- §22: udalosť `research` nečíta žiadny výpočet stavu smernice (`grep` mimo `tester/research` nájde len `research_variants`); výskum nezapisuje `signed` ani `verdict`.
