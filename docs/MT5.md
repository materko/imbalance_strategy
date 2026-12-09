# MetaTrader 5 nad C# jadrom

Štvrtý hostiteľ toho istého C# jadra (po Freqtrade moste, NinjaTraderi a stdio hostiteľovi).
IBSNet a ORBNet sa pre MT5 **neprepisujú**: `tradebot/core/ports/csharp/TradeBot.Core` a `tradebot/strategies/<kľúč>/ports/csharp/`
nepoznajú žiadnu platformu, MT5 dostane preloženú `TradeBot.dll` a Expert Advisor v MQL5 je len
ďalší adaptér okolo nej — presne ako `TradeBotStrategy.cs` v NinjaTraderi.

```
tradebot/core/ports/csharp/TradeBot.Core/StaticHost.cs        statická fasáda (globálny namespace): engine pod handle, vstupy/výstupy ako EngineHost
tradebot/adapters/mt5/TradeBotEA.mqh      generický Expert Advisor (bary → engine → JSON → CTrade), export signálov
tradebot/adapters/mt5/TradeBotJson.mqh    minimálny JSON parser (MQL5 JSON nečíta)
tradebot/adapters/mt5/TradeBotDraw.mqh    DrawCommand → objekty grafu (zóny, čiary, popisky, pozadie, update, delete)
tradebot/strategies/<kľúč>/platforms/mt5/<Meno>.mq5   šablóna EA: TRADEBOT_ENGINE_KEY + default profil + include
deploy/mt5/TradeBotExecutor.mq5           EA exekútora (smerovanie orderov z NT, docs/ROUTING.md)
tradebot/adapters/mt5/TradeBotImport.mq5  skript: Custom symbol z CSV 1m sviečok skladu (UTC)
tradebot/adapters/mt5/presets/*.set       parametre skriptu a EA (tester, kreslenie, živý beh)
deploy/mt5/ini/*.ini                      štartovacie ini terminálu: import symbolu, beh v Strategy Testeri, živý beh bez človeka
tradebot/adapters/mt5/__main__.py         inštalácia do terminálu (DLL, include, šablóny, skript, profily), csv, run, control
tester/tests/test_mt5_static_host.py      fasáda musí dať bar po bare to isté, čo most do Freqtrade
tradebot/core/ports/csharp/TradeBot.Core/Bridge.cs            smerovanie príkazov: stratégia v NinjaTraderi, ordery v MT5 exekútore (StaticHost.Bridge*, docs/ROUTING.md)
tradebot/adapters/mt5/TradeBotExecutor.mqh  exekútor bez stratégie (šablóna deploy/mt5/TradeBotExecutor.mq5): jeden na účet, všetky
                                          symboly route, len hedging; ručný test `python -m tradebot.live.bridge` (docs/ROUTING.md)
```

## Prečo fasáda

MT5 nie je .NET aplikácia, ale MQL5 od buildu 2400 vie **importovať .NET assembly priamo**
(`#import "TradeBot.dll"`): MetaEditor si sám vygeneruje obal. Obmedzenie (overené sondou
25. 9. 2026): vidí len **verejné statické metódy tried bez namespace** s `int/long/double/bool/
string`, ich poľami a `ref` — trieda v namespace (`TradeBot.Core.X`) nie je vidieť vôbec, inštancie,
štruktúry ani výnimky neprejdú. `EngineHost` je inštančná trieda v namespace, preto má jadro
`StaticHost` v globálnom namespace (jediná taká trieda v jadre), v MQL5 `StaticHost::Metoda(...)`:

| metóda | čo robí |
|---|---|
| `Version()`, `Strategies()` | verzia kontraktu (EA ju overí), kľúče C# stratégií v DLL |
| `DailyStopCheckBal`, `DailyStopSweepDue`, `PositionRisk`, `OpenRiskVerdict`, `StopOverdue`, `SpoolGuard`, `SpoolReject`, `SpoolFillEx` | ochrana účtu a zápis plnenia (SMERNICA V2 U1/U2, [DAILY_STOP.md](DAILY_STOP.md)) |
| `DailyStopCheckDay`, `DailyStopDayStartMs`, `DailyStopBaseSource`, `RiskReserve`, `RiskRelease`, `RiskPending`, `RiskAllowedVolume`, `DupClaim`, `DupRefresh`, `DupRelease`, `AccountGroupOf` (verzia 8) | základ dňa aj zo zostatku k začiatku dňa z histórie dealov, riziko čakajúcich vstupov účtu a kontrola po fille, atomický zámok duplicity v jadre — EA aj exekútor ([DAILY_STOP.md](DAILY_STOP.md)); EA aj exekútor chcú fasádu 8 |
| skript `TradeBotSpreadExport` | spread z histórie tikov brokera (`CopyTicks`) do `Common\Files\TradeBot\spread` — `python -m tester.spread history` (V2 U3) |
| `Create(key, configJson, instrumentJson, chartTfMinutes)` | engine → handle > 0; `-1` = chyba v `LastError()` |
| `HtfTfMinutes(h)`, `RequiredHistory(h)`, `Info(h)`, `Stats(h)` | čo adaptér potrebuje vedieť o engine |
| `FeedHtf(h, čas, o, h, l, c, v)` | jeden **uzavretý** bar informatívneho TF; okno si engine skladá sám (ako NinjaTrader) |
| `OnBar(h, čas, o, h, l, c, v, positionSize, dailyWinLimit, openOrderIds)` | uzavretý bar grafu → JSON ako `EngineHost.OnBar` |
| `Seed`, `FinalDrawings`, `Destroy` | ako v `EngineHost` |
| `DailyStopCheck(adresár, účet, pct, pásmo, čas, nowMs, equity)`, `DailyStopText(...)` | denný stop účtu bez handle (stav patrí účtu): `1` = dnes zastavený, zavrieť všetko a neposielať vstupy; inputy `InpDailyStop*` ([DAILY_STOP.md](DAILY_STOP.md)) |

Časy sú **ms UTC otvorenia baru**, čísla idú ako natívne `double` a JSON von ako `G17` — parita
s Python predlohou sa robí na rovnosť. Výnimka sa cez hranicu nepúšťa: metóda vráti `-1`/`""`
a text je v `LastError()`.

## Adaptér (Expert Advisor)

`TradeBotEA.mqh` je zrkadlo `TradeBotStrategy.cs`:

- **profil** = úplný config JSON z `Common\Files\TradeBot\profiles\<kľúč>\` (`FILE_COMMON`, lebo agent
  Strategy Testera má vlastné prázdne `MQL5\Files`; rovnaký export ako
  pre NinjaTrader), `InstrumentSpec` zo `SymbolInfo` (tick, hodnota ticku za 1 lot, krok a
  minimum objemu; objem = `real_volume`, keď broker dáva, inak `tick_volume`);
- **predhistória**: v `OnInit` sa prehrá `2 × RequiredHistory` uzavretých barov (chart aj HTF
  cez `CopyRates`) bez obchodovania (`ready = 0`), potom každý nový bar v `OnTick`;
- **HTF**: bary informatívneho TF uzavreté najneskôr s otvorením baru grafu idú do `FeedHtf`
  pred ním — engine si okno vyberie podľa času;
- **ordery** cez `CTrade`: limit/stop/market, komentár = id vstupu, magic number; vyplnenie (aj
  market) eviduje až deal v `OnTradeTransaction`; cancel = `OrderDelete`; trailing z
  `TradePlan.Trailing` sa posúva na zatvorení baru a nikdy späť; koniec seansy = flatten.
  **Hedging účet**: každý vstup je vlastná pozícia so SL/TP na nej (ako NinjaTrader
  `UniqueEntries`), close = `PositionClose`. **Netting účet**: pozícia je jedna na symbol, SL/TP
  by boli spoločné, preto sú výstupy vlastné pending ordery opačného smeru (stop = SL, limit =
  TP) s komentárom = id; vyplnenie jedného zruší druhý, trailing = `OrderModify` stopu, close =
  opačný market order `close:<id>`, vstup proti otvorenej pozícii najprv odpíše otvorené vstupy
  opačného smeru (deal OUT/INOUT) a cudzie zavretie (ručné, stop-out) sa odpíše z otvorených
  vstupov v smere pozície;
- **strážca pozície** (timer 2 s, len naživo): vyplnený vstup bez SL (netting: SL order odmietnutý alebo
  zrušený, hedging: pozícia bez SL) dostane SL po 2 s znova, po 3 neúspechoch sa zavrie trhom. Zatvorenie
  (`close`, koniec seansy, flatten) kontroluje výsledok: neúspech (`REQUOTE`, `MARKET_CLOSED`, `TRADE_DISABLED`)
  ide do `note error` a znova s odstupom 2, 4, 8 … 60 s, v nettingu od 3. neúspechu medzi pokusmi stoja SL/TP
  znova. Neúspešný posun trailingu sa skúsi na ďalšom bare. Vlastný deal sa páruje podľa ticketu orderu
  (`DEAL_ORDER`), komentár je len prvý pokus — brokeri ho menia (FTMO dopisuje `[sl]`/`[tp]`). Pri odchode EA
  (`OnDeinit`) sa čakajúce vstupy zrušia, SL/TP otvorených pozícií ostanú. Počas seansy symbolu
  (`SymbolInfoSessionTrade`) bez baru dlhšie než 2 TF + 1 min → `note error` každých 15 min; EOD kópie
  zatvárajú od 15:58:30 NY aj bez baru (`EodDue`);
- **naživo**: odoslaný, ešte nevyplnený market vstup sa ráta ako pozícia a bar, ktorý prišiel
  neskôr než dva TF po svojom zatvorení, sa neobchoduje (viď docs/NINJATRADER.md, „Naživo“);
- **jedna pozícia naraz** (Pine `pyramiding=0`): vstup, ktorý príde počas pozície, sa odloží a
  nepošle sa brokerovi. Po vyplnení vstupu sa ostatné čakajúce vstupy zmažu (`OrderDelete`) a odložia.
  Po konci pozície sa znova pošlú, ak ich engine nezrušil. Rovnako ako NinjaTrader, viď
  docs/NINJATRADER.md, „Jedna pozícia naraz“;
- **denný limit výhier** (Pine `dailyWinsCount`) presne ako NinjaTrader: výhra = obchod zavretý na
  SL/TP so ziskom > 0 voči plánovanému vstupu (hedging podľa `DEAL_REASON_SL/TP`, netting podľa
  komentára výstupného orderu), zavretie enginom sa nepočíta; engine sa pýta na stav z konca
  predošlého baru;
- **kresby**: každý `DrawCommand` z engine-u je objekt grafu s menom `TB_<id>` (box = `OBJ_RECTANGLE`,
  line = `OBJ_TREND`, label = `OBJ_TEXT`, bgcolor = obdĺžnik cez celú výšku); registrom pre `update`
  a `delete` je sám graf. MT5 nemá priehľadnosť objektov, alfa z `#rrggbbaa` sa zmieša s farbou pozadia
  grafu a výplne idú do pozadia (`OBJPROP_BACK`), aby neprekryli sviečky; box s výplňou aj okrajom sú
  dva objekty (`TB_<id>` a `TB_<id>_b`). `FinalDrawings` (Pine `barstate.islast`) sa kreslia naživo na
  každom bare, v testeri na konci behu. Popisok s pozadím (`bg`) = `OBJ_TEXT` + vyplnený obdĺžnik
  `TB_<id>_bg` za ním, veľkosť z pixelov textu prepočítaná na čas a cenu (sedí presne pri mierke,
  v ktorej vznikol). Vstupy `InpShowDrawings`, `InpShowSessionBg`, `InpReplayBars` (koľko barov
  predhistórie prehrať a nakresliť);
- **live telemetria** (docs/LIVE.md): mimo Strategy Testera píše DLL (`StaticHost::SpoolOpen/SpoolBar/
  SpoolFill/SpoolQuote/SpoolNote/SpoolClose`, priamo na disk, nie cez MQL sandbox) bary, zámery, prechody, kresby
  a vyplnenia (s bid/ask z `SymbolInfoTick` a časom dealu v ms z `DEAL_TIME_MSC`) do JSONL spoolu `Common\Files\TradeBot\spool\mt5_<login>-<server>_<symbol>_<TF>m_<kľúč>\`;
  agent hubu ho posiela do webapp (karta **Live**). Vstupy `InpTelemetry` (predvolene zapnuté) a
  `InpTelemetryInTester` (predvolene vypnuté — tester spool nepíše, iba na overenie). Fasáda má od toho
  `Version() == 2` (od slotu nasadenia `3`, `InstanceIdSlot`/`SpoolOpenSlot`, od `EodDue` `5`, od denného stopu `DailyStop*` a kurzu `SpoolQuote` `6`, od ochrany účtu SMERNICE V2 — `DailyStopCheckBal`, `OpenRiskVerdict`, `SpoolGuard`, `SpoolReject`, `SpoolFillEx` — `7`): staršiu `TradeBot.dll` EA odmietne pri štarte, stačí `install`. Chyba spoolu EA
  nezhodí — zaloguje sa a obchoduje sa ďalej; DLL po 30 s otvorí nový súbor tej istej session (`hello`
  + `note warn`), udalosti z výpadku chýbajú;
- **ovládanie na diaľku** cez `Common\Files\TradeBot\control\<inštancia>.json` (pauza, flatten, zmena
  profilu bez človeka pri termináli) — sekcia „Ovládanie na diaľku“ nižšie;
- **export signálov** do `Common\Files\TradeBot\logs\*.csv` v tvare NinjaTrader exportu
  (`kind;bar_open_ms;id;a;b;entry;sl;tp;qty;ready;text`), takže porovnanie s Testerom je to isté
  `python -m tester.ninjatrader compare --csv <súbor>`. Riadky `fill` sú vyplnenia z dealov:
  `in`/`out`, cena, objem a čas dealu v ms UTC; v `b` je pri výstupe `Stop loss`, `Profit target` (ako NinjaTrader), `close` (market zatvorenie enginom
  alebo opačným vstupom), `manual` (ručne v termináli) alebo `margin call` (stop-out); behy pred 11. 11. 2026
  majú SL aj TP spolu ako `sltp`. Po vyplnení vstupu EA pošle note, aký order to bol (market / limit / stop na
  cene) a pri SL aj TP, či stojí u brokera, či sa poslal a broker ho nemá (`warn`), alebo sa brokerovi
  neposiela, lebo ho plán nemá (výstup rieši engine market orderom) — inak `info`. Odpoveď 10036 na market zatvorenie
  (pozíciu medzitým zavrel SL/TP u brokera) nie je neúspech — `warn` „nemá čo zatvoriť“ s výstupom z histórie.

**Čas servera.** MT5 dáva časy barov v čase servera brokera, nie UTC, a v Strategy Testeri sa
posun zistiť nedá (`TimeGMT()` tam kopíruje čas servera). Preto je vstup
`InpServerGmtOffsetMin` (GMT+3 s letným časom = 180) — bez neho by seansy engine-u sedeli o
pár hodín vedľa. **0 = naživo zistiť sám** (`TimeTradeServer() - TimeGMT()`, zaokrúhlené na 15 min, prepočet
každých 5 s — zmenu letného času brokera chytí sám); nenulová hodnota platí napevno, v testeri treba zadať.
Všetky `presets/*_live.set` majú 0 (20. 10. 2026: NOA a TKS nemali preset, nasadili sa s 0 bez zisťovania
a mali časy barov o 3 h posunuté).
Zistený posun platí pre dnešok; staršie bary (predhistória pri štarte, doplnenie 1m do telemetrie, obnova stavu,
kresby) dostanú posun svojho dňa: pri `InpServerDstNy=true` (predvolené) EA predpokladá, že server mení letný čas
s New Yorkom (FTMO GMT+2/+3, polnoc servera = 17:00 NY), a posun baru = dnešný posun + (posun NY v deň baru − posun NY
dnes). Bez toho EA po zmene času prehral bary spred nej o hodinu vedľa (3. 11. 2026: NOA na FTMO merala pásmo šumu
z 8:30–15:00 NY a reštart to neopravil). Broker, ktorý mení čas s Európou alebo vôbec, potrebuje `InpServerDstNy=false`
(alebo pevný `InpServerGmtOffsetMin`) — staré bary potom idú dnešným posunom ako predtým.

**Účet.** Hedging účet = každý vstup vlastná pozícia (ako NinjaTrader `UniqueEntries`). Netting
= jedna pozícia na symbol, SL/TP sú spoločné a čiastočné zatváranie ide cez `PositionClosePartial`
— pre stratégie s viac vstupmi naraz (IBS) treba hedging.

### Čo je v kostre a čo ešte nie

Hotové a overené: fasáda (test parity s mostom), preklad oboch EA MetaEditorom (0 chýb),
profil, instrument, predhistória, HTF, JSON parser, tok orderov, trailing, export signálov,
inštalátor, **beh v Strategy Testeri so signálmi zhodnými s Testerom** (nižšie), **kreslenie na
živom grafe** vrátane pozadia popiskov, **denný limit výhier** (profil s `maxDailyWins=1`: 38 dní
s limitom, 0 vstupov po limite v ten deň). Napísané, ale **neoverené**: netting účet — tester berie
režim z účtu a tvoj demo je hedging; na overenie treba netting demo (pri zakladaní účtu typ
„netting“). Neoverené aj: živý graf s tikmi (custom symbol ich nemá), shorty.

## Inštalácia a beh

```
python -m tradebot.adapters.mt5 where            # ktoré terminály (…\MetaQuotes\Terminal\<hash>\MQL5) našiel
python -m tradebot.adapters.mt5 install          # zostaví TradeBot.dll, nakopíruje všetko a preloží EA MetaEditorom (--mt5-dir keď je terminálov viac)
python -m tradebot.adapters.mt5 check            # len preloží nainštalované EA (metaeditor64.exe /compile)
python -m tradebot.adapters.mt5 profiles         # len znova vyexportuje profily
```

`install` spustí `metaeditor64.exe /compile` sám (MetaEditor číta .NET DLL len z `Libraries`
terminálu, preto sa mimo neho prekladať nedá); v termináli
`Tools > Options > Expert Advisors > Allow DLL imports`. EA sa spúšťa na **minútovom** grafe
(M3 pre `multicharts_mnq_3m`), informatívny TF si berie sám. Po zmene v `tradebot/core/ports/csharp/` stačí `install`
— DLL je ale zamknutá, kým EA beží, najprv ho z grafu odstráň.

Strategy Tester: model „Every tick based on real ticks“ je fill model MT5, nie Freqtrade ani
NinjaTrader — parita platí na **signály** (export CSV vs. Tester), nie na PnL. MQL5 Cloud
optimalizácia DLL nepustí.

## Beh v Strategy Testeri bez klikania

Terminál sa dá riadiť štartovacím ini (`terminal64.exe /config:<ini>`): sekcia `[StartUp]` spustí
skript, `[Tester]` beh v Strategy Testeri a `ShutdownTerminal=1` terminál po behu vypne. Bežiaci
terminál ini ignoruje, preto ho `run` najprv slušne zavrie. Celý postup pre MNQ (rovnaké bary ako
Tester a NinjaTrader — tie isté 1m sviečky zo skladu, UTC):

```
python -m tradebot.adapters.mt5 csv --from 2026-02-20 --to 2026-09-10      # Files\TradeBot\import\MNQ_1m.csv
python -m tradebot.adapters.mt5 run deploy/mt5/ini/import_mnq.ini           # skript TradeBotImport: Custom symbol MNQ.TB
python -m tradebot.adapters.mt5 run deploy/mt5/ini/tester_ibsnet_mnq.ini    # IBSNet, M3, 1-minute OHLC, 2026-03-01..09-10
python -m tester.ninjatrader compare --csv "%APPDATA%\MetaQuotes\Terminal\Common\Files\TradeBot\logs\<najnovší>.csv" --from 2026-03-01 --to 2026-09-10
```

Custom symbol má tick 0,25, hodnotu ticku 0,5 $ (bod 2 $), objem 1, spread 0, futures režim výpočtu
s maržou 2 500 $ na kontrakt (CFD režim by pýtal celú nominálnu hodnotu a tester hlásil „No money“)
a čas servera = UTC (`InpServerGmtOffsetMin=0` v `IBSNet_TB.set`). Správa testera je `TradeBot_IBSNet.htm` v dátovom
adresári terminálu, export signálov v `Common\Files\TradeBot\logs`. **Strategy Tester bez účtu nebeží**
(„tester not started because the account is not specified"): demo účet si založ raz v termináli
(File > Open an Account), potom už všetko ide z príkazového riadku.

**Stav 25. 9. 2026 (IBSNet, MNQ.TB, M3, 2026-03-01..09-10, demo účet FTMO hedging):** signály sedia
s Testerom úplne — 81/81 vstupov na rovnakom bare s rovnakým plánom, 1975/1975 prechodov stavov zón
(porovnanie bez uidov zón, lebo MT5 prehrá predhistóriu a uidy sú posunuté). Výsledok MT5 (model
„1 minute OHLC“, vklad 1 000 000 $): 76 obchodov, +6 853,50 $, PF 1,91, max. DD 1 859 $ — NinjaTrader
na tom istom období 78 obchodov, +6 974 $, PF 1,87; emulátor MultiCharts 71, +6 150 $, PF 1,86.
Fill model je iný, PnL sa porovnáva len orientačne, parita platí na signály.
**28. 9. 2026** (po „jedna pozícia naraz“, 694bef711): ten istý beh dáva 71 obchodov, +5 999 $, PF 1,83, max. DD
1 859 $ — počet sedí s emulátorom MultiCharts (71); signály stále 81/81 a 1975/1975. EA s control súborom
(bez súboru = `enabled`) dáva v testeri **presne to isté** ako EA pred ním: správa aj riadky `order`/`fill`
exportu sú identické.

Pasce, na ktoré sa prišlo: `CopyRates` s časovým rozsahom vracia aj práve otvorený bar (EA ho bralo
ako uzavretý — teraz sa berú bary podľa indexu od 1); Strategy Tester beží v agentovi s vlastným
prázdnym `MQL5\Files` (profily a export idú cez `FILE_COMMON`); `TimeGMT()` v testeri = čas servera;
názov exportu nesmie stratiť príponu.

## Kreslenie na grafe bez klikania

```
python -m tradebot.adapters.mt5 run deploy/mt5/ini/chart_ibsnet_mnq.ini
```

Položí IBSNet na graf MNQ.TB M3 (preset `IBSNet_chart.set`: 1 500 barov predhistórie, kresby
zapnuté, bez exportu), EA po vykreslení uloží `MQL5\Files\TradeBot\chart_ibsnet.png` a zoznam
objektov `…png.objects.csv` (meno, typ, časy, ceny, farba) a terminál zavrie — tak sa kreslenie overuje
bez klikania. Overené 25. 9. 2026: 293 objektov engine-u (zóny `imb`/`z`, štruktúra BOS/CHoCH, swingy
HH/HL/LL/LH, S/R zhluky s `2x`…`6x`, likvidita, EXPIRED), rovnaké kresby ako Tester a NinjaTrader.
Predhistória nikdy neobchoduje (`ready` je false), na živom grafe so zavretým trhom by ordery padali.

## Ovládanie na diaľku (control súbor)

Fáza 2 z docs/LIVE.md, tá istá cesta ako telemetria, len naopak: hub → agent → súbor na disku platformy →
EA. Sieť do terminálu nejde nikdy; keď agent alebo hub spadne, platí posledný súbor.

```
Common\Files\TradeBot\control\<inštancia>.json      {"mode": "enabled"|"paused"|"flatten", "profile": "<názov alebo cesta>", "updated": <ms UTC>, "by": "<kto>"}
```

`<inštancia>` = adresár spoolu (`mt5_<login>-<server>_<symbol>_<TF>m_<kľúč>[_<slot>]`, napr.
`mt5_1514750898-FTMO-Demo_US100.cash_1m_ibsnet`); EA ho má zo spoolu (`StaticHost::SpoolInstance`), a keď je
telemetria vypnutá, spočíta si ho rovnako (`StaticHost::InstanceIdSlot` so vstupom `InpSlot`). Ručne / z agenta:

```
python -m tradebot.adapters.mt5 control list                                   # inštancie v spoole + ich control súbory
python -m tradebot.adapters.mt5 control <inštancia> --mode paused              # len režim (profil ostáva)
python -m tradebot.adapters.mt5 control <inštancia> --profile golden_binance_btcusdt_3m   # len profil (režim ostáva)
python -m tradebot.adapters.mt5 control <inštancia> --mode flatten
python -m tradebot.adapters.mt5 control <inštancia>                            # ukáže, čo tam je
python -m tradebot.live tail --instance <inštancia>                            # potvrdenie: udalosti `control` v spoole
```

Zápis je atomický (tmp + rename), EA číta s `FILE_COMMON | FILE_SHARE_*`. Čo EA robí (`TradeBotEA.mqh`,
`CheckControl`/`ApplyControl`):

- **kedy číta**: `OnTimer` každé 2 s (jeden spoločný timer so screenshotom) a po každom novom bare grafu;
  zmena sa spozná podľa `FILE_MODIFY_DATE` + `FILE_SIZE`, čítanie teda nezávisí od tikov — funguje aj so
  zavretým trhom. Pri štarte sa súbor číta ešte pred stavbou engine-u, takže **profil z control súboru má
  prednosť pred `InpProfile`** a EA sa hneď rozbehne v uloženom režime (po reštarte terminálu ostáva to, čo
  hub naposledy zapísal). Chýbajúci súbor = `enabled` + `InpProfile`; keď súbor zmizne počas behu, EA sa
  vráti na `enabled` + `InpProfile` (udalosť `control` so `source:"default"`).
- `enabled` — obchoduje normálne. `paused` — zámery `entry` z engine-u sa brokerovi neposielajú (engine si ich
  odpíše timeoutom, ako pri `ready = false`), odložené vstupy (jedna pozícia naraz) sa po konci pozície už
  nepošlú; `cancel`/`close`, SL/TP a trailing otvorenej pozície bežia ďalej. `flatten` — raz zruší všetky
  čakajúce vstupy a zavrie pozície (`Flatten("tb_flatten")`, netting cez `close:<id>`), potom sa správa ako
  `paused`; každý nový zápis súboru s `flatten` to zopakuje.
- **zmena profilu** (`profile` iný než beží; prázdny = bez zmeny): aplikuje sa, len keď je stratégia bez
  otvoreného objemu a bez čakajúcich vstupov u brokera (`IsFlat`). Vtedy EA zavrie spool (`bye` s dôvodom
  `profile`), zahodí engine, postaví nový z nového profilu (rovnaké pravidlá cesty ako `InpProfile`, relatívne
  k `Common\Files\TradeBot\profiles\<kľúč>\`), vynuluje stav adaptéra (sledované ordery, denný limit výhier,
  počítadlá), zmaže kresby, prehrá predhistóriu a otvorí spool znova (tá istá inštancia, nová session s
  `hello` s novým profilom). Kým nie je flat, zmena čaká (udalosť `control` so `source:"pending"`) a skúša sa
  po každom deale, bare a tiku timera. Profil, ktorý sa nedá načítať, sa zaloguje a beží ďalej starý.
- **nové parametre pod tým istým názvom** (`CheckProfileFile`, zrkadlo NT `ProfileCheck`): hub prepíše len
  `profiles\<kľúč>\<profil>.json`, názov v control súbore ostáva. EA s control súborom kontroluje aj súbor
  bežiaceho profilu podľa `FILE_MODIFY_DATE`; iný obsah než ten, z ktorého engine postavilo = ten istý profil
  sa prepne znova presne ako zmena profilu vyššie (čaká na flat, `pending`). Terminál sa kvôli tomu
  nereštartuje — driver to vie z `features: ["profile_reload"]` v `installed.json` (staršie EA bez nej
  driver reštartuje ako predtým).
- každá aplikovaná zmena ide do spoolu ako `{"k":"control","mode","profile","source"}` (`source`:
  `control` zo súboru, `default` bez súboru, `pending` čaká na flat) a do Experts logu (`TradeBot control: …`);
  potlačený vstup sa loguje raz na zmenu režimu. Neplatný JSON alebo neznámy režim = log + ostáva posledný
  režim (skúsi sa znova až po ďalšej zmene súboru).
- v **Strategy Testeri sa control súbor nečíta** (beh musí byť deterministický a rovnaký ako doteraz).

**Overené 28. 9. 2026** (FTMO-Demo hedging, `US100.cash` M1, živé tiky v nedeľu večer, `AllowLiveTrading=0`):
`--mode paused` → do 0,1 s udalosť `control paused (control)` a log „rezim paused (control) - nove vstupy sa
neposielaju“; `--mode enabled` späť; `--profile golden_binance_btcusdt_3m` → `stat`, `bye profile`, nový súbor
session s `hello profil=…golden_binance_btcusdt_3m.json`, `control enabled golden_binance_btcusdt_3m (control)`,
log „profil zmeneny na … engine postaveny nanovo, predhistoria prehrana“; `--mode flatten` → `control flatten`
a log „flatten - zrusenych 0 cakajucich vstupov, zatvara sa 0 pozicii“; zmazanie súboru → `control enabled
multicharts_mnq_3m (default)` a návrat na `InpProfile`. Neoverené s reálnou pozíciou (obchodovanie bolo
vypnuté): `flatten` so skutočným zatváraním a `pending` čakanie na flat — kód ide cez tie isté `Flatten`/
`ClosePosition`/`OnTradeTransaction` ako koniec seansy. Pasca: `FILE_MODIFY_DATE` má sekundové rozlíšenie,
preto sa porovnáva aj veľkosť; dva zápisy s rovnakou veľkosťou v tej istej sekunde by sa mohli zliať (ďalší
zápis to napraví).

## Štart bez človeka (ini)

Terminál spustený so štartovacím ini si sám prihlási uložený účet a pripne EA na graf — nikto nemusí
klikať. `deploy/mt5/ini/live_ibsnet_demo.ini` (overené 28. 9. 2026, build 6230):

```
[Experts]
AllowLiveTrading=0        ; 1 = naozaj obchodovať; tu vypnuté, išlo o mechanizmus
AllowDllImport=1
Enabled=1
[StartUp]
Symbol=US100.cash         ; symbol brokera (FTMO: US100.cash; MNQ.TB je custom symbol bez živých tikov)
Period=M1
Expert=TradeBot\IBSNet
ExpertParameters=IBSNet_live.set    ; MQL5\Presets\ — InpTelemetry=true, InpExportSignals=false, InpLogEvents=true, profil, posun servera
```

```
python -m tradebot.adapters.mt5 run deploy/mt5/ini/live_ibsnet_demo.ini --wait 5    # `run` bežiaci terminál zavrie a spustí nový; po --wait sekundách ho nechá bežať
```

Účet: `[Common] Login/Server` v ini netreba, keď je účet v termináli už prihlásený s uloženým heslom
(`config\common.ini`); pri prvom prihlásení na novom stroji patrí do ini `Login=… Server=FTMO-Demo Password=…`
(a heslo z ini potom zmazať). Jeden dátový adresár terminálu = jeden účet; viac účtov = viac portable
terminálov (`/portable`).

Čo sa overilo a čo nie:

- **EA sa pripne sám** z `[StartUp]`: log „13 inputs read from expert 'TradeBot\IBSNet' set file …“,
  „expert IBSNet (US100.cash,M1) loaded successfully“, v spoole nový súbor session s `hello`; keď existuje
  control súbor, EA ho pri štarte prevezme (profil aj režim, `source:"control"`).
- **`[StartUp]` graf sa po reštarte terminálu neobnoví.** Terminál zavretý slušne (`taskkill /IM
  terminal64.exe`, log „shutdown with 0“) a spustený holo (`terminal64.exe` bez `/config`) obnovil len grafy
  uložené v profile `Default` — vrátane EA, ktoré tam predtým človek pripol ručne (IBSNet na EURUSD M5 nabehol:
  „expert IBSNet (EURUSD,M5) loaded successfully“, nová session v spoole) — ale graf z `[StartUp]` sa do
  profilu neuložil a EA na `US100.cash` nenabehlo. Dôsledok: **pre beh bez človeka sa terminál vždy štartuje
  s ini** (autostart / Task Scheduler / agent hubu), nie holo; reštart s tým istým ini EA pripne znova a control
  súbor ho vráti do posledného režimu a profilu. Ak má EA prežiť aj holý štart, treba ho raz pripnúť ručne (alebo
  po štarte z ini v termináli uložiť profil grafov `File > Profiles > Save As`).
- Beh z ini nechá terminál bežať; `run` vráti -1 („terminál stále beží“), to je v poriadku. Zavretie zvonka
  = `taskkill /IM terminal64.exe` (bez `/F` — terminál sa zavrie slušne, EA dostane `OnDeinit`, spool `bye`).
- Chart z `[StartUp]` s `InpTelemetry` posiela bary, kresby a `control` do spoolu; s `AllowLiveTrading=0`
  by vstupy padli na `TRADE_RETCODE_*` — na živé obchodovanie treba `AllowLiveTrading=1` a demo účet.

## Nasadenie z hubu (driver)

Fáza 2b z docs/LIVE.md: hub nesie účty a nasadenia, agent (`tester.hub agent`, aj webapp agent) ich v pomalom
vlákne zosúlaďuje cez `tradebot.live.apply.Reconciler` a driver `tradebot/live/drivers/mt5.py`. Driver je
jediné miesto, ktoré vie, že ide o MetaTrader; hub ani reconciler platformu menom nepoznajú.

**Jeden účet = jedna inštancia terminálu.** Účet bez `terminal` beží v nainštalovanom termináli stroja
(`TRADEBOT_MT5_TERMINAL`, inak `origin.txt` dátového adresára, inak Program Files); účet s `terminal`
(cesta k `terminal64.exe` alebo k adresáru) v tom; účet s `portable` a bez `terminal` dostane **portable
kópiu** v `tester/live/mt5/<account>/terminal/` (`terminal64.exe` + `Config`, `Profiles`, `Sounds` z inštalácie,
bez `Bases` a MetaEditora — ~120 MB; k tomu `MQL5\Libraries\TradeBot.dll`, `Include\TradeBot`, `Experts\TradeBot`,
`Presets` a `config\servers.dat` zo zdrojového terminálu) a štartuje sa s `/portable`. `Common\Files` je
spoločný pre všetky terminály, profily/control/spool teda ostávajú na jednom mieste. Portable kópia je
neoverená (na tomto stroji je jeden účet).

Čo driver pre účet drží v `tester/live/mt5/<account>/` (gitignored):

| súbor | čo |
|---|---|
| `start.ini` | `[Common] Login/Server[/Password]`, `[Charts] ProfileLast=tradebot`, `[Experts] AllowLiveTrading=1 AllowDllImport=1 Enabled=1` (`TRADEBOT_MT5_ALLOW_LIVE_TRADING=0` = bez obchodovania, na skúšky) |
| `terminal.pid` | PID a čas štartu procesu, ktorý driver spustil |
| `charts.json` | manifest grafov, ktoré má profil `tradebot` mať (symbol, TF, EA, profil, magic, `config_hash`; pri EA s `profile_reload` sa profil a `config_hash` v ňom len aktualizujú, terminál sa nereštartuje) |
| `driver.log` | čo driver s terminálom robil (štart, zavretie, prepis profilu, control) |

Heslo účtu príde z hubu (raz za verziu hesla — hub ho drží šifrované), agent ho uloží **DPAPI** na tohto používateľa a stroj
(`tester/live/secrets/<account>.bin`, `CryptProtectData` cez ctypes) a hubu ackne; do `start.ini` ide len
na štart a po 30 s od štartu ho driver z ini zmaže. Účet, ktorý je v termináli už prihlásený s uloženým
heslom, heslo v ini nepotrebuje (tak bežal aj test nižšie).

**Grafy = profil grafov terminálu**, nie `[StartUp]` (ten pripne jeden EA a po reštarte sa neobnoví).
Driver generuje `MQL5\Profiles\Charts\tradebot\chartNN.chr` + `order.wnd` presne v tvare, v akom ich
terminál build 6230 sám ukladá (UTF-16 LE s BOM, CRLF; `<chart>` hlavička so `symbol`, `period_type`/`period_size`
— 0 = minúty, 1 = hodiny, 2 = dni —, `<expert>` s `name`, `path=Experts\TradeBot\<Šablóna>.ex5`, `expertmode=5` (pri `AllowLiveTrading=0` `4`)
a `<inputs>`, `<window>` s indikátorom `Main`), jeden súbor na nasadenie. Šablóna EA sa berie z
`#define TRADEBOT_ENGINE_KEY` v šablónach `tradebot/strategies/*/platforms/mt5/*.mq5` (`ibsnet` → `IBSNet`), inputy z `input` deklarácií
v `TradeBotEA.mqh`, cez ne `presets/<Šablóna>_live.set` (posun servera `InpServerGmtOffsetMin=0` = zistí sa zo servera…)
a nakoniec to, čo určuje driver: `InpProfile=<profil nasadenia>`, `InpMagic` deterministicky z id nasadenia
(`magic_for`, sha256 → 100 000 … 2·10⁹), `InpTelemetry=true`, `InpExportSignals=false`, screenshot vypnutý.
Terminál profil otvorí vďaka `[Charts] ProfileLast=tradebot` v `/config:` ini (CLI prepínač `/profile:` nebol
potrebný; `config\common.ini` terminálu ostáva na `ProfileLast=Default`, ručný štart terminálu bez ini teda
otvorí pôvodný profil človeka). Pri vypnutí si terminál profil `tradebot` prepíše (objekty engine-u,
prečíslovanie) — driver preto zhodu neposudzuje textovo, ale podľa toho, čo v `.chr` je (symbol, perióda,
cesta EA, `InpProfile`, `InpMagic`), a k tomu `config_hash` z manifestu. Keď nainštalované EA hlási
`profile_reload` (marker `installed.json`), `InpProfile` ani `config_hash` sa do zhody nerátajú — profil
a jeho parametre EA prepne za behu (control súbor, súbor profilu); `InpProfile` grafov sa prepíše až pri
najbližšom štarte terminálu (je to len predvoľba pre chýbajúci control súbor).

Čo sa kedy deje (`ensure_instance`, každé kolo reconcilera = každý heartbeat):

- terminál beží a grafy sedia → nič (len prípadné zmazanie hesla z ini);
- terminál nebeží (pád, človek ho zavrel), grafy sedia → len štart s ini, profil sa neprepisuje;
- iná množina grafov (nové nasadenie, `active: false`; pri staršom EA bez `profile_reload` aj iný profil
  či zmenený `config_hash` — také EA číta profil len pri štarte) → slušne zavrieť
  terminál (`taskkill /PID` bez `/F`, opakuje sa každých 10 s, natvrdo až po 60 s; EA dostane `OnDeinit`,
  spool `bye`), prepísať profil, zmazať control súbory grafov, ktoré zmizli, spustiť znova;
- bez aktívneho nasadenia → terminál sa zavrie a nespúšťa; cudzí terminál z toho istého `exe` (spustený
  človekom bez ini) sa pred štartom s ini slušne zavrie (iné portable kópie sa nepočítajú — hľadá sa podľa
  cesty procesu).

Režim (`paused`/`enabled`/`flatten`), zmena názvu profilu a nové parametre profilu idú cez
`control\<inštancia>.json` a súbor profilu (sekcia vyššie), bez reštartu; nezmenený obsah sa neprepisuje
(EA číta podľa mtime). Profil nasadenia (snímka configu z hubu)
ide do `Common\Files\TradeBot\profiles\<kľúč>\<profil>.json` v tvare `install`/`profiles` (`_strategy`,
`_instrument`, `_source: hub:<id>`, config), rovnaký obsah sa neprepisuje.

**Overené 28. 9. 2026** (build 6230, FTMO-Demo 1514750898 v nainštalovanom termináli, `AllowLiveTrading=0`,
požadovaný stav zapísaný priamo do `Reconciler.run` namiesto hubu):

- dve nasadenia (IBSNet `US100.cash` M1 `golden_binance_btcusdt_3m`, IBSNet `EURUSD` M5 `multicharts_mnq_3m`,
  obe `paused`) → vygenerovaný profil s dvoma grafmi, terminál spustený s ini; log terminálu
  „successfully initialized from start config …\start.ini“, „expert IBSNet (EURUSD,M5) loaded successfully“,
  „expert IBSNet (US100.cash,M1) loaded successfully“ (1 s po štarte); Experts log „server UTC+3.0h“ (z live
  presetu), „TradeBot control: … (existuje), rezim paused (control)“; v spoole oboch inštancií nová session
  s `hello` a `control paused (control)`;
- `mode: enabled` pre US100 → control súbor prepísaný, do 0,3 s v spoole `control enabled … (control)`,
  terminál bez reštartu (ten istý PID);
- `active: false` pre EURUSD → control EURUSD zmazaný, „zatváram terminál PID … (taskkill bez /F)“, „shutdown
  with 0“ za 2 s, profil s jedným grafom, nový štart, len „expert IBSNet (US100.cash,M1) loaded“, EURUSD spool
  končí `bye deinit`;
- to isté kolo znova → žiadna akcia; terminál zavretý ručne (`taskkill`) → prepísal profil (`objects=73`),
  driver ho vyhodnotil ako zhodný a terminál len spustil (bez „profil grafov“ v `driver.log`);
- nasadenia zmizli z hubu → control súbory zmazané, terminál zavretý, profil bez grafov, nič sa nespúšťa.
  Pasca: slušné zavretie terminálu, ktorý štartoval pred 2 s, prvý `taskkill` nevidí (ešte nemá okno) —
  preto sa opakuje.

Neoverené: portable kópia (viac účtov na jednom stroji, vlastný terminál nasadenia), heslo v ini pri prvom
prihlásení, `AllowLiveTrading=1` so skutočnými vstupmi, prevzatie otvorených pozícií po reštarte terminálu
(„Reštart terminálu s otvorenými obchodmi“ nižšie).

**Prvé skutočné vstupy 15. 10. 2026 (FTMO Global Markets MT5, `AllowLiveTrading=1`) — všetky odmietnuté**
s `10027 auto trading disabled by client`, hoci signály prišli v tú istú minútu ako v NinjaTraderi. Príčina:
terminál od FTMO má v Tools → Options → Expert Advisors zapnuté *Disable algorithmic trading when the account
has been changed* a *… when the profile has been changed* — driver pri každom štarte prepína profil grafov na
`tradebot`, takže terminál si Algo Trading sám vypne (ini `[Experts]` to neprebije). Keď boli Algo Trading terminálu aj tieto voľby v poriadku, EA stále nesmelo obchodovať (`MQL_TRADE_ALLOWED` = false):
driver zapisoval graf s `expertmode=4` (len DLL importy, bez „Allow Algo Trading“ pre EA). Driver teraz pri
`AllowLiveTrading=1` píše `expertmode=5` (algo trading + DLL); voľby v Options je aj tak lepšie vypnúť (raz na terminál). EA odvtedy každú zmenu povolenia obchodovať (terminál, EA, účet)
a každý odmietnutý vstup či SL/TP hlási aj ako `note` (`error`) do telemetrie, nie len do Experts logu.

### Viac stratégií na jednom serveri

Na jednom stroji (VPS) môže naraz bežať ľubovoľne veľa nasadení — v karte **Live → Nasadiť** (alebo
`POST /api/live/deployments`) jedno za druhým. Ako sa rozložia:

| čo chceš | ako to vznikne | stav |
|---|---|---|
| rôzne stratégie na jednom účte (IBSNet + ORBNet + VwapAdxNet…), aj na tom istom symbole | každé nasadenie = vlastný graf v profile `tradebot` spoločného terminálu účtu | test (`test_rozne_strategie_na_tom_istom_symbole_su_rozne_grafy_jedneho_terminalu`, `test_viac_strategii_na_jednom_ucte_a_symbole`); naživo overený mechanizmus s dvoma grafmi IBSNet (28. 9. 2026), s rôznymi šablónami EA naživo ešte nie |
| tá istá stratégia na rôznych symboloch alebo TF | to isté — iný graf | overené naživo (US100.cash M1 + EURUSD M5, 28. 9. 2026) |
| **každá stratégia vo vlastnom termináli** | voľba **vlastný terminál** (`own_terminal`) — portable kópia len pre to nasadenie | test (`test_vlastny_terminal_nasadenia_bezi_a_konci_sam`), naživo **neoverené** |
| **tá istá stratégia na tom istom symbole a TF s iným profilom** | pole **Slot** (`slot`, napr. `b`) — iná inštancia `…_<kľúč>_b`, vlastný control, spool aj magic | test (hub, driver, fasáda), naživo **neoverené** |
| viac účtov na jednom stroji | každý účet vlastný terminál: `portable` (kópia v `tester/live/mt5/<account>/terminal/`) alebo vlastná inštalácia v `terminal` | napísané, **neoverené** |
| to isté nasadenie na inom stroji (presun z notebooku na server) | **presun**: na starom stroji „odstrániť“, po potvrdení „zmazať“, potom nasadiť na novom | id inštancie nepozná stroj |

Čo má každé nasadenie vlastné, takže sa grafy navzájom nevidia: graf s EA (šablóna podľa kľúča stratégie),
**magic** (`magic_for(id nasadenia)` — EA počíta len dealy, pozície a ordery so svojím magic), id inštancie
`mt5_<login>-<server>_<symbol>_<TF>m_<kľúč>[_<slot>]` → vlastný control súbor (režim, profil), vlastný spool
(karta **Live**), vlastný stav obchodov (`state\<inštancia>.json`) a vlastný súbor exportu signálov. Pauza,
flatten a zmena profilu idú **po nasadeniach**, bez reštartu a bez vplyvu na ostatné. Jedna pozícia naraz a denný
limit výhier platia **za EA**, nie za účet — tri stratégie môžu mať naraz tri pozície, aj na tom istom symbole;
spoločné riziko účtu (marža, max. DD prop firmy) si stráži človek.

**Spoločný terminál** (predvolené). Jeden účet má na stroji jeden spoločný terminál; ďalšie nasadenie bez
„vlastného terminálu“ ide povinne doň (hub iný `terminal`/`portable` odmietne, formulár ho rovno zamkne).
Pridanie alebo odobratie nasadenia **reštartuje tento terminál so všetkými jeho grafmi** (driver prepíše profil
grafov, terminál slušne zavrie a spustí); zmena režimu, profilu ani jeho parametrov reštart nepotrebuje. Otvorené pozície
EA po štarte prevezme (sekcia nižšie), čakajúce vstupy zruší — počas reštartu (desiatky sekúnd) sa ale
neposúva trailing a nové vstupy nevznikajú.

**Vlastný terminál** (`own_terminal`, zaškrtávatko „vlastný terminál“ pri nasadení, len MT5). Driver nasadeniu
spraví samostatnú **jednotku** `tester/live/mt5/<account>/units/<nasadenie>/` — `start.ini`, `terminal.pid`,
`charts.json`, `driver.log` a portable kópiu terminálu `terminal/` (ako pri `portable` účte: `terminal64.exe` +
Config/Profiles/Sounds z inštalácie, `TradeBot.dll`, EA a presety z nainštalovaného terminálu; spúšťa sa
s `/portable`) s jediným grafom. Prihlásenie je to isté (MT5 dovoľuje ten istý účet vo viacerých termináloch
naraz; pri brokerovi, ktorý to obmedzuje, treba overiť). Pridanie ani odobratie takého nasadenia nereštartuje
spoločný terminál ani iné jednotky; jednotka, ktorej nasadenie zmizlo, sa slušne zavrie, jej control súbory sa
zmažú až potom a celý adresár jednotky sa zmaže. Cena: ďalší proces terminálu (pamäť, predhistória pri štarte)
a ~120 MB disku na nasadenie. „Aktualizovať kód“ zavrie a aktualizuje aj jednotky (ich portable kópie). Účet so
samými vlastnými terminálmi spoločný terminál nespúšťa ani nezatvára (nainštalovaný terminál človeka ostane
nedotknutý). Vlastný terminál sa nemení — na zmenu nasadenie odstrániť a nasadiť znova.

**Slot** (`slot`, pole „Slot“ pri nasadení, len MT5): krátke meno (písmená, číslice, pomlčka, najviac 16 znakov)
pridané na koniec id inštancie. Bez neho hub druhé nasadenie tej istej stratégie na tom istom účte, symbole a
TF odmietne (a v chybe slot poradí). Nasadenie bez slotu má id ako doteraz. Driver dá slot EA ako input
`InpSlot`; EA ho pridá do id (`StaticHost::InstanceIdSlot`/`SpoolOpenSlot`, fasáda od verzie 3; verzia 4 pridala
`SpoolMinute` — 1m bary do telemetrie, EA a DLL sa preto inštalujú spolu). Rovnaký profil
dvakrát nemá zmysel (tie isté signály = dvojnásobná pozícia s dvojnásobnými poplatkami) — na to je veľkosť
v profile. Slot sa nemení (je to identita inštancie).

Pravidlá, na ktoré treba myslieť:

- **Iný stroj.** Ten istý účet môže bežať aj na inom stroji, ale **s inými stratégiami/symbolmi/TF/slotmi**:
  id inštancie stroj neobsahuje (na dvoch strojoch by to obchodovalo dvakrát a spool by sa na hube zlial). Hub
  v chybe povie, na ktorom stroji už beží; **presun na iný stroj** = v tabuľke Nasadenia „odstrániť“ (agent
  starého stroja inštanciu zastaví; keď je ten stroj vypnutý, „zmazať“ ide aj bez potvrdenia a agent po návrate
  nasadenie, ktoré z hubu zmizlo, odstráni sám — `apply_state.json`), „zmazať“, a nasadiť na novom stroji. Kým
  starý stroj nepotvrdil, nech je nové nasadenie v pauze (predvolené), aby na chvíľu neobchodovali oba.
- **Netting účet: na jednom symbole len jedna stratégia.** Pozícia je jedna na symbol a EA filtrujú dealy
  podľa magic — vstup jednej stratégie by netto pozíciu druhej potichu zmenšil alebo otočil a jej stav by sa
  rozišiel s brokerom. Hub typ účtu nepozná, nekontroluje to; viac stratégií na jednom symbole = hedging účet
  (prop firmy ako FTMO ho dávajú predvolene).
- **Viac účtov alebo vlastných terminálov = viac procesov** (pamäť a CPU na predhistóriu pri štarte sa
  sčítavajú — pri malom VPS rátať s tým). `Common\Files` (profily, control, spool, stav) je spoločný pre všetky
  terminály používateľa Windows — id inštancie obsahuje login, server a slot, takže sa nebijú.

### Reštart terminálu s otvorenými obchodmi

Terminál sa reštartuje pri zmene grafov spoločného terminálu, pri „Aktualizovať kód“, po páde alebo reštarte
Windows. Aby EA o svojich obchodoch nezabudlo, píše mimo Strategy Testera pri každej zmene (vstup, deal,
trailing, control, nový bar) stav do `Common\Files\TradeBot\state\<inštancia>.json` (atomicky tmp + presun;
nezmenený sa neprepisuje): sledované vstupy s plánom (vstup, SL, TP, trailing — aktivácia, odstup, extrém,
posledný stop), tickety orderu a pozície, magic, posledný spracovaný bar a stav denného limitu výhier.

Po štarte (`OnInit`, **po** predhistórii, ktorá beží bez obchodov) ho `RestoreState` zladí s brokerom — zdroj
pravdy je broker, stav dodá plán, ktorý u brokera nie je. Zladenie beží **až po pripojení terminálu k brokerovi**
(`TERMINAL_CONNECTED` a prihlásený účet, 4 s v kuse): pri štarte terminálu s EA na grafe `OnInit` pripojenie
predbehne, terminál by pozície „nemal" a stav by sa zahodil ako zavretý. Kým sa čaká, stav sa neprepisuje,
nové vstupy sa neposielajú a profil sa nemení (audit M-LIVE-4):

- **hedging**: každá otvorená pozícia so svojím magic na symbole sa prevezme — podľa ticketu pozície zo stavu,
  vstup vyplnený počas výpadku podľa ticketu orderu (`POSITION_IDENTIFIER`) alebo komentára (= id vstupu); SL
  sa berie z pozície (trailing pred reštartom, ručný posun). Extrém trailingu dobehne bary, ktoré počas výpadku
  prešli. Pozícia, ktorú stav nepozná (stav chýba alebo je z iného magic), sa prevezme s plánom z pozície
  (vstup = otváracia cena, SL/TP z pozície, bez trailingu). Vstup zo stavu, ktorého pozícia medzitým skončila,
  sa dohľadá v histórii (`HistorySelectByPosition`): výstup ide do exportu a spoolu ako `fill` a SL/TP so ziskom
  do denného limitu;
- **netting**: vyplnené vstupy zo stavu sa prevezmú, kým na to netto pozícia v ich smere stačí; ich SL/TP
  ordery ostanú, chýbajúci sa položí znova; zvyšok pozície, ktorý nepatrí žiadnemu vstupu, sa zaloguje;
- **čakajúce vstupy** (pending ordery so svojím magic) sa **zrušia** — engine po predhistórii o nich nevie;
  ak je signál stále platný, pošle vstup znova. Odložené vstupy a market bez dealu zanikajú.

Prevzaté vstupy idú enginu v `positionSize` a `openIds` ako pred reštartom — ORB/VWAP stratégie ich zavrú
vlastnými výstupmi (EMA, koniec seansy), koniec seansy (`cs`) a `flatten` ich zatvoria ako každé iné. Súhrn
(„po reštarte prevzatých N pozícií…“) je v Experts logu aj v spoole (`note`). Vstup `InpRestoreState` (predvolene
zapnutý) to vypne. V Strategy Testeri sa stav nepíše ani nečíta.

**Zladenie za behu** (`ReconcileBroker`, každý tik timera, audit M-LIVE-7): čo EA sleduje, musí u brokera byť.
Posudzuje sa až 30 s po pripojení a po 10 s, čo pozícia alebo čakajúci vstup chýba — deal bežne príde hneď.
Sledovaná pozícia, ktorá u brokera nie je a deal o zatvorení neprišiel, sa prestane sledovať (hedging: výstup
z histórie do spoolu a denného limitu; netting: zrušia sa jej SL/TP). Čakajúci vstup, ktorý medzi ordermi nie je,
sa podľa histórie buď prestane sledovať (zrušený, odmietnutý, expirovaný), alebo prevezme ako vyplnený (`error`
do hubu); ak mal byť zrušený, hneď sa zatvára. Vstup vyplnený tesne pred zrušením sa nikdy neberie ako zrušený
(`EntryCancelState`, audit M-LIVE-3). **Neoverené naživo** — EA sa tu nedá preložiť
(MetaEditor je len na Windows); overenie: demo účet, otvorená pozícia, `taskkill` terminálu, štart, v logu
súhrn a v spoole pokračujúci trailing.

**Netting, ďalšia čiastočná výplň vstupu** (audit M-LIVE-5): `PlaceExits` starú dvojicu SL/TP najprv zruší a až
potom položí novú s celým objemom — inak by nový ticket prepísal starý a osirelý stop by ostal GTC u brokera.
Čo sa zrušiť nedalo, ostáva sledované so starým objemom (`error` do hubu) a timer to skúša znova.

**Zatváranie prerušené reštartom**: stav nesie `closing`; pozícia, ktorá sa pred reštartom zatvárala trhom, sa po
prevzatí zatvára ďalej (engine o nej po predhistórii nevie). Pravidlá spoločné s NinjaTraderom a exekútorom sú
v [STAV_ORDERU.md](STAV_ORDERU.md).

**Chyby enginu** (audit M-LIVE-8): zlyhanie `OnBar`, `FeedHtf` alebo `EodDue` ide do hubu ako `note error`
(prvé hneď, ďalšie raz za 15 minút s počtom) — bar je už spracovaný, takže strážca feedu by mlčal.

Sklz market orderov je vstup `InpDeviationPts` (predvolene 50 bodov symbolu, ako exekútor; pôvodných 10 bolo
na US100.cash 0,1 bodu a broker s instant exekúciou vracal requote). Exekútor má rovnaké zladenie za behu pre
vyplnené pozície (`PositionGone`): pozícia, ktorá u brokera 10 s chýba bez dealu, sa dohľadá v histórii a jej
výstupy idú do NT; kým sa v histórii nenájde, záznam ostáva a hlási sa `error`.

### Nový kód z hubu (fáza 2c)

`install` zapisuje marker `Common\Files\TradeBot\installed.json` (`version` = commit klonu, `installed`, `by`);
driver ho číta ako `installed_version()` a agent ho hlási hubu (`live.installed.mt5`), webapp z toho ukáže
„kód: aktuálny / zastaraný / neznámy“. Tlačidlo „Aktualizovať kód“ (docs/LIVE.md, fáza 2c) dôjde k driveru
ako `install_code(version, účty)`:

1. slušne zavrie terminál každého účtu (`taskkill` bez `/F`, ako pri zmene grafov) aj cudzí terminál z toho
   istého `terminal64.exe` — **DLL je zamknutá, kým EA beží**, bez toho by kopírovanie padlo;
2. `tradebot.adapters.mt5.install()` v procese agenta (bez `SystemExit` — chyba je `InstallError`) do dátového
   adresára každého terminálu účtov (portable kópia, len keď už existuje; vzniká až pri `ensure_instance`,
   vtedy už z nového kódu) aj nainštalovaného terminálu stroja: `TradeBot.dll`, includy, šablóny EA, skripty,
   presety, profily, preklad MetaEditorom; potom marker;
3. terminály **nespúšťa** — urobí to ďalšie kolo reconcilera (`ensure_instance`: pid nie je, grafy sedia →
   štart s ini, EA prehrá predhistóriu a číta control súbor).

Agent to spustí, len keď sú všetky nasadenia stroja v pauze/flatten a bez pozície (fills v spoole), alebo
s `force`. Neoverené naživo (terminál MT5 bol pri práci na fáze 2c zavretý) — driver je pokrytý testom
s falošnými procesmi (`test_live_drivers_mt5.py`).

#### Aktualizácia na ochranu účtu SMERNICE V2 (fasáda 8, 30. 11. 2026)

EA aj exekútor chcú `StaticHost.Version() == 8` (starší EA so starou DLL je `INIT_FAILED`, nové EA so starou DLL
tiež) a hub po aktualizácii dá **každému** MT5 účtu nové inputy grafov (denný stop vždy výslovne, `InpAccountGroups`,
exekútor už nie `{}`) — agent preto reštartuje terminály všetkých MT5 účtov a NinjaTrader AddOn znova načíta
inštancie (`daily_stop` v `deploy.json`). Postup:

1. **Mimo seansy** (víkend; Ne pred 23:00 UTC) a s nasadeniami v pauze alebo bez pozície.
2. Najprv hub (`git pull`, reštart): migrácia zapíše účtom bez denného stopu predvolený −4 % / 00:00 Praha, účtom
   výslovne vypnutým pred V2 (podľa auditu) `{"on": false}`; čo sa ktorému účtu zapísalo, je v logu hubu
   (`deploy: migrácia denného stopu účtu …`) a v audite (`by` = migrácia). Skontroluj, či to sedí.
3. Na každom stroji „Aktualizovať kód“ (vyššie) alebo ručne `python -m tradebot.adapters.mt5 install`: nová
   `TradeBot.dll` (fasáda 8) a **preklad všetkých `.mq5`** MetaEditorom (EA stratégií aj `TradeBotExecutor.mq5`).
   V NinjaTraderi preložiť NinjaScript (F5 v NinjaScript Editore) — `TradeBotStrategy.cs` a AddOn.
4. Až potom agentov (reconciler zloží nové grafy a terminály spustí). V Experts logu over riadok denného stopu
   (`denny stop … zaklad …`) a že EA neodmietla štart (`ina verzia fasady`, `duplicita`); watchdog hlási inštanciu,
   ktorá sa po nasadení neohlási do 30 min.
5. Na deme kroky 7b a 7c z [DAILY_STOP.md](DAILY_STOP.md) pred ostrým účtom.

## Záloha bez .NET importu

Keby import zlyhal (MT5 pod Wine na macu), `TradeBot.Host.exe` už hovorí JSON riadkami cez stdio
(`tradebot/core/ports/csharp/TradeBot.Host`) a MQL5 vie otvoriť named pipe (`FileOpen("\\\\.\\pipe\\…")`); adaptér by
posielal tie isté správy ako most v režime `stdio`. Zatiaľ nie je.
