# TradeBot — stratégie z TradingView a videí do Pythonu a C#, backtest aj obchod naživo

Repozitár sú **dva celky**:

| | čo to je | kde |
|---|---|---|
| **TradeBot** | produkt, ktorý obchoduje: generické jadro, registry stratégií a tenké adaptéry — **Freqtrade** (krypto), **MultiCharts** (Python študia), **NinjaTrader 8** a **MetaTrader 5** (stratégie s jadrom v C#). Runtime je v Pythone aj v C# (`tradebot/core/`, `tradebot/core/ports/csharp/`) a C# verzia stratégie leží pri Python predlohe (`strategies/<key>/ports/csharp/`); jadro ani adaptéry nepoznajú stratégiu menom — všetko ide cez `StrategySpec`. | [`tradebot/`](tradebot) |
| **TradeBot Tester** | čím sa to skúša: dáta, backtesty do zdieľanej histórie, webová aplikácia, analytika a smernica testovania, porovnania platforiem, **hub** na počítanie na viac strojoch a **Live** karta s telemetriou bežiacich stratégií. | [`tester/`](tester) |

Závislosť ide jedným smerom — Tester importuje `tradebot`, produkt o Testeri nevie.

```
TradingView / video / zadanie ──► tradebot/strategies/<key>  (Python predloha)
                                         │  parita bar po bare
                                         ▼
                                  tradebot/strategies/<key>/ports/csharp  (C# 5, runtime v core/ports/csharp)
                                         │
              ┌──────────────────────────┼───────────────────────────┐
         NinjaTrader 8             MetaTrader 5 (EA)          Freqtrade / webapp (most)
              └──────── telemetria (spool) ──► hub ──► webapp, karta Live ───┘
```

---

## Stratégie

Úplný zoznam s popisom a počtom parametrov: [docs/STRATEGIE.md](docs/STRATEGIE.md); ako sa pridáva ďalšia,
kontrakt enginu a definícia hotového tamtiež. Nová stratégia je len adresár `tradebot/strategies/<key>/`
(registry ju nájde samo, obaly pre platformy sú v jej `platforms/`). Webapp ich triedi podľa trhu a typu, ktoré
si stratégia píše sama v `SPEC` (`web_market`, `style`). Tabuľku nižšie vyrába `python -m tradebot.strategies.tables`:

<!-- strategie:start -->
V registry je **221 stratégií** (vrátane C# prepisov a ich EOD kópií pre prop účty).

| trh | trendové | skalpovacie | rangeové | **LIVE** (C# jadro → NT8, MT5) |
|---|---|---|---|---|
| **NASDAQ** (MNQ, NAS100) | `aosabsorb` `aosadx` `aosapt` `aosasia` `aosatrexp` `aosatrpull` `aoscandle` `aoscorrdiv` `aoscvd` `aosdeltadiv` `aosdonchian` `aosdoubletop` `aosema` `aosengulf` `aoseuronight` `aosexhaust` `aosfibo` `aosfirsthalf` `aosfvgpull` `aosfvgrev` `aosgapfill` `aosgapgo` `aosgapretest` `aosinside` `aoskeltner` `aoslondon` `aosmacddiv` `aosmomentum` `aosnr4` `aosnr7` `aosnvdalead` `aosnyrev` `aosopenvol` `aosorb` `aosovernight` `aosovngap` `aosovnrev` `aospairs` `aospowerhour` `aosrelstr` `aosrestofday` `aosretest` `aosroc` `aosrsi` `aosrsidiv` `aossar` `aossqueeze` `aosstacked` `aossupertrend` `aostriple` `aostsmom` `aosvolexh` `aosvolorb` `aosvolume` `aosvwap` `aosvwappull` `breakout` `dailyopen` `demo_breakout` `ema821` `fibo` `flashorb` `ivb` `jss` `mag7` `mtkemas` `nb` `noa` `nocpon` `nyrange` `onbiasorb` `orb` `orb15` `orbgap` `range` `sigma` `structure` `tks` `trendlines` `voltbreak` `vwapadx` `vwapop` `vwaporb` | `fvgpolarity` `ibs` `ibsentry` `ibsfvg` `ibszones` `m2mnq` `mtkzone` `nqprec` `silverbullet` | `aosbbrev` `aosrangesweep` `aosrsirev` `aosvwapdev` `aoszscore` `crt` `divergence` `fpc` `gap` `liquidity` `lliq` `nakedpoc` `percoco` `sdzone` `svp` `sweepengulf` `sweepfvg` `tmr` `varev` `vwapdrift` `wpr` | `ibsentrynet` `ibsentryneteod` `ibsnet` `mtkemasnet` `mtkzonenet` `noanet` `noaneteod` `onbiasorbnet` `orb15net` `orbnet` `sigmanet` `tksnet` `tksneteod` `voltbreaknet` `vwapadxnet` `vwapadxneteod` `vwaporbnet` `vwaporbneteod` `wprnet` |
| **ZLATO** (MGC) | `fibomgc` `flashorbmgc` `ivbmgc` `mtkemasmgc` `mtkorb` `noamgc` `orb15mgc` `sigmamgc` `spravy` `tksmgc` | `fvgpolaritymgc` `ibsentrymgc` `m2mgc` `nqprecmgc` `scalp3mamgc` | `lliqmgc` `tmrmgc` `wprmgc` | `fibomgcnet` `mtkemasmgcnet` `mtkorbnet` `noamgcnet` `sigmamgcnet` `spravynet` `tksmgcnet` |
| **S&P 500** (ES) | `flashorbes` `ivbes` `mtkemases` `noaes` `nyvaes` `orb15es` `sigmaes` `tkses` | `ibsentryes` `m2` `nqpreces` | `lliqes` `tmres` `wpres` | `ibsentryesnet` `mtkemasesnet` `noaesnet` `nyvaesnet` `tksesnet` |
| **DOW** (MYM) | `mtkemasmym` `noamym` `nocponmym` `sigmamym` `tksmym` | `ibsentrymym` | `lliqmym` `sweepengulfmym` `tmrmym` `wprmym` | `ibsentrymymnet` `mtkemasmymnet` `noamymnet` `sigmamymnet` `tksmymnet` `wprmymnet` |
| **BTC** (BTCUSDT.P) | `dailyopenbtc` `flashorbbtc` `mtkemasbtc` `noabtc` `onbiasorbbtc` `rangebtc` `tksbtc` | `silverbulletbtc` | `sweepengulfbtc` `tmrbtc` | `mtkemasbtcnet` `noabtcnet` `tksbtcnet` |
| **EURUSD** (6E) | `spravyeur` `tkseur` | `ibsentryeur` `m2eur` `mtkzoneeur` `scalp3ma` `silverbulleteur` | `asiasweep` `asiasweepeur` `lliqeur` `sdeur` `sweepengulfeur` `wpreur` | `sdeurnet` `spravyeurnet` `tkseurnet` |
<!-- strategie:end -->

Staré kľúče `ibsninja`, `orbninja` a
`trendline` sú aliasy (`tradebot.strategies.ALIASES`), história sa neprepisuje.

Každá stratégia sa píše **pre oba Python enginy** (Freqtrade aj emulátor MultiCharts) a má
vlastnú základnú analytiku s posudkom (`tradebot/strategies/<key>/docs/ANALYTIKA.md`,
[docs/ANALYTIKA.md](docs/ANALYTIKA.md)). Do **LIVE** ide stratégia prepisom do C# jadra,
ktorý musí s Python predlohou sedieť bar po bare ([docs/NINJATRADER.md](docs/NINJATRADER.md)).

---

## Rýchly štart

### Tester — webová aplikácia

**macOS jedným príkazom** (doinštaluje Homebrew, Python, TA-Lib, spýta sa kam klonovať
a aké meno testera použiť, postaví prostredie, zloží dáta, dá spúšťač na Plochu):

```bash
curl -fsSL https://raw.githubusercontent.com/materko/imbalance_strategy/main/install-macos.sh | bash
```

**Inak** potrebuješ Python 3.11+ (64-bit) a git; na macOS ešte `brew install ta-lib`. Prvé
spustenie postaví prostredie (~10 min) a otvorí prehliadač na http://127.0.0.1:8765.

```powershell
.\webapp.ps1        # Windows (alebo dvojklik na webapp.cmd)
```
```bash
./webapp.sh         # macOS / Linux
```

Prvá karta **Stratégie** je katalóg: každá stratégia s profilmi (repozitár / vlastné), stavom zo smernice
(register, §13) a najlepším behom z histórie. Vo webapp vyberieš stratégiu (podľa trhu a typu), nastavíš parametre, pár a obdobie,
spustíš backtest a vidíš výsledky, graf výnosnosti, graf páru so všetkým, čo engine
nakreslil, a zoznam obchodov. Ďalej sweep, hyperopt, analytika, diverzifikácia (aj živých behov),
karta **Hub** (výpočty na iných strojoch) a **Live** (bežiace stratégie v NT8 / MT5).
História behov sa zdieľa cez git a hľadá sa v nej podľa parametrov.
Podrobne: [docs/WEBAPP.md](docs/WEBAPP.md), z príkazového riadku [tester/AI_TESTING.md](tester/AI_TESTING.md).

### Vývojár — venv, testy, backtest z príkazového riadku

```powershell
.\deploy\freqtrade\scripts\setup.ps1             # .venv + freqtrade + tradebot (Windows)
.venv\Scripts\python.exe -m tester.webapp.cli run --strategy ibs --note "čo testujem"
```
```bash
./deploy/freqtrade/scripts/setup.sh              # macOS / Linux
.venv/bin/python -m pytest -q                    # ~4000 testov vrátane golden a C# parity
python -m tradebot.adapters.csharp.build --force # preklad C# jadra (csc.exe / Mono)
```

Pred pushom musí prejsť lint z [`.github/workflows/lint.yml`](.github/workflows/lint.yml):
`ruff check .`, ESLint skriptov webapp a preklad C# jadra.

### Dáta

Archív sviečok je po rokoch v [`data/archive/tester/`](data/archive/tester), len oficiálne
timeframy zdrojov; vyššie TF si Tester dopočíta z 1m sám
([`tester/timeframes.json`](tester/timeframes.json)):

| zdroj | čo | importér |
|---|---|---|
| Binance, Coinbase | BTC, ETH — futures perpetuály aj spot | sťahuje Freqtrade |
| Databento | CME futures `MNQ`, `MGC`, `ES`, `6E`, `MYM` — front-month podľa objemu | `./bento-import.sh` · `.\bento-import.ps1` |
| Databento ticky | tickové obchody `NQ` s agresorom (11/2025 – 8/2026), po mesiacoch v `databento/ticks/` ([DATA.md §B5](docs/DATA.md)) | `python -m tester.bento_trades_import` |
| Dukascopy | CFD: indexy (NAS100, US500, DJ30, DAX, JP225), forex, zlato, komodity | `./dukas-import.sh` · `.\dukas-import.ps1` |
| IBKR | americké akcie Mag7, 1m RTH | `./ibkr-import.sh` · `.\ibkr-import.ps1` |

Sviečky a obchody stratégií naživo drží hub a uzavreté mesiace pushne do `data/live/`.
Celá cesta dát: [docs/DATA.md](docs/DATA.md), [docs/ARCHITEKTURA.md](docs/ARCHITEKTURA.md).

---

## Rozcestník dokumentácie

| chcem… | kam |
|---|---|
| spúšťať backtesty, pozerať a zdieľať históriu | [docs/WEBAPP.md](docs/WEBAPP.md) |
| testovať z CLI (aj pre AI) | [tester/AI_TESTING.md](tester/AI_TESTING.md) |
| volať webapp zo skriptu alebo z AI | [docs/API.md](docs/API.md) |
| pridať ďalšiu stratégiu, zoznam stratégií | [docs/STRATEGIE.md](docs/STRATEGIE.md) |
| vedieť, čo smie meniť tester a čo je aplikácia (zóny, vetvy `tester/<meno>`) | [docs/ZONY.md](docs/ZONY.md) |
| vedieť, kedy stratégia prešla (smernica testovania V2, platí od 27. 11. 2026) | [docs/SMERNICA_TESTOVANIA.md](docs/SMERNICA_TESTOVANIA.md) |
| zapísať hypotézu a pokus, otvoriť trezor, zistiť N a k (register V2) | [docs/REGISTER.md](docs/REGISTER.md) |
| skúmať trhovú udalosť pred stratégiou (výskum udalostí, šablóny, úloha s rozpočtom, návrh hlavičky) | [docs/VYSKUM.md](docs/VYSKUM.md) |
| naprogramovať V2 (zadanie pre vývojára, debata agentov, merania, snímka automatu) | [docs/audity/2026-11-27-smernica-v2/](docs/audity/2026-11-27-smernica-v2/PRECITAJ_MA.md) |
| čo tá stratégia je, v čom je dobrá, kde má chyby | [docs/ANALYTIKA.md](docs/ANALYTIKA.md), [docs/TYPY_STRATEGII.md](docs/TYPY_STRATEGII.md) |
| hľadať parametre (sweep, hyperopt, FreqAI) | [docs/HYPEROPT.md](docs/HYPEROPT.md) |
| krypto: prostredie, backtest, Docker, server | [docs/FREQTRADE.md](docs/FREQTRADE.md) |
| MultiCharts: študia, QuoteManager, emulátor | [docs/MULTICHARTS.md](docs/MULTICHARTS.md) |
| NinjaTrader 8 a C# jadro | [docs/NINJATRADER.md](docs/NINJATRADER.md) |
| MetaTrader 5 nad tým istým C# jadrom | [docs/MT5.md](docs/MT5.md) |
| stratégia v NinjaTraderi, ordery v MT5 | [docs/ROUTING.md](docs/ROUTING.md) |
| čo adaptér NinjaTradera urobí pri poruche brokera (simulátor) | [docs/SIMULATOR_PORUCH.md](docs/SIMULATOR_PORUCH.md) |
| jedny pravidlá životného cyklu orderu pre NT, EA a exekútor | [docs/STAV_ORDERU.md](docs/STAV_ORDERU.md) |
| telemetria bežiacich stratégií (karta Live) | [docs/LIVE.md](docs/LIVE.md) |
| denný stop účtu (−4 %) v MT5 a NinjaTraderi | [docs/DAILY_STOP.md](docs/DAILY_STOP.md) |
| zdieľať trhy medzi NT8 a MT5 (návrh) | [docs/FEED.md](docs/FEED.md) |
| počítať na viac strojoch (hub, agenti, pluginy) | [docs/HUB.md](docs/HUB.md), [deploy/agent/](deploy/agent/README.md) |
| dáta: archív, importy, nový symbol | [docs/DATA.md](docs/DATA.md) |
| štatistika Initial Balance (prvá hodina seansy) ako IB Lab | [docs/INITIAL_BALANCE.md](docs/INITIAL_BALANCE.md) |
| prehľad architektúry a cesty dát | [docs/ARCHITEKTURA.md](docs/ARCHITEKTURA.md), návrh portu [docs/ARCHITECTURE_port.md](docs/ARCHITECTURE_port.md) |
| kde čo beží (venv, Docker, Windows) | [docs/RUNNING.md](docs/RUNNING.md) |
| čo kam patrí v repozitári (adresáre) | [docs/DIRECTORIES.md](docs/DIRECTORIES.md) |
| čísla z meraní | [docs/merania/](docs/merania/README.md) |
| prieskum trhov a stratégií (zlato, S&P 500, videá) | [docs/prieskum/](docs/prieskum/README.md) |

Audity: [lookahead 2026-11-09](docs/audity/AUDIT_lookahead_2026-11-09.md),
[architektúra 2026-11-09](docs/audity/AUDIT_architektura_2026-11-09.md) (nadväzuje na
[2026-10-25](docs/audity/AUDIT_architektura_2026-10-25.md)),
[smerovanie NT → MT5 2026-10-26](docs/audity/AUDIT_routing_2026-10-26.md),
[main 2026-09-17](docs/audity/AUDIT_main_2026-09-17.md), [Pine 2026-09-05](docs/audity/AUDIT_pine_2026-09-05.md).

---

## Mapa repozitára

Koncept, čo kam patrí, a podrobná mapa: [docs/DIRECTORIES.md](docs/DIRECTORIES.md). V skratke:

| | |
|---|---|
| [`tradebot/`](tradebot) | celý produkt — `core/` runtime (Python, prepis do C# v `ports/csharp/`), `strategies/<key>/` jeden sebestačný balík na stratégiu (Python kód, prepisy v `ports/<jazyk>/`, šablóny pre platformy v `platforms/`, profily, dokumenty), `adapters/` (Freqtrade, MultiCharts, most do C#, NinjaTrader, MT5), `live/` telemetria a nasadenie |
| [`tester/`](tester) | Tester — webapp, hub a agenti, analytika, výskum udalostí (`research/`), kalibrácia smernice (`calibration/`), importy dát; jeho dáta v gite: `runs/`, `profiles/`, `archive/`, `sweeps/`, `analytics/` |
| [`deploy/`](deploy), [`docker/`](docker) | čo sa inštaluje do platforiem (Freqtrade, MultiCharts, NinjaTrader, MT5, agent) a kontajnery |
| [`data/`](data) | všetky dáta — v gite `archive/` (sviečky po rokoch zo zdrojov) a `live/` (uzavreté mesiace z naživo), ostatné sa dopočíta lokálne |
| [`docs/`](docs) | príručky naprieč stratégiami; datované v `merania/`, `audity/`, `prieskum/` |
| spúšťače v koreni | `webapp.*`, `dukas-import.*`, `bento-import.*`, `ibkr-import.*`, `install-macos.sh` |

---

## Kde sme (2026-12-16)

- **Kalibrácia smernice (13. 12. 2026, pilot):** `tester/calibration/` overuje na syntetických svetoch so známou výhodou
  (3 rodiny generátorov, 7 druhov výhody, PF 1,00 – 2,00, 150 – 2 000 obchodov), či cesta smernice (ladenie, plató, WF,
  odolnosť, trezor) odlíši výhodu od náhody. Volá produkčné funkcie a prahy cez syntetický runner, nič nezapisuje do
  registra ani trezorov (`python -m tester.calibration plan|run|report`). Metodika a audit vykonania NOA:
  [docs/audity/2026-12-13-kalibracia-smernice/](docs/audity/2026-12-13-kalibracia-smernice/).
- **Výskum udalostí, Etapa 1 až 3 (13. 12. 2026):** `tester/research/` meria reakciu trhu po udalosti z konfigurácie
  JSON na L trhu (Data Guard), porovná ju s kontrolnými vzorkami a zapíše experiment do registra ako udalosť `research`
  ([docs/VYSKUM.md](docs/VYSKUM.md)). Etapa 2 pridala bariéry s 1m rozlíšením, režimy, stabilitu (roky, plató, náklad,
  oneskorenie vstupu), porovnanie trhov, import signálu AOS, 67 šablón a návrh hlavičky. Stratégiu neschvaľuje; prahy
  sú v §19 smernice (súhlas používateľa 13. 12. 2026). Etapa 3 pridala výskumnú úlohu s rozpočtom (`tester/research/tasks/`): AI
  výskumník (relácia Claude Code) navrhuje hypotézy, kód stráži rozpočet a prahy, spúšťa experimenty, píše report
  úlohy a návrhy hlavičiek; `task handoff` dá doplnenú hlavičku do registra bez commitu a bez zadania do automatu.
  Kontrola A → B → C ([docs/audity/2026-12-13-vyskum/](docs/audity/2026-12-13-vyskum/)) opravila 26 nálezov a 7 nálezov
  kontroly; kontrolné vzorky losujú celé zhluky udalostí a smernica má §19 (prahy výskumu, AI výskumník, prechod).
- **Katalóg AOS 001–006 (12. 12. 2026):** porty `nakedpoc` (v2.1, vek POC v hodinách), `aosrsi`, `aosema`, `aosvwap`,
  `aoscandle`, `aosmomentum` (Python, C# až po 🟡); sviečkový a RSI trailing cez časovú sériu stopu
  (`aoscandle/trailing.py`, výnimka z „bez trailingu“). Hypotézy `mnq-aos*` v automate. Webapp: karta **Nové**
  (stratégie pridané za posledný týždeň, filter „🆕 Nové“ v katalógu).
- **Katalóg AOS 007–011 (12. 12. 2026):** `aosdonchian`, `aosorb`, `aossqueeze`, `aosvolume`, `aosroc` nad spoločným
  rámcom `aosdonchian/frame.py` (filtre, stop za sviečku / ATR, trailing za sviečky, BE). AOS 002–011 v automate na
  všetkých trhoch §1 (15m–4h, ORB 5m/15m); výnimka z testu „o sviečku neskôr“ = časť hlavičky „## Výnimka z odolnosti“.
- **Katalóg AOS 012–016 (12. 12. 2026):** `aossupertrend`, `aostriple`, `aosadx`, `aossar`, `aoskeltner` nad rámcom
  `aossupertrend/trend.py` (rámec 007–011 + stop a trailing z indikátora, swing stop, výstup pri strate trendu;
  Pine `ta.supertrend`, `ta.dmi`, `ta.sar` prepísané bar po bare). V automate na všetkých trhoch §1 (15m–4h).
- **Katalóg AOS 022–056 (12. 12. 2026):** 30 stratégií (Reversal, Order Flow z OHLCV, Session & Time, Volatility, Gap,
  Pullback) nad rámcom 007–011, bloky v `aosdonchian/blocks.py`; intermarket 037–041 zatiaľ nie (rámec nemá druhý
  symbol, SOXX a NVDA dáta nemáme). Pole `druh` v `StrategySpec` (`base.DRUHY`) — sekcia **Nové** vo webapp
  zoskupuje stratégie podľa druhu. 180 hypotéz v automate.
- **Katalóg AOS 017–021 (12. 12. 2026):** Mean Reversion `aosbbrev`, `aosrsirev`, `aosvwapdev`, `aosrangesweep`,
  `aoszscore` nad rámcom `aosbbrev/range.py` (filtre ADX / Choppiness / sklon / percentil ATR, cieľ fixovaný pri
  vstupe, výstup na signál modelu, časový výstup). 30 hypotéz v automate.
- **Intermarket AOS 037, 039–041 (12. 12. 2026):** `aosrelstr`, `aosnvdalead`, `aospairs`, `aoscorrdiv`; referenčný trh
  (ES, na ES grafe MNQ; NVDA z IBKR) číta feeder `aosdonchian/ref.py` z 1m skladu, podržaný na poslednej hodnote.
  038 SOXX čaká na dáta. 24 hypotéz v automate.
- **AOS Research 057–062 (12. 12. 2026):** výskumné prototypy podľa štúdií (intradenné momentum, nočný drift, nočná
  reverzia, volatility ORB, time-series momentum) nad rámcom `aosfirsthalf/research.py` (vstup v čase NY, výstup časom,
  bez stopu ako Pine — technický stop 50 R, veľkosť z R = 1,5 ATR). 36 hypotéz v automate s bonusom za zdroj.
- **AOS Average Price Trend Pro 1.0 (12. 12. 2026):** `aosapt` — cross / pullback / momentum cross ceny cez priemer
  (SMA 20 z OHLC/4) na 4h, stop za sviečku a trailing za každú sviečku (rámec `aosdonchian/frame.py`); hypotézy
  `<trh>-aosapt` na 6 trhoch s výnimkou na menej obchodov (používateľ: 30 za rok).

- **Tickové obchody NQ (11. 12. 2026; [docs/DATA.md §B5](docs/DATA.md)):** Databento `trades` 2. 11. 2025 – 28. 8. 2026
  (80,5 mil. obchodov, 380 MB) v `data/archive/tester/databento/ticks/` po mesiacoch, model a čítanie
  `tradebot.core.ticks`, import `tester.bento_trades_import`. Celé v roku A — na order flow, nie na hľadanie.

- **Zóny testerov (9. 12. 2026; [docs/ZONY.md](docs/ZONY.md)):** `tester/zones.json` určuje, čo smie tester meniť
  (stratégie aj s C# portami, smernica, register, profily, behy); platforma a framework sú len pre developera. Kontrola
  `python -m tester.zones`, Action `tester-merge` zlúči vetvu `tester/<meno>` do `main`, git hook `pre-push` a hook
  Claude Code u testera; Push webapp ide pri `"webapp_push": "branch"` do vetvy testera, beh zo zmeneného klonu má ⚠
  (`framework_dirty`) a podklad profilov ZAKLAD je v `zaklad.json` stratégie (`domov.json` zrušený). Pravidlo pre `main`
  na GitHube a prepínač `webapp_push` ešte nie sú zapnuté.
- **Stratégia = len jej adresár (9. 12. 2026):** registry si balíky `tradebot/strategies/<key>/` nájde samo, trh a typ
  pre webapp sú v `SPEC` (`web_market`, `style`; tabuľka `STRATEGIA_TRH_TYP` v `settings.js` zrušená), šablóny pre
  MultiCharts, NinjaTrader 8 a MT5 sú v `platforms/<platforma>/` balíka (z `deploy/` presunuté), shimy pre Freqtrade
  generuje `tester.ftrun` z registry (necommitujú sa) a nový C# port opíše paritu v `parity.json`
  (`test_csharp_parity_packages.py`).
  Tabuľku stratégií v README vyrába `python -m tradebot.strategies.tables`. Je to príprava na oddelenie aplikácie od
  toho, čo menia testeri (stratégie, smernica, dáta).
- **Overnight Bias ORB v C# jadre (7. 12. 2026):** `onbiasorbnet` (prepis `onbiasorb`, `tradebot/strategies/onbiasorb/ports/csharp`)
  po 🟡 v kroku 10 SMERNICE V2 (`legacy-onbiasorb`); parita bar po bare s Pythonom, profil `PRESIEL_SMERNICAMI_Overnight_Bias_ORB_1`
  (ten z kroku 10), šablóny NT8 / MT5 — naživo zatiaľ nenasadená.
- **ORB 15/5 1.0 v C# jadre (7. 12. 2026):** `orb15net` (ten istý `Orb15Engine` ako `mtkorbnet`, `tradebot/strategies/orb15/ports/csharp`)
  po 🟡 v kroku 10 SMERNICE V2 (`legacy-orb15`); parita bar po bare s Pythonom (`tradebot/strategies/orb15net/parity.json`),
  profil `PRESIEL_SMERNICAMI_ORB_15_5_MNQ_1` z kroku 10 bez zmeny hodnôt, šablóny NT8 / MT5 — naživo zatiaľ nenasadená.
  Uvoľnená kresba potvrdenia vstupu (`entry_confirm`) má v Pythone šírku z baru signálu ako v C#.
- **§15 smernice (6. 12. 2026):** ladia sa všetky rodiny — aj legacy (NOA, IBS …) smú ísť ako nová hypotéza od
  `ZAKLAD_<TRH>` (legacy profily ostávajú krokom 10), aj rodiny vyradené 5. 12. (bez bonusu); strop 10 nových hypotéz
  za štvrťrok je zrušený (prísnosť drží k_eff + BHY). N rodiny je v hlavičke a automat ho ukáže ako informáciu
  (`N_family`); kde legacy rodina trezor B videla (MNQ, MYM, BTC, 6E, MGC), je nová hypotéza najviac 🟡. Pravidlá `V2-15`.
- **§14 smernice (5. 12. 2026 večer):** krok 3 (ZAKLAD na L) je len meranie východiska — každá bežná hypotéza ide
  do hľadania (krok 4); rozhodujú kandidát, plató, walk-forward, odolnosť kandidáta a trezory (pravidlá `V2-14`).
- **§13 smernice (5. 12. 2026):** k_eff a BHY na trezore, rozhodujú trezor a odolnosť (DSR, PBO, haircut,
  break-even, test proti náhode a Sortino sú informácia), walk-forward je negatívny filter, na L stačí ⌈2/3⌉ rokov
  s PF > 1 a priemer ≥ 75 obchodov za rok bez roka pod 50. Pravidlá sú v `tester/smernica/rules.py`.
- **Automat smernice v hube (5. 12. 2026):** agent alebo webapp zadá hypotézu (`python -m tester.smernica submit`).
  Hub riadi kroky smernice a drží stav, každý výpočet dá headless agentovi (výpočet `smernica`), výsledky zlúči do
  registra na disku hubu (do gitu ho pošle jedno vlákno) a pošle výsledok. Po reštarte hubu pokračuje od prvého nehotového kroku
  ([docs/HUB.md](docs/HUB.md), „Automat smernice“).

- **Ďalší krok: spustenie testovania podľa SMERNICE V2** — postup po bodoch v
  [docs/audity/2026-11-27-smernica-v2/POKRACOVANIE.md](docs/audity/2026-11-27-smernica-v2/POKRACOVANIE.md)
  (register, hlavičky hypotéz, zapnutie automatu, ostrá prevádzka). Testovanie zatiaľ stojí.

- **Register a stav SMERNICE V2 (B3/B4, 29.–30. 11.; [docs/REGISTER.md](docs/REGISTER.md)):**
  - **Trh a trezor:** CFD a iné nástroje toho istého podkladu = trh §1 (NAS100 → MNQ, US500 → ES, DJ30 → MYM, XAU →
    MGC, EURUSD → 6E, BTC CFD/Coinbase → BTC; ETH = L BTC); trh mimo §1 má referenčné okná bez roka A.
  - **Zábrana obdobia:** `cli run`, webapp (`/api/runs`, natívne `/api/native/backtests`, analytika, mriežka) aj hub
    (`/api/jobs`, overuje sám) beh na trezor B, rok A alebo C odmietnu; len `--hypothesis … --vault B` (raz),
    `--hypothesis … --year-a`, `--other-market` (8c len na L) alebo výslovné `--peek` = spálenie vo `vaults.json`
    (+1 do k trezoru; webapp sa opýta, Push ho nesie, hub si ho zapíše do `peeks.jsonl`).
  - **Stav len z registra:** `python -m tester.overfit status <h>` (udalosti robust / wf_result / vault_result /
    year_a / other_market / signed, viazané na jednu konfiguráciu), ✅ podpis `register sign` (interaktívne, po
    novom výsledku neplatí); BHY s p-hodnotami registra, DSR s V[SR] skúšok; PBO a N_eff z celého radu konfigurácie;
    štúdia z hlavičky, ktorá videla trezor, = najviac 🟡; `tester.robust` berie bonus za ekonomický dôvod z hlavičky
    a miernejší náklad, podmnožinu L ani skip-roll off za bránu neberie.
  - **Trezor:** podmienky z otvorenia (hlavička), zámok aj proti HEAD, mesačné t zo všetkých mesiacov, iný režim
    (`register regime <TRH>`), neúplné roky pomerne, jedno vyhodnotenie; `register legacy-all` (legacy N).
  - **Portfólio (krok 11):** všetky pracovné dni, p99 dennej straty, MAE z 1m; **informačná simulácia denného stopu
    −4 %** (mimo brán, stavu aj poradia).
  - **Zrkadlo:** pohľady `fills` a `m1` (bid/ask, spread, `time_msc`, typ príkazu). **Automat:** len L, bez OOS, nič
    neschvaľuje, rok A na stránke len z registra, `--apply` len s `dash/V2_apply_povolene`.
  - **Čo ostáva:** k0 trezorov prepočítať s CFD behmi (`register k0 --write`, len môže stúpnuť), `legacy-all --write`
    a zmrazenie GROUPS/profilov, ESLint a C# build pred pushom, U5.2 (indikátory na back-adjustovanom rade).

- **Základné profily ZAKLAD a trh stratégie (U12, 29. 11.):** stratégia pre jeden trh má pole `market` v `StrategySpec`
  a len profil `ZAKLAD_<trh>` (87 stratégií), ostatné majú ZAKLAD pre všetkých šesť trhov smernice — 489 profilov,
  0 neplatných (dolná hranica bodových polí TKS, ORB 15, Flash ORB a MAG7 je tick 6E na všetkých trhoch). `scalp3ma` je pod EURUSD.

- **Ochrana účtu podľa SMERNICE V2 U1/U2** (28. 11.):
  - **Denný stop −4 %:** od 00:00 Europe/Prague, základ max(balance, equity); zatvorí všetky pozície a príkazy celého
    účtu a do resetu neobchoduje. Stav prežije reštart.
  - **Riziko a SL:** súčasné riziko do SL je najviac 1,5 % equity; pozícia bez SL u brokera > 5 s sa zavrie trhom.
  - **Duplicita:** tá istá stratégia s tým istým profilom na účtoch, ktoré sa sčítavajú, sa nespustí.
  - **Telemetria:** udalosť `account_guard` a alarm hubu pri inštancii mlčiacej > 30 min počas seansy.
  - **Platformy:** MT5 EA aj exekútor a NinjaTrader (chart stratégia aj AddOn), C# jadro `AccountGuard`, fasáda
    verzia 8 ([docs/DAILY_STOP.md](docs/DAILY_STOP.md)); stop je predvolene zapnutý všade (aj účty hubu bez
    nastavenia), základ dňa pri neskorom štarte zo zostatku z histórie dealov, riziko ráta aj čakajúce vstupy a po
    fille sa kontroluje znova, zámok duplicity je atomický a hub ho kontroluje naprieč strojmi.
  - **Plnenie:** fill nesie typ príkazu, požadovanú cenu a bid/ask pri odoslaní aj pri plnení (čas v ms). Odmietnutý
    príkaz ide ako `reject` a export obchodov `data/live/trades` má nové stĺpce ([docs/LIVE.md](docs/LIVE.md)).
- **Spread CFD z histórie brokera (V2 U3)** (28. 11.): skript MT5 `TradeBotSpreadExport` (CopyTicks, spread M1) a
  `python -m tester.spread history`. Výsledok je p50/p75/p95 po 30-min úsekoch New Yorku, v seanse, pri otvorení,
  pri správach a mimo seansy, s porovnaním proti tabuľke §3. Živý spread z telemetrie `m1` ide do `data/live/spread/`.
- **Trezor, plató, portfólio a rolovanie (V2 U5, U9)** (29. 11.):
  - **Trezor:** `tester.vault` vyhodnotí trezor 8b — t z obchodov aj mesačného PnL (HAC), t_req z k, 🟡/✅ podľa
    počtu obchodov, PF a rokov — spolu s rokom A, 8c a Monte Carlom veľkosti.
  - **Plató:** `cli plateau <hyperopt_id> --v2 [--hypothesis]` — ±1 krok a 20 náhodných susedov, medián ≥ 0,85 × PF, minimum ≥ 0,70.
  - **Portfólio:** `tester.account_risk` počíta krok 11 — P(denný pokles 4 %), P(DD 8 %), súčasné riziko, index a
    korelácie.
  - **Rolovanie:** `--skip-roll auto` nechá stratégie, ktoré čítajú predošlú seansu, bez vstupov v deň rolovania
    a 1 seansu po ňom (Python aj C#).
  - **Back-adjust pomerom (U5.2, 13. 12.):** `cli run --roll-adjust off|on`, od 16. 12. predvolene `on`. Pri `on` stratégia
    s `roll_adjusted` prenásobí stav naprieč dňami na bare s rollom (v C# porte rovnako). Príznak majú `tks`,
    `voltbreak`, `onbiasorb`, `sigma`, `orb15`, `noa`, `nyva`, `vwapadx` a `mtkzone` s kópiami (bod 3: stratégie
    s C# portom, `docs/audity/2026-11-27-smernica-v2/U52_NAVRH.md`). Bod 4 (stratégie len v Pythone, ktoré čítajú
    predošlú seansu, `prior_session`) pridal `gap`, `nocpon`, `tmr`, `svp`, `varev`, `asiasweep`, `nakedpoc`, `ivb`,
    `mag7` a `silverbullet` a ich kópie. Meranie `on` proti `--skip-roll auto` (bod 5, 15. 12.):
    [docs/merania/2026-12-15-roll-adjust-proti-skip-roll.md](docs/merania/2026-12-15-roll-adjust-proti-skip-roll.md);
    Bod 6 (16. 12.): `on` je predvolený v behu, hľadaní, odolnosti, WF, trezore, roku A aj publikovanom teste; hypotéza
    drží režim svojho prvého pokusu. NinjaTrader naživo beží na jednom kontrakte a po rolle prehrá predhistóriu
    nového, takže `roll_jump` ostáva 1.0 ([docs/NINJATRADER.md](docs/NINJATRADER.md)).
  - **`rolls.json`:** nesie skok kontraktov (`bento_import --rolls-only`; ES a MNQ hotové).
- **Trezor C a prísnosť (zmena smernice 4. 12., §12):** `tester.c_source` overí 1m sviečky NinjaTradera proti
  Databentu (tolerancie v1) a vyrobí diery bez vstupov; `c_from` 2026-11-27 všetkým trhom, C otvorí len kľúč
  z commitnutého zoznamu (`register c-list`, k C = dĺžka zoznamu) po dátume `c_eval` z hlavičky. `tester.vault_power`
  počíta potrebný PF podľa obchodov a k ([docs/merania/2026-12-04-trezor-potrebny-pf.md](docs/merania/2026-12-04-trezor-potrebny-pf.md))
  a falošné ✅ na nulovej výhode; `tester.synth_pipeline` vedie syntetický trh so zasadenou výhodou celou cestou
  registra v izolovanom registri.
  - **Detektor návratov:** opravený (`tester.rolls_check`: len MGC 1/2011).
  - **Indikátory naprieč dňami na back-adjustovanom rade (U5.2):** majú ich stratégie s `roll_adjusted` (body 3 a 4 hotové).
- **Fill v2 v emulátore MultiCharts (V2 U4)** (28.–30. 11.): Python `tradebot.core.fill` aj C# `FillV2`, parita bar
  po bare pre všetky C# stratégie. **Fill v2 je predvolený** pre všetky behy emulátora (rozhodnutie používateľa
  29. 11.); `--fill v1` len výslovne pre golden testy proti TradingView a porovnanie.
  - **Futures:** tick, náklad a sklz z tabuľky `tradebot/core/fill_v2.json`; limit a TP sa plnia až pri prechode o
    tick, SL a stop vstup so sklzom; limitka za trhom pri prvom odoslaní = marketable limit ako NT8 (`min(P, O + sklz)` pri nákupe, `max(P, O − sklz)` pri predaji).
  - **CFD:** bid + spread podľa okna NY (seansa, otvorenie, správy); limitka za trhom pri prvom odoslaní sa vyplní ako
    market so sklzom (ako živý EA), swap za noc.
  - Report v1 proti v2: [docs/merania/2026-11-30-fill-v2.md](docs/merania/2026-11-30-fill-v2.md).
- **Brány a stav SMERNICE V2 (U8–U10)** (28. 11.):
  - **Walk-forward:** `tester.walkforward` — 18/24 mes. učenie, 6 mes. test v L, zámok, PF OOS ≥ 1,15, WFE ≥ 0,5,
    ≥ 75 % kúskov v pluse, stabilita parametrov.
  - **Brány:** `tester.overfit` — PBO zo 16 blokov mesačného PnL registra ≤ 0,20, haircut Harvey–Liu, Sortino a
    stav ✅ 🟡 ⏳ ⚠ ❌.
  - **Robustnosť:** `tester.robust` počíta na L — DSR pri N_eff aj N, 2× náklad, vstup o sviečku neskôr, tercily ATR.
    S `--remote` (aj `tester.legacy_gate run --remote`) meria headless agent hubu, register zapíše zadávateľ
    (4. 12., [docs/HUB.md](docs/HUB.md), „Odolnosť cez hub“).
  - **Webapp:** ukazuje stav a stĺpce V2 len z kópie stavu registra (`source: register`); „—“ znamená nespočítané,
    červená nesplnenú bránu, rok A je sivou (katalóg aj stránka výsledkov „rok A (kontrola)“) a poradie ide podľa
    stavu.
- **Register pokusov, trezory a zámky** (28. 11., V2 U6 a U7): `tester.register` drží hlavičky hypotéz, pokusy
  (`tester/register/<hypotéza>.jsonl`), rozpočet 300 konfigurácií a 5 voľných parametrov a `vaults.json` s počiatočným
  k trezorov (ES 11, ostatné trhy 154–164). Hľadanie (hyperopt, mriežka, matica, checkup) smie len na L trhu a
  `checkup` aj hyperopt bez prepínača počítajú na L po rokoch. Trezor sa otvára raz cez `cli run --hypothesis … --vault B`
  a N pre DSR berie `tester.robust --hypothesis` z registra ([docs/REGISTER.md](docs/REGISTER.md)).
- **IB RETRACE zrušená** (26. 11.): `ibret`, `ibretmgc`, `ibretmym` aj C# kópie sú z repa preč (úrovne mali byť vždy
  zo štatistiky IB, nie pevné v profile); behy sú v `tester/archive/`. Karta **IB** (`tester.initial_balance`) ostáva.
- **MTK EMAS 1.0** (`mtkemas`, multitrhová, 26. 11.): kĺzavé priemery podľa štúdie Mac mini (iCloud KLZAKY-STUDIA,
  ~500 000 nastavení na 5 trhoch) — cena × dlhý priemer alebo kríženie (9 typov priemerov), filter EMA 200, len longy,
  stop a posúvaný stop v ATR, zámok na vstup pri +1R; kópie MGC, ES, MYM, BTC s profilmi zo štúdie (1h–4h), C# jadro pre
  každý trh, parita bar po bare. Zámok (break-even) pribudol do jadra (`TrailingPlan.lock_*`, C#, NinjaTrader, MT5 EA
  aj exekútor). Málo obchodov na trh (18–50 / rok) → testuje sa ako portfólio podľa iCloud SMERNICA_TREND_CFD.
- **Filter špičky volatility** (24. 11.): spoločný filter vstupov (`tradebot/core/entry_filter.py`, C# `EntryLayers.cs`)
  vie neotvoriť obchod v deň, keď je Ø denný rozsah posledných `spikeShortDays` dní nad `spikeMax` × Ø za `spikeLongDays`
  dní (deň CME od 18:00 NY, len uzavreté dni); predvolene vypnutý, majú ho všetky stratégie aj IBS a odnože. Na živom
  profile IBS EZ pri 1,7: PF 1,52 → 1,61, najväčší pokles −1 080 → −764 $, 9–11/2026 −431 → +329 $; TKS bez prínosu.
  Nasadenie (profily so zapnutým filtrom, ~3 mesiace histórie v NT / MT5) rozhoduje prevádzka.
- **Initial Balance štatistika** (20. 11.): `python -m tester.initial_balance` počíta prvú hodinu seansy (NY aj Londýn)
  tou istou logikou ako platený IB Lab — prieraz, bias, max retracement / extension, HOS/LOS, before-break, IB close a karty
  dashboardu s filtrami. Overené deň po dni proti ich ES dátam 2010–2026 (zhoda okrem 5 dní s inými dátami okolo rolovania);
  vo webapp karta **IB** s filtrami, kartami a histogramami ([docs/INITIAL_BALANCE.md](docs/INITIAL_BALANCE.md)).
- **SPRÁVY na EUR/USD** (`spravyeur`, C# `spravyeurnet`, 21. 11.): výskum 6E okolo správ ECB a USA — po správach USA
  (JOLTS, PPI, CPI, ISM služby, PCE) sa EUR/USD vracia proti prvému pohybu, po FOMC a tlačovke ECB pokračuje v trende;
  kópia SPRÁV s vlastnými pravidlami, riziko 500 $. Kalendár SPRÁV má nové typy **ECB** a **ECB_TK** 2016–2028 (čas New York
  pre každý deň); zlato ich neobchoduje. Výskumy zlata aj EUR sú v `tradebot/strategies/spravy*/docs/vyskum/`.
- **TKS na ďalších trhoch** (17. 11.): TKS 1.0 (NQ Kompas) ako kópie na ES (`tkses`), MGC (`tksmgc`), MYM (`tksmym`),
  BTC (`tksbtc`) a 6E (`tkseur`), každá aj s C# jadrom (`…net`, parita bar po bare). Kompas je pomerový a škála tlaku
  vychádza na všetkých trhoch ako na MNQ. Nové je len nastavenie seansy Kompasu (`sessOpenMin` / `sessCloseMin`,
  predvolene 9:30–16:00 NY — TKS na MNQ sa nemení): euro počíta Londýn 3:00–11:30, zlato od otvorenia COMEX 8:20.
  Ladí sa odznova; kolo 1 (MacBook): ES, MYM a MGC 8:20 v pluse aj v odloženom roku, 6E a BTC nie.

- **NY RANGE** (`nyrange`, 16. 11.): prepis Pine „NY Channel Breakout“ — po 9:30 NY kanál cez posledné dva pivot
  high / low, vstup na prvom zavretí 1m sviečky za kanálom s objemom, stop za sviečkou prierazu, cieľ 2 R, voliteľne stop cez MA;
  na konci okna 12:00 von ([vysvetlivka](tradebot/strategies/nyrange/docs/VYSVETLIVKA.md)).
- **Stratégie na EUR** (15. 11.): sedem kópií na 6E podľa štúdia grafu (EUR sa vracia späť, živé okná London 2:00–5:00
  a NY 8:00–11:00 NY, Ázia mŕtva) — ASIA SWEEP (`asiasweepeur`), MTK ZONE (`mtkzoneeur`, aj London), LONDON IFVG (`lliqeur`),
  Silver Bullet (`silverbulleteur`), WILLIAMS %R (`wpreur`), IBS EZ (`ibsentryeur`), SWEEPING ENGULF (`sweepengulfeur`).
  Dáta 6E sú čisté od 2016 (2010–2015 chybné ceny), preto ladenie 2016–2021/9 a päť referenčných okien ako čisté overenie;
  smernica beží po BTC (od 22. 11.). C# až keď prejdú.
- **Stratégie na BTC** (13. 11.): nový trh **BTC** vo webapp a na stránke výsledkov, osem kópií na BTCUSDT.P (Binance futures)
  vybraných podľa štúdia grafu (najživšie otvorenie NY, krátke TF sa vracajú, poplatok chce väčší pohyb na obchod) — NOA
  (`noabtc`), DAILY OPEN (`dailyopenbtc`), Overnight Bias ORB (`onbiasorbbtc`), FLASH ORB (`flashorbbtc`), Silver Bullet
  (`silverbulletbtc`), Range Breakout (`rangebtc`), TMR (`tmrbtc`), SWEEPING ENGULF (`sweepengulfbtc`) — a C# `noabtcnet`
  (parita `tester/tests/test_csharp_parity_btc.py`). Ladia sa odznova s poplatkom maker 0,02 %, ostatné do C# až keď prejdú smernicou.
- **NOA MGC a MTK ORB prešli smernicou** (12. 11.): NOA MGC 7 nastavení (odložený rok PF až 1,8, analytika 5 z 5 okien,
  +2,4 sigma), MTK ORB 8 (ladenie 2010–2024, odložené 2 roky, 5 z 5 okien, +3,8 sigma). Obe vo webapp s C# jadrom —
  MTK ORB dostala prepis ORB 15/5 do C# (`mtkorbnet`, `tradebot/strategies/orb15/ports/csharp`, parita
  `tester/tests/test_csharp_parity_mtkorb.py`); NOA ES neprešla (odložený rok slabne).
- **Stratégie na MYM** (12. 11.): nový trh **DOW** vo webapp, osem kópií na Micro Dow — IBS EZ (`ibsentrymym`, len RTH),
  NOA (`noamym`), WPR (`wprmym`), SWEEPING ENGULF (`sweepengulfmym`), TMR (`tmrmym`), LLIQ (`lliqmym`), SIGMA (`sigmamym`),
  NOC + PONDELOK (`nocponmym`) — a C# kľúče `ibsentrymymnet`, `noamymnet`, `wprmymnet`, `sigmamymnet` (parita
  `tester/tests/test_csharp_parity_mym.py`). Nastavenia z MNQ / ES sa na MYM neprenášajú, ladia sa odznova a idú cez smernicu.
- **MYM z Databento** (11. 11.): Micro Dow 1m 6/2019 – 9. 11. 2026 v archíve (`mym_databento`, tick 1 bod
  = 0,5 $), MNQ doplnené do 9. 11. 2026; dáta čisté, MYM v noci riedke.
- **MTK ORB** (`mtkorb`, 11. 11.): ORB 15 na zlate len prvý prieraz v smere gapu, OR nie širší než 1,25 × medián,
  vstup stop orderom na hranici OR — z rozboru NY open (MNQ / ES / MGC); nové voliteľné polia `orb15` (`gapFilter`,
  `maxOrWidthMult`, `firstBreakOnly`, `entryAtLevel`, predvolene vypnuté). Smernica ladí na všetkých dátach MGC 2010–2024.
- **NOA na ES a MGC** (`noaes`, `noamgc`, C# `noaesnet`, `noamgcnet`, 11. 11.): tá istá NOA 1.0 ako na Nasdaqu
  s vlastnými profilmi; nastavenia z MNQ sa na ES a MGC neprenášajú (posledné roky slabé), preto beží smernica na hube.
- **MTK ZONE** (`mtkzone`, 10. 11.): SD zóny z 5m / 15m len pri zhode aspoň dvoch potvrdení (SD vzor, vrchol
  volume profilu, nárast klasického objemu), vstupy limit na zónu / IBS / pin bar na grafe 2m–5m, filtre VWAP a seansa;
  prepis Pine predlohy VP SD ZÓNY 50; C# jadro `mtkzonenet` (parita bar po bare). Testuje sa podľa smernice len na Mac mini.
- **Výber stratégií** ide cez [smernicu testovania V2](docs/SMERNICA_TESTOVANIA.md) (schválená 27. 11. 2026): pevné
  rozdelenie rokov na trh (ladenie / trezor / rok A len ako kontrola), register pokusov a rozpočet, walk-forward,
  DSR / PBO / haircut, fill v2 s nákladmi v tickoch a CFD spreadom, denný stop účtu −4 %. Zavedenie v kóde ešte
  prebieha — kým nie je hotové, automat hľadania stojí. **Čistý základ (27. 11. 2026):** vyladené profily, analytika (`ANALYTIKA.md`) a história behov sú odložené (archív `tester/archive/`, staré profily ako vstupy testov parity v `tester/tests/fixtures/profiles/`); každá stratégia má vo webapp len základné profily `ZAKLAD_<trh>` (MNQ, ES, MYM, MGC, 6E, BTC) — predvolené hodnoty kódu, obdobie ladenia L podľa V2, prahy v bodoch prepočítané podľa ATR trhu.
  Nastavenia, ktoré prešli, sú profily `PRESIEL_SMERNICAMI_*` a webapp ich označí
  „✓ smernica" (VWAP ORB, VWAP ADX, Volt Break, Volume Profile POC, Fibo MGC, NY VA ES, IBS EZ ES, …).
- **Naživo**: stratégie s C# jadrom bežia v NinjaTraderi 8 a MetaTraderi 5 a hlásia sa na
  kartu Live cez hub ([docs/LIVE.md](docs/LIVE.md)). Smerovanie „stratégia v NT, ordery v MT5"
  má hotovú fázu 1, exekútor a AddOn sú napísané, ale **na MT5 účte ešte neoverené**
  ([docs/ROUTING.md](docs/ROUTING.md), audit [2026-10-26](docs/audity/AUDIT_routing_2026-10-26.md)).
  Exekúciu adaptéra NinjaTradera pri poruchách brokera (odmietnutý order, výplň po zrušení, výpadok, pád)
  overuje simulátor nad skutočným kódom inštancie ([docs/SIMULATOR_PORUCH.md](docs/SIMULATOR_PORUCH.md));
  MT5 ostáva na Strategy Testeri a deme. Pravidlá životného cyklu orderu sú pre všetky tri adaptéry jedny
  ([docs/STAV_ORDERU.md](docs/STAV_ORDERU.md)).
- **Audit architektúry z 9. 11.** je v kóde uzavretý okrem bodov, ktoré menia obchody alebo dáta a čakajú na
  rozhodnutie (zoznam v §2 [auditu](docs/audity/AUDIT_architektura_2026-11-09.md)); na obchodných strojoch a hube
  ešte nasadený nie je a naživo (Sim101, MT5 demo) overený nebol.
- **Pluginy** (4. 11.): Telegram je plugin agenta (`tester/hub/agent_plugins/telegram/`) vedľa pluginov hubu;
  nový kód len v plugine sa načíta za behu — obchodný stroj si ho stiahne sám, bez pauzy nasadení a reštartu,
  hub bez drainu ([docs/HUB.md](docs/HUB.md), „Pluginy agenta“).
- **Správy**: stratégia **SPRÁVY 3.0** (zlato po červených správach USA, Python aj C# jadro) má pre každú správu vlastné
  pravidlo (8 pravidiel, prepínače, ktoré správy obchodovať) a kalendár 12 typov správ v čase New York
  (`tradebot/strategies/spravy/calendar.json`) s prevodom pre každý deň — štítky ukazujú čas SK aj NY.
  Smernica mala od 29. 10. krok 9 Robustnosť (`python -m tester.robust`); od 27. 11. platí V2 (brány v kroku 7).
- **IVB 1.0** (`ivb`): prepis cudzej Rust stratégie (Initial Volatility Breakout, prieraz IB 9:30–10:00 NY pri stlačenom IB
  a náraste objemu) 1 : 1 len na porovnanie; na MNQ 5m s defaultmi predlohy zisková v 5 z 5 okien (PF 1,13–1,60).
- **Roboquant šablóny** (31. 10.): ďalších sedem prepisov Rust stratégií (`rq_sdk`) — ORB 15/5 (`orb15`), Flash Trigger ORB
  (`flashorb`), Sigma Breakout (`sigma`), NQ Precision (`nqprec`), London Liquidity IFVG (`lliq`), T-Mean Reversion (`tmr`),
  Williams %R Long (`wpr`); každá aj s IVB ako varianty `…es` (ES) a `…mgc` (MGC); spoločné kúsky v
  `tradebot/strategies/rqport.py`. Týždeň smernice na MNQ, ES a MGC (31. 10.–7. 11.): prešli Williams %R, ORB 15/5,
  IVB, Sigma, London IFVG, NQ Precision a Flash ORB (aspoň na jednom trhu), T-Mean Reversion nie.
- **Audit stratégií** [2026-11-07](docs/audity/AUDIT_strategie_2026-11-07.md): triedy A / B / C podľa krokov smernice
  4–9 a najlepší trh; stránka výsledkov má nový vzhľad a kartu Audit.
- **Lookahead** [2026-11-09](docs/audity/AUDIT_lookahead_2026-11-09.md): všetky stratégie v registry prešli testom
  utnutia dát (smernica 1b/1c, `python -m tester.lookahead`) bez rozdielu; feedre a vlastné dáta prejdené v kóde.
- **C# jadro pre AS stratégie** (7. 11.): Sigma Breakout (`sigmanet`, `sigmamgcnet`), Volt Break (`voltbreaknet`) a Williams %R
  (`wprnet`) — parita bar po bare s Pythonom, profily PRESIEL_SMERNICAMI, šablóny NT8 / MT5; webapp radí stratégie podľa
  hodnotenia auditu (AS → A → BS → B → C) a ukazuje značky A / B / C, Sortino S a „treba prepísať do jadra“.
- **Webapp len C# jadro** (8. 11.): katalóg a formulár ukazujú 18 C# stratégií zo stránky výsledkov s nastaveniami
  1–3 zo stránky (`tester/webapp_vyber.json`, [docs/WEBAPP.md](docs/WEBAPP.md)); ostatné ostávajú v repozitári.
- **Parita**: Python port sedí s TradingView na cent (golden test,
  [GOLDEN_binance_2026-08-24](docs/audity/GOLDEN_binance_2026-08-24.md)); C# jadro sedí s Python
  predlohou bar po bare (`tester/tests/test_csharp_parity*.py`).
- **Pôvodná IBS na krypte** (BTC/ETH, september 2026): filtre NY seansy a tesného SL
  zdvihli break-even poplatok z 0,005 % na 0,141 %; s risk sizingom 1 % BTC +42,8 % a ETH
  +40,5 % za päť rokov. Celý príbeh po rokoch: [docs/merania/](docs/merania/README.md),
  posledný prepočet po audite [PREPOCET_po_audite_2026-10-26](docs/merania/PREPOCET_po_audite_2026-10-26.md).

---

## Pravidlá práce s repozitárom

- **Backtest vždy s `--timeframe-detail 1m` a `--cache none`** (skripty to robia samy);
  stratégiu nikdy nespúšťať priamo na 1m grafe (limity `*MaxBars` sú v baroch).
- **Parita pred optimalizáciou**: zmena jadra musí prejsť golden testom
  (`pytest tester/tests/test_golden_tv_binance.py`), zmena logiky stratégie s C# prepisom
  tú istú zmenu v C# a paritu bar po bare. Rozšírenia mimo Pine majú default zhodný s Pine
  (`PORT_ONLY_FIELDS`).
- **Dáta** sa sťahujú len v oficiálnych timeframoch a commitujú sa po rokoch; dopočítané
  do archívu nejdú ([docs/DATA.md](docs/DATA.md)).
- **Merania** sú datované dokumenty v `docs/merania/` s číslami po rokoch na piatich
  referenčných oknách — jeden rok o stratégii nič nepovie.
- **História behov** sa nemaže hromadne; staré behy sa odkladajú `cli archive` (vratné).
- **README sa aktualizuje pri každej významnej zmene** — nová stratégia, platforma,
  adaptér, služba, zdroj dát alebo dokument v rozcestníku; spolu s tým zmeniť aj
  dátum v „Kde sme".
- **Adresáre** podľa [docs/DIRECTORIES.md](docs/DIRECTORIES.md): koreň má pevný zoznam položiek a
  všetko o jednej stratégii je v jej balíku `tradebot/strategies/<key>/`.
  Python je hlavná implementácia, ostatné jazyky v `ports/<jazyk>/`; slovník runtime / stratégia / platforma / simulátor je tam tiež.
