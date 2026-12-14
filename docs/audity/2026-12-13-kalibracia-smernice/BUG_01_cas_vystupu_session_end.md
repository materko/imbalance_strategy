# BUG 01: čas výstupu `session_end` je otvorenie baru, nie jeho zatvorenie (13. 12. 2026)

**Stav:** **opravený** 13. 12. 2026 (developer, kontrola A → B, námietky A7–A10, A13 v
`.nightsearch/kritika/2026-12-13_A_bug01_bug02.md`). Kritérium smernice sa nemení: cena, PnL ani brány.
Od 13. 12. 2026 znamená `close_date` výstupu na close baru (`session_end`, `force_exit`) **poslednú reálnu minútu
baru grafu**. Staré behy v `tester/runs/` a udalosti registra spred opravy nesú čas otvorenia baru; neprepisujú sa
(A13: nič ich neporovnáva s novými na úrovni času, mesačné PnL sa pri TF deliacom 1440 nemení).

## Prejav
Pri `legacy-noa` (🟡 `EOD_NOA_1`, L MNQ 5m) má 41 z 504 obchodov čas výstupu pred časom vstupu, o 1 až 4 minúty.
Všetky majú:
- výstup `session_end`;
- limitný vstup vyplnený 1m detailom vnútri baru grafu;
- výstup na close toho istého baru.

## Príčina
Výstup „na close baru“ (`out.close_session`) dostal čas `bar.time`, teda **otvorenie** baru grafu (Python
`emulator.py`, C# `McEmulator.cs`, `open.CloseMs = bar.Time`). Cena výstupu bola správne close baru. Fill v2 berie
okno CFD podľa poslednej minúty baru (`bar.time + step − 1 min`, 33_A A10). Vstup z 1m detailu má čas minúty
vyplnenia. Dve konvencie sa tak stretli v jednom obchode.

## Oprava: presné pravidlo času
Čas výstupu na close baru = **posledná reálna minúta baru grafu**:
- bar má 1m detail: čas poslednej 1m sviečky baru (Python `subs[-1].time`, C# posledný prvok rozsahu `ByBar`);
- bar bez 1m detailu (kľúč baru nesedí s `time // step * step`, napr. 1w od pondelka): `bar.time + step − 1 min`,
  ohraničené koncom dát `to_ms − 1 min`, ak je `to_ms`; nikdy nie pred `bar.time`;
- `force_exit` (koniec dát s otvorenou pozíciou): to isté pre posledný **spracovaný** bar, ktorého close je cena
  výstupu (pri zrušenom behu sedí čas s cenou, A12).

Kód: `tradebot/adapters/multicharts/emulator.py` `_exit_minute` a C# `McEmulator.ExitMinute`
(`tradebot/core/ports/csharp/TradeBot.Backtest/McEmulator.cs`), oba volané raz na bar a dávajú to isté.

Prečo nie `bar.time + step` (pôvodný návrh): konvencia emulátora je „čas = začiatok minúty, v ktorej sa plní“
(ako výstup z 1m detailu, `sub.time`). Close baru je close jeho poslednej minúty. `bar.time + step` je už
otvorenie ďalšieho baru, pri 1d bare ďalší deň. Prečo nie len `bar.time + step − 1 min` (prvá verzia opravy, A7):
pri bare, ktorý seansa uťala (1h bar 21:00–22:00 UTC, CME končí 21:00 v lete), alebo pri neúplnom poslednom bare
(1w okno do štvrtka, rozbehnutý 4h/1d bar) by čas padol do prestávky alebo za koniec dát.

**Okno plnenia v2 sa nemení:** `fill.market(bar.time + step − 1 min, …)` ostáva ako pred opravou, ceny sú totožné.
TradingView pri `process_orders_on_close` značí výstup otvorením baru; golden testy proti TV porovnávajú cenu a PnL,
nie čas výstupu, a prešli.

## Dosah (zmerané pred opravou, prvá verzia `step − 1 min`)
- Cena, PnL, PF, brány smernice: **bez zmeny**.
- NOA na L: posunie sa 394 výstupov, „výstup pred vstupom“ klesne zo 41 na 0. V UTC žiadny obchod nezmení deň.
- Portfólio 3 legacy 🟡 na L MNQ (NOA, ORB15, VoltBreak), toto je doklad bodu 5 nižšie:
  - Pearson, Spearman, korelácia v stratových dňoch, max DD, Sharpe, Sortino a ročné PnL sú **totožné** na všetky
    uvedené desatinné miesta (denné metriky podľa dňa výstupu v UTC sa nezmenili);
  - súbežná expozícia: čas v trhu 9 433 → 9 449 h, podiel času s 3 pozíciami 1,15 % → 1,19 %.
- Čo sa mení: trvanie obchodu (`trade_duration`), prekryv pozícií (`account_risk`), porovnanie so živým behom
  a `fill_report` (okno spreadu podľa `close_ms`, teraz zhodne s `fill.market`).
- **Deň výstupu:** v UTC sa pri TF deliacich 1440 minút nemení. **V Europe/Prague áno** (A9): `daily_stop_sim`
  (`tester/account_risk.py`, `DAILY_STOP_TZ = "Europe/Prague"`) delí deň podľa pražského času, takže výstup
  na bare cez 23:00 UTC (zima) / 22:00 UTC (leto) padne do nasledujúceho pražského dňa (napr. 4h bar 20:00–24:00
  UTC: predtým 21:00 SEČ v deň D, teraz 00:59 SEČ v deň D+1). Nový deň je skutočný. `daily_stop_sim` je len
  informácia, do brán, stavu, poradia ani registra nevstupuje. Ostatní čitatelia (`robust._daily`,
  `register.monthly_pnl`, `prop.py`, `portfolio.py`, `vault.py`, `diversify`) berú deň v UTC.
- Mesiac alebo rok výstupu sa môže zmeniť len pri výstupe na bare, ktorý prechádza polnocou UTC na konci mesiaca.
  Pri amerických seansách sa to nestáva.
- Swap CFD (A10): `fill.nights(open_ms, close_ms)` sa počíta s novým časom, takže `session_end` na 2h/4h/1d bare
  cez 17:00 NY započíta noc, ktorú predtým vynechal (správne: cena výstupu je close po rolloveri). Všetky `swap`
  v `tradebot/core/fill_v2.json` sú dnes 0, dosah je nulový; po meraní U3 sa HTF CFD výsledky budú líšiť od behov
  pred 13. 12. 2026.

## Čo oprava obsahuje (body pôvodného zadania)
1. Čas výstupu podľa pravidla vyššie v oboch emulátoroch. EOD (`EodCloseEngine`) len posiela `close_session`,
   výstup robí emulátor; `Live.cs` a živé obchodovanie sa nemenia.
2. Regresné testy:
   - `tester/tests/test_csharp_backtest.py::test_ziadny_vystup_pred_vstupom` — `noanet`, `noaneteod`,
     `ibsentryneteod`, `orb15net` (ORB15, má `session_end` aj v okne testu) na MNQ 1–2/2025: žiadny
     `close_ms < open_ms`, aspoň jeden výstup na close baru, Python a C# majú rovnaké (open, close, dôvod) obchod po
     obchode;
   - `tester/tests/test_fill_v2.py::test_emulator_session_end_ma_cas_poslednej_minuty_baru` (vstup z detailu
     a výstup na close toho istého baru), `::test_emulator_vystup_na_close_baru_ma_cas_poslednej_realnej_minuty`
     (bar bez poslednej minúty, `force_exit` na neúplnom poslednom bare, s fill v1 aj v2),
     `::test_exit_minute_bez_detailu_ohranicena_koncom_dat` (1w bar bez detailu, ohraničenie `to_ms`).
3. Parita C# ↔ Python a golden testy proti TV: prešli (`test_csharp_parity_noa.py`, `test_csharp_parity_orb.py`,
   `test_csharp_backtest.py`, `test_csharp_eod.py`, `test_golden_tv_binance.py`).
4. `tester/compare/fill_report.py`: okno spreadu podľa `close_ms` je teraz posledná minúta baru = okno `fill.market`
   (A11, zlepšenie); `_touch_share` číta len TP.
5. Portfólio a krok 6 (denný PnL podľa dňa výstupu): zmerané pred opravou, viď „Dosah“ — denné metriky totožné.
   Overenie po finálnej verzii pravidla (13. 12. 2026): `noaneteod`, profil `SMERNICE_CS_EOD_NOA_1`, MNQ L
   2019-05-05 – 2022-10-01, 5m, `tester.compare.csharp_backtest` (fill v1, poplatok 0,0005, bez
   s vynechaním rolovania): 505 obchodov namiesto 504 v registri je rozdiel **fill v1 proti v2**, nie rolovania — overené 14. 12. 2026, pozri [01_DOPLNUJUCE.md](../2026-12-14-alternativy-smernice/01_DOPLNUJUCE.md) § 2): 505 obchodov (395 `session_end`, 110 `stop_loss`), Python = C# obchod po obchode
   (vstup, výstup, dôvod, cena), výstup pred vstupom 0, všetkých 395 `session_end` má čas `bar.time + step − 1 min`
   (posledná minúta baru má vo všetkých prípadoch dáta), takže finálne pravidlo dáva pri NOA to isté ako zmeraná
   prvá verzia a závery „Dosahu“ platia. Do registra sa nič nezapisuje.
