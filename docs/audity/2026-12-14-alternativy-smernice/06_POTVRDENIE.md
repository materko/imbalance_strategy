# 06 — Nezávislé potvrdenie `prod · K8 · diag` (14. 12. 2026)

- **Metodika:** [05_PLAN_POTVRDENIA.md](05_PLAN_POTVRDENIA.md), commitnutá pred behom v `218906dd8`.
- **Plný report:** [06_POTVRDENIE_report.md](06_POTVRDENIE_report.md).
- **Bez zmeny ostali:** produkčná smernica, krok 4, trezor, register, stratégie, hub aj živé obchodovanie.

## Verdikt

**ČIASTOČNE POTVRDENÉ.** Ochrana pred falošnými schváleniami je splnená (H1–H4). Cieľ 80 % sily je preukázane nesplnený pri PF 1,50 aj PF 1,30.

| otázka | výsledok |
|---|---|
| ochrana | **splnená**: 0 falošných schválení vo všetkých 15 nulových scenároch |
| H1: agregát po kroku 4 | 0 / 720, horná hranica 0,51 % (simultánne 0,93 %) < 1 % |
| H2: každý z 9 druhov | 0 / 80, horná hranica 4,5 % < 5 % (simultánne 8,1 %) |
| H3: pôvodné nuly | 0 / 420, horná hranica 0,87 % < 1 % |
| H4: GARCH nepodmienene | 0 / 2 700, horná hranica 0,14 % |
| celý proces, všetky nulové svety | 0 / 4 880, horná hranica 0,08 % |
| sila PF 1,50 / 1 000 | **49,1 % (45,1–53,1)**, MCSE 2,0 b. b. Cieľ 80 % preukázane nesplnený. |
| sila PF 1,30 / 1 000 | **4,8 % (3,3–6,8)**, MCSE 0,9 b. b. Cieľ 80 % preukázane nesplnený. |
| nedostatočná vzorka | nie: každý druh mal ≥ 80 prechodov krokom 4 už v pevnej predpone |
| technická platnosť | 0 chýb, 0 opakovaní, izolácia OK |

Pri simultánnych intervaloch (Bonferroni, 21 intervalov) by druhy mali hornú hranicu 8,1 %, teda nad 5 %. Rozhoduje sa však na individuálnych intervaloch, ako to stanovila metodika vopred (C5, intersection-union). Simultánne hranice sú len informácia.

## Hlavné zistenia

1. **Ochrana platí aj za krokom 4.**
   - Žiadny svet bez výhody v B neprešiel do 🟡.
   - Kde sa zastavili (podmienená vzorka):
     - náhodné maximá a režimová výhoda: plató;
     - korelované varianty, nulová čistá výhoda, autokorelácia a GARCH: WF;
     - široké plató len v L a dočasná výhoda: **trezor** (74 a 54 z 80).
2. **Ochranu pri výhode, ktorá v B zmizne, nesie len trezor.**
   - Pri `diag` jej WF prepustí 92 % (široké plató) a 68 % (dočasná výhoda).
   - Trezor ich zastaví spoľahlivo: medián t −0,7 a −0,65 pri prahu t_req 3,77. V týchto svetoch je výhoda v B presne nulová.
   - **Čiastočný pokles výhody nebol testovaný.** Patrí do plánovaného experimentu „postupná degradácia“.
3. **Sila pri PF 1,50 je 49 %, nie 57 % ako v pilote.**
   - Rozdiel 8 b. b. je optimistické skreslenie výberu víťaza z 24 variantov.
   - Produkcia má 25,4 % (pilot 27 %).
   - **Párovo K8 · diag proti produkcii: +23,7 b. b. (+19,6 až +27,6)**, McNemar p = 2·10⁻²⁸.
   - Pri PF 1,30 je to +3,4 b. b. (+1,8 až +5,2).
4. **Silu obmedzuje trezor.** Podmienená úspešnosť trezoru je pri PF 1,50 67 %, pri PF 1,30 12 %. WF prepustí 74 % a 48 %. Bez zmeny prahu trezoru 80 % nedosiahne žiadny variant WF.
5. **Dĺžka histórie (PF 1,50, 300 obchodov za rok):**

   | trh | produkcia | K8 · diag |
   |---|---|---|
   | ES | 0 % | 97 % |
   | 6E | 13 % | 72 % |
   | BTC | 29 % | 44 % |
   | MGC | 39 % | 43 % |

   Pri krátkom L (MGC, BTC) obmedzuje silu najmä trezor a WF s malými oknami.
6. **K8 proti K4 (exploratívne, verdikt ani kandidáta nemení):**
   - na referenciách sa nelíšia:
     - PF 1,50: +0,8 b. b. (−2,4 až +4,0);
     - PF 1,30: +0,6 b. b. (−0,9 až +2,3);
   - **K4 · diag je lepší na krátkej histórii a pri režimovom filtri:**
     - MGC: K8 −11 b. b. (−20 až −1,6), p = 0,035;
     - `runi`: K8 −11 b. b. (−19 až −2,9), p = 0,013;
   - príčina sú malé okná: MGC má pri K8 najmenšie okno 29 obchodov, `runi` 0 obchodov v niektorom okne;
   - rozpočet 75 epoch na okno (K8b75) nemení nič podstatné (+1,0 b. b., p = 0,64).
   - **Nie je to dôvod meniť kandidáta dodatočne.** Je to podnet na samostatný experiment s novými seedmi.
7. **Skutočnú režimovú výhodu (`rtrue`) neschváli žiadny variant (0 / 100).**
   - Plató zastaví 50 svetov, krok 4 45.
   - Okná WF majú v režime vysokej volatility 0 obchodov.
   - Patrí do plánovaného experimentu „režimové stratégie“.
8. **Pri scenároch s 300 obchodmi na L** majú okná K8 len 14–20 obchodov a 8 z 8 okien je pod 30. Tieto scenáre sú nuly, takže to ochranu neoslabuje. Pri skutočnej stratégii s takým počtom obchodov by však WF K8 nebolo spoľahlivé.

## Ako sa počítali intervaly pri adaptívnom vzorkovaní

- **Pevná vzorka:** každá skupina má vopred stanovený počet prvých seedov.
  - Pri náročných nulách je to predpona (GARCH 2 700).
  - Z nej sa počíta nepodmienené FP, kumulatívne podiely krokov a dôvody zamietnutia.
  - n nezávisí od priebehu, takže presný Clopper–Pearsonov interval je platný.
- **Podmienená vzorka:** prvých 80 svetov v poradí seedu, ktoré prejdú krokom 4.
  - O zaradení rozhoduje len krok 4, ktorý je spoločný pre všetky varianty, a poradie seedu, nie výsledok krokov 5–8.
  - Svety sú nezávislé, takže je to i. i. d. vzorka pevnej veľkosti 80 z podmieneného rozdelenia a binomický interval je platný.
- **Predĺženie** (ďalšie dávky do stropu) by vstupovalo len do podmienenej vzorky a do počtu „spolu“, nikdy do intervalu s adaptívnym n.
  - V tomto behu sa nepoužilo: všetky druhy mali ≥ 80 prechodov v predpone (GARCH 121 z 2 700).
- **Agregát** je rovnomerne vážená zmes deviatich druhov po 80 svetoch.
  - Pri rôznych p druhov je počet falošných Poissonovo-binomický.
  - Podľa Hoeffdinga (1956, veta 4) je pri c ≤ n·p̄ − 1 (tu c ≤ 6 pri limite 1 %) binomická horná hranica konzervatívna.
- **Individuálne a simultánne intervaly:**
  - Individuálne sú presné 95 %. Na nich stojí rozhodnutie, ktoré musí splniť H1–H4 naraz (intersection-union).
  - Simultánne sú Bonferroni cez 21 intervalov ochrany.
  - Kritérium má tri stavy: splnené (horná hranica < limit), preukázane prekročené (dolná hranica > limit), nepreukázané.
- **Párové porovnania:** presný McNemar a Newcombe (metóda 10).
- **MCSE** je √(p(1 − p) / n).

## Nemennosť kódu a vstupov počas behu

- **Kód:**
  - Beh išiel z oddeleného git worktree na commite `218906dd8`. Automatický pull hlavného klonu (5:30, agent webapp) ho nemohol zmeniť.
  - Odtlačok obsahu všetkých `*.py` a `*.cs` v `tester/` a `tradebot/` je `c15d32e90fc39b62`. Je rovnaký na začiatku, pred každým kolom aj na konci a je zapísaný v každom zo 6 730 riadkov.
- **Vstupy:**

  | súbor | sha256 | poznámka |
  |---|---|---|
  | `vaults.json` | `d00f4888…` | ten istý ako v ALT2, register sa medzitým nezmenil |
  | `calibration.json` | `6a0b51cb…` | kópia z ALT2 |

  Trezor sveta sa počítal len zo snapshotu.
- **Štart bol podmienený:**
  - metodika a `tester/calibration` commitnuté a čisté;
  - zákaz `--limit`;
  - odmietnutie pokračovania pri inom odtlačku.
- **Priebeh:** jedno spustenie, nebolo prerušené. Koncový záznam má `isolation_ok: true`.
- **Živý register** (hash `a8f72ae5…`) sa počas behu nezmenil a výpočty ho aj tak nečítali.

## Nezávislosť nových seedov

| čo | rozsah |
|---|---|
| pilot alt1 a alt2 | seedy 0–99, optimalizátor 0–123 |
| rezerva stage `confirm` | 1 000 000+ |
| potvrdenie | 2 000 000 + index skupiny · 100 000 + i, najviac ≈ 4 200 000 |
| optimalizátor (krok 4 a okná WF) | seed + i, i < 24 |
| nezávislé vzorky kalibrácie | 9 000 000 001 a 9 000 000 002 |

- Žiadne prekrytie s pilotom ani s rezervou `confirm`. Rozsahy skupín sa navzájom neprekrývajú.
- Svet je funkciou sha256 (scenár, seed). Plán (`confirm_alt.plan`) overil 6 730 unikátnych seedov ≥ 2 000 000.
- Seedy ani výsledky potvrdenia sa nepoužili pri výbere kandidáta.

## Kontroly A → B → C

**A: 6 závažných problémov**, všetky odstránené pred behom:
1. Odtlačok kódu podľa HEAD → hash obsahu a štart len pri commitnutom a čistom kóde.
2. Izolácia overená len v jednom spustení → odtlačok v každom riadku, odmietnutie pokračovania, kontrola všetkých spustení, zákaz `--limit`.
3. `calibration.json` sa nekopíroval ani nehašoval → kópia a sha vo vstupoch.
4. Zlé poradie verdiktu → pevné poradie 1–6.
5. Naivné intervaly na adaptívnych vzorkách → len pevná a podmienená vzorka.
6. Nekonečné doplňovanie po chybe → strop 1 %.

A mala aj 6 menších námietok, všetky opravené:
- stav druhu pri neúplnej vzorke;
- seedy kolidovali s rezervou stage `confirm` (posun na 2 000 000);
- GARCH H4;
- test skorého konca a artefakt overenia;
- chýbajúce metriky;
- `rfake` s pravdou v B > 0.

**B: bez štatistického blokéra**, 2 vážne zistenia:
- pull počas behu → worktree a kontrola pred každým kolom;
- koncový záznam pri prerušení → zápis vo `finally`.

Plus 7 menších, všetky opravené:
- pravidlo „nepreukázané“ podľa plného n;
- počítanie chýb;
- cesta k `calibration.json` v dokumente;
- dôvody zamietnutia aj na podmienenej vzorke;
- MCSE;
- odmietnutie neznámeho odtlačku;
- znenie verdiktu pri cieli 80 %.

**C: schválené bez blokéra.** Podmienka bola premenná `TRADEBOT_CALIBRATION_WORK` a spustenie z worktree, obe splnené.

Menšie výhrady, evidované:
- natvrdo zabitý beh by izoláciu konzervatívne zneplatnil (nenastalo);
- `_isolation` nemá jednotkový test;
- okrajové prípady počítania chýb (chyby neboli).

Podrobne v 05, časť „Kontrola A → B → C“.

## Čas a zdroje

| | |
|---|---|
| beh | 17:19:10 – 18:42:34, **83,4 min** |
| kolá | 1 (predĺženie nebolo treba) |
| výpočet | **8,31 h jadra**, 6 procesov na Mac mini (10 jadier) |
| využitie procesov | ≈ 100 % (8,31 h / (6 × 1,39 h)) |
| svetov | 6 730, medián 1–15 s podľa scenára |

- Skorý koniec ušetril výpočet pri 4 124 svetoch, ktoré neprešli krokom 4, z toho 2 579 GARCH.
- Hub, srvprimary ani produkčná infraštruktúra sa nepoužili a nemenili.
- Webapp sa reštartoval len po pulle pred štartom (221 stratégií overených).

## Odporúčanie ďalšieho postupu (nič sa nespúšťa bez schválenia)

1. **Kandidát `prod · K8 · diag`** má potvrdenú ochranu, ale nie cieľovú silu. O zmene produkčnej smernice rozhoduje používateľ. Pred nasadením je podmienkou overenie na nových mechanizmoch generovania dát, ako požaduje používateľ.
2. **Ďalšie experimenty podľa plánu používateľa, s návrhom poradia:**
   1. kalibrácia trezoru, ktorý je hlavné obmedzenie sily;
   2. postupná degradácia výhody (PF 1,50 → 0,80), lebo pri `diag` ochranu nesie len trezor;
   3. maximálna dosiahnuteľná sila pri aktuálnych prahoch;
   4. veľkosť validačnej vzorky;
   5. krok 4;
   6. GARCH a autokorelácia;
   7. režimové stratégie s nedostatkom obchodov vo WF;
   8. nové mechanizmy generovania dát.
3. **K4 proti K8** zaradiť do experimentu o veľkosti okien WF. K4 · diag bol na MGC a `runi` o 11 b. b. lepší, inde rovnaký. Je to exploratívny nález, nie dôvod dodatočne meniť kandidáta.
