# 35_B1 — Inžinier B: oprava námietok 32 A k ochrane účtu (U1)

*29. 11. 2026. Odpoveď na `32_A_it_db36a398b.md`, námietky A1, A2, A4, A18, A19, A20, A24. Nič nenasadené ani
necommitnuté, žiadne live ani hub úlohy, `nas-win11` nedotknutý.*

## Overenie (spoločné)

- `python -m tradebot.adapters.csharp.build --force` — OK (TradeBot.dll, TradeBot.Host.exe).
- `ruff check .` — čisté.
- pytest (pythonnet 3.2.1 je v `.venv`): `test_mt5_static_host` 22/22 (nový test A4+A2 cez fasádu),
  `test_account_guard_mono` 1/1 (nový, 34 kontrol), `test_live_deploy`, `test_live_drivers_mt5`, `test_live_routes`,
  `test_live_apply`, `test_hub_plugins`, `test_bridge`, `test_ninjatrader_faults` (AddOn preložený v simulátore porúch)
  a ostatné live/hub/bridge/mt5/ninja testy — 503 prešlo. Zlyhalo 6, všetky prostredie, nie táto zmena:
  `test_live_journal` ×5 (chýba Pillow), `test_ninjatrader_tools` ×1 (pywinauto na Macu).
- **Nepreložené na tomto stroji:** MQL5 (`TradeBotEA.mqh`, `TradeBotExecutor.mqh`) a NT chart stratégia
  `TradeBotStrategy.cs` — treba preložiť v MetaEditore / NinjaScript Editore. Akceptácia na deme (doplnené kroky 7b, 7c
  v `docs/DAILY_STOP.md`) robí používateľ.

## A1 — denný stop predvolene zapnutý všade

- **Hub** `tradebot/live/deploy.py`: `normalize_daily_stop` — None / "" / `{}` = predvolený −4 % / 00:00 Europe/Prague,
  vypína len `{"on": false}` (aj `False`) → uloží sa `{"on": false}`. Nový účet dostane stop vždy výslovne. Migrácia
  v `_migrate`: účtom s prázdnym `daily_stop` (spred V2) zapíše predvolený. Čítanie (`_stored_daily_stop`): prázdny
  alebo poškodený záznam = predvolený. `desired_for_agent` posiela stop vždy výslovne (aj `{"on": false}`).
  Riadok účtu (webapp) má účinný stop, `None` len pri výslovnom vypnutí.
- **Driver** `drivers/base.py` `Account.daily_stop`: chýbajúci záznam (starý hub) = predvolený, `{"on": false}` = None.
  `drivers/mt5.py`: EA `InpDailyStop=true` aj bez účtu; exekútor dostane inputy stopu vždy (`InpDailyStop=false` pri
  vypnutom). `drivers/ninjatrader.py`: `deploy.json` vždy `daily_stop` (vypnutý = `{"on": false}`).
- **Exekútor** `TradeBotExecutor.mqh`: `input bool InpDailyStop = true`.
- **NT AddOn** `TradeBotLiveInstance.cs`: chýbajúci `daily_stop` = predvolený stop, vypína len `"on": false`.
- Dôsledok: po aktualizácii sa inštancie účtov, ktoré stop nemali, raz reštartujú (zmena podpisu / grafov) — zámerne.
- Testy: `test_denny_stop_uctu_v_hube`, `test_ucet_spred_v2_bez_denneho_stopu_dostane_predvoleny` (migrácia na súbore),
  `test_denny_stop_mt5_uctu_dostane_aj_exekutor`, `test_denny_stop_uctu_ide_do_inputov…`, NT `deploy.json`, routes.
- Webapp (`static/js/live.js`) nemenený — nie je môj: prázdny formulár nového účtu teraz znamená predvolený stop
  (predtým vypnutý), vymazanie polí pri úprave pošle `{on:false}`. Popis poľa vo webapp treba zosúladiť (vlastník webapp).

## A2 — riziko 1,5 % s čakajúcimi vstupmi a kontrola po fille

- **Jadro** `AccountGuard.cs`: rezervácie rizika čakajúcich vstupov za účet (`Reserve` / `Release` / `PendingRisk`,
  spoločné v procese + súbor `risk_<účet>.json` v adresári stavu, neobnovená po 120 s neplatí, bez SL = neznáme) a
  `AllowedVolume` (koľko pozície smie po fille ostať, krok a minimum lotu). Fasáda verzia 8: `RiskReserve`,
  `RiskRelease`, `RiskPending`, `RiskAllowedVolume`.
- **MT5 EA**: `RiskVerdict` = pozície + rezervácie ostatných + nový; rezervácia po odoslaní, `RiskSync` každú sekundu,
  `PostFillRisk` po fille — hedging zmenší (`PositionClosePartial`), netting zavrie; `account_guard risk`.
- **Exekútor**: to isté (rezervácia po položení, `RiskSync`, `PostFillRisk` → zavrie, `guard risk` mastrovi; po
  reštarte prevzaté pozície nie).
- **NT AddOn aj chart stratégia**: rezervácie, `RiskSync`, `PostFillRisk` → zavrie (`tb_close`), `account_guard risk`.
- Obmedzenia (v `docs/DAILY_STOP.md`): ručné čakajúce príkazy mimo TradeBotu sa nerátajú; v nettingu sa pozícia
  vlastného symbolu po fille ráta celá ako „táto“; súčasné filly dvoch inštancií môžu zavrieť obe (bezpečný smer).
- Testy: Mono test (dva limity, druhý odmietnutý; oba vyplnené naraz → zmenšiť 2→1 lot / zavrieť; rezervácia zo súboru,
  vypršanie, bez SL) a `test_denny_stop_neskory_start_so_stratou_a_riziko_cakajucich` cez fasádu.

## A4 — základ dňa k 00:00 Praha z histórie dealov

- **Jadro** `DailyStop.cs`: `DailyStopRule.DayStartMs` (UTC začiatok dňa aj cez DST), `Check(…, dayStartBalance)`:
  pozorovanie do `LateMs` = 5 min → max(balance, equity, dayStartBalance) „reset“; neskôr so zostatkom → ten „history“;
  neskôr bez neho → prvé pozorovanie „late“ + varovanie v texte. `BaseSource` sa ukladá do súboru stavu. Fasáda:
  `DailyStopCheckDay`, `DailyStopDayStartMs`, `DailyStopBaseSource`.
- **MT5 EA aj exekútor**: `DayStartBalance` = balance − Σ(profit + komisia + swap + fee) dealov od začiatku dňa
  (`HistorySelect` len kým dnešný základ nie je, nie na každom tiku); `account_guard base_late` / `base_history`.
- **NT**: história dealov k začiatku dňa nie je → pri neskorom štarte `base_late` (Note + `account_guard`); zdokumentované.
- Sonda A: realizované −3 % pred štartom, equity 93 500 / 100 000 → teraz **zastaví** (Mono test aj pythonnet test).

## A18 — watchdog: inštancia, ktorá sa nikdy neohlásila

- `tester/hub/plugins/watchdog/plugin.py`: `last == 0` → ticho od `updated`/`created` nasadenia, najskôr od štartu
  hubu; správa „sa od nasadenia (N min) ani raz neohlásila“, návrat „znova sa hlási“. Offline stroj ďalej hlási alarm
  stroja (zdokumentované). Test `test_strazca_hlasi_instanciu_ktora_sa_nikdy_neohlasila`.

## A19 — exekútor: zámok duplicity a account_guard

- `RouteSpec` (`Bridge.cs`) nesie `strategy` a `profile` (NT AddOn ich vyplní, `BridgeRoutes` ich dá exekútoru).
- Exekútor: `DupHold` pri každom čítaní route (zámok v jadre, vlastník účet + route, skupina z `InpAccountGroups`,
  ktorý mu dá hub) → duplicitná route má stav `duplicate`, NT jej vstupy zahodí (existujúca cesta `state != ok`);
  uvoľnenie pri zmiznutí route a `OnDeinit`.
- `Guard()` → udalosť `guard` mastrovi (daily_stop, blocked, risk, no_sl, duplicate, base_late); NT AddOn ju zapíše
  ako `account_guard` svojej inštancie (`MT5: …`).

## A20 — zámok bez preteku, duplicita medzi strojmi

- `DupLock.Claim`: atomické `FileMode.CreateNew`; starý zámok sa zmaže a znova vytvorí atomicky; čítaný rozpísaný
  zámok mladší ako 120 s blokuje. `Refresh` neprepíše cudzí živý zámok (vráti false, EA to hlási ako `duplicate`).
  MT5 EA prešlo z vlastného MQL súboru na zámok v jadre (`DupClaim`/`DupRefresh`/`DupRelease`).
- **Hub naprieč strojmi**: pole účtu `sum_group` (API `AccountRequest.sum_group`), `create_deployment` a
  `update_deployment` (zapnutie, zmena profilu) odmietnu tú istú stratégiu s tým istým profilom na inom účte so
  zhodnou skupinou alebo tým istým loginom+serverom (`Conflict`). Platformám ide `account_groups` (EA
  `InpAccountGroups`, exekútor, AddOn). Ručne pripnuté EA na dvoch strojoch mimo hubu globálne nezachytí nič —
  zdokumentované.
- Testy: Mono test (8 súčasných štartov → 1 víťaz, obnova cudzieho, prevzatie starého),
  `test_duplicita_v_skupine_uctov_hub_odmietne_pri_nasadeni`, pôvodný `test_zamok_duplicity_skupiny_uctov`.

## A24 — C# testy ochrany účtu ticho nepreskočia

- Nový `tester/tests/test_account_guard_mono.py`: C# program nad `TradeBot.dll` preložený tým istým kompilátorom ako
  jadro a spustený cez Mono — **bez pythonnet**. Skip len bez kompilátora/Mono s dôvodom; s `CI` v prostredí fail.
- `test_mt5_static_host.py`: bez pythonnet skip s dôvodom a odkazom na Mono test, v `CI` fail. Verzia fasády 8.
- Nešlo: lint workflow `.github/workflows/lint.yml` testy nespúšťa (nie je môj súbor) — pridať pytest tých dvoch
  súborov do CI je na vlastníkovi workflow.

## Súbory

`tradebot/core/ports/csharp/TradeBot.Core/{DailyStop,AccountGuard,StaticHost,Bridge}.cs`,
`tradebot/adapters/mt5/{TradeBotEA,TradeBotExecutor}.mqh`, `tradebot/adapters/ninjatrader/{TradeBotLiveInstance,TradeBotStrategy}.cs`,
`tradebot/live/deploy.py`, `tradebot/live/drivers/{base,mt5,ninjatrader}.py`, `tester/hub/live.py` (AccountRequest),
`tester/hub/plugins/watchdog/plugin.py`; testy `tester/tests/{test_account_guard_mono (nový),test_mt5_static_host,
test_live_deploy,test_live_drivers_mt5,test_live_routes,test_hub_plugins}.py`; docs `docs/DAILY_STOP.md`, `docs/MT5.md`,
`docs/NINJATRADER.md`, `docs/HUB.md`, `docs/LIVE.md`, `README.md` (riadok fasády).

---

## Kolo 2 — zvyšky z `39_C1_ochrana_uctu.md` (30. 11. 2026)

Overenie: `build --force` OK, `ruff` čisté, pytest live/hub/bridge/mt5/ninja/account/static 478 prešlo (bez
`test_live_journal` — Pillow a `test_ninjatrader_tools` — pywinauto, prostredie); `test_account_guard_mono` +
`test_mt5_static_host` + `test_ninjatrader_faults` 61/61. MQL5 a `TradeBotStrategy.cs` stále nepreložené na Macu.

| C | čo / kde | overenie |
|---|---|---|
| C1 | `deploy.py` `_migrate_daily_stop`: prázdny `daily_stop` → posledný záznam auditu účtu s kľúčom `daily_stop`; `null`/`false` = výslovne vypnutý pred V2 → `{"on": false}`, inak predvolený −4 % / 00:00 Praha. Každý zápis ide do logu hubu (`deploy: migrácia denného stopu účtu …`) a do auditu (`by` = migrácia). | `test_ucet_spred_v2_bez_denneho_stopu_dostane_predvoleny` (nenastavený aj vypnutý cez audit, záznamy auditu) |
| C2 | `DayStartBalance` v EA aj exekútore sčíta len `DEAL_TYPE_BUY/SELL` (profit, komisia, swap, fee); vklady / výbery / credit ostávajú v základe. | ručne (MQL bez prekladu); docs |
| C3 | Tolerancia po fille `AccountGuard.DefaultPostFillTolerancePct = 10` % limitu (1,5 % → zásah až nad 1,65 %); zmenšuje sa na presný limit. Dôvod: sklz stop/market vstupu 1–2 ticky pri SL 20 tickov = +5–10 %, pokles equity medzi odoslaním a fillom; dvojitý fill je ≥ +33 %. Konfigurovateľné: `InpPostFillTolPct` (EA, exekútor), NT chart **Tolerancia po fille**, AddOn `post_fill_tolerance_pct`. Fasáda `RiskAllowedVolume(…, tolerancePct, …)` (< 0 = predvolená). | Mono test „sklz 1 tick pri riziku 1,49 % nezatvorí“, „bez tolerancie by zmenšil“, 1,68 % zmenší; pythonnet test fasády |
| C4 | Exekútor `PostFillRisk`: vlastná pozícia sa vynechá podľa ticketu aj `POSITION_IDENTIFIER`; v nettingu celá pozícia symbolu. Zároveň prešiel na `RiskAllowedVolume` s toleranciou. (Exekútor route v nettingu aj tak odmieta.) | ručne |
| C5 | `DupLock.Claim`: rozpísaný / prázdny zámok → `WritingRetries` 3× po `WritingWaitMs` 50 ms, potom až pôvodné rozhodnutie. | Mono test: prázdny zámok dopísaný po 60 ms → druhý štart vidí vlastníka |
| C6 | NT (AddOn aj chart) `NtDayStartBalance`: pre deň CME (`America/New_York 18:00`, `America/Chicago 17:00`) zostatok k začiatku dňa = `CashValue − RealizedProfitLoss` (NT nuluje denný realizovaný P&L na konci dňa CME), nevierohodná hodnota (realizovaný P&L nad ½ zostatku) sa zahodí. Pre 00:00 Praha by bol iný deň → ostáva `base_late`. Riziko: ak broker v `RealizedProfitLoss` nemá komisie, základ je nižší o komisie dňa (stop o to voľnejší) — zapísané v docs. | AddOn preložený v simulátore porúch (stub `AccountItem.RealizedProfitLoss`); chart ručne |
| C8 | EA netting a NT (AddOn aj chart): iné inštancie na tom istom symbole = objem pozície nad vlastným vstupom s najvzdialenejším stopom; docs opisujú presne toto. | ručne |
| C9 | `docs/MT5.md` „Aktualizácia na ochranu účtu SMERNICE V2 (fasáda 8)“: mimo seansy, hub → kontrola migrácie v logu → DLL v8 + preklad všetkých `.mq5` a NinjaScript → agenti → kontrola Experts logu → demo 7b/7c; odkaz z `docs/LIVE.md`. | — |
| C10 | `TradeBotStrategy.cs` `PostFillRisk`: `RiskClosing` + `RiskClosedQty` — prvé zatvorenie zruší zvyšok vstupu, ďalší čiastočný fill pošle von len prírastok. | ručne (NinjaScript bez prekladu) |

C7 (rezervácie uvoľnené iným procesom ostanú v pamäti do 120 s) nebolo v zadaní kola; smer je bezpečný (falošné
odmietnutia len pri dvoch procesoch na jednom účte), ostáva otvorené.

## Kolo 3 — drobné zvyšky z 39_C1 (Kolo 2) (30. 11. 2026)

Overenie: `build --force` OK, `ruff` čisté, pytest live/hub/bridge/mt5/ninja/account/static 478 prešlo (bez
prostredím padajúcich `test_live_journal`, `test_ninjatrader_tools`). MQL5 a `TradeBotStrategy.cs` nepreložené (Mac).

| C | čo / kde | overenie |
|---|---|---|
| C11 | Jadro `AccountGuard.MaxPostFillTolerancePct = 25`, `ClampTolerance` (0..25, NaN = 10) v `AllowedVolume`; fasáda `RiskTolerance(tol)` (< 0 = 10). EA (`OnInit`, `Report warn`) a exekútor (`OnInit`, Print POZOR) varujú, keď sa `InpPostFillTolPct` oreže; NT chart `[Range(0, 25)]` + varovanie v logu, AddOn `post_fill_tolerance_pct` varovanie pri štarte inštancie. | Mono test (50 → 25, 2,0 % sa zmenší, `RiskTolerance`), pythonnet test fasády |
| C10 | `TradeBotStrategy.cs`: ďalší čiastočný fill po risk close pošle znova **celé aktuálne `OpenQty`** pod `tb_close` (nie prírastok), aby managed režim pracujúci exit nahradil, nie zmenšil. | ručne |
| C2 | `DayStartBalance` (EA, exekútor): do výsledku dňa idú všetky dealy okrem `DEAL_TYPE_BALANCE` / `CREDIT` / `BONUS` — teda aj samostatné komisie, poplatky (`CHARGE`), swap / úrok, dane. | ručne; docs |
| C6 | `docs/DAILY_STOP.md` krok 7d: overenie `RealizedProfitLoss` na deme Apex / Tradovate (nulovanie o 18:00 NY, komisie, neskorý štart so stratou → `history`, nie `base_late`). | — |

## Kolo 4 — C10 výhrada z 39_C1 (Kolo 3) (30. 11. 2026)

- `TradeBotStrategy.cs` (`ExecutionUpdate`, výstupná vetva): pri fille výstupu sa pri `RiskClosing` zníži aj
  `RiskClosedQty` o vyplnené množstvo — `RiskClosedQty` je teda „na ceste von“. Keď sa prvé zatvorenie vyplní a potom
  príde ďalší čiastočný fill vstupu, `OpenQty > RiskClosedQty` a celé aktuálne `OpenQty` odíde znova pod `tb_close`;
  kontrakt neostane otvorený.
- AddOn `TradeBotLiveInstance.cs` overený, zmena netreba: risk close ide cez `RequestClose` (`Closing`), ďalší fill
  vstupu počas zatvárania pripočíta `OpenQty` a po vyplnenom trhovom výstupe vetva `t.OpenQty > 0` nastaví
  `CloseSent = false` → `CloseTimeouts` pošle zvyšok; ak sa výstup vyplní celý skôr, `Drop` presunie ešte živý vstup
  do `_dying` (`RetireOrder`) a neskorý fill prevezme `AdoptLate` a zavrie (`tb_close`). `PostFillRisk` pri
  `Closing != null` nič neposiela.
- Overenie: `build --force` OK, `ruff` čisté, `test_ninjatrader_faults` prešiel (AddOn preložený v simulátore).
  `TradeBotStrategy.cs` sa na Macu nepreloží — preklad v NinjaScript Editore.

## Kolo 5 — C12 z 39_C1 (Kolo 4) (30. 11. 2026)

- `TradeBotStrategy.cs`, výstupná vetva `ExecutionUpdate`: pri risk close sa záznam obchodu **neodstráni**, kým
  vstupný order ešte pracuje (`EntryWorking`: nie Filled / Cancelled / Rejected) — `AwaitEntryEnd = true`, záznam
  ostáva v `_orders` s `OpenQty` 0. Neskorý fill zvyšku vstupu sa tak pripočíta k sledovanému obchodu, `PostFillRisk`
  (vetva `RiskClosing`) ho pošle von pod `tb_close` a strážca SL ho vidí. Po vzore `_dying` v AddOne.
- `OrderUpdate`: záznam s `AwaitEntryEnd` a `OpenQty` 0 sa zabudne až po **Cancelled / Rejected** vstupu (aj
  `ReleaseParked`). Pri **Filled** nie — NinjaTrader posiela `OnOrderUpdate(Filled)` pred `OnExecutionUpdate`
  posledného fillu; ten zvyšok pripočíta, výstup ho zavrie a záznam zmaže výstupná vetva (vstup už nepracuje).
- Engine záznam s `OpenQty` 0 medzi otvorené ordery nedáva (`OpenOrderIds` len `Filled && OpenQty > 0`).
- Overenie: `build --force` OK, `ruff` čisté, `test_ninjatrader_faults` prešiel. `TradeBotStrategy.cs` sa na Macu
  nepreloží (simulátor porúch prekladá len AddOn) — preklad v NinjaScript Editore.

## Kolo 6 — posledné drobnosti z 39_C1 (Kolo 5) (30. 11. 2026)

- `TradeBotStrategy.cs` `ExecutionUpdate`: fill vstupu sa páruje podľa objektu orderu — záznam s iným `Entry`
  (`!ReferenceEquals(t.Entry, order)`, napr. starý order s tým istým menom zrušený pri odložení) fill nedostane; ide
  chyba do logu („fill orderu …, ktorý záznam vstupu nevlastní – skontroluj pozíciu účtu“). `Entry == null` (fill
  skôr, než `Enter…` vrátil order) sa páruje podľa mena ako doteraz.
- Nový vstup s id, ktorého záznam čaká na zrušenie zvyšku po risk close (`AwaitEntryEnd`), sa **odmietne** (warn
  v logu) — inak by prepísal záznam a neskorý fill starého orderu by ostal nesledovaný.
- `_dailyWins`: TP so ziskom vyplnený počas risk close si obchod zapamätá (`TpWinDay`) a výhra dňa sa zaráta raz pri
  skončení obchodu (`CountTpWin` vo výstupnej vetve pri `tb_close` aj pri zabudnutí záznamu v `OrderUpdate`).
- Overenie: `build --force` OK, `ruff` čisté, `test_ninjatrader_faults` prešiel. `TradeBotStrategy.cs` sa na Macu
  nepreloží — preklad v NinjaScript Editore.
