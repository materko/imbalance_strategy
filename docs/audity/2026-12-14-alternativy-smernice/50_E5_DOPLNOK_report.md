# 50 — Doplnok E5: F1_30 podľa N (výstup 50_e5_doplnok.py)

*Z existujúcich riadkov `e5` (sada výber) a `e5c` (potvrdenie), bez novej simulácie; prahy z 44_E5_VYBER.json bez zmeny; individuálne 95 % intervaly. Verdikt 46 (F1_30 nepotvrdený) sa nemení.*

## Sada vyber

| | N 1 000 | N 3 000 |
|---|---|---|
| svety / s kandidátom | 2400 / 2400 | 2400 / 2400 |
| prah F1_30 (poplach, keď t posledných 30 % B < −prah) | 0.27 | 2.09 |
| obchody B / posledných 30 % (medián) | 690 / 208 | 1486 / 446 |
| poplach na stabilnej PF 1.30 | 34/200 = 17,0 % (12,1–22,9) | 92/200 = 46,0 % (38,9–53,2) |
| poplach na stabilnej PF 1.50 | 1/200 = 0,5 % (0,0–2,8) | 6/200 = 3,0 % (1,1–6,4) |
| poplach na stabilnej PF 1.75 | 1/200 = 0,5 % (0,0–2,8) | 0/200 = 0,0 % (0,0–1,8) |
| poplach pri zanikajúcej výhode, všetci kandidáti | 708/1199 = 59,0 % (56,2–61,8) | 1138/1200 = 94,8 % (93,4–96,0) |
| oddeliteľnosť (AUC) zanikajúca proti stabilnej PF 1,50, kandidáti | 95,0 % | 98,9 % |
| **produkcia:** schválené pri neskorej strate (zo všetkých kandidátov so zanikajúcou výhodou) | 46/1199 = 3,8 % (2,8–5,1) | 278/1200 = 23,2 % (20,8–25,7) |
| produkcia: zachytenie zo schválených so zanikajúcou výhodou | 4/46 = 8,7 % (2,4–20,8) | 241/278 = 86,7 % (82,1–90,5) |
| produkcia: AUC medzi schválenými | 85,9 % | 98,4 % |
| produkcia: t posledných 30 % B, medián schválených (zanikajúca / stabilná PF 1,50) | 1,22 / 2,80 | 1,03 / 3,70 |
| produkcia: strata sily PF 1.50 | 57 → 57 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie | 121 → 118 z 200 (odobraté 3): 1,5 b. b. (0,3–4,3) → preukázané splnenie |
| produkcia: strata sily PF 1.75 | 121 → 121 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie | 183 → 183 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie |
| produkcia: strata pri prirodzenom drawdowne (limit 10) | 39 → 39 z 100 (odobraté 0): 0,0 b. b. (0,0–3,6) → preukázané splnenie | 71 → 70 z 100 (odobraté 1): 1,0 b. b. (0,0–5,4) → preukázané splnenie |
| produkcia: dočasné oslabenie | 17 → 17 z 400 (odobraté 0): 0,0 b. b. (0,0–0,9) | 177 → 175 z 400 (odobraté 2): 0,5 b. b. (0,1–1,8) |
| **K8 · diag:** schválené pri neskorej strate (zo všetkých kandidátov so zanikajúcou výhodou) | 87/1199 = 7,3 % (5,9–8,9) | 373/1200 = 31,1 % (28,5–33,8) |
| K8 · diag: zachytenie zo schválených so zanikajúcou výhodou | 9/87 = 10,3 % (4,8–18,7) | 326/373 = 87,4 % (83,6–90,6) |
| K8 · diag: AUC medzi schválenými | 85,4 % | 98,3 % |
| K8 · diag: t posledných 30 % B, medián schválených (zanikajúca / stabilná PF 1,50) | 1,36 / 2,92 | 1,06 / 3,70 |
| K8 · diag: strata sily PF 1.50 | 106 → 106 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie | 190 → 186 z 200 (odobraté 4): 2,0 b. b. (0,5–5,0) → nedostatočná presnosť |
| K8 · diag: strata sily PF 1.75 | 193 → 193 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie | 198 → 198 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie |
| K8 · diag: strata pri prirodzenom drawdowne (limit 10) | 60 → 60 z 100 (odobraté 0): 0,0 b. b. (0,0–3,6) → preukázané splnenie | 96 → 95 z 100 (odobraté 1): 1,0 b. b. (0,0–5,4) → preukázané splnenie |
| K8 · diag: dočasné oslabenie | 49 → 49 z 400 (odobraté 0): 0,0 b. b. (0,0–0,9) | 238 → 236 z 400 (odobraté 2): 0,5 b. b. (0,1–1,8) |

- spolu N 1 000 + 3 000, A, strata PF 1.50: 178 → 175 z 400 (odobraté 3): 0,8 b. b. (0,2–2,2) → preukázané splnenie
- spolu N 1 000 + 3 000, A, strata PF 1.75: 304 → 304 z 400 (odobraté 0): 0,0 b. b. (0,0–0,9) → preukázané splnenie
- spolu N 1 000 + 3 000, C, strata PF 1.50: 296 → 292 z 400 (odobraté 4): 1,0 b. b. (0,3–2,5) → preukázané splnenie
- spolu N 1 000 + 3 000, C, strata PF 1.75: 391 → 391 z 400 (odobraté 0): 0,0 b. b. (0,0–0,9) → preukázané splnenie

## Sada potvrdenie

| | N 1 000 | N 3 000 |
|---|---|---|
| svety / s kandidátom | 2400 / 2400 | 2400 / 2400 |
| prah F1_30 (poplach, keď t posledných 30 % B < −prah) | 0.27 | 2.09 |
| obchody B / posledných 30 % (medián) | 691 / 208 | 1485 / 446 |
| poplach na stabilnej PF 1.30 | 32/200 = 16,0 % (11,2–21,8) | 84/200 = 42,0 % (35,1–49,2) |
| poplach na stabilnej PF 1.50 | 5/200 = 2,5 % (0,8–5,7) | 20/200 = 10,0 % (6,2–15,0) |
| poplach na stabilnej PF 1.75 | 1/200 = 0,5 % (0,0–2,8) | 0/200 = 0,0 % (0,0–1,8) |
| poplach pri zanikajúcej výhode, všetci kandidáti | 709/1198 = 59,2 % (56,3–62,0) | 1148/1200 = 95,7 % (94,4–96,7) |
| oddeliteľnosť (AUC) zanikajúca proti stabilnej PF 1,50, kandidáti | 94,2 % | 98,5 % |
| **produkcia:** schválené pri neskorej strate (zo všetkých kandidátov so zanikajúcou výhodou) | 35/1198 = 2,9 % (2,0–4,0) | 271/1200 = 22,6 % (20,2–25,1) |
| produkcia: zachytenie zo schválených so zanikajúcou výhodou | 1/35 = 2,9 % (0,1–14,9) | 236/271 = 87,1 % (82,5–90,8) |
| produkcia: AUC medzi schválenými | 89,7 % | 96,4 % |
| produkcia: t posledných 30 % B, medián schválených (zanikajúca / stabilná PF 1,50) | 1,11 / 2,77 | 1,03 / 3,84 |
| produkcia: strata sily PF 1.50 | 50 → 50 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie | 136 → 124 z 200 (odobraté 12): 6,0 b. b. (3,1–10,2) → nedostatočná presnosť |
| produkcia: strata sily PF 1.75 | 127 → 127 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie | 177 → 177 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie |
| produkcia: strata pri prirodzenom drawdowne (limit 10) | 24 → 24 z 100 (odobraté 0): 0,0 b. b. (0,0–3,6) → preukázané splnenie | 74 → 68 z 100 (odobraté 6): 6,0 b. b. (2,2–12,6) → nedostatočná presnosť |
| produkcia: dočasné oslabenie | 18 → 18 z 400 (odobraté 0): 0,0 b. b. (0,0–0,9) | 158 → 153 z 400 (odobraté 5): 1,2 b. b. (0,4–2,9) |
| **K8 · diag:** schválené pri neskorej strate (zo všetkých kandidátov so zanikajúcou výhodou) | 70/1198 = 5,8 % (4,6–7,3) | 375/1200 = 31,2 % (28,6–34,0) |
| K8 · diag: zachytenie zo schválených so zanikajúcou výhodou | 11/70 = 15,7 % (8,1–26,4) | 330/375 = 88,0 % (84,3–91,1) |
| K8 · diag: AUC medzi schválenými | 88,8 % | 96,2 % |
| K8 · diag: t posledných 30 % B, medián schválených (zanikajúca / stabilná PF 1,50) | 1,19 / 2,75 | 1,02 / 3,82 |
| K8 · diag: strata sily PF 1.50 | 92 → 92 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie | 194 → 176 z 200 (odobraté 18): 9,0 b. b. (5,4–13,9) → preukázané zlyhanie |
| K8 · diag: strata sily PF 1.75 | 187 → 187 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie | 200 → 200 z 200 (odobraté 0): 0,0 b. b. (0,0–1,8) → preukázané splnenie |
| K8 · diag: strata pri prirodzenom drawdowne (limit 10) | 59 → 59 z 100 (odobraté 0): 0,0 b. b. (0,0–3,6) → preukázané splnenie | 95 → 86 z 100 (odobraté 9): 9,0 b. b. (4,2–16,4) → nedostatočná presnosť |
| K8 · diag: dočasné oslabenie | 36 → 36 z 400 (odobraté 0): 0,0 b. b. (0,0–0,9) | 219 → 213 z 400 (odobraté 6): 1,5 b. b. (0,6–3,2) |

- spolu N 1 000 + 3 000, A, strata PF 1.50: 186 → 174 z 400 (odobraté 12): 3,0 b. b. (1,6–5,2) → nedostatočná presnosť
- spolu N 1 000 + 3 000, A, strata PF 1.75: 304 → 304 z 400 (odobraté 0): 0,0 b. b. (0,0–0,9) → preukázané splnenie
- spolu N 1 000 + 3 000, C, strata PF 1.50: 286 → 268 z 400 (odobraté 18): 4,5 b. b. (2,7–7,0) → nedostatočná presnosť
- spolu N 1 000 + 3 000, C, strata PF 1.75: 387 → 387 z 400 (odobraté 0): 0,0 b. b. (0,0–0,9) → preukázané splnenie

## Presnosť prahu

- N 1000: prah = 95 % kvantil z 200 kalibračných svetov; skutočná hladina poplachu takého prahu leží s 95 % pravdepodobnosťou v 1,5–8,0 % (poradia 184–197).
- N 3000: prah = 95 % kvantil z 200 kalibračných svetov; skutočná hladina poplachu takého prahu leží s 95 % pravdepodobnosťou v 1,5–8,0 % (poradia 184–197).
