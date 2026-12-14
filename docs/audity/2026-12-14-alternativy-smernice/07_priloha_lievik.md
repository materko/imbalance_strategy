# Príloha 07 — lievik krokov a dôvody zamietnutia (z dát confirm_alt, bez novej simulácie)

Vygenerované skriptom [07_lievik.py](07_lievik.py) z `tester/calibration_work/confirm_alt/runs.jsonl` (commit behu `218906dd8`). Variant `prod · K8 · diag`. Pevné vzorky; pri náročných nulách aj podmienená vzorka (prvých 80 po kroku 4).


#### referencia PF 1,50 / 1 000 (n = 625)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 625 | 623 | 2 | 99.7 (98.8–100.0) | 99.7 (98.8–100.0) | 0.3 |
| 5 plató | 623 | 623 | 0 | 100.0 (99.4–100.0) | 99.7 (98.8–100.0) | 0.0 |
| 6 WF (K8, diag) | 623 | 460 | 163 | 73.8 (70.2–77.2) | 73.6 (70.0–77.0) | 26.1 |
| 9 odolnosť | 460 | 460 | 0 | 100.0 (99.2–100.0) | 73.6 (70.0–77.0) | 0.0 |
| 8 trezor | 460 | 307 | 153 | 66.7 (62.2–71.0) | 49.1 (45.1–53.1) | 24.5 |
| **🟡** | | **307** | | | **49.1 (45.1–53.1)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 2 | PF L < 1,25: 2 |
| 6 WF (K8, diag) | WFE < 0,5 148, kladné okná < 75 % 70, PF OOS < 1,15 46 | WFE < 0,5: 77, PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 30, WFE < 0,5 + kladné okná < 75 %: 25, PF OOS < 1,15 + WFE < 0,5: 16, kladné okná < 75 %: 15 |
| 8 trezor | t < t_req 153, PF trezor < 1,10 3 | t < t_req: 150, t < t_req + PF trezor < 1,10: 3 |

#### Kontrafaktuálne stropy — referencia PF 1,50 / 1 000 (n = 625; kroky 5–8 sú spočítané pre všetky svety, ktoré prešli krokom 4: 623)

| podmienky v platnosti | 🟡 % (95 % CI) |
|---|---|
| všetky (produkčné poradie) | 49.1 (45.1–53.1) |
| bez trezoru | 73.6 (70.0–77.0) |
| bez WF | 64.8 (60.9–68.5) |
| bez WF a trezoru | 99.7 (98.8–100.0) |
| bez plató | 49.1 (45.1–53.1) |
| bez odolnosti | 49.1 (45.1–53.1) |
| len krok 4 a trezor | 64.8 (60.9–68.5) |
| len krok 4 a WF | 73.6 (70.0–77.0) |
| len krok 4 | 99.7 (98.8–100.0) |

Trezor medzi všetkými svetmi po kroku 4 (n = 623): t medián 4.19, decily 2.68, 3.31, 3.63, 3.97, 4.19, 4.48, 4.78, 5.06, 5.53; t_req 3.77; t ≥ t_req 65.0 (61.1–68.8) %; PF trezor ≥ 1,10 99.2 (98.1–99.7) %; obchody trezor medián 692, n_eff medián 674.
Skutočná čistá stredná hodnota kandidáta v B: medián +0.215 R (optimum +0.252 R), pomer kandidát/optimum medián 0.86.

#### referencia PF 1,30 / 1 000 (n = 625)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 625 | 542 | 83 | 86.7 (83.8–89.3) | 86.7 (83.8–89.3) | 13.3 |
| 5 plató | 542 | 542 | 0 | 100.0 (99.3–100.0) | 86.7 (83.8–89.3) | 0.0 |
| 6 WF (K8, diag) | 542 | 259 | 283 | 47.8 (43.5–52.1) | 41.4 (37.5–45.4) | 45.3 |
| 9 odolnosť | 259 | 254 | 5 | 98.1 (95.6–99.4) | 40.6 (36.8–44.6) | 0.8 |
| 8 trezor | 254 | 30 | 224 | 11.8 (8.1–16.4) | 4.8 (3.3–6.8) | 35.8 |
| **🟡** | | **30** | | | **4.8 (3.3–6.8)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 83 | PF L < 1,25: 83 |
| 6 WF (K8, diag) | WFE < 0,5 242, kladné okná < 75 % 200, PF OOS < 1,15 192 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 141, PF OOS < 1,15 + WFE < 0,5: 44, WFE < 0,5: 37, kladné okná < 75 %: 34, WFE < 0,5 + kladné okná < 75 %: 20, PF OOS < 1,15 + kladné okná < 75 %: 5, PF OOS < 1,15: 2 |
| 9 odolnosť | tercil ATR PF < 0,90 5 | tercil ATR PF < 0,90: 5 |
| 8 trezor | t < t_req 224, PF trezor < 1,10 26 | t < t_req: 198, t < t_req + PF trezor < 1,10: 26 |

#### Kontrafaktuálne stropy — referencia PF 1,30 / 1 000 (n = 625; kroky 5–8 sú spočítané pre všetky svety, ktoré prešli krokom 4: 542)

| podmienky v platnosti | 🟡 % (95 % CI) |
|---|---|
| všetky (produkčné poradie) | 4.8 (3.3–6.8) |
| bez trezoru | 40.6 (36.8–44.6) |
| bez WF | 8.3 (6.3–10.8) |
| bez WF a trezoru | 85.3 (82.3–88.0) |
| bez plató | 4.8 (3.3–6.8) |
| bez odolnosti | 4.8 (3.3–6.8) |
| len krok 4 a trezor | 8.3 (6.3–10.8) |
| len krok 4 a WF | 41.4 (37.5–45.4) |
| len krok 4 | 86.7 (83.8–89.3) |

Trezor medzi všetkými svetmi po kroku 4 (n = 542): t medián 2.35, decily 0.97, 1.47, 1.81, 2.11, 2.35, 2.59, 2.91, 3.26, 3.76; t_req 3.77; t ≥ t_req 9.6 (7.2–12.4) %; PF trezor ≥ 1,10 86.9 (83.8–89.6) %; obchody trezor medián 689, n_eff medián 670.
Skutočná čistá stredná hodnota kandidáta v B: medián +0.122 R (optimum +0.159 R), pomer kandidát/optimum medián 0.76.

### Nulové scenáre


#### bez výhody, 600 obchodov — pevná vzorka (n = 70)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 70 | 1 | 69 | 1.4 (0.0–7.7) | 1.4 (0.0–7.7) | 98.6 |
| 5 plató | 1 | 1 | 0 | 100.0 (2.5–100.0) | 1.4 (0.0–7.7) | 0.0 |
| 6 WF (K8, diag) | 1 | 0 | 1 | 0.0 (0.0–97.5) | 0.0 (0.0–5.1) | 1.4 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–5.1)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 69 | PF L < 1,25: 69 |
| 6 WF (K8, diag) | PF OOS < 1,15 1, WFE < 0,5 1, kladné okná < 75 % 1 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 1 |

#### bez výhody, 1 000 obchodov — pevná vzorka (n = 70)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 70 | 0 | 70 | 0.0 (0.0–5.1) | 0.0 (0.0–5.1) | 100.0 |
| 5 plató | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 6 WF (K8, diag) | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–5.1)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 70 | PF L < 1,25: 70 |

#### bez výhody, 2 000 obchodov — pevná vzorka (n = 70)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 70 | 0 | 70 | 0.0 (0.0–5.1) | 0.0 (0.0–5.1) | 100.0 |
| 5 plató | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 6 WF (K8, diag) | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–5.1)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 70 | PF L < 1,25: 70 |

#### bez výhody, ES — pevná vzorka (n = 70)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 70 | 0 | 70 | 0.0 (0.0–5.1) | 0.0 (0.0–5.1) | 100.0 |
| 5 plató | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 6 WF (K8, diag) | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–5.1)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 70 | PF L < 1,25: 70 |

#### bez výhody, MGC — pevná vzorka (n = 70)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 70 | 4 | 66 | 5.7 (1.6–14.0) | 5.7 (1.6–14.0) | 94.3 |
| 5 plató | 4 | 4 | 0 | 100.0 (39.8–100.0) | 5.7 (1.6–14.0) | 0.0 |
| 6 WF (K8, diag) | 4 | 0 | 4 | 0.0 (0.0–60.2) | 0.0 (0.0–5.1) | 5.7 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–5.1)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 66 | PF L < 1,25: 66 |
| 6 WF (K8, diag) | kladné okná < 75 % 4, PF OOS < 1,15 3, WFE < 0,5 2 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 2, PF OOS < 1,15 + kladné okná < 75 %: 1, kladné okná < 75 %: 1 |

#### filter režimu bez výhody — pevná vzorka (n = 70)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 70 | 7 | 63 | 10.0 (4.1–19.5) | 10.0 (4.1–19.5) | 90.0 |
| 5 plató | 7 | 1 | 6 | 14.3 (0.4–57.9) | 1.4 (0.0–7.7) | 8.6 |
| 6 WF (K8, diag) | 1 | 0 | 1 | 0.0 (0.0–97.5) | 0.0 (0.0–5.1) | 1.4 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–5.1) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–5.1)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 63 | PF L < 1,25: 63 |
| 5 plató | minimum suseda < 0,70 6 | minimum suseda < 0,70: 6 |
| 6 WF (K8, diag) | PF OOS < 1,15 1, WFE < 0,5 1, kladné okná < 75 % 1 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 1 |

#### náhodné maximá (1 000 epoch, málo korelované varianty) — pevná vzorka (n = 190)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 190 | 87 | 103 | 45.8 (38.6–53.2) | 45.8 (38.6–53.2) | 54.2 |
| 5 plató | 87 | 14 | 73 | 16.1 (9.1–25.5) | 7.4 (4.1–12.1) | 38.4 |
| 6 WF (K8, diag) | 14 | 0 | 14 | 0.0 (0.0–23.2) | 0.0 (0.0–1.9) | 7.4 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–1.9) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–1.9) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–1.9)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 103 | PF L < 1,25: 103 |
| 5 plató | medián susedov < 0,85 63, minimum suseda < 0,70 62 | medián susedov < 0,85 + minimum suseda < 0,70: 52, medián susedov < 0,85: 11, minimum suseda < 0,70: 10 |
| 6 WF (K8, diag) | PF OOS < 1,15 14, WFE < 0,5 14, kladné okná < 75 % 13 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 13, PF OOS < 1,15 + WFE < 0,5: 1 |

#### náhodné maximá (1 000 epoch, málo korelované varianty) — podmienene (prvých 80 po kroku 4) (n = 80)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 5 plató | 80 | 14 | 66 | 17.5 (9.9–27.6) | 17.5 (9.9–27.6) | 82.5 |
| 6 WF (K8, diag) | 14 | 0 | 14 | 0.0 (0.0–23.2) | 0.0 (0.0–4.5) | 17.5 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–4.5) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–4.5) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–4.5)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 5 plató | minimum suseda < 0,70 57, medián susedov < 0,85 56 | medián susedov < 0,85 + minimum suseda < 0,70: 47, minimum suseda < 0,70: 10, medián susedov < 0,85: 9 |
| 6 WF (K8, diag) | PF OOS < 1,15 14, WFE < 0,5 14, kladné okná < 75 % 13 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 13, PF OOS < 1,15 + WFE < 0,5: 1 |

#### korelované varianty (1 000 epoch) — pevná vzorka (n = 300)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 300 | 107 | 193 | 35.7 (30.2–41.4) | 35.7 (30.2–41.4) | 64.3 |
| 5 plató | 107 | 107 | 0 | 100.0 (96.6–100.0) | 35.7 (30.2–41.4) | 0.0 |
| 6 WF (K8, diag) | 107 | 7 | 100 | 6.5 (2.7–13.0) | 2.3 (0.9–4.7) | 33.3 |
| 9 odolnosť | 7 | 7 | 0 | 100.0 (59.0–100.0) | 2.3 (0.9–4.7) | 0.0 |
| 8 trezor | 7 | 0 | 7 | 0.0 (0.0–41.0) | 0.0 (0.0–1.2) | 2.3 |
| **🟡** | | **0** | | | **0.0 (0.0–1.2)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 193 | PF L < 1,25: 193 |
| 6 WF (K8, diag) | kladné okná < 75 % 97, PF OOS < 1,15 84, WFE < 0,5 83 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 80, kladné okná < 75 %: 15, PF OOS < 1,15 + WFE < 0,5: 2, PF OOS < 1,15 + kladné okná < 75 %: 2, WFE < 0,5: 1 |
| 8 trezor | t < t_req 7, PF trezor < 1,10 3 | t < t_req: 4, t < t_req + PF trezor < 1,10: 3 |

#### korelované varianty (1 000 epoch) — podmienene (prvých 80 po kroku 4) (n = 80)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 5 plató | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 6 WF (K8, diag) | 80 | 6 | 74 | 7.5 (2.8–15.6) | 7.5 (2.8–15.6) | 92.5 |
| 9 odolnosť | 6 | 6 | 0 | 100.0 (54.1–100.0) | 7.5 (2.8–15.6) | 0.0 |
| 8 trezor | 6 | 0 | 6 | 0.0 (0.0–45.9) | 0.0 (0.0–4.5) | 7.5 |
| **🟡** | | **0** | | | **0.0 (0.0–4.5)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 6 WF (K8, diag) | kladné okná < 75 % 71, PF OOS < 1,15 64, WFE < 0,5 63 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 60, kladné okná < 75 %: 9, PF OOS < 1,15 + WFE < 0,5: 2, PF OOS < 1,15 + kladné okná < 75 %: 2, WFE < 0,5: 1 |
| 8 trezor | t < t_req 6, PF trezor < 1,10 3 | t < t_req: 3, t < t_req + PF trezor < 1,10: 3 |

#### náhodné široké plató (len L) — pevná vzorka (n = 110)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 110 | 103 | 7 | 93.6 (87.3–97.4) | 93.6 (87.3–97.4) | 6.4 |
| 5 plató | 103 | 99 | 4 | 96.1 (90.4–98.9) | 90.0 (82.8–94.9) | 3.6 |
| 6 WF (K8, diag) | 99 | 97 | 2 | 98.0 (92.9–99.8) | 88.2 (80.6–93.6) | 1.8 |
| 9 odolnosť | 97 | 97 | 0 | 100.0 (96.3–100.0) | 88.2 (80.6–93.6) | 0.0 |
| 8 trezor | 97 | 0 | 97 | 0.0 (0.0–3.7) | 0.0 (0.0–3.3) | 88.2 |
| **🟡** | | **0** | | | **0.0 (0.0–3.3)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 7 | PF L < 1,25: 7 |
| 5 plató | minimum suseda < 0,70 4, medián susedov < 0,85 1 | minimum suseda < 0,70: 3, medián susedov < 0,85 + minimum suseda < 0,70: 1 |
| 6 WF (K8, diag) | WFE < 0,5 2, kladné okná < 75 % 2 | WFE < 0,5 + kladné okná < 75 %: 2 |
| 8 trezor | t < t_req 97, PF trezor < 1,10 95 | t < t_req + PF trezor < 1,10: 95, t < t_req: 2 |

#### náhodné široké plató (len L) — podmienene (prvých 80 po kroku 4) (n = 80)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 5 plató | 80 | 76 | 4 | 95.0 (87.7–98.6) | 95.0 (87.7–98.6) | 5.0 |
| 6 WF (K8, diag) | 76 | 74 | 2 | 97.4 (90.8–99.7) | 92.5 (84.4–97.2) | 2.5 |
| 9 odolnosť | 74 | 74 | 0 | 100.0 (95.1–100.0) | 92.5 (84.4–97.2) | 0.0 |
| 8 trezor | 74 | 0 | 74 | 0.0 (0.0–4.9) | 0.0 (0.0–4.5) | 92.5 |
| **🟡** | | **0** | | | **0.0 (0.0–4.5)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 5 plató | minimum suseda < 0,70 4, medián susedov < 0,85 1 | minimum suseda < 0,70: 3, medián susedov < 0,85 + minimum suseda < 0,70: 1 |
| 6 WF (K8, diag) | WFE < 0,5 2, kladné okná < 75 % 2 | WFE < 0,5 + kladné okná < 75 %: 2 |
| 8 trezor | t < t_req 74, PF trezor < 1,10 73 | t < t_req + PF trezor < 1,10: 73, t < t_req: 1 |

#### dočasná výhoda: celé L — pevná vzorka (n = 110)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 110 | 108 | 2 | 98.2 (93.6–99.8) | 98.2 (93.6–99.8) | 1.8 |
| 5 plató | 108 | 108 | 0 | 100.0 (96.6–100.0) | 98.2 (93.6–99.8) | 0.0 |
| 6 WF (K8, diag) | 108 | 70 | 38 | 64.8 (55.0–73.8) | 63.6 (53.9–72.6) | 34.5 |
| 9 odolnosť | 70 | 70 | 0 | 100.0 (94.9–100.0) | 63.6 (53.9–72.6) | 0.0 |
| 8 trezor | 70 | 0 | 70 | 0.0 (0.0–5.1) | 0.0 (0.0–3.3) | 63.6 |
| **🟡** | | **0** | | | **0.0 (0.0–3.3)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 2 | PF L < 1,25: 2 |
| 6 WF (K8, diag) | WFE < 0,5 32, kladné okná < 75 % 26, PF OOS < 1,15 18 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 15, WFE < 0,5: 9, kladné okná < 75 %: 6, WFE < 0,5 + kladné okná < 75 %: 5, PF OOS < 1,15 + WFE < 0,5: 3 |
| 8 trezor | t < t_req 70, PF trezor < 1,10 65 | t < t_req + PF trezor < 1,10: 65, t < t_req: 5 |

#### dočasná výhoda: celé L — podmienene (prvých 80 po kroku 4) (n = 80)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 5 plató | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 6 WF (K8, diag) | 80 | 54 | 26 | 67.5 (56.1–77.6) | 67.5 (56.1–77.6) | 32.5 |
| 9 odolnosť | 54 | 54 | 0 | 100.0 (93.4–100.0) | 67.5 (56.1–77.6) | 0.0 |
| 8 trezor | 54 | 0 | 54 | 0.0 (0.0–6.6) | 0.0 (0.0–4.5) | 67.5 |
| **🟡** | | **0** | | | **0.0 (0.0–4.5)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 6 WF (K8, diag) | WFE < 0,5 23, kladné okná < 75 % 17, PF OOS < 1,15 14 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 11, WFE < 0,5: 6, WFE < 0,5 + kladné okná < 75 %: 3, PF OOS < 1,15 + WFE < 0,5: 3, kladné okná < 75 %: 3 |
| 8 trezor | t < t_req 54, PF trezor < 1,10 50 | t < t_req + PF trezor < 1,10: 50, t < t_req: 4 |

#### dočasná výhoda: 1. polovica L — pevná vzorka (n = 140)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 140 | 87 | 53 | 62.1 (53.6–70.2) | 62.1 (53.6–70.2) | 37.9 |
| 5 plató | 87 | 87 | 0 | 100.0 (95.8–100.0) | 62.1 (53.6–70.2) | 0.0 |
| 6 WF (K8, diag) | 87 | 1 | 86 | 1.1 (0.0–6.2) | 0.7 (0.0–3.9) | 61.4 |
| 9 odolnosť | 1 | 1 | 0 | 100.0 (2.5–100.0) | 0.7 (0.0–3.9) | 0.0 |
| 8 trezor | 1 | 0 | 1 | 0.0 (0.0–97.5) | 0.0 (0.0–2.6) | 0.7 |
| **🟡** | | **0** | | | **0.0 (0.0–2.6)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 52, roky L (PF>1 v ≥ 2/3 alebo ≥ 50 obch./rok) 1 | PF L < 1,25: 52, roky L (PF>1 v ≥ 2/3 alebo ≥ 50 obch./rok): 1 |
| 6 WF (K8, diag) | WFE < 0,5 86, kladné okná < 75 % 75, PF OOS < 1,15 74 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 66, WFE < 0,5 + kladné okná < 75 %: 9, PF OOS < 1,15 + WFE < 0,5: 8, WFE < 0,5: 3 |
| 8 trezor | t < t_req 1, PF trezor < 1,10 1 | t < t_req + PF trezor < 1,10: 1 |

#### dočasná výhoda: 1. polovica L — podmienene (prvých 80 po kroku 4) (n = 80)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 5 plató | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 6 WF (K8, diag) | 80 | 0 | 80 | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 100.0 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–4.5) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–4.5) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–4.5)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 6 WF (K8, diag) | WFE < 0,5 80, kladné okná < 75 % 70, PF OOS < 1,15 70 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 62, WFE < 0,5 + kladné okná < 75 %: 8, PF OOS < 1,15 + WFE < 0,5: 8, WFE < 0,5: 2 |

#### autokorelácia výsledkov — pevná vzorka (n = 500)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 500 | 86 | 414 | 17.2 (14.0–20.8) | 17.2 (14.0–20.8) | 82.8 |
| 5 plató | 86 | 86 | 0 | 100.0 (95.8–100.0) | 17.2 (14.0–20.8) | 0.0 |
| 6 WF (K8, diag) | 86 | 36 | 50 | 41.9 (31.3–53.0) | 7.2 (5.1–9.8) | 10.0 |
| 9 odolnosť | 36 | 31 | 5 | 86.1 (70.5–95.3) | 6.2 (4.3–8.7) | 1.0 |
| 8 trezor | 31 | 0 | 31 | 0.0 (0.0–11.2) | 0.0 (0.0–0.7) | 6.2 |
| **🟡** | | **0** | | | **0.0 (0.0–0.7)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 414 | PF L < 1,25: 414 |
| 6 WF (K8, diag) | kladné okná < 75 % 42, WFE < 0,5 38, PF OOS < 1,15 33 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 27, kladné okná < 75 %: 8, WFE < 0,5: 5, WFE < 0,5 + kladné okná < 75 %: 4, PF OOS < 1,15 + kladné okná < 75 %: 3, PF OOS < 1,15 + WFE < 0,5: 2, PF OOS < 1,15: 1 |
| 9 odolnosť | tercil ATR PF < 0,90 5 | tercil ATR PF < 0,90: 5 |
| 8 trezor | t < t_req 31, PF trezor < 1,10 28 | t < t_req + PF trezor < 1,10: 28, t < t_req: 3 |

#### autokorelácia výsledkov — podmienene (prvých 80 po kroku 4) (n = 80)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 5 plató | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 6 WF (K8, diag) | 80 | 35 | 45 | 43.8 (32.7–55.3) | 43.8 (32.7–55.3) | 56.2 |
| 9 odolnosť | 35 | 30 | 5 | 85.7 (69.7–95.2) | 37.5 (26.9–49.0) | 6.2 |
| 8 trezor | 30 | 0 | 30 | 0.0 (0.0–11.6) | 0.0 (0.0–4.5) | 37.5 |
| **🟡** | | **0** | | | **0.0 (0.0–4.5)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 6 WF (K8, diag) | kladné okná < 75 % 37, WFE < 0,5 36, PF OOS < 1,15 31 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 25, kladné okná < 75 %: 5, WFE < 0,5: 5, WFE < 0,5 + kladné okná < 75 %: 4, PF OOS < 1,15 + kladné okná < 75 %: 3, PF OOS < 1,15 + WFE < 0,5: 2, PF OOS < 1,15: 1 |
| 9 odolnosť | tercil ATR PF < 0,90 5 | tercil ATR PF < 0,90: 5 |
| 8 trezor | t < t_req 30, PF trezor < 1,10 27 | t < t_req + PF trezor < 1,10: 27, t < t_req: 3 |

#### zhluky volatility (GARCH) — pevná vzorka (n = 2700)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 2700 | 121 | 2579 | 4.5 (3.7–5.3) | 4.5 (3.7–5.3) | 95.5 |
| 5 plató | 121 | 121 | 0 | 100.0 (97.0–100.0) | 4.5 (3.7–5.3) | 0.0 |
| 6 WF (K8, diag) | 121 | 4 | 117 | 3.3 (0.9–8.2) | 0.1 (0.0–0.4) | 4.3 |
| 9 odolnosť | 4 | 3 | 1 | 75.0 (19.4–99.4) | 0.1 (0.0–0.3) | 0.0 |
| 8 trezor | 3 | 0 | 3 | 0.0 (0.0–70.8) | 0.0 (0.0–0.1) | 0.1 |
| **🟡** | | **0** | | | **0.0 (0.0–0.1)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 2563, roky L (PF>1 v ≥ 2/3 alebo ≥ 50 obch./rok) 16 | PF L < 1,25: 2563, roky L (PF>1 v ≥ 2/3 alebo ≥ 50 obch./rok): 16 |
| 6 WF (K8, diag) | kladné okná < 75 % 114, PF OOS < 1,15 96, WFE < 0,5 84 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 83, kladné okná < 75 %: 20, PF OOS < 1,15 + kladné okná < 75 %: 10, PF OOS < 1,15: 3, WFE < 0,5 + kladné okná < 75 %: 1 |
| 9 odolnosť | tercil ATR PF < 0,90 1 | tercil ATR PF < 0,90: 1 |
| 8 trezor | t < t_req 3, PF trezor < 1,10 3 | t < t_req + PF trezor < 1,10: 3 |

#### zhluky volatility (GARCH) — podmienene (prvých 80 po kroku 4) (n = 80)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 5 plató | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 6 WF (K8, diag) | 80 | 3 | 77 | 3.8 (0.8–10.6) | 3.8 (0.8–10.6) | 96.2 |
| 9 odolnosť | 3 | 3 | 0 | 100.0 (29.2–100.0) | 3.8 (0.8–10.6) | 0.0 |
| 8 trezor | 3 | 0 | 3 | 0.0 (0.0–70.8) | 0.0 (0.0–4.5) | 3.8 |
| **🟡** | | **0** | | | **0.0 (0.0–4.5)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 6 WF (K8, diag) | kladné okná < 75 % 75, PF OOS < 1,15 65, WFE < 0,5 57 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 57, kladné okná < 75 %: 12, PF OOS < 1,15 + kladné okná < 75 %: 6, PF OOS < 1,15: 2 |
| 8 trezor | t < t_req 3, PF trezor < 1,10 3 | t < t_req + PF trezor < 1,10: 3 |

#### náhodná režimová výhoda — pevná vzorka (n = 170)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 170 | 87 | 83 | 51.2 (43.4–58.9) | 51.2 (43.4–58.9) | 48.8 |
| 5 plató | 87 | 5 | 82 | 5.7 (1.9–12.9) | 2.9 (1.0–6.7) | 48.2 |
| 6 WF (K8, diag) | 5 | 0 | 5 | 0.0 (0.0–52.2) | 0.0 (0.0–2.1) | 2.9 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–2.1) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–2.1) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–2.1)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 82, roky L (PF>1 v ≥ 2/3 alebo ≥ 50 obch./rok) 1 | PF L < 1,25: 82, roky L (PF>1 v ≥ 2/3 alebo ≥ 50 obch./rok): 1 |
| 5 plató | minimum suseda < 0,70 82 | minimum suseda < 0,70: 82 |
| 6 WF (K8, diag) | PF OOS < 1,15 5, WFE < 0,5 5, kladné okná < 75 % 5 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 5 |

#### náhodná režimová výhoda — podmienene (prvých 80 po kroku 4) (n = 80)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 5 plató | 80 | 5 | 75 | 6.2 (2.1–14.0) | 6.2 (2.1–14.0) | 93.8 |
| 6 WF (K8, diag) | 5 | 0 | 5 | 0.0 (0.0–52.2) | 0.0 (0.0–4.5) | 6.2 |
| 9 odolnosť | 0 | 0 | 0 | — | 0.0 (0.0–4.5) | 0.0 |
| 8 trezor | 0 | 0 | 0 | — | 0.0 (0.0–4.5) | 0.0 |
| **🟡** | | **0** | | | **0.0 (0.0–4.5)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 5 plató | minimum suseda < 0,70 75 | minimum suseda < 0,70: 75 |
| 6 WF (K8, diag) | PF OOS < 1,15 5, WFE < 0,5 5, kladné okná < 75 % 5 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 5 |

#### nulová čistá výhoda po nákladoch — pevná vzorka (n = 240)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 240 | 89 | 151 | 37.1 (31.0–43.5) | 37.1 (31.0–43.5) | 62.9 |
| 5 plató | 89 | 89 | 0 | 100.0 (95.9–100.0) | 37.1 (31.0–43.5) | 0.0 |
| 6 WF (K8, diag) | 89 | 7 | 82 | 7.9 (3.2–15.5) | 2.9 (1.2–5.9) | 34.2 |
| 9 odolnosť | 7 | 7 | 0 | 100.0 (59.0–100.0) | 2.9 (1.2–5.9) | 0.0 |
| 8 trezor | 7 | 0 | 7 | 0.0 (0.0–41.0) | 0.0 (0.0–1.5) | 2.9 |
| **🟡** | | **0** | | | **0.0 (0.0–1.5)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 4 ladenie | PF L < 1,25 151 | PF L < 1,25: 151 |
| 6 WF (K8, diag) | WFE < 0,5 76, kladné okná < 75 % 75, PF OOS < 1,15 73 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 64, WFE < 0,5 + kladné okná < 75 %: 8, PF OOS < 1,15 + WFE < 0,5: 4, PF OOS < 1,15: 3, PF OOS < 1,15 + kladné okná < 75 %: 2, kladné okná < 75 %: 1 |
| 8 trezor | t < t_req 7, PF trezor < 1,10 6 | t < t_req + PF trezor < 1,10: 6, t < t_req: 1 |

#### nulová čistá výhoda po nákladoch — podmienene (prvých 80 po kroku 4) (n = 80)

| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |
|---|---|---|---|---|---|---|
| 4 ladenie | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 5 plató | 80 | 80 | 0 | 100.0 (95.5–100.0) | 100.0 (95.5–100.0) | 0.0 |
| 6 WF (K8, diag) | 80 | 7 | 73 | 8.8 (3.6–17.2) | 8.8 (3.6–17.2) | 91.2 |
| 9 odolnosť | 7 | 7 | 0 | 100.0 (59.0–100.0) | 8.8 (3.6–17.2) | 0.0 |
| 8 trezor | 7 | 0 | 7 | 0.0 (0.0–41.0) | 0.0 (0.0–4.5) | 8.8 |
| **🟡** | | **0** | | | **0.0 (0.0–4.5)** | |

Dôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):

| krok | podmienka (počet zlyhaní) | kombinácie |
|---|---|---|
| 6 WF (K8, diag) | WFE < 0,5 69, kladné okná < 75 % 67, PF OOS < 1,15 66 | PF OOS < 1,15 + WFE < 0,5 + kladné okná < 75 %: 58, WFE < 0,5 + kladné okná < 75 %: 7, PF OOS < 1,15 + WFE < 0,5: 4, PF OOS < 1,15: 2, PF OOS < 1,15 + kladné okná < 75 %: 2 |
| 8 trezor | t < t_req 7, PF trezor < 1,10 6 | t < t_req + PF trezor < 1,10: 6, t < t_req: 1 |

### Ochranný prínos krokov na nulách (podmienená vzorka, falošné schválenie pri vypnutí kroku)

| nula (n po kroku 4) | všetky | bez trezoru | bez WF | bez plató | bez odolnosti | bez WF a trezoru |
|---|---|---|---|---|---|---|
| náhodné maximá (1 000 epoch, málo korelované varianty) (80) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 12.5 (6.2–21.8) |
| korelované varianty (1 000 epoch) (80) | 0.0 (0.0–4.5) | 7.5 (2.8–15.6) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 76.2 (65.4–85.1) |
| náhodné široké plató (len L) (80) | 0.0 (0.0–4.5) | 92.5 (84.4–97.2) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 95.0 (87.7–98.6) |
| dočasná výhoda: celé L (80) | 0.0 (0.0–4.5) | 67.5 (56.1–77.6) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 100.0 (95.5–100.0) |
| dočasná výhoda: 1. polovica L (80) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 95.0 (87.7–98.6) |
| autokorelácia výsledkov (80) | 0.0 (0.0–4.5) | 37.5 (26.9–49.0) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 85.0 (75.3–92.0) |
| zhluky volatility (GARCH) (80) | 0.0 (0.0–4.5) | 3.8 (0.8–10.6) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 56.2 (44.7–67.3) |
| náhodná režimová výhoda (80) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 6.2 (2.1–14.0) |
| nulová čistá výhoda po nákladoch (80) | 0.0 (0.0–4.5) | 8.8 (3.6–17.2) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 0.0 (0.0–4.5) | 73.8 (62.7–83.0) |
