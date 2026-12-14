# 05 — Metodika nezávislého potvrdenia `prod · K8 · diag` (vopred, 14. 12. 2026)

**Schválené používateľom 14. 12. 2026** s doplneniami (GARCH, agregácia, simultánne intervaly, n_eff, technická kontrola). Commitnuté pred behom; počas behu sa nemení.
- Produkčná smernica, prahy kroku 4 ani trezoru sa nemenia.
- Trezory sa neotvárajú, živé obchodovanie sa nedotýka.

## A. Doplnková diagnostika ALT2 (z existujúcich dát, bez nového behu)

### A1. Intervaly so zohľadnením výberu z 24 variantov

Wilson, Bonferroni z = 3,08:

| variant | PF 1,50 / 1 000 | PF 1,30 / 1 000 |
|---|---|---|
| produkcia | 27 % (16–42) | 1 % (0–10) |
| `prod · prod · diag` | 49 % (34–64) | 3 % (1–14) |
| `prod · K4 · diag` | 54 % (39–68) | 4 % (1–15) |
| `prod · K8 · diag` | 57 % (42–71) | 4 % (1–15) |

Bonferroni rozšíri interval, ale **neodstráni optimistické skreslenie bodového odhadu víťaza** (winner's curse). To odstránia až nové seedy, preto sa potvrdzuje.

### A2. Párové porovnania na tých istých svetoch

Prvé číslo: počet svetov, ktoré schválil prvý variant a druhý nie. Druhé číslo: naopak. p je presný McNemarov test.

| scenár | produkcia proti K8 · diag | K4 · diag proti K8 · diag |
|---|---|---|
| PF 1,50 / 1 000 MNQ (n 100) | 3 / 33, p = 2·10⁻⁷ | 8 / 11, p = 0,65 |
| PF 1,30 / 1 000 MNQ (n 100) | 0 / 3, p = 0,25 | 0 / 0 |
| `runi` (n 40) | 0 / 10, p = 0,002 | 3 / 3, p = 1 |
| ES (n 20) | 0 / 19, p = 4·10⁻⁶ | 0 / 2 |
| 6E (n 20) | 0 / 15, p = 6·10⁻⁵ | 0 / 1 |
| MGC (n 20) | 2 / 3, p = 1 | 1 / 0 |
| BTC (n 20) | 1 / 5, p = 0,22 | 2 / 2 |

- Na žiadnej nule ani pri jednom z troch variantov nevzniklo nezhodné schválenie: 0 / 0.
- **Prínos K8 · diag oproti produkcii je štatisticky preukázaný.**
- **K4 a K8 sa nedajú rozlíšiť.** Rozdiel je +3 b. b., párový 95 % CI približne −6 až +12 b. b.
- Neznamená to rovnocennosť: ekvivalenciu ±5 b. b. pilot nepreukázal. K8 je vybrané len podľa vopred daného pravidla, nie preto, že by bolo dokázateľne lepšie.

### A3. Presné počty svetov

Sú v [04_PILOT_ALT2_report.md](04_PILOT_ALT2_report.md), stĺpec n v tabuľkách krokov:
- pôvodné nuly: 40 na scenár;
- náročné nuly a referencie: 100;
- `runi` a `rtrue`: 40;
- trhy ES, 6E, MGC a BTC: 20.

### A4. Rozpočet optimalizácie na okno

- V ALT2 má K8 37 epoch na okno (300 / 8), K4 75 a produkcia 75.
- Pilot alt1 meral K8 so 75 epochami na okno (`K8b75`):
  - pri `diag` sila bez zmeny (38 → 37 %);
  - pri tvrdej stabilite 9 → 15 %.
- Pri `diag` teda nižší rozpočet výsledok neskresľuje. Na nových seedoch sa to overí párovou diagnostickou vetvou (bod C3).

### A5. Porovnateľnosť OOS

Celkové OOS obdobie je pri všetkých schémach rovnaké (posledných 23, 45, 104, 14 a 19 mesiacov podľa trhu). Rovnaký je aj súčet OOS obchodov.

| trh | prod / K4 / K8 (medián) | očakávané |
|---|---|---|
| MNQ | 450 / 453 / 446 | 452 |
| MGC | 279 / 286 / 284 | 279 |
| ES | 2 091 / 2 088 / 2 081 | 2 098 |

Schémy sa líšia len tým, ako je obdobie rozdelené, nie dĺžkou ani počtom obchodov.

### A6. Malé okná na MGC

- Pri K8 má najmenšie okno 24–35 obchodov, v 13 z 20 svetov menej ako 30. Pri K4 má 51–70.
- Na 20 svetoch:
  - K8 schválilo 9, K4 10;
  - nezhodný je jeden svet: K8 ho zamietlo, lebo PF OOS bol 1,09, kým pri K4 1,31.
- Malé okná zvyšujú rozptyl PF OOS. Na MGC však nevzniklo ani falošné schválenie, ani systematická strata sily (45 % proti 50 %, n 20).
- **Výhrada ostáva:** pri L kratšom ako približne 3 roky má K8 okná pod 30 obchodov. Potvrdenie to zmeria na 100 svetoch MGC.


## B. Zafixovaný kandidát a izolácia

**Kandidát `prod · K8 · diag`:**
- produkčné plató;
- WF s pevne 8 rovnako dlhými OOS oknami a učením posledných 18 alebo 24 mesiacov, 300 / 8 = 37 epoch na okno;
- brána WF: PF OOS, WFE a kladné okná; stabilita parametrov sa len zapisuje;
- krok 4, odolnosť (9) a trezor (8) sú produkčné.

Počas potvrdenia sa nič neladí.

**Izolácia:**
- **Kód:** odtlačok = sha256 **obsahu** všetkých `*.py` a `*.cs` v `tester/` a `tradebot/` (sledované aj nesledované, bez registra a behov). Nezávisí od HEAD, takže ho commity automatu nezmenia.
  - Zapíše sa na začiatku a na konci každého spustenia a **do každého riadku** výsledkov.
  - Štart sa odmietne, ak `tester/calibration/` alebo tento dokument nie sú commitnuté a čisté, alebo ak existujúce riadky majú iný odtlačok kódu či vstupov.
  - `--limit` je zakázaný.
  - Pred každým kolom sa odtlačok kódu a vstupov spočíta znova. Pri zmene sa ďalšie kolo nespustí.
  - Koncový záznam spustenia sa zapíše aj pri prerušení (`interrupted`). Pokračovanie je povolené len s tým istým odtlačkom.
  - Ak sa odtlačok nedá spočítať (git), štart sa odmietne.
- **Spustenie z oddeleného git worktree** na zafixovanom commite. Na Mac mini sa repozitár sám aktualizuje: denne o 5:30 a cez agenta webapp. Pull do hlavného klonu tak beh nezmení.
  - Výsledky sa zapisujú do `tester/calibration_work/confirm_alt/` hlavného klonu (premenná `TRADEBOT_CALIBRATION_WORK`).
  - Snapshot `vaults.json` sa pred štartom skopíruje zo živého registra hlavného klonu.
  - Report hlási izoláciu OK, len ak má každé spustenie koncový záznam s izoláciou OK a celý experiment má jediný odtlačok.
- **Konfigurácia:** skupiny, seedy, predpony, dávky a stropy sú v kóde `tester/calibration/confirm_alt.py` (`GROUPS`), commitnutom s touto metodikou.
- **Register:** snapshot `vaults.json` do `tester/calibration_work/confirm_alt/inputs/` + sha256. Trezor sveta (k_eff, t_req) sa počíta len z neho. Commity automatu do živého registra beh neovplyvnia, len sa zapíšu.
- **Amplitúdy výhody:** `calibration.json` sa skopíruje z ALT2 do adresára experimentu (`calibration_work/confirm_alt/calibration.json`). Je to definícia scenára počítaná z nezávislej vzorky so seedom 9 000 000 001, nie zo svetov pilotu.
  - Jeho sha256 je súčasťou odtlačku vstupov.
  - Ak chýba, štart sa odmietne. Nikdy sa ticho neprepočíta.
- **Produkčný automat, webapp ani živé obchodovanie** sa nedotýkajú. Kalibrácia do registra nezapisuje.

**Nezávislosť seedov:**
- Svet je funkciou sha256 (scenár, seed).
- Optimalizátor dostáva seed kroku 4 a seed + i pre okno WF i < 24.
- Pilot alt1 a alt2 mal seedy 0–99, teda optimalizátor 0–123.
- Potvrdenie má seedy od **2 000 000**, každá skupina vlastný rozsah 100 000 (`SEED_BASE + index · 100 000 + i`).
  - Rozsah 1 000 000+ je rezervovaný pre stage `confirm`. Svet od nákladu nezávisí, takže by sa svety mohli zhodovať.
  - Rozsahy sa s pilotom, so stage `confirm` ani medzi sebou neprekrývajú.

## C. Rozsah, pravidlá zastavenia a váhy

### C1. Výpočet vzoriek

Intervaly sú presné Clopper–Pearsonove, obojstranné 95 %.

| požiadavka | potrebné |
|---|---|
| agregované podmienené FP < 1 % pri 0 falošných | 368 po kroku 4 |
| každý druh < 5 % pri 0 falošných | 72 po kroku 4 |
| sila 57 % ± 4 b. b. (presný CI) | 620 |
| nepodmienené FP pôvodných núl < 1 % | 368 |

Zvolené:
- 80 svetov po kroku 4 na druh (720 spolu);
- 625 svetov na referenciu;
- 420 pôvodných núl.

### C2. Skupiny (kód `confirm_alt.GROUPS`)

| skupina | scenár (ako ALT2) | pevná vzorka | dávka | strop |
|---|---|---|---|---|
| pôvodné nuly | bez výhody 600 / 1 000 / 2 000 obch., ES, MGC, `rnull` | 6 × 70 = 420 | — | — |
| náhodné maximá | bez výhody, 300 obch., Jaccard 0,3, 1 000 epoch | 190 | 95 | 570 |
| korelované varianty | bez výhody, 300 obch., 1 000 epoch | 300 | 150 | 900 |
| široké plató len v L | `nwide` 1,40 | 110 | 55 | 330 |
| dočasná výhoda | `lonly` 1,40 | 110 | 55 | 330 |
| 1. polovica L | `lpart` 1,40 | 140 | 70 | 420 |
| autokorelácia | `nacorr` | 500 | 250 | 1 500 |
| **GARCH** | bez výhody, GARCH(1,1) t(4) | **2 700** | 900 | **6 000** |
| režimová výhoda | `rfake` 1,40 | 170 | 85 | 510 |
| nulová čistá výhoda | stabilná 1,00, 300 obch. | 240 | 120 | 720 |
| referencie | stabilná PF 1,30 a 1,50 / 1 000 | 625 + 625 | — | — |
| dĺžka histórie | PF 1,50, 300 obch./rok na ES, 6E, MGC, BTC | 4 × 100 | — | — |
| režimy | `runi`, `rtrue` PF 1,50 / 1 000 | 2 × 100 | — | — |

- Plán so samotnými pevnými vzorkami má **6 730 svetov**. Pevné predpony náročných núl sú približne 1,25 × 80 / P(krok 4) z ALT2.
- Ak niektorý druh nemá v pevnej vzorke 80 prechodov krokom 4, predlžuje sa po dávkach až do stropu.
- Najväčší možný rozsah so všetkými stropmi je ≈ 13 550 svetov. Navýšenie v rámci stropov schválil používateľ.

### C3. Pravidlá zastavenia (vopred, deterministické)

- **Skupiny s pevným n** sa spočítajú celé, bez priebežného vyhodnotenia. Beh sa nezastaví predčasne ani pre úspech, ani pre neúspech.
- **Náročné nuly:**
  - Najprv sa spočíta pevná predpona.
  - Ak sú hotové všetky doterajšie seedy a prechodov krokom 4 je menej ako 80, pridá sa ďalšia dávka v poradí seedov. Pokračuje sa najviac do stropu.
  - Rozhoduje sa **len podľa kroku 4**, ktorý je spoločný pre všetky varianty a o krokoch 5–8 nič nehovorí. Výsledky schválení sa pri zastavovaní nečítajú.
  - Ak sa do stropu nenazbiera 80 prechodov, druh je **nerozhodnutý (nedostatočná vzorka)**.
- **Plán je funkcia hotových výsledkov** (`confirm_alt.plan`). Nezávisí od počtu procesov ani od poradia dokončenia.
- **Technická chyba:**
  - Úloha sa hneď zopakuje s tým istým seedom.
  - Ak zlyhá znova, vyradí sa a zapíše. Skupina s pevným n sa doplní ďalším seedom, najviac 1 % pevnej vzorky (aspoň 1). Ďalej sa nedopĺňa a skupina je technicky neplatná. Počítajú sa chyby v pevnej vzorke a jej doplnení, nie v predĺžení náročných núl. Pri deterministickej chybe tak beh neskončí v nekonečnej slučke.
  - Ak je trvalých chýb v skupine viac ako 1 %, výsledok je **technicky neplatný**.
  - Chyby nie sú zamietnutia.

### C4. Ktoré svety vstupujú do ktorej metriky

- **Nepodmienené FP druhu náročnej nuly:** len pevná predpona (pevné n). Svety z predĺženia sa do nepodmieneného intervalu **nezaraďujú**, lebo n by záviselo od priebehu a bežný binomický interval by nebol zdôvodnený.
- **Podmienené FP:** prvých 80 prechodov krokom 4 v poradí seedu. Môžu byť z predpony aj z predĺženia.
  - Svety sú nezávislé a o zaradení rozhoduje len krok 4 a poradie seedu.
  - Je to preto i. i. d. vzorka **pevnej veľkosti 80** z podmieneného rozdelenia „svet po kroku 4“ a binomický interval je platný.
- **Nepodmienené FP celého procesu:**
  1. dohromady cez pevné vzorky všetkých nulových svetov (420 + 4 460);
  2. priemer cez 15 nulových scenárov s rovnakou váhou.
  - Uvádza sa len v reporte.
- **GARCH:**
  - hlavná metrika je nepodmienené FP z pevných 2 700 svetov (pri 0 falošných horná hranica 0,14 %);
  - podmienené FP prvých 80 prechodov je samostatná kontrola krokov 5–8.

### C5. Agregácia, individuálne a simultánne intervaly

**Agregát:**
- Je to **rovnomerne vážená zmes deviatich druhov** náročných núl po kroku 4, 80 svetov na druh.
- Počet falošných K má Poissonovo-binomické rozdelenie (súčet binomických s rôznymi p druhov).
- **Platnosť intervalu:** podľa Hoeffdinga (1956, veta 4) pri pevnom n a priemere p̄ platí P(K ≤ c) ≤ P(Bin(n, p̄) ≤ c) pre c ≤ n·p̄ − 1. Pri limite p̄ = 1 % a n = 720 je n·p̄ = 7,2.
- Pre pozorovaných c ≤ 6 je teda binomická horná hranica konzervatívna. Ak je skutočná zmes na limite, pravdepodobnosť pozorovať taký malý počet je najviac taká ako pri binomickom rozdelení.
- Rozdielne p druhov preto interval agregátu nezneplatnia. Agregát však **nenahrádza** kritérium každého druhu, ktoré sa reportuje samostatne.

**Druhy intervalov:**
- **Individuálne:** presné 95 % pre každú metriku. Na nich stojí rozhodnutie.
- **Simultánne:** Bonferroni cez rodinu 21 intervalov ochrany (9 podmienených + agregát + 9 nepodmienených druhov + pôvodné nuly + celý proces), každý na hladine 1 − 0,05 / 21. Reportujú sa vedľa individuálnych.

**Globálne rozhodnutie:** ochrana je splnená, len ak naraz platí:
- H1: agregát má hornú hranicu < 1 %;
- H2: každý z 9 druhov má hornú hranicu < 5 %;
- H3: pôvodné nuly majú 0 falošných a hornú hranicu < 1 %;
- **H4: GARCH nepodmienene** (pevných 2 700 svetov) má hornú hranicu < 1 %. Je to hlavná metrika GARCH.

Ide o test typu intersection-union: pravdepodobnosť chybného „splnené“ je najviac 2,5 % (jednostranne) bez korekcie.

Jedno falošné schválenie v ktoromkoľvek druhu dáva pri 80 svetoch hornú hranicu 6,8 %, takže **individuálne kritérium nie je splnené**, aj keby agregát prešiel.

**Poradie vyhodnotenia ochrany:**
1. Ak niektoré kritérium je „preukázane prekročené“: **nesplnená — preukázané prekročenie**.
2. Inak, ak niektoré je „nepreukázané“: **nesplnená — nedostatočný dôkaz splnenia**. Patrí sem aj neúplná vzorka s toľkými falošnými, že limit by nesplnila ani plná vzorka.
3. Inak, ak je technicky neplatná skupina ochrany alebo izolácia: **nerozhodnutá — technická neplatnosť**.
4. Inak, ak je nerozhodnuté **len podmienené GARCH**: **splnená s výhradou**, ale len keď sú splnené H4, H3 aj všetky ostatné druhy a agregát nie je nesplnený. Celkový verdikt potom je nanajvýš „čiastočne potvrdené (GARCH podmienené nerozhodnuté)“.
5. Inak, ak je čokoľvek nerozhodnuté pre nedostatočnú vzorku: **nerozhodnutá**.
6. Inak: **splnená**.

**Kritérium s neúplnou vzorkou** (druh s menej ako 80 prechodmi do stropu, agregát pod 720, GARCH pod 2 700):
- „preukázane prekročené“, ak dolná hranica > 5 %;
- „nepreukázané“, ak ani pri plnej vzorke by pozorovaný počet falošných limit nesplnil (pri druhu: ≥ 1 falošné pri 80; pri agregáte a GARCH nepodmienene platí to isté pravidlo s ich plným n);
- inak „nerozhodnuté (nedostatočná vzorka)“.

**Adaptívne vzorky:** svety z predĺženia nie sú v žiadnom intervale. Kumulatívne podiely, intervaly, dôvody zamietnutia a párové porovnania sa počítajú z pevnej vzorky. Pri náročných nulách sa navyše počítajú z podmienenej vzorky (prvých 80). Predĺženie sa uvádza len ako počet.

**`rfake`:**
- Pri `rfake` (a teoreticky aj inde) môže mať kandidát po kroku 4 v B skutočnú kladnú hodnotu. Taký svet podľa definície z ALT2 nemôže byť falošným schválením a ostáva v menovateli.
- Report uvádza ich počet v každej podmienenej vzorke. Definícia sa kvôli tomu nemení.

**Tri stavy každého kritéria:**
- **splnené:** horná hranica < limit;
- **preukázane prekročené:** dolná hranica > limit;
- **nepreukázané:** inak. Znamená nedostatočný dôkaz splnenia, nie dôkaz prekročenia.

### C6. Varianty na tých istých svetoch

| variant | úloha |
|---|---|
| `prod · K8 · diag` | **primárny**, jediný, o ktorom sa rozhoduje |
| `prod · prod · hard` (produkcia) | párové porovnanie |
| `prod · K4 · diag` | párové porovnanie |
| `prod · K8b75 · diag` | diagnostika rozpočtu (75 epoch na okno) |

Sekundárne varianty verdikt ani výber nemenia. Reportujú sa exploratívne:
- presný McNemar;
- párový rozdiel s 95 % CI podľa Newcomba (metóda 10);
- „nevýznamné“ neznamená rovnocenné.

## D. Povinné metriky (pre každú skupinu)

1. Počet svetov: celkovo, pevná vzorka, predĺženie, trvalé chyby a zopakované úlohy po skupinách.
2. Počty po krokoch 4, 5, 6, 9 a 8 a v 🟡, s kumulatívnym aj podmieneným podielom.
3. **FP, FN a sila:**
   - presný 95 % CI, pri ochrane aj simultánny;
   - **Monte Carlo štandardná chyba** √(p(1 − p) / n) pri sile aj pri FP.
4. **Obchody:**
   - na L spolu a po rokoch L;
   - v oknách WF K8 (najmenšie, medián, počet okien pod 30) a podľa režimu v okne;
   - v trezore.
5. **Efektívny počet nezávislých pozorovaní** na L aj v trezore, a ρ₁:
   - n_eff = n / (1 + 2 Σ ρ_k), k = 1 … K, kde ρ_k je autokorelácia výsledkov obchodov v poradí uzavretia;
   - K je posledné oneskorenie pred prvým ρ_k ≤ 0, najviac 20;
   - záporná autokorelácia sa nezapočíta, takže n_eff ≤ n (konzervatívne);
   - funkcia `alternatives.n_eff`, test `test_n_eff_klesa_pri_autokorelacii`.
6. **Dôvody zamietnutia:**
   - prvý neúspešný krok, pri kroku 4 osobitne „bez víťaza“;
   - pri WF neúspešné kritériá (PF OOS, WFE, kladné okná);
   - pri trezore medián t a t_req.
7. Párové porovnania podľa C6.
8. Technické chyby a vyradené svety zvlášť.
9. Čas výpočtu (medián na svet po skupinách).

## E. Klasifikácia výsledku

| otázka | výsledok |
|---|---|
| ochrana pred falošnými schváleniami | splnená (H1, H2, H3) / nesplnená / nerozhodnutá |
| dosiahnutá sila | odhad, CI a MCSE pri PF 1,50 aj 1,30 |
| cieľ 80 % | splnený, ak dolná hranica CI ≥ 80 %; preukázane nesplnený, ak horná hranica < 80 %; inak nepreukázaný |
| nedostatočná vzorka | ak druh nemá 80 prechodov do stropu, alebo ak chýb > 1 % |

**Celkový verdikt:**
- **potvrdené:** ochrana splnená a cieľ 80 % splnený pri PF 1,50 aj 1,30;
- **čiastočne potvrdené:** ochrana splnená, sila pod cieľom;
- **nepotvrdené:** ochrana nesplnená;
- **nerozhodnuté:** nedostatočná vzorka alebo technická neplatnosť.

Cieľ 80 % sa nemení.

## F. Technická kontrola pred spustením

1. **Skorý koniec po neúspešnom kroku 4** (`alt_job(early_exit=True)`) a **reprodukovateľnosť pri inom počte procesov:**
   - 60 svetov ALT2 (30 s prechodom krokom 4 a 30 bez neho, náhodný výber so seedom 20261214) sa znovu spočítalo pri 3 procesoch so skorým koncom. ALT2 bežal pri 2 procesoch bez neho.
   - Rozhodnutia všetkých 24 variantov sú totožné (0 rozdielov).
   - Rovnaké sú aj PF a parametre kroku 4 a čísla krokov 5, 6, 8 a 9.
   - Výsledok je uložený v [05_overenie_skoreho_konca.json](05_overenie_skoreho_konca.json).
   - Test `test_skory_koniec_nemeni_rozhodnutie` pokrýva svet, ktorý krokom 4 prejde, aj svet, ktorý neprejde. Dva behy v jednom procese ukazujú, že medzi úlohami neostáva stav.
2. **Plán:** test `test_potvrdenie_plan_je_funkcia_kroku_4_a_poradia_seedu`. Overuje:
   - predĺženie len pri úplnej dávke;
   - strop;
   - podmienenú vzorku v poradí seedu;
   - doplnenie po chybe;
   - strop doplňovania po chybách;
   - unikátne seedy ≥ 2 000 000.
3. **Intervaly:** test `test_clopper_pearson_a_mcnemar`. Hraničné n = 368 a 72, McNemar a tri stavy.
4. Kontrola A → B → C (výsledok nižšie), `ruff`, testy kalibrácie.

## G. Výpočet

- Odhad je ≈ 7 h jadra so skorým koncom: krok 4 ≈ 1,3 s, celý svet so 4 schémami WF ≈ 6 s.
- **Hub kalibráciu nepodporuje.** Pozná len úlohy backtest, hyperopt, robust a smernica, nie kalibračné svety.
  - Rozšírenie by bola zmena platformy hubu a agentov počas behu produkčného automatu.
  - srvprimary beží v kontajneri s vypnutým `git pull`.
- Potvrdenie preto beží **lokálne na Mac mini so 6 procesmi** z 10 jadier. Automat beží na hube a webapp ostáva bez zmeny.
- Odhad trvania je ≈ 1,5 h.
- **Na počte procesov výsledok nezávisí** (časť F1, plán je funkcia hotových výsledkov). Prípadné rozdelenie na iné stroje by preto metodiku nezmenilo.

## H. Pripomienky (zapracované)

1. **385 svetov pri ±4 b. b.** platí len pri sile 80 %. Pri 57 % treba 620, preto sa použije 625 na referenciu.
2. **GARCH:** hlavné je nepodmienené FP z pevných 2 700 svetov. Podmienené je samostatná kontrola krokov 5–8, s predĺžením do 6 000 svetov.
3. **Nové seedy** potvrdzujú výsledok len pri tých istých mechanizmoch generovania. Pred nasadením smernice je potrebné overenie na nových mechanizmoch (požiadavka používateľa).
4. **K4 proti K8** je len sekundárne porovnanie a kandidáta nemení.

## Kontrola A → B → C (14. 12. 2026)

### A: 6 závažných a 6 menších námietok, všetky opravené

Závažné:
1. **Odtlačok kódu závisel od HEAD.** Commity automatu by beh zneplatnili a nesledované súbory by odtlačok nezachytil.
   - **Oprava:** hash obsahu kódu a štart len pri commitnutom a čistom kóde a metodike.
2. **Izolácia sa overovala len v rámci jedného spustenia.**
   - **Oprava:**
     - odtlačok v každom riadku;
     - odmietnutie pokračovania s iným odtlačkom;
     - report kontroluje všetky spustenia;
     - zákaz `--limit`.
3. **`calibration.json` sa nekopíroval ani nehašoval.**
   - **Oprava:** kópia z ALT2, sha vo vstupoch, odmietnutie, ak chýba.
4. **Zlé poradie verdiktu ochrany:** chýbajúca vzorka prebila preukázané zlyhanie.
   - **Oprava:** poradie 1–6 v C5.
5. **Naivné intervaly na adaptívne zastavených vzorkách.**
   - **Oprava:** intervaly len z pevnej predpony a podmienenej vzorky, predĺženie len ako počet.
6. **Nekonečné doplňovanie po deterministickej chybe.**
   - **Oprava:** strop 1 % pevnej vzorky a potom technická neplatnosť.

Menšie:
- stav druhu pri neúplnej vzorke;
- seedy kolidovali s rezervou stage `confirm` (posun na 2 000 000);
- nejasnosť pri GARCH (pridané H4);
- triviálny test skorého konca (pridaný svet, ktorý prejde krokom 4, a artefakt overenia);
- chýbajúce metriky (opakovania, MCSE, čas, „bez víťaza“, Newcombe);
- `rfake` s pravdou v B > 0 (počet sa reportuje).

### B: bez štatistického blokéra, 2 vážne a 7 menších zistení, všetky opravené

Vážne:
1. **Pull počas behu** (LaunchAgent o 5:30, agent webapp) by zmenil kód.
   - **Oprava:**
     - beh zo samostatného git worktree na zafixovanom commite;
     - kontrola odtlačku pred každým kolom.
2. **Koncový záznam sa pri prerušení nezapísal.**
   - **Oprava:** zápis v `finally` s príznakom `interrupted`.

Menšie:
- pravidlo „nepreukázané“ pri agregáte a GARCH sa riadi plným n;
- technická neplatnosť sa počíta len z pevnej vzorky a jej doplnenia;
- cesta k `calibration.json` v dokumente;
- dôvody zamietnutia aj na podmienenej vzorke;
- MCSE pri nepodmienenom FP a agregáte;
- dynamické n v Hoeffdingovom odseku;
- odmietnutie neznámeho odtlačku;
- znenie verdiktu pri cieli 80 %.

### C: schválené na spustenie

Bez blokéra. Body B overené ako opravené. Overené:
- importy sa vo worktree berú z worktree;
- trezor sa číta len zo snapshotu;
- všetkých 23 scenárov má kalibráciu;
- dokument súhlasí s kódom.

**Podmienka:** premenná `TRADEBOT_CALIBRATION_WORK`. `CALIBRATION_WORK` kód nečíta. Opravené v B.

**Menšie výhrady, ponechané a evidované:**
- Natvrdo zabitý beh (SIGKILL, výpadok prúdu) zanechá štart bez konca. Izolácia sa potom konzervatívne vyhodnotí ako neoverená. Stroj počas behu drží `caffeinate`.
- Snapshot trezoru je novší ako v ALT2. Zámerne platí aktuálny produkčný prah.
- Okrajové prípady počítania chýb v náročných nulách sú pri očakávanej nule chýb zanedbateľné.
- `_isolation` nemá jednotkový test. Overený bol skriptom kontroly C.
