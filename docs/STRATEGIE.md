# Stratégie v TradeBote — ako sa píše ďalšia

Tento dokument je návod pre kohokoľvek — človeka aj jazykový model —, kto má do
repozitára pridať stratégiu. Je písaný tak, aby stačil sám o sebe: čo napísať, v akom
poradí, čo si smie stratégia určiť sama a kedy je hotová.

**Tri veci, ktoré tu neplatia ako odporúčanie, ale ako podmienka:**

1. Stratégia sa píše **pre oba enginy naraz** — Freqtrade aj MultiCharts. Nie je to
   práca navyše: logika je jedna a adaptéry sú tenké
   ([nižšie](#oba-enginy-nie-je-odporúčanie-ale-podmienka)).
2. Jadro ani adaptéry sa novou stratégiou **nesmú dotknúť** — a nič mimo jej adresára
   `tradebot/strategies/<key>/` tiež nie (registry, zaradenie vo webapp, obaly pre platformy aj parita C# sú
   v balíku; od 8. 12. 2026). Všetko, čo o sebe stratégia potrebuje povedať, hovorí cez `StrategySpec`.
   Keď sa zdá, že to inak nejde, je to chyba v návrhu spec-u, nie dôvod siahnuť do `tradebot/core`.
3. Stratégia bez **základnej analytiky a posudku** nie je hotová
   ([nižšie](#analytika-a-posudok-bez-nich-to-nie-je-hotové)). Kód, ktorý beží, ešte nie
   je odpoveď na otázku, či to k niečomu je.

Čo je dnes v registry (`python -m tester.webapp.cli params --strategy <kľúč>` vypíše parametre):

| kľúč | názov | parametrov | na čo |
|---|---|---|---|
| `ibs` | IBS Imbalance Breakout | 128 | ostrá stratégia, golden testy proti TradingView |
| `ibsnet` | IBSNet Imbalance Breakout (C# jadro) | 128 | prepis `ibs` do C# — natívne v NinjaTraderi, pod Freqtrade cez most; signály zhodné s `ibs` bar po bare ([NINJATRADER.md](NINJATRADER.md)) |
| `structure` | Market Structure BOS / CHoCH | 33 | druhý archetyp (štruktúra, protitrendový `sweep`); [ANALYTIKA](../tradebot/strategies/structure/docs/ANALYTIKA.md) |
| `demo_breakout` | Demo Donchian Breakout | 23 | ukážka, ktorá overuje rámec end-to-end; nie je to obchodné odporúčanie |
| `divergence` | Divergence — divergencie indikátorov v smere supertrendu | 79 | port Freqtrade stratégie z r. 2022 (bez Pine); vyššie TF si skladá sama z barov grafu; [PORT](../tradebot/strategies/divergence/docs/PORT.md), [ANALYTIKA](../tradebot/strategies/divergence/docs/ANALYTIKA.md) |
| `orb` | ORB — Opening Range Breakout | 63 | prvých 1–60 min seansy tvorí range, obchoduje sa jeho prerazenie; voliteľná EMA (filter smeru, filter dňa, výstup) |
| `orbnet` | ORBNet Opening Range Breakout (C# jadro) | 63 | prepis `orb` do C# — natívne v NinjaTraderi, pod Freqtrade cez most; signály zhodné s `orb` bar po bare ([NINJATRADER.md](NINJATRADER.md)) |
| `gap` | Gap Fill | 48 | otvárací gap a jeho zatvorenie |
| `range` | Range Breakout | 56 | konsolidácia kdekoľvek na grafe a jej prerazenie; [ANALYTIKA](../tradebot/strategies/range/docs/ANALYTIKA.md) |
| `sdzone` | SD Zones | 54 | dopyt/ponuka zo základne a impulzu (Skorupinski); [ANALYTIKA](../tradebot/strategies/sdzone/docs/ANALYTIKA.md) |
| `breakout` | Breakout — prerazenie prvej sviečky NY openu | 42 | najmenšia z ostrých: dve úrovne z prvej 5m sviečky 9:30 NY, vstup na 1m/2m/3m grafe market alebo limitkou; [ANALYTIKA](../tradebot/strategies/breakout/docs/ANALYTIKA.md) |
| `trendlines` | Trendlines — prerazenie trendovky | 57 | klasické trendovky cez pivoty na vlastnom TF (5m–4h), prerazenie zatvorením, druhým zatvorením alebo retestom; RR a smer nastaviteľné |
| `liquidity` | Liquidity — likvidita, sweep a cesta k nej | 55 | likvidita zo swingov na viacerých TF (5m–4h), rovnaké vrcholy zlúčené; sweep alebo prerazenie, vstup IBS imbalance / pin bar, cieľ RR alebo ďalšia likvidita |
| `vwapdrift` | VWAP Session 1.0 (Drift VWAP Pullback) | 64 | VWAP od 9:30 NY (alebo klasický od 18:00 / 00:00 UTC) z 15m, drift = sklon VWAP, prvý pullback; vstup close / limit / stop / reakčná sviečka / pin bar / engulfing, stop za pullback / pod vstupnú sviečku / VWAP / ATR / swing; smer dňa = posledný jasný drift; prepínače každý odraz a prerazenie VWAP; VWAP je v jadre (`tradebot/core/vwap.py`); [ANALYTIKA](../tradebot/strategies/vwapdrift/docs/ANALYTIKA.md) |
| `vwaporb` | VWAP ORB 1.5 | 78 | ORB z New York rangu (od 9:30 NY = 15:30 SEČ); vstup, keď VWAP (od 9:30 NY) prerazí nad high rangu (pod low) a zároveň je tam aj cena, alebo (`vwapRule=direction`) cena prerazí range a VWAP smeruje rovnako; market, stop na opačnej strane rangu, RR alebo držať, kým cena neprerazí VWAP proti obchodu; vstup aj len na prerazovacej sviečke; stop aj na dotyk VWAP; TP na cross VWAP v zisku; logika je ORB (`logic_of="orb"`), vlastná je podmienka VWAP |
| `vwaporbnet` | VWAP ORB 1.5 (C# jadro) | 78 | prepis `vwaporb` do C# nad ORBNet — natívne v NinjaTraderi a MT5, pod Freqtrade cez most; signály zhodné s `vwaporb` bar po bare; stop posúvaný s VWAP (`vwapStop`, `vwapTp`) nemá ([NINJATRADER.md](NINJATRADER.md)) |
| `vwapadxnet` | VWAP ADX Pullback (C# jadro) | 29 | prepis `vwapadx` do C# — natívne v NinjaTraderi a MT5, pod Freqtrade cez most; signály zhodné s `vwapadx` bar po bare ([NINJATRADER.md](NINJATRADER.md)) |
| `noanet` | NOA 1.0 (C# jadro) | 0 | prepis `noa` do C# — natívne v NinjaTraderi a MT5, pod Freqtrade cez most; signály zhodné s `noa` bar po bare aj na profiloch, ktoré prešli smernicou ([NINJATRADER.md](NINJATRADER.md)) |
| `ibsentryneteod` | IBS Entry Zone (C# jadro EOD) | 0 | `ibsentrynet` s koncom obchodného dňa pre prop účty: o 15:59 New York (21:59 nášho času) zavrie všetko, zruší čakajúce ordery a do 18:00 NY nevstúpi (`EodCloseEngine`); mimo okna zhodné s `ibsentrynet` bar po bare ([NINJATRADER.md](NINJATRADER.md)) |
| `vwaporbneteod` | VWAP ORB 1.5 (C# jadro EOD) | 0 | `vwaporbnet` s koncom obchodného dňa pre prop účty: o 15:59 New York (21:59 nášho času) zavrie všetko, zruší čakajúce ordery a do 18:00 NY nevstúpi (`EodCloseEngine`); mimo okna zhodné s `vwaporbnet` bar po bare ([NINJATRADER.md](NINJATRADER.md)) |
| `vwapadxneteod` | VWAP ADX Pullback (C# jadro EOD) | 0 | `vwapadxnet` s koncom obchodného dňa pre prop účty: o 15:59 New York (21:59 nášho času) zavrie všetko, zruší čakajúce ordery a do 18:00 NY nevstúpi (`EodCloseEngine`); mimo okna zhodné s `vwapadxnet` bar po bare ([NINJATRADER.md](NINJATRADER.md)) |
| `noaneteod` | NOA 1.0 (C# jadro EOD) | 0 | `noanet` s koncom obchodného dňa pre prop účty: o 15:59 New York (21:59 nášho času) zavrie všetko, zruší čakajúce ordery a do 18:00 NY nevstúpi (`EodCloseEngine`); mimo okna zhodné s `noanet` bar po bare ([NINJATRADER.md](NINJATRADER.md)) |
| `tksnet` | TKS 1.0 (C# jadro) | 0 | prepis `tks` do C# (NQ Kompas aj pravidlá) — natívne v NinjaTraderi a MT5, pod Freqtrade cez most; signály zhodné s `tks` bar po bare aj na profiloch, ktoré prešli smernicou ([NINJATRADER.md](NINJATRADER.md)) |
| `tksneteod` | TKS 1.0 (C# jadro EOD) | 0 | `tksnet` s koncom obchodného dňa pre prop účty: o 15:59 New York (21:59 nášho času) zavrie všetko, zruší čakajúce ordery a do 18:00 NY nevstúpi (`EodCloseEngine`); mimo okna zhodné s `tksnet` bar po bare ([NINJATRADER.md](NINJATRADER.md)) |
| `ibsentrynet` | IBS Entry Zone (C# jadro) | 135 | prepis `ibsentry` do C# nad IBSNet (zóny z FVG/IFVG, synchronizovaná detekcia) — natívne v NinjaTraderi a MT5, pod Freqtrade cez most; signály zhodné s `ibsentry` bar po bare ([NINJATRADER.md](NINJATRADER.md)) |
| `ibsentrymgc` | IBS EZ MGC | 135 | IBS Entry Zone na zlate (MGC) bez zásahu do `ibsentry`: tá istá logika a parametre (`replace` SPEC-u), vlastné profily s bodovými a tickovými prahmi v násobkoch ATR (prepočet z IBS EZ 1 cez medián ATR 3m MNQ 9,74 bodu); MGC 3m |
| `ibsentryes` | IBS EZ ES | 135 | IBS Entry Zone na S&P 500 futures (ES) bez zásahu do `ibsentry`: kópia IBS EZ MGC (tá istá logika, filter trendu a volatility), profily s prahmi v ATR (prepočet z IBS EZ 1 cez medián ATR 3m MNQ 9,74); ES 3m |
| `ibsentryesnet` | IBS EZ ES (C# jadro) | 0 | C# jadro IBS Entry Zone (`IbsEntryEsEngine`, `[TradeBotEngine("ibsentryesnet")]`) + filter trendu / volatility z `EntryLayers`, profil `PRESIEL_SMERNICAMI_IBS_EZ_ES_1` (smernica kroky 1–8); NinjaTrader `tradebot/strategies/ibsentryesnet/platforms/ninjatrader/IBSEntryEsNet.cs`, MT5 `tradebot/strategies/ibsentryesnet/platforms/mt5/IBSEntryEsNet.mq5`; parita `tester/tests/test_csharp_parity_es.py`; ES / MES 3m |
| `fvgpolaritymgc` | FVG POLARITY (MGC) | 0 | FVG POLARITY na zlate (MGC) bez zásahu do `fvgpolarity`: tá istá logika (`replace` SPEC-u), 2 najlepšie profily z víkendového hľadania na MGC (WK 161 RR 1,13 a WK 221 RR 0,9; testované bez nákladov), ostatné zmazané; vo webapp ZLATO › SKALPOVACIE |
| `scalp3mamgc` | Scalping 3MA (MGC) | 0 | Scalping 3MA na zlate (MGC) bez zásahu do `scalp3ma` (`replace` SPEC-u); 4 profily z víkendového hľadania v zisku všetkých 5 rokov (bez nákladov); vo webapp ZLATO › SKALPOVACIE |
| `fibomgc` | Fibo 1.0 (MGC) | 0 | Fibo 1.0 na zlate (MGC) bez zásahu do `fibo` (`replace` SPEC-u); 2 profily z víkendového hľadania v zisku všetkých 5 rokov (bez nákladov); vo webapp ZLATO › TRENDOVÉ |
| `fibomgcnet` | Fibo 1.0 MGC (C# jadro) | 0 | prepis `fibo` do C# (`tradebot/strategies/fibo/ports/csharp`, `[TradeBotEngine("fibomgcnet")]`), profily `PRESIEL_SMERNICAMI_Fibo_1_0_MGC_1–10` zo smernice (riziko 500 $); NinjaTrader `tradebot/strategies/fibomgcnet/platforms/ninjatrader/FiboMgcNet.cs`, MT5 `tradebot/strategies/fibomgcnet/platforms/mt5/FiboMgcNet.mq5`; parita `tester/tests/test_csharp_parity_mgc.py`; MGC 3m |
| `sdeur` | SD ZÓNY EURUSD 1.0 | 0 | zadanie používateľa 26. 10. 2026 (Euro FX futures 6E, „najpodstatnejšia je kvalita zón“): supply / demand zóny na vyššom TF `zoneTF` (default 1 h, skladá sa z grafu) — báza 1–`baseMaxBars` sviečok na extréme `extremeBars` sviečok, odchod aspoň `depMin` ATR do `depMaxBars` sviečok bez prerazenia bázy (zóna platí až od toho zavretia, žiadny pohľad dopredu), kvalita z času vzniku (`formStartH`–`formEndH`, noc) a výšky zóny; limitka na bližšej hrane (alebo `entryDepthPct` % hĺbky) na najbližšiu nedotknutú zónu len v okne vstupu (Londýn 2:00–11:00 NY), prvý dotyk mimo okna zónu minie, stop za vzdialenejšou hranou + `slBuffer` + 1 tick, cieľ RR, najdlhšie `maxHoldHours`; 6E 5m |
| `sdeurnet` | SD ZÓNY EURUSD (C# jadro) | 0 | prepis `sdeur` do C# (`tradebot/strategies/sdeur/ports/csharp`, `[TradeBotEngine("sdeurnet")]`), riziko 500 $; NinjaTrader `tradebot/strategies/sdeurnet/platforms/ninjatrader/SdEurNet.cs`, MT5 `tradebot/strategies/sdeurnet/platforms/mt5/SdEurNet.mq5`; parita `tester/tests/test_csharp_parity_6e.py`; 6E / M6E 5m |
| `nb` | NB 1.0 — prieraz konsolidácie v smere H4 (SMA 10 / 20) | 0 | podľa videa TradeCZ s traderkou Nikolou (KBCvpjMWd5A), zadanie 28. 10. 2026: trend na vyššom TF `htfTF` (H4, skladá sa z grafu) = SMA `smaFast` nad / pod `smaSlow` (voliteľne aj zavretie za rýchlou), konsolidácia = posledných `consBars` sviečok grafu so šírkou `consMinWidth`–`consMaxWidth` ATR, stop order za jej hranou v smere trendu (vstup hneď pri prieraze), keď aj na grafe je cena za oboma SMA a rýchla za pomalou; stop za opačnou hranou + `slBuffer` + 1 tick, cieľ RR (3), vstup len keď je najbližší swing vyššieho TF v smere obchodu aspoň `roomMinR` R od vstupu; okno vstupu a dni v týždni (New York); MNQ / ES 15m |
| `m2` | M2 (METODA 2) | 0 | podklady používateľa 28. 10. 2026 (`METODA_2.pdf`, `LTA - metoda2.pdf`, `m2 - advanced`): M2 long = posledná negatívna sviečka (zavretie pod 50 % rozsahu, farba nerozhoduje) pred pohybom hore, potvrdená neskoršou sviečkou, ktorej celé telo je nad jej high; limitka na high M2, stop pod low M2 − `slTicks`, cieľ RR (2); short zrkadlovo z poslednej pozitívnej sviečky; filter trendu z advanced: EMA 20 / 200 / 300 / 600 / 1200 zoradené; setup zanikne zavretím za stopom, novšou potvrdenou M2 alebo po `limitMaxBars`; časti s order flow (absorpcia, delta, VPOC sviečky) sa z OHLCV urobiť nedajú; ES 1m |
| `m2mnq` | M2 (MNQ) | 0 | M2 na Nasdaqu bez zásahu do `m2` (`replace` SPEC-u, `logic_of="m2"`), profil MNQ 1m; vo webapp NASDAQ › SKALPOVACIE |
| `m2eur` | M2 (6E) | 0 | M2 na Euro FX futures 6E (`replace` SPEC-u, `logic_of="m2"`), profil 6E 1m; vo webapp EURUSD › SKALPOVACIE |
| `m2mgc` | M2 (MGC) | 0 | M2 na zlate bez zásahu do `m2` (`replace` SPEC-u, `logic_of="m2"`), profil MGC 1m; vo webapp ZLATO › SKALPOVACIE |
| `ivb` | IVB 1.0 — Initial Volatility Breakout | 0 | prepis Rust stratégie `IvbStrategy` (`rq_sdk`), ktorú poslal používateľ 29. 10. 2026 len na porovnanie: IB = high / low 9:30–10:00 NY, v okne do 16:00 vstup trhom pri zavretí za IB, keď je IB najviac `maxContractionRatio` × priemer posledných `ibRangeLookback` IB a objem baru aspoň `volSurgeMult` × priemer posledných `volAvgBars` objemov RTH; stop `slAtrMult` a cieľ `tpAtrMult` × ATR od zavretia, `maxTradesPerDay` pokusov, voliteľne zavretie na konci dňa; zvláštnosti predlohy ponechané (pokus sa ráta aj bez prierazu, IB do priemeru na baroch 10:00–10:04); veľkosť z `riskDollar` namiesto % účtu; MNQ 5m |
| `mtkemas` / `mtkemas…` | MTK EMAS 1.0 (multitrhová: MNQ, MGC, ES, MYM, BTC) | 0 | podľa štúdie kĺzavých priemerov Mac mini (iCloud KLZAKY-STUDIA, 25. 11. 2026, ~500 000 nastavení): signál `signalMode` price = zavretie × priemer `slowLen`, cross = `fastLen` × `slowLen`, typ `maType` (EMA, SMA, WMA, HMA, DEMA, TEMA, RMA, VWMA, KAMA — vzorce ako štúdia, pandas `ewm(adjust=False)`); kríženie = zmena znamienka z nenulového na opačné; filter EMA 200 cez spoločný filter trendu, smer `tradeDirection` (štúdia: len longy); market na zavretí, stop `slAtr` × ATR (RMA TR), trailing `trailAtr` × ATR od `trailFromR` R, zámok na vstup pri `beAtR` R (`TrailingPlan.lock_*`, aj NT a MT5), cieľ `rrTarget` R, opačné kríženie zavrie; kópie `mtkemasmgc`, `mtkemases`, `mtkemasmym`, `mtkemasbtc` s profilmi zo štúdie (1h–4h, 30m, 2h, 1d); C# `mtkemasnet`, `mtkemasmgcnet`, `mtkemasesnet`, `mtkemasmymnet`, `mtkemasbtcnet` (`MtkEmasMarketEngines.cs`), parita `tester/tests/test_csharp_parity_mtkemas.py`; testuje sa ako portfólio (iCloud SMERNICA_TREND_CFD) |
| `ivbes` / `ivbmgc` | IVB 1.0 (ES) / (MGC) | 0 | IVB na ES a MGC (`replace` SPEC-u, `logic_of="ivb"`), zadanie týždňa 31. 10. 2026; ES / MGC 5m |
| `orb15` (+ `orb15es`, `orb15mgc`) | ORB 15/5 1.0 | 0 | roboquant šablóna „15m Opening Range Breakout“ (31. 10. 2026): OR 9:30–9:45 NY, prieraz zavretím 5m sviečky, stop na druhej strane OR, cieľ RR 2 alebo body; filter knôtu a filter predošlého dňa (zavretie pod low včerajška = bez longov); long / short predvolene zapnuté (predloha vypnuté); MNQ / ES / MGC 5m |
| `orbgap` | ORB GAP & GO 1.0 | 0 | zadanie používateľa 3. 11. 2026 (najlepšia ORB na MNQ so zameraním na úspešnosť, RR a profit factor), pravidlá z výskumu 2019–2026 ([VYSKUM](../tradebot/strategies/orbgap/docs/VYSKUM.md)): OR 9:30–10:00 NY, prvé zavretie baru za OR o `breakBuffer` šírky je pokus dňa — prejde len v smere gapu (otvorenie 9:30 voči zavretiu 16:00 predošlého dňa, aspoň `gapMinAtr` × priemerný denný rozsah) a tela OR; market, stop stred OR / druhá strana / násobok šírky, cieľ `rr` (0,33) × stop, o `exitTime` (15:45) von; výplňové bary bez objemu sa do seansy nerátajú; MNQ 15m; [ANALYTIKA](../tradebot/strategies/orbgap/docs/ANALYTIKA.md) |
| `nyrange` | NY RANGE 1.0 (kanál) | 0 | Pine „NY Channel Breakout“ (NY-CH) od používateľa 16. 11. 2026 (kľúč `range` nesie Range Breakout): v okne 9:30–12:00 NY kanál cez posledné dva pivot high a dva pivot low (`pivLen`, od open a po poslednom vstupe), platný keď je horná čiara nad dolnou a posledný bod nie starší než `maxAge`; prvé zavretie baru za čiarou s objemom podľa `volMode` a smerom podľa `dirMode` (oba / proti / v smere sklonu), najviac `maxTrades` za deň; market, stop za `slLook` sviečkami ± `slBuf` bodov, cieľ `rr` × riziko, voliteľne stop cez MA (`maType`, `maLen`, aktivácia hneď / po `actR` R, platí od ďalšej sviečky), na konci okna von; po vstupe sa kanál zmaže; MNQ 1m |
| `flashorb` (+ `es`, `mgc`) | FLASH TRIGGER ORB 1.0 | 0 | roboquant šablóna (31. 10. 2026): high / low jednej sviečky (`targetHour`:`targetMinute`, UTC + `utcOffset`), prieraz zavretím, stop druhá strana, cieľ RR 3, jeden obchod za deň, voliteľný trailing a zavretie na konci dňa UTC; MNQ / ES / MGC 15m |
| `sigma` (+ `es`, `mgc`) | SIGMA BREAKOUT 1.0 | 0 | roboquant šablóna (31. 10. 2026): pásmo = open RTH (alebo VWAP k predošlému baru) ± `bandMult` × priemer \|zavretie − open\| v tej istej minúte za `nSigmaDays` dní, prieraz zavretím, otáčanie, o 16:00 NY von; stop `slPct` (0 = poistka 10 %); MNQ / ES / MGC 5m |
| `nqprec` (+ `es`, `mgc`) | NQ PRECISION 1.0 | 0 | roboquant šablóna „NQ Precision Bot“ (31. 10. 2026, predloha na tickoch): OR 9:30–9:45, snímka o 9:59:55 (na 1m zavretie baru 9:59) nad / pod OR, filtre RVOL a ATR / dlhé ATR, stop 2,2 ATR, cieľ 0,3 ATR, výstup po 8 min; MNQ / ES / MGC 1m |
| `lliq` (+ `es`, `mgc`) | LONDON LIQUIDITY IFVG 1.0 | 0 | roboquant šablóna (Shujat, 31. 10. 2026): high / low seansy 13:00–19:00 NY, sweep v okne 19:15–23:45 zavretím za úroveň a späť veľkým telom, potom inverzia FVG (zo seansy alebo po sweepe) v smere sweepu = vstup; stop swing / ATR, cieľ range / RR / ATR, jeden obchod za deň; MNQ / ES / MGC 5m |
| `ema821` | EMA 8 / 21 CROSS 1.0 | 0 | zadanie používateľa (25. 11. 2026): 15m sviečka zavrie cez EMA 8 → market v jej smere, stop pevne na EMA 21 baru signálu (ak je na ochrannej strane, inak obchod nie), cieľ 2 R, kým beží obchod nové signály nie; voliteľne okno NY, min./max. stop v ATR; MNQ 15m |
| `tmr` (+ `es`, `mgc`) | T-MEAN REVERSION 1.0 | 0 | roboquant šablóna (31. 10. 2026): po červenom piatku (deň UTC) long v pondelok 17:00 UTC, výstup v stredu 20:00 UTC; bez stopu (poistka `stopPct`, 0 = 10 %); ~20–25 obchodov za rok; MNQ / ES / MGC 15m |
| `wpr` (+ `es`, `mgc`) | WILLIAMS %R LONG 1.0 | 0 | roboquant šablóna (31. 10. 2026, sama port Pine v6): len long, %R(14) pod −90, nový vstup až po návrate nad −90, výstup zavretím nad high predošlej sviečky a / alebo %R ≥ −30; bez stopu (poistka `stopPct`); MNQ / ES / MGC 15m |
| `sigmanet` / `sigmamgcnet` | SIGMA BREAKOUT 1.0 (C# jadro) / MGC | 0 | prepis `sigma` do C# (`tradebot/strategies/sigma/ports/csharp`, jedna logika, dva kľúče), profily `PRESIEL_SMERNICAMI_SIGMA_MNQ_1–3` a `…_MGC_1–7` (trieda A auditu, Sortino ≥ 2); NinjaTrader a MT5 v `platforms/` oboch balíkov; parita `tester/tests/test_csharp_parity_sigma.py` |
| `…mym` / `…mymnet` | kópie na Micro Dow (MYM, trh DOW) | 0 | `ibsentrymym`, `noamym`, `wprmym`, `sweepengulfmym`, `tmrmym`, `lliqmym`, `sigmamym`, `nocponmym` = logika predlohy s profilmi `mym_databento_*` (12. 11. 2026, ladenie odznova); C# `ibsentrymymnet`, `noamymnet`, `wprmymnet`, `sigmamymnet` nad tými istými enginmi; parita `tester/tests/test_csharp_parity_mym.py` |
| `…btc` / `noabtcnet` | kópie na BTCUSDT.P (Binance futures, trh BTC) | 0 | `noabtc`, `dailyopenbtc`, `onbiasorbbtc`, `flashorbbtc`, `silverbulletbtc`, `rangebtc`, `tmrbtc`, `sweepengulfbtc` = logika predlohy s profilmi `btcusdt_binance_*` (13. 11. 2026, predloha z MNQ prepočítaná na volatilitu BTC, ladenie odznova, poplatok maker 0,02 %); C# `noabtcnet` nad enginom NOA; parita `tester/tests/test_csharp_parity_btc.py` |
| `…eur` | kópie na 6E (CME Euro FX, trh EURUSD) | 0 | `asiasweepeur`, `mtkzoneeur`, `lliqeur`, `silverbulleteur`, `wpreur`, `ibsentryeur` (profil z IBS EZ MYM, prahy v ATR), `sweepengulfeur` = logika predlohy s profilmi `6e_databento_*` (15. 11. 2026, tickové prahy z MNQ ×0,12, ladenie 2016–2021/9 na čistých dátach 6E, päť referenčných okien ako čisté overenie); C# až keď prejdú smernicou |
| `tks…` / `tks…net` | TKS 1.0 na ES, MGC, MYM, BTC a 6E | 0 | `tkses`, `tksmgc`, `tksmym`, `tksbtc`, `tkseur` = logika `tks` (NQ Kompas je pomerový; škála tlaku 90. percentil 1m 2019–2025 vychádza na všetkých trhoch ako na MNQ, 0,128–0,136, preto sa kód nemení) s profilmi `<trh>_3m` = východisko TKS 1 z MNQ (17. 11. 2026, ladenie odznova + smernica); seansa Kompasu `sessOpenMin` / `sessCloseMin` (rozšírenie portu, predvolene 9:30–16:00 NY ako Pine): 6E Londýn 3:00–11:30, MGC 8:20–13:30; C# `tksesnet`, `tksmgcnet`, `tksmymnet`, `tksbtcnet`, `tkseurnet` nad `TksEngine` (`TksMarketEngines.cs`); parita `tester/tests/test_csharp_parity_tks.py` |
| `mtkorbnet` | MTK ORB MGC (C# jadro) | 0 | prepis `orb15` do C# (`tradebot/strategies/orb15/ports/csharp`) s rozšíreniami MTK ORB (`gapFilter`, `maxOrWidthMult`, `firstBreakOnly`, `entryAtLevel` — stop order na hranici OR); profily `PRESIEL_SMERNICAMI_MTK_ORB_MGC_1–3` (12. 11. 2026); NinjaTrader `tradebot/strategies/mtkorbnet/platforms/ninjatrader/MtkOrbNet.cs`, MT5 `tradebot/strategies/mtkorbnet/platforms/mt5/MtkOrbNet.mq5`; parita `tester/tests/test_csharp_parity_mtkorb.py` |
| `orb15net` | ORB 15/5 1.0 (C# jadro) | 0 | prepis `orb15` do C# — ten istý `Orb15Engine` ako `mtkorbnet` (`tradebot/strategies/orb15/ports/csharp`), po 🟡 v kroku 10 SMERNICE V2 (`legacy-orb15`); profil `PRESIEL_SMERNICAMI_ORB_15_5_MNQ_1` (krok 10, hodnoty 1 : 1); NinjaTrader `tradebot/strategies/orb15net/platforms/ninjatrader/Orb15Net.cs`, MT5 `tradebot/strategies/orb15net/platforms/mt5/Orb15Net.mq5`; parita `tradebot/strategies/orb15net/parity.json`; MNQ 15m |
| `onbiasorbnet` | Overnight Bias ORB (C# jadro) | 0 | prepis `onbiasorb` do C# (`tradebot/strategies/onbiasorb/ports/csharp`; priemerný ATR z Volt Break, ADX `Dmi` z IBSNet, predhistória z dát pred behom) po 🟡 v kroku 10 SMERNICE V2 (`legacy-onbiasorb`), profil `PRESIEL_SMERNICAMI_Overnight_Bias_ORB_1` (sha256 z `krok10_profily.json`); NinjaTrader `tradebot/strategies/onbiasorbnet/platforms/ninjatrader/OnBiasOrbNet.cs`, MT5 `tradebot/strategies/onbiasorbnet/platforms/mt5/OnBiasOrbNet.mq5`; parita `tester/tests/test_csharp_parity_onbiasorb.py`; MNQ 5m |
| `voltbreaknet` | Volt Break (C# jadro) | 0 | prepis `voltbreak` do C# (`tradebot/strategies/voltbreak/ports/csharp`, aj priemerný ATR zo seáns / denných sviečok a predhistória z dát pred behom), profily `PRESIEL_SMERNICAMI_Volt_Break_1–10`; NinjaTrader `tradebot/strategies/voltbreaknet/platforms/ninjatrader/VoltBreakNet.cs`, MT5 `tradebot/strategies/voltbreaknet/platforms/mt5/VoltBreakNet.mq5`; parita `tester/tests/test_csharp_parity_voltbreak.py`; MNQ 1h |
| `wprnet` | WILLIAMS %R LONG 1.0 (C# jadro) | 0 | prepis `wpr` do C# (`tradebot/strategies/wpr/ports/csharp`), profily `PRESIEL_SMERNICAMI_WILLIAMS_R_MNQ_1–4` (jediná rangeová stratégia triedy A); NinjaTrader `tradebot/strategies/wprnet/platforms/ninjatrader/WprNet.cs`, MT5 `tradebot/strategies/wprnet/platforms/mt5/WprNet.mq5`; parita `tester/tests/test_csharp_parity_wpr.py`; MNQ 1m |
| `spravy` | SPRÁVY 3.0 | 0 | výskum 29. 10. 2026 (MGC 2021–2026, 12 typov červených správ USA, kalendár `tradebot/strategies/spravy/calendar.json` v čase New York, prevod na UTC pre každý deň — posuny času USA vs. SK): **8 pravidiel** `r1…r8` (správa, režim trend / fade, noha od – do aj pred správou, vstup, držanie, stop × noha, cieľ RRR `rNRR`, nedosiahnutý = výstup v čase) a prepínače `use<TYP>`, ktoré správy obchodovať; predvolene FOMC proti driftu hodinu pred správou (bez cieľa), CPI a JOLTS proti prvej hodine (bez cieľa), PPI proti prvým 15 min (stop za extrémom, 1 : 3, 3 h), PCE v smere nohy 15 → 60 (bez cieľa); pevný počet kontraktov; opravy kalendára `newsAdd` / `newsSkip`; MGC 5m |
| `spravynet` | SPRÁVY (C# jadro) | 0 | prepis `spravy` do C# (`tradebot/strategies/spravy/ports/csharp`, `[TradeBotEngine("spravynet")]`), kalendár `SpravyCalendar.cs` vygenerovaný z `calendar.json` (`python -m tradebot.strategies.spravy.calendar --cs`, zhodu stráži test); NinjaTrader `tradebot/strategies/spravynet/platforms/ninjatrader/SpravyNet.cs`, MT5 `tradebot/strategies/spravynet/platforms/mt5/SpravyNet.mq5`; parita `tester/tests/test_csharp_parity_spravy.py` aj cez posun času USA / SK; MGC 5m / XAUUSD |
| `jss` | JSS 1.0 — BOS a SD zóna | 56 | BOS / CHoCH na TF štruktúry (skladá sa z grafu), SD zóna na začiatku nohy, ktorá swing prerazila (posledná opačná sviečka / báza pred impulzom); prvý návrat: limitka na hranu zóny alebo IBS imbalance / pin bar na grafe (nižší TF); stop za zónou (+ATR, +body), cieľ RR alebo extrém nohy |
| `crt` | CRT + TBS 1.0 | 50 | Candle Range Theory s Turtle Body Soup: sviečka vyššieho TF (4h, skladá sa z grafu) je range, ďalšia jednu stranu vyberie (telom / knôtom), po návrate do rangu vstup model 1 / CISD / MSS + FVG; stop za extrém výberu, cieľ stred alebo opačný koniec rangu alebo RR |
| `scalp3ma` | Scalping 3MA + RSI + fraktál 1.0 | 47 | podľa videa Money Knowledge: trend podľa troch SMMA (20 / 60 / 200), RSI nad / pod 50, Williamsov fraktál ako potvrdenie; stop v bodoch (5 pipov) / ATR / za fraktál, cieľ RR 2, posun stopu na vstup, výstup pri RSI cez 50 |
| `fibo` | Fibo 1.0 | 50 | podľa videa The Trading Geek: noha (impulz) medzi swingmi na vlastnom TF, návrat k úrovniam 38,2 / 50 / 61,8 / 78,6 % (zóna alebo pri úrovni), vstup IBS imbalance / pin bar na grafe, stop za začiatok nohy alebo za extrém návratu, cieľ extenzia −27 % / −61,8 % alebo RR; hrubý základ pre väčšiu stratégiu |
| `fpc` | FPC 1.0 — férová cena | 76 | podľa rozhovoru Chart Fanatics s JJ Simonom (Fair Pricing Theory), NQ / MNQ na 1m grafe: férová cena = open prvej sviečky okna (NY 9:30 a 14:00, voliteľne Ázia a Londýn, 90 min), v deň správy o 8:30 (skok sviečky) cena pred správou; prvý obchod okna pokračovanie v smere otváracej sviečky (prvých 5 min, bias = opak pohybu za 8 h), ďalšie návraty k férovej cene na displacement alebo prieraz štruktúry, keď je k nej aspoň 80 % cieľa; 38 / 25 bodov (cieľ aj na férovej cene), 3 straty po sebe ukončia okno; šesť filtrov na zapnutie (trendový deň cez VWAP okna, max. vzdialenosť, pauza po strate, oneskorenie návratov, pevná štruktúra, smer biasu) |
| `mag7` | SPX sila 1.0 | 57 | pôvodne „Mag7 + SPX sila" (kľúč ostal kvôli histórii): sila −10…+10 z pohybu S&P 500 (Dukascopy US500), pri vypnutom `spxOnly` aj AAPL, MSFT, NVDA, GOOGL, AMZN, META, TSLA (IBKR 1m, váha `stockW`), od 9:30 NY v násobkoch bežného pohybu + zhoda smeru; vstup na Nasdaqu (MNQ, 15m) v okne `waitMin`–`entryEnd` po otvorení, raz za deň, s potvrdením VWAP od 9:30 (z 1m), EMA a čiary sily; stop v bodoch alebo za open NY, cieľ RR; symboly sily číta feeder stratégie (`data.py`) z 1m skladu sviečok — prvá stratégia s viacerými symbolmi; `spxOnly` default zapnuté = presne ako Pine Mag7 1.0 v TradingView (akcie tam nezachytia začiatok dňa); pôvodný port je git tag `mag7-1.0` |
| `dailyopen` | DAILY OPEN 1.0 | 35 | podľa videa Ali Caseyho (StatOasis, „Easy Nasdaq Scalping Strategy“): úroveň = zavretie sviečky o polnoci NY, od 8:00 long, keď cena prerazí úroveň + 30 bodov (stop order alebo zavretie nad ňou), stop 50 bodov (1 000 $ na NQ), bez cieľa, výstup o 16:00 NY, jeden obchod za deň; voliteľne prieraz už v noci a aj short zrkadlovo; MNQ 1h |
| `noa` | NOA 1.0 — Noise Area (Concretum) | 0 | intraday momentum podľa Zarattini, Aziz, Barbon (2024): pásmo šumu = priemerný pohyb od otvorenia v tej istej minúte za `lookbackDays` dní, hranice od max / min(open, včerajšie zavretie); rozhoduje sa len na kontrolách každých `checkEvery` min od 9:30 NY (vstup za hranicou, výstup pod max(hranica, VWAP) / nad min), o 16:00 všetko von; pevný stop len poistka `hardStopPct`; MNQ 5m |
| `tks` | TKS 1.0 (NQ Kompas) | 0 | NQ Kompas 0–100 (trend dňa na Nasdaqu z 1m/3m sviečok: únik zo šumu za `lookbackDays` dní, poloha v nočnom range, tlak = poloha zavretia × objem od 9:30, čas nad VWAP; pevné konštanty z MNQ 2019–2025); `nConf` sviečok s Kompasom pod `loLevel` → short, nad `hiLevel` → long, signál sa spotrebuje do návratu od hranice; SL najbližší swing (`pivLen`) / ATR / body so stropom, TP = `rrRatio` × SL; časové okno a prestávka (min po 9:30), limit za seansu; MNQ 3m |
| `nocpon` | NOC + PONDELOK 1.0 | 0 | štrukturálny jav Nasdaqu z prieskumu 18. 10. 2026: long `nightEntryH:M` (15:55 NY) → `nightExitH:M` (3:00 NY) ďalší obchodný deň (piatok → pondelok) a v pondelok `monEntryH:M` (9:30) → `monExitH:M` (15:55, keď vtedy platí noc, pozícia sa predĺži), oboje len keď je denné zavretie (`closeRefH:M`) nad SMA `smaLen` denných zavretí (pondelok: piatkové); SMA sa predpĺňa z 5m dát pred behom (`add_seeded`); noci v dňoch `rollFromDay`–`rollToDay` štvrťročných mesiacov vynechané (skok medzi kontraktmi v spojitých dátach); výstup v čase, voliteľná poistka `stopPct`; MNQ 5m |
| `nyva` | NY VA BREAKOUT 1.0 (len logika) | 0 | **mimo registry od 25. 10. 2026** — na MNQ neprešla smernicou (odložený rok PF ~1,03); balík ostáva ako logika pre `nyvaes`, `nyvaesnet` (C#) a `nyvashape`: fixed range volume profile 9:30–10:30 NY, prieraz nad VAH / pod VAL, stop za POC, cieľ RR |
| `nyvaes` | NY VA BREAKOUT ES | 0 | logika `nyva` (`logic_of`) na S&P 500 futures ES; vlastné profily, NQ verzia sa nemení; ES 3m |
| `nyvaesnet` | NY VA BREAKOUT ES (C# jadro) | 0 | prepis `nyva` do C# (`tradebot/strategies/nyva/ports/csharp`, `[TradeBotEngine("nyvaesnet")]`), profily `PRESIEL_SMERNICAMI_NY_VA_BREAKOUT_ES_1–5` zo smernice; NinjaTrader `tradebot/strategies/nyvaesnet/platforms/ninjatrader/NyVaEsNet.cs`, MT5 `tradebot/strategies/nyvaesnet/platforms/mt5/NyVaEsNet.mq5`; parita `tester/tests/test_csharp_parity_es.py`; ES / MES 3m |
| `nyvashape` | NY VA SHAPE (mimo registry) | 0 | **mimo registry od 25. 10. 2026** — podmienka tvaru profilu P / b na MNQ ani ES nezlepšila WR ani PF; logika ostáva v `nyva` (`useShape`, predvolene vypnuté) |
| `sweepfvg` | SWEEP FVG 1.0 — výber LQ, CHoCH / BOS, FVG | 0 | zadanie používateľa (10. 10. 2026, nákres): likvidita z výrazných swingov 15m / 1h (skladá sa z grafu, rovnaké vrcholy / dná sa zlúčia), jej výber (prerazenie, voliteľne zavretie späť), do `breakMaxBars` barov CHoCH alebo BOS v protismere (zavretie / knôt za posledným swingom grafu pred extrémom výberu), najbližší signifikantný FVG (≥ `fvgMinAtr` ATR) z pohybu od extrému po zlom, limitka na jeho okraji čaká `entryMaxBars` barov, SL za extrém výberu + rezerva, TP RR / body / najbližšia likvidita; stav sa predpĺňa z dát pred behom (`add_seeded`); MNQ 5m |
| `sweepengulf` | SWEEPING ENGULF 1.0 (LuxAlgo video) | 0 | video LuxAlgo „I Backtested This Viral Trading Strategy“ (oxZj1kSye-g): sviečka vyberie low (high) predošlej a zavrie za jej high (low) — pohltí ju (`engulfMode` range / body), predošlá sviečka smerom manipulácie (`prevCandle`), market na zavretí, kým beží obchod nové signály nie, stop za extrém signálnej sviečky alebo `atrMult` × ATR, cieľ `rrRatio` × stop; filter EMA 200, typ príkazu a potvrdenie sú spoločné obaly; MNQ 4h |
| `varev` | VALUE AREA REVERSION 1.0 (Fabio Valentini) | 0 | video LuxAlgo „I Turned A 4x World Cup Trader's Strategy Into An Indicator“ (dUczefIYKIU): volume profile seansy 18:00–18:00 NY (`profileRows` riadkov, objem sviečky rovnomerne do riadkov, VA `valueAreaPct` % okolo POC; predošlá seansa alebo rozvíjajúca sa dnešná z barov pred aktuálnym), únik zavretím pod VAL / nad VAH, objem únikových sviečok klesá, do `maxBarsOutside` barov návrat zavretím do VA sviečkou v smere s väčším objemom (voliteľne pohltenie), market, stop za extrém úniku, cieľ opačná hrana VA / POC / RR; profil sa predpĺňa z dát pred behom (`add_seeded`); MNQ 15m |
| `silverbullet` | Silver Bullet 1.0 (ICT) — 10–11 NY, sweep, FVG | 0 | ICT Silver Bullet podľa obrázka (zadanie 17. 10. 2026): okno 10:00–11:00 New York, likvidita = high / low od 8:00 po okno a swingy grafu od 8:00, v okne sweep skoršieho dna (→ long) / vrcholu (→ short), do `fvgMaxBars` barov FVG v protismere (voliteľne MSS), limitka na okraji / strede FVG platí do konca okna (alebo market na zavretí sviečky s FVG), stop za extrém sweepu, cieľ najbližšia protiľahlá likvidita aspoň `minRR` R alebo RR; 1 obchod denne; MNQ 5m |
| `asiasweep` | ASIA SWEEP 1.0 | 55 | vybratie likvidity Ázie v londýnskej seanse a obchod do protismeru: range Ázie (20:00–00:00 NY), prieraz jeho maxima / minima v okne Londýna (2:00–5:00) a návrat do rangu, vstup do protismeru vstupným modelom IBS imbalance / pin bar / ktorýkoľvek / zavretie, stop za sweep (alebo signálnu sviečku / ATR), cieľ RR / opačná strana rangu / stred / naked POC; voliteľný filter naked POC z volume profilu predošlého dňa (v smere obchodu musí ležať nedotknutý POC); EURUSD 5m |
| `svp` | Volume Profile POC 1.0 | 58 | seansový volume profile New York seansy z barov grafu (POC, value area); úroveň = POC predošlej seansy alebo vyvíjajúci sa; pod POC short a nad POC long na dotyk (limitka alebo IBS imbalance / pin bar), retest po prerazení POC zavretím; stop ATR / body, cieľ RR alebo hrana value area; voliteľne Fibonacci ako konfluencia (POC v pásme návratu nohy, stop za nohu, cieľ na extenzii) |
| `percoco` | Craig Percoco 1.0 | 44 | podľa videa Craiga Percoca: 15m trend zo štruktúry a nevyplnené 15m FVG ako body záujmu; na 1m po dotyku CHoCH v smere, FVG v jeho pohybe, limitka na stred FVG, stop pod low pohybu, cieľ pevne v R (4); okno od 9:30 NY |

### Spoločné polia vstupu — má ich mať každá stratégia

Každá stratégia má **typ vstupu** (market / limit) a **vstupné modely IBS imbalance a pin bar**. Kto ich nemá
vlastné, dostane ich mixinom configu a obalom enginu — logika stratégie ani jej parita sa nemení a default
je vždy „tak, ako to robí stratégia":

| čo | modul | polia | kto ho nemá a prečo |
|---|---|---|---|
| typ vstupu | `tradebot/core/entry_order.py` | `entryOrderType`, `limitOffsetPct`, `limitValidBars`, `limitKeepRR` | IBS a odnože (`pbEngOrderType`), `breakout` (`orderType`), `sdzone` (`entryMode`), `liquidity` (`entryOrder`) — majú vlastný |
| vstupný model | `tradebot/core/entry_confirm.py` | `entryConfirm` (none / imbalance / pinbar / any), `confirmBars`, `confirmImbMinAtr`, `confirmPbWickPct`, `confirmPbBodyPct` | IBS a odnože, `jss`, `fibo`, `svp`, `liquidity` — majú vlastný `entryModel` |
| filter trendu a volatility | `tradebot/core/entry_filter.py` | `trendFilter` (off / with / against), `trendEmaLen`, `trendTF`, `volFilter` (off / low / high), `volLookback` | IBS a odnože, `liquidity` — majú vlastný |
| veľkosť pozície a strop straty | `tradebot/core/entry_sizing.py` | `fixedQty` + `qty` (pevný počet kontraktov namiesto rizika), `skipOverRisk` (obchod, ktorého strata na stope by bola väčšia než riziko na obchod `riskDollar` / `maxLossDollar`, sa vynechá; počet nadol na celý krok). Strop pri počte z rizika (`fixedQty` ani `legacyPineSizing` nie je zapnutý) platí **vždy** — podlaha 1 kontrakt riziko neprebije (audit N-LIVE-20); `skipOverRisk` ho zapína pre pevný počet | nikto — polia sú v predkovi `StrategyConfig`, popisy do formulára doplní `StrategySpec` |

Obaly nasadzujú oba runnery (`wrap_entry_sizing(wrap_entry_order(wrap_entry_confirm(wrap_entry_filter(engine))))`): filter trendu pustí vstup len na správnej strane EMA, market vstup stratégie sa podrží do
potvrdzovacej sviečky (stop ostáva, cieľ na rovnaký RR, veľkosť na rovnaké riziko) a potom sa dá poslať aj limitkou.
Stratégia s jadrom v C# nesie tie isté polia v configu (`OrbConfig.cs`) kvôli zhode; obal beží v Pythone.
Veľkosť pozície je posledná, aby riziko počítala z konečnej ceny vstupu; stratégia ďalej sama počíta počet z rizika (`inst.qty_for_risk`) a obal ju len prepíše pevným počtom alebo vstup zahodí.
Nová stratégia: pridaj všetky tri mixiny do configu a `entry_order_params` / `entry_confirm_params` /
`entry_filter_params` do `params.py` (strážia `tradebot/tests/test_entry_confirm.py`, `test_entry_filter.py`).


`demo_breakout` je zámerne malá a zámerne **úplná**: má všetko, čo tento návod vyžaduje,
takže sa dá kopírovať riadok po riadku. Keď si vyberáš vzor, ber ju — IBS je port
115-vstupového Pine skriptu a väčšina jej zložitosti je vlastnosť tej stratégie, nie rámca.

## Čo je generické a čo je vec stratégie

Toto je celý model. Kto ho má v hlave, nemusí hľadať, kam čo napísať:

| generické (nedotýkaš sa toho) | vec stratégie (píšeš to) |
|---|---|
| prehratie barov, sviečky, timeframy, sklad dát | logika: kedy je setup, kedy vstup, aký SL a TP |
| Freqtrade `IStrategy`, MultiCharts študia, emulátor | čísla a prepínače (config) a ich rozsahy |
| formulár webapp, história behov, graf, hľadanie | popisy parametrov (`params.py`): skupina, titulok, tooltip |
| break-even, charakter, skupiny obchodov, náhoda, Monte Carlo | mená kresieb, ktoré nesú SL/TP, pole s rizikom, vedomosti o ladení |
| sizing z rizika, tick size, zaokrúhľovanie ceny | čo znamená „setup" a koľko histórie na to treba |

Vo všetkých riadkoch vpravo platí to isté: **stratégia to o sebe povie deklaratívne** v
`StrategySpec`, generická časť si to vyzdvihne z registry a menom ju nepozná.

## Čo je kde

```
tradebot/
  core/paths.py         cesty v repozitári (dáta, archívy, tester/) - jediné miesto, kde sú napísané
  core/                 generické jadro: Bar, InstrumentSpec, SizeSpec, BarHistory, SessionClock,
                        StrategyConfig (báza configu + load_profile), Engine protokol + EngineOutput,
                        OrderIntent/StateEvent/MarketContext, TradePlan, DrawCommand + DrawKind registr
  strategies/
    __init__.py         STRATEGIES — nájde každý podbalík so SPEC sám (abecedne), get_spec(), spec_for_config()
    tables.py           tabuľka stratégií v README z registry (python -m tradebot.strategies.tables)
    base.py             StrategySpec (popis stratégie), ChartLayer (vrstva grafu)
    hyperopt.py         StrategyHyperopt — čo o ladení vie stratégia (báza)
    <key>/              jedna stratégia (viď checklist nižšie) — vrátane jej configs/ a docs/
  adapters/freqtrade/   TradebotStrategyBase (generická IStrategy), EngineRunner, export_chart
  adapters/multicharts/ TradebotSignal (generická študia), MCRunner, MCDrawSink, emulátor
  adapters/csharp/      most do C# jadra: CSharpEngine, csharp_engine_factory, preklad tradebot/core/ports/csharp/
  adapters/ninjatrader/ TradeBotStrategy.cs (generická NinjaScript stratégia) + inštalácia
  webapp/               tester: výber stratégie, formulár z popisov stratégie, história, graf s vrstvami
deploy/freqtrade/user_data/strategies/<Trieda>.py   shim pre resolver Freqtradu — generovaný z registry, necommituje sa
docs/profily_archiv/<key>/                                    archivované profily
tester/runs/, tester/profiles/                                história behov a profily testerov
```

Balík jednej stratégie:

```
tradebot/strategies/moja/
  __init__.py        SPEC = StrategySpec(...) — jediné, čo o nej vie zvyšok sveta
  config.py          parametre (dataclass), rozsahy, jednotky, vlastné kontroly
  params.py          popisy parametrov pre formulár: skupina, titulok, tooltip
  engine.py          logika: on_bar() -> EngineOutput
  drawing.py         vlastné druhy kresieb
  meta.py            metadáta pre webapp: vrstvy grafu, názvy, závislosti prepínačov
  hyperopt.py        čo o ladení vieme: odporúčania, varovania, väzby, FEATURE_PARAMS
  freqtrade.py       trieda nad TradebotStrategyBase (obvykle 5 riadkov)
  multicharts.py     trieda nad TradebotSignal (obvykle 3 riadky)
  platforms/multicharts/Moja_Signal.py   šablóna študie pre PowerLanguage .NET Editor
  platforms/ninjatrader/MojaNet.cs       (len C# port) stratégia pre graf NinjaTradera
  platforms/mt5/MojaNet.mq5              (len C# port) Expert Advisor MetaTraderu 5
  parity.json        (len C# port) parita proti Python predlohe — viď „Stratégia s jadrom v C#“
  zaklad.json        domovský trh a cenové polia pre profily ZAKLAD_<trh> (SMERNICA V2 krok 3a)
  configs/           profily stratégie (JSON)
  docs/sources/      Pine zdroj — LEN keď o neho niekto požiada
  docs/ANALYTIKA.md  generovaná analytika + posudok (viď nižšie)
  docs/VYSVETLIVKA.md vysvetlivka pre začiatočníka — webapp ju ukáže v okne „Ako funguje táto stratégia?"
```

## Postup

### 1. Popisy parametrov

`params.py`: `GROUPS` (poradie skupín vo formulári) a `PARAMS` — `pole -> {group, title,
tooltip, [step], [inline], [options], [type]}`. Je to **jediný** zdroj toho, ako sa
parameter volá po ľudsky a čo robí; formulár webapp aj `cli params` ho čítajú odtiaľ
(`StrategySpec.param_meta`).

Čo sem **nepatrí**: rozsahy, defaulty, typy a hodnoty enumov. Tie sú v `config.py`
(`CONSTRAINTS`, defaulty dataclass, `SIZE_FIELDS`, `ENUM_FIELDS`) a formulár si ich
vyzdvihne odtiaľ, takže sa nemajú ako rozísť s tým, čo config prijme. `type` sa deklaruje
len tam, kde sa z hodnoty odvodiť nedá — farba a voliteľné pole s defaultom `None`.

Že popis má **každé** viditeľné pole, stráži `test_registry.py`.

**Formulár ponúka presne to, čo kód číta.** Každé pole configu musí engine, modul
stratégie alebo adaptér naozaj čítať — pole, ktoré sa dá ladiť a nič nerobí, je horšie
než žiadne. Stráži to `tradebot/tests/test_param_parity.py` (statická kontrola nad
kódom stratégie, `tradebot/core` a adaptérmi). Výnimky sú dve a obe sa deklarujú:

- **Pine vstup, ktorý port vedome nepoužíva** (alerty, tabuľky na graf TradingView) →
  do configu nepatrí: `REMOVED_INPUTS` v `meta.py` s dôvodom (test parity s Pine ho tak
  pozná menovite), a ak už v configu bol, aj `RETIRED_FIELDS`. Len výnimočne, keď ho
  profil musí niesť (IBS `state4MaxBars`, Pine „Rezerva"), → `INERT_INPUTS`: config ho
  drží, formulár ho neukáže. Test stráži aj opak: keď ho kód začne čítať, musí sa vrátiť
  do formulára.
- **Zrušené pole** → zmaž ho z configu aj `params.py` a pridaj do `RETIRED_FIELDS`
  (`meno -> dôvod`). Staré profily a behy ho nesú; `from_dict` ho s varovaním preskočí
  namiesto toho, aby profil odmietol.

### 2. Config — čísla a ich hranice

`config.py`: `@dataclass class MojaConfig(StrategyConfig)` s poľami a s tabuľkami ako
`ClassVar`. Keď stratégia Pine má, názvy polí sú zhodné s Pine identifikátormi — test
parity ich porovná:

| tabuľka | na čo |
|---|---|
| `SIZE_FIELDS` | veľkostné polia so `SizeSpec` a ich jednotkou (`abs`, `ticks`, `atr`, `pct`) |
| `ENUM_FIELDS` | polia s uzavretým zoznamom hodnôt; formulár si z enumu vezme aj ponuku |
| `CONSTRAINTS` | `min`/`max` — webapp aj CLI podľa nich odmietnu nezmysel |
| `PORT_ONLY_FIELDS` | polia, ktoré Pine nemá (`leverage`) — rozšírenia portu s defaultom zhodným s Pine správaním |
| `RETIRED_FIELDS` | zrušené polia (`meno -> dôvod`) — staré profily s nimi sa načítajú, pole sa preskočí |

Vlastné pravidlá (napr. „koniec okna musí byť za začiatkom") idú do `_problems()`.
`CONFIG_DIR = Path(__file__).parent / "configs"`.

Prahy píš v jednotkách, ktoré sa dajú preniesť: `atr` alebo `pct`. Prah v absolútnych
cenových bodoch znamená na BTC niečo iné než na EURUSD, takže stratégia s takými prahmi
sa nedá porovnať na inom trhu ([matica](../tester/AI_TESTING.md)).

### 3. Engine — celá logika

`engine.py`, trieda s `__init__(cfg, inst, chart_tf_minutes)`. Kontrakt je v
[`tradebot/core/engine.py`](../tradebot/core/engine.py) a je zámerne úzky:

```python
class MojaEngine:
    def __init__(self, cfg, inst, chart_tf_minutes):
        self.cfg, self.inst, self.chart_tf_minutes = cfg, inst, chart_tf_minutes
        self.history = BarHistory(maxlen=..., atr_len=...)
        #: predhistória grafu (okná, ATR) + indikátory s vlastnou predhistóriou na svojom TF
        self.warmup = (Warmup(chart_tf_minutes)
                       .add(f"ATR {cfg.atrLen}", self.history.atr_warmup_bars)
                       .add_seeded("Supertrend 10 @60m", supertrend.warmup_bars, 60, self._seed_st))
        #: koľko barov GRAFU treba, kým sú signály platné (Freqtrade startup_candle_count, min. 300)
        self.required_history = self.warmup.chart_bars

    def on_bar(self, bar, htf=None, ctx=None) -> EngineOutput: ...
    def final_drawings(self, bar) -> list[DrawCommand]: ...
```

- **`on_bar` sa volá presne raz na každý uzavretý bar grafu.** Engine je **čistý**: žiadne
  I/O, žiadny globálny stav, všetko v `self`. To je to, čo umožňuje, aby ten istý kód
  bežal vo Freqtrade backteste, v MultiCharts a v emulátore a dával rovnaké signály.
- **`ctx: MarketContext`** je to, čo engine sám nevie a musí mu to povedať adaptér: či je
  v obchodnom okne, aká je pozícia (`position_size`), ktoré ordery reálne bežia. Nikdy si
  pozíciu nedrž sám — adaptér ju pozná lepšie.
- **`EngineOutput`** nesie `orders` (`OrderIntent` s `TradePlan`), `drawings`, `events`
  a `close_session` (zavri všetko za trh, Pine `strategy.close(immediately=true)`).
  Engine sám **nikdy neobchoduje** — len povie, čo chce.
- **`TradePlan`** je plán obchodu: smer, vstup, SL, TP, veľkosť, `sl_distance`. Veľkosť
  počítaj z rizika (`inst.qty_for_risk(riziko, sl_distance)`), nie z pevného počtu kusov —
  inak sa výsledok nedá prepočítať na iný účet. Pole rizika pomenuj **`riskDollar`** (`risk_field`
  v `SPEC`): podľa toho mena ho nájde obal veľkosti pozície. **Pevný počet kontraktov a strop straty
  dopĺňaj vždy, keď má stratégia stop** — do enginu ich nepíš, dá ich obal `entry_sizing.py`
  (`fixedQty` + `qty`, `skipOverRisk`); stačí, aby `TradePlan` niesol skutočný stop a `sl_distance`.
  Ak ich má Pine ako vlastné vstupy, deklaruj ich v configu s jeho defaultom — obal je potom no-op.
  Stratégia bez stopu (`sl_distance` 0) strop straty nemá ako uplatniť a v posudku to treba povedať.
  **Trailing** patrí do `TradePlan.trailing`
  (`TrailingPlan`, prípadne potomok s vlastným `stop_price`); oba adaptéry ho berú odtiaľ,
  vo Freqtrade ho netreba písať znova.
- **Predhistória** (`tradebot/core/warmup.py`) má dve časti, ktoré sa nemiešajú:
  - **graf** — `Warmup.add`: okná histórie a indikátory na TF grafu. `chart_bars` je
    `required_history`, z neho Freqtrade `startup_candle_count` (minimum triedy **300**).
    Stavová logika (dni S/R úrovní, predošlá seansa, denný limit, životnosť zón) sa sem
    **nepočíta** — beh začína s prázdnym stavom tak ako vždy.
  - **indikátor na vlastnom vyššom TF** (skladaný z barov grafu, napr. IBS Supertrend/ADX,
    vyššie TF divergencie) — `Warmup.add_seeded(meno, warmup_bars, tf, seed)`. Počet barov
    **jeho** TF povie indikátor (`rma_bars`, `ema_bars`, `sma_bars`: Supertrend(10) = 40,
    ADX 14/14 = 111) a predhistóriu grafu **nezväčšuje**. Adaptér pred prvým barom zavolá
    `seed_engine(engine, dáta, first_ms)`: z riadkov **pred** `first_ms` poskladá bary TF
    indikátora cez `tradebot.core.candles.resample_ohlcv` a `seed(uzavreté, rozpracovaný)`
    ich prehrá výpočtom a rozpracovanú periódu vloží do agregátora (metóda `prime`).
    Stav na prvom bare je tak ten istý ako po tých baroch naživo; dáta od `first_ms` ho
    neovplyvnia. `seed` smie ísť len pred prvým barom (inak `RuntimeError`).
  - kým indikátor nemá `warmup_bars` barov svojho TF (bez dát pred behom), smer nepovolí
    a hlási „SA ROZBIEHA".

  Kde sa seeduje: **Freqtrade** backtest/hyperopt — sviečky TF behu pred prvým riadkom
  DataFrame z disku (dátový handler, bez vypchávky; `_seed_runner`); **dry-run a live** —
  TF indikátorov si stratégia vypýta cez `informative_pairs()`, runner začne na prvom riadku
  DataFrame od burzy zarovnanom na ich periódy (ak za ním ostane `startup_candle_count`
  sviečok) a seeduje sa z uzavretých barov od DataProvidera pred ním; TF mimo burzy, málo
  sviečok pre limit burzy alebo nezarovnaný štart → sviečky TF behu z histórie burzy
  (`Exchange.get_historic_ohlcv`), poskladané cez `tradebot.core.candles`. Signál z baru bez
  celej predhistórie grafu vstup neurobí; reštart aj diera v sviečkach postavia runner nanovo
  ([FREQTRADE.md](FREQTRADE.md#predhistória-v-dry-run-a-live)). `seed_engine` preto berie
  aj funkciu `need -> DataFrame` (každý indikátor iný zdroj).
  **Emulátor MultiCharts** — 1m dáta pred `from_ms` (predhistória grafu sa neemuluje ako
  doteraz). **Živá študia MultiCharts** — neseeduje: `CalcBar` beží na celej histórii
  grafu, indikátor sa rozbehne na nej; `StartCalc` vypíše, koľko hodín dát treba.
  Pevné `+ 40` × pomer TF do `required_history` nepíš — to je presne to, čo seeding nahrádza.
- **Kresli, čo si spočítal.** Kresby nie sú ozdoba: sú jediné miesto, kde ostane **plán**
  obchodu tak, ako ho engine vypočítal (v `trades.json` je len to, čo Freqtrade nakoniec
  urobil). Bez TP/SL boxu nemá analytika vzdialenosť stopu ani plánovaný RR. Box musí mať
  `x1_ms = bar.time` baru signálu — tým sa páruje s obchodom.

### 4. Kresby a metadáta

`drawing.py`: vlastné druhy, `MOJ_DRUH = DrawKind.register("moj_druh", "MOJ_DRUH")`.
Generické druhy (`tp_box`, `sl_box`, `entry`, `exit`, `session`) registruje jadro.

`meta.py`: `REMOVED_INPUTS`, `INTENTIONAL_DEFAULT_DIFFS`, `FEATURES` (prepínač →
podnastavenia, ktoré formulár skryje, keď je vypnutý), `PARAM_NOTES`, `LAYERS` (`ChartLayer(id, titulok, druhy, farba)`),
`KIND_TITLES`. Vrstva smie obsahovať len **registrované** druhy a stratégia má naozaj
kresliť to, čo vo vrstve deklaruje — inak je vo webapp prepínač, ktorý nič nezapína.

### 5. Profily

`configs/<default_profile>.json` s `_title`, `_strategy: "moja"`, `_instrument` (kľúč
z `tradebot.core.types.INSTRUMENTS`) a **len odchýlkami** od Pine defaultov. Profil,
ktorý sa má na dvoch enginoch líšiť, má blok `_engine_overrides`
(`{"multicharts": {…}}`) — nie dva takmer rovnaké súbory.

Základné profily pre SMERNICU V2 sú `ZAKLAD_<trh>` (MNQ, ES, MYM, MGC, 6E, BTC) — predvolené hodnoty kódu,
cenové polia prepočítané pomerom ATR; vyrába ich `docs/audity/2026-11-27-smernica-v2/zaklad_profily/build.py --apply`
z `zaklad.json` v balíku stratégie: domovský trh predvolených hodnôt s dôkazom (`home`, `istota`, `dokaz`), cenové
polia (`price_fields`: pole → `abs` cena / `ticks` ticky trhu / `usd` $ cez `usdPerPoint`) a koniec seansy napevno
v kóde (`fixed_exit`); stráži to `tester/tests/test_zaklad_json.py`. Stratégia bez `zaklad.json` sa preskočí. Stratégia pre **jeden
trh** (kópia `<predloha><trh>` alebo zadanie len pre jeden trh) má v `StrategySpec` pole `market="MGC"` (a pod.),
default `ZAKLAD_<trh>` a len tento jeden základ; ostatné majú všetkých šesť. Stráži to
`tradebot/tests/test_config.py::test_single_market_strategies_have_only_own_zaklad` (aj proti `web_market`).

### 6. Adaptéry (oba)

```python
# freqtrade.py
class MojaStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "moja"
    ENTRY_TAG_PREFIX = "moja:"      # tag = prefix + čas baru signálu v ms
    timeframe = "5m"

# multicharts.py
class MojaSignal(TradebotSignal):
    STRATEGY_KEY = "moja"
```

Plus šablóna študie v balíku (ukazovateľ, žiadna logika):

- `platforms/multicharts/Moja_Signal.py` — šablóna študie: trieda **bez rodiča**, metódy
  (`Create`, `CalcBar`, …) priamo v nej, delegujú na `MojaSignal`. Kompilátor MultiCharts
  x Python zdedené metódy nevidí; stráži to `test_multicharts_templates.py`.

Shim pre Freqtrade nepíšeš: `tradebot.adapters.freqtrade.shims` vygeneruje `deploy/freqtrade/user_data/strategies/
<freqtrade_class>.py` s prázdnou podtriedou (resolver chce v súbore doslova `class <Meno>(` a `__module__` = meno
súboru) pre každú stratégiu z registry. Robí to `tester.ftrun` pred každým behom a setup; súbory sa necommitujú.
Holý `freqtrade` (Docker) potrebuje najprv `python -m tradebot.adapters.freqtrade.shims`.

Háky vo Freqtrade sú voliteľné a väčšina stratégií nepotrebuje ani jeden:
`_after_profile` (napr. `can_short` z parametra), `_feed_informative`, `custom_exit`.
Trailing nie je hák: generický `_trailing_stop` ho berie z plánu obchodu.

### 7. Registry

Nič sa nedopisuje: `tradebot/strategies/__init__.py` pri importe prejde podbalíky a vezme každý `SPEC`
(kľúč musí byť meno adresára). Balík, ktorý je len logikou pre iné stratégie, má `REGISTERED = False` (`nyva`).
V `__init__.py` balíka najprv `from . import drawing` (registrácia druhov musí byť prvá), potom `SPEC` aj so
zaradením vo webapp (`web_market`, `style` — nižšie).

### 8. Testy

```bash
PY -m pytest tradebot/tests/test_registry.py tradebot/tests/test_param_parity.py tester/tests/test_pine_parity.py
```

Registry test je [tento checklist ako test](../tradebot/tests/test_registry.py): profil,
popis každého parametra, shim, šablóna, druhy vo vrstvách, FEATURES. Parity test porovná
config s Pine (názvy, defaulty, rozsahy) — a keď stratégia Pine nemá, ticho sa preskočí. K tomu napíš **test enginu na syntetických baroch** (vzor:
[`tradebot/tests/test_demo_engine.py`](../tradebot/tests/test_demo_engine.py)) do
`tradebot/strategies/<key>/tests/test_engine.py` (s prázdnym `__init__.py`; pytest ho nájde sám a tester ho smie
meniť, `tradebot/tests/` je aplikácia — [ZONY.md](ZONY.md)) — bez neho
je jediná kontrola logiky backtest, a ten povie „menej obchodov", nie „tu je chyba".

## Oba enginy: nie je odporúčanie, ale podmienka

Stratégia žije v dvoch svetoch: **Freqtrade** (krypto, futures, backtest a dry/live) a
**MultiCharts** (indexy, akcie, forex cez brokera). Nie sú to dva porty tej istej
myšlienky — je to **jeden engine** a dva tenké adaptéry, ktoré ho volajú. Práve preto sa
oplatí písať oba naraz: keď funguje jeden, druhý je trieda s tromi riadkami a šablóna.

Prečo to má byť podmienka:

- **Kontrola samej seba.** Keď sa tá istá logika prehrá dvoma nezávislými cestami a dá
  iné signály, jedna z nich je zle. Bez druhého enginu sa to nedozvieš.
- **Trhy.** Krypto futures a NAS100 sú iné režimy. Stratégia, ktorá drží len na jednom
  z nich, je vlastnosť toho trhu — a to je dobré vedieť skôr než neskôr.
- **Cena je nulová dopredu a vysoká spätne.** Dopísať MultiCharts vetvu k hotovej
  stratégii znamená znova prejsť všetky rozhodnutia, ktoré sa niekde tichým predpokladom
  opreli o Freqtrade a jeho fill model.

Čo sa v oboch **líši a líšiť má**: fill model. Signály sú rovnaké, ale ako sa order naplní
vnútri baru, je vec platformy. Preto sa každý beh púšťa s `--timeframe-detail 1m` a záver
pre MultiCharts patrí emulátoru, nie Freqtrade behu:

```bash
PY -m tester.webapp.cli run --strategy moja --profile moj_profil \
   --timerange 20250904-20260904 --engine freqtrade   --note "referencia"
PY -m tester.webapp.cli run --strategy moja --profile moj_profil \
   --timerange 20250904-20260904 --engine multicharts --note "ten isty profil emulatorom"
```

Rozdiel v počte obchodov medzi tými dvoma behmi má mať vysvetlenie. Keď ho nemá,
nie je hotová ani jedna vetva. Podrobne: [FREQTRADE.md](FREQTRADE.md) §G,
[MULTICHARTS.md](MULTICHARTS.md).

## Analytika a posudok: bez nich to nie je hotové

Kód, ktorý beží, hovorí len to, že beží. Otázka, ktorá rozhoduje, je iná — **aká je tá
stratégia, na čo sa hodí a či za tým vôbec niečo je**. Odpoveď má každá stratégia
v `tradebot/strategies/<key>/docs/ANALYTIKA.md` a vzniká jedným príkazom:

```bash
PY -m tester.webapp.cli checkup --strategy moja --profile moj_profil --timeframe 5m
```

Päť referenčných okien → charakter → skupiny obchodov → test proti náhode → slabnúci edge
→ Monte Carlo, z toho dva zoznamy („v čom je dobrá", „kde má chyby") a dokument. Čo presne sa meria
a prečo práve to: [ANALYTIKA.md](ANALYTIKA.md).

Aby sa dala zmerať celá, musí `SPEC` deklarovať štyri veci:

| chcem v analytike | v `SPEC` | bez toho |
|---|---|---|
| vzdialenosť stopu a plánovaný RR | `sl_kind`, `tp_kind` | tie dve vlastnosti sa nepočítajú |
| prepočet na iný účet, odporúčanie rizika | `risk_field`, `fixed_size_field` | Monte Carlo obchody len premieša |
| odkaz „preladiť tento parameter" | `hyperopt_cls` → `FEATURE_PARAMS` | analytika povie čo kazí výsledok, ale nie čím to zmeniť |
| odporúčaný priestor pre hyperopt | `hyperopt_cls` → `SUGGESTED`, `WARN` | `--suggested` nemá čo ponúknuť |

Na konci dokumentu je **posudok od AI** a ten k stratégii patrí rovnako ako čísla:
čísla povedia, čo sa stalo, posudok povie, čo si o tom myslieť. Odpovedá na šesť otázok —
kam sa stratégia hodí a kam nie, či má potenciál, čo treba dorobiť, čo otestovať ďalej,
či je vôbec použiteľná, a čo by sa dalo pridať. Píše ho AI (v Claude Code) do dokumentu
medzi značky `POSUDOK`; `cli checkup` ho pri prepočte prenesie a keď sa čísla medzitým
zmenili, označí ho za starý. Dokument bez posudku je tabuľka čísel, nie odpoveď.

## Stratégia s jadrom v C# (NinjaTrader)

NinjaTrader 8 Python engine nespustí — stratégia, ktorá má ísť aj tam, má `engine.py` nahradený
triedou v C# v podadresári `ports/csharp/` balíka Python predlohy (`tradebot/strategies/<predloha>/ports/csharp/`,
atribút `[TradeBotEngine("kľúč")]`; preklad ju nájde sám). V Python
balíku ostáva všetko ostatné (config, `params.py`, meta, profily, adaptérové triedy) a `SPEC` povie:

```python
engine_factory=csharp_engine_factory("kľúč"),          # tradebot.adapters.csharp
csharp_dir=STRATEGIES_DIR / "predloha" / "ports" / "csharp",   # tradebot.core.paths
```

Zvyšok rámca (Freqtrade, emulátor MultiCharts, webapp, analytika, hyperopt) sa nemení — engine je pre
neho stále `on_bar() -> EngineOutput`. Testy parity parametrov čítajú pri takej stratégii C# zdrojáky
(`cfg.pole`) a `test_csharp_core.py` stráži, že C# config má každé pole s rovnakým defaultom —
aj `fixedQty`, `qty` a `skipOverRisk` (číta ich `EntrySizingEngine` v `EntryLayers.cs`, stratégia nie).
Do C# parity pridaj variant so `skipOverRisk` a rizikom, pri ktorom strop časť vstupov vynechá.
Obaly pre platformy dá port do svojho balíka: `platforms/ninjatrader/<Meno>.cs` a `platforms/mt5/<Meno>.mq5`
(skopíruj ich zo susedného portu a zmeň meno, kľúč a profil; inštalátory ich zbierajú zo všetkých balíkov). Paritu
bar po bare opíše `parity.json` v balíku portu — `tester/tests/test_csharp_parity_packages.py` ju nájde sám a port bez
nej neprejde:

```json
{"python": "orb15", "market": "mnq", "from": "2021-01-01", "to": "2021-04-01",
 "profiles": ["PRESIEL_SMERNICAMI_ORB_15_5_MNQ_1", "ZAKLAD_MNQ"]}
```

Vzory sú `ibsnet` a `orbnet` (parita `orb15net`); celé pravidlá, most a NinjaTrader adaptér: [NINJATRADER.md](NINJATRADER.md).

## Informatívny timeframe

Stratégia, ktorá potrebuje vyšší TF (IBS: detekčný TF zón), deklaruje `informative_tfs(cfg)`
a `htf_feeder(cfg, chart_tf)`. Feeder má `load(bars, extra)` pre Freqtrade (predpočítané
z informative dataframe), `feed(bar)` pre MultiCharts (Data2 po jednom) a `window_for(ts)`,
ktoré vráti to, čo engine dostane ako `htf`. Vzor: `tradebot/strategies/ibs/htf.py`.
Stratégia bez informatívneho TF dá `None` a engine dostáva `htf=None`.

Vyšší TF sa **vždy** skladá z 1m cez `tradebot/core/candles.py` — webapp graf, simulátor,
emulátor aj súbory pre Freqtrade. Keby sa to pravidlo rozišlo, porovnanie platforiem
prestane niečo znamenať.

## Ako to používajú adaptéry a webapp

- **Freqtrade**: `TRADEBOT_PROFILE` (názov z `configs/` stratégie alebo cesta k JSON),
  trieda zo shimu, `--timeframe` z webapp/CLI; stĺpce `tb_*`, `enter_tag` s prefixom
  stratégie.
- **MultiCharts**: šablóna študie, profil cez `PROFILE` v šablóne alebo `TRADEBOT_PROFILE`;
  Data2 len ak stratégia má informatívny TF; ordery `tb_sl`, `tb_tp`, `tb_session_end`.
- **Webapp**: select Stratégia prekreslí formulár a profily, beh nesie `settings.strategy`,
  história má stĺpec Stratégia (hľadanie `strat=moja`), graf berie vrstvy zo `SPEC.layers`.
- **CLI**: `python -m tester.webapp.cli run --strategy moja --profile <nazov|cesta> …`,
  `params --strategy moja`, `checkup --strategy moja`.

## Zaradenie vo webapp: trh, typ, LIVE

Výber stratégie vo webapp má fialové priečinky podľa trhu — **NASDAQ**, **ZLATO**, **S&P 500**, **EURUSD** — a v každom
**TRENDOVÉ**, **SKALPOVACIE**, **RANGEOVÉ** a **LIVE** (nakoniec **OSTATNÉ** pre to, čo nie je ladené na žiadny z trhov).
Zaradenie píše stratégia sama v `SPEC` (webapp ho dostane zo servera, `settings.js` sa nemení):

* **každá nová stratégia** má `web_market="NASDAQ"` a `style="TRENDOVÉ"` (a pod.) — trh = na čo je ladená (NQ / MNQ →
  NASDAQ, GC / MGC → ZLATO, ES / MES → S&P 500, MYM → DOW, BTC → BTC, 6E / EURUSD → EURUSD; povolené hodnoty
  `WEB_MARKETS` a `STYLES` v `tradebot/strategies/base.py`), typ podľa logiky: **trendová** (prieraz, pokračovanie trendu, momentum dňa),
  **skalpovacia** (malý cieľ, obchod na minúty), **rangeová** (návrat do rozsahu, otočka po výbere likvidity, férová cena);
* **prepis do C# jadra** (`s.csharp`, aj EOD kópia) sa zaradí sám do **LIVE** trhu svojej predlohy — LIVE sú stratégie
  nachystané na NinjaTrader a MT5. Nový trh = položka vo `WEB_MARKETS` aj v `TRHY` webapp (zmena aplikácie).
* tabuľku v README obnoví `python -m tradebot.strategies.tables` (vývojár alebo zlúčenie vetvy testera).

## Kedy je hotová

| # | čo | ako to overiť |
|---|---|---|
| 1 | balík so `SPEC`, popisy parametrov, šablóna `platforms/multicharts/`, vysvetlivka `docs/VYSVETLIVKA.md` | `pytest tradebot/tests/test_registry.py` |
| 1c | zaradenie vo webapp: `web_market` a `style` v `SPEC` (viď vyššie) | `pytest tester/tests/test_webapp_audit_1109.py`, výber stratégie vo webapp |
| 1d | C# port: `platforms/ninjatrader/`, `platforms/mt5/`, `parity.json` | `pytest tester/tests/test_csharp_parity_packages.py` |
| 1b | každé pole formulára kód naozaj číta, inertné a zrušené sú deklarované | `pytest tradebot/tests/test_param_parity.py` |
| 2 | config sedí s Pine (ak Pine je) | `pytest tester/tests/test_pine_parity.py` |
| 3 | logika enginu | vlastný test na syntetických baroch |
| 3b | veľkosť pozície: počet z `riskDollar`, pevný počet a strop straty (`fixedQty`, `qty`, `skipOverRisk`) platia | `pytest tradebot/tests/test_entry_sizing.py`; beh so `skipOverRisk` nemá obchod so stratou na stope nad riziko |
| 4 | celý balík nič nerozbil | `pytest -q` (vrátane golden testov IBS) |
| 5 | beží vo Freqtrade | `cli run --strategy moja --engine freqtrade …` |
| 6 | beží v MultiCharts | `cli run --strategy moja --engine multicharts …` a rozdiel má vysvetlenie |
| 7 | analytika | `cli checkup --strategy moja …` → `docs/ANALYTIKA.md` |
| 8 | posudok | šesť otázok zodpovedaných v tom istom dokumente |
| 9 | **SMERNICA V2:** hlavička hypotézy commitnutá pred prvým behom, pokusy v registri v rozpočte (≤ 300 konfigurácií, ≤ 5 parametrov) | `python -m tester.register check <h>`, `status <h>` ([REGISTER.md](REGISTER.md)) |
| 10 | brány z registra na L: walk-forward, DSR (N_eff aj N), PBO, haircut, Sortino, plató, odolnosť; fill v2 | `python -m tester.walkforward …`, `python -m tester.robust … --hypothesis <h> --save` → stav ✅ 🟡 ⏳ ⚠ ❌ |
| 11 | trezor raz, výsledok 8b a 8c; portfólio účtu (krok 11) | `cli run --hypothesis <h> --vault B`, `python -m tester.vault <beh> --hypothesis <h>`, `python -m tester.account_risk …` |

Až potom je odpoveď na otázku „čo tá stratégia je" v repozitári, a nie v hlave toho,
kto ju písal.

## Rozpracované zadania

Stratégia, ktorá sa ešte len má postaviť, má zadanie v `tradebot/strategies/<key>/docs/ZADANIE.md` —
úplné natoľko, aby sa dalo otvoriť v samostatnom sedení bez ďalšieho kontextu (vzor:
[tržná štruktúra](../tradebot/strategies/structure/docs/ZADANIE.md), dnes hotová ako `structure`).
Kam čo patrí: [DIRECTORIES.md](DIRECTORIES.md).

## Časté chyby

- **Zásah do jadra kvôli jednej stratégii.** Keď `tradebot/core` alebo adaptér potrebuje
  vedieť meno stratégie, návrh je zlý. Chýbajúcu informáciu pridaj do `StrategySpec`.
- **Popisy parametrov v Pine.** Pine sa robí len na vyžiadanie a formulár na ňom závisieť
  nesmie — titulky a tooltipy patria do `params.py` pri stratégii.
- **Prahy v absolútnych bodoch.** Fungujú presne na jednom trhu. `atr` alebo `pct`.
- **Pevný počet kontraktov.** Výsledok sa nedá prepočítať na iný účet a Monte Carlo
  nedá odporúčanie k riziku.
- **Vrstva grafu bez kresieb.** Prepínač, ktorý nič nezapína, je horší než žiadny.
- **Stratégia na 1m grafe.** Limity v baroch (`*MaxBars`) znamenajú na 1m inú stratégiu.
- **Záver z jedného okna.** Päť referenčných okien, a pozerá sa **znamienko po rokoch**,
  nie súčet.
- **Ladenie pred analytikou.** Hyperopt na stratégii, o ktorej nevieme, či je odlíšiteľná
  od náhody, nájde presne to, čo v tom okne bolo.

Súvisiace: [ANALYTIKA.md](ANALYTIKA.md) (analytika a posudok),
[TYPY_STRATEGII.md](TYPY_STRATEGII.md) (charakter a čo z neho vyplýva),
[HYPEROPT.md](HYPEROPT.md) (ladenie), [ARCHITEKTURA.md](ARCHITEKTURA.md) (prehľad a cesta
dát), [ARCHITECTURE_port.md](ARCHITECTURE_port.md) (návrh),
[../tester/AI_TESTING.md](../tester/AI_TESTING.md) (testovanie z CLI).
