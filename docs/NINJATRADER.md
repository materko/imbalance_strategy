# NinjaTrader vetva a C# jadro

Tretí adaptér TradeBota. Od Freqtrade a MultiCharts sa líši v jednom podstatnom: **NinjaTrader 8
je .NET aplikácia a stratégie si prekladá sám**, takže Python engine v ňom bežať nemôže. Stratégia,
ktorá má ísť do NinjaTradera, má preto **jadro v C#** — a to isté jadro potom beží aj pod Freqtrade,
aby sa dalo testovať, merať a porovnávať tým istým náradím ako všetko ostatné.

```
tradebot/core/ports/csharp/TradeBot.Core/                 generické C# jadro (zrkadlo tradebot/core): Bar, InstrumentSpec, SizeSpec,
                                      BarHistory, SessionClock, kresby, ordery, TradePlan, Warmup, IEngine, register
tradebot/strategies/<kľúč>/ports/csharp/    stratégia v C# — trieda s [TradeBotEngine("kľúč")] nad IEngine
tradebot/core/ports/csharp/TradeBot.Host/                 TradeBot.Host.exe — engine ako proces (stdio most, Mono)
tradebot/core/ports/csharp/TradeBot.Backtest/             natívny backtest v C# (len v TradeBot.dll, do NinjaTradera nejde):
                                      Feather.ReadCandles — feather z data/ a data/archive/ (Arrow IPC + LZ4,
                                      bez NuGet; ZSTD a feather v1 odmietne), zhoda s pyarrow v test_csharp_feather.py;
                                      CandleOps = resample_ohlcv, McEmulator = emulátor MultiCharts (MCRunner + emulate,
                                      seeding, HTF feeder), NativeBacktest.RunFileJson — vstup z Pythonu; obchody
                                      bit po bite ako Python emulátor (test_csharp_backtest.py,
                                      python -m tester.compare.csharp_backtest), rok 3m za 0,15–0,9 s
        │
        ├── tradebot/adapters/ninjatrader/TradeBotStrategy.cs   adaptér NinjaTrader (NinjaScript, managed ordery)
        │       └── tradebot/strategies/<kľúč>/platforms/ninjatrader/<Meno>.cs   šablóna stratégie pre graf (3 riadky)
        │
        ├── tradebot/adapters/mt5/TradeBotEA.mqh                adaptér MetaTrader 5 (MQL5 nad TradeBot.dll) — docs/MT5.md
        │       └── tradebot/strategies/<kľúč>/platforms/mt5/<Meno>.mq5          šablóna Expert Advisora (2 define + include)
        │
        └── tradebot/adapters/csharp/                           adaptér Freqtrade nad C# jadrom = most
                └── tradebot/strategies/<kľúč>/                 Python balík stratégie: config, popisy, SPEC
```

Dnes má C# jadro päť stratégií, všetky prepisy Python predlohy s parametrami, profilmi, kresbami aj
signálmi zhodnými s ňou; vo webapp sú to obyčajné stratégie pod Freqtrade:

| kľúč | predloha | C# | NinjaTrader šablóna |
|---|---|---|---|
| **`ibsnet`** | `ibs` (IBS Imbalance Breakout) | `tradebot/strategies/ibs/ports/csharp` | `tradebot/strategies/ibsnet/platforms/ninjatrader/IBSNet.cs` |
| **`orbnet`** | `orb` (Opening Range Breakout) | `tradebot/strategies/orb/ports/csharp` | `tradebot/strategies/orbnet/platforms/ninjatrader/ORBNet.cs` |
| **`ibsentrynet`** | `ibsentry` (IBS Entry Zone) | `tradebot/strategies/ibsentry/ports/csharp` (dedí z `IbsNet`) | `tradebot/strategies/ibsentrynet/platforms/ninjatrader/IBSEntryNet.cs` |
| **`vwaporbnet`** | `vwaporb` (VWAP ORB 1.5) | `tradebot/strategies/vwaporb/ports/csharp` (dedí z `OrbNet`) | `tradebot/strategies/vwaporbnet/platforms/ninjatrader/VwapOrbNet.cs` |
| **`vwapadxnet`** | `vwapadx` (VWAP ADX Pullback) | `tradebot/strategies/vwapadx/ports/csharp` (ADX z `IbsNet`) | `tradebot/strategies/vwapadxnet/platforms/ninjatrader/VwapAdxNet.cs` |
| **`noanet`** | `noa` (NOA 1.0, Noise Area) | `tradebot/strategies/noa/ports/csharp` | `tradebot/strategies/noanet/platforms/ninjatrader/NoaNet.cs` |
| **`tksnet`** | `tks` (TKS 1.0, NQ Kompas) | `tradebot/strategies/tks/ports/csharp` | `tradebot/strategies/tksnet/platforms/ninjatrader/TksNet.cs` |
| **`ibsentryneteod`** | `ibsentrynet` + EOD 15:59 NY | `tradebot/strategies/ibsentry/ports/csharp/IbsEntryEodEngine.cs` | `tradebot/strategies/ibsentryneteod/platforms/ninjatrader/IBSEntryNetEod.cs` |
| **`vwaporbneteod`** | `vwaporbnet` + EOD 15:59 NY | `tradebot/strategies/vwaporb/ports/csharp/VwapOrbEodEngine.cs` | `tradebot/strategies/vwaporbneteod/platforms/ninjatrader/VwapOrbNetEod.cs` |
| **`vwapadxneteod`** | `vwapadxnet` + EOD 15:59 NY | `tradebot/strategies/vwapadx/ports/csharp/VwapAdxEodEngine.cs` | `tradebot/strategies/vwapadxneteod/platforms/ninjatrader/VwapAdxNetEod.cs` |
| **`noaneteod`** | `noanet` + EOD 15:59 NY | `tradebot/strategies/noa/ports/csharp/NoaEodEngine.cs` | `tradebot/strategies/noaneteod/platforms/ninjatrader/NoaNetEod.cs` |
| **`tksneteod`** | `tksnet` + EOD 15:59 NY | `tradebot/strategies/tks/ports/csharp/TksEodEngine.cs` | `tradebot/strategies/tksneteod/platforms/ninjatrader/TksNetEod.cs` |
| **`mtkemasnet`** (+ `mtkemasmgcnet`, `mtkemasesnet`, `mtkemasmymnet`, `mtkemasbtcnet`) | `mtkemas` (MTK EMAS 1.0, kĺzavé priemery) | `tradebot/strategies/mtkemas/ports/csharp` | `tradebot/strategies/mtkemas*net/platforms/ninjatrader/MtkEmas*Net.cs` |
| **`ibsentryesnet`** | `ibsentryes` (IBS EZ ES, S&P 500) | `tradebot/strategies/ibsentry/ports/csharp/IbsEntryEsEngine.cs` | `tradebot/strategies/ibsentryesnet/platforms/ninjatrader/IBSEntryEsNet.cs` |
| **`nyvaesnet`** | `nyvaes` (NY VA BREAKOUT ES) | `tradebot/strategies/nyva/ports/csharp` | `tradebot/strategies/nyvaesnet/platforms/ninjatrader/NyVaEsNet.cs` |
| **`fibomgcnet`** | `fibomgc` (Fibo 1.0 MGC) | `tradebot/strategies/fibo/ports/csharp` | `tradebot/strategies/fibomgcnet/platforms/ninjatrader/FiboMgcNet.cs` |
| **`sdeurnet`** | `sdeur` (SD ZÓNY EURUSD) | `tradebot/strategies/sdeur/ports/csharp` | `tradebot/strategies/sdeurnet/platforms/ninjatrader/SdEurNet.cs` |
| **`spravynet`** | `spravy` (SPRÁVY — zlato po správach USA; kalendár `SpravyCalendar.cs` vygenerovaný z `calendar.json`) | `tradebot/strategies/spravy/ports/csharp` | `tradebot/strategies/spravynet/platforms/ninjatrader/SpravyNet.cs` |
| **`onbiasorbnet`** | `onbiasorb` (Overnight Bias ORB) | `tradebot/strategies/onbiasorb/ports/csharp` | `tradebot/strategies/onbiasorbnet/platforms/ninjatrader/OnBiasOrbNet.cs` |
| **`orb15net`** | `orb15` (ORB 15/5 1.0, MNQ; ten istý `Orb15Engine` ako `mtkorbnet`; profil kroku 10 `PRESIEL_SMERNICAMI_ORB_15_5_MNQ_1`) | `tradebot/strategies/orb15/ports/csharp` | `tradebot/strategies/orb15net/platforms/ninjatrader/Orb15Net.cs` |

Ku každej je aj Expert Advisor pre MetaTrader 5 (`tradebot/strategies/<kľúč>/platforms/mt5/<Meno>.mq5`). Nastavenia `ibsentry`, `vwaporb`, `vwapadx`, `noa`, `tks`, `ibsentryes`, `nyvaes`, `fibomgc` a `sdeur`,
ktoré prešli smernicou testovania, majú C# kópiu v `tester/profiles/SMERNICE_CS_<názov>_<n>.json` (vlastný prefix — export rannej úlohy
on Mac mini maže len `PRESIEL_SMERNICAMI_*`, ktoré sám nevyrobil)
(webapp ich ukáže v priečinku SMERNICE, karta Live ich ponúkne na nasadenie). VWAP ORB v C# nemá stop
posúvaný s VWAP (`vwapStop`, `vwapTp`) — potrebuje stop meniaci sa v čase, ktorý `TrailingPlan` ani živé
adaptéry nepoznajú; config aj engine ho odmietnu.

### Koniec obchodného dňa (EOD) pre prop účty

Kópie `<kľúč>eod` (`ibsentryneteod`, `vwaporbneteod`, `vwapadxneteod`, `noaneteod`, `tksneteod`) sú tie isté stratégie, len o **15:59
New York** (21:59 nášho času) zavrú každú otvorenú pozíciu, zrušia čakajúce vstupné ordery a do **18:00 NY** (nový
obchodný deň CME) nevstúpia — prop firmy na futures nechcú pozíciu cez koniec dňa. Robí to generický obal
`EodCloseEngine` (`tradebot/core/ports/csharp/TradeBot.Core/EodClose.cs`); trieda kópie v priečinku predlohy (napr. `NoaEodEngine`) len postaví
engine predlohy a dá ho doň. Zatvára sa na poslednom bare, ktorý sa zatvára najneskôr o 15:59 NY (3m: 15:57, 5m: 15:55,
1m: 15:59). Okno je v čase New York, takže v týždňoch s rozdielnym prechodom na letný čas je to u nás 20:59, nikdy nie
neskôr. Obaly vstupov (limitka, potvrdenie, filter) nasadí EOD obal pod seba, aby ani čakajúca limitka nevyslala vstup
v okne, a `EngineRegistry.Create` ich druhý raz nebalí (`IWrapsEntryLayers`). Skrátené obchodné dni pred sviatkami
obal nepozná. Naživo (AddOn aj MT5 EA) sa okrem toho zatvára **podľa hodín**: keď bar pred 15:59 NY
nepríde (reconnect, zamrznutý feed), od 15:58:30 NY sa pozícia zavrie a čakajúce vstupy zrušia aj bez baru
(`IClockFlatten`, fasáda `EodDue`; `note warn` raz za deň). Backtest to nepotrebuje — tam bar príde vždy. Nastavenia zo smernice majú kópie `tester/profiles/SMERNICE_CS_EOD_*` (priečinok SMERNICE, karta Live).
Že mimo okna sa nezmení nič a v okne nič neostane otvorené, stráži `tester/tests/test_csharp_eod.py`.

### Obaly vstupov sú v C# jadre

Filter trendu a volatility (`trendFilter`, `volFilter`), potvrdenie vstupu sviečkou (`entryConfirm`) a limitka
namiesto market vstupu (`entryOrderType`) sú v Pythone obaly, ktoré nasadzujú adaptéry Freqtrade a MultiCharts
(`tradebot/core/entry_*.py`). Živý NinjaTrader a MT5 však spúšťajú len C# engine — preto ich má aj C# jadro
(`tradebot/core/ports/csharp/TradeBot.Core/EntryLayers.cs`) a nasadzuje ich **`EngineRegistry.Create`** podľa configu, v tom istom
poradí ako Python adaptéry. Most do Pythonu to hlási (`CSharpEngine.native_entry_layers`), takže Python obaly
C# engine druhý raz nebalia. Parita obalov sa overuje na ORBNet aj VWAP ORB (`test_csharp_parity_orb.py`,
`test_csharp_parity_vwaporb.py`). Do 13. 10. 2026 ich ORBNet naživo nemal — v testoch áno.

Obaly sa zapínajú podľa **hodnôt** configu, nie podľa toho, či je kľúč v profile: chýbajúci kľúč = default
ako v Pythone (obaly `off` / `none` / `market`, veľkosť pozície — `fixedQty`, `riskDollar`… — z configu
stratégie cez `IConfigured`). Ručne upravený alebo starý profil v `TradeBot\profiles\` tak obchoduje to isté
ako úplný `to_dict()` (`tester/tests/test_csharp_partial_profile.py`). Neznáma hodnota enumu (`"Limit"`
namiesto `"limit"`) je chyba pri stavbe enginu (`ConfigChoice`), nie ticho default.

### Predhistória naživo

Indikátory na vlastnom TF (filter trendu EMA na 60m, ADX/Supertrend IBS) sa v backteste sejú (`Warmup.add_seeded`);
živý adaptér ich nesieje, rozbehnú sa na prehratej histórii grafu. AddOn a MT5 EA preto prehrajú
`max(RequiredHistory × 2, Warmup.LiveChartBars)` barov — `LiveChartBars` prepočíta každý seeded indikátor na bary
grafu (`StaticHost.LiveHistory` pre MT5). Na `RequiredHistory` (od kedy sú signály platné) to vplyv nemá.

## Pravidlá (tie isté ako inde, len v C#)

- **Jadro ani adaptér nepoznajú stratégiu menom.** C# engine sa hlási atribútom
  `[TradeBotEngine("ibsnet", "…")]`; `EngineRegistry` si triedy nájde v načítaných assembly.
  Python strana má `StrategySpec.csharp_dir` a `engine_factory=csharp_engine_factory("ibsnet")`.
- **Adaptér NinjaTrader spustí len stratégiu s C# jadrom.** Python stratégie (`ibs`, `structure`, …)
  v ňom nejdú — a naopak C# stratégia ide pod Freqtrade aj do emulátora MultiCharts cez most.
- **Engine je čistý**: žiadne I/O, žiadny globálny stav, jedno volanie `OnBar` na uzavretý bar grafu.
- **Jazyk je C# 5 bez NuGet závislostí.** Nie je to nostalgia: takto jadro preloží `csc.exe`, ktorý je
  súčasťou .NET Frameworku na každom Windows (netreba .NET SDK ani Visual Studio), na macOS/Linuxe
  Mono, a NinjaTrader ho preloží tiež. Čiže: žiadne `$"…"`, `?.`, `nameof`, `=>` členy, `out var`, tuple.
- Config číta C# z **toho istého JSON** ako Python (`to_dict()` / profil). Rozsahy, popisy a validácia
  ostávajú v Pythone; že C# config pozná každé pole s rovnakým defaultom, stráži
  `tradebot/tests/test_csharp_core.py`.

## Most do Freqtrade (`tradebot/adapters/csharp`)

`CSharpEngine` spĺňa kontrakt `Engine` (`on_bar`, `final_drawings`, `required_history`, `warmup`
vrátane seedingu indikátorov na vyššom TF), takže generický `TradebotStrategyBase`, emulátor
MultiCharts, webapp, hyperopt aj analytika s ním pracujú bez zmeny. Dva transporty, jeden protokol
(`EngineHost`: jednoduché typy dnu, jeden JSON na bar von):

| transport | kedy | čo treba |
|---|---|---|
| `inproc` — pythonnet, v procese | predvolene, keď je pythonnet nainštalovaný | Windows: nič (.NET Framework); macOS/Linux: Mono |
| `stdio` — `TradeBot.Host.exe` ako proces | bez pythonnet, alebo `TRADEBOT_CSHARP_BRIDGE=stdio` | Windows: nič; macOS/Linux: Mono |

**Windows** (.NET Framework 4.8) aj **Mono** sú overené. Mono 6.14 na Linuxe (WSL Ubuntu, 2026-09-20):
jadro preložené `mcs`, 44 164 volaní enginu nahraných na Windows (BTC 3m, 2025-09-04 – 12-04, všetko
zapnuté, cez jesenné prechody času v troch pásmach) dalo **tie isté odpovede na rovnosť** — cez `stdio`
aj cez pythonnet nad Mono. macOS používa ten istý runtime (`brew install mono`), na Macu samotnom to ešte
nikto nespustil. **Docker** (agenti hubu a webapp na serveroch): Mono 6.12 z Debianu 13 je v
`docker/Dockerfile.freqtrade` (`mono-mcs` + `mono-runtime`) a z neho vychádza aj `tradebot-agent`;
bez neho by každý `*net` výpočet na serverovom agentovi padol. Agent má `tradebot/` pripojené len na
čítanie, preto `Dockerfile.agent` nastaví `TRADEBOT_CSHARP_BIN=/tmp/tradebot-csharp-bin` — preklad (~1 s)
ide do `/tmp` kontajnera (premenná platí všade, kde sa do `tradebot/core/ports/csharp/bin` nedá písať). Overené 2026-11-17 v tom image (2 CPU):
parita `ibs`/`ibsnet` bar po bare zhoda, rok BTC/USDT:USDT 3m na emulátore MultiCharts — `ibs` 10,0 s,
`ibsnet` cez most `stdio` 13,1 s, natívny C# emulátor 3,5 s so štartom procesu / 2,2 s teplý,
vždy 142 obchodov. Natívne ide každý beh `…net` na emulátore (aj obyčajný do histórie, graf sa dopočíta pri
otvorení); most len s AI vrstvou a na Freqtrade ([API.md](API.md) §3). Kontrola na novom stroji je jeden príkaz a stačí na ňu holý Python 3:

```bash
PY -m tester.compare.csharp_replay record --from 2026-08-24 --to 2026-09-04 --out replay.jsonl   # na Windows
python3 -m tester.compare.csharp_replay verify replay.jsonl                                       # na Macu / Linuxe
```

Na stroji s celým prostredím to isté (a viac) robí `pytest tester/tests/test_csharp_parity.py` — tam sa
C# pod Mono porovnáva priamo s Python enginom. Dve pasce, ktoré test pod Mono našiel a sú opravené:
preklad sa robil v systémovom `/tmp` a `os.replace` cez hranicu zväzku padá (teraz vedľa cieľa), a DLL
z `mcs` nenabehne na .NET Frameworku (viaže sa na metódy, ktoré tam nie sú) — preto `tradebot/core/ports/csharp/bin/.built-by`
a preklad z iného systému v zdieľanom adresári sa berie ako zastaraný.

Čísla idú dnu ako natívne `double` (pythonnet) alebo ako bitový vzor (stdio) a von ako `G17` — cestou
sa nezmení ani posledný bit, preto sa dá C# engine porovnávať s Python enginom **na rovnosť**.

Dve veci, na ktoré most narazil a ktoré v ňom preto sú:

- **Hyperopt** posiela stratégiu aj s enginmi do paralelných procesov cez pickle; C# objekt sa preniesť
  nedá, takže `CSharpEngine` si v novom procese otvorí čerstvý engine s tým istým configom
  (`__getstate__`/`__setstate__`) — generický adaptér si pri hyperopte aj tak stavia runner pre každú
  epochu nanovo.
- **Koniec procesu**: pythonnet pri `unload` opakovane prejde celú haldu Pythonu. Po Freqtrade backteste
  to bolo ~20 s, po celej sade testov (90 miliónov objektov, jeden zber 10 s) **~15 minút** „visiaceho"
  procesu po vypísaní výsledku. Vynechať `unload` nejde (CLR potom spadne, návratový kód 127), preto
  `tradebot.core.clr.tame_shutdown()` tesne pred ním zavolá `gc.freeze()`. Volá sa po každom načítaní
  CLR — v moste aj pri `import clr` v MultiCharts adaptéri, lebo v testoch ho ako prvý načíta ten.

Preklad rieši most sám: `tradebot/core/ports/csharp/bin/TradeBot.dll` sa zostaví pri prvom použití a vždy, keď je niektorý
`.cs` novší (`python -m tradebot.adapters.csharp.build [--force]`). `tradebot/core/ports/csharp/bin/` je v `.gitignore`.
DLL sa do procesu načíta z bajtov, takže ju bežiaci beh nezamkne. `setup.ps1`/`setup.sh` inštalujú
pythonnet (`pip install -e .[csharp]`), `install-macos.sh` aj Mono.


### Naživo: poruchy brokera

Čo inštancia urobí, keď broker order odmietne, správa sa stratí, vstup sa vyplní po zrušení alebo spadne
spojenie, sa neoveruje paritou, ale simulátorom: skutočný `LiveInstance` nad falošným brokerom a
skriptovaným enginom, s testami v `tester/tests/test_ninjatrader_faults.py` —
[SIMULATOR_PORUCH.md](SIMULATOR_PORUCH.md). Nový nález naživo = najprv scenár, potom oprava.

### Naživo: asynchrónne fily a oneskorené bary

Engine ORB berie vstup, ktorý po jednom bare stále nemá pozíciu, ako nevyplnený: zruší ho a na
ďalšom bare pošle nový. V backteste market order vyplní hneď, naživo je fill asynchrónny — a keď
dátový feed dodá dávku oneskorených barov naraz (25. 9. 2026: 20 minútových barov v jednej sekunde),
engine vidí na každom z nich pozíciu 0 a pošle 20 market orderov. Oba živé adaptéry (NinjaTrader,
MT5) preto rátajú **odoslaný, ešte nevyplnený market vstup ako pozíciu** a **bar, ktorý prišiel
neskôr než dva TF po svojom zatvorení, neobchodujú** (do logu ide „prisiel neskoro“). Ani jedno
nemení backtest ani paritu signálov.

**Jedna pozícia naraz.** Pine má `pyramiding=0`. Simulátor `scan_trades`, emulátor MultiCharts aj
Freqtrade (`max_open_trades=1`) preto ďalší vstup nevyplnia, kým beží pozícia. Engine IBS pritom
limitky kladie aj počas pozície a spolieha sa na platformu. NinjaTrader (`EntriesPerDirection=10`)
a MT5 ich vyplnili: 25. 9. 2026 NT otvoril druhý long popri prvom, ktorý TradingView nemal.
Oba adaptéry teraz vstup, ktorý príde počas pozície, **odložia**, teda nepošlú ho brokerovi.
Keď sa niektorý vstup vyplní, ostatné čakajúce vstupy stiahnu od brokera a odložia. Keď pozícia
skončí, odložené vstupy, ktoré engine medzitým nezrušil, pošlú znova. Engine o odložených
vstupoch stále vie a ruší ich timeoutom ako predtým. Naživo zostáva jedno okno: dve limitky
vyplnené v tej istej sekunde, skôr než príde zrušenie.

Export má okrem zámerov aj **`fill` riadky**. `a` je `in` (vstup) alebo `out` (výstup, v `b` je
meno výstupného orderu), `entry` je cena, `qty` počet kusov a `bar_open_ms` čas exekúcie v ms UTC.
Z nich sa skladajú obchody na porovnanie s TradingView. Naživo sa súbor zapisuje hneď
(dovtedy zaostával o hodiny).

## Parita s Python predlohou

C# jadro je prepis, nie nová stratégia — kontroluje sa bar po bare, nie počtom obchodov:

```bash
PY -m tester.compare.csharp_parity --from 2026-08-24 --to 2026-09-04
PY -m tester.compare.csharp_parity --profile docs/profily_archiv/ibs/btcusdt_3m_binance_ny_sl.json \
   --from 2025-09-04 --to 2026-09-04 --set tradeDirection=Indicator --set indAdx=true --set showElliott=true
```

Oba enginy bežia v tom istom `EngineRunner` (rovnaký model vyplnenia, HTF feeder, seeding) a na každom
bare sa porovnajú ordery, kresby, udalosti stavu, koniec seansy aj hodiny. Výsledok a čísla behov:
[merania/PARITA_ibsninja_2026-09-20.md](merania/PARITA_ibsninja_2026-09-20.md). V `pytest` to stráži
`tester/tests/test_csharp_parity.py` (syntetické bary so všetkým zapnutým, oba transporty, golden okno).

ORBNet proti ORB (burza `nas100` = Dukascopy NAS100 zo skladu, `mnq` = Databento MNQ):

```bash
PY -m tester.compare.csharp_parity --python orb --csharp orbnet --profile nas100_dukascopy_3m --exchange nas100 --from 2021-01-04
```

V Strategy Analyzeri (MNQ 12-26, 2026-03-01 – 09-10) sedí 207 z 207 vstupov s Testerom
(`tester.ninjatrader compare --strategy orbnet --profile nas100_dukascopy_3m`).
Výsledok: [merania/PARITA_orbninja_2026-09-24.md](merania/PARITA_orbninja_2026-09-24.md), v `pytest`
`tester/tests/test_csharp_parity_orb.py`. Pri ORB sa ukázala ďalšia pasca: Python 3.12 `sum()` nad
floatmi nie je cyklus, ale kompenzovaná (Neumaierova) suma — kde predloha píše `sum(...)`, C# volá
`PyMath.Sum`, kde píše cyklus, C# píše cyklus.

Na čo si dať pri prepise pozor (všetko sa už raz stalo alebo skoro stalo):

- **poradie operácií** — plávajúca čiarka nie je asociatívna; `sum()` je cyklus zľava doprava;
- `round()` v Pythone je bankárske = `Math.Round` (default `ToEven`); `int(x)` orezáva k nule;
- `sorted()` je stabilný, `List.Sort` nie; `dict` drží poradie vloženia;
- **časové pásma**: .NET Framework nepozná IANA mená (`America/New_York`) → `TimeZones` ich mapuje na
  Windows ID; neexistujúci a dvojznačný lokálny čas (prechod na letný/zimný) sa rieši ako Python `fold=0`;
- formát čísel v textoch: `PyFormat.Fixed` zaokrúhľuje ako Python `{x:.1f}`, vždy `InvariantCulture`;
- zdrojáky sú UTF-8 bez BOM → kompilátor dostáva `-codepage:65001` (šípky v štítkoch likvidity).

## NinjaTrader 8

```bash
PY -m tradebot.adapters.ninjatrader check      # preloží adaptér proti DLL nainštalovaného NinjaTradera
PY -m tradebot.adapters.ninjatrader install    # skopíruje jadro, adaptér, šablóny a profily
```

`install` kopíruje **zdrojáky** do `Documents\NinjaTrader 8\bin\Custom` (`AddOns\TradeBot\…` jadro a AddOn `TradeBotLiveAddOn` + `TradeBotLiveInstance`,
`Strategies\TradeBotStrategy.cs` adaptér, `Strategies\IBSNet.cs` a `ORBNet.cs` šablóny) a profily ako úplné configy
do `Documents\NinjaTrader 8\TradeBot\profiles\`. Potom v NinjaTraderi *New → NinjaScript Editor → F5*
a stratégia **IBSNet** alebo **ORBNet** na **minútový** graf. Netreba pridávať referenciu na DLL; po zmene jadra stačí
`install` zopakovať. `check` beží aj samostatne — chybu NinjaTrader API ukáže pri preklade, nie v grafe.

> **Chart Strategy (`TradeBotStrategy`) je na porovnanie s Testerom (Strategy Analyzer, graf), nie na živý účet.**
> Výnimka v `OnBarUpdate` NinjaTrader stratégiu vypne a managed approach pri tom zruší `SetStopLoss`/`SetProfitTarget`;
> `StartBehavior.WaitUntilFlat` po reštarte pozíciu neprevezme. Naživo obchoduje AddOn `TradeBotLiveAddOn` (nižšie):
> vlastné vlákno, strážca SL, pamäť obchodov cez reštart.

Čo adaptér robí:

| | |
|---|---|
| bar | `Calculate.OnBarClose`; čas baru = čas **zatvorenia** v pásme z *Options → General* → prepočet na čas otvorenia v ms UTC |
| detekčný TF zón | druhú sériu (`zoneDetectionTF` z profilu) si pridá sám (`AddDataSeries`), kŕmi ňou `HtfFeeder` |
| inštrument | `TickSize` a `PointValue` z `MasterInstrument`, krok množstva 1 kontrakt |
| ENTRY | managed: `EnterLong/ShortLimit` (live until cancelled), pri Pin Bar/Engulfing podľa `pbEngOrderType` market; SL/TP cez `SetStopLoss`/`SetProfitTarget` na meno vstupu (`LONG_<uid>`) |
| CANCEL / CLOSE | `CancelOrder`; `ExitLong/Short` na meno vstupu; koniec poslednej seansy dňa zavrie všetko (`tb_session_end`) |
| kontext pre engine | pozícia, mená **vyplnených** vstupov, denný limit výhier (platí od ďalšieho baru, ako v Pine) |
| plnenie orderov | na vlastnej 1m sérii (`FillDetailMinutes`, 0 = bary grafu) — náhrada za *Order fill resolution = High*, ktorú NinjaTrader pri viac sériách nepovolí |
| trailing | z `TradePlan.Trailing`, posúva sa na zatvorení baru grafu |
| kresby | `Draw.Rectangle/Line/Text/RegionHighlightX`, zmeny cez `DrawRegistry`; pozadie seáns je vypnuté (parameter) |
| predhistória | signál z baru pred `RequiredHistory` order nepošle; indikátory smeru sa rozbehnú na histórii grafu (bez seedingu, ako živá študia MultiCharts) |
| ovládanie | control súbor `TradeBot\control\<inštancia>.json` — pauza, flatten, profil (sekcia nižšie) |

### Live telemetria

Mimo Strategy Analyzera adaptér píše každý uzavretý bar, zámery enginu, prechody stavov, kresby
a vyplnenia u brokera do append-only JSONL spoolu `Documents\NinjaTrader 8\TradeBot\spool\<inštancia>\`
(`TB.LiveSpool` z jadra, inštancia = `ninjatrader_<účet>_<symbol>_<TF>m_<kľúč>`); agent hubu ho odtiaľ
posiela do webapp na kartu **Live**. Zapína ju parameter **„Live telemetria"** (`LiveTelemetry`,
predvolene zapnutá), v Strategy Analyzeri (`IsInStrategyAnalyzer`) sa nepíše nikdy. Chyba spoolu
stratégiu nezhodí — vypíše sa raz do Output a obchoduje sa ďalej; CSV export signálov (`ExportSignals`)
je od toho nezávislý. Schéma riadkov, cesta dát a Python strana: [LIVE.md](LIVE.md).

### Ovládanie na diaľku (control súbor)

Fáza 2 z [LIVE.md](LIVE.md): adaptér číta `Documents\NinjaTrader 8\TradeBot\control\<inštancia>.json`
(`{"mode": "enabled"|"paused"|"flatten", "profile": "…", "updated": ms, "by": "…"}`); inštancia je
názov adresára spoolu (`ninjatrader_Sim101_MNQ-12-26_3m_ibsnet`), bez telemetrie ju adaptér spočíta
rovnako (`LiveSpool.InstanceId`). Súbor píše hub cez agenta, alebo ručne:

```bash
PY -m tradebot.adapters.ninjatrader control list                                          # inštancie zo spoolu + control súbory
PY -m tradebot.adapters.ninjatrader control ninjatrader_Sim101_MNQ-12-26_3m_ibsnet --mode paused
PY -m tradebot.adapters.ninjatrader control ninjatrader_Sim101_MNQ-12-26_3m_ibsnet --mode enabled --profile nas100_dukascopy_3m
```

Zápis je atomický (tmp + `os.replace`); nezadané pole ostáva z existujúceho súboru; `TRADEBOT_NT_DIR`
presmeruje adresár (testy). Adaptér súbor kontroluje podľa mtime **pri každom bare** a **každé 2 s**
(`System.Timers.Timer` → `TriggerCustomEvent`, takže práca beží vo vlákne stratégie, nie v timeri);
v Strategy Analyzeri sa control ignoruje. Každá aplikovaná zmena ide do Output okna a do spoolu ako
`control` (`mode`, `profile`, `source`: `control` / `default` / `pending`) — vidno ju cez
`PY -m tradebot.live tail`.

| režim | čo adaptér robí |
|---|---|
| `enabled` | obchoduje; odložené vstupy (čakali počas pauzy) pošle brokerovi (`ReleaseParked`) |
| `paused` | zámer `entry` neposiela (engine si ho odpíše timeoutom ako nevyplnený); `cancel`, `close`, SL/TP a trailing bežia ďalej; odložené vstupy ostávajú odložené |
| `flatten` | raz zruší čakajúce vstupy a zavrie pozíciu (`tb_flatten`), potom ako `paused` |
| chýbajúci súbor | `enabled` + profil z parametrov (`source:"default"`); keď súbor zmizne za behu, adaptér sa k tomu vráti |

**Zmena profilu** (`profile` iný než beží) sa aplikuje, až keď je stratégia flat (žiadna pozícia,
žiadny sledovaný vstup — ani odložený); dovtedy visí (`control` so `source:"pending"`, opakuje sa
kontrola pri každom bare). Vynútenie = najprv `flatten`. Pri aplikovaní adaptér postaví nový engine
(`EngineRegistry.Create`), vynuluje sledované ordery, denné výhry, kresby a HTF feeder. Dve poctivé
obmedzenia, ktoré vyplývajú z NinjaTradera a nie z nás:

- **Bez predhistórie.** NinjaScript stratégii históriu grafu znova neprehrá — nový engine dostane len bary
  od výmeny. Adaptér preto po výmene drží `ready = false`, kým nový engine nedostane `RequiredHistory`
  živých barov (napr. 3m × niekoľko sto barov = hodiny až dni), a napíše `note` `warn`. Nie je to
  „čerstvý štart“ ako v MT5 (`OnInit` prehrá históriu). Jediná výnimka je zadarmo: keď control súbor
  s iným profilom existuje **už pri štarte** stratégie, výmena prebehne v `DataLoaded` pred prvým barom
  a história grafu sa prehrá do nového enginu. Správny spôsob v NinjaTraderi je stratégiu vypnúť a zapnúť —
  to z kódu nejde, rieši to AddOn (nižšie): po výmene profilu prehrá históriu z `BarsRequest` znova.
- **Informatívny TF sa nemení.** Séria zón (`zoneDetectionTF`) sa pridáva v `Configure` z pôvodného
  profilu; profil s iným TF adaptér odmietne (`note` `error`, beží ďalej starý engine, treba vypnúť/zapnúť).

### Beh bez človeka: AddOn `TradeBotLiveAddOn`

NinjaScript `Strategy` sa programovo zapnúť nedá (ani po reštarte NT — „Enabled“ je vždy klik).
`AddOnBase` NinjaTrader inštancuje sám pri štarte **a znova po každej rekompilácii `NinjaTrader.Custom.dll`**
(NT sleduje `bin\Custom` len keď beží; po `install` pri bežiacom NT nabehne nová generácia AddOnu do minúty,
pri štarte NT sa zmenené zdrojáky neprekladajú — vtedy `install` zopakuj, alebo F5 v NinjaScript Editore).
Živý beh bez človeka preto ide cez AddOn, ktorý namiesto grafu a managed orderov používa priamo API NinjaTradera:

```
tradebot/adapters/ninjatrader/TradeBotLiveAddOn.cs      supervízor: deploy.json → inštancie, pripojenie, log, generácie
tradebot/adapters/ninjatrader/TradeBotLiveInstance.cs   LiveInstance: BarsRequest → engine → Account.CreateOrder/Submit, spool, control
```

`install` ich kopíruje do `bin\Custom\AddOns\TradeBot\` (vedľa jadra), `check` ich prekladá.
Riadi ho **`Documents\NinjaTrader 8\TradeBot\deploy.json`** (píše ho driver agenta, `tradebot/live/drivers`,
alebo ruka):

```json
{"instances":[{"deployment":"dep-1","connection":"Simulated Data Feed","account":"Sim101",
               "instrument":"MNQ 12-26","tf":3,"strategy":"ibsnet","profile":"multicharts_mnq_3m"}]}
```

`"daily_stop": {"pct": 4, "zone": "America/New_York", "time": "18:00"}` nastaví denný stop účtu
([DAILY_STOP.md](DAILY_STOP.md)); **chýbajúci záznam = predvolený −4 % od 00:00 Europe/Prague**, vypína ho len
`"daily_stop": {"on": false}` (hub ho píše vždy výslovne). `"account_groups"` = loginy účtov, ktoré sa sčítavajú
(zámok duplicity). Chart stratégia ho má v skupine vlastností **Denný stop**. Kontrola rizika ráta aj čakajúce vstupy
všetkých inštancií účtu (rezervácie v jadre) a po fille sa robí znova — nad limit inštancia pozíciu zavrie.
NinjaTrader nedáva históriu dealov k začiatku dňa: inštancia spustená až po resete berie základ z prvého pozorovania
a hlási `account_guard base_late`. Pri route zapíše udalosti `guard` z MT5 exekútora ako `account_guard`.

Profil je `TradeBot\profiles\<stratégia>\<profil>.json`, inak `TradeBot\profiles\<profil>.json` (tam ich
dáva `install`), inak celá cesta; chýbajúci profil = záznam sa preskočí a zaloguje. Supervízor (vlastné
vlákno, štart 3 s po vzniku Control Center) číta súbor podľa mtime **každé 2 s** a znova pri zmene stavu
pripojenia: nový záznam spustí, odstránený zastaví (`bye removed`), zmenený reštartuje — okrem samotného
profilu: iný `profile` inštanciu nereštartuje, prepne sa za behu, keď je flat (ako cez control) —, neúspešný štart
(pripojenie dole, účet nepripojený) skúša každých 60 s. `instances: []` alebo chýbajúci súbor = nič nebeží.

Čo jedna `LiveInstance` robí (semantika je tá istá ako v `TradeBotStrategy.cs`, riadok po riadku):

| | |
|---|---|
| pripojenie, účet | `Connection.Connect` na meno z *Connections* (zdieľané medzi inštanciami, čaká do 60 s na `Connected`), účet podľa `Account.Name` |
| engine | `EngineRegistry.Create(kľúč, profil, InstrumentSpec z MasterInstrument, TF)`; informatívny TF z `CreateHtfFeeder` |
| bary | dva `BarsRequest` (graf: `RequiredHistory × 2` barov, informatívny TF: toľko, aby pokryl to isté okno); NT callbacky len kopírujú bary do vlastného zoznamu, engine beží v jednom vlastnom vlákne inštancie |
| uzavretý bar | bar je uzavretý, keď je za ním ďalší, alebo jeho čas zatvorenia + 1 s prešiel (tichý trh bez tickov ho inak nezavrie); HTF bar sa kŕmi pred barom grafu, s ktorým sa uzavrel; čas otvorenia = čas zatvorenia − TF, pásmo z *Options → General* |
| predhistória | história z BarsRequest sa prehrá do enginu s `ready:false` (bez orderov, `Realtime=false` v spoole), potom `Realtime=true`; bar starší než 2 × TF sa neobchoduje (`note warn`) |
| ENTRY | `Account.CreateOrder` + `Submit`, meno = id z enginu, `OrderEntry.Automated`, **GTC**; limit / stop-market / market podľa zámeru |
| SL / TP | po vyplnení vstupu dva ordery s tým istým `Oco`: stop-market `<id>:sl` a limit `<id>:tp`; čiastočný fill navýši objem cez `Account.Change`. Po prvom vyplnení `note` „vstup L1 LONG Limit 100 vyplneny x1 @100 - SL 95 poslany brokerovi, TP 110 poslany brokerovi“ (`info`; neodoslaný SL/TP `warn`, plán bez SL/TP „sa brokerovi neposiela“; pri route „v orderi MT5 exekutora“) |
| CANCEL / CLOSE | `Account.Cancel`; CLOSE = najprv zrušiť SL/TP, trhový výstup `<id>:tb_close` ide až po potvrdení zrušenia (inak by sa SL mohol vyplniť v tej istej sekunde a trh by otvoril opačnú pozíciu), po 10 s bez potvrdenia ide aj tak; koniec seansy `tb_session_end`, control `tb_flatten`. Keď sa počas rušenia vyplní SL/TP, trhový výstup sa neposiela a `note warn` „market close … nema co zatvorit - poziciu medzitym zavrel Stop loss @…“ (na MT5 to isté vráti broker ako 10036). Odmietnutý trhový výstup ide znova s odstupom 2, 4, 8 … 60 s (nie každé 2 s); od 3. neúspechu medzi pokusmi **SL/TP znova stoja** — pozícia cez noc bez stopu neostane |
| zrušený vstup | vstup, ktorý stratégia zrušila (CANCEL, flatten / EOD, nahradený tým istým id, zvyšok po zavretí pozície), sa stráži ďalej, kým broker zrušenie nepotvrdí: nepotvrdené sa po 5 s ruší znova, a **fill, ktorý príde skôr, sa prevezme a hneď zavrie trhom** (`note error`; ak je id už obsadené novým vstupom, pod kľúčom `<id>~late`). Nový vstup s tým istým id sa pošle až po potvrdení zrušenia starého. Pri CLOSE sa ruší aj nevyplnený zvyšok čiastočne vyplneného vstupu |
| strážca SL | každú sekundu: vyplnený vstup bez živého SL (neodoslaný, odmietnutý, zrušený zvonka) dostane po 2 s SL/TP znova; po 3 neúspechoch sa zavrie trhom (`note error`). Odmietnutá len **zmena** SL (trailing) pozíciu nezatvára — SL stojí na starej cene a posun sa skúsi na ďalšom bare |
| strážca feedu | počas seansy inštrumentu (`TradingHours`) musí každý TF prísť bar; keď posledný je starší než 2 TF + 1 min, `note error` (webapp, Telegram), znova každých 15 min, kým bary nezačnú chodiť — `hb` ide ďalej, takže bez toho by webapp hlásila len „trh zatvorený“ |
| jedna pozícia naraz | vstup počas pozície sa odloží (a čakajúci s tým istým menom stiahne), po skončení pozície sa pošle — ako `ParkOthers/ReleaseParked` v Strategy; cudzia pozícia účtu na inštrumente sa počíta tiež (žiadny druhý vstup, engine ju vidí ako `PositionSize`) |
| trailing | `TradePlan.Trailing` na zatvorení baru: `StopPriceChanged` + `Account.Change` na SL orderi, do spoolu `order a:"modify"` |
| denný limit výhier | `max_daily_wins` zo `Stats()`, výhra = výstup SL/TP so ziskom > 0, platí od ďalšieho baru |
| fily | `Account.ExecutionUpdate` filtrované na vlastné mená; `fill` `in`/`out` s menom výstupu `Stop loss` / `Profit target` / `tb_close` / `tb_session_end` / `tb_flatten` |
| spool | `LiveSpool` v `TradeBot\spool\ninjatrader_<účet>_<symbol>_<TF>m_<kľúč>\` (symbol = `MasterInstrument.Name`, teda `MNQ`), `tester:false`; pri konci `stat` + `bye` (`removed`, `changed`, `terminated`, `superseded`, `profile_switch`) |
| control | `TradeBot\control\<inštancia>.json` každé 2 s a pri každom bare, režimy ako v Strategy; **zmena profilu** (keď je flat) = nový engine, nová session spoolu a **história z BarsRequest sa prehrá znova** — čerstvý štart, aj iný informatívny TF (nový BarsRequest); **nové parametre pri rovnakom názve** (hub prepíše `profiles\<stratégia>\<profil>.json`, názov sa nemení) inštancia zistí podľa mtime súboru každé 2 s a prepne ich rovnako — bez nej by bežala na starých až do reštartu |
| kresby | AddOn graf nemá — idú do spoolu (webapp karta Live) a do feedu pre indikátor `TradeBotLiveView` (nižšie „Graf naživo“) |
| flatten po reštarte | režim `flatten` z control súboru sa po prevzatí obchodov spred reštartu (`RestoreState`) uplatní aj na ne |
| zastavenie | zruší čakajúce vstupy, **pozíciu nechá** (jej SL/TP sú GTC ordery na účte), zatvorí BarsRequesty a spool; flatten je vec control súboru |
| generácie | po rekompilácii NT inštancuje AddOn znova, ale staré vlákno nezmizne — každá generácia si zapíše token do `AppDomain` a stará sa zastaví (`bye superseded`), inak by bežali dve kópie |
| chyby | každý NT callback v `try/catch`; log okno *NinjaScript Output* a `TradeBot\logs\addon_<čas>.txt`; NT UI vlákno sa nikdy neblokuje |

Sledovanie:

```bash
PY -m tradebot.live tail --instance ninjatrader_Sim101_MNQ_3m_ibsnet -n 30    # hello, bar, order, draw, fill, control, note, bye
PY -m tradebot.adapters.ninjatrader control ninjatrader_Sim101_MNQ_3m_ibsnet --mode paused
PY -m tradebot.adapters.ninjatrader control ninjatrader_Sim101_MNQ_3m_ibsnet --mode enabled --profile golden_binance_btcusdt_3m   # keď je flat: nový engine + prehratie histórie
type "%USERPROFILE%\Documents\NinjaTrader 8\TradeBot\logs\addon_*.txt"
```

**Preklad bez človeka** (fáza 2c, `python -m tradebot.adapters.ninjatrader compile`, `install --compile`,
driver agenta `install_code`) — čo sa skúšalo 28. 9. 2026 a ako to dopadlo:

1. **MSBuild z .NET Frameworku** (`C:\Windows\Microsoft.NET\Framework64\v4.0.30319\MSBuild.exe`) na
   `Documents\NinjaTrader 8\bin\Custom\NinjaTrader.Custom.csproj`: **neprejde**. Projekt je SDK-style
   (`<Project Sdk="Microsoft.NET.Sdk">`, `LangVersion 13.0`, `TargetFramework net48`, NuGet
   `PackageReference` na Actipro SyntaxEditor) — starý MSBuild ho ani nenačíta (`MSB4041`), a .NET SDK
   ani Visual Studio na stroji nie sú. Aj keby prešiel, `OutputPath` je `bin\Release\` pod `bin\Custom`,
   nie `bin\Custom\NinjaTrader.Custom.dll`, ktorú NT načítava; NT prekladá vlastným kompilátorom
   v procese. Helper `nt_compile_msbuild` to hlási ako neúspech (nie výnimku).
2. **F5 v NinjaScript Editore cez pywinauto** (`nt_compile_via_editor`, backend UIA): nájde okno
   `NinjaScript Editor - …` bežiaceho `NinjaTrader.exe`, dá mu fokus a pošle `{F5}` — presne to, čo by
   stlačil človek. **Funguje**: `NinjaTrader.Custom.dll` sa zmenila **do 2 s**, AddOn zapísal nový
   `TradeBot\logs\addon_<čas>.txt` so `start generacia e55cca88` do 2 s, stará generácia skončila
   (`koniec (terminated)`) a inštancia `ninjatrader_Sim101_MNQ_3m_ibsnet` z `deploy.json` nabehla znova
   v novej session (BarsRequest, predhistória prehratá, control prečítaný). Úspech sa posudzuje podľa
   zmeny mtime DLL + novej generácie v logu (bez nej: DLL nová, ale AddOn nenabehol — varovanie).
   Keď editor nie je otvorený, skúsi ho otvoriť z Control Center (`New → NinjaScript Editor`) — táto
   vetva je **neoverená** (pri teste už editor bežal). Chybu prekladu helper nevie prečítať — hlási len,
   že sa DLL do 90 s nezmenila; chyby sú v okne editora.
3. NT musí **bežať** (login je ručný, na tomto stroji nie je zapamätaný — NT sa preto z kódu
   nereštartuje); keď nebeží, `install` zdrojáky nakopíruje a marker `TradeBot\installed.json` má
   `compiled: false` (driver ho nepočíta ako nainštalovaný kód, hlási chybu a agent to skúsi znova).

`pywinauto` je voliteľná závislosť (extra `live`, len Windows): inštaluje ju `deploy/freqtrade/scripts/setup.ps1`
aj `deploy/agent/install-agent.ps1`, a keď na stroji predsa chýba, agent si ju pri preklade doinštaluje sám
(`pip install pywinauto>=0.6.8` do svojho `.venv`).

**Čo musí človek urobiť raz** (asistent má okno NT len na čítanie, klikať nemôže):

1. NT login s „Remember“ — AddOn štartuje až po prihlásení; heslo z kódu nejde a nikdy sa nezadáva za človeka.
   Login dialóg NT konta si meno a heslo pamätá, ale tlačidlo **Log In** je stále klik.
2. Pripojenie nakonfigurované v *Connections* (Simulated Data Feed, alebo broker/dáta); `Connection.Connect`
   si AddOn zavolá sám, voliteľne *Connect on startup*.
3. `PY -m tradebot.adapters.ninjatrader install --compile` pri **bežiacom** NT — zdrojáky sa nakopírujú a preklad
   spustí F5 v NinjaScript Editore (pywinauto); AddOn nabehne v novej generácii bez reštartu. Z webapp to isté
   robí „Aktualizovať kód“ (docs/LIVE.md, fáza 2c). Bez `--compile` (a bez `compile`) F5 stlačí človek.

**Obmedzenia** (poctivo):

- Ordery sú **GTC** (Strategy mala tiež GTC); `Day` by NinjaTrader zrušil na konci dňa, a s `paused` by sa nevrátili.
- Bez vlastného grafu (kresby ukáže indikátor `TradeBotLiveView`, nižšie); Playback Connection nie je podporovaný (čas z `Globals.Now` a `BarsRequest`
  na Playback neoverené).
- Seedované indikátory (Supertrend/ADX na vlastnom TF) sa nesejú — rozbehnú sa na histórii grafu ako v Strategy.
- Vlastnú pozíciu z predošlého behu AddOn **prevezme** (nižšie „Reštart s otvorenými obchodmi“); cudziu (z grafu,
  Chart Trader, iná inštancia) len rešpektuje — žiadny druhý vstup, engine ju vidí, nič na nej nemení.
- Dve inštancie tej istej stratégie na tom istom účte a inštrumente (iný TF) by si mohli pomiešať mená
  orderov (id z enginu sa môžu zhodovať) — nerob to.
- Ako v každom živom adaptéri: dve limitky vyplnené v tej istej sekunde, skôr než príde zrušenie, dajú dve pozície.

Stav k 28. 9. 2026 (Sim101, MNQ 12-26, 3m, `ibsnet`, `multicharts_mnq_3m`, `addon_20260928-095036.txt`): po `install`
NinjaTrader nové zdrojáky **sám nepreložil** (F5 v NinjaScript Editore musel stlačiť človek), ale po preklade
**inštancoval AddOn znova bez reštartu** a nová generácia nabehla sama: `deploy.json` prečítaný, Simulated Data Feed
Connected, Sim101 Connected, engine (predhistória 84 barov, 5m informatívny TF), spool
`spool\ninjatrader_Sim101_MNQ_3m_ibsnet\`, control súbor (`paused`) prečítaný, `BarsRequest` 173 × 3m + 112 × 5m,
predhistória prehratá (172 barov, `ready:false`), prvý živý uzavretý bar s `ready:true` presne na konci minúty
(`bar … 07:48 … ready=True`, zóna, kresby, `final`). `control --mode enabled` zaúčinkoval do 5 s.
Živé bary chodia každé 3 min presne na konci minúty (`t` = koniec baru + ~0,25 s). `--mode flatten` → `FLATTEN (control)`
do 5 s; `--mode enabled --profile golden_binance_btcusdt_3m` (flat) → `novy engine z profilu … prehravam historiu znova`,
`predhistoria prehrata: 175 barov grafu, 112 barov 5m`, nová session spoolu (`bye profile_switch` + `hello` s novým
profilom); `deploy.json` `{"instances":[]}` → `odstranena z deploy.json - zastavujem`, `koniec (removed)`, `stat` + `bye removed`;
späť do `deploy.json` → nová inštancia do 5 s (`hello`, `paused`, BarsRequest, prehratie). **Neoverené**: ordery a fily
na Sim101 — Simulated Data Feed sa v okne testu hýbal o 2 body a engine žiadny vstup neposlal; cesta
`CreateOrder/Submit/OCO/ExecutionUpdate` je napísaná podľa PoC (tam market order na Sim101 prešiel), ale prvý živý fill
z AddOnu ešte čaká.

#### Reštart s otvorenými obchodmi

AddOn inštanciu reštartuje pri zmene `deploy.json`, aktualizácii kódu, reštarte NinjaTradera alebo Windows. Pozícia
ostáva na účte aj so svojimi SL/TP (GTC ordery `<id>:sl` / `<id>:tp`), ale nový beh by o nej bez pamäte nevedel: fill
jej stopu by bral ako cudzí, telemetria by výstup nikdy nedostala a trailing ani koniec seansy by na ňu nesiahli
(16. 10. 2026: VWAP ORB short na MNQ, ktorého stop sa vyplnil až 21. 10. pod iným behom — webapp ukazovala −1).
Ako MT5 (`RestoreState`, [MT5.md](MT5.md)) preto inštancia píše pri každej zmene (fill, vstup, trailing, nový bar)
stav do `Documents\NinjaTrader 8\TradeBot\state\<inštancia>.json` (atomicky tmp + presun, nezmenený sa neprepisuje):
sledované vstupy s plánom (smer, vstup, SL, TP, plánovaný počet, `sd`, trailing — aktivácia a odstup, extrém,
posledný stop), čas odoslania a vyplnenia, otvorený objem, posledný spracovaný bar a denný limit výhier.

Po štarte (**po** predhistórii, ktorá beží bez obchodov) ho `RestoreState` zladí s účtom — zdroj pravdy je účet, stav
dodá plán, ktorý na účte nie je:

- **SL/TP na účte žijú** → pozícia beží: prevezme sa s plánom zo stavu, SL z orderu na účte (trailing pred reštartom),
  extrém trailingu dobehne bary, ktoré počas výpadku prešli. Chýba jeden z dvojice alebo nesedí objem → položí sa znova.
- **výstup počas výpadku** (exekúcia účtu s menom `<id>:*` po vyplnení) → ide do spoolu ako `fill` (`Stop loss` /
  `Profit target` / `tb_*`) s cenou a časom z exekúcie, SL/TP so ziskom do denného limitu výhier.
- **vstup vyplnený počas výpadku** (exekúcia s menom `<id>`) → `fill` vstupu; keď ho pozícia účtu ešte nesie, prevezme
  sa a dostane SL/TP (na flat účte by nové SL/TP otvorili pozíciu); zvyšok
  čakajúceho vstupu sa zruší. Čakajúci vstup bez vyplnenia sa u brokera zruší — engine po predhistórii o ňom nevie
  a platný vstup pošle znova.
- **ani SL/TP, ani exekúcia** (NinjaTrader bol dole a exekúcie spred pripojenia nemá) → rozhodne pozícia účtu: v smere
  obchodu a aspoň s jeho objemom sa prevezme (a dostane SL/TP), inak sa zapíše `warn`, že výstup je len v histórii účtu.

Súhrn ide do telemetrie ako `note` („po reštarte prevzatých N pozícií …“). Iné ordery a pozície na inštrumente sa
nemenia. Trailing s vlastným stopom (potomok `TrailingPlan`, napr. stop na VWAP) sa do stavu nezapíše — prevzatá
pozícia má potom pevný stop a inštancia to pri prevzatí ohlási (`note warn`). Zatváranie, ktoré reštart prerušil
(engine pozíciu zavrel, trhový výstup ešte neodišiel), si stav pamätá (`closing`) a nový beh ho dokončí — engine
o pozícii po predhistórii nevie a znova by ju nezavrel (audit M-LIVE-9).

**Mŕtvy rad barov** (zvyšok auditu N-LIVE-7): keď je účet pripojený 60 s a bar počas seansy neprišiel 10 minút,
`BarsRequest` po reconnecte ostal mŕtvy a sám sa neobnoví. Inštancia to ohlási (`note error`) a skončí s dôvodom
`feed_dead`; AddOn ju do minúty spustí znova (nový `BarsRequest`, predhistória, pozície zo stavu ako vyššie). Najviac
raz za 30 minút na inštanciu, nie počas zatvárania a nie 10 minút pred koncom dňa podľa hodín (EOD). Po prestávke
a víkende sa čaká od začiatku bežiacej seansy (`SessionIterator.ActualSessionBegin`), nie od posledného baru pred
zatvorením — inak by alarm aj reštart prišli v sekunde otvorenia. Webapp na karte Live vstup bez zatvorenia, ktorý už nebeží (neskôr ďalší vstup, cena
prešla SL / TP), do pozície nepočíta — rovnako ako stránka výsledkov (`tester.dashboard.live.trades_of`).
**Neoverené naživo**: preložené proti NinjaTrader 8, ale reštart s otvorenou pozíciou na Sim účte ešte nebežal.

**Signály sú rovnaké, fill model nie** — to platí pre každú platformu. Strategy Analyzer plní limitku
podľa svojho *Order fill resolution*; pre porovnateľné čísla nastav *High* s 1-minútovou sériou (to je
to isté, čo `--timeframe-detail 1m` vo Freqtrade). Závery pre NinjaTrader patria behom v NinjaTraderi.

#### Ordery do MT5 (route)

Záznam v `deploy.json` s `route` neobchoduje na účte NinjaTradera. Jeho ordery idú do MT5 exekútora
`TradeBotExecutor` na tom istom stroji ([ROUTING.md](ROUTING.md)):

```json
{"deployment":"dep-7","connection":"Rithmic","account":"Sim101","instrument":"MNQ 12-26","tf":3,
 "strategy":"ibsnet","profile":"multicharts_mnq_3m",
 "route":{"via":"mt5","to":"mt5exec_5012345-FTMO-Demo","symbol":"US100.cash","price":"basis","scale":1,
          "qty":{"mode":"value"},"magic":0}}
```

NinjaTrader dáva len dáta. Účet záznamu (`Sim101`) je len meno v id inštancie a jeho ordery ani fily
inštancia nesleduje (žiadne `OrderUpdate`/`ExecutionUpdate`). `magic: 0` = magic sa spočíta z id inštancie.
Zmena `route` je zmena záznamu, takže inštancia sa reštartuje. Čo inštancia robí inak než na vlastnom účte:

| | |
|---|---|
| vstup | `BridgeMaster.Entry`: plán v cenách NT, `ref` = zatvorenie baru, `exp` market 10 s / limit a stop 1 TF, `life` od enginu + `cancel_at` = koniec seansy inštrumentu (`TradingHours`) |
| zrušenie, zatvorenie | `cancel` / `close` s menom výstupu (`tb_close`, `tb_session_end`, `tb_flatten`); jedna pozícia naraz a odkladanie vstupov ako lokálne, len zrušenie potvrdí až `cancelled` z MT5 |
| trailing | na zatvorení baru NT ako doteraz, posun ide ako `modify` (exekútor ho prekotví na svoj fill) |
| SL/TP, strážca SL | v orderi u brokera a v exekútore; `GuardExits`, `CloseTimeouts`, `ReconcileExternal` a kontrola starého kontraktu v route nebežia (rollover NT na MT5 nemá vplyv) |
| fily | udalosti `fill` z `evt.jsonl` (čítanie každých 250 ms); do spoolu idú v **cenách NT** (`price_nt`), cena MT5 je v logu |
| pozícia pre engine | súčet vlastných sledovaných vstupov (`pos_of: route` v `hb`), nie pozícia účtu NT |
| stav exekútora | každú sekundu `nt.hb` + `RouteStatus` z heartbeatu exekútora; zlý stav trvajúci 5 s → `note` (`error`, Telegram), pole `route` v `hb`; kým nie je `ok`, nové vstupy sa zahadzujú (`warn`), `cancel`/`close` čakajú v `cmd.jsonl`; návrat na `ok` → `sync` |
| reštart | sledované ordery zo stavu (`state\<inštancia>.json`) + `sync`. Fily z výpadku prídu z `evt.jsonl` od kurzora. `snapshot` potom zahodí, čo u exekútora už nie je; neznámy čakajúci vstup u exekútora zruší, neznámu pozíciu prevezme bez plánu (SL/TP stoja u brokera) |
| zastavenie | čakajúce vstupy sa rušia **len pri odstránení** záznamu (`removed`). Pri reštarte NT, novom kóde či páde ostávajú, lebo vstup nesie svoj `life` |

Preložené proti NinjaTraderu 8 (`check`), **naživo ešte nebežalo** — overí sa spolu s exekútorom na MT5 demo
(ROUTING.md, „Ručný test exekútora“).

#### Graf naživo: indikátor `TradeBotLiveView`

AddOn nemá graf, takže kresby enginu, ordery a fily by v NinjaTraderi nebolo vidno. Každá inštancia ich preto drží
v `LiveViewFeed` (`TradeBotLiveFeed.cs`) a zverejní ho v `LiveViews` — statický zoznam v tom istom procese
NinjaTradera. Indikátor **TradeBotLiveView** (`install` ho dáva do `bin\Custom\Indicators`) si na grafe nájde feed
podľa inštrumentu (`MasterInstrument.Name`, MNQ graf ukáže MNQ 12-26 aj 03-27) a TF grafu a kreslí:

| | |
|---|---|
| kresby | zóny, TP/SL boxy, štítky, čiary, pásy — to isté ako chart stratégia (`Paint`), čas otvorenia baru inštancie + TF |
| ordery | čakajúci vstup sivou prerušovanou, pozícia modrou plnou, SL červenou, TP zelenou — od odoslania / vyplnenia po posledný bar, s popisom `ibsnet L1 SL` |
| fily | vstup long šípka hore, short šípka dole, výstup zlatý kosoštvorec (posledných 500 na inštanciu) |

Vlastnosti: **Strategia** (kľúč, prázdne = všetky inštancie na inštrumente a TF, napr. tri stratégie na MNQ 3m naraz),
**Ucet**, **TF inštancie** (0 = TF grafu; graf iného TF, napr. 1m, potrebuje TF inštancie vyplnené), **Dni dozadu**
(predvolene 5 — staršie kresby sa nekreslia, na dlhej histórii by spomalili graf) a prepínače kresieb, orderov, filov
a pozadia seáns. Indikátor len zobrazuje: nič neposiela, inštanciu neovplyvní; zatvorenie grafu ju nezastaví.
Nastavenie si NinjaTrader pamätá vo workspace, takže sa pridáva raz.

Synchronizácia: pri každom ticku a raz za sekundu (System.Timers.Timer → `TriggerCustomEvent`, keď trh stojí). Feed
drží aktuálny stav objektov a log id zmenených objektov; indikátor dostane len zmeny od posledného čítania. Nové
prehratie histórie (nový profil) alebo zhustenie logu zvýši epochu a reštart inštancie dá nový feed — indikátor vtedy
svoje kresby zmaže a nakreslí všetko znova. Po rekompilácii (nový kód) AddOn spustí novú generáciu a indikátor sa
napojí sám, keď inštancia znova nabehne. Bez inštancie ukáže v rohu grafu, čo hľadá.

Preložené proti NinjaTraderu 8 (`check`), **na živom grafe ešte neoverené**.

### Test v Strategy Analyzeri proti Testeru

NinjaTrader nemá históriu, kým nie je pripojený poskytovateľ dát — a aj potom by to boli iné sviečky
než v sklade Testera. Preto sa dáta do neho **importujú z nášho skladu** a signály sa z neho
**exportujú späť**:

```bash
PY -m tester.ninjatrader export --instrument mnq_databento --contract "MNQ 12-26" --from 2026-03-01 --to 2026-09-10
#   -> data/ninjatrader/MNQ 12-26.Last.txt   (1m, čas zatvorenia baru, UTC)
```

1. *Tools → Import → Historical Data*: súbor vyššie, **Format** „NinjaTrader (end of bar)",
   **Data type** Last, **Time zone UTC**.
   Pred behom nastav *Tools → Options → Market data → Merge policy* na **Do not merge**: s predvoleným
   „Merge back adjusted" NinjaTrader pre staršie dátumy číta vtedajšie kontrakty (`MNQ 03-26`, `06-26`…),
   ktoré import nemá — beh potom skončí za sekundu, bez jedinej zóny a orderu (adaptér to vypíše do
   Output okna: „PRILIS MALO DAT").
2. *New → Strategy Analyzer*: Backtest, stratégia **IBSNet**, inštrument `MNQ 12-26`, **Minute 3**,
   obdobie importu, *Order fill resolution* **Standard** — „High" NinjaTrader pre stratégiu s viac sériami
   nepovolí; jemné plnenie si adaptér robí sám (parameter „Detail plnenia (min)" = 1 pridá 1m sériu
   a ordery idú na ňu, obdoba `--timeframe-detail 1m`); v parametroch stratégie zapni
   **„Exportovat signaly"** (profil nechaj prázdny = `multicharts_mnq_3m`). *Run*.
3. Porovnaj, čo engine chcel v NinjaTraderi a čo v Testeri nad tými istými barmi:

```bash
PY -m tester.ninjatrader compare --instrument mnq_databento --profile multicharts_mnq_3m --from 2026-03-01 --to 2026-09-10
```

`compare` číta najnovší export z `Documents\NinjaTrader 8\TradeBot\logs\` a porovná **vstupy** (bar,
cena, SL, TP, veľkosť) a **prechody stavov zón 0–3** — to, čo na fill modeli nezávisí a sedieť má.
Stavy 4–5 (vyplnenie, OCO, timeout) sa rozísť smú: NinjaTrader plní po svojom. Referencia na tomto
okne: 83 vstupov, 2 438 udalostí stavu.

Stav k 2026-09-20: prvý beh v Strategy Analyzeri prebehol a **signály sedia s Testerom úplne** —
83 z 83 vstupov (bar, cena, SL, TP, veľkosť) a 1 988 z 1 988 prechodov stavov zón; výsledok sa líši len
fill modelom (78 obchodov, +6 974 $, PF 1,87 proti 71, +6 150 $, PF 1,861 v emulátore). Čísla:
[merania/PARITA_ibsninja_2026-09-20.md](merania/PARITA_ibsninja_2026-09-20.md). Neoverené ostáva: živý
graf (realtime prechod, kreslenie) a shorty v NinjaTraderi (profil MNQ je long-only; trailing v ňom zapnutý je).
Ovládanie okna NinjaTradera je pre AI asistenta len na čítanie — import a Run musí naklikať človek.

## Rolovanie futures: história vynecháva, naživo nie (SMERNICA V2 U5, `34_A` A9)

Backtest (Python emulátor aj natívny C# emulátor) stratégii, ktorá číta predošlú seansu (`StrategySpec.prior_session`,
filter špičky, denný HTF), **neplní vstupy v seanse dňa rolovania a v 1 seanse po ňom** (`skip_roll` auto,
`tradebot/core/rolls.py`; vstup v okne broker zamietne a po okne sa nevyplní). **NinjaTrader ani MT5 to dnes nerobia** —
naživo sa v tieto dni obchoduje. Živé obchody a história sa preto v okolí rolovania líšia (pravidlo „TV naživo = história“).

Návrh (čaká na súhlas používateľa, správanie naživo sa bez neho nemení):
1. pole `skipRoll` (bool, default zhodný s Pine = false) do `PORT_ONLY_FIELDS` stratégií s `prior_session`, v Python aj
   C# engine — engine v okne nepošle vstup (nie emulátor), takže história aj live majú to isté;
2. dátumy rolovaní pre živé adaptéry z `rolls.json` (NT: kalendár rolovania kontraktu, MT5 CFD sa neroluje — tam
   `skipRoll` nemá zmysel a ostáva vypnutý);
3. alebo trvalé riešenie U5.2: indikátory naprieč dňami na back-adjustovanom rade, potom sa skip-roll zruší úplne.

**Od 16. 12. 2026 (U5.2 bod 6) platí riešenie 3.** Backtest predvolene beží s `--roll-adjust on`: stratégia
s `roll_adjusted` prenásobí stav naprieč dňami na prvom bare nového kontraktu a okná `skip_roll` auto nemá (okrem configu
s HTF ≥ 1 deň). Živý kód sa nemení:
- inštancia (`TradeBotLiveInstance.cs`) beží na jednom kontrakte nasadenia a berie jeho bary s `MergePolicy.DoNotMerge`;
- rolovanie = nové nasadenie na nový kontrakt; nový engine prehrá predhistóriu z barov nového kontraktu, takže jeho stav
  je v mierke nového kontraktu a v rade engine skok nie je;
- `MarketContext.RollJump` preto ostáva 1.0 (skok navyše by stav prenásobil dvakrát);
- backtest `on` robí to isté pomerom: stav × skok. Zvyšný rozdiel: predhistória naživo sú ceny nového kontraktu, backtest
  má ceny starého × skok; čakajúci vstup pri rolle backtest zruší, naživo ostáva na starom kontrakte
  (`OldContractCheck`) a rieši ho operátor;
- graf so stratégiou (`TradeBotStrategy.cs`) má rovnaké správanie pri politike zlúčenia „Merge back adjusted“ alebo „Do not
  merge“; pri „Merge non back adjusted“ by skok v rade bol;
- pri štarte (`State.DataLoaded`) preto `TradeBotStrategy.cs` číta `Instrument.MasterInstrument.MergePolicy`; pri
  `MergeNonBackAdjusted` zapíše varovanie do Output a mimo Strategy Analyzera aj do logu NinjaTradera, pre každý engine
  (príznak `roll_adjusted` je len v Python `StrategySpec`);
- pri `UseGlobalSettings` NinjaScript globálnu politiku z *Tools → Options → Market data* nečíta; stratégia do Output
  napíše pripomienku a politiku over operátor;
- MT5 obchoduje CFD bez rollov, skok tam nevzniká.

## Ako pridať ďalšiu stratégiu s C# jadrom

1. `tradebot/strategies/<kľúč>/ports/csharp/` — config (`*Config.cs`, polia menom zhodné s Python configom),
   engine s `[TradeBotEngine("kľúč", "titulok")]` a konštruktorom
   `(Dictionary<string, object> config, InstrumentSpec inst, int chartTfMinutes)`.
   Variant existujúcej C# stratégie (ako `vwaporb` z `orb`) dedí: config z jej configu (`Fill<T>`, vlastné
   enumy cez `ConvertField`, zmenené defaulty v konštruktore — `test_csharp_core.py` ich číta), engine z jej
   enginu cez háčiky zhodné s Pythonom (`BreakAllowed`, `StopLevel`, `TargetLevel`, `SpawnExtraZones`…).
2. `tradebot/strategies/<kľúč>/` ako každá iná stratégia ([STRATEGIE.md](STRATEGIE.md)), len
   `engine_factory=csharp_engine_factory("kľúč")` a `csharp_dir=…`; `engine.py` v Pythone nie je.
3. `tradebot/strategies/<kľúč>/platforms/ninjatrader/<Meno>.cs` — potomok `TradeBotStrategy` s `EngineKey`
   (inštalátor zbiera šablóny zo všetkých balíkov, `core.paths.platform_templates`).
4. Keď má stratégia Python predlohu, porovnaj ju cez `tester.compare.csharp_parity --python … --csharp …`
   a opíš paritu v `tradebot/strategies/<kľúč>/parity.json` (predloha, trh, okno, profily — aj tie, ktoré prešli
   smernicou); `tester/tests/test_csharp_parity_packages.py` ju nájde sám a C# port bez nej neprejde (vzor `orb15net`).
5. `tradebot/strategies/<kľúč>/platforms/mt5/<Meno>.mq5` — dva `#define` a `#include` (inštalátor aj driver ich
   berú zo všetkých balíkov).
