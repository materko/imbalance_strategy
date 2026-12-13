# Audit vykonania NOA a živých dát (13. 12. 2026)

*Len z existujúcich dát (register, L MNQ, `data/live`, živé dáta z hubu). Nič sa nespúšťalo naživo ani nemenilo.*

## A. 41 obchodov NOA s výstupom pred vstupom (backtest, L MNQ 5m, `legacy-noa` 🟡 `EOD_NOA_1`)
- **Všetkých 41 má výstup `session_end`**, limitný vstup vyplnený vnútri 5m baru (minúta 1 až 4 baru) a výstup na
  close **toho istého** baru.
- **Príčina:** `tradebot/adapters/multicharts/emulator.py:531` zapíše pri `close_session` čas výstupu `bar.time`,
  teda **otvorenie** baru grafu. Cena výstupu je správne close baru a fill v2 počíta sklz podľa poslednej minúty
  (`bar.time + step - 1 min`).
- **Dosah:**
  - čas všetkých výstupov `session_end` je o 1 bar skôr (pri NOA 394 z 504 obchodov);
  - pri 41 vyzerá výstup pred vstupom;
  - **cena, PnL, PF ani brány sa nemenia**;
  - mení sa trvanie obchodu, prekryv pozícií a priradenie PnL ku dňu pri výstupe tesne po polnoci UTC;
  - to isté sa týka všetkých stratégií s výstupom `close_session` (koniec seansy, EOD kópie);
  - živá simulácia (`livesim`) má ten istý posun: výstup v simulácii je o 5 min skôr ako skutočný.
- **Návrh pre developera:** `close_ms = bar.time + step` a test na poradie časov. Mení len časy, nie výsledky;
  potrebuje kontrolu a regresný test. **Zatiaľ neopravené.**

## B. NOA naživo (FTMO-Server3, US100.cash 5m, profil `SMERNICE_CS_NOA_1`, 27. 10. – 19. 11. 2026)

| bod | zistenie |
|---|---|
| verzia stratégie | Živý profil je `SMERNICE_CS_NOA_1` (legacy, bez EOD), **nie** 🟡 konfigurácia `EOD_NOA_1`. Živé NOA teda nie je to, čo prešlo krokom 10.1. |
| position sizing | Skutočný objem je **5,04×** simulovaný (napr. 15,06 proti 3,0 lotu). Simulácia počíta veľkosť z configu proti hodnote bodu živého inštrumentu, MT5 z rizika účtu. **Rozdiel v dolároch (−2 489 proti −350) je z veľkej časti len veľkosť.** |
| výsledok v R | 15 spárovaných obchodov: ΣR skutočné **−4,27**, simulácia **−3,87**. Vykonanie spárovaných obchodov sedí. |
| vstup | Všetko limitné; medián rozdielu ceny vstupu −0,64 bodu (v náš prospech), priemer −2,0. Bez systematického sklzu proti nám. |
| výstup | 7 z 15 rovnaký druh výstupu. Rozdiel je hlavne v **pomenovaní** (MT5 „close“ = simulácia `session_end`) a v čase (posun o 1 bar, bod A). Skutočne iný je 1 obchod (19. 11.): naživo stop 26 796,08, v simulácii výstup na konci seansy. Short stop na CFD spúšťa **ask** (bid + spread), kým simulácia ide po cene sviečky. |
| nespárované | 4 len naživo (ΣR −0,71) a 4 len v simulácii (ΣR +0,34). Simulácia má 2 obchody 27. 10. a 2 obchody 29. 10. v prvých dňoch po štarte; naživo sa 11. 11. objavili 2 obchody, ktoré simulácia nemá. NOA počíta pásmo šumu zo **14 dní** minútových pohybov. Naživo ho skladá z histórie platformy (CFD, iná seansa), v simulácii zo stiahnutých dát MNQ a pred hranicou zo živých. Pásmo sa líši, preto vznikajú iné vstupy. Overiť sa dá porovnaním hraníc pásma z kresieb živého behu a simulácie (ďalší krok). |
| MNQ proti US100.cash | Iná hodnota bodu, spread v cene CFD, mimo seansy iné kotácie. Pri NOA hlavne cez pásmo šumu (vyššie) a spúšťanie stopu cez ask/bid. |
| seansy a čas | Živé časy sú v UTC (`Z`), simulácia aj história tiež. Posun nie je, okrem bodu A. Inštancia má 45 živých behov, teda **44 reštartov** (napr. 5. 11. 3:50 – 4:20 päťkrát). Po každom reštarte sa stav stratégie zostavuje z histórie platformy. |
| rollover | US100.cash je CFD bez rolovania; simulácia živého obdobia ide so `skip_roll=off`, história so `skip_roll=auto`. Na rozdiel v tomto období to nemá vplyv (žiadne rolovanie MNQ medzi 27. 10. a 19. 11. sa nekrylo so spárovanými obchodmi). |
| fill model | Živá simulácia ide výslovne s fill v1 (`livesim._simulate`) a skutočné plnenie nesú živé obchody. História (krok 3, 9) ide s fill v2. Porovnanie histórie a živého obchodovania je preto v R, nie v $. |

## C. Živé dáta po 26. 11.
- Posledná živá 1m sviečka (MT5 US100.cash aj XAUUSD) je **27. 11. 2026 9:22 UTC**, NinjaTrader MNQ 19. 11.
- Posledná session NOA končí 27. 11. 9:23. Hub dnes nepredáva žiadne súbory navyše (`sync_hub`: 0).
- Karta hubu pri **nas-win11** ukazuje `ship`: 1 492 súborov, 3 173 B čaká, `last_ok` = nikdy, chyba žiadna.
  Zároveň NinjaTrader nebeží (aktualizácia kódu hlási „NinjaTrader nebeží“).
- **Záver:** od 27. 11. do hubu neprišli živé dáta. Či obchodovanie stojí, alebo len neodchádzajú dáta, sa z repozitára
  zistiť nedá. Treba pozrieť na nas-win11 (MT5 terminály, plugin livedata). **Na živý stroj som nesiahal.**
