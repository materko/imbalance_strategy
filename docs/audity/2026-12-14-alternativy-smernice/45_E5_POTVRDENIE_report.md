# 45 — E5: potvrdenie zafixovaného výberu (výstup 43_e5_report.py potvrdenie)

*Potvrdzovacia sada (5400 svetov, chýb 0), izolácia True (prerušených segmentov 0); prahy a filtre zo zafixovaného 44_E5_VYBER.json bez zmeny; individuálne 95 % intervaly.*

## 0. Platnosť

- 🟡 K8 · diag, stabilná PF 1,50 / N 1 000: E5 92/200 = 46,0 (38,9–53,2), E3 374/800 = 46,8 (43,2–50,3); rozdiel -0,8 (-10,7 až 9,4) b. b. (99 %) → bez preukázanej nezhody.
- PF optima po B (medián bunky) v tolerancii 0,02 od cieľa: áno vo všetkých bunkách.

### a) Chyby filtra bez ohľadu na ostatné kroky (svety s kandidátom kroku 4)

| filter | falošný poplach, stabilná | pri prirodzenom drawdowne | dočasné oslabenie: zamietnutie | zánik: zachytenie | N 1 000 / 3 000 | nástup vnútri B / na začiatku B | raná strata: poplach |
|---|---|---|---|---|---|---|---|
| F1_30 | 153/1600 = 9,6 (8,2–11,1) | 69/400 = 17,2 (13,7–21,3) | 37/800 = 4,6 (3,3–6,3) | 1857/2398 = 77,4 (75,7–79,1) | 709/1198 = 59,2 (56,3–62,0) / 1148/1200 = 95,7 (94,4–96,7) | 1221/1599 = 76,4 (74,2–78,4) / 636/799 = 79,6 (76,6–82,3) | 319/400 = 79,8 (75,5–83,6) |

### b) Chyby medzi kandidátmi, ktorí prešli ostatnými krokmi (🟡 bez filtra)

| filter | poplach pri stabilnej, 🟡 A / C | zachytenie zániku, 🟡 A / C / E |
|---|---|---|
| F1_30 | 27/737 = 3,7 (2,4–5,3) / 38/1089 = 3,5 (2,5–4,8) | 237/306 = 77,5 (72,4–82,0) / 341/445 = 76,6 (72,4–80,5) / 346/480 = 72,1 (67,8–76,1) |

### c) Celý proces (párovo, absolútne b. b.; Δ = bez filtra − s filtrom)

| filter | M3 A → B | M3 C → D | M3 E → F (výskumné) | strata sily A: PF 1,30 / 1,50 / 1,75 | strata sily C: PF 1,30 / 1,50 / 1,75 | strata pri drawdowne A / C | dočasné oslabenie: strata A / C |
|---|---|---|---|---|---|---|---|
| F1_30 | 306 → 69 z 2398; Δ 9,9 (8,7 až 11,1) | 445 → 104 z 2398; Δ 14,2 (12,8 až 15,7) | 480 → 134 z 2398; Δ 14,4 (13,0 až 15,9) | 3,2 (1,7 až 5,5) / 3,0 (1,6 až 5,2) / 0,0 (0,0 až 0,9) | 3,8 (2,1 až 6,1) / 4,5 (2,7 až 7,0) / 0,0 (0,0 až 0,9) | 3,0 (1,1 až 6,4) / 4,5 (2,1 až 8,4) | 0,6 (0,2 až 1,5) / 0,8 (0,3 až 1,6) |

### d) Výhoda schválených po trezore (populačný a realizovaný PF po B, medián; podiel so zanikajúcou výhodou)

| filter | A: populačný bez / s | A: realizovaný bez / s | A: zanikajúca bez / s | C: populačný bez / s | C: realizovaný bez / s | C: zanikajúca bez / s |
|---|---|---|---|---|---|---|
| F1_30 | 1,444 / 1,472 | 1,415 / 1,491 | 376/1290 = 29,1 (26,7–31,7) / 97/979 = 9,9 (8,1–12,0) | 1,437 / 1,466 | 1,396 / 1,478 | 556/1902 = 29,2 (27,2–31,3) / 153/1454 = 10,5 (9,0–12,2) |

- čas do detekcie F1_30: zachytené po nástupe 1993 / 2595 (pred nástupom 0), obchody od nástupu medián 732, dni medián 535 (p90 1069)

### Kombinácie A–F: F1_30

| skupina (svetov) | A | B | C | D | E | F | D − A (95 %) | B − A |
|---|---|---|---|---|---|---|---|---|
| stabilná PF 1,50 (N 1 000 / 3 000) (400) | 46,5 % | 43,5 % | 71,5 % | 67,0 % | 78,5 % | 74,0 % | 20,5 (15,5 až 25,3) | -3,0 (-4,7 až -1,3) |
| stabilná PF 1,75 (N 1 000 / 3 000) (400) | 76,0 % | 76,0 % | 96,8 % | 96,8 % | 98,5 % | 98,5 % | 20,8 (16,8 až 25,0) | 0,0 (-0,5 až 0,5) |
| referenčný bod PF 1,50 / N 2 000 (200) | 55,5 % | 55,0 % | 88,0 % | 87,0 % | 97,0 % | 96,0 % | 31,5 (23,6 až 38,9) | -0,5 (-1,5 až 0,5) |
| referenčný bod PF 1,75 / N 750 (200) | 46,5 % | 46,0 % | 83,5 % | 82,0 % | 92,5 % | 90,5 % | 35,5 (27,8 až 42,6) | -0,5 (-1,5 až 0,5) |
| dočasné oslabenie (800) | 22,0 % | 21,4 % | 31,9 % | 31,1 % | 33,2 % | 32,5 % | 9,1 (6,9 až 11,4) | -0,6 (-1,2 až -0,0) |
| zanikajúca výhoda (neskorá strata, N 1 000 / 3 000) (2398) | 12,8 % | 2,9 % | 18,6 % | 4,3 % | 20,0 % | 5,6 % | -8,4 (-9,8 až -7,1) | -9,9 (-11,1 až -8,7) |
| zanikajúca výhoda (referenčná N 2 000) (197) | 35,5 % | 14,2 % | 56,3 % | 24,9 % | 62,4 % | 26,4 % | -10,7 (-18,4 až -2,7) | -21,3 (-27,1 až -15,6) |

Medián populačného PF po trezore schválených (všetky skupiny), rozdiel s filtrom − bez filtra, bootstrap svetov (95 %, 2000 opakovaní):

- A → B: 1.444 → 1.472, rozdiel +0.028 (+0.022 až +0.034)
- C → D: 1.437 → 1.466, rozdiel +0.028 (+0.024 až +0.034)

- **F1_30: nepotvrdený** — strata sily A PF 1.50: horná 5,2 %; strata sily C PF 1.50: horná 7,0 %
