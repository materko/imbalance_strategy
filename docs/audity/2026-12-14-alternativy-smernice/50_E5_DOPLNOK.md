# 50 — Doplnok E5: F1_30 pri N 1 000 a 3 000 (18. 12. 2026)

**Stav:** z existujúcich riadkov `e5` a `e5c`, bez novej simulácie. Skript [50_e5_doplnok.py](50_e5_doplnok.py),
tabuľky [50_E5_DOPLNOK_report.md](50_E5_DOPLNOK_report.md). Prahy z [44_E5_VYBER.json](44_E5_VYBER.json) sa nemenia,
**verdikt [46](46_E5.md) ostáva: F1_30 nepotvrdený.** Podľa pokynu z 18. 12. sa F1_30 nezaraďuje medzi povinné
zamietacie podmienky V3; ostáva kandidátom na diagnostické upozornenie bez vplyvu na rozhodnutie.

## 1. Potvrdzovacia sada podľa N (individuálne 95 %)

| | N 1 000 | N 3 000 |
|---|---|---|
| produkcia: schválení so zanikajúcou výhodou zo všetkých kandidátov so zanikajúcou výhodou | 35/1 198 = 2,9 % (2,0–4,0) | 271/1 200 = 22,6 % (20,2–25,1) |
| produkcia: z nich F1_30 zachytí | 1/35 = 2,9 % (0,1–14,9) | 236/271 = 87,1 % (82,5–90,8) |
| K8 · diag: schválení so zanikajúcou výhodou | 70/1 198 = 5,8 % (4,6–7,3) | 375/1 200 = 31,2 % (28,6–34,0) |
| K8 · diag: z nich F1_30 zachytí | 11/70 = 15,7 % (8,1–26,4) | 330/375 = 88,0 % (84,3–91,1) |
| poplach na stabilnej PF 1,50 (kalibrované na 5 %) | 5/200 = 2,5 % (0,8–5,7) | 20/200 = 10,0 % (6,2–15,0) |
| strata sily produkcie PF 1,50 | 50 → 50 z 200: 0,0 (0,0–1,8) b. b. | 136 → 124 z 200: **6,0 (3,1–10,2)** b. b. |
| strata sily K8 · diag PF 1,50 | 92 → 92 z 200: 0,0 (0,0–1,8) | 194 → 176 z 200: **9,0 (5,4–13,9)** |
| strata sily PF 1,75 (A aj C) | 0 (0,0–1,8) | 0 (0,0–1,8) |
| strata pri prirodzenom drawdowne A / C (limit 10) | 0 / 0 | 6,0 (2,2–12,6) / 9,0 (4,2–16,4) |
| dočasné oslabenie A / C | 0 / 0 | 1,2 (0,4–2,9) / 1,5 (0,6–3,2) |

Výberová sada má ten istý obraz, len s menšou stratou pri N 3 000 (A 1,5; C 2,0 b. b.).

## 2. Prečo pri N 1 000 filter prakticky nefunguje

1. **Nie je čo chytať.** Produkcia pri N 1 000 schváli len 2,9 % kandidátov so zanikajúcou výhodou (35 z 1 198);
   trezor s 690 obchodmi ich väčšinou zamietne sám. Pri N 3 000 ich schváli 22,6 %.
2. **Prah je voľný.** Pri N 1 000 má posledných 30 % trezoru len ≈ 208 obchodov; t stabilnej PF 1,50 je tam
   rozptýlené (medián schválených 2,8), takže 5 % kvantil leží na t = 0,27 — poplach spustí až takmer nulový výsledok.
   Pri N 3 000 (≈ 446 obchodov) je prah t = 2,09.
3. **Schválenie a filter sa vylučujú.** Trezor pri N 1 000 pustí kandidáta so zanikajúcou výhodou len vtedy, keď mal
   v B silný výsledok aj ku koncu (medián t posledných 30 % schválených 1,1–1,4, nad prahom 0,27). Oddeliteľnosť
   medzi schválenými (AUC 86–90 %) je nižšia ako medzi všetkými kandidátmi (94–95 %).

Ochrana aj strata sily F1_30 vznikajú prakticky celé pri N 3 000.

## 3. Preukázané zlyhanie proti nedostatočnej presnosti (limit 5 b. b. sily, 10 b. b. drawdown)

| kritérium (potvrdenie) | odhad (95 %) | výrok |
|---|---|---|
| strata sily A, PF 1,50, spolu N 1 000 + 3 000 (kritérium 41 § 7) | 3,0 (1,6–5,2) | **nedostatočná presnosť** — limit ani nepreukázaný, ani preukázane prekročený |
| strata sily C, PF 1,50, spolu | 4,5 (2,7–7,0) | **nedostatočná presnosť** |
| strata sily A, PF 1,50, len N 3 000 | 6,0 (3,1–10,2) | nedostatočná presnosť (bodovo nad limitom) |
| strata sily C, PF 1,50, len N 3 000 | 9,0 (5,4–13,9) | **preukázané zlyhanie** (dolná hranica > 5) |
| strata sily PF 1,75, A aj C, každé N | 0 (0–1,8) | preukázané splnenie |
| strata sily pri N 1 000 | 0 (0–1,8) | preukázané splnenie |
| drawdown pri N 3 000, A / C | 6,0 (2,2–12,6) / 9,0 (4,2–16,4) | nedostatočná presnosť |

- Pôvodné rozhodnutie (41 § 7) vyžaduje **preukázané splnenie** (horná hranica ≤ 5 b. b.); spolu ho F1_30 nemá,
  takže je nepotvrdený. V samotnej bunke K8 · diag N 3 000 je zlyhanie preukázané.
- Rozptyl skutočnej hladiny poplachu: prah z 200 svetov má skutočnú hladinu s 95 % pravdepodobnosťou v 1,5–8,0 %.
  Výber dal pri N 3 000 3 %, potvrdenie 10 % — to vysvetľuje rozdiel strát medzi sadami (46 § 3.1).

## 4. Čo z toho plynie (bez zmeny verdiktu a prahov)

- Ako diagnostické upozornenie má F1_30 zmysel len pri dlhom trezore (≈ 1 500 obchodov a viac); pri ≈ 700 obchodoch
  v trezore neoznačí takmer nič.
- Prípadné nové skúmanie (napr. prah z viac ako 200 svetov alebo filter len od istého N) by bola nová registrácia.
