# Ochrana účtu: denný stop, súčasné riziko, SL u brokera, duplicita

*SMERNICA V2 krok 12, zadanie U1 (28. 11. 2026). Všetko beží lokálne v EA a v NinjaTraderi, bez hubu a bez
Mac mini. Od hubu závisí len alarm.*

Poistka nad všetkými stratégiami na jednom účte:

1. **Denný stop −4 %.** Keď equity účtu klesne o `pct` % pod základ dňa, platí:
   - zavrú sa **všetky pozície účtu** (všetky inštancie, všetky symboly, aj ručné);
   - zrušia sa všetky čakajúce príkazy;
   - do začiatku nového dňa sa nepošle žiadny vstup.

   Základ dňa je **max(balance, equity) v okamihu resetu**. Reset je predvolene **00:00 Europe/Prague** (FTMO); pásmo
   aj čas sa dajú zmeniť, napríklad CME/Apex `America/New_York` `18:00`. Stop je **predvolene zapnutý všade** (EA,
   exekútor, NT chart stratégia aj AddOn, účet v hube bez nastavenia); vypína ho len výslovné `{"on": false}` /
   `InpDailyStop=false` a vtedy ide varovanie `account_guard off`.

   Základ sa určí raz za deň a potom platí zo súboru stavu (prežije reštart):
   - pozorovanie do **5 min** od resetu → max(balance, equity, zostatok k začiatku dňa) — `reset`;
   - neskoršie prvé pozorovanie (EA / terminál o polnoci nebežal, prvé nasadenie, reštart VPS, stratený súbor
     stavu) → **zostatok k začiatku dňa z histórie dealov**: MT5 balance − zisk, komisie, swap a poplatky
     dealov dňa od začiatku dňa — obchody aj samostatné komisie, poplatky, swap / úrok a dane (`DEAL_TYPE_COMMISSION*`,
     `CHARGE`, `INTEREST` …) — `history`. Vklady, výbery, credit a bonus (`DEAL_TYPE_BALANCE` / `CREDIT` / `BONUS`)
     v základe ostávajú (výber nie je strata, vklad nepovolí väčšiu). Strata pred štartom EA sa tak do dňa zaráta;
   - NinjaTrader nemá históriu dealov, ale má denný realizovaný P&L účtu (`AccountItem.RealizedProfitLoss`), ktorý
     broker / NinjaTrader nuluje na konci dňa CME (17:00 Chicago = 18:00 New York). Pre pravidlo `America/New_York
     18:00` (alebo `America/Chicago 17:00`) je zostatkom k začiatku dňa `CashValue − RealizedProfitLoss` (`history`;
     nevierohodná hodnota — realizovaný P&L nad polovicu zostatku — sa nepoužije). Pre 00:00 Praha by bol iný deň;
   - neskoré pozorovanie bez histórie → prvé pozorovanie a varovanie `account_guard base_late` — `late` (NT s 00:00
     Praha; inštancia, ktorá beží cez polnoc, má základ správne).
   Pozícia otvorená cez reset so ziskom: pri `history` je základom zostatok, nie vyššia equity v okamihu resetu.
2. **Súčasné riziko ≤ 1,5 % equity.** Pred vstupom sa sčíta riziko do SL všetkých otvorených pozícií účtu,
   **čakajúcich vstupov všetkých inštancií TradeBotu na účte** a nového obchodu (|vstup − SL| × objem × hodnota bodu).
   Ak súčet presiahne limit, vstup sa neodošle a zapíše sa do logu. Pozícia alebo čakajúci vstup bez SL má riziko
   neznáme, preto sa vtedy nový vstup tiež neodošle.
   - Čakajúci vstup (limit, stop, market bez dealu) si inštancia pred odoslaním **rezervuje** v jadre
     (`AccountGuard.Reserve`), obnovuje každú sekundu a po fille / zrušení uvoľní. Rezervácie sú za účet spoločné
     v procese platformy a v súbore `risk_<účet>.json` v adresári stavu (iný terminál); neobnovená (pád) po 120 s
     neplatí. Ručné čakajúce príkazy mimo TradeBotu sa nerátajú.
   - **Po fille sa kontroluje znova** (dva limity viacerých inštancií sa môžu vyplniť naraz): ostatné pozície účtu so
     SL + táto. Nad limit **s toleranciou** EA v hedgingu pozíciu **zmenší** na presný limit (krok a minimum lotu),
     v nettingu, v exekútore a v NinjaTraderi ju **zavrie**; ide `account_guard risk`. Pozícia bez SL sa tu neráta
     (tú zavrie bod 3).
   - Tolerancia je **10 % limitu**, najviac 25 % (vyššie nastavenie jadro oreže a platforma pri štarte varuje)
     (pri 1,5 % zasiahne až nad 1,65 % equity; MT5 `InpPostFillTolPct`, NT chart
     **Tolerancia po fille**, AddOn `"post_fill_tolerance_pct"`). Pred odoslaním platí presný limit; po fille riziko
     narastie aj bez chyby — sklz stop / market vstupu (1–2 ticky pri SL 20 tickov = +5–10 %) a pokles equity
     z otvorenej straty iných pozícií. Skutočný dvojitý fill (dva vstupy po ~1 %) je +33 % a viac.
   - Spoločná pozícia symbolu (MT5 netting, NT pozícia inštrumentu): „táto“ = objem vlastného vstupu, iné inštancie
     na tom istom symbole = zvyšok pozície (objem nad vlastným) s najvzdialenejším stopom; exekútor (len hedging)
     vynechá vlastnú pozíciu podľa ticketu aj `POSITION_IDENTIFIER`.
   - NT chart stratégia pri čiastočných filloch: prvé zatvorenie zruší zvyšok vstupu; ďalší čiastočný fill pošle znova
     celé aktuálne `OpenQty` pod menom `tb_close` (managed režim pracujúci exit nahradí, prírastok by ho zmenšil).
3. **SL vždy u brokera.** Príkaz ide so SL a TP (MT5 hedging na pozícii, netting a NT ako stop order). Pozícia, ktorá
   je bez SL u brokera dlhšie ako **5 s**, sa zavrie trhom a zapíše sa chyba.
4. **Duplicita.** Ten istý kľúč stratégie s tým istým profilom na dvoch účtoch, ktoré sa sčítavajú, sa pri štarte
   odmietne. Sčítavajú sa:
   - účty s rovnakým loginom v inom termináli;
   - účty zo skupiny v nastavení (hub: pole účtu `sum_group`, platformám ide ako `InpAccountGroups` / `account_groups`).

   Kontroluje sa na dvoch miestach: **hub pri nasadení** (zmena profilu, zapnutie) naprieč všetkými strojmi —
   `Conflict` „… sa sčítava (skupina … / ten istý login)“ — a **platforma pri štarte** zámkom v jadre (`DupLock`,
   aj pre ručne pripnuté EA). Exekútor drží zámok pre každú route s kľúčom a profilom mastera (`route.json`
   `strategy`, `profile`); duplicitnú route hlási stavom `duplicate` a jej vstupy odmieta.
5. **Log a telemetria.** Spustenie stopu, zablokovaný vstup, odmietnutie pre riziko, zavretá pozícia bez SL,
   odmietnutý štart a vypnutý stop idú do logu platformy aj do telemetrie ako udalosť `account_guard`
   (`what` = `daily_stop` / `blocked` / `risk` / `no_sl` / `duplicate` / `off` / `base_late` / `base_history`).
   Telemetria ide do hubu, zrkadla webapp a Telegramu ([LIVE.md](LIVE.md)). Exekútor MT5 vlastný spool nemá: posiela
   udalosť `guard` mastrovi route a NinjaTrader ju zapíše ako `account_guard` svojej inštancie (`MT5: …`).
6. **Alarm (hub).** Plugin `watchdog` pošle do Telegramu správu, keď inštancia aktívneho nasadenia počas seansy
   (Ne 23:00 – Pi 21:00 UTC) neposlala heartbeat ani udalosť dlhšie ako 30 min, aj keď sa od nasadenia (zapnutia)
   **ani raz neohlásila** (EA odmietnuté pri štarte duplicitou alebo zlým nastavením) — ticho od poslednej zmeny
   nasadenia, najskôr od štartu hubu. Pošle aj správu, keď sa vráti. Pri offline stroji hlási alarm stroja.

Celkový stop sa nerobí (rozhodnutie používateľa). Backtest (Freqtrade, emulátor, Python predloha) ochranu účtu
nepočíta. Kontrola rizika je len naživo; Strategy Tester MT5 a Strategy Analyzer NT ostávajú ako Tester.

## Ako to funguje

| čo | ako |
|---|---|
| knižnica | C# jadro: `TradeBot.Core.DailyStop` + `DailyStopRule` ([DailyStop.cs](../tradebot/core/ports/csharp/TradeBot.Core/DailyStop.cs)), `AccountGuard` a `DupLock` ([AccountGuard.cs](../tradebot/core/ports/csharp/TradeBot.Core/AccountGuard.cs)); pre MQL5 fasáda `StaticHost` verzia 8 (`DailyStopCheckDay`, `DailyStopDayStartMs`, `DailyStopBaseSource`, `DailyStopSweepDue`, `PositionRisk`, `OpenRiskVerdict`, `RiskReserve` / `RiskRelease` / `RiskPending` / `RiskAllowedVolume`, `StopOverdue`, `DupClaim` / `DupRefresh` / `DupRelease`, `AccountGroupOf`, `SpoolGuard`) |
| vstup | MT5 `ACCOUNT_EQUITY` a `ACCOUNT_BALANCE` (každý tik a `OnTimer` 2 s), NT `AccountItem.NetLiquidation` a `CashValue` (slučka AddOnu, chart stratégia každé 2 s) |
| zastavenie | equity ≤ základ × (1 − pct/100); platí do resetu, aj keď sa equity vráti |
| po zastavení | inštancia zavrie a zruší všetko svoje (`tb_daily_stop`). Po 10 s a najviac raz za 5 s v procese platformy jedna inštancia zavrie aj **zvyšok účtu**: MT5 cudzie pozície a príkazy, NT `Account.Flatten` všetkých inštrumentov. Oneskorenie bráni tomu, aby dve zatvorenia tej istej pozície v nettingu poziciu otočili. |
| nový deň | `time` v pásme `zone` |
| vypnutie | len výslovne: MT5 `InpDailyStop=false` alebo `InpDailyStopPct=0`, NT vlastnosť **Denný stop** vypnutá, hub `{"on": false}` pri účte (AddOn `deploy.json` `"daily_stop": {"on": false}`). Chýbajúci záznam = predvolený stop. Pri štarte sa vypíše varovanie a do telemetrie ide `account_guard off`. |

Stav stopu je pre účet **spoločný**. V procese platformy (všetky EA v jednom termináli, všetky inštancie
v NinjaTraderi) je jeden objekt na účet. Reštart a iný proces na tom istom účte pokrýva súbor
`dailystop_<účet>_<pásmo>_<HHmm>.json` v adresári stavu:

- MT5: `Common\Files\TradeBot\state`;
- NT: `Documents\NinjaTrader 8\TradeBot\state`.

Zastavenie jednou inštanciou platí pre všetky. Pri rôznych percentách rozhoduje najprísnejšie. V Strategy Testeri
MT5 je stav len v pamäti.

Zámok duplicity je súbor `dup_<skupina>_<kľúč>_<profil>.txt` v adresári stavu (MT5 `Common\Files\TradeBot\state`,
NT `Documents\NinjaTrader 8\TradeBot\state`), ktorý drží jadro (`DupLock`) pre EA, exekútor aj NinjaTrader.

Súbor nesie vlastníka (účet + terminál / inštalácia, v exekútore účet + route) a čas. Vzniká **atomicky**
(`FileMode.CreateNew`): zo súčasných štartov vyhrá jeden; rozpísaný (prázdny) zámok iného štartu sa skúsi znova
3× po 50 ms, kým sa nedopíše. Obnovuje sa každých 30 s (obnova cudzí živý zámok
neprepíše) a po 120 s bez obnovy (pád bez uvoľnenia) sa zmaže a znova vytvorí atomicky. Ten istý účet v tom istom
termináli (iný slot, reštart) duplicitou nie je. Lokálny zámok vidí len jeden stroj — **medzi strojmi kontroluje
duplicitu hub pri nasadení** (bod 4); ručne spustené EA na dvoch strojoch mimo hubu nič nezastaví.

Zlé nastavenie (percento mimo 0–100, neznáme pásmo, čas nie HH:MM) **nespustí** EA
(`INIT_PARAMETERS_INCORRECT`) ani inštanciu NinjaTradera.

## Kde sa zapína

| platforma | nastavenie |
|---|---|
| hub / webapp (karta Live → Účty) | pole **Denný stop účtu (%)**, pásmo a začiatok dňa (predvolene 00:00 Europe/Prague); API `daily_stop: {"pct": 4, "zone": "Europe/Prague", "time": "00:00"}`, vypnúť len `{"on": false}` (null / `{}` = predvolený). Účet bez nastavenia (aj účty spred SMERNICE V2 — migrácia pri štarte hubu im ho zapíše) má predvolený −4 % / 00:00 Praha. Hub hodnoty overí hneď a strojom ich posiela vždy výslovne. Driver ich dá do inputov EA, exekútora a do `deploy.json`. Zmena reštartuje inštancie účtu (aj prvý štart po aktualizácii, keď účet stop predtým nemal). Pole `sum_group` = skupina účtov, ktoré sa sčítavajú. |
| MT5 EA | inputy `InpDailyStop` (predvolene zapnutý), `InpDailyStopPct` 4,0, `InpDailyStopZone` Europe/Prague, `InpDailyStopTime` 00:00, `InpMaxOpenRiskPct` 1,5, `InpPostFillTolPct` 10, `InpAccountGroups` (napr. `111,222;333,444`, hub ho vyplní zo `sum_group`). |
| MT5 exekútor (smerovanie NT → MT5) | tie isté inputy `InpDailyStop*`, `InpMaxOpenRiskPct` a `InpAccountGroups`; `InpDailyStop` je **predvolene zapnutý** ako v EA (pri smerovaní drží ochranu MT5 účtu len exekútor). Vstup nad rizikom odmietne s dôvodom `risk`, zastavený účet s dôvodom `daily_stop`, oboje aj ako `guard` mastrovi. |
| NT chart stratégia | skupina **Denný stop**: zapnutý, %, pásmo, začiatok dňa, **Max. súčasné riziko (%)** 1,5 a **Skupiny účtov** (len naživo) |
| NT AddOn | `deploy.json`, riadok inštancie: `"daily_stop": {…}` (píše hub vždy; chýbajúci = predvolený −4 % / 00:00 Praha, vypnutý `{"on": false}`), voliteľne `"max_open_risk_pct"` a `"account_groups"` (hub zo `sum_group`) |

## Obmedzenia a akceptácia

- **Smerovanie NT → MT5** ([ROUTING.md](ROUTING.md)): AddOn denný stop ani riziko NT účtu pri `route` nepoužije.
  Účet s peniazmi je v MT5 a ochranu drží exekútor.
- Stop sa kontroluje na tiku alebo časovači (MT5 tik / 2 s, NT 2 s). Pri rýchlom pohybe môže strata prekročiť
  hranicu o sklz zatváracích príkazov. Na pevný limit prop firmy nastav rezervu.
- **Akceptácia na deme (nie Server3) robí používateľ.** Na malom účte alebo so zníženým prahom (napr. 0,2 %) treba
  overiť štyri veci:
  - pozície sa zavrú;
  - nové vstupy sa odmietnu;
  - po reštarte EA ostane blokovanie;
  - po resete sa obchodovanie obnoví.

Testy:
- `tester/tests/test_account_guard_mono.py`: jadro **bez pythonnet** (malý C# program cez csc / Mono) — začiatok dňa cez letný čas, neskorý štart so stratou (zostatok k začiatku dňa), rezervácie čakajúcich vstupov a dva limity vyplnené naraz, atomický zámok pri 8 súčasných štartoch, fasáda verzie 8. V CI (`CI` v prostredí) sa nesmie preskočiť;
- `tester/tests/test_mt5_static_host.py` (pythonnet): jadro cez fasádu — základ max(balance, equity), reset cez letný čas, neskorý štart, zametanie, riziko aj čakajúce, SL do 5 s, zámok duplicity, riadky `account_guard` / `reject`. Bez pythonnet skip s dôvodom, v CI chyba;
- `test_live_drivers_mt5.py`: inputy EA, `deploy.json`;
- `test_live_deploy.py`: hub (predvolený stop, migrácia účtov spred V2, duplicita v skupine účtov);
- `test_hub_plugins.py`: alarm (aj inštancia, ktorá sa nikdy neohlásila);
- `test_ninjatrader_faults.py`: AddOn v simulátore porúch.

Preklad: MetaEditor (`IBSNet.mq5`, `TradeBotExecutor.mq5`) a NT adaptéry proti DLL NinjaTradera 8. Na Macu sa
MQL5 ani `TradeBotStrategy.cs` nepreložia (AddOn `TradeBotLiveInstance.cs` áno — v simulátore porúch); po zmene ich
treba preložiť v MetaEditore / NinjaScript Editore.

## Akceptácia na deme — postup (robí používateľ)

Na demo účte (nie Server3, nie `nas-win11`), napríklad FTMO-Demo. Cez víkend obchoduje len krypto (BTCUSD).

1. `python -m tradebot.adapters.mt5 install` — nová `TradeBot.dll` (fasáda 8), EA a exekútor do terminálu.
2. Na graf BTCUSD M3 daj EA stratégie (napr. `IBSNet`) a v inputoch nastav:
   - `InpDailyStop=true`, `InpDailyStopPct=0.05` (malý prah, aby ho spustil už spread a pohyb);
   - `InpDailyStopZone=Europe/Prague`, `InpDailyStopTime` = o ~15 min viac než teraz (test resetu);
   - `InpMaxOpenRiskPct=1.5`.
3. Ručne otvor malú pozíciu bez SL na inom symbole (napr. ETHUSD) a malú so SL na BTCUSD.
   - Do ~7 s: pozícia bez SL sa nezatvorí (nie je TradeBotu), ale nový vstup EA sa odmietne s `risk`
     („otvorená pozícia bez SL“) — v Experts logu a v telemetrii `account_guard risk`.
4. Počkaj, kým equity klesne o 0,05 % (alebo ho dorovnaj stratovou pozíciou). V logu `ZASTAVENE`, `account_guard daily_stop`.
   Do ~15 s sa zavrú **všetky** pozície účtu (aj ručná ETHUSD) a zrušia všetky čakajúce príkazy.
5. Otvor ručne novú pozíciu: do ~15 s sa znova zavrie (účet je zastavený). Vstup EA sa neodošle (`account_guard blocked`).
6. Zavri terminál a spusti ho znova: v logu hneď `ZASTAVENE` (stav zo súboru `Common\Files\TradeBot\state\dailystop_…json`).
7. Po čase z kroku 2 (reset): log „nový obchodný deň“, nové vstupy prejdú.
7b. Neskorý štart (32 A4): zmaž súbor stavu, urob stratový obchod, až potom pripni EA — v logu „balance k začiatku
    dňa z histórie dealov“ a hranica od zostatku pred stratou, nie od equity po nej.
7d. NinjaTrader, deň CME (39 C6) — na demo účte Apex / Tradovate s pravidlom `America/New_York 18:00`:
    - pred 18:00 NY zapíš `CashValue` a `RealizedProfitLoss` účtu (Control Center → Accounts) po aspoň jednom
      uzavretom obchode; po 18:00 NY over, že `RealizedProfitLoss` spadol na 0 a `CashValue` je ten istý zostatok;
    - over, či `RealizedProfitLoss` obsahuje komisie (rozdiel `CashValue` pred / po obchode = realizovaný P&L?);
    - zmaž súbor stavu `Documents\NinjaTrader 8\TradeBot\state\dailystop_nt-<účet>_America-New-York_1800.json`,
      urob stratový obchod, až potom spusti inštanciu: v logu má byť „balance k zaciatku dna z historie dealov“
      a hranica od zostatku pred stratou, nie `base_late`;
    - ak niečo nesedí (iná hodina nulovania, bez komisií), zapíš to a pre ten účet ber `base_late` ako platný stav.
7c. Riziko čakajúcich (32 A2): dve inštancie s limitmi ďaleko od trhu, každý s rizikom ~1 % — druhý sa neodošle
    (`account_guard risk`). S `InpMaxOpenRiskPct` zníženým po položení oboch nechaj vyplniť — po fille sa pozícia
    zmenší / zavrie.
8. Vráť `InpDailyStopPct=4.0` a `InpDailyStopTime=00:00`.

Výsledok zapíš do `docs/merania/<dátum>-denny-stop-demo.md` (čo prešlo, časy z logu). NinjaTrader to isté na Sim
účte: chart stratégia, skupina **Denný stop**, `Denný stop (%)` 0,05.
