# Dáta: odkiaľ sú, kde ležia a ako pribudne nový symbol

Dva stromy a jedno pravidlo medzi nimi:

```
data/archive/tester/<zdroj>/<trh>/  po rokoch, LEN z burzy alebo z raw exportu   v gite
data/tester/<zdroj>/<trh>/          sklad sviečok: zložené z archívu + dopočítané  gitignored
data/quotemanager/<zdroj>/          ASCII export na import do QuoteManagera        gitignored
data/live/                          sviečky a obchody zo stratégií naživo (§D)    v gite (push z hubu)
```

**Do `data/archive/` ide výhradne to, čo naozaj prišlo z burzy alebo z raw dát** — píše doň
`split` (a `dukas_import` pri importe surového exportu). Nič dopočítané: vyššie timeframy
poskladané z 1m sú evidované a `split` ich preskočí.

**`data/` do gitu nejde nikdy.** Je celé odvodené: sviečky sa zložia z archívu, chýbajúce
timeframy sa dopočítajú z 1m a `quotemanager/` je ďalší export z toho istého. Preto stačí,
že je `data/` v `.gitignore` — nie je čo strážiť ručne.

**Tester si `data/` pri prvom spustení vyrobí celý sám** (`webapp.cmd` / `./webapp.sh`):
zloží archív a dopočíta timeframy, a čo by aj tak chýbalo, si poskladá stratégia pri behu.
Odmerané na tomto repozitári: z prázdneho `data/` 71 súborov (1,17 GB) za 15 sekúnd.

`tester/` číta Tester **oboma enginmi** (Freqtrade aj emulátor MultiCharts čítajú ten istý
súbor — práve preto sa dajú porovnať). **Archív zrkadlí `data/` cestu za cestou**, len po
rokoch — `split` a `merge` sú preto obyčajné kopírovanie koreň na koreň a niet miesta, kde
by sa cesty mohli rozísť.

Zdroj je `binance`, `coinbase`, `dukascopy`, `databento`, `ibkr`; trh je `spot` alebo `futures`. Z cesty tak
vidno, čo súbor obsahuje, bez otvárania.

| zdroj | čo to je | ako pribudne |
|---|---|---|
| `binance` | futures aj spot, oficiálne TF burzy | `deploy/freqtrade/scripts/download-data.sh` |
| `coinbase` | BTC/USD spot, referenčný | to isté |
| `dukascopy` | CFD (NAS100, forex, komodity) — 1m, UTC, bid strana | `./dukas-import.sh` (§B) |
| `databento` | CME futures (MNQ, MGC, ES, 6E, MYM) — 1m, UTC, burzový objem, front-month z kontraktov; tickové obchody NQ v `ticks/` po mesiacoch | `./bento-import.sh` (§B3), `tester.bento_trades_import` (§B5) |
| `ibkr` | americké akcie (Mag7) — 1m TRADES len RTH, split-adjusted, burzový objem | `./ibkr-import.sh` (§B4) |

Ten istý strom čítajú **oba enginy**: Freqtrade dostane koreň cez `--datadir data/<zdroj>`,
emulátor MultiCharts si berie 1m súbor odtiaľ istadiaľ. Preto sa dá krypto prehrať
emulátorom a Dukascopy cez Freqtrade — dáta v tom nebránia
([FREQTRADE.md §G](FREQTRADE.md), [`tester/engines.py`](../tester/engines.py)).

Podadresár `futures/` a príponu `-futures` v mene si Freqtrade drží natvrdo, pre spot
nepridáva nič — preto mu `--datadir` podávame rôzne podľa trhu (pri futures o úroveň
vyššie, pri spote priamo na `spot/`). Na disku je tým rozloženie súmerné. Trhy mimo burzy
(Dukascopy, Databento, IBKR) ležia v `futures/` **bez** prípony `-futures`; Freqtrade ich na burze
Tester číta ako futures a príponu mu pre tieto páry vypne `tester.ftexchange`. Cesty počíta
jedno miesto —
[`tester/engines.py`](../tester/engines.py); korene sú v
[`tradebot/core/paths.py`](../tradebot/core/paths.py).

```bash
PY -m tester.data_archive status    # čo je kde, koľko barov, aké obdobie
PY -m tester.data_archive merge     # archív -> pracovné súbory (po klonovaní)
PY -m tester.data_archive split     # pracovné súbory -> archív (po stiahnutí)
```

`PY` = Python z `.venv` (`\.venv\Scripts\python.exe` na Windows, `.venv/bin/python` inde).
**Po čerstvom klone treba `merge`**, inak backtest ani testy nemajú z čoho čítať; webapp
si ho pri štarte spustí sama.

---

## Prečo archív po rokoch

Freqtrade drží celý pár+TF v **jednom** súbore, ktorý sa pri každom sťahovaní prepíše
celý. Git si pamätá každú verziu — 86 MB `1m` súbor by tak pri každom doťahovaní pridal
do histórie ďalších 86 MB, ktoré sa už nedajú odstrániť bez prepísania histórie.

Rok, ktorý sa skončil, sa už nikdy nezmení, takže jeho blob v histórii existuje raz:

```
data/archive/tester/binance/futures/
    BTC_USDT_USDT-1m-futures.2019.feather    4.7 MB
    ...
    BTC_USDT_USDT-1m-futures.2026.feather    9.8 MB   <- jediný, ktorý sa mení
```

Delenie je bezstratové — `merge(split(x))` dá presne to isté, čo bolo v `x`
([`test_data_archive.py`](../tester/tests/test_data_archive.py)). `split` navyše
neprepíše rok, ktorého obsah sa nezmenil, aby git nedostal nový blob zadarmo.

---

## A. Burzové dáta (Freqtrade)

```powershell
.\deploy\freqtrade\scripts\download-data.ps1              # Windows
```
```bash
./deploy/freqtrade/scripts/download-data.sh               # macOS / Linux
TIMERANGE=20260801-20260905 ./deploy/freqtrade/scripts/download-data.sh
SKIP_COINBASE=1 DAYS=180 ./deploy/freqtrade/scripts/download-data.sh
```

Skripty volajú `split` samy, takže po stiahnutí stačí commitnúť `data/archive/tester/`.

### Sťahujú sa len oficiálne timeframy búrz

| Burza | Pár | Stiahne sa | Pozn. |
|---|---|---|---|
| Binance | `BTC/USDT:USDT`, `ETH/USDT:USDT` futures | **1m, 3m, 5m** + `mark`, `funding_rate` | vie všetky tri priamo |
| Binance | `BTC/USDT`, `ETH/USDT` spot | **1m, 3m, 5m** | len longy, páka 1 |
| Coinbase | `BTC/USD` spot | **1m, 5m** | **3m neponúka** — ccxt hlási len `1m/5m/15m/30m/1h/2h/6h/1d` |

Z burzy sa sťahuje len to, čo burza naozaj má. Zvyšok si Tester **dopočíta z 1m** —
zoznam je v [`tester/timeframes.json`](../tester/timeframes.json) (dnes 2m, 3m, 4m, 5m,
15m, 30m, 1h, 4h, 1d, 1w) a doplní sa pri štarte webapp alebo príkazom:

```bash
PY -m tester.timeframes            # doplní, čo chýba
PY -m tester.timeframes --status   # čo je z burzy a čo dopočítané
```

Dve pravidlá, aby sa dopočítané a stiahnuté nedalo zameniť:

* **Nič stiahnuté sa neprepisuje.** Doplní sa len súbor, ktorý na disku nie je.
* **Dopočítané sa necommituje.** Vyrobené súbory sú v `data/tester/.derived.json`
  a `data_archive split` ich preskočí — v archíve ostáva len to, čo prišlo z burzy
  alebo z raw exportu. Kedykoľvek sa dajú vyrobiť znova.

Skladá sa tým istým pravidlom ako graf webapp a emulátor (`tradebot/core/candles.py`),
takže bary sú všade rovnaké. Denné začínajú o polnoci UTC, **týždenné v pondelok** (od
epochy by vyšiel štvrtok).

Dopredu to však nemusí byť: **keď súbor pre beh chýba, poskladá si ho samotná stratégia.**
Freqtrade adaptér to robí v `TradebotStrategyBase.ensure_timeframe` — pre základný TF behu
aj pre informatívny (detekčný TF zón) — cez dátový handler Freqtradu, takže pomenovanie aj
formát súboru sú jeho. Deje sa to v `__init__` stratégie, teda **skôr**, než si Freqtrade
načíta dáta backtestu (`bot_start` je už neskoro), a vyrobené súbory sa evidujú rovnako ako
tie z `tester.timeframes`. Jediná podmienka sú 1m sviečky.

V živom a dry-run behu sa **nedopočítava nič** — tam sviečky prichádzajú z burzy a
vymyslený bar by bol chyba, nie pomoc.

> ⚠️ **Freqtrade akceptuje len timeframy, ktoré pozná jeho burza.** Súbor na disku
> nestačí: `2m` a `4m` Binance nepozná, takže beh na nich ide **len cez emulátor
> MultiCharts** — webapp aj CLI to povedia dopredu („burza binance timeframe 2m nepozná")
> a samy prepnú engine. Coinbase nepozná ani `3m`.

> ⚠️ **Freqtrade si vyšší timeframe z 1m nedopočíta.** Ak súbor pre `--timeframe` nie je na
> disku, backtest skončí na `No history for <pár>, <typ>, <TF> found` — overené na páre,
> ktorý má 1m/3m/5m/15m/30m a spustí sa s `--timeframe 1h`. Jediné, čo Freqtrade naozaj
> resampluje, sú **obchody** (`trades-to-ohlcv`, dáta z `download-data --dl-trades`);
> `--timeframe-detail 1m` používa 1m len na rozlíšenie SL/TP **vnútri** sviečky základného
> TF, ktorý musí existovať. Z 1m skladajú vyšší TF **naše vlastné nástroje** v pamäti —
> webapp graf, offline simulátor (`scan_zones`, `scan_trades --csv`), emulátor MultiCharts
> a HTF feeder študie —, nie Freqtrade.

Coinbase preto cez Freqtrade zabacktestuješ len na 1m alebo 5m; jej profil
`golden_coinbase_btcusd_3m` slúži na golden testy jadra proti TradingView, ktoré bežia nad
uloženými referenčnými dátami, nie cez Freqtrade.

### Načo sú tie tri timeframy

| TF | Úloha | Kde je to rozhodnuté |
|---|---|---|
| **3m** | timeframe stratégie — signály; všetky `*MaxBars` limity sa počítajú v **baroch** | [ARCHITECTURE_port.md §7](ARCHITECTURE_port.md) |
| **5m** | `zoneDetectionTF` — detekcia SD zón, ťahá sa ako informative pair | §3 |
| **1m** | `--timeframe-detail` — rozlíšenie SL/TP vnútri 3m sviečky v backteste | §7 |

> ⚠️ **Stratégiu nikdy nespúšťaj priamo na 1m.** `state2MaxBars=15` je na 3m grafe
> 45 minút, na 1m by to bolo 15 minút — iná stratégia.

---

## B. Dukascopy: jeden príkaz do Testera aj do MultiCharts

Surový export z Dukascopy (napr. `NAS100_M1_10Y.csv`) vyzerá takto — 1m, **UTC**, čas
**otvorenia** baru, len **bid** strana bez spreadu, objem v lotoch s desatinami:

```
dt,o,h,l,c,vol
2025-01-05 23:00:00,21339.209,21345.543,21324.419,21333.753,0.03
```

Priamo použiteľný nie je. Všetko potrebné spraví jeden príkaz:

```powershell
.\dukas-import.ps1 C:\dukas\NAS100_M1_10Y.csv --symbol NAS100
```
```bash
./dukas-import.sh ~/dukas/NAS100_M1_10Y.csv --symbol NAS100
```

alebo priamo `PY -m tester.dukas_import <csv> --symbol NAS100`. Import robí vždy to isté
a nič viac: **vyčistí** surový súbor, spraví z neho **feather v timeframe zdroja** (Dukascopy
= 1m), **rozdelí po rokoch** a uloží do `data/archive/`. Tam jeho práca končí.
Rok, ktorý už v archíve je, sa s exportom **zlúči** (pri tom istom čase vyhrá nový) — čiastočný
export (len október) zvyšok roka nezmaže; celý rok prepíše len `--replace`. Zápis je atomický
(platí pre `dukas_import`, `bento_import` aj `ibkr_import`).

```
raw  ->  import (čistenie, feather, split po rokoch)  ->  data/archive/  (commituje sa)
```

Všetko ostatné je odvodené a robí si to Tester sám z archívu:

| čo | čím | kedy |
|---|---|---|
| pracovné sviečky `data/tester/` | `tester.data_archive merge` | pri štarte webapp |
| vyššie timeframy | `tester.timeframes` alebo Freqtrade adaptér počas behu | pri štarte webapp / behu |
| ASCII pre QuoteManager | `tester.quotemanager` | pri štarte webapp (Dukascopy symboly) |

Prepínače importu: `--from` / `--to` (orezanie obdobia), `--fix-scale` (oprava dní s cenou
×1000), `--keep-padding` (nevyhadzovať ploché bary), `--archive` (iný archív),
`--no-merge` (nezložiť hneď pracovný súbor).

### Čo sa v exporte opravuje a prečo

Obe cesty čistia dáta **rovnakým pravidlom**, takže webapp, MultiCharts aj offline
simulátor (`scan_trades --csv`) vidia tie isté bary:

| chyba v exporte | čo s tým | prečo |
|---|---|---|
| **vypchávka**: riadok pre každú minútu vrátane víkendov a prestávok — plochý bar `o=h=l=c` s cenou posledného uzavretia, ~40 % súboru | zahodí sa každý plochý bar, ktorého cena sa rovná predchádzajúcemu uzavretiu; skutočná plochá minúta (cena sa pohla a stála) ostáva | limity `*MaxBars` sú v baroch, ATR a SMA objemu by sa skreslili |
| **čas otvorenia** baru | pre MultiCharts +1 minúta (razí bar časom zatvorenia), pre Tester ostáva | inak by seansy sedeli o bar vedľa |
| **cena ×1000** na niektorých dňoch (US500 2015–2019) | `--fix-scale`; nástroj to nahlási vždy, aj keď neopravuje | jeden zlý deň zhodí ATR aj zóny |
| **objem v lotoch** (0.01) | `round(vol × --volume-scale)`, predvolene ×100 | QuoteManager berie len celé číslo a väčšina barov by sa zaokrúhlila na nulu |

Objem Dukascopy je len tickový (loty klientov), nie burzový obrat — inštrument má
`has_real_volume=False` a `useVolumeFilter` treba nechať vypnutý.

### Nový symbol

Stačí ho pomenovať a povedať hodnotu bodu — **Big Point Value**, ako ju má symbol
v QuoteManageri (inak by sizing v Testeri a v MultiCharts nebol ten istý):

```bash
./dukas-import.sh ~/dukas/EURUSD_M1.csv --symbol EURUSD --point-value 100000 --tick 0.00001
```

Príkaz dopíše riadok do [`tradebot/core/instruments_dukascopy.json`](../tradebot/core/instruments_dukascopy.json)
(odtiaľ ho vidí webapp, emulátor aj MultiCharts študia) a vyrobí dáta. Oboje commitni.

**Profil sa k tomu nevyrába.** Prahy v cenových bodoch platia len na podklade s podobnou
mierkou pohybu, takže skopírovať ich z NAS100 na EURUSD (cena 1,08) alebo na kakao je
nezmysel — a profil, ktorý vyzerá hotovo, sa nezmyslu ťažšie všimne než jeho neprítomnosti.
Prvý beh na novom symbole preto choď bez `--profile` (Pine defaulty; inštrument si Tester
nájde podľa páru) a veľkostné polia zadaj v jednotke `atr`
(`--set minImbSizePoints=0.5@atr`), rovnako ako pri ETH. Keď z toho vypadne niečo, čo drží,
ulož si to tlačidlom **Uložiť ako profil**.

Bez `--point-value` príkaz neznámy symbol odmietne a vypíše, čo mu chýba — radšej chyba
než ticho zlý sizing.

### Prečo Dukascopy nejde cez Freqtrade

CFD nie sú burza v ccxt, takže Freqtrade ich nevezme. Webapp má preto vlastnú „burzu"
**MultiCharts**: beh nejde cez Freqtrade, ale cez emulátor MultiCharts — ten istý
`MCRunner`, ktorý beží v študii. Výsledok má rovnaký tvar ako Freqtrade beh a história
ich nerozlišuje (`result.engine` je `multicharts-emulator`). Podrobne:
[MULTICHARTS.md](MULTICHARTS.md).

```bash
PY -m tester.webapp.cli run --profile docs/profily_archiv/ibs/nas100_dukas_3m.json \
   --pair NAS100/USD --timerange 20250106-20250201 --fee 0 --note "NAS100 emulator, januar"
```

Forex a futures z Dukascopy sa na tejto burze nelíšia: všetko sú CFD s longmi, shortmi aj
pákou (typ `futures`); líšia sa len inštrumentom (tick, hodnota bodu, mena) a profilom.
Spread v dátach nie je (bid strana), počíta sa cez poplatok ako percento z nominálu.

Cez Freqtrade (burza **Tester**) idú tie isté symboly tiež — ako lineárny swap
s `contractSize` = hodnota bodu, takže aj tam sú shorty, páka a peniaze v mene účtu
([FREQTRADE.md §G](FREQTRADE.md)). Referenciou pre MultiCharts ostáva emulátor.

### Peniaze obchodu a hodnota bodu

Hodnota bodu (`point_value`, v QuoteManageri Big Point Value) je mena účtu za pohyb ceny
o 1,0 na jeden kus: MNQ 2, zlato 100, WTI 1000, NGAS 10 000, kakao 10, káva 375, forex lot
100 000, krypto a NAS100 CFD 1. Všetky peniaze obchodu ju nesú, a to **na jednom mieste**,
[`tradebot/core/money.py`](../tradebot/core/money.py) — emulátor, normalizácia Freqtrade
výsledku, súhrn behu, Monte Carlo, analytika, portfólio aj prop:

| veličina | vzorec |
|---|---|
| nominál vstupu / výstupu | `open_rate × amount × pv`, `close_rate × amount × pv` |
| objem | nominál vstupu + nominál výstupu |
| hrubý zisk | `(close_rate − open_rate) × smer × amount × pv` |
| poplatky | nominál vstupu × `fee_open` + nominál výstupu × `fee_close` |
| čistý zisk (`profit_abs`) | hrubý zisk − poplatky (+ funding, na burze Tester 0) |
| break-even poplatok | hrubý zisk / objem × 100 (% na stranu) |
| max drawdown | od vrcholu kumulatívneho PnL (začína na 0); % voči zostatku na tom vrchole — ako Freqtrade `max_drawdown_account` |

V `trades.json` je `amount` **počet kusov enginu** (kontrakty, loty, mince) a `point_value`
je v každom zázname výslovne. Freqtrade si interne drží množstvo v základnej mene
(`kusy × contractSize`); `result_from_zip` ho pri uložení vydelí späť, takže ten istý obchod
má v oboch enginoch ten istý záznam aj tie isté peniaze. Náklad v tickoch
(`InstrumentSpec.cost_pct`) je percento z ceny a v peniazoch vyjde `ticky × tick × pv × kusy`.

Behy spred tejto definície (audit A1, 2026-09-17) `point_value` v zázname nemajú — to
neznamená 1: čítanie histórie ju doplní z inštrumentu páru. Uložené súhrny prepočíta
`PY -m tester.webapp.cli recompute` (bez `--write` len vypíše, čo by sa zmenilo; staré
Freqtrade CFD behy označí na zopakovanie, lebo spot zahodil shorty).

---

## B3. Databento: CME futures po kontraktoch → front-month

Export z Databento (dataset `GLBX.MDP3` = CME Globex, schéma `ohlcv-1m`, rodičovský
symbol `MNQ.FUT`) je **každý kontrakt zvlášť** (MNQM9, MNQU9, …) plus kalendárne spready
(MNQM9-MNQU9). Čas je UTC, **začiatok** minúty, ceny v bodoch, objem v kontraktoch:

```
ts_event,rtype,publisher_id,instrument_id,open,high,low,close,volume,symbol
2026-09-10T23:59:00.000000000Z,33,1,42004800,29066.00,29067.00,29062.25,29064.75,889,MNQU6
```

Bary sú len tam, kde sa obchodovalo — žiadna vypchávka. Vedľa CSV býva `condition.json`
(dostupnosť po dňoch, `degraded` sa vypíše, nič sa s tým nerobí). Jeden export môže niesť
viac koreňov naraz (`MNQ.FUT` + `MYM.FUT`); import sa pustí raz pre každý `--symbol`.

Importér číta **CSV**. Export v binárnom formáte (`*.ohlcv-1m.dbn.zst`, voľba `encoding: dbn`
v `metadata.json`) treba najprv prepísať knižnicou `databento` (nie je v `.venv`, stačí
`pip install --target <dočasný adresár> databento`): `DBNStore.from_file(...).to_df(price_type="float",
map_symbols=True)` a `to_csv` so stĺpcami ako vyššie (`ts_event` v tvare ISO UTC), `condition.json` vedľa.

```powershell
.\bento-import.ps1 C:\bento\glbx-mdp3-20100606-20260910.ohlcv-1m.csv --symbol MNQ
```
```bash
./bento-import.sh ~/bento/glbx-mdp3-20100606-20260910.ohlcv-1m.csv --symbol MNQ
```

Import (`tester.bento_import`) robí:

1. **Vyhodí spready** (symbol s pomlčkou) — majú nulové aj záporné ceny, nie sú trh.
2. **Front-month podľa denného objemu.** Každý UTC deň patrí kontraktu s najväčším
   objemom; roll ide len dopredu. Na MNQ vychádza vždy v pondelok týždeň pred
   expiráciou (marec, jún, september, december). Dni rollov sú v `<stem>-1m.rolls.json`
   vedľa ročných súborov v archíve.
3. **Bez back-adjustmentu.** Pri rolle je v rade skok (rozdiel kontraktov, desiatky bodov).
   Stratégie sú intradenné a zavierajú na konci seansy, signály sa počítajú v rámci dňa;
   pozíciu držanú cez deň rollu by skok zasiahol — deň rollu je v `rolls.json`.
   Od SMERNICE V2 (U5) nesie `rolls.json` aj `from` (starý kontrakt) a `jump` = close nového / close starého v poslednej
   spoločnej minúte pred rollom (`python -m tester.bento_import <export> --symbol ES --rolls-only` ho dopočíta bez zmeny
   archívu). Stratégie, ktoré čítajú predošlú seansu (`StrategySpec.prior_session`), emulátor nenechá vstúpiť v deň
   rollu a 1 seansu po ňom (`--skip-roll auto`, `tradebot.core.rolls`). Kontrola prepínania: `python -m tester.rolls_check`.
   Prepínač `cli run --roll-adjust off|on` (od 16. 12. 2026 predvolene `on`, hypotéza drží režim svojho prvého pokusu)
   zapína back-adjust pomerom (U5.2): stratégia s príznakom
   `roll_adjusted` dostane skok `jump` na bare s rollom a ordery ostávajú na surovom rade; čakajúci vstup zo starého
   kontraktu emulátor na prvom bare nového zruší. Výnimka je pozícia držaná cez roll (úloha 8 U5.2, `roll_held`): SL
   a TP sa prenásobia skokom a výstup sa zapíše v mierke starého kontraktu (cena / súčin skokov), podrobne `U52_NAVRH.md`.
   Príznak majú `tks`,
   `voltbreak`, `onbiasorb`, `sigma`, `orb15`, `noa`, `nyva`,
   `vwapadx`, `mtkzone`, `gap`, `nocpon`, `tmr`, `svp`, `varev`, `asiasweep`, `nakedpoc`, `ivb`, `mag7`
   a `silverbullet` s kópiami; zoznam a postup: `docs/audity/2026-11-27-smernica-v2/U52_NAVRH.md`.
4. Čas baru ostáva časom otvorenia (UTC); objem je **burzový**, inštrument má
   `has_real_volume=True` a objemový filter má na ňom zmysel (na Dukascopy nie).

Zvyšok je rovnaký ako pri Dukascopy: ročné feathery do `data/archive/tester/databento/futures/`,
merge, dopočet TF, ASCII pre QuoteManager. Symbol musí byť v
`tradebot/core/instruments_databento.json` (tick, hodnota bodu, náklad v tickoch; MNQ:
tick 0,25, bod 2 $, náklad 1,5 ticku = pol spreadu a provízia). V Testeri je to pár
`MNQ/USD` (v ponuke `MNQ`) na „burze" MultiCharts, beh ide emulátorom. Prahy v bodoch
z NAS100 profilov sedia 1:1 (ten istý podklad), ale tick a hodnota bodu sú iné — sizing
v dolároch preto nie je ten istý.

V archíve sú `MNQ` (2019–), `MGC`, `ES`, `6E` (2010–) a `MYM` (Micro Dow, 6/2019–; tick 1 bod
= 0,5 $). MYM je riedšie likvidný: v noci (17–01 CT) chýbajú minúty bez obchodu, seansa
New York je plná.

Prepínače: `--from` / `--to`, `--archive`, `--no-merge`.

## B5. Databento: tickové obchody (time & sales) po mesiacoch

Okrem 1m sviečok archív nesie aj **jednotlivé obchody** — na order flow (delta, footprint,
objem podľa agresora), ktorý zo sviečok nevidno. Dnes NQ (E-mini Nasdaq-100) 2. 11. 2025 – 28. 8. 2026,
80,5 mil. obchodov. Celé leží v roku A, takže podľa SMERNICE V2 slúži len na negatívnu kontrolu, nie na hľadanie.

```
data/archive/tester/databento/ticks/
    NQ_USD-trades.2025-11.feather     43 MB   jeden mesiac UTC, ~8 mil. riadkov
    ...
    NQ_USD-trades.contracts.json              instrument_id → kontrakt, rozsah kontraktov, rolovania
```

| stĺpec | typ | význam |
|---|---|---|
| `date` | timestamp[ns, UTC] | čas obchodu na burze (`ts_event`) |
| `price` | float64 | cena v bodoch |
| `size` | uint32 | kontrakty |
| `side` | int8 | agresor: `+1` kúpil (zobral ask), `-1` predal, `0` neznámy |
| `contract` | category | kontrakt (`NQZ5`); rada je front-month bez back-adjustmentu |

**Po mesiacoch, nie po rokoch:** rok NQ by mal ~480 MB a GitHub berie súbor najviac 100 MB. Uzavretý mesiac
sa nezmení, takže v histórii je raz — ten istý dôvod ako ročné sviečky. Mesačnú príponu `data_archive merge`
neberie: ticky sa do `data/tester/` nekopírujú, čítajú sa priamo z archívu (`tradebot.core.ticks.read_ticks`,
voliteľne len niektoré stĺpce a úsek `[start, end)`). Feather je zstd (polovica veľkosti oproti lz4, mesiac sa
načíta za ~0,1 s).

```bash
PY -m tester.bento_trades_import ~/Downloads/NQ_L1 --symbol NQ      # adresár alebo súbory *.csv(.zst)
```

Vstup je Databento `GLBX.MDP3`, schéma `trades`, kontinuálny symbol (front-month vyberá Databento, v súbore
je naraz jeden kontrakt; NQ prepína deň po rolle MNQ v `MNQ_USD-1m.rolls.json`). Symbol v CSV nie je, len
`instrument_id`: importér mu priradí kontrakt podľa najbližšej expirácie (tretí piatok cyklu `--cycle HMUZ`)
po poslednom obchode, kontrakty musia ísť po sebe (inak `--contract ID=SYMBOL`). Opakovaný import mesiac
neprepíše, ak sa obsah nezmenil; súbor, ktorý pokrýva len časť mesiaca, nahradí len svoj časový úsek.
Surové `*.csv.zst` (2,3 GB) do repozitára nejdú; `zstandard` musí byť v `.venv`.
Kontrola proti sviečkam: 1m close z tickov NQ a MNQ sa v seanse líši o medián 1 tick.

## B4. IBKR: americké akcie (Mag7), 1m TRADES len RTH

Export historických barov z Interactive Brokers (TWS API `reqHistoricalData`,
`whatToShow=TRADES`, `useRTH=1`, `1 min`), jeden symbol na súbor, meno začína symbolom.
Import berie oba tvary, v akých to chodí:

* **zlúčený** `AAPL_m1_2019_20261003.parquet` (alebo `.csv.gz`) — `dt` s časovou zónou
  New York, `open, high, low, close, volume`;
* **surové 2-mesačné bloky** `AAPL_201901_201903.parquet` + záplaty začiatkov blokov
  (`min1_patch/`) — `dt` naivný čas New York, ceny `o, h, l, c`. Bloky sa prekrývajú,
  duplicitné časy sa zlúčia (rozdielny obsah sa hlási ako konflikt).

```powershell
.\ibkr-import.ps1 C:\mag7\merged
```
```bash
./ibkr-import.sh ~/mag7/merged
./ibkr-import.sh ~/mag7/min1 ~/mag7/min1_patch --symbol NVDA   # zo surových blokov
```

Import (`tester.ibkr_import`) robí:

1. **Čas New York → UTC** (naivný čas sa lokalizuje cez `America/New_York`;
   nejednoznačný čas je chyba). RTH 9:30–16:00 ET je v UTC v zime 14:30–21:00,
   v lete 13:30–20:00 — session filter profilu treba nastaviť podľa toho.
2. **Vyhodí vypchávku**: minútu bez obchodu IBKR vyplní plochým barom s objemom 0
   a cenou predošlého close. Rada má bary len tam, kde sa obchodovalo (ako Databento).
3. Bar s nezmyselným OHLC do rady nejde, jeden čas je jeden bar.
4. **Len hlási**: bary mimo RTH a cez víkend, ceny mimo mriežky ticku, najväčší skok
   medzi dňami (nad 35 % varuje — neupravený split).

Vlastnosti dát, ktoré import nemení:

* **Split-adjusted, zaokrúhlené na centy.** IBKR históriu po splite prepočíta, takže
  pred splitom je cena hrubšia, než sa obchodovala: NVDA 2019 (pred 4:1 a 10:1) má
  tick 0,01 = 0,23 % ceny a 54 % plochých 1m barov; v 2024+ je to 0,005 %. Prahy
  v bodoch sú preto naprieč rokmi nesúmerné — skoré roky NVDA/TSLA berte s rezervou.
* **Dividendy nie sú v cenách** (pre intradenné stratégie jedno).
* **Objem** je v akciách, burzový (TRADES), prepočítaný splitom → `has_real_volume=True`.
* Spread v TRADES baroch nie je; náklad v registri je odhad (1 tick = 0,01 $ na stranu:
  pol centového spreadu + provízia IBKR).

Symbol musí byť v `tradebot/core/instruments_ibkr.json` (tick 0,01, bod 1 $ = 1 akcia,
náklad v tickoch). Trh je `futures` len v zmysle „dá sa shortovať a páčiť" (maržový
účet) — na spote by Tester shorty odmietol. V Testeri je to pár `AAPL/USD` (v ponuke
`AAPL`) na „burze" MultiCharts, beh ide emulátorom. Ročné feathery sú v
`data/archive/tester/ibkr/futures/`.

Prepínače: `--symbol` (opakovateľný), `--from` / `--to`, `--archive`, `--no-merge`.

## B2. ASCII pre QuoteManager (MultiCharts)

MultiCharts si sviečky nesťahuje — nakŕmi sa cez QuoteManager z ASCII súboru. Ten sa robí
**zo skladu sviečok**, nie zo surového exportu, takže v MultiCharts je presne to, na čom
bežali backtesty:

```bash
PY -m tester.quotemanager                     # čo treba a ešte nie je (Dukascopy symboly)
PY -m tester.quotemanager --all               # aj krypto — MultiCharts vie testovať aj to
PY -m tester.quotemanager --symbol NAS100 --force
PY -m tester.quotemanager --status
```

Výstup je `data/quotemanager/<zdroj>/<PÁR>-1m.csv` s hlavičkou
`Date,Time,Open,High,Low,Close,Volume`, časom **zatvorenia** baru (+1 minúta oproti skladu,
konvencia MultiCharts) a objemom ako celé číslo (`round(vol × 100)`; QuoteManager desatiny
neberie). Import v QuoteManageri má časové pásmo súboru **GMT**.

Webapp si pri štarte vyrobí, čo chýba: predvolene len Dukascopy symboly (`TRADEBOT_QUOTEMANAGER=all`
aj krypto, `=off` nič) — celý export BTC 1m má cez 200 MB, preto sa nerobí nasilu.

---

## C. Rýchla kontrola dát bez webapp aj bez MultiCharts

```bash
PY -m tester.compare.scan_zones  --exchange binance          # aké zóny by vznikli
PY -m tester.compare.scan_trades --exchange binance          # celý STATE 0-5 + ordre
PY -m tester.compare.scan_trades --csv C:/dukas/NAS100_M1_10Y.csv \
    --profile docs/profily_archiv/ibs/nas100_dukas_3m.json --from 2025-01-01 --to 2025-01-31
```

`--csv` číta surový Dukascopy export (vypchávku zahodí rovnako ako import), graf aj
detekčný TF skladá z 1m v pamäti a vyplnenie rozhoduje po 1m sviečkach. Fill model je
naivný a poplatky nepočíta — je to na porovnanie zoznamu obchodov so študiou
v MultiCharts, nie na PnL.

---

## D. Živé dáta: sviečky a obchody zo stratégií, ktoré bežali naživo

Stratégie nasadené v NinjaTraderi a MetaTraderi 5 posielajú cez live telemetriu ([LIVE.md](LIVE.md)) bary
grafu, **1m bary symbolu** (`m1`, nezávisle od TF grafu, po štarte aj 3 dni späť) a vyplnenia u brokera.
**Drží ich hub** (plugin `livedata`, [HUB.md „Pluginy“](HUB.md)): `tester.livedata` prepisuje jeho sklad
telemetrie (`live.sqlite`) do stromu v tvare `data/live/` — **oddelene od stiahnutých dát**: nič odtiaľ nejde
do `data/` ani do `data/archive/` a stiahnuté sa tým nikdy neprepíše.

```
data/live/candles/<platforma>/<symbol>/1m-<YYYY-MM>.feather    z `m1` (stĺpce ako Freqtrade: date UTC, OHLCV)
data/live/candles/<platforma>/<symbol>/<tf>-<YYYY-MM>.feather  bary grafu z `bar` (aj staršie behy bez `m1`)
data/live/spread/<platforma>/<symbol>/<YYYY-MM>.feather         spread minút z `m1` (date UTC, spread, spread_avg, spread_max v cene)
data/live/trades/<inštancia>/<YYYY-MM>.feather                 obchody u brokera s profilom behu (mesiac zatvorenia)
data/live/instances/<inštancia>.json                           platforma, účet, symbol, TF, behy, config profilov
```

**Skutočný spread u brokera** (`spread/`): MT5 EA ho píše k `m1` zo sviečky brokera (`MqlRates.spread` × point,
aj 3 dni predhistórie) a naživo z tikov (priemer a maximum ask − bid za minútu). NinjaTrader AddOn ho píše z L1
kotácií. Minúta, ktorá v súbore už je, sa neprepíše, len sa doplnia chýbajúce stĺpce. Celú históriu tikov brokera
(SMERNICA V2 U3) vyexportuje skript MT5 `TradeBotSpreadExport` a spracuje `python -m tester.spread history` (p50 / p75 / p95
po oknách New Yorku, do `docs/merania/<dátum>-cfd-spread.md`). `python -m tester.spread
report --platform mt5 --symbol US100.cash [--json …]` z neho spraví rozdelenie po hodinách dňa (New York) a pri
správach z kalendára SPRÁV (±5 min). Výstup `--json` je vstup pre spread v emulátore.

| kde | čo | kto píše |
|---|---|---|
| hub `hub_data/plugins/livedata/data_live/` | všetko, každých 5 min zo `live.sqlite` | plugin `livedata` |
| repozitár `data/live/` (v gite) | **uzavreté mesiace** — push raz za mesiac, od `push_day`. dňa (2.) | plugin `livedata`, vlastný klon |
| webapp `tester/live/data_live_hub/` (gitignored) | čo hub ešte nepushol: bežiaci mesiac, mesiac pred pushom | webapp z hubu (`sync_hub`) |

- Mesiac na súbor: uzavretý mesiac sa už nemení, takže jeho blob je v gite raz. Neskoro doručené dáta za už
  pushnutý mesiac (agent bol offline) pushne hub pri ďalšom kole znova; commit vznikne len pri zmene obsahu.
- Viac inštancií na tom istom symbole sa zlúči podľa času; čo už v súbore je, **vyhráva** (bar po reštarte
  sa zopakuje pri prehrávaní predhistórie). Obchody a behy, ktoré zo skladu vypadnú, v súboroch ostanú.
- Behy zo Strategy Testera / Analyzera (`hello.tester`) sa vynechajú.
- **Webapp** číta `data/live/` z gitu (po Pull) a každých 5 minút si od hubu stiahne súbory, ktorých obsah
  v gite ešte nie je (`GET /api/plugins/livedata/files`). Čítanie dá oba korene dokopy, súbor z hubu má
  prednosť. Stiahnutý súbor zmaže až vtedy, keď ho má git s tým istým obsahom — medzi pushom hubu a Pull
  nič nechýba. Webapp `data/live/` **nepushuje** (Push vo webapp ho nechá tak). Bez hubu webapp exportuje
  vlastné zrkadlo do `tester/live/data_live_hub/` (`TRADEBOT_LIVE_EXPORT=0` to vypne).

```bash
PY -m tester.livedata sync        # webapp: z hubu, čo ešte nie je v gite
PY -m tester.livedata status      # inštancie, obchody, rozsah sviečok (git + hub)
PY -m tester.livedata export --mirror <sklad> --root <adresár>   # sklad telemetrie -> strom data/live
PY -m tester.livesim <inštancia> --pair MNQ/USD   # hranica, zdroje sviečok, simulácia vs. naživo
```

**Spojenie so stiahnutými dátami** robí až čítanie (`tester.livesim`, karta Diverzifikácia → Živé behy).
Hranica je začiatok prvého živého behu s profilom; po baroch TF grafu platí:

| | 1. | 2. | 3. | 4. |
|---|---|---|---|---|
| pred hranicou | stiahnuté 1m | úplné živé 1m | živý bar grafu | neúplné živé 1m |
| za hranicou | úplné živé 1m | živý bar grafu | stiahnuté 1m | neúplné živé 1m |

Zdroje sa v jednom bare grafu nemiešajú (objem ani 1m detail by inak nesedeli). Živý 1m košík je **úplný**,
keď má všetky minúty baru grafu — neúplný (výpadok spojenia, 2 z 5 minút) neprebije úplný bar grafu. Kde živý beh nemá 1m
(staršie verzie adaptérov), simulácia ide po baroch grafu bez 1m detailu a stránka to povie. Trh stiahnutých
dát sa vyberie podľa symbolu živého behu (`US100.cash` → `NAS100/USD` z Dukascopy, `MNQ` → `MNQ/USD`
z Databento), inak pár nastavenia. Vyšší TF sa skladá výhradne cez `tradebot/core/candles.py`.

