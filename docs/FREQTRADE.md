# Freqtrade vetva: prostredie, backtest, hyperopt, Docker

Táto vetva pokrýva krypto na Binance (futures aj spot) a referenčný Coinbase. Beží
na Windows, macOS aj Linuxe a dá sa kontajnerizovať. MultiCharts je samostatná vetva —
[MULTICHARTS.md](MULTICHARTS.md). Dáta majú vlastný dokument — [DATA.md](DATA.md).

Všetko sa spúšťa **z koreňa repozitára**. `PY` = Python z `.venv`
(`.venv\Scripts\python.exe` na Windows, `.venv/bin/python` inde).

---

## Burza Tester (fiktívna)

Freqtrade nepustí beh na timeframe, ktorý jeho burza nepozná, ani na páre, ktorý nemá
v trhoch. Binance nemá 2m ani 4m, Coinbase nemá 3m a Dukascopy CFD nie je v ccxt vôbec —
preto je predvolenou burzou backtestov **Tester** ([`tester/ftexchange.py`](../tester/ftexchange.py)):
ccxt trieda bez siete, ktorá zoznam trhov poskladá z `INSTRUMENTS` (tick, krok množstva a
limity sedia s inštrumentom) a zoznam timeframov z [`tester/timeframes.json`](../tester/timeframes.json).

```bash
# beh cez obal, ktory burzu najprv zaregistruje (webapp aj skripty to robia samy)
PY -m tester.ftrun backtesting --config deploy/freqtrade/config.tester.json …
PY -m tester.ftexchange            # co burza ponuka (kontrola)
PY -m tester.webapp.cli run --exchange binance …   # ta ista strategia cez skutocnu burzu
```

Configy: `config.tester.json` (perpetuály v USDT — páka a shorty), `config.tester.spot.json`
(spot v USDT) a `config.tester.cfd.json` (CFD, forex a futures mimo burzy — tiež futures
režim s pákou a shortmi; menu doplní `engines.stake_config` podľa kótovania). Vyberá ich
[`tester/engines.py`](../tester/engines.py) podľa trhu.

**Hodnota bodu je `contractSize`.** Každý nie-spot trh je na burze Tester lineárny swap
s `contractSize = InstrumentSpec.point_value` (MNQ 2, zlato 100, forex 100 000). Freqtrade
potom drží množstvo v základnej mene (`kusy × contractSize`), krok a minimum množstva
v kontraktoch a zisk, stake, poplatky, drawdown aj margin počíta v mene účtu.
`custom_stake_amount` pýta `qty × cena × hodnota bodu / páka`, `result_from_zip` uloží
kusy enginu a `point_value` — definícia peňazí je jedna s emulátorom
([DATA.md — Peniaze obchodu](DATA.md#peniaze-obchodu-a-hodnota-bodu)). Beh s hodnotou bodu ≠ 1
na spote alebo na skutočnej burze (vrátane nosnej `dukascopy`) `engines.freqtrade_blocker`
odmietne pred štartom: tam `contractSize` nie je a výsledok by bol ×hodnota bodu mimo.
Pozor pri porovnaní s emulátorom: Freqtrade margin stráži, takže pri malej peňaženke
a veľkom nominále (1 lot EURUSD ≈ 110 000 USD) pozíciu oreže, emulátor nie.

**Čo burza nemá:** poplatky (zadáva ich beh cez `--fee`), funding (nula), likvidáciu ani
leverage tiery. V dry-run a live sa nesmie použiť — je to popis trhu pre backtest, hyperopt
a FreqAI, nie burza.

**Že to nič nemení**, je overené: ten istý pár a profil cez Tester a cez Binance dá obchod
po obchode to isté ([meranie](merania/BURZA_tester_vs_binance_2026-09-09.md)). Burza dodáva
len popis trhu; sviečky, fill model aj poplatok sú od nej nezávislé.

## A. Prostredie (venv)

Python **3.11+, 64-bit**:
```bash
python -c "import sys,struct;print(sys.version,struct.calcsize('P')*8)"
```

Na macOS ešte natívna knižnica pre TA-Lib, ktorú Freqtrade potrebuje:
```bash
brew install ta-lib
```

**Windows**
```powershell
.\deploy\freqtrade\scripts\setup.ps1
```
**macOS / Linux**
```bash
./deploy/freqtrade/scripts/setup.sh
```

Skript vytvorí `.venv`, nainštaluje Freqtrade a `tradebot` v editovateľnom režime, vypíše
verziu a prebehne testy. `-Recreate` (PS) resp. `RECREATE=1` (sh) začne odznova.

Ručný ekvivalent:
```bash
python -m venv .venv
.venv/bin/python -m pip install --upgrade pip     # Windows: .venv\Scripts\python.exe
.venv/bin/python -m pip install freqtrade
.venv/bin/python -m pip install -e ".[dev]"
```

---

## B. Backtest

```powershell
.\deploy\freqtrade\scripts\backtest.ps1 -Timerange 20260801-20260905
```
```bash
TIMERANGE=20260801-20260905 ./deploy/freqtrade/scripts/backtest.sh
```

Ekvivalent:
```bash
PY -m freqtrade backtesting \
  --config deploy/freqtrade/config.binance.json \
  --userdir deploy/freqtrade/user_data \
  --strategy IBSImbalanceStrategy \
  --timeframe-detail 1m \
  --timerange 20260801-20260905 \
  --cache none
```

> ⚠️ **`--cache none` je povinné.** Freqtrade cachuje výsledok podľa hashu súboru
> stratégie, ale naše nastavenia sú v profile **mimo neho** (`TRADEBOT_PROFILE`). Zmena
> profilu teda cache nezneplatní a dostaneš ticho starý výsledok — v logu je to vidieť
> len ako riadok `Loading backtest result from …zip`. Skripty to pridávajú samy; pri
> ručnom volaní na to netreba zabudnúť.

> ⚠️ **Backtest, ktorý má byť v histórii Testera, spúšťaj cez
> `PY -m tester.webapp.cli run …`** — holý Freqtrade CLI do `tester/runs/` nezapíše nič
> ([WEBAPP.md](WEBAPP.md)).

Stratégia je v [`tradebot/adapters/freqtrade/strategy.py`](../tradebot/adapters/freqtrade/strategy.py);
súbor v `user_data/strategies/` je len shim pre resolver — generuje ho z registry
`python -m tradebot.adapters.freqtrade.shims` (robí to sám `tester.ftrun` pred každým behom aj setup; necommituje sa).
Profil sa prepína cez
`TRADEBOT_PROFILE` (názov z `tradebot/strategies/<stratégia>/configs/` alebo cesta k JSON):

```bash
TRADEBOT_PROFILE=golden_coinbase_btcusd_3m ./deploy/freqtrade/scripts/backtest.sh
```

> ⚠️ **Pozor na veľkosť pozície.** `maxLossDollar = 350` pri SL vzdialenosti ~$87 znamená
> ~4 BTC, teda cca **$313 000 notional** — na peňaženke 10 000 USDT bez páky sa to nezmestí
> a Freqtrade stake oreže na ~3 % žiadanej veľkosti. Riziko na obchod je potom v skutočnosti
> oveľa menšie než $350. Adaptér to **hlási warningom** (`stake orezany z … na …`), aby to
> nebolo ticho. Riešenie: väčší `dry_run_wallet`, páka, alebo nižší `maxLossDollar`.

### Report ako v TradingView

```bash
PY -m tester.report            # posledny backtest -> HTML vedla zipu
PY -m tester.report --list     # ake vysledky su k dispozicii
```

Z `backtest_results/*.zip` spraví stránku s rovnakými štyrmi číslami, aké má hore
Strategy Tester (Total PnL, Max drawdown, Profitable trades, Profit factor), s krivkou
kumulatívneho PnL proti buy-and-hold a so zoznamom obchodov. Nič sa neprepočítava,
len sa kreslí to, čo je v zipe — takže sa to dá klásť vedľa screenshotu z TradingView.

---

## C. Hyperopt

```powershell
.\deploy\freqtrade\scripts\hyperopt.ps1 -Timerange 20260601-20260904 -Epochs 200
```
```bash
./deploy/freqtrade/scripts/hyperopt.sh 20260601-20260904 200
```

Prvý beh potrebuje závislosti navyše:

```bash
python -m pip install cmaes filelock "optuna>4.0.0" scikit-learn "joblib==1.4.2"
```

> `joblib` musí byť **1.4.2**. Od 1.5 sa z neho vybralo `joblib.externals.cloudpickle`,
> ktoré Freqtrade 2026.8 v hyperopte stále importuje, a padne to na
> `cannot import name 'cloudpickle'`.

### Čo sa ladí a čo nie

| ladí sa | neladí sa |
|---|---|
| prahy v jednotke `atr` (`minImbSizePoints`, `pbMinRangePoints`, `engMinRangePoints`, `liqSweepMinWick`, `srClusterPoints`) | session okná |
| `rrRatio` | STATE timeouty |
| prepínače entry modelov (`enablePinBarEntry`, `enableEngulfingEntry`) | sizing a `maxLossDollar` |
| `enableSrTrading`, `enableLqTrading` | `enableImbEntry` — základný model |

Prahy v `atr` sú jediné čísla v profile, ktoré **nie sú prevzaté z TradingView** —
sú to štartovacie odhady ([ARCHITECTURE_port.md §3b](ARCHITECTURE_port.md)). Všetko ostatné
by sa ladením rozišlo s paritou, ktorú stráži `test_golden_tv_binance.py`.

### Na čo si dať pozor

**Počet obchodov musí byť strážený.** Skripty používajú vlastnú loss funkciu
`IBSHyperOptLoss` (`user_data/hyperopts/`) — je to Calmar, ale epochy pod ~25 obchodov
na 90 dní dostanú tvrdú penalizáciu. Bez toho vyhlásil štandardný `CalmarHyperOptLoss`
za víťaza epochu so **7 obchodmi** a +17 %, len preto, že mala malý drawdown.

**Sizing musí sedieť, inak porovnávaš dva rôzne experimenty.** Profil
`docs/profily_archiv/ibs/btcusdt_3m_binance_hyper.json` má zámerne `legacyPineSizing: true`
a `tickDollarValue: 0.5`. Na BTC to dáva `qty = 1 BTC` pri každom reálnom SL
(`floor(350 / (SLdist/0.1 × 0.5)) = 0 → max(1,0) = 1`), takže `maxLossDollar`
sa neuplatní a riziko na obchod je rovné SL vzdialenosti v dolároch — presne to,
čo robil TradingView strategy tester. Risk-based sizing je na obchodovanie správnejší,
ale mení váhu jednotlivých obchodov, a teda aj profit factor:

| sizing | PnL | max DD |
|---|---|---|
| risk-based ($350/obchod) | −48,9 % | 66,7 % |
| legacy Pine (1 BTC) | −26,4 % | 57,0 % |

**Pretrénovanie.** Priestor má 10 parametrov a stratégia robí rádovo 150–200 obchodov
za rok. To je málo dát na 10 stupňov voľnosti. Výsledok vždy over na inom okne, než
na akom si ladil — presne ten efekt, ktorý sa ukázal pri manuálnom prieskume
v TradingView (vysoké RR vyzeralo dobre na 365 dňoch a strácalo na posledných 90).
Ako to dopadlo: [merania/HYPEROPT_btcusdt_2026-09-04.md](merania/HYPEROPT_btcusdt_2026-09-04.md).

**`--analyze-per-epoch` je povinné** (skripty ho pridávajú samy). Freqtrade
štandardne počíta `populate_indicators` len **raz** pre celý beh a per-epochu
prepočítava iba `populate_entry_trend` — predpokladá, že parametre priestoru „buy"
ovplyvňujú len signály. Celý náš engine ale beží v `populate_indicators`. Bez toho
prepínača dá každá epocha **identický výsledok** a hyperopt vyhlási za víťaza
prvú epochu. Spoznáš to tak, že všetky epochy majú ten istý PnL aj počet obchodov.

**Hyperopt beží bez `--timeframe-detail`.** S 1m detailom je jedna epocha rádovo
pomalšia. Najlepší výsledok potom over bežným backtestom **s** detailom — až ten
hovorí niečo o skutočných fill cenách.

**Runner sa pri zmene parametrov prestavuje.** `EngineRunner` je inkrementálny a drží
stav; bez toho by epochy ticho počítali so starými hodnotami. Rieši to odtlačok
configu v `_runner()` — keby si pridával ďalšie parametre, musia byť v confige
stratégie, inak ich odtlačok neuvidí.

---

## D. Docker

```bash
# testy jadra (vrátane parity s Pine súborom)
docker compose -f docker/docker-compose.yml run --rm tests

# stiahnutie dát
DAYS=60 docker compose -f docker/docker-compose.yml run --rm download
DAYS=60 docker compose -f docker/docker-compose.yml run --rm download-coinbase

# backtest (holý freqtrade — backtest aj bot nižšie: shimy najprv vyrob na hostiteľovi, user_data je pripojený)
python -m tradebot.adapters.freqtrade.shims
docker compose -f docker/docker-compose.yml run --rm backtest

# bot (toto sa nasadzuje na server)
docker compose -f docker/docker-compose.yml up -d freqtrade
docker compose -f docker/docker-compose.yml logs -f freqtrade
```

| Image | Základ | Na čo |
|---|---|---|
| `tradebot-core` | `python:3.12-slim` | testy a CI. Jadro nemá závislosti mimo stdlib, takže je malý a beží aj na arm64 Macu. |
| `tradebot-freqtrade` | `freqtradeorg/freqtrade:stable` | download, backtest, live bot |

Balík `tradebot` sa do Freqtrade image nedáva cez `pip`, ale cez `PYTHONPATH=/app`. Compose
mountuje `../tradebot:/app/tradebot:ro`, takže **zmeny v jadre sa prejavia bez rebuildu** —
a image funguje aj samostatne bez mountu. Build navyše na konci spustí sanity check
profilov, takže rozbitý config zhodí build, nie až server.

### Nasadenie na server

```bash
git clone <repo> && cd imbalance_strategy
cp .env.example .env          # ak potrebuješ API kľúče / TZ
docker compose -f docker/docker-compose.yml up -d --build freqtrade
```

- Bot má `restart: unless-stopped` a rotáciu logov (5 × 10 MB).
- REST API / FreqUI je naviazané na `127.0.0.1:8080` — **zámerne nie na 0.0.0.0**.
  Na server pred to daj reverse proxy s TLS a autentifikáciou.
- `config.binance.json` má `"dry_run": true`. Živé obchodovanie je vedomé prepnutie
  plus doplnenie kľúčov (do `.env`, nie do configu v gite).

> Docker som v tomto prostredí nemal k dispozícii, takže **image sa zatiaľ nebuildoval**.
> YAML aj anchors sú overené, že sa správne parsujú a mergujú, ale prvý
> `docker compose build` prosím spusti ty — ak niečo spadne, pošli mi výstup.

### Predhistória v dry-run a live

Backtest berie predhistóriu z disku; bot ju musí dostať od burzy. Robí to ten istý kód
(`TradebotStrategyBase._seed_runner` → `tradebot.core.warmup.seed_engine`), líši sa len zdroj
sviečok ([STRATEGIE.md §3](STRATEGIE.md#3-engine--celá-logika)):

1. **Predhistória grafu.** `startup_candle_count` (min. 300) prevezme Freqtrade od stratégie
   a pri štarte aj po reštarte stiahne aspoň `startup_candle_count + 1` sviečok TF behu —
   keď je limit burzy (`ohlcv_candle_limit`, Binance 499, OKX 100) menší, urobí viac volaní
   (najviac 5, inak odmietne štart). Runner je inkrementálny: prvé `populate_indicators`
   prejde celý DataFrame, ďalšie len nové sviečky (`process_only_new_candles`). Vstup smie ísť
   až z baru, pred ktorým runner spracoval `startup_candle_count` barov — skoršie signály
   adaptér v dry/live vynuluje (backtest ich oreže Freqtrade sám). Freqtrade aj tak vstupuje
   len z poslednej sviečky; poistka platí pre krátky DataFrame (nový pár) a prestavaný runner.
2. **Indikátory na vlastnom TF** (IBS Supertrend/ADX, vyššie TF divergencie). Ich TF
   (`1h`, `4h`, `1d` …) stratégia pridá do `informative_pairs()`, takže ich Freqtrade sťahuje
   a obnovuje spolu s TF behu (toľko sviečok, koľko TF behu). Pri prvom `populate_indicators`
   runner začne na prvom riadku zarovnanom na periódy všetkých TF indikátorov, za ktorým
   ostane celá predhistória grafu — rozpracovaná perióda je vtedy prázdna a seeding vezme
   len uzavreté bary TF indikátora **pred** prvým barom runnera (bez pohľadu dopredu). Ďalej
   sa indikátor skladá z barov grafu presne ako v backteste; informatívne sviečky sa po
   seedingu nečítajú.
3. **Náhradná cesta.** TF, ktorý burza nepozná (3h, 45m …), sa do `informative_pairs` nedáva.
   Keď DataProvider nedá `warmup_bars` uzavretých barov (TF mimo burzy, málo sviečok pre
   limit), alebo sa štart zarovnať nedá (DataFrame len o málo dlhší než predhistória),
   adaptér raz pri štarte runnera stiahne **sviečky TF behu** pred prvým barom cez
   `Exchange.get_historic_ohlcv` (stránkuje po limite burzy sám) a na TF indikátora ich
   poskladá `tradebot.core.candles` — ako backtest z disku. Burza bez histórie (Kraken) alebo
   výpadok: indikátor sa rozbehne na grafe a kým nemá svoje bary, brána hlási „SA ROZBIEHA".
4. **Reštart a výpadok.** Nová inštancia (reštart botu) postaví runner nanovo z DataFrame
   od burzy; keď DataFrame nenadväzuje na posledný spracovaný bar („Time jump detected",
   uspatý stroj), runner sa zahodí a postaví rovnako. Stav indikátora je potom ten, aký by
   mal backtest s rovnakým prvým barom.

Log pri štarte povie, odkiaľ sa seedovalo, napr. `indikatory seedovane pred behom
(Supertrend 10 40, ADX/DMI 14/14 111) (Supertrend 10: 320 x 1h od burzy, …)`. Overené testom
`tradebot/tests/test_freqtrade_live_warmup.py` (falošný DataProvider, bez siete).

---

## E. Konfiguračné profily

Profily sú **pri stratégii** v `tradebot/strategies/<kľúč>/configs/` (kľúč `_strategy`),
načítajú sa menom (`load_profile("ibs/golden_binance_btcusdt_3m")`, holé meno = stratégia
`ibs`) alebo cestou k JSON. Balík stratégie je tak sebestačný — presunie sa jedným adresárom
aj s configmi.

Parametre stratégie sú na engine nezávislé, preto je **jeden config na stratégiu**. Čo sa
naozaj líši (napr. sizing viazaný na platformu), ide do bloku `_engine_overrides`:

```json
{ "_instrument": "mnq", "rrRatio": 5.0,
  "_engine_overrides": { "multicharts": { "legacyPineSizing": true } } }
```

Doplní sa pri načítaní podľa engine (`load_profile(..., engine="multicharts")`), takže
tester vidí vo formulári presne to, s čím beh pobeží. Dva takmer rovnaké súbory na stratégiu
by sa časom potichu rozišli — a nikto by si nevšimol, že tá istá stratégia obchoduje na
každom engine inak.

| Profil | Burza / inštrument | Použitie |
|---|---|---|
| `golden_binance_btcusdt_3m` | Binance BTC/USDT perp | referenčný — golden test proti TradingView |
| `golden_coinbase_btcusd_3m` | Coinbase BTC/USD | referenčný — golden test proti TradingView |
| `multicharts_mnq_3m` | MNQ (CME) | základ pre MultiCharts, jednotky `abs` = 1:1 s TradingView |
| `docs/profily_archiv/ibs/*.json` | Binance BTC a ETH, Dukascopy NAS100 | skúšané konfigurácie z vývoja, načítajú sa cestou ([README archívu](profily_archiv/ibs/README.md)) |

```python
from tradebot.core import load_profile
cfg, inst = load_profile("golden_binance_btcusdt_3m")
print(cfg.check_instrument(inst))   # varovania ku kombinácii config × inštrument
```

Freqtrade config (`deploy/freqtrade/config.*.json`) rieši len burzu, páry, peňaženku
a trading mode. Logika stratégie ide výhradne z profilu.

---

## F. Testy

```bash
PY -m pytest                       # lokálne, ~20 s
docker compose -f docker/docker-compose.yml run --rm tests
```

440 testov, z toho tie, ktoré držia port pohromade:

- `test_config.py` — validácia configu, sizing, krížové kontroly s inštrumentom
- `test_clock.py` — session okná, pásma, okná cez polnoc, letný/zimný čas
- `test_zones.py`, `test_statemachine.py`, `test_ta_modules.py` — zóny, STATE 0–5, TA moduly
- `test_freqtrade_runner.py`, `test_freqtrade_exits.py` — prevod enginu cez DataFrame, TP cez `custom_roi`
- `test_multicharts*.py` — MultiCharts runner, emulátor, kreslenie, zhoda s Freqtrade
- `test_golden_tv_binance.py`, `test_golden_tv_draw.py`, `test_golden_tv_elliott.py` —
  **parita obchodov, zón a kreslenia** s TradingView
- `test_pine_parity.py` — **parsuje `tradebot/strategies/ibs/docs/sources/imbalance_strategy_FULL.pine`** a stráži, že všetky
  portované vstupy, ich defaulty aj rozsahy stále sedia, a že vedome odstránené vstupy
  (`REMOVED_INPUTS`) sa nevrátili. Hlavná poistka portu: keby sa jeden vstup stratil,
  spadne test namiesto toho, aby stratégia ticho obchodovala inak.
- `test_registry.py` — každá stratégia v registry má profil, Pine súbor, shim aj šablónu

---

## G. Dukascopy symboly cez Freqtrade (hyperopt, FreqAI)

Dukascopy CFD (NAS100, forex, komodity) bežia v Testeri cez emulátor MultiCharts, ktorý
sa zhoduje so skutočným MultiCharts na cent — ale **hyperopt a FreqAI vie len Freqtrade**.
Preto sa dá ten istý symbol prehnať aj cez Freqtrade vetvu:

```bash
PY -m tester.dukas_import C:/dukas/NAS100_M1_10Y.csv --symbol NAS100

TRADEBOT_PROFILE=docs/profily_archiv/ibs/nas100_dukas_3m.json PY -m freqtrade backtesting \
  --config deploy/freqtrade/config.dukascopy.json \
  --userdir deploy/freqtrade/user_data \
  --datadir data/dukascopy \
  --strategy IBSImbalanceStrategy --timeframe 3m --timeframe-detail 1m \
  --timerange 20250106-20250201 --fee 0 --cache none
```

### Čo si to vyžiadalo a prečo

Freqtrade je postavený na ccxt burzách a Dukascopy medzi nimi nie je. Prekážky sú tri
a všetky rieši `config.dukascopy.json` plus adaptér:

| prekážka | prečo | riešenie |
|---|---|---|
| burza musí byť z ccxt | `validate_stakecurrency` aj `validate_timeframes` sa volajú aj v backteste | ako **nosič** sa použije `bitstamp` — jediné, čo od nej chceme, je USD ako quote mena a znalosť 3m (Coinbase 3m nemá, Binance zase USD). Žiadne dáta sa z nej neberú. |
| pár `NAS100/USD` na nej neexistuje | `StaticPairList` by ho vyhodil | `"allow_inactive": true` v pairliste |
| chýba market info páru | pri vstupe do obchodu si Freqtrade pýta `exchange.markets[pair]` a bez neho padne na `Can't get market information for symbol …` | `TradebotStrategyBase.bot_start` ho doplní z `InstrumentSpec` (tick, krok množstva, min) — sú to presnejšie čísla, než keby sme ich požičali od cudzieho páru. Robí sa to len pre inštrument mimo burzy a len pre pár, ktorý na nosnej burze naozaj nie je. |

Tento starší postup cez nosnú burzu má `trading_mode` **spot** — bez shortov, páky
a hodnoty bodu (symbol s hodnotou bodu ≠ 1 sa tadiaľto spustiť nedá). Predvolene preto
Dukascopy symboly bežia cez burzu **Tester** ako swap s `contractSize` = hodnota bodu
(`config.tester.cfd.json`): chýbajúce `funding_rate` a `mark` sviečky Freqtrade nahradí
prázdnymi (funding 0) a sviečky bez prípony `-futures` mu sprístupní `tester.ftexchange`. Peňaženka je zámerne 1 000 000 — profil má `legacyPineSizing`
(qty v jednotkách po 1 USD/bod), takže pri 10 000 by Freqtrade stake orezal a PnL by
neznamenalo nič. **Poplatok zadaj vždy sám** (`--fee`): z nosnej burzy sa nemá odkiaľ vziať
a syntetický market má nulu.

### Výsledok nie je zameniteľný s emulátorom

Signály sú identické, líši sa **fill model**. Január 2025, `--fee 0`, profil `nas100_dukas_3m`:

| | obchodov | W / L | PnL |
|---|---|---|---|
| emulátor MultiCharts (Tester) | 12 | 9 / 3 | +1 992 USD |
| MultiCharts študia | 12 | 9 / 3 | +1 991,66 USD |
| **Freqtrade** | **13** | **9 / 4** | **+1 833 USD** |

Každý spárovaný obchod má rovnakú vstupnú aj výstupnú cenu; rozdiely sú dva:

- **jeden obchod navyše** (6. 1. 16:28) — vstup hneď na ďalšej sviečke po výstupe. V Pine
  aj v MultiCharts order po zavretí pozície zaniká, Freqtrade ho nechá vyplniť.
- **veľkosť pozície** sa pri market vstupoch líši o cent vo vstupnej cene, a keďže
  `legacyPineSizing` počíta `qty = floor(maxLossDollar / SL vzdialenosť)`, blízko hranice
  zaokrúhlenia to zmení qty aj o polovicu (24. 1.: −174 vs −360 USD pri tej istej cene).

Market vstupy (pin bar `Market`, ORB `close`, NOA, TKS, VWAP ORB) idú od 26. 10. 2026 na cene, ktorú
navrhne Freqtrade (open ďalšej sviečky) — predtým ako limitka na close signálnej sviečky, takže po
gape obchod chýbal (audit N-CORE-1; na IBS golden BTC 3m +1 až +7 obchodov za rok).

Preto: **laď cez Freqtrade, ale záver over emulátorom.** Referencia pre NAS100 ostáva
emulátor, lebo ten sedí s tým, čo v MultiCharts naozaj pobeží.

### FreqAI

Kód FreqAI je súčasťou Freqtradu, chýbajú mu len závislosti:
`pip install "freqtrade[freqai]"` (`datasieve`, `lightgbm`/`xgboost`/`catboost`).

Stratégia je deterministický stavový automat, ktorého parita s Pine je zmyslom celého portu,
takže sa nedá nahradiť modelom bez toho, aby prestala byť tou stratégiou. Zmysluplné napojenie
je jediné: engine nájde setup ako doteraz a model predpovie pravdepodobnosť, že **tento**
setup skončí ako výhra (features: veľkosť zóny, vzdialenosť SL, ATR, hodina, štruktúra, RR);
vstup sa vykoná len nad prahom. To je presne ten istý druh zásahu ako štruktúrny filter,
NY seansa a filter tesného SL — každý z nich zdvojnásobil edge tým, že obchody **odobral**
([merania/OPTIMALIZACIA_2026-09-05.md](merania/OPTIMALIZACIA_2026-09-05.md)). Ako rozšírenie
mimo Pine by patril do `PORT_ONLY_FIELDS` s defaultom „vypnuté", takže parita ostane nedotknutá.

Pozor na to isté, čo pri hyperopte, len horšie: stratégia robí 30–200 obchodov za rok a model
má rádovo viac stupňov voľnosti než 10 parametrov, ktoré už raz overfitovali. Bez walk-forward
(FreqAI ho má vstavaný) a overenia na inom okne to nemá výpovednú hodnotu.

---

## Riešenie problémov

**`Invalid timeframe '3m'. This exchange supports: [...]`**
Správne správanie — Coinbase 3m neponúka. Sťahuj z nej len `1m 5m`.

**`No history for <pár>, <typ>, <TF> found` a `No data found. Terminating.`**
Pre `--timeframe` chýba súbor. Freqtrade vyšší TF z 1m **nedopočíta** — resampluje len
z obchodov (`trades-to-ohlcv`), a `--timeframe-detail 1m` rieši výlučne rozlíšenie vnútri
sviečky základného TF. Buď stiahni ten TF, alebo si ho vyrob ako súbor ([DATA.md](DATA.md)).

**Backtest nič neobchoduje a v logu je `Loading backtest result from …zip`**
Chýba `--cache none` — dostal si starý výsledok spred zmeny profilu.

**„chýbajú dáta" / prázdny zoznam párov**
`PY -m tester.data_archive merge` ([DATA.md](DATA.md)).

**Testy nevidia `tradebot`**
Balík nie je v tom Pythone, ktorým púšťaš pytest. Buď `pip install -e ".[dev]"`, alebo pytest
spúšťaj z koreňa repa.

**macOS: inštalácia padá na `ta-lib`**
`brew install ta-lib`, potom setup skript znova.
