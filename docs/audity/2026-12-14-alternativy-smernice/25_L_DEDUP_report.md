# 25 — Diagnostika L: duplicitné rady a sila testu podľa TF (výstup 25_l_dedup.py)

*Dodatočná analýza mimo preregistrácie (bod 6 pokynu zo 16. 12. 2026), len z uložených štatistík [15_l_diag.json](15_l_diag.json). Test: z = ρ̂₁√n, obojstranne; BH a Bonferroni na FDR/FWER 5 %.*

## 1. Duplicitné rady

- analyzovaných hypotéz (n ≥ 30): **830**; rôznych radov obchodov (odtlačok: trh, TF, n, ρ₁, ρ₂, ρ₅, ρ₁ a ρ₂ \|PnL\|, šikmosť, špicatosť): **675**
- skupín s kópiami: 107, nadbytočných kópií: 155
- veľkosť skupín: 2× 65, 3× 37, 4× 4, 5× 1

## 2. Hypotézy s preukázanou kladnou ρ₁: počty radov

- BH cez všetkých 830 (pôvodný postup): **18 hypotéz**
  - rôznych radov podľa úplného odtlačku: **12**
  - podľa kľúča reportu 20 (trh, TF, n, ρ₁): 12
  - bez trhu v kľúči (TF, n, ρ₁): 12
  - len TF 1m–15m (bez 1h): 11

## 3. BH po odstránení duplicít (pred korekciou) proti pôvodnému

Prah p: pôvodný BH 1.08e-03 (m = 830), po deduplikácii 8.15e-04 (m = 675); Bonferroni po deduplikácii 7.41e-05.

| TF | hypotéz | rôznych radov | ρ₁ > 0 BH pôvodne (hypotéz) | ρ₁ > 0 BH po dedup. (radov) | % radov | ρ₁ < 0 po dedup. | Bonferroni po dedup. (ρ₁ > 0) | medián n radov |
|---|---|---|---|---|---|---|---|---|
| 1m | 26 | 11 | 7 | 3 | 27,3 | 0 | 3 | 2523 |
| 3m | 50 | 21 | 0 | 0 | 0,0 | 0 | 0 | 1403 |
| 5m | 146 | 84 | 7 | 5 | 6,0 | 0 | 4 | 955 |
| 15m | 96 | 69 | 3 | 2 | 2,9 | 0 | 2 | 881 |
| 30m | 3 | 1 | 0 | 0 | 0,0 | 0 | 0 | 609 |
| 1h | 252 | 243 | 1 | 1 | 0,4 | 0 | 0 | 667 |
| 4h | 257 | 246 | 0 | 0 | 0,0 | 0 | 0 | 188 |
| **spolu** | 830 | 675 | 18 | 11 | 1,6 | 0 | 9 | 476 |

## 4. Sila testu podľa TF (rady po deduplikácii)

MDE = najmenšie ρ₁ zistiteľné s pravdepodobnosťou 80 % pri n = medián TF. Sila pri jednotlivom teste (α 0,05) a pri prahu BH po deduplikácii (konzervatívne, prah sa pri viacerých nálezoch zvyšuje).

| TF | medián n | MDE α 0,05 | MDE prah BH | sila ρ₁ 0,05 (α / BH) | sila ρ₁ 0,10 (α / BH) | sila ρ₁ 0,15 (α / BH) | radov so silou ≥ 80 % pri ρ₁ 0,10 (BH) |
|---|---|---|---|---|---|---|---|
| 1m | 2523 | 0,056 | 0,083 | 0,71 / 0,20 | 1,00 / 0,95 | 1,00 / 1,00 | 6/11 (55 %) |
| 3m | 1403 | 0,075 | 0,112 | 0,47 / 0,07 | 0,96 / 0,65 | 1,00 / 0,99 | 8/21 (38 %) |
| 5m | 955 | 0,091 | 0,136 | 0,34 / 0,04 | 0,87 / 0,40 | 1,00 / 0,90 | 24/84 (29 %) |
| 15m | 881 | 0,094 | 0,141 | 0,32 / 0,03 | 0,84 / 0,35 | 0,99 / 0,87 | 18/69 (26 %) |
| 30m | 609 | 0,114 | 0,170 | 0,23 / 0,02 | 0,69 / 0,19 | 0,96 / 0,64 | 0/1 (0 %) |
| 1h | 667 | 0,108 | 0,162 | 0,25 / 0,02 | 0,73 / 0,22 | 0,97 / 0,70 | 39/243 (16 %) |
| 4h | 188 | 0,205 | 0,306 | 0,11 / 0,00 | 0,28 / 0,02 | 0,54 / 0,10 | 0/246 (0 %) |

## 5. Rady s preukázanou kladnou ρ₁ po deduplikácii

| rad (reprezentant) | kópie | trh | TF | n | ρ₁ | p | BH pôvodne |
|---|---|---|---|---|---|---|---|
| es-m2 | es-m2-k17, es-m2-p16 | ES | 1m | 63650 | 0.103 | 1.2e-148 | áno |
| 6e-m2 | 6e-m2eur-k17 | 6E | 1m | 36193 | 0.070 | 4.1e-40 | áno |
| btc-demobreakout | — | BTC | 5m | 15054 | 0.066 | 3.8e-16 | áno |
| btc-aosorb | — | BTC | 5m | 5398 | 0.101 | 1.2e-13 | áno |
| mgc-aosovernight | — | MGC | 15m | 685 | 0.283 | 1.4e-13 | áno |
| mgc-m2 | mgc-m2mgc-k17 | MGC | 1m | 21794 | 0.047 | 4.2e-12 | áno |
| es-aosorb | — | ES | 5m | 10466 | 0.064 | 6.4e-11 | áno |
| mnq-ema821 | mnq-ema821-k17 | MNQ | 15m | 7050 | 0.049 | 4.5e-05 | áno |
| mnq-aoscandle | — | MNQ | 5m | 14773 | 0.033 | 5.8e-05 | áno |
| btc-aosretest | — | BTC | 1h | 476 | 0.178 | 1.1e-04 | áno |
| es-lliq | es-lliqes-k17 | ES | 5m | 581 | 0.139 | 8.1e-04 | áno |

