# 39_C1 — Kontrolór C: finálna kontrola B1 (ochrana účtu, námietky 32 A1, A2, A4, A18, A19, A20, A24)

*30. 11. 2026. Čítaný necommitnutý diff (C# jadro DailyStop/AccountGuard/StaticHost/Bridge, MT5 EA a exekútor,
NT AddOn a chart stratégia, tradebot/live, hub, watchdog, testy). Nič v repe nemenené, nič naživo ani na hube.*

## Verdikt: **commitnúť ÁNO** (rozsah B1). Nasadiť naživo až po preklade MQL5/NinjaScript a krokoch 7b/7c na deme.

Žiadny nález neblokuje commit. C3, C4 a C5 opraviť pred ostrým nasadením.

## Čo som spustil

- `python -m tradebot.adapters.csharp.build --force`: OK (TradeBot.dll, TradeBot.Host.exe).
- `ruff check .`: čisté.
- `test_mt5_static_host.py` + `test_account_guard_mono.py`: **23/23 prešlo, 0 preskočených** (pythonnet je v .venv, A24 splnené).
- `test_live_*.py`, `test_hub_plugins.py`, `test_bridge.py`, `test_ninjatrader_faults.py`: všetko zelené okrem
  5× `test_live_journal` (Pillow, prostredie). `test_hub.py` zelený, `test_ninjatrader_tools` 1× pywinauto (prostredie).
- ESLint som nespustil (eslint v tester/webapp nie je nainštalovaný). `live.js` je v strome zmenený, ale nie od B1.
- MQL5 a NinjaScript nemám ako preložiť. Prečítal som ich ručne: polia štruktúr, globálne premenné pred použitím,
  signatúra `Emit`, `CTrade::PositionClosePartial`, const-ref parametre. Chybu syntaxe som nenašiel.

## Námietky A: stav

| A | stav | poznámka |
|---|---|---|
| A1 | vyriešené | `normalize_daily_stop`/`_stored_daily_stop`: prázdne = −4 % / 00:00 Praha. Vypína len `{"on": false}`/`False`. Migrácia v `_migrate`. EA/exekútor `InpDailyStop=true` a hub ich posiela vždy výslovne. NT `deploy.json` vždy, AddOn pri chýbajúcom zázname zapne predvolený stop. Webapp prázdnym poľom stop nevypne. Pozri C1. |
| A2 | vyriešené | Rezervácie čakajúcich vstupov (pamäť + `risk_<účet>.json`, 120 s) v EA, exekútore, AddOne aj chart stratégii. Kontrola po fille: zmenšenie v hedgingu, zatvorenie v nettingu a NT. Pozri C3, C4, C7. |
| A4 | vyriešené v MT5, čiastočne v NT | `DayStartMs` cez DST je overený testom. Okno 5 min = „reset“, potom „history“ z dealov, inak „late“ s varovaním. Sonda A (−3 % pred štartom, equity 93 500) teraz zastaví. NT dáva len varovanie, pozri C6. Pozri C2. |
| A18 | vyriešené | `last == 0` → ticho od `updated`/`created`, najskôr od štartu hubu. Test je. |
| A19 | vyriešené | `RouteSpec.Strategy/Profile`, `DupHold` v exekútore, udalosť `guard` → AddOn `account_guard`. |
| A20 | vyriešené | `FileMode.CreateNew`, `Refresh` neprepíše cudzí živý zámok. Hub `sum_group` a ten istý login odmietne pri create/update. Pozri C5. |
| A24 | vyriešené | Mono test bez pythonnet. V `CI` je skip zlyhaním. Do lint.yml sa nepridal (mimo B1). |

## Nálezy C

| ID | súbor:riadok | BLOKUJE? | nález | čo urobiť |
|---|---|---|---|---|
| C1 | `tradebot/live/deploy.py:317` (migrácia) | nie (overiť pred nasadením) | Pred V2 sa **výslovné vypnutie stopu ukladalo ako ''** (`json.dumps(stop) if stop else ""`). Migrácia ho nevie odlíšiť od „nikdy nenastavené“, takže účtom, ktorým niekto stop zámerne vypol, ho zapne na −4 % / 00:00 Praha. Je to bezpečný smer a A to žiadal, ale je to tichá zmena. | Pred spustením nového hubu vypísať účty s `daily_stop = ''` a v audite (`account_update` s `new.daily_stop = None`) nájsť výslovne vypnuté. Tým zapísať `{"on": false}`, ak to používateľ chce. |
| C2 | `TradeBotEA.mqh:946`, `TradeBotExecutor.mqh:1173` (`DayStartBalance`) | nie | Súčet berie **všetky** dealy vrátane `DEAL_TYPE_BALANCE/CREDIT` (vklad, výber), hoci komentár hovorí „aj vklady / výbery“. Pri neskorom štarte (cesta „history“) po dnešnom **výbere** vyjde základ vyšší o výber a equity je o výber nižšia. Stop sa tak môže spustiť falošne a zatvoriť celý účet. Pri vklade je stop naopak voľnejší. Ďalej `fromSrv` počíta z `TimeCurrent()`, teda z poslednej kotácie. Pri zatvorenom trhu (sobota 00:00) zachytí aj dealy z predošlého dňa. Neškodí to, cez víkend sa neobchoduje. | Sčítať len `DEAL_TYPE_BUY/SELL` (obchodný PnL, komisia, swap, fee). Balance/credit dealy od začiatku dňa pripočítať k základu, aby výber nebol strata. |
| C3 | `TradeBotEA.mqh:1111`, `TradeBotLiveInstance.cs:1596`, `TradeBotStrategy.cs:532`, `TradeBotExecutor.mqh:1353` (`PostFillRisk`) | nie (pred ostrou prevádzkou áno) | Kontrola po fille nemá **žiadnu toleranciu**. Riziko sa počíta z ceny fillu a z aktuálnej equity. Obchod, ktorý pri odoslaní prešiel tesne pod 1,5 %, sa po sklze stop/market vstupu alebo po poklese equity z otvorenej straty inej pozície zatvorí hneď po fille. V nettingu, NT a exekútore sa zatvorí celý. Zasiahne to stratégie, ktorých riziko na obchod je blízko limitu, alebo účty s viacerými súbežnými inštanciami. Nie je to len zamýšľaný prípad „dva limity naraz“. | Zatvárať len pri prekročení s rezervou (napr. > limit × 1,1 alebo > rezervované riziko + sklz). Alebo porovnávať s equity pri odoslaní. Pridať test „sklz 1 tick pri riziku 1,49 % nezatvorí“. |
| C4 | `TradeBotExecutor.mqh:1367` | nie | `others` vynecháva pozíciu podľa `g_xo[i].ticket` (ticket **orderu**). V hedgingu sa zhoduje s pozíciou, v **nettingu nie**. Netto pozícia symbolu (vrátane tohto fillu) sa tam ráta v `others` aj v `mine`, teda dvakrát, a exekútor obchod falošne zatvorí. | Vynechať podľa `position` z `OnEntryFill` (`DEAL_POSITION_ID`), v nettingu celú pozíciu symbolu ako v EA (`OpenRiskOthers`). |
| C5 | `AccountGuard.cs:242` (`DupLock.Claim`) | nie | Prázdny alebo rozpísaný zámok mladší ako 120 s vráti hneď `false` („práve sa zapisuje“) bez druhého pokusu. Dve EA **toho istého vlastníka** (rovnaký kľúč aj profil, iný slot/symbol), ktoré sa spustia naraz so štartom terminálu, sa môžu trafiť do medzery medzi `CreateNew` a zápisom. Druhá potom skončí s INIT_FAILED a MT5 ju sám znova nespustí (watchdog to zachytí až po 30 min). | V tej vetve pár ms počkať a skúsiť znova (napr. 3× 50 ms). Alebo zapisovať obsah do dočasného súboru a vytvoriť zámok atomicky cez `File.Move`. |
| C6 | `TradeBotLiveInstance.cs:2064`, `TradeBotStrategy.cs:748` | nie | A4 v NT: pri neskorom štarte bez súboru stavu zostane len varovanie `base_late`, základ je znížený. NT pritom dáva `AccountItem.RealizedProfitLoss` (denný realizovaný PnL brokera, reset ~17–18 h NY = deň CME/Apex). | Pre pravidlo 18:00 NY brať `CashValue − RealizedProfitLoss` ako `dayStartBalance`. Pre Prahu ponechať varovanie. |
| C7 | `AccountGuard.cs:105` (`PendLoad`) | nie | Zlúčenie so súborom len pridáva. Rezervácia, ktorú uvoľnil **iný proces** (druhý terminál na tom istom účte), zostane v pamäti tohto procesu a ďalší `PendSave` ju vráti do súboru, kým nevyprší (≤ 120 s). Smer je bezpečný (falošné odmietnutia), deje sa len pri dvoch procesoch na jednom účte. | Súbor brať ako pravdu pre cudzie kľúče (pamäť len pre vlastné kľúče procesu). |
| C8 | `TradeBotLiveInstance.cs:1596`, `TradeBotEA.mqh:1094` | nie | V nettingu a NT sa iné inštancie TradeBotu na **tom istom symbole** z `others` vynechajú. NT ráta ako „toto“ len `t.OpenQty`, EA len `openQty` tohto vstupu, takže ich riziko po fille chýba. Docs tvrdia, že sa ráta „celá pozícia symbolu“. | Zosúladiť docs alebo rátať celú pozíciu inštrumentu. |
| C9 | `tradebot/live/drivers/mt5.py:605–640` | nie (prevádzka) | Po aktualizácii má **každý** MT5 účet nové inputy grafov EA (`InpAccountGroups`, `InpDailyStop`) aj exekútora (inputy sú teraz vždy, predtým `{}`). Agent preto reštartuje EA inštancie a terminály s exekútorom. B to priznáva ako zámerné. | Hub a agentov aktualizovať mimo seansy. Najprv preinštalovať DLL v8 a preložiť .mq5 (EA chce `Version() == 8`, inak INIT_FAILED). |
| C10 | `TradeBotStrategy.cs:532` | nie | Chart stratégia volá `PostFillRisk` pri každom čiastočnom fille bez strážcu `Closing`, takže pošle opakované `ExitLong/ExitShort`. Managed režim nadbytok neotočí, len pribudnú ordery a logy. | Strážca „zatvorenie už beží“ ako v AddOne. |

## Kontrolované a v poriadku

- Verzia fasády: `StaticHost.Version() = 8`. EA chce `== 8`, exekútor `>= 8`, test fasády overuje 8. Inštalátor
  .mq5 prekladá.
- Vypnutie stopu ide len výslovne: hub (`{"on": false}`/`False`), driver (`None` → `InpDailyStop=false`), AddOn
  (`"on": false`), EA `InpDailyStopPct = 0` s varovaním. Webapp prázdnym poľom nevypína.
- `DayStartMs` cez DST (Praha leto/zima, dni prechodu, NY 18:00) je pokrytý testom. Neexistujúci čas sa posúva
  o +1 h, pri dvojznačnom sa berie prvý výskyt.
- Polnoc a reštart: základ zo súboru stavu prežije reštart (test). HistorySelect sa volá len kým dnešný základ nie je.
- Rezervácia 120 s: RiskSync ju obnovuje každú sekundu z OnTimer. Synchrónny OrderSend u pomalého brokera trvá
  sekundy, nie 2 min. Pri páde terminálu vyprší, čo je správne.
- Hub `_check_group_duplicate`: dotkne sa len create/update (zapnutie, zmena profilu), existujúce nasadenia nemení,
  vlastný účet vynechá.
- Obchodovanie existujúcich stratégií sa mení len zamýšľane (A2): súčet otvorených pozícií a čakajúcich vstupov
  ≤ 1,5 % môže na účte s viacerými inštanciami odmietnuť vstup, ktorý predtým prešiel, a po fille zatvoriť
  (pozri C3). Signály, sizing ani backtest (MQL_TESTER, `stateDir` "") sa nemenia.

---

## Kolo 2 (30. 11. 2026): kontrola opráv B1 podľa C1–C10

### Verdikt: **commitnúť ÁNO**. Nasadiť naživo až po preklade .mq5/NinjaScript a krokoch 7b/7c na deme (bez zmeny).

Žiadny nový nález commit neblokuje. C7 netreba robiť teraz.

### Čo som spustil
- `build --force`: OK.
- `ruff check .`: čisté.
- pytest `test_mt5_static_host`, `test_account_guard_mono`, `test_live_deploy`, `test_live_drivers_mt5`,
  `test_live_routes`, `test_live_apply`, `test_hub_plugins`, `test_bridge`, `test_ninjatrader_faults`, `test_hub`:
  **316 prešlo, 0 zlyhalo, 0 preskočených**.
- MQL5 a `TradeBotStrategy.cs` som čítal ručne, bez prekladu. `RiskAllowedVolume` má vo fasáde aj v MQL volaniach
  8 parametrov v rovnakom poradí. `g_hedging` v exekútore existuje, `POSITION_IDENTIFIER` je pretypovaný na ulong,
  `Tracked.OpenQty` je `int`, takže `int extra` sedí. Chybu syntaxe som nenašiel.

### C1–C10

| C | stav | poznámka |
|---|---|---|
| C1 | **OK** | `_migrate_daily_stop` mení len riadky s `daily_stop = ''`. Kto mal stop nastavený, má stĺpec neprázdny, takže nikomu sa nevypne. Za vypnutý sa berie len posledný audit s kľúčom `daily_stop` a `null`/`false`. Starý `account_create` audit (HEAD) kľúč `daily_stop` nenesie, takže nenastavený účet sa omylom za vypnutý nepovažuje. Zápis ide do auditu aj logu a beží len raz (potom je stĺpec neprázdny). |
| C2 | OK | Len `DEAL_TYPE_BUY/SELL`, takže výber stop nespustí. Drobnosť (nie): brokeri, ktorí účtujú komisiu alebo swap samostatnými dealmi (`DEAL_TYPE_COMMISSION*`, `CHARGE`), majú základ nižší o tieto poplatky, teda stop o ne voľnejší. Zapísať do docs alebo pripočítať aj tieto typy. |
| C3 | OK, tolerancia je rozumná | Zásah až nad 1,65 %, zmenšuje sa na presný limit 1,5 %. Trvalé prekročenie sa takto nedá dosiahnuť: kontrola pred odoslaním ostáva prísna 1,5 % a ďalší vstup pri 1,65 % otvorených neprejde. Strop je 1,65 % na jeden fill. **Nález C11 (nie):** `InpPostFillTolPct` v EA a exekútore nemá hornú hranicu (NT má `Range(0,100)`, teda až 3 %). Ručne zadaná vysoká hodnota kontrolu po fille vypne. Hub ho nenastavuje. Odporúčam orezať napr. na ≤ 25 a pri vyššej hodnote dať varovanie pri štarte. |
| C4 | OK | Vynechanie podľa ticketu aj `POSITION_IDENTIFIER`, v nettingu celý symbol. Exekútor netting aj tak odmieta (`netting_unsupported`). |
| C5 | OK | 3× 50 ms, najviac ~150 ms `Sleep` v DLL. V EA pri štarte je to v poriadku. V exekútore sa `DupClaim` volá každé 2 s, ale čaká sa len pri prázdnom zámku. Mono test to pokrýva. |
| C6 | OK s výhradou (nie) | Použije sa len pre deň CME, kým dnešný základ nie je. Výhrada: `RealizedProfitLoss` NinjaTrader na niektorých pripojeniach nuluje pri reconnecte alebo o polnoci. Ak v ňom ostane **včerajšia** strata, základ vyjde vyšší a pri neskorom štarte (cesta „history“) môže stop zastaviť falošne. Filter „> ½ zostatku“ to nezachytí. Je to zriedkavé (štart > 5 min po 18:00 NY bez súboru stavu), ale treba to overiť na deme Apex/Tradovate (doplniť do 7c). Bezpečnejšie by bolo použiť `dayStart` len vtedy, keď sedí so súčtom `Account.Executions` od začiatku dňa. |
| C7 | otvorené, **netreba teraz** | Bezpečný smer (len falošné odmietnutia ≤ 120 s), iba pri dvoch procesoch na jednom účte (napr. druhý terminál MT5 toho istého loginu). Urobiť, keď taká konfigurácia vznikne. |
| C8 | OK | EA netting aj NT berú objem nad vlastným vstupom. Odhad cez priemernú cenu a najvzdialenejší stop netto pozície je približný, docs to tak opisujú. |
| C9 | OK | Postup v `docs/MT5.md` sedí: mimo seansy, kontrola migrácie v logu, DLL v8, preklad, agenti, demo. |
| C10 | OK s výhradou (nie) | `RiskClosing`/`RiskClosedQty` zruší zvyšok vstupu a ďalší čiastočný fill pošle von len prírastok. Výhrada: v managed režime NT druhý `ExitLong(extra, "tb_close", id)`, kým prvý ešte čaká, môže **upraviť** pracujúci exit s rovnakým menom na menšie množstvo, namiesto pridania nového. Kus pozície by potom ostal otvorený. Overiť na Sim101 (čiastočný fill + zatvorenie rizikom), alebo posielať vždy celé `t.OpenQty` s tým istým menom. Týka sa len ručnej chart stratégie, AddOn má `RequestClose`. |

### Zhrnutie
Opravy kola 2 sú správne a žiadna nová regresia v živom obchodovaní nevznikla. Zostávajú tri veci, nič z toho
neblokuje commit:
- C11: orezať toleranciu po fille v MT5.
- C6: overiť na deme `RealizedProfitLoss`.
- C10: overiť `ExitLong` pri čiastočnom fille na Sim101.

---

## Kolo 3 (30. 11. 2026): kontrola C11, C10, C2, C6

### Verdikt: **commitnúť ÁNO**. Pred ostrou prevádzkou platí to isté ako doteraz: preklad .mq5/NinjaScript a demo 7b–7d.

Spustené: `build --force` OK, `ruff` čisté, `test_mt5_static_host` + `test_account_guard_mono` +
`test_live_drivers_mt5` 40/40 prešlo, nič sa nepreskočilo. MQL5 a NinjaScript som čítal ručne, bez prekladu.

| C | stav | poznámka |
|---|---|---|
| C11 | OK | Orezanie `ClampTolerance` na 0..25 je v jadre (`AllowedVolume`), takže ho adaptér neobíde. Fasáda `RiskTolerance` existuje. EA (Report warn) a exekútor (Print POZOR) varujú pri štarte. NT chart má `[Range(0, 25)]`, AddOn varuje. Najvyššie riziko po fille je teda 1,875 %. Nič sa nevypína. |
| C10 | OK s výhradou (nie) | Posiela sa znova celé `OpenQty` pod `tb_close`. Výhrada: `OpenQty` po exit fille klesá (riadok 1483), `RiskClosedQty` nie. Keď sa prvé zatvorenie vyplní a až **potom** príde ďalší čiastočný fill vstupu (zrušenie zvyšku nestihlo), platí `OpenQty (1) <= RiskClosedQty (2)` a kontrakt ostane otvorený. Má SL a strážcu SL, je to len ručná chart stratégia a pretek je zriedkavý. Oprava: pri exit fille `tb_close` znížiť aj `RiskClosedQty`, alebo porovnávať s množstvom, ktoré ešte čaká na výstup. Rovnaká diera bola aj v kole 2. |
| C2 | OK | Vynechané sú len `DEAL_TYPE_BALANCE/CREDIT/BONUS` (platné enumy MQL5), takže samostatné komisie, poplatky a swap sa už rátajú do výsledku dňa. Výber stop nespustí, vklad ho neuvoľní. |
| C6 | OK (proces) | Krok 7d v `docs/DAILY_STOP.md` pokrýva overenie `RealizedProfitLoss` na deme. Výhrada z kola 2 ostáva, kým 7d nie je urobený. |

---

## Kolo 4 (30. 11. 2026): C10, RiskClosedQty pri exit fille

### Verdikt: **commitnúť ÁNO**. Pred ostrou prevádzkou ostáva preklad NinjaScript/.mq5 a demo 7b–7d.

Spustené: `build --force` OK, `test_ninjatrader_faults` 38/38 prešlo. `TradeBotStrategy.cs` som čítal ručne, bez prekladu.

- `TradeBotStrategy.cs:1486`: `RiskClosedQty = Math.Max(0, RiskClosedQty − quantity)` pri exit fille počas
  `RiskClosing`. Spolu s `OpenQty <= RiskClosedQty` (riadok 554) teraz pošle zvyšok von aj v poradí „výstup vyplnený,
  potom ďalší čiastočný fill vstupu“, kým `OpenQty` neklesne na 0. Typy sedia (`int`), syntax je v poriadku.
  **Výhrada z kola 3 je vyriešená.**
- Zdôvodnenie pri AddOne (`RequestClose`/`Closing`, `CloseTimeouts`, `_dying` + `AdoptLate`) sedí s kódom, zmena
  tam netreba.
- **C12 (nie, nie je to regresia B1):** keď výstup vyplní **celé** `OpenQty` (0), chart stratégia hneď odstráni
  `Tracked` (`_orders.Remove`, riadok 1488). Neskorý fill zvyšku vstupu, ktorého zrušenie nestihlo, potom TradeBot
  nesleduje. Pozíciu chráni len managed SL/TP NinjaTradera a strážca SL ju nevidí. Je to zriedkavé, lebo zrušenie
  zvyšku sa posiela hneď. Nápad na neskôr: pri `RiskClosing` odstrániť `Tracked` až po konečnom stave vstupného orderu
  (Filled/Cancelled), podobne ako `_dying` v AddOne.

---

## Kolo 5 (30. 11. 2026): C12, záznam obchodu do konca vstupného orderu

### Verdikt: **commitnúť ÁNO**. Pred ostrou prevádzkou ostáva preklad NinjaScript/.mq5 a demo 7b–7d.

Spustené: `build --force` OK, `test_ninjatrader_faults` 38/38 prešlo. `TradeBotStrategy.cs` som čítal ručne
(simulátor ho neprekladá).

**Logika je v poriadku:**
- Výstupná vetva `ExecutionUpdate` pri `RiskClosing && EntryWorking` záznam neodstráni (`AwaitEntryEnd`).
- `OrderUpdate` ho zabudne až pri Cancelled/Rejected, pri Filled nie.
- Tento záver stojí na poradí NinjaTradera „OnOrderUpdate(Filled) pred OnExecutionUpdate posledného fillu“. V managed
  režime to tak býva, ale dokumentácia NT poradie výslovne nezaručuje. Keby prišlo opačne, posledný fill pripočíta
  `OpenQty`, `PostFillRisk` ho pošle von a záznam zmaže výstupná vetva (vstup už nepracuje). Výsledok je rovnaký,
  takže na poradí nezáleží.
- Engine nevidí záznam s `OpenQty` 0 ako otvorený: `OpenOrderIds`, `HasOpenPosition` aj `pending` (riadky 1179,
  1347, 824) chcú `Filled && OpenQty > 0` alebo `!Filled`. `RiskSync` ho preskočí (Filled). `Flatten` ho nechá
  (zrušenie zvyšku už bolo poslané).
- Keď zrušenie zvyšku zlyhá a order ďalej pracuje, záznam ostáva navždy. Neskorý fill ale zavrie `PostFillRisk`,
  takže je to bezpečný smer.

**Priznaný zvyšok: opätovné použitie entry id (nie, nie je to regresia).**
- Čo sa stane: engine pošle nový vstup s rovnakým id, kým zvyšok starého ešte pracuje. Podmienka na riadku 1255
  (`Filled && OpenQty > 0`) neplatí, takže záznam sa nahradí novým. `previous` sa zruší len vo vetve `HasOpenPosition`
  a to nie je tento prípad (navyše `previous.Filled`).
- Managed NT potom vstup s rovnakým menom signálu upraví alebo pošle druhý. Neskorý fill starého zvyšku
  `ExecutionUpdate` priradí novému záznamu, lebo kontroluje len meno, nie `ReferenceEquals` ako `OrderUpdate`.
- Pozícia je sledovaná a má managed SL. Ak sa vyplní aj nový vstup, môže byť dvojnásobná, ale `PostFillRisk` ju
  skontroluje proti 1,5 % (+ tolerancia). Okno trvá len do potvrdenia zrušenia (zvyčajne < 1 s) a rovnaké správanie
  bolo aj pred kolom 5.
- Návrh na neskôr: v `Place` pri `previous.AwaitEntryEnd && EntryWorking(previous)` nový vstup odložiť (`Parked`),
  kým `OrderUpdate` záznam nezabudne. Alebo v `ExecutionUpdate` priraďovať fill podľa `ReferenceEquals(t.Entry, order)`.

Drobnosť (nie): pri `AwaitEntryEnd` sa preskočí započítanie `_dailyWins`. Pri `tb_close` sa výhra aj tak nepočíta,
týka sa to len zriedkavého TP počas risk close.

---

## Kolo 6 (30. 11. 2026, finálne): párovanie fillu, odmietnutie vstupu pri čakajúcom zázname, _dailyWins

### Verdikt: **commitnúť ÁNO**. Pred ostrou prevádzkou ostáva preklad NinjaScript/.mq5 a demo 7b–7d. Nová skutočná chyba nie je.

Spustené: `build --force` OK, `test_ninjatrader_faults` 38/38 prešlo. `TradeBotStrategy.cs` som čítal ručne.

- **Párovanie fillu (riadok 1504):**
  - Ak `t.Entry` je iný objekt, fill sa nepripíše a ide chyba do logu. Ak `Entry == null`, páruje sa podľa mena ako doteraz.
  - `out t` pri nenájdenom mene dá `null`, takže fill ide do výstupnej vetvy. Správne.
  - Zostáva bez zmeny voči HEAD: odložený vstup (`Parked`, `Entry = null`) neskorý fill starého zrušeného orderu
    s tým istým menom stále páruje podľa mena. Nie je to regresia.
- **Odmietnutie vstupu pri `AwaitEntryEnd` (riadok 1271):**
  - Zabráni prepisu záznamu. Je to bezpečný smer.
  - Dôsledok: ak engine vstup pošle len raz, tento obchod sa vynechá. Okno trvá do potvrdenia zrušenia, takže je to
    zriedkavé a prijateľné.
- **`_dailyWins`:**
  - Zisková TP počas risk close sa zaráta presne raz (`CountTpWin` pri `tb_close` aj pri zabudnutí v `OrderUpdate`).
  - Keď TP zavrie celú pozíciu, ide klasická vetva `move > 0` a `CountTpWin` sa nevolá, takže výhra sa nezaráta dvakrát.

Ochrana účtu (námietky 32 A1, A2, A4, A18, A19, A20, A24 a C1–C12) je pre commit uzavretá. Otvorené ostáva C7
(bezpečný smer, netreba teraz) a overenia na deme (7b, 7c, 7d, NT Sim101 pre chart stratégiu).
