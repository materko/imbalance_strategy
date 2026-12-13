# BUG 01: čas výstupu `session_end` je otvorenie baru, nie jeho zatvorenie (13. 12. 2026)

**Stav:** evidovaný, **neopravený**. Oprava musí byť hotová pred finálnou kalibráciou (rozhodnutie používateľa
13. 12. 2026). Robí ju developer, s regresnými testami.

## Prejav
Pri `legacy-noa` (🟡 `EOD_NOA_1`, L MNQ 5m) má 41 z 504 obchodov čas výstupu pred časom vstupu, o 1 až 4 minúty.
Všetky majú:
- výstup `session_end`;
- limitný vstup vyplnený 1m detailom vnútri baru grafu;
- výstup na close toho istého baru.

## Príčina
Výstup „na close baru“ (`out.close_session`) dostane čas `bar.time`, teda **otvorenie** baru grafu:
- Python: `tradebot/adapters/multicharts/emulator.py:531`;
- C#: `tradebot/core/ports/csharp/TradeBot.Backtest/McEmulator.cs:725` (`open.CloseMs = bar.Time`).

Cena výstupu je správne close baru. Fill v2 už berie okno CFD podľa poslednej minúty baru (`bar.time + step − 1 min`,
33_A A10). Vstup z 1m detailu má čas minúty vyplnenia. Dve konvencie sa tak stretnú v jednom obchode.

Pozor: TradingView pri `process_orders_on_close` značí čas výstupu otvorením baru. Pôvodný zámer bol asi zhoda s TV.
Oprava preto musí rozhodnúť, čo je `close_ms`: **skutočný čas plnenia** (zatvorenie baru) alebo **čas baru
podľa TV**. Návrh: skutočný čas, `bar.time + step`, v oboch emulátoroch naraz. Golden testy proti TV čas
výstupu neporovnávajú (len cenu a PnL), takže to treba overiť.

## Dosah (zmerané)
- Cena, PnL, PF, brány smernice: **bez zmeny**.
- NOA na L: posunie sa 394 výstupov, „výstup pred vstupom“ klesne zo 41 na 0. **Žiadny obchod nezmení deň.**
- Portfólio 3 legacy 🟡 na L MNQ (NOA, ORB15, VoltBreak):
  - Pearson, Spearman, korelácia v stratových dňoch, max DD, Sharpe, Sortino a ročné PnL sú **totožné** na všetky
    uvedené desatinné miesta;
  - súbežná expozícia: čas v trhu 9 433 → 9 449 h, podiel času s 3 pozíciami 1,15 % → 1,19 %.
- Čo sa mení: trvanie obchodu (`trade_duration`), prekryv pozícií, porovnanie so živým behom (výstup v `livesim`
  je o 1 bar skôr ako skutočný) a `fill_report` (hľadá plnenie podľa `close_ms`).
- Mesiac alebo rok výstupu sa môže zmeniť len pri výstupe na bare, ktorý prechádza polnocou UTC na konci mesiaca.
  Pri amerických seansách sa to nestáva.

## Čo má oprava obsahovať
1. `close_ms = bar.time + step` (Python) a `bar.Time + step` (C#) pri `close_session`. Skontrolovať aj iné výstupy
   „na close baru“ (EOD `EodClose.cs`, `Live.cs` len na čítanie, live sa nemení).
2. Regresný test: žiadny obchod emulátora nemá `close_ms < open_ms` (Python aj C#, aspoň NOA, EOD kópia, ORB15).
3. Parita C# ↔ Python (`tester/tests/test_csharp_parity*.py`) a golden testy proti TV musia prejsť.
4. `tester/compare/fill_report.py` hľadá bar podľa `close_ms`, treba overiť index.
5. Prepočet portfóliových metrík a kroku 6 (denný PnL podľa dňa výstupu) pre 3 legacy 🟡 a mgc-spravy-r2: očakávaná
   zmena 0. Ak by bola nenulová, zapísať do registra ako informáciu, nie ako nové meranie.
