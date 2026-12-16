# 24 — Doplnenie výkladu E2: štyri metriky schválenia pri degradácii (výstup 24_interpretacia_e2.py)

*Dodatočná analýza mimo preregistrácie (bod 2 pokynu zo 16. 12. 2026), len triedenie hotových riadkov E2. Intervaly CP 95 % obojstranne; párový rozdiel Newcombe (metóda 10). Výklad v [24_INTERPRETACIA_E2.md](24_INTERPRETACIA_E2.md).*

Definície: PF_B = populačný čistý PF kandidáta v priemere B; PF_last3 = populačný PF posledných 3 mesiacov B; PF_post = populačný PF 12 syntetických mesiacov po B (v E2 nazývaný PF_end); realizovaný = PF skutočne vygenerovaných obchodov kandidáta v období. Pri náhlom a lineárnom tvare je výhoda po B konštantná, takže PF_post = okamžitá populačná výhoda na konci B; PF_last3 je priemer posledných 3 mesiacov B (pri lineárnom poklese mierne nad ňou).

## 1. linear_inside

### linear_inside, bunka T = 1,00 (primárna bunka H2a)

Svetov s kandidátom: 400.

| metrika | pravda | svetov s pravdou | P(🟡 \| pravda) prod | P(🟡 \| pravda) K8 · diag | podiel medzi 🟡 prod | podiel medzi 🟡 K8 · diag |
|---|---|---|---|---|---|---|
| M1 | PF_B ≤ 1 | 0 | — | — | 0/22 = 0,0 (0,0–15,4) | 0/68 = 0,0 (0,0–5,3) |
| M2 | PF_last3 ≤ 1 | 10 | 0/10 = 0,00 (0,00–30,85) | 0/10 = 0,00 (0,00–30,85) | 0/22 = 0,0 (0,0–15,4) | 0/68 = 0,0 (0,0–5,3) |
| M2e | PF_post ≤ 1 (E2: PF_end) | 400 | 22/400 = 5,50 (3,48–8,21) | 68/400 = 17,00 (13,45–21,05) | 22/22 = 100,0 (84,6–100,0) | 68/68 = 100,0 (94,7–100,0) |
| M3 | PF_post < 1 | 400 | 22/400 = 5,50 (3,48–8,21) | 68/400 = 17,00 (13,45–21,05) | 22/22 = 100,0 (84,6–100,0) | 68/68 = 100,0 (94,7–100,0) |
| M3b | PF_post ≤ 0,95 (zreteľne záporná) | 0 | — | — | 0/22 = 0,0 (0,0–15,4) | 0/68 = 0,0 (0,0–5,3) |

| M4: realizovaný PF po B < 1 pri PF_post > 1 | všetky svety | 🟡 prod | 🟡 K8 · diag |
|---|---|---|---|
| podiel | — | — | — |

### linear_inside, všetky úrovne T spolu (ako tabuľka H2g v 18_E2.md § 6)

Svetov s kandidátom: 3000.

| metrika | pravda | svetov s pravdou | P(🟡 \| pravda) prod | P(🟡 \| pravda) K8 · diag | podiel medzi 🟡 prod | podiel medzi 🟡 K8 · diag |
|---|---|---|---|---|---|---|
| M1 | PF_B ≤ 1 | 0 | — | — | 0/338 = 0,0 (0,0–1,1) | 0/693 = 0,0 (0,0–0,5) |
| M2 | PF_last3 ≤ 1 | 1211 | 71/1211 = 5,86 (4,61–7,34) | 133/1211 = 10,98 (9,28–12,88) | 71/338 = 21,0 (16,8–25,7) | 133/693 = 19,2 (16,3–22,3) |
| M2e | PF_post ≤ 1 (E2: PF_end) | 1603 | 93/1603 = 5,80 (4,71–7,06) | 201/1603 = 12,54 (10,96–14,26) | 93/338 = 27,5 (22,8–32,6) | 201/693 = 29,0 (25,6–32,5) |
| M3 | PF_post < 1 | 1603 | 93/1603 = 5,80 (4,71–7,06) | 201/1603 = 12,54 (10,96–14,26) | 93/338 = 27,5 (22,8–32,6) | 201/693 = 29,0 (25,6–32,5) |
| M3b | PF_post ≤ 0,95 (zreteľne záporná) | 1199 | 71/1199 = 5,92 (4,65–7,41) | 133/1199 = 11,09 (9,37–13,01) | 71/338 = 21,0 (16,8–25,7) | 133/693 = 19,2 (16,3–22,3) |

| M4: realizovaný PF po B < 1 pri PF_post > 1 | všetky svety | 🟡 prod | 🟡 K8 · diag |
|---|---|---|---|
| podiel | 242/1397 = 17,3 (15,4–19,4) | 31/245 = 12,7 (8,8–17,5) | 68/492 = 13,8 (10,9–17,2) |

### Podľa úrovne T (K8 · diag; M2e = PF_post ≤ 1)

| T | svetov | 🟡 prod | 🟡 K8 | 🟡 K8 s PF_B ≤ 1 | 🟡 K8 s PF_last3 ≤ 1 | 🟡 K8 s PF_post ≤ 1 | PF_B / PF_last3 / PF_post kandidáta (medián všetkých) | M4: 🟡 K8 s PF_post > 1 a real. po B < 1 |
|---|---|---|---|---|---|---|---|---|
| 1.50 | 200 | 53 | 99 | 0 | 0 | 0 | 1,411 / 1,411 / 1,411 | 1/99 |
| 1.40 | 200 | 40 | 90 | 0 | 0 | 0 | 1,394 / 1,340 / 1,333 | 0/90 |
| 1.30 | 200 | 35 | 74 | 0 | 0 | 0 | 1,370 / 1,261 / 1,248 | 5/74 |
| 1.20 | 200 | 30 | 60 | 0 | 0 | 0 | 1,348 / 1,184 / 1,164 | 6/60 |
| 1.15 | 200 | 32 | 67 | 0 | 0 | 0 | 1,337 / 1,144 / 1,122 | 15/67 |
| 1.10 | 200 | 31 | 52 | 0 | 0 | 0 | 1,328 / 1,106 / 1,081 | 16/52 |
| 1.05 | 200 | 24 | 50 | 0 | 0 | 0 | 1,311 / 1,065 / 1,036 | 25/50 |
| 1.00 | 400 | 22 | 68 | 0 | 0 | 68 | 1,296 / 1,024 / 0,993 | 0/0 |
| 0.95 | 400 | 24 | 49 | 0 | 49 | 49 | 1,279 / 0,983 / 0,950 | 0/0 |
| 0.90 | 400 | 27 | 57 | 0 | 57 | 57 | 1,263 / 0,943 / 0,906 | 0/0 |
| 0.80 | 400 | 20 | 27 | 0 | 27 | 27 | 1,235 / 0,860 / 0,819 | 0/0 |

### Párový rozdiel produkcia − K8 · diag (tie isté svety)

| súbor | n | iba prod | iba K8 | oba | P(prod) − P(K8) (95 % Newcombe) |
|---|---|---|---|---|---|
| T 1,00, PF_post ≤ 1 (primárny nulový súbor H2a) | 400 | 4 | 50 | 18 | -11,50 b. b. (-15,13 až -8,18) |
| T 1,00, PF_last3 ≤ 1 | 10 | 0 | 0 | 0 | 0,00 b. b. (-27,75 až 27,75) |
| všetky T, PF_post ≤ 1 | 1603 | 10 | 118 | 83 | -6,74 b. b. (-8,14 až -5,43) |
| T 1,50 (bez straty na konci: sila) | 200 | 4 | 50 | 49 | -23,00 b. b. (-29,25 až -16,41) |

## 2. Pôvod čísel 1,55 / 1,28 / 0,93 a skreslenie výberom

Súbor: linear_inside, všetky T spolu, 🟡 K8 · diag a PF_post ≤ 1 (201 svetov v 18_E2.md § 6). B1 = prvá polovica B, B2 = druhá polovica B, po B = 12 syntetických mesiacov. Realizovaný PF je PF obchodov jedného sveta v období; agregácia cez svety je **medián** (aj priemer a kvartily). Populačný je pravda kandidáta toho istého sveta; uvedený aj zlúčený (Σ výhier / Σ strát cez svety).

| súbor | n | obdobie | realizovaný medián (q25–q75) | realizovaný priemer | populačný medián | populačný zlúčený | realizovaný − populačný (medián rozdielov) |
|---|---|---|---|---|---|---|---|
| 🟡 K8 · diag, PF_post ≤ 1 | 201 | B1 | 1,547 (1,468–1,642) | 1,564 | 1,439 | 1,430 | 0,123 |
| 🟡 K8 · diag, PF_post ≤ 1 | 201 | B2 | 1,280 (1,206–1,355) | 1,286 | 1,161 | 1,158 | 0,118 |
| 🟡 K8 · diag, PF_post ≤ 1 | 201 | post | 0,929 (0,854–1,039) | 0,948 | 0,950 | 0,932 | 0,004 |
| ❌ K8 · diag, PF_post ≤ 1 (kontrola) | 1402 | B1 | 1,372 (1,269–1,483) | 1,380 | 1,407 | 1,391 | -0,020 |
| ❌ K8 · diag, PF_post ≤ 1 (kontrola) | 1402 | B2 | 1,117 (1,038–1,192) | 1,118 | 1,136 | 1,131 | -0,019 |
| ❌ K8 · diag, PF_post ≤ 1 (kontrola) | 1402 | post | 0,907 (0,812–1,009) | 0,917 | 0,920 | 0,914 | -0,004 |

## 3. Všetky režimy, bunka T = 1,00 (K8 · diag / produkcia)

| režim | svetov | M1: P(🟡 \| PF_B ≤ 1) | M2: P(🟡 \| PF_last3 ≤ 1) | M3: P(🟡 \| PF_post < 1) | M4: P(real. po B < 1 \| PF_post > 1, 🟡 K8) |
|---|---|---|---|---|---|
| sudden_wf | 400 | 0/400 (0,0) / 0 | 0/400 (0,0) / 0 | 0/400 (0,0) / 0 | 0/0 |
| sudden_trans | 400 | 0/399 (0,0) / 0 | 0/399 (0,0) / 0 | 0/399 (0,0) / 0 | 0/0 |
| sudden_inside | 400 | 0/0 (—) / 0 | 9/400 (2,2) / 7 | 9/400 (2,2) / 7 | 0/0 |
| linear_wf | 400 | 0/0 (—) / 0 | 0/148 (0,0) / 0 | 3/400 (0,8) / 1 | 0/0 |
| linear_trans | 400 | 0/0 (—) / 0 | 0/75 (0,0) / 0 | 9/400 (2,2) / 3 | 0/0 |
| linear_inside | 400 | 0/0 (—) / 0 | 0/10 (0,0) / 0 | 68/400 (17,0) / 22 | 0/0 |
| regime_trans | 400 | 0/242 (0,0) / 0 | 0/237 (0,0) / 0 | 0/225 (0,0) / 0 | 0/0 |
| gap_trans | 400 | 0/400 (0,0) / 0 | 0/400 (0,0) / 0 | 0/400 (0,0) / 0 | 0/0 |
| cost_trans | 400 | 0/400 (0,0) / 0 | 0/400 (0,0) / 0 | 0/400 (0,0) / 0 | 0/0 |

*Beh E2: izolácia True, riadkov 27000.*
