# 33_A — Prokurátor A: dodávka IT, commit 3ac615dbe (U4 fill v2)

Kontrola proti `.nightsearch/kritika/ZADANIE_IT.md` U4 (U4a, U4b, akceptácia) a `docs/SMERNICA_TESTOVANIA.md` §3.
Dátum 2026-11-29. V repozitári som nič neupravoval. Skripty na overenie ležali v scratchpade.

## Čo som spustil

- `ruff check .`: prešlo.
- `pytest tester/tests/test_fill_v2.py`: 9 prešlo, 19 preskočených. Všetky testy parity sa preskočili, lebo v `.venv`
  na Mac mini chýba `pythonnet`.
- golden testy (`test_golden_tv_binance`, `test_golden_tv_draw`), `test_webapp_multicharts`, `test_native_*`:
  27 prešlo, 63 preskočených (CLR).
- `python -m tradebot.adapters.csharp.build`: preklad prešiel.
- Vlastná parita Python emulátor proti natívnemu C# (procesy cez Mono, nie pythonnet) na v2, okná 2 až 5 mesiacov,
  vyšla na 0 nezhôd a 0 rozdielov `fee_close`. Prípady: nyvaesnet US500, spravynet XAU, ibsentrynet NAS100,
  orbnet NAS100, noanet, wprnet, voltbreaknet (MNQ), tksbtcnet (BTC), sigmamgcnet, mtkorbnet (MGC), spravyeurnet (6E),
  ibsentrymymnet (MYM).

## Námietky

| ID | súbor:riadok | závažnosť | nález | čo opraviť |
|---|---|---|---|---|
| A1 | `tradebot/core/fill.py:176`, `tradebot/adapters/multicharts/emulator.py:364` (`first_minute=(k == 0)`), `FillV2.cs:108`, `McEmulator.cs:~576` | **BLOKUJE** | Runner vracia `_live` ordre na každom bare znova (`runner.py:238`). Kontrola „limitka za trhom pri odoslaní“ preto beží na 1. minúte **každého** baru grafu, nie len pri prvom odoslaní. Dôsledky: (a) Limitka, ktorá čaká od predošlého baru a otvorenie nového baru ju preskočí, sa odmietne, hoci u brokera by sa vyplnila. (b) Odmietnutá limitka ostáva v runneri živá. Na ďalšom bare sa znova kontroluje, takže ju môže znova odmietnuť alebo neskôr vyplniť. (c) Počet `rejected` je nafúknutý. Overené na ibsentrynet NAS100 2022-01/02: 11 odmietnutí, z toho 10× ten istý short limit 14779.309 každé 3 minúty („resting since 3…27 min“). Report preto uvádza 50 odmietnutých, čo nie je počet príkazov. | Odmietnutie robiť len pri prvom odoslaní `order_id`. Odmietnutý order v runneri zrušiť alebo zapísať ako mŕtvy. Počítať unikátne `order_id`. Pridať test na emulátore: resting limit plus gap na otvorení baru sa vyplní, odmietnutý order sa nevráti. |
| A2 | `tradebot/adapters/mt5/TradeBotExecutor.mqh:913-922` proti `fill.py:176` | **BLOKUJE** (rozhodnutie používateľa) | Živý EA limitku za trhom **neodmietne**. Prepne ju na Market („…za trhom - posielam trhom“). Emulátor v2 ju podľa §3 zahodí. Backtest v2 tak vynecháva obchody, ktoré live naozaj urobí za horšiu cenu, čo porušuje pravidlo „TV naživo = história“. Smernica aj ZADANIE sa tu mýlia o tom, čo EA robí. | Zjednotiť. Buď v2 vyplní crossed limit ako market (`O+S+slip_mkt` / `O−slip_mkt`), alebo sa zmení EA na odmietnutie. Rozhodne používateľ. Potom opraviť §3 a ZADANIE. |
| A3 | `tester/native_hyperopt.py:698`, `tester/walkforward.py:211`, `tester/webapp/hyperopt_job.py:388`, `tester/webapp/api/native.py:76`, `tester/vault`, checkup/matrix/plató | **BLOKUJE** pre smernicu (pre text akceptácie U4 nie) | `fill` dostane len `cli run` / `run_record` / `run_multicharts`. Hyperopt, walk-forward, trezor (8b), plató, checkup ani natívne dávky webapp ho nevedia. Smernica §3 („platí už v ladení“, rýchly filter PF < 1,15 na L pri fill v2) a kroky 3–11 sa preto na v2 spustiť nedajú. Ladenie aj trezor (bf6c88651) idú naďalej na v1. | Pridať `--fill` (a `fill=` do `NativeRunner`) do native_hyperopt, walkforward, vault, plateau, checkup a API natívnych dávok. Zapisovať ho do settings behu a do registra pokusov. |
| A4 | `tester/tests/test_fill_v2.py:165-191` | nie (ale tvrdenie v commite „pre všetky C# stratégie“ je nepravdivé) | Parita v2 berie `CASES` z `test_csharp_backtest`: 19 prípadov, ~18 kľúčov zo 43 `[TradeBotEngine]`. Z CFD obsahuje len orbnet NAS100. Chýba US500, XAU, US30, EURUSD a ~25 C# stratégií (spravynet, spravyeurnet, noaes/mgc/mym/btc, sigma*, wpr*, mtk*, voltbreak, tks* kópie). Test na v2 nemá `assert py` (prázdne okno prejde). Neporovnáva `rejected` ani `extra_cost` (`run_python` ich ani nevracia). Na Mac mini sa celý preskočí (chýba pythonnet), takže paritu na tomto stroji nič nestráži. Moja ručná kontrola 12 prípadov je OK. | Rozšíriť prípady na všetky C# kľúče a pridať CFD US500, XAU, US30 a EURUSD aj okno so správou a s odmietnutím. Pridať `assert py`, porovnanie `rejected` a `extra_cost`. Doinštalovať pythonnet do `.venv` alebo pridať fallback testu cez procesy (`NativeRunner` mode processes). |
| A5 | `tester/tests/test_fill_v2.py:30-117` | nie (akceptácia U4 neúplná) | Akceptácia žiada „každý riadok oboch tabuliek: long aj short, okraj presne na hranici, minúta s gapom“. Chýba: gap pre short limit (futures aj CFD), gap TP (cena preskočí TP, plní sa TP bez zlepšenia), záporný okraj short TP futures, záporný okraj short limitu CFD, gap long SL CFD, short stop vstup CFD na okraji a s gapom, okraj odmietnutia `P == O+S` / `P == O`. Na úrovni emulátora chýbajú testy SL+TP v jednej minúte, odmietnutia, swapu a `session_end` v2. | Doplniť chýbajúce riadky a emulátorové testy na syntetických 1m dátach. |
| A6 | `tester/calendar_us.json` (pokrytie 2021-01 – 2026-12), `fill.py:70-87` | nie, ale skresľuje US500/ES | Okno správ ±5 min má udalosti až od 2021, a to len FOMC, CPI a NFP. L pre ES/US500 je 2015-01 – 2025-09, takže 2015–2020 beží bez S×4 a bez sklzu navyše. Varovanie sa nevypíše. V reporte to zlepšuje riadok nyvaesnet US500 2015–2025. Holý dátum bez `time_et` dostane potichu 08:30. | Doplniť kalendár 2010–2020 (aspoň FOMC, CPI, NFP). Ak beh siaha pred pokrytie, vypísať varovanie (ako pri swape). |
| A7 | `tester/compare/fill_report.py:44-57`, `docs/merania/2026-11-28-fill-v2.md` | nie | Metrika „TP dotyk“ porovnáva `abs(hi − tp) < 1e-9`. Na CFD (Dukascopy na 3 desatinné miesta, TP z float aritmetiky) vychádza 0/298 a 0/1378, čo je artefakt presnosti, nie zistenie. Pre v2 je dôležitý podiel TP, ktorý v1 vyplnil a v2 nie (`hi < tp + pass` / `lo > tp − S`). Stĺpec „odmietnuté“ je nafúknutý (A1). Formát „— % (0/0)“ pri noanet. v1 beží s `fee = 0` a v2 s nákladom, takže rozdiel mieša náklad a plnenie bez rozpadu. Trezor ani rok A použitý nie je: obdobia sú L (MNQ do 2022-09-30, ES 2015 – 2025-09-03, MGC 2023 – 2025-09-03), to je OK. | Metriku TP počítať s toleranciou ticku alebo ako „TP, ktoré v2 nevyplní“. Rozpad v1 → v1 + náklad → v2. Opraviť počet odmietnutí. |
| A8 | `docs/SMERNICA_TESTOVANIA.md:238-239`, `:199` | nie | §3 po commite stále píše „Fill v2 dnes nie je naprogramovaný… prepínač `--fill` neexistuje (⛔)“, čo je zastarané. Riadok 199 hovorí „`--fill v2`, predvolený“, ale kód má predvolené v1 (podľa ZADANIA to platí až po akceptácii). Záver reportu je prázdny, takže v2 nie je akceptovaný. | Aktualizovať stav v §3: v2 je k dispozícii, predvolené v1 do akceptácie a vymenovať, čo chýba (A1–A3). |
| A9 | `tester/webapp/results.py:163-181`, `tester/native.py:380` | nie | ZADANIE U4b: „Do výsledku sa zapíše ako odmietnutý.“ `rejected` je len v logu a v JSON z C#. Do súhrnu a `run.json` behu sa nedostane a v histórii webapp nie je vidno. | Zapísať `rejected` (unikátne ordre) do súhrnu behu. |
| A10 | `emulator.py:477-480`, `McEmulator.cs:~690` | nie | Výstup `session_end` v2 počíta okno CFD v čase `bar.time + step`. Pri bare končiacom 16:00 NY (napr. 15:55 + 5m) to je „mimo seansy“, teda S×2 na nákupnú stranu zatvorenia shortu. Pri EOD kópiách so zatvorením 15:59 to závisí od TF. `close_ms` ostáva `bar.time` (otvorenie baru), cena je close. | Rozhodnúť, či zatvorenie na close baru patrí do RTH (čas `bar.time + step − 1`). Inak to aspoň zdokumentovať. |
| A11 | `emulator.py:427-428` (`open_ms == sub.time and not filled_now`) | nie (zdedené z v1) | Stop vstup vyplnený uprostred minúty (`atOpen` false) v tej istej minúte nekontroluje SL. Pri ORB/stop vstupoch je to optimistické. U4 hovorí „SL aj TP v jednej minúte → SL“, ale stop vstup + SL v jednej minúte nerieši ani v1, ani v2. | Pri stop vstupe uprostred minúty skontrolovať SL na opačnej strane (ako pri limitke, N-CORE-2) alebo to započítať ako nerozhodnuteľné. |
| A12 | `fill.py:241-247`, `FillV2.cs:175-181` | nie | Swap: rollover je pevne 21:00 UTC bez DST (broker má 17:00 NY, čo je 22:00 UTC v zime) a chýba trojitý swap v stredu. Dnes je všade `swap = 0`, takže sa to neprejaví. | Rollover počítať v čase NY 17:00 a pridať trojnásobok v stredu (alebo ho mať v konfigurácii). Treba to pred prvým nenulovým swapom. |
| A13 | `fill_v2.json` | nie | Chýba riadok BTCUSD CFD (odhad z tabuľky ZADANIA: zo zmluvy × 1,5, správy S×3) pre `btc_dukascopy`. CFD GBP/AUD/JPY, DAX, JP225 a ďalšie nie sú (beh v2 skončí chybou, čo je správne). XAU „mimo seansy podľa hodiny (O)“ zo §3 je zjednodušené na ×2, čo zodpovedá ZADANIU. | Doplniť BTCUSD (odhad) alebo ho výslovne vylúčiť. |
| A14 | `emulator.py:231-236` proti `McEmulator.cs:386-389` | nie | `_net_pnl` pri `fee_open` nastavenom a `fee_close = None` použije `fee_open` (default `trade_money`), C# `NetPnl` použije `fee`. Dnes každá cesta v2 nastaví obe hodnoty, takže sa to neprejaví, ale je to skrytá nezhoda. Výraz `double.IsNaN(t.FeeOpen) ? fee : fee` je zbytočný. | Zjednotiť (C# `fc = NaN → fo`) a zjednodušiť. |

## Čo je OK

- `fill_v2.json` sedí s tabuľkami §3 a ZADANIA U4a/U4b:
  - futures: tick, `cost_ticks` (MNQ/MYM 1,75, ES 1, MGC 1,5, 6E 1), `slip_ticks` (2/2/1/1/0,5), pass 1 tick, BTC 0,02/0,05 % a sklz 0,02 %;
  - CFD US100 2,0/0,25/1,0/0,5, ×2 +2, ×4 +4;
  - US500 0,8/0,05/0,3/0,3, ×2 +1, ×4 +2;
  - XAU 0,40/0,05/0,25/0,15, ×2 +0,5, ×5 +1,5;
  - US30 a EURUSD ako odhad.
- Vzorce v `fill.py` aj `FillV2.cs` zodpovedajú riadok po riadku. Sklz ide vždy proti obchodníkovi (nákup +, predaj −). Long limit a short TP pri CFD sa spúšťajú na ask (`L ≤ P − S`), short SL a long stop vstup cez `H + S`, gap berie `O + S` pri nákupe a `O` pri predaji. Lepšia cena sa nepočíta. Pri SL aj TP v jednej minúte vyhrá SL a minúta sa započíta do nerozhodnuteľných.
- Okná NY sú cez `America/New_York` (ZoneInfo / TimeZones), takže DST sedí (test júl/november). Poradie je správy > otvorenie > RTH > mimo seansy. Kalendár je `tester/calendar_us.json`.
- v1 je nezmenený: vetva `elif` a cesta poplatku pri `fee_open/fee_close = None`. Golden testy prešli.
- Parita Python = C# na v2 vyšla 0 nezhôd na 12 prípadoch, ktoré som spustil ručne (vrátane US500, XAU, NAS100, BTC, 6E, MGC, MYM).
- Čísla v reporte dávajú rádovo zmysel. Kontrola nyvaesnet US500 2024H1: medián 72 lotov, SL 6,8 b a náklad ~1,1–1,9 b, teda 15–28 % R. Prepad PF 1,02 → 0,49 je reálny a sedí s varovaním §3 „US500 so SL pod 15 b“. Na rozhodovanie sa nepoužil trezor ani rok A.
- Ruff a preklad C# prešli.

## Rozhodnutie používateľa k A2 (29. 11. 2026)
Varianta a): backtest (fill v2) vyplní limitku za trhom pri odoslaní ako market so sklzom — rovnako ako živý EA
(`TradeBotExecutor.mqh:913-922`). Backtest má kopírovať to, čo naozaj robí broker. Opraviť §3 smernice aj ZADANIE.
