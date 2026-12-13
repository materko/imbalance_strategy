# Kontrola nas-win11, reštartov NOA, CFD/MNQ a position sizingu (13. 12. 2026)

*Podklad pre človeka, ktorý má prístup k nas-win11. Na živý stroj agent nesiahal a nič na ňom nemení. Body sú
zoradené podľa naliehavosti.*

## 1. Prečo od 27. 11. neprichádzajú živé dáta (naliehavé)
**Fakty z hubu a repozitára:**
- **Posledné živé dáta:**
  - posledná 1m sviečka MT5 (US100.cash, XAUUSD) je z 27. 11. 9:22 UTC;
  - posledná sviečka NinjaTrader MNQ je z 19. 11. 7:01 UTC;
  - posledný živý obchod je z 26. 11. 17:45 UTC (TKS, FTMO-Server3);
  - posledná session NOA skončila 27. 11. 9:23 UTC.
- **Hub:** `sync_hub` neponúka žiadne súbory navyše.
- **Karta hubu, agent nas-win11:**
  - `online`, 24 inštancií, ovládače mt5 a ninjatrader;
  - `ship`: 1 492 súborov, 3 173 B čaká, `last_ok` = nikdy, `last_error` žiadna;
  - aktualizácia kódu: chyba „NinjaTrader nebeží — zdrojáky sú nakopírované, preklad (F5) urobí až bežiaci NT“.

**Skontrolovať na stroji:**
1. Bežia MT5 terminály (FTMO-Demo 1514925336, FTMO-Server3 531513073) a sú EA na grafoch aktívne?
2. Beží NinjaTrader? Podľa hubu nie (login je ručný).
3. Plugin `livedata` agenta: posiela? `last_ok` = nikdy znamená, že odosielanie v tejto podobe nikdy neprešlo, alebo
   sa čas nezapisuje. Pozrieť log agenta.
4. Má MT5 od 27. 11. otvorené pozície, ktoré hub nevidí? **Riziko:** obchodovanie môže bežať bez dohľadu.
5. Denný stop účtu (−4 %, `docs/DAILY_STOP.md`): je hub ako strážca aktívny, keď nedostáva dáta?

## 2. Reštarty živej inštancie NOA (FTMO-Server3, US100.cash 5m)
- 45 živých behov od 27. 10. do 27. 11., teda **44 reštartov**. Zhluky:
  - 28. 10. 3:24 – 3:30 (5 behov);
  - 4. 11. 21:23 – 22:18 a 5. 11. 3:50 – 7:51 (9 behov);
  - 8. 11. 17:03 – 17:14;
  - 24. 11. 9:18 – 10:38.
- Pri každom reštarte sa stav NOA (pásmo šumu zo 14 dní, dnešné otvorenie, prípadný otvorený obchod) zostaví
  znova z histórie platformy.

**Skontrolovať:**
- Čo reštarty spôsobilo: aktualizácia kódu z hubu (`code_update`), pád terminálu, odpojenie od brokera, reštart
  Windows. Porovnať časy s logom hubu (požiadavky na aktualizáciu) a s logom MT5.
- Či reštart počas seansy nezmenil otvorený obchod: výstup „close“ bez dôvodu stratégie alebo nový vstup v tej istej
  seanse.
- Či má MT5 pri štarte k dispozícii aspoň 14 dní 1m histórie pre pásmo šumu.

## 3. Rozdiely CFD US100.cash ↔ MNQ (NOA)
- Živé obchodovanie ide na **US100.cash** (CFD FTMO), história a smernica na **MNQ** (Databento).
- NOA počíta pásmo šumu z |close/open − 1| po minútach za 14 dní:
  - naživo z CFD kotácií platformy (iné otváranie seansy, iné kotácie mimo seansy, spread v cene);
  - v simulácii pred hranicou zo stiahnutých MNQ dát a za hranicou zo živých.
  
  Pásmo sa tak môže líšiť, a to dáva iné vstupy: 4 obchody len naživo a 4 len v simulácii.
- Short stop na CFD spúšťa **ask**. 19. 11. naživo zasiahol stop 26 796,08, simulácia nie.
- **Skontrolovať:** porovnať hranice pásma (kresby NOA) zo živého behu a zo simulácie v dňoch 27. 10., 29. 10.
  a 11. 11. (Diverzifikácia → Živé behy).

## 4. Position sizing
- Objem naživo je **5,04×** objem v simulácii (napr. 15,06 proti 3,0 lotu). V R sedí: spárované obchody majú ΣR −4,27
  naživo a −3,87 v simulácii.
- **Príčina, pravdepodobne:** simulácia počíta veľkosť z configu (`riskDollar`) proti hodnote bodu živého inštrumentu
  z `hello`. EA v MT5 počíta z rizika účtu, alebo má inú hodnotu bodu a lotu US100.cash.
- **Skontrolovať:**
  - `riskDollar` / `fixedQty` v živom configu `SMERNICE_CS_NOA_1`;
  - hodnotu bodu a veľkosť lotu US100.cash u FTMO;
  - výpočet lotov v EA (`tradebot/adapters/mt5`).
  
  Pri 5× väčšom riziku na obchod sa mení aj súlad s pravidlami prop účtu (súčasné riziko ≤ 1,5 %).
- **Verzia:** naživo beží `SMERNICE_CS_NOA_1` (bez EOD), **nie** 🟡 konfigurácia `EOD_NOA_1`.

## Čo z toho plynie pre smernicu
Nič sa nemení. Porovnanie histórie a živého obchodovania musí ísť v R (nie v $) a len pre rovnakú konfiguráciu.
Kým nebude opravený BUG 01, výstupy `session_end` v simulácii sú o 1 bar skôr.
