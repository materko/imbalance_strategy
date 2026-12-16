# U5.2 — návrh zapojenia back-adjustu pomerom

- Dátum: 13. 12. 2026.
- Rola: developer.
- Cieľ: SMERNICA V2 U5.2, bod 2 sekcie „Rolovanie“.
- Stav: hotový je primitív, body 1 a 2 sekcie „Poradie“, bod 3 (stratégie s C# portom, sekcia „Bod 3“) a bod 4
  (stratégie len v Pythone), všetko s kontrolou A a C.
- Rozhodnutie o zapojení a o vypnutí `--skip-roll auto` robí používateľ.

## Čo je hotové

| čo | kde | test |
|---|---|---|
| `roll_points(rolls)` | `tradebot/core/rolls.py` | `tester/tests/test_rolls_adjust.py` |
| `adjust_factors(times_ms, points)` | `tradebot/core/rolls.py` | ten istý |
| `back_adjust(df, rolls)` | `tradebot/core/rolls.py` | ten istý |
| `RollAdjust.Factors`, `RollAdjust.BackAdjust` | `tradebot/core/ports/csharp/TradeBot.Backtest/RollAdjust.cs` | `test_parita_csharp` (zhoda na bit) |

Pravidlá primitívu:

- Nový kontrakt platí od 00:00 UTC dňa `date` v `rolls.json`.
- Toto pravidlo je to isté, aké používa `tester.bento_import.front_month`.
- Faktor baru je súčin skokov všetkých rollov po bare.
- Bar po poslednom rolle má faktor presne 1,0.
- Upravuje sa 1m rad. Vyšší TF sa skladá až z upraveného 1m radu cez `tradebot/core/candles.py`.
- Surový rad ostáva nedotknutý.
- Roll bez skoku (`jump`) je chyba dát. Primitív vtedy hodí `ValueError`.
- Všetkých päť `rolls.json` (ES, MNQ, MYM, MGC, 6E) má skok pri každom rolle. Test to kontroluje.

## Prečo nie generická cesta v jadre

Preverené možnosti:

1. **Celý engine dostane upravený rad a emulátor prepočíta ceny orderov späť na surový rad.**
   - Faktor začiatku archívu je ďaleko od 1,0 (súčin skokov: MNQ 1,21, MYM 1,11, MGC 1,48, 6E 1,23, ES 1,04).
   - Body a ticky v configu (prah gapu, SL v bodoch, `*MaxBars` nie) by na starých rokoch znamenali inú vzdialenosť.
   - Veľkosť pozície z `sl_distance` by sa posunula o ten istý faktor.
   - Zaokrúhlenie na tick by v upravenom priestore dalo iné ceny ako na surovom rade.
   - Tým by sa zmenil obchod. SMERNICA chce obchod a fill na surovom rade. Preto nie.
2. **Jadro prepočíta stav enginu pri rolle.**
   - Každý engine drží stav naprieč dňami vo vlastných poliach (`prev_close`, `deque` denných hodnôt, profil seansy).
   - Jadro tieto polia nepozná a podľa pravidiel repozitára ich poznať nesmie.
   - Preto to bez zmeny každej stratégie nejde.
3. **Spoločný obal v jadre (`EntryFilterEngine`).**
   - Filter špičky a filter trendu na dennom TF sú jediný stav naprieč dňami, ktorý patrí jadru.
   - Ostatné stratégie s `prior_session` majú vlastný stav. Obal ich nerieši.

Záver: zapojenie potrebuje zmenu v každej stratégii. Preto variant 3 zadania.

## Navrhované zapojenie

### Kontrakt (jadro, jedna zmena pre všetky stratégie)

- `MarketContext` dostane pole `roll_jump: float = 1.0` (C# `MarketContext.RollJump = 1.0`).
- Emulátor (Python `tradebot/adapters/multicharts/emulator.py`, C# `McEmulator.cs`) ho nastaví na prvom bare grafu,
  ktorého čas je ≥ začiatok rollu.
- Hodnota je skok toho rollu. Na všetkých ostatných baroch je 1,0.
- Viac rollov medzi dvoma barmi (diera v dátach) dá súčin skokov.
- Obaly vstupov (`entry_*.py`, `EntryLayers.cs`) pole posielajú do vnútorného enginu bez zmeny.
- Stratégia na bare s `roll_jump != 1.0` vynásobí ním všetky uložené ceny a rozsahy naprieč dňami.
- Výsledok: stav je vždy v mierke aktuálneho kontraktu. To je ten istý rad ako `back_adjust` / faktor teraz.
- Ordery, SL, TP a fill ostávajú na surovom rade. Výnimka je pozícia otvorená cez roll (úloha 8 nižšie).
- Výnimka (bod 5, nález H1): vstup, ktorý čaká z posledného baru starého kontraktu, emulátor na prvom bare nového
  zruší (runner ho odmietne, `roll_cancelled`), Python aj C#. Inak by sa vyplnil na novom kontrakte za cenu starého.
  Order s tým istým `order_id` runner znova nepošle, kým ho engine nezruší (`MCRunner.reject`, ako okno skip-roll).
  Stratégie s `roll_adjusted` majú `order_id` s indexom alebo časom baru, nový order preto zrušenie neblokuje.
- Pozícia otvorená cez roll (úloha 8 plánu zvyšku, rozhodnutie (b) 16. 12. 2026): na prvom bare nového kontraktu
  emulátor pred plnením vynásobí SL a TP skokom. Runner vynásobí plán pozície a extrém trailingu. Python aj C#.
- Obchod drží časy vstupu a výstupu. Výstup, max, min a posledný stop zapíše v mierke starého kontraktu: cena radu
  / súčin skokov (`roll_scale`). PnL tak skok nemá, ako naživo (`OldContractCheck`). Súhrn počíta `roll_held`.
- Poplatok výstupu fill v2 ide z výstupu v mierke starého kontraktu. Pri `off` a bez `roll_adjusted` sa nič nemení.
- Obmedzenie: delenie skokom delí aj sklz v tickoch. Výstup v mierke starého kontraktu nie je na mriežke ticku.
  Chyba je asi 1 % sklzu.
- Runner násobí len obyčajný `TrailingPlan`. Potomka nechá bez zmeny a zapíše to do logu behu. Stratégia
  s `roll_adjusted` potomka nemá (test registry v `test_rolls_held.py`).
- Test: `tester/tests/test_rolls_held.py`.
- Známe obmedzenie (kontrola A opravy H1): stratégia o zrušení nevie. `svp` a `nyva` poznajú fill podľa dotyku ceny.
  Keď nový surový bar prejde starú cenu, započítajú obchod, ktorý emulátor nevyplnil (`maxTradesPerDay`); `svp` aj
  nakreslí vstup. `EntryOrderEngine` si drží `_pending` na starej cene do `limitValidBars` a pri dotyku starej ceny
  vyhlási fill, ktorý emulátor neurobil (presunie kresbu).
- Oprava obmedzenia (úloha 7 plánu zvyšku, 16. 12. 2026): pri `roll_jump != 1` a bez pozície `svp`, `nyva`
  a `EntryOrderEngine` čakajúcu limitku zrušia sami (CANCEL), ako `EntryConfirmEngine`. Python aj C#.
- Order zo starého kontraktu zruší emulátor na začiatku baru rollu, pred plnením (`roll_cancelled`). To je hlavný
  mechanizmus. Engine vidí `roll_jump` až potom, jeho CANCEL zosúladí len vlastný stav s brokerom.
- Dotyk surovým barom rollu sa preto nezapočíta. Pri vstupe, ktorý čaká cez roll, ostáva `roll_cancelled > 0`.
- Test: `tester/tests/test_rolls_strategies.py`, „Úloha 7“.
- Market vstup zo starého kontraktu `svp` a `nyva` započítajú už pri signáli. Ten ostáva otvorený.
- Prepínač behu: `--roll-adjust off|on`, predvolene `off`; od bodu 6 (16. 12.) predvolene `on`. Pri `off` je
  `roll_jump` vždy 1,0.
- Pri `off` sú čísla bajtovo ako dnes. Golden testy a parity sa nemenia.

### Predhistória (seed)

- `seed_engine` dnes skladá HTF indikátorov z 1m pred `first_ms`.
- Pri `--roll-adjust on` dostane `seed_engine` rad `back_adjust(1m) / faktor(first_ms)`.
- Tu sa primitív použije priamo. C# strana použije `RollAdjust.BackAdjust` v `NativeBacktest` rovnako.
- `NativeBacktest` dostane body rollov v JSON inštrumentu (kľúč `roll_points`), rovnako ako dnes `blocked`.

### Živé obchodovanie

- NinjaTrader a MT5 dostávajú dáta brokera. Emulátor tam nebeží.
- Návrh: živé hostiteľské vrstvy posielajú `RollJump = 1.0`. Pri rolle naživo platí dnešný postup operátora.
- Ak používateľ chce rolovanie naživo, je to samostatná úloha (NT `Rollover`, MT5 bez rollov na CFD).
- Bod 6 (16. 12.) to overil: NT inštancia beží na jednom kontrakte (`MergePolicy.DoNotMerge`) a po rolle prehrá
  predhistóriu nového kontraktu, takže v rade engine skok nie je a `RollJump = 1.0` je správne
  ([docs/NINJATRADER.md](../../NINJATRADER.md), „Rolovanie futures“).

### Skip-roll

- Pole `StrategySpec.roll_adjusted: bool = False` označí stratégiu, ktorá `roll_jump` spracúva a má test.
- `rolls.resolve("auto", …)` pri `--roll-adjust on` a `roll_adjusted` vráti prázdne okná.
- Predvolené `--skip-roll auto` sa nemení. Prepnutie robí používateľ.

## Stratégie, ktorých sa to týka

Stĺpec „čo sa násobí“ vymenúva stav naprieč dňami. Pred zmenou ho treba overiť v kóde každej stratégie.

| stratégia | C# port | čo sa násobí pri rolle | poznámka |
|---|---|---|---|
| `gap` | nie | predošlá a rozpracovaná seansa, otvorenie, medzera, bar otvorenia | gap = open − `prev_close`, skok MNQ 0,9 % je celý „gap“ |
| `noa` | `NoaEngine.cs` | `prev_close`, história `hist` (ak nesie ceny) | pomerné hodnoty sa nenásobia |
| `nyva` | `NyVaEngine.cs` | POC / VAH / VAL bežiaceho dňa, bary rangu, VWAP obchodného dňa | — |
| `onbiasorb` | `OnBiasOrbEngine.cs` | overnight H/L, Ø denné ATR (`avgatr.py`) | roll leží v nočnom range len pri `onStartHHMM` pred 18:00 CT (predvolene 00:00 CT) |
| `tks` | `TksEngine.cs` | overnight H/L (`day_on_hi/lo`) | Kompas je pomer v RTH, roll ho nezasiahne |
| `voltbreak` | `VoltBreakEngine.cs`, `AvgAtr.cs` | Ø denné ATR | rozsah sa násobí tým istým skokom |
| `vwapadx` | `VwapAdxEngine.cs` | ADX/DMI cez dni (ak z cien, nie z pomerov) | overiť, čo presne číta predošlú seansu |
| `asiasweep` | nie | naked POC z predošlých dní, profil dňa, range Ázie, extrémy sweepu | — |
| `ivb` | nie | Ø rozsahov IB za N dní, IB dňa | rozsah, malý vplyv |
| `mag7` | nie | EMA grafu, otvorenie NY, čiara sily, VWAP | — |
| `nocpon` | nie | `closes` (SMA denných zavretí) | — |
| `orb15` | `Orb15Engine.cs` | `prev_hl`, `tday_hl` (deň CME), `prev_rth_close`, `widths` | `tday_hl` beží cez 00:00 UTC |
| `sigma` | `SigmaEngine.cs` | `slots` (\|zavretie − open RTH\| za N dní) | rozsah v bodoch, malý vplyv |
| `silverbullet` | nie | swingy a okno barov, úrovne likvidity, high a low pred oknom, sweepy, setup | swingy z predošlých dní |
| `svp` | nie | POC / VAL / VAH predošlej seansy, profil bežiacej seansy, Fibonacciho nohy | — |
| `tmr` | nie | `cur_open`, `prev_close` | — |
| `varev` | nie | `prev_levels` (VAH, VAL, POC), bary seansy, posledné zavretie, extrém úniku | — |
| `mtkzone` | `MtkZoneEngine.cs` | HTF bary, ATR, zóny | výnimka z pravidla (meranie 30. 11.) |
| `nakedpoc` | nie | zóny POC z HTF barov | — |
| jadro `EntryFilterEngine` | `EntryLayers.cs` | `_ranges` (filter špičky), EMA filtra trendu pri `trendTF` ≥ 1440 | jeden zásah pre všetky stratégie s filtrom |

- Kópie trhov a `…net`, `…eod` dedia zmenu od predlohy a jej C# portu.
- Stratégie bez príznaku (`liquidity`, `sdzone`, `orb`, `ibs`) sa nemenia.

## Čo sa mení v každej stratégii

1. Python engine: na bare s `ctx.roll_jump != 1.0` vynásobiť stav zo stĺpca tabuľky.
2. Bežiaci denný stav (deň CME od 18:00 NY) sa násobí tiež, lebo roll o 00:00 UTC leží vnútri dňa.
3. C# port: tá istá zmena v `ports/csharp/`.
4. `SPEC`: `roll_adjusted=True`.
5. Test stratégie: syntetický rad so skokom. Stav po rolle = stav z `back_adjust` radu / faktor teraz.
6. Parita bar po bare s `--roll-adjust on` na okne s rollom (`python -m tester.compare.csharp_parity`).
7. Parita s `--roll-adjust off` sa nesmie zmeniť.

## Riziká

- Stratégia vynechá niektoré pole stavu. Test zo syntetického radu to odhalí len pre polia, ktoré test pozná.
- Pomerné hodnoty (`close / open − 1`, Kompas) sa násobiť nesmú. Dvojité násobenie dá chybu opačného znamienka.
- Zaokrúhlenie úrovne na tick po násobení musí byť v Pythone aj v C# to isté (`PyMath`).
- Pozícia otvorená cez roll má pri `off` v PnL skok surového radu. Pri `on` ho emulátor prepočíta (úloha 8).
- Roll 1/2011 na MGC sa vracia ku kontraktu. MGC pred 2020 SMERNICA nepoužíva.
- Výsledky sa po zapnutí zmenia. Hypotézy v registri treba posúdiť znova (rozhodnutie používateľa).

## Body 1 a 2: čo je hotové a v čom sa líši od návrhu

Hotové (13. 12. 2026, test `tester/tests/test_rolls_jump.py`):

- `MarketContext.roll_jump` (C# `RollJump`) a `StrategySpec.roll_adjusted` (predvolene `False`).
- `rolls.RollJumps` (C# `RollJumps`) dá skok pre každý bar. `rolls.scale_to` (C# `RollAdjust.ScaleTo`) dá predhistóriu.
- `rolls.adjust_active` zapne back-adjust len pri `on` a `roll_adjusted`. Inak dostane stratégia vždy 1,0.
- `rolls.resolve(..., adjusted=True)` pri `auto` vráti prázdne okná. Výslovné `--skip-roll on` okná dá ďalej.
- Cesta prepínača: `cli run --roll-adjust on` → `settings.roll_adjust` → `emulate` alebo `NativeRunner`.
- `NativeRunner` pošle body rollov v JSON inštrumentu pod kľúčom `roll_points`.
- Most do C# posiela skok cez nové preťaženie `EngineHost.OnBar` (pythonnet) a kľúč `rj` (stdio).
- Pri `off` ide každé volanie po starej ceste. Súhrn behu dostane kľúč `roll_adjust` len pri efektívnom `on`.

Odchýlky od návrhu:

- Denné rozsahy filtra špičky (`_ranges`) sú pomer k zavretiu dňa. Preto sa nenásobia.
- Filter špičky násobí high, low a zavretie bežiaceho dňa. Roll o 00:00 UTC leží vnútri dňa CME.
- EMA filtra trendu sa násobí pri každom `trendTF`, aj pod 1440. EMA je cena na každom TF.
- Násobí sa aj súčet zavretí pred štartom EMA a zavretie rozpracovanej periódy.
- Skok dostanú aj bary predhistórie grafu (300 barov pred oknom).
- Predhistória indikátorov má mierku prvého baru predhistórie grafu. Roll v čase prvého baru je už v nej.
- Skok dostane bar grafu, ktorý začiatok rollu obsahuje. To platí aj pre TF, ktorý nedelí deň.
- Skok ide do C# ako bity `double` v hex. Tak je zhoda na bit aj na .NET Frameworku.

Zvyšok (nie je hotový):

- Formulár webapp prepínač nemá. API `/api/runs` pole `roll_adjust` prijme (CLI cez bežiacu webapp).
- Hyperopt, odolnosť na hube a `/api/native/backtests` `on` odmietnu. Walk-forward a `tester.robust` prepínač nemajú.
- Čakajúci signál potvrdenia sviečkou má ceny starého kontraktu. Prvý bar nového kontraktu ho zahodí (C3).
- Stratégia len s filtrom a bez vlastného stavu naprieč dňami (`ibs` so špičkou) potrebuje príznak v bode 3 alebo 4.

### Opravy po kontrole A

Dátum: 14. 12. 2026.

- A1: Pri back-adjuste vráti `resolve("auto")` prázdne okná len configu bez HTF ≥ 1 deň (`reads_daily_htf`).
- A1: Config s poľom `…TF` / `…Minutes` ≥ 1440 alebo s informatívnym TF ≥ 1 deň okná dostane, lebo HTF bary sú surové.
- A1: `NativeRunner` rozhoduje o oknách podľa configu rovnako (`_cfg_reads_daily_htf`).
- A2: Pri rolle sa násobí aj filter volatility: ATR, true range, priemer ATR a predošlé zavretie.
- A2: Pri rolle sa násobí aj potvrdenie sviečkou: posledné tri sviečky, ATR a true range. Python aj C#.
- A3: Do nastavení behu a do súhrnu ide efektívny stav (`adjust_active`), nie žiadosť.
- A3: Pri `on` a stratégii bez `roll_adjusted` dá CLI varovanie a nastavenie zapíše ako off.
- A3: Emulátor a `NativeRunner` vtedy zapíšu varovanie „POZOR“ do logu behu.
- A3: Hyperopt, úloha odolnosti na hube a `/api/native/backtests` `on` odmietnu (`rolls.require_off`). Od bodu 6 (16. 12.) `on` berú a `require_off` je preč.
- A4: Riadky registra z hyperoptu a udalosť publikovaného testu nesú `roll_adjust` pri efektívnom `on`. Pri off ostávajú ako doteraz.
- A4: Trezor (`--vault`), rok A (`--year-a`) a publikovaný test (`--published`) `on` zatiaľ odmietnu. Je to opatrné predvolené správanie do rozhodnutia používateľa (bod 6).
- A4: Kontrola behu trezoru (`tester.vault`) a zápis publikovaného výsledku beh s `on` tiež odmietnu.
- Bod 6 (16. 12.): odmietnutia A4 sú preč. Trezor, rok A, publikovaný test a 8c overia režim hypotézy
  (`register.check_roll_regime`).
- A5: Skok dostane bar, ktorý roll obsahuje (`začiatok < čas baru + TF`). Python aj C#.
- A6: Nové testy pokrývajú cestu `emulate` → `resolve`, `NativeRunner(roll_adjust="on")` a predhistóriu proti `back_adjust`.
- A7: README a `docs/DATA.md` opisujú prepínač `--roll-adjust`.
- A8: Vetva je rebasovaná na `main`.

### Opravy po kontrole C

Dátum: 14. 12. 2026.

- C1: Zápis roka A v registri (`record_year_a`) beh s `roll_adjust: on` odmietne, ako trezor a publikovaný test.
- C2: `POST /api/hyperopts` odmietne `roll_adjust: on` hneď pri zadaní (422).
- C3: Signál, ktorý čaká na potvrdenie sviečkou, sa na prvom bare nového kontraktu zahodí. Python aj C#.
- C3: Stratégia sa to dozvie na ďalšom bare, ako pri zahodení po prechode stopom. Čakajúcu limitku `EntryOrderEngine` emulátor na prvom bare nového kontraktu zruší (bod 5).

## Bod 3: stratégie s C# portom

Test: `tester/tests/test_rolls_strategies.py`.

- Jadro: `BarHistory.roll` a `SessionVwap.roll` (Python aj C#) násobia uložené bary, ATR, VWAP a súčet cena × objem.
- `DMI.roll` (`ibs/ta/trend.py`, C# `Ta/Trend.cs`) násobí predošlý bar a RMA true range a DM. ±DI a ADX sú pomery.
- Každá stratégia má `roll(jump)` v Python engine aj v C# porte. `on_bar` ho volá pred spracovaním baru.
- Test pre každú stratégiu: stav na surovom rade × faktor = stav na rade `back_adjust`. Po poslednom rolle sú ordery rovnaké.
- Test pre každú stratégiu: emulátor Python a C# s `on` dá tie isté obchody, `on` sa líši od `off`. Výnimky sú
  zapísané nižšie (`nyva` s rangeom ráno, `vwapadx`).
- Test pre každú stratégiu: Python engine a C# engine (`EngineHost`) bar po bare so skokom majú ten istý stav
  a ten istý počet orderov. Stav sa kontroluje na každom bare 300 barov po rolle, inak na každom 25. bare.
  Tento test zachytí chýbajúci `Roll` v C#, ktorý obchody v teste emulátora nezmení (kontrola A dávky 1).
- Pri `off` ide každá cesta cez `adjust_active`, `roll_jump` je 1,0 a golden testy aj parity sa nemenia.
- `nyva` s rangeom 9:30–10:30 NY: range sa postaví celý v novom kontrakte. VWAP obchodného dňa (od 18:00 NY) nesie
  2 h starého kontraktu, ale v okne testu emulátora dá `on` tie isté obchody ako `off`. Je to pozorovanie z okna testu.
  Variant s rangeom 19:30–20:30 NY (roll vnútri rangu, vstupy do 23:00 NY) dá `on ≠ off` a test ho vyžaduje.
- `vwapadx`: VWAP RTH sa nuluje o 8:30 CT, vstupy sú len medzi koncom OR a časovým exitom. `on` dá tie isté obchody
  ako `off`. `_prev_adx` sa prepíše na konci každého baru, roll ho preto nenásobí; vplýva len na bar rollu mimo okna vstupu.
- `nyva`: čakajúcu limitku retestu emulátor na prvom bare nového kontraktu zruší (bod 5). Pri predvolenom `entryEnd`
  16:00 NY a `retestBars` 10 neprejde cez roll o 19:00 alebo 20:00 NY.
- Test emulátora dáva body rollov do C# priamo, príznak `…net` specu preto nevidí. Príznak kontroluje
  `test_net_spec_ma_ten_isty_roll_adjusted_ako_predloha`.
- `mtkzone`: na bare rollu engine precení čakajúcu limitku na novú hranu zóny (zruší a vloží nový order). Order zo
  starého kontraktu emulátor zruší už pred plnením baru rollu (bod 5, nález H1). Test stavu
  na bare rollu overí, že čakajúce limitky majú ceny enginu na rade `back_adjust` (`_mtk_roll_bar`). Prahy v tickoch
  a bodoch sa nenásobia (zámer), test ich vypne alebo zadá v ATR. Rozbeh ATR TF zón (`_trs`) overia unit testy
  `test_mtkzone_htf_roll_pocas_rozbehu_atr_ako_back_adjust` (Python) a `…_python_a_csharp` (C# `HtfSeries`). `_AnchoredVwap.value` sa prepočíta na každom bare s objemom.
- Známe obmedzenie `orb15` (kontrola A dávky 2): pri `entryAtLevel` a `lastEntry` po 19:00 NY môže čakajúci stop order
  prejsť cez roll. Emulátor order zo starého kontraktu na prvom bare nového zruší (bod 5) a prieraz druhej strany sa
  porovná s prenásobeným OR. Pri predvolenom `lastEntry` 16:00 to nenastane.
- Test bar po bare beží s pevnou veľkosťou pozície. Veľkosť z rizika potrebuje účet v kontexte, ktorý test nemá.
- Otvorené (kontrola C dávky 1): rozpracovanú periódu v C# `SessionVwap.Roll` netestuje nič. VWAP s periódou má len
  `vwaporb`, ktorá príznak nemá. Stratégia, ktorá ho dostane, potrebuje unit test C# `SessionVwap` s periódou.
- `roll_adjusted=True` má predloha a jej `…net` spec. Kópie trhov a `…eod` ho dedia cez `replace`.
- Bod 4 (stratégie len v Pythone): test stavu proti radu `back_adjust` a test emulátora Python `on` proti `off`.
  Parita s C# odpadá. `gap` a `nocpon` dajú v okne testu `on ≠ off` a test to vyžaduje. `gap` na to berie medzeru
  do 3 ATR: bez back-adjustu je medzera v deň rollu mimo pásma.
- `tmr` počíta deň v UTC a roll je o 00:00 UTC. Otvorenie dňa a posledné zavretie sú preto vždy z jedného kontraktu
  a porovnanie červeného piatku sa pri násobení nemení. Test stavu násobenie nevidí a emulátor dá `on` = `off`
  (test to vyžaduje). Násobenie overí unit test `test_tmr_roll_prenasobi_otvorenie_dna_a_posledne_zavretie`.
- `nocpon` drží nočnú pozíciu cez roll o 00:00 UTC. Pri `on` neplatia okná `--skip-roll auto`, výsledok takého
  obchodu preto nesie skok surového radu (riziko „Pozícia otvorená cez roll“). Pri `nocpon` to nastáva pri každom
  rolle. Meranie v bode 5 to musí oddeliť.
- Profily s riadkami v tickoch (`svp`, `asiasweep`, `nakedpoc`): mriežka riadkov nie je invariantná voči mierke.
  Roll preto profily nenásobí. Engine drží bary každého profilu (low, high, objem) a z prenásobených barov ho
  rozloží do riadkov znova. Od posledného rollu je profil ten istý ako na rade `back_adjust`.
- Pred posledným rollom sa surový profil × faktor s profilom `back_adjust` rovnať nemôže. Test stavu porovná úrovne
  profilu a to, čo z nich vyplýva, len pri faktore 1 (`grid`). `varev` má riadky pomerné k rozsahu a porovná sa
  na každom bare.
- `nakedpoc`: dotyky pred posledným rollom zmažú na surovom rade a na rade `back_adjust` iné zóny. Test porovná pri
  faktore 1 zóny s tým istým začiatkom, setup z tej istej zóny a rovnakú množinu zón narodených po rolle
  (`_np_common`) a ordery po poslednom rolle. Zóna z tickov (`pocFromTicks`) bary nemá a jej hrany sa násobia. Zóna
  z tickov periódy, ktorá skončí rollom (M15, M30, H1), sa na bare rollu vynásobí skokom pri vzniku.
- Známe obmedzenie `nakedpoc` s `pocFromTicks`: tickový POC periódy D alebo H4, ktorá prechádza cez roll, zmieša
  surové ticky dvoch kontraktov. `pocFromTicks` je rozšírenie portu s predvolenou hodnotou vypnuté.
- Polia, ktoré engine číta len na bare rollu alebo v setupe, ktorý v okne testu cez roll neprejde, overí unit test
  `test_profil_roll_prenasobi_stav_mimo_okna_testu`: `varev` (posledné zavretie, extrém úniku, kreslený úsek),
  `asiasweep` (range Ázie a extrémy sweepu, range začína o 20:00 NY s rollom), `nakedpoc` (ATR predošlého baru,
  reakcia, profil M15, ktorého hranica padne na roll). Rozpracovaný bar TF swingov overí
  `test_agregator_swingov_roll_prenasobi_rozpracovany_bar`.
- `svp` v okne testu emulátora dá `on` = `off` aj so seansou 17:00 až 23:00 NY, v ktorej leží roll; test to vyžaduje.
  Čakajúcu limitku na POC emulátor na prvom bare nového kontraktu zruší (bod 5).
- Predvolené `ivb` a `silverbullet` dajú v okne testu emulátora `on` = `off`; test to vyžaduje. Užšie pásmo IB
  (`maxContractionRatio` 0,8: priemer IB beží cez dni) a okno Silver Bullet 19:45 až 22:00 NY cez roll dajú
  `on` ≠ `off` a test to vyžaduje. Test stavu s oknom večer porovná úrovne, range, štruktúru a `mss_level`; extrém
  sweepu a setup overí len unit test. `mag7` potrebuje
  v emulátore snímku akcií (htf), test emulátora preto nemá. Test stavu beží so seansou NY do 23:00, aby roll ležal
  v nej; čiaru sily bez snímky overí `test_mag7_roll_prenasobi_ciaru_sily`.
- Sweep a setup `silverbullet` žijú len v okne Silver Bullet (predvolene 10:00 až 11:00 NY). Okno sa dá posunúť,
  `roll` ich preto násobí a overí to `test_silverbullet_roll_prenasobi_sweep_a_setup`.
- Známe obmedzenie `mag7`: VWAP z 1m dát feedera (`vwapData` ten istý nástroj ako graf) feeder počíta zo surového
  radu a roll ho nenásobí. Pri `sessEndH` za rollom zmieša dva kontrakty; pri predvolenej seanse do 16:00 nenastane.
- Jadro `tradebot.core.ma` má `roll` pre SMA, EMA a RMA (`test_klzave_priemery_roll_prenasobi_okno_sucet_a_hodnotu`).

| stratégia | čo sa násobí | čo sa nenásobí |
|---|---|---|
| `tks` | história barov, swingy, otvorenie dňa, nočný range, súčet cena × objem VWAP Kompasu | Kompas, pomery `today` a `hist`, tlak |
| `voltbreak` | história barov, priemer ATR (seansy aj denné sviečky), VWAP, Noise Up | `sess_open` (nikto ho nečíta) |
| `onbiasorb` | história barov, priemer ATR, DMI, nočný range, opening range | ±DI, ADX, bias |
| `sigma` | história barov, pohyby \|zavretie − open\| za N dní, otvorenie dňa, VWAP | — |
| `orb15` | história barov, opening range, high / low dňa CME, zavretie seansy, šírky OR | `or_open` (nikto ho nečíta), smer gapu |
| `noa` | história barov, otvorenie dňa, zavretie predošlej a poslednej seansy, VWAP | pohyby \|close / open − 1\| (pomery) |
| `nyva` | história barov, high a low barov rangu, POC, VAH, VAL, VWAP obchodného dňa | tvar profilu (pomer), čakajúca limitka retestu |
| `vwapadx` | história barov, DMI, VWAP, opening range | ±DI, ADX |
| `mtkzone` | história barov, rozpracovaná aj uzavreté sviečky TF zón, ich ATR, VWAP, hrany zón, úrovne imbalance sviečky IBS | kvalita, vrchol profilu a pomer objemu zóny, priemer objemu, čakajúce limitky |
| `gap` (bod 4) | história barov, zavretie, high a low predošlej aj rozpracovanej seansy, otvorenie, medzera, bar otvorenia | príznak platnej medzery, čakajúci order |
| `nocpon` (bod 4) | história barov, denné zavretia a ich SMA | trend |
| `tmr` (bod 4) | história barov, otvorenie dňa, posledné zavretie | červený piatok |
| `svp` (bod 4) | história barov, Fibonacciho nohy a swingy, profil bežiacej seansy, POC, VAL a VAH predošlej (profily z barov znova) | strana, dotyky, čakajúca limitka |
| `varev` (bod 4) | história barov, bary seansy, value area predošlej seansy, posledné zavretie, extrém úniku | objemy, únik, platná value area (prepíše sa pred čítaním) |
| `asiasweep` (bod 4) | história barov, range Ázie, extrémy sweepu, profil dňa a naked POC (z barov znova) | príznaky setupu |
| `nakedpoc` (bod 4) | história barov, okná pivotov, swingy, ATR predošlého baru, profil vyššieho TF, zóny POC (z barov znova), setup | trend, príznaky prerazenia |
| `ivb` (bod 4) | história barov, IB dňa, rozsahy IB predošlých dní | objemy RTH |
| `mag7` (bod 4) | história barov, EMA grafu (aj rozbeh), otvorenie NY, čiara sily, súčet cena × objem VWAP | sila (pomer pohybov akcií) |
| `silverbullet` (bod 4) | história barov, úrovne likvidity, high a low pred oknom, okno barov swingov, štruktúra, sweepy, setup | MSS, indexy, úroveň sweepu (nikto ju nečíta), čakajúca limitka |

- Nočný a opening range, otvorenie dňa a nočný range Kompasu (`tks`) sa pred použitím prepíšu, ak roll leží mimo nich.
  Pri predvolených časoch je ich násobenie neškodné. Násobia sa pre nastavenia, pri ktorých roll leží vnútri.

## Poradie

1. Kontrakt v jadre: `MarketContext.roll_jump`, emulátor Python a C#, prepínač `--roll-adjust`, seed.
2. Jadro `EntryFilterEngine` a `EntryLayers.cs` (filter špičky, denný filter trendu).
3. Stratégie s C# portom, ktoré idú naživo: `noa`, `tks`, `vwapadx`, `orb15`, `nyva`, `onbiasorb`, `voltbreak`,
   `sigma`, `mtkzone`.
4. Stratégie len v Pythone: `gap`, `nocpon`, `tmr`, `svp`, `varev`, `asiasweep`, `nakedpoc`, `ivb`, `mag7`,
   `silverbullet`. Hotové všetky (15. 12.).
5. Meranie `--roll-adjust on` proti `--skip-roll auto` na L piatich futures trhov do `docs/merania/`. Hotové (15. 12.):
   [2026-12-15-roll-adjust-proti-skip-roll.md](../../merania/2026-12-15-roll-adjust-proti-skip-roll.md).
6. Rozhodnutie používateľa o predvolenom režime a o vypnutí skip-roll. Hotové (16. 12.): predvolený `on`, hypotéza drží režim svojho prvého pokusu, živý kód bez zmeny ([U52_BOD6_PLAN.md](U52_BOD6_PLAN.md)).
