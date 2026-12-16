# 37 — Metodika E3-A a E3-B: sila a ochrana podľa počtu obchodov, PF a trhu s rozdielnou históriou (16. 12. 2026)

**Stav:**
- Registrovaná pred behom, schválená pokynmi zo 16. 12. 2026. Spustí sa po kontrole A → B → C a commite tohto
  dokumentu, kódu (`tester/calibration/e3.py`, stage `e3` v `cli.py`, `seedcheck.py`) a reportu (`38_e3_report.py`).
- Verzia 2 po kontrole A a doplňujúcom pokyne používateľa (prehľad v § 12).
- Vychádza z návrhu [21_METODIKA_E3.md](21_METODIKA_E3.md), ktorý ostáva ako pozadie. Pri rozpore platí tento
  dokument.
- Produkčné prahy, WF, trezor, stratégie, register, hub ani chránené dáta sa nemenia. Výsledky sú vývojové.
- **E3-C, E5, E4 ani E1R-X sa nespúšťajú.**

## 1. Otázky

| | otázka | typ |
|---|---|---|
| H3a | pri akom N a PF dosiahne proces silu 50 / 60 / 70 / 80 / 90 % (bod aj štatisticky potvrdené) | mapa |
| H3b | ktorý krok je pri danom N limitujúci (zamietajúci krok a dôvody) | mapa |
| **H3c** | ochrana pri PF 1,00: FP < 1 % pri každom N | **test** |
| H3d | porovnanie dvoch trhov s rozdielnou históriou (E3-B) | mapa, nie kauzálny odhad |
| H3g | klasifikácia výsledku do štyroch stavov (§ 6) | mapa |
| H3h | preklad na TF 2m–4h a praktická tabuľka potrebnej histórie (§ 8, § 9) | odvodené |

Rozhodovacie pravidlo má len **H3c**. Ostatné sú odhady s intervalmi a Monte Carlo neistotou.

## 2. Svet a úloha (bez nových mechanizmov)

- **Svet E2 bez degradácie:** `e2.DegradedWorld` s úrovňou 1,50, teda κ = 1. Výhoda je stabilná na L, vo WF aj v B.
  - Úprava výhody je všade 1, prirážka nákladu 0 (overené kontrolou A).
  - Základ je scenár r150: **binárna** RR 1,5, náklad 0,0329 R. Mení sa len cieľový čistý PF optima `pf` a počet
    obchodov optima na L `trades_L`, v E3-B aj trh.
- **Iné rodiny výsledkov** (GARCH, režimy) `DegradedWorld` nepodporuje: `_outcome` je binárny vzorec (kontrola A, B1).
  Citlivosť na rodinu preto **nie je v E3-A** a presúva sa do E3-C. Vplyv rodiny na trezor ukázal E1
  (1,3–3,5× viac N).
- **Úloha je nezmenený `e2.run_job`:**
  - krok 4, krok 5, WF prod (K 4) a K8 (tvrdá aj diag. stabilita), krok 9, krok 8;
  - populačná pravda kandidáta (L, WF, B) a realizovaný PF.
- **Doplnky `e3.run_job`** (len čítanie toho istého deterministického sveta):
  - počty kandidáta: obchody L, B, WF OOS (súčet a najmenší kúsok);
  - **IS = obchody kandidáta v prvom učiacom bloku WF** (prvých 18 mesiacov L pri MNQ, 24 pri 6E). Rozdiel L − OOS
    by miešal kandidáta s preladenými parametrami WF (V6);
  - dni a mesiace s obchodom, obchody za rok, n_eff na L a v B (`alternatives.n_eff`);
  - 95 % interval PF z blokového bootstrapu po mesiacoch (2 000 replikácií) na L a v B;
  - príznaky kroku 4: obchody za rok na L (`years_ok`), PF ≥ 1,25, podiel rokov v pluse.
- **Kalibrácia amplitúdy** pre každý scenár (PF, N, trh) existujúcim `world.calibrate`:
  - bisekcia na 10⁶ obchodoch so seedom `CALIBRATION_SAMPLE_SEED`, overenie na nezávislej vzorke `VERIFY_SAMPLE_SEED`,
    rovnako ako vo všetkých predchádzajúcich fázach;
  - deterministická (r150 dáva presne amplitúdu potvrdenia);
  - **beh sa nespustí**, ak overený PF optima na L **alebo** v B je mimo ± 0,02 od cieľa;
  - **sha `calibration.json` je potom súčasťou snapshotu vstupov** (stráži sa v každom kole a je v každom riadku).
- Report navyše overí populačný PF optima v B na svetoch behu (medián po bunkách, tolerancia 0,03).

## 3. Rozsah (pevný)

| časť | trh | N (cieľ: obchody optima na L) | PF optima | svetov na bunku | svetov |
|---|---|---|---|---|---|
| **E3-A** | MNQ (L 3,41 r., B 2,92 r., WF 18/6) | 50 · 100 · 150 · 200 · 300 · 500 · 750 · 1 000 · 1 500 · 2 000 · 3 000 | 1,00 · 1,10 · 1,20 · **1,22** · 1,30 · 1,40 · **1,42** · 1,50 · 1,75 · 2,00 | 400 pri PF 1,00; **800** v bunke N 1 000 / PF 1,50 (zhoda s E2); inak 100 | 15 000 |
| **E3-B**, rovnaké N | 6E (L 5,74 r., B 3,92 r., WF 24/6) | 150 · 500 · 1 500 | 1,00 · 1,30 · 1,50 | 400 / 100 | 1 800 |
| **E3-B**, rovnaká frekvencia | 6E | 250 · 840 · 2 520 (frekvencia MNQ pri 150 / 500 / 1 500) | 1,00 · 1,30 · 1,50 | 400 / 100 | 1 800 |
| **spolu** | | | | | **18 600** |

- PF 1,22 a 1,42 sú v jadre kvôli nadväznosti na E0 a E1.
- **Primárne výsledky sú podľa cieľového N** (návrhová premenná). Kandidát vybraný hľadaním má menej obchodov:
  - pri jednej pozícii naraz;
  - pri inej konfigurácii ako optimum (dym: cieľ 3 000 → 1 686–1 783, 500 → 449).
  - Report uvádza rozdelenie pomeru **N kandidáta / N optima** (medián, kvartily, p1, p5, p95, p99) a samostatnú
    **diagnostickú** mapu podľa skutočného N (§ 5).
- **Seedy:** skalárne ako E2, 4 300 000 + bunka · 1 000 + svet, teda 4 300 000 – 4 427 099.
  - `e3.plan()` odmietne duplicitu aj prekročenie 4 499 999.
  - **Predštartová kontrola** `seedcheck.preflight` overí rozsah fázy, prekrytie so skutočne použitými seedmi iných
    fáz a rozsahy dymových a zapečatených seedov podľa centrálneho registra `tester/calibration/seed_registry.json`
    ([40_AUDIT_SEEDOV.md](40_AUDIT_SEEDOV.md)).
  - Blok 3 800 000 – 4 200 099, ktorý navrhoval dokument 21, už použili confirm_alt a E0. E5 dostáva 4 500 000+,
    E4 4 700 000+.
- **Dymové a technické testy** len 4 900 000 – 4 999 999.
- **Kalibračné vzorky** 9 000 000 001 a 9 000 000 002 číselne ležia v zapečatenom rozsahu 10 000 000+. Je to
  **historická výnimka** od prvej fázy, v inej doméne hashu („sample“). Na finálne potvrdenie sa tieto dve hodnoty
  nepoužijú.
- **Čas:** 0,6–9,5 s na svet, ≈ 21 h CPU, ≈ 4 h pri 6 procesoch, k tomu kalibrácia 128 scenárov × 15–22 s (≈ 13 min pri 6 procesoch).
- **Pamäť** ≈ 1,1–1,3 GB na proces. Pred štartom sa overí `memory_pressure`. Pri nedostatku pamäte pobeží
  5 procesov.

## 4. Čo sa zapíše a uvedie po bunkách (všetky časti)

Mediány svetov s kandidátom:
- cieľový PF optima a **overený** populačný PF optima v B;
- populačný PF kandidáta na L a v B, realizovaný PF na L a v B;
- obchody L, IS (prvé učenie), WF OOS (súčet a najmenší kúsok), trezor, **medián súčtu L + B**;
- n_eff na L a v B, dni a mesiace s obchodom, obchody za rok na L a v B;
- podiel svetov s kandidátom.

## 5. Mapy sily (H3a) a cieľová sila

**Procesy** (sila = podiel úspechu medzi svetmi s daným PF optima):

| mapa | definícia |
|---|---|
| celý proces · produkcia | k4 ∧ k5 ∧ WF prod ∧ k9 ∧ k8 (nepodmienene, vrátane kroku 4) |
| celý proces · K8 · diag | k4 ∧ k5 ∧ WF K8 diag ∧ k9 ∧ k8 |
| produkčná smernica po kroku 4 | k5 ∧ WF prod ∧ k9 ∧ k8 \| k4 |
| samotný WF · produkcia a · K8 · diag | WF \| kandidát existuje |
| samotný trezor | k8 \| kandidát existuje |
| celý proces bez WF | k4 ∧ k5 ∧ k9 ∧ k8 |

- **Proces s výnimkou 20 obchodov za rok sa nemeria** (kontrola A, B3). Produkcia pri výnimke hľadá s min. 20 obchodmi
  a zvyšuje t_req o 0,5, čo by bola nová vetva úlohy. Ide do E3-C.
- V každej bunke sila, CP 95 % a MCSE.
- **Cieľová sila 50 / 60 / 70 / 80 / 90 %** pre každý PF > 1,00 a každý proces:
  - **bod N\***: najmenšie N mriežky, pri ktorom izotonicky (neklesajúco v N) vyhladená sila ≥ cieľ;
  - **interval:** 2,5–97,5 % percentil N\* z bootstrapu svetov v bunkách. Je to jedna sada 1 000 replikácií na proces
    a PF pre všetky ciele; nedosiahnutie = +∞;
  - **Monte Carlo neistota:** podiel replikácií bez dosiahnutia do 3 000 a medzikvartilové rozpätie N\* v replikáciách
    (chyba z konečného počtu svetov);
  - **štatisticky potvrdené:** najmenšie N, od ktorého je dolná CP hranica ≥ cieľ pri tomto aj všetkých väčších N.
    Je to jednotlivo pri každom N, nie simultánne cez 11 N;
  - **nedosiahnuté v rozsahu 50–3 000** sa uvedie ako také. **Neextrapoluje sa.** Extrapolácia by vyžadovala explicitný
    model a samostatné schválenie.
- **Diagnostická mapa podľa skutočného N kandidáta:**
  - svety s kandidátom zatriedené k najbližšiemu N mriežky;
  - **označená ako diagnostická.** Skutočné N je výsledok hľadania a súvisí s vybranou konfiguráciou a jej výhodou,
    takže triedenie podľa neho môže vytvárať výberové skreslenie;
  - rozhodujú mapy podľa cieľového N.

## 6. Klasifikácia výsledku produkčnej cesty (H3g, vopred)

**Zamietajúci krok** = prvý neúspešný v poradí 4 → 5 → 6 → 9 → 8. **Minimum vzorky** sa hodnotí pre ten krok (V1):

| krok | minimum vzorky |
|---|---|
| 4 | hľadanie má víťaza (≥ 50 obchodov v okne) a obchody za rok na L ≥ 50 |
| 5, 9 | obchody za rok na L ≥ 50 |
| 6 | najmenší OOS kúsok WF ≥ 10 obchodov |
| 8 | trezor ≥ 150 obchodov (inak ⏳) |

| stav | podmienka |
|---|---|
| **výhoda preukázaná** | 🟡: prešla celá produkčná cesta |
| **preukázaná absencia kladnej výhody** | zamietnuté, minimum zamietajúceho kroku splnené, horná 95 % hranica PF z jeho dát ≤ 1,00 |
| **preukázaná absencia ekonomicky dostatočnej výhody** | to isté, horná hranica v (1,00; 1,10] (1,10 = produkčné minimum PF trezoru) |
| **nedostatok vzorky** | zamietnuté a minimum zamietajúceho kroku nesplnené |
| **nerozhodnuté** | zamietnuté, minimum splnené, horná hranica PF > 1,10 |

- **Dáta zamietajúceho kroku:** L pri krokoch 4–6 a 9, B pri kroku 8.
- **Nesplnenie významnosti samo nie je dôkaz absencie výhody.** Absencia sa vyhlási len pri hornej hranici intervalu
  PF pod vopred určenou hranicou.
- **Diagnostika chyby merania:** medzi zamietnutými svetmi, ktorých kandidát má v dátach zamietajúceho kroku
  populačný PF ≥ 1,10, sa uvedie podiel „preukázanej absencie“ (očakávané ≤ 2,5 %). Na L sú dáta vybraného kandidáta
  nadhodnotené proti jeho populačnej pravde (realizovaný PF po výbere), horná hranica je tam vyššia a absencia sa
  vyhlasuje zdržanlivo. Nízka chyba na L je dôsledok výberu a neprenáša sa na nezávislé dáta.
- **Dôvody zamietnutia sa evidujú zvlášť** a môžu sa prekrývať:
  - krok 4: bez víťaza, obchody za rok, PF < 1,25, roky v pluse;
  - robustnosť: plató, režim volatility;
  - stabilita WF;
  - **náklady** (dvojitý poplatok, krok 9);
  - **prevádzkové riziko** (oneskorenie vstupu, krok 9);
  - trezor: vzorka < 150, alebo štatistika / PF / roky.
- Pri zamietnutí pre náklady je interval PF z bežného nákladu. Klasifikácia teda ukazuje výhodu pri bežnom náklade,
  dôvod „náklady“ sa uvádza zvlášť.

## 7. Ochrana (H3c) a platnosť

- **H3c:**
  - pri každom N, PF 1,00 a 400 svetoch je 0 FP → horná CP 0,92 % → „< 1 % splnené“;
  - ≥ 1 FP → preukázane prekročené (dolná > 1 %) alebo nerozhodnuté;
  - **ak má kandidáta menej ako 50 % svetov a FP je 0, výsledok je „netestované“.** Svet bez kandidáta FP nemôže
    mať, takže 0 FP tam nie je test (V7). Pri ≥ 1 FP sa bunka vyhodnotí ako vyššie. Podiel svetov s kandidátom sa
    uvádza;
  - simultánne cez 11 N je to len orientačné;
  - produkcia aj K8 · diag, bez WF a bez trezoru ako diagnostika.
- **Platnosť (vopred):**
  - zhoda s E2: bunka N 1 000 / PF 1,50 / MNQ (800 svetov) je ten istý svet r150 ako bunky T 1,50 E2 (1 600 svetov);
  - **platné, ak 95 % Newcombov interval rozdielu 🟡 K8 · diag leží celý v (−10; +10) b. b.** Pri rovnakej
    pravdepodobnosti ≈ 49 % je to splnené s pravdepodobnosťou ≈ 99 % (B2);
  - kalibrácia v tolerancii 0,02 na L aj v B (inak sa beh nespustí);
  - populačný PF optima v B na svetoch behu v tolerancii 0,03;
  - beh: izolácia, jeden odtlačok, jedny vstupy, trvalé chyby a chýbajúce ≤ 0,1 % plánu;
  - **pri neplatnosti sa mapy vykladajú len ako orientačné.**

## 8. E3-B: porovnanie dvoch trhov s rozdielnou históriou

- Porovnanie 6E s MNQ je **porovnanie dvoch trhov s rozdielnou históriou, nie izolovaný kauzálny vplyv dĺžky histórie.**
- Súčasne sa mení:
  - trh, kalendár, dĺžka L aj B;
  - pomer B/L (0,68 proti 0,86);
  - WF (24/6 proti 18/6);
  - t_req trezoru (3,786 proti 3,768);
  - pri rovnakom N aj frekvencia (6E 1,68× nižšia). Preto sú aj bunky s rovnakou frekvenciou.
- MGC a ES majú trezor pred L (obdobie po trezore by sa prekrývalo s L), preto sa nepoužijú.
- **Do E3-C sa zaraďuje kontrolovaný experiment** s rôznymi dĺžkami histórie pri rovnakom generátore a ostatných
  porovnateľných podmienkach: syntetický kalendár s rovnakým WF, pomerom B/L, frekvenciou a prahom, mení sa len dĺžka.

## 9. Preklad na timeframe (H3h)

- **TF:** 2m, 3m, 5m, 10m, 15m, 20m, 30m, 45m, 1h, 2h, 3h, 4h.
- **Empirické** vlastnosti z diagnostiky L ([15](15_L_DIAGNOSTIKA.md)) pre TF s hypotézami v registri (3m, 5m, 15m,
  30m, 1h, 4h; 1m ako opora):
  - obchody za rok (medián a p10), držanie, overnight, spoločné dni, n_eff / n;
  - **30m má len 3 hypotézy** a je tak označené.
- **TF bez zastúpenia** (2m, 10m, 20m, 45m, 2h, 3h) sa uvádzajú ako **interval medzi susednými empirickými TF**
  a sú označené „modelované“. Frekvencia sa **neodvodzuje z dĺžky sviečky** (V9).
- **N na L po trhoch** (MNQ, 6E, ES) = obchody za rok × dĺžka L. Sila sa priradí cez cieľové N, ktorého medián
  skutočného N kandidáta je najbližší (prevod skutočné → cieľové N, V3).
- **Patrí do E3-C** a tu sa nemeria (zdokumentované, neblokuje):
  - vplyv držania, overnight, časového zhlukovania a spoločných dní na n_eff a veľkosť t;
  - rozdiely nákladov a sklzu podľa TF (fill v2 má náklad v tickoch, v R rastie pri menšom stope);
  - rodiny výsledkov (GARCH, režimy);
  - výnimka 20 obchodov za rok;
  - kontrolovaná dĺžka histórie.

## 10. Praktická tabuľka potrebnej histórie

Pre frekvencie 1 mesačne, 2 mesačne, 1 týždenne, 2 týždenne, 1 denne, 2 denne, 5 denne a 10 denne a cieľ 80 % sily
(celý proces, PF 1,30 a 1,50) sa uvedie:
- **prevod cez skutočné obchody kandidáta pri N\*** (medián § 4), nie cez cieľové N (V3);
- **vývoj (L):** roky = obchody na L / frekvencia;
- **produkčné minimá (V4):**
  - ≥ 50 obchodov v každom roku L (krok 4), uvedené ako pravdepodobnosť pri Poissonovi pre 3 roky L, „nie“ pri < 80 % (kontrola B);
  - WF: 18 mesiacov prvého učenia + aspoň 2 OOS kúsky po 6 mesiacov (≥ 2,5 roka L);
  - pravdepodobnosť, že najmenší zo 4 OOS kúskov bude mať < 10 obchodov (Poisson, kúsky po 6 mesiacov; posledný
    kúsok MNQ má 5 mesiacov, odhad je preto mierne optimistický). Priemer 10 na kúsok nestačí;
  - trezor ≥ 150 obchodov a dĺžka ≥ max(2 r., 30 % L + B) (`register.vault_length_ok`);
- **nezávislá validácia (trezor):** roky = obchody kandidáta v B pri N\* / frekvencia;
- porovnanie s dostupnou históriou trhov a označenie kombinácií, ktoré **nemožno spoľahlivo vyhodnotiť**.
- Ak cieľ v rozsahu nie je dosiahnutý, tabuľka to uvedie bez extrapolácie.

## 11. Izolácia, reprodukovateľnosť, výstupy

- Izolovaná stage `e3`:
  - commitnutá metodika, kód a report, čistý `tester/calibration`;
  - odtlačok kódu a vstupov v každom riadku;
  - snapshot `vaults.json` potvrdenia (ten istý ako E2) a sha `calibration.json`;
  - predštartová kontrola seedov;
  - bez `--limit`, pokračovanie len s tým istým odtlačkom.
- **Beh v samostatnom worktree** na commite registrácie, 6 procesov na Mac mini, hub sa nepoužije. Príkaz (z worktree):
  `TRADEBOT_CALIBRATION_WORK=/Users/martin/IBS/tester/calibration_work OMP_NUM_THREADS=1 nice /Users/martin/IBS/.venv/bin/python -m tester.calibration run --stage e3 --jobs 6`
- Rezervované dáta pre finálne potvrdenie (seedy 10 000 000+ okrem historickej kalibračnej výnimky, nové generátory)
  sa nepoužijú.
- Výstupy:
  - `tester/calibration_work/e3/`;
  - report `38_E3_report.md` a `38_E3_cells.json`, výklad `39_E3.md`;
  - riadok v [EXPERIMENTY.md](EXPERIMENTY.md).

## 12. Kontrola A a doplňujúci pokyn (verzia 1 → 2)

| nález | oprava |
|---|---|
| B1 rodiny garch a regime sa v `DegradedWorld` neuplatnia | citlivosť na rodinu vypustená, do E3-C; plán 18 600 |
| B2 kontrola zhody s E2 falošne neplatná | bunka 800 svetov, ekvivalencia ± 10 b. b. cez Newcombov interval |
| B3 výnimka 20/rok nezodpovedá produkcii | proces vypustený, do E3-C |
| V1 klasifikácia | minimum podľa zamietajúceho kroku, dôvody kroku 4, diagnostika chyby merania |
| V2 izolácia kalibrácie | tolerancia L aj B pred behom, sha v snapshote |
| V3 cieľové a skutočné N | prevod cez skutočné obchody kandidáta |
| V4 produkčné minimá | v praktickej tabuľke |
| V5 E3-B mieša frekvenciu | bunky 6E s rovnakou frekvenciou, výklad ako porovnanie trhov |
| V6 IS | prvý učiaci blok WF |
| V7 triviálne bunky | „netestované“ pri < 50 % svetov s kandidátom |
| V8 N\* | jedna sada replikácií, WF v cieľovej sile, definícia MC neistoty, potvrdenie nie simultánne |
| V9 preklad TF | N po trhoch, modelované TF ako interval, 30m označené |
| V10 pamäť | `memory_pressure` pred štartom |
| V11 seedy | register seedov, výnimka kalibračných vzoriek |
| V12 úplnosť výstupov | tabuľka pre všetky časti, overený PF optima, medián súčtu |
| V13 drobnosti | PF okna ako v produkcii (∞ bez strát) |
| pokyn 1 (E3-B) | § 8 |
| pokyn 2 (skutočné N) | § 3, § 5 |
