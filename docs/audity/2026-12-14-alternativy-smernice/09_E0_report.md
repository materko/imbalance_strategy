<!-- vygenerované: PYTHONPATH=. .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/09_e0_report.py (dáta tester/calibration_work/e0, commit behu 5cb8b33ce) -->
# E0 — výsledky (report podľa 08_METODIKA_E0.md)

Behov 3006 (prepočet 2606, nové 400), technické chyby 0, nezhoda prepočtu s potvrdením 0 (0.00 %, limit 0,5 %). Izolácia: True, odtlačok kódu db3f0cf9509d98e3 → db3f0cf9509d98e3, odtlačkov v riadkoch 1, čas 6.1 min pri 6 procesoch.

## Q2 — pôvod t_req (snapshot trezoru potvrdenia)

| trh | k (kľúče) | k_eff = m | iné otvorenia s výsledkom | r* | c(m) | p_max | **t_req BHY** | Bonferroni pri m | Bonferroni pri k | bez korekcie |
|---|---|---|---|---|---|---|---|---|---|---|
| MNQ | 167 | 64 | 0 | 1 | 4.744 | 8.23e-05 | **3.768** | 3.359 | 3.616 | 1.960 |
| ES | 11 | 11 | 0 | 1 | 3.020 | 7.53e-04 | **3.174** | 2.838 | 2.838 | 1.960 |
| 6E | 154 | 68 | 0 | 1 | 4.804 | 7.65e-05 | **3.786** | 3.376 | 3.595 | 1.960 |
| MGC | 161 | 52 | 1 | 1 | 4.538 | 1.06e-04 | **3.704** | 3.302 | 3.606 | 1.960 |
| BTC | 157 | 157 | 0 | 1 | 5.637 | 2.83e-05 | **4.027** | 3.600 | 3.600 | 1.960 |

t_req = Φ⁻¹(1 − α·r*/(m·c(m))), α = 0,025 jednostranne, c(m) = Σ 1/i (BHY, platí pri ľubovoľnej závislosti). Pri r* = 1 je BHY prísnejšia ako Bonferroni o faktor c(m) v p. t_req nezávisí od N ani n_eff; tie pôsobia len cez t. Úpravy: v kalibrácii len +0,3 pri šikmosti < −1.

## Q1 — zložky t v trezore (svety po kroku 4; náročné nuly: podmienená vzorka)

Kontrafaktuál: prešlo by t-kritérium, keby rozhodovalo len obchodné t / len mesačné t / len HAC t (ostatné kritériá trezoru zvlášť). Výsledné t = min(obchodné, mesačné) pri ≥ 24 mesiacoch.

| skupina | n | mesiacov | medián t obchodné / mesačné / HAC / výsledné | viaže mesačné | t_req | t ok: obchodné | t ok: mesačné | t ok: HAC | **t ok: výsledné** | stratí len min (obch. ok, mes. nie) |
|---|---|---|---|---|---|---|---|---|---|---|
| referencia PF 1,50 / 1 000 | 623 | 36 | 4.44 / 4.42 / 4.47 / 4.19 | 313/623 = 50 % (46–54) | 3.77 | 447/623 = 72 % (68–75) | 440/623 = 71 % (67–74) | 456/623 = 73 % (70–77) | **405/623 = 65 % (61–69)** | 42/623 = 6.7 % (4.9–9.0) |
| referencia PF 1,30 / 1 000 | 542 | 36 | 2.47 / 2.46 / 2.49 / 2.35 | 263/542 = 49 % (44–53) | 3.77 | 63/542 = 12 % (9–15) | 77/542 = 14 % (11–17) | 69/542 = 13 % (10–16) | **52/542 = 10 % (7–12)** | 11/542 = 2.0 % (1.0–3.6) |
| PF 1,50, ES (L 10,7 r.) | 100 | 55 | 5.87 / 5.78 / 5.78 / 5.63 | 55/100 = 55 % (45–65) | 3.17 | 100/100 = 100 % (96–100) | 100/100 = 100 % (96–100) | 100/100 = 100 % (96–100) | **100/100 = 100 % (96–100)** | 0/100 = 0.0 % (0.0–3.6) |
| PF 1,50, 6E (L 5,7 r.) | 99 | 48 | 5.27 / 5.00 / 5.41 / 4.98 | 56/99 = 57 % (46–67) | 3.79 | 86/99 = 87 % (79–93) | 82/99 = 83 % (74–90) | 84/99 = 85 % (76–91) | **82/99 = 83 % (74–90)** | 4/99 = 4.0 % (1.1–10.0) |
| PF 1,50, MGC (L 2,7 r.) | 100 | 36 | 4.50 / 4.54 / 4.57 / 4.36 | 46/100 = 46 % (36–56) | 3.70 | 76/100 = 76 % (66–84) | 74/100 = 74 % (64–82) | 76/100 = 76 % (66–84) | **69/100 = 69 % (59–78)** | 7/100 = 7.0 % (2.9–13.9) |
| PF 1,50, BTC (L 3,1 r.) | 100 | 36 | 4.48 / 4.38 / 4.48 / 4.23 | 47/100 = 47 % (37–57) | 4.03 | 61/100 = 61 % (51–71) | 64/100 = 64 % (54–73) | 65/100 = 65 % (55–74) | **58/100 = 58 % (48–68)** | 3/100 = 3.0 % (0.6–8.5) |
| univerzálna výhoda s filtrom režimu | 100 | 36 | 3.78 / 3.69 / 3.79 / 3.55 | 56/100 = 56 % (46–66) | 3.77 | 50/100 = 50 % (40–60) | 48/100 = 48 % (38–58) | 51/100 = 51 % (41–61) | **45/100 = 45 % (35–55)** | 5/100 = 5.0 % (1.6–11.3) |
| výhoda len v režime vysokej volatility | 55 | 36 | 3.23 / 2.65 / 3.26 / 2.65 | 41/55 = 75 % (61–85) | 3.77 | 20/55 = 36 % (24–50) | 5/55 = 9 % (3–20) | 20/55 = 36 % (24–50) | **5/55 = 9 % (3–20)** | 15/55 = 27.3 % (16.1–41.0) |

## Q2 — vplyv N (skrátenie trezoru na prvých n obchodov) a N_family

| skupina | n (pokrytie) | mesiacov (medián) | medián t | prechod t pri t_req | pri plnom trezore |
|---|---|---|---|---|---|
| referencia PF 1,50 / 1 000 | 150 (623/623) | 8 | 2.04 | 45/623 = 7 % (5–10) | |
| referencia PF 1,50 / 1 000 | 300 (623/623) | 16 | 2.98 | 147/623 = 24 % (20–27) | |
| referencia PF 1,50 / 1 000 | 500 (623/623) | 26 | 3.59 | 275/623 = 44 % (40–48) | |
| referencia PF 1,50 / 1 000 | plný (692) | 36 | 4.19 | | 405/623 = 65 % (61–69) |
| referencia PF 1,30 / 1 000 | 150 (542/542) | 8 | 1.13 | 7/542 = 1 % (1–3) | |
| referencia PF 1,30 / 1 000 | 300 (542/542) | 16 | 1.65 | 10/542 = 2 % (1–3) | |
| referencia PF 1,30 / 1 000 | 500 (542/542) | 26 | 1.94 | 21/542 = 4 % (2–6) | |
| referencia PF 1,30 / 1 000 | plný (689) | 36 | 2.35 | | 52/542 = 10 % (7–12) |

N_family (to isté t, iný počet hypotéz m; BHY pri r* = 1 a Bonferroni):

| skupina | m = 1: BHY / Bonf. | m = 10: BHY / Bonf. | m = 64: BHY / Bonf. | m = 167: BHY / Bonf. | m = 500: BHY / Bonf. |
|---|---|---|---|---|---|
| referencia PF 1,50 / 1 000 | 97 / 97 % | 84 / 89 % | 65 / 79 % | 57 / 71 % | 46 / 62 % |
| referencia PF 1,30 / 1 000 | 66 / 66 % | 23 / 33 % | 10 / 18 % | 5 / 13 % | 3 / 8 % |

Prahy: BHY {"1": 1.96, "10": 3.137, "64": 3.768, "167": 4.044, "500": 4.333}, Bonferroni {"1": 1.96, "10": 2.807, "64": 3.359, "167": 3.616, "500": 3.891}. Podiel = len kritérium t (ostatné kritériá trezoru nezmenené, ich podiel je v Q4).

## Q3 — autokorelácia a efektívna veľkosť vzorky (trezor, náročné nuly: podmienená vzorka)

Veľkosť testu: podiel svetov bez výhody v B, pri ktorých by t-kritérium samo prešlo (pred ostatnými krokmi). n_eff je mierne podhodnotený (~5 % pri i. i. d.).

| skupina | n | ρ₁ medián | n_eff / n medián | t_obch / t_HAC medián | t ok: obchodné | t ok: mesačné | t ok: HAC | t ok: výsledné |
|---|---|---|---|---|---|---|---|---|
| náhodné maximá (1 000 epoch, málo korelované varianty) | 80 | -0.009 | 1.000 | 0.984 | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) |
| korelované varianty (1 000 epoch) | 80 | -0.010 | 1.000 | 0.987 | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) |
| náhodné široké plató (len L) | 80 | 0.005 | 0.990 | 1.007 | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) |
| dočasná výhoda: celé L | 80 | -0.007 | 1.000 | 0.983 | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) |
| dočasná výhoda: 1. polovica L | 80 | -0.006 | 1.000 | 0.985 | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) |
| autokorelácia výsledkov | 80 | 0.053 | 0.586 | 1.137 | 1/80 = 1.2 % (0.0–6.8) | 0/80 = 0.0 % (0.0–4.5) | 1/80 = 1.2 % (0.0–6.8) | 0/80 = 0.0 % (0.0–4.5) |
| zhluky volatility (GARCH) | 80 | 0.004 | 0.984 | 1.011 | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) |
| náhodná režimová výhoda | 80 | -0.010 | 1.000 | 0.984 | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) |
| nulová čistá výhoda po nákladoch | 80 | 0.000 | 0.997 | 0.982 | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) | 0/80 = 0.0 % (0.0–4.5) |
| referencia PF 1,50 / 1 000 | 623 | -0.003 | 1.000 | 0.991 | 447/623 = 71.7 % (68.0–75.3) | 440/623 = 70.6 % (66.9–74.2) | 456/623 = 73.2 % (69.5–76.6) | 405/623 = 65.0 % (61.1–68.8) |
| referencia PF 1,30 / 1 000 | 542 | -0.001 | 1.000 | 0.993 | 63/542 = 11.6 % (9.0–14.6) | 77/542 = 14.2 % (11.4–17.4) | 69/542 = 12.7 % (10.0–15.8) | 52/542 = 9.6 % (7.2–12.4) |

## Q4 — práve jedna neúspešná podmienka proti viacerým (svety po kroku 4, kroky 5–8)

| skupina | n | 🟡 (žiadna) | práve jedna | viac | práve jedna podľa podmienky | najčastejšie kombinácie |
|---|---|---|---|---|---|---|
| referencia PF 1,50 / 1 000 | 623 | 307 | 212 | 104 | trezor t 150, WF WFE 52, WF kladné okná 10 | WF WFE + trezor t: 25, WF PF OOS + WF WFE + WF kladné okná: 15, WF WFE + WF kladné okná + trezor t: 13, WF PF OOS + WF WFE + WF kladné okná + trezor t: 13 |
| referencia PF 1,30 / 1 000 | 542 | 30 | 203 | 309 | trezor t 195, WF kladné okná 5, WF WFE 3 | WF PF OOS + WF WFE + WF kladné okná + trezor t: 102, WF PF OOS + WF WFE + trezor t: 33, WF WFE + trezor t: 30, WF kladné okná + trezor t: 24 |
| PF 1,50, ES (L 10,7 r.) | 100 | 97 | 3 | 0 | WF WFE 3 |  |
| PF 1,50, 6E (L 5,7 r.) | 99 | 72 | 23 | 4 | trezor t 14, WF WFE 6, WF kladné okná 3 | WF WFE + trezor t: 3, WF PF OOS + WF WFE: 1 |
| PF 1,50, MGC (L 2,7 r.) | 100 | 43 | 30 | 27 | trezor t 21, WF kladné okná 6, WF WFE 2, odolnosť ATR 1 | WF WFE + WF kladné okná: 7, WF PF OOS + WF WFE + WF kladné okná: 7, WF PF OOS + WF WFE + WF kladné okná + trezor t: 4, WF kladné okná + trezor t: 4 |
| PF 1,50, BTC (L 3,1 r.) | 100 | 44 | 46 | 10 | trezor t 38, WF WFE 6, WF kladné okná 2 | WF WFE + WF kladné okná: 3, WF PF OOS + WF WFE + WF kladné okná: 2, WF PF OOS + WF WFE + trezor t: 1, WF PF OOS + WF WFE: 1 |
| univerzálna výhoda s filtrom režimu | 100 | 17 | 31 | 52 | trezor t 22, WF kladné okná 5, WF WFE 4 | WF PF OOS + WF WFE + WF kladné okná: 10, WF PF OOS + WF WFE + WF kladné okná + trezor t: 8, WF WFE + WF kladné okná: 6, WF WFE + WF kladné okná + trezor t: 6 |
| výhoda len v režime vysokej volatility | 55 | 0 | 1 | 54 | plató minimum 1 | plató minimum + WF PF OOS + WF WFE + WF kladné okná + trezor t: 21, plató minimum + trezor t: 7, plató minimum + WF PF OOS + WF kladné okná + trezor t: 6, plató minimum + WF PF OOS + WF WFE + WF kladné okná: 4 |

## Q5 — závislosť WF (K8 · diag) a trezoru

Svety po kroku 4. WF hodnotí proces výberu (v každom okne nové parametre), trezor kandidáta kroku 4. Kritérium: 95 % CI pomeru šancí celý v [0,67; 1,5] = takmer nezávislé; celý mimo = preukázaná závislosť; inak nepreukázané. Rozdiel P(T|WF) − P(T|¬WF): Newcombe 11.

| skupina | n | WF ∧ T | WF ∧ ¬T | ¬WF ∧ T | ¬WF ∧ ¬T | P(T\|WF) / P(T\|¬WF) % | P(WF\|T) / P(WF\|¬T) % | OR (95 % CI) | RR (95 % CI) | φ | Fisher p | rozdiel b. b. | P(WF∧T) / P(WF)·P(T) % | záver |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| náhodné maximá (1 000 epoch, málo korelované varianty) | 80 | 0 | 2 | 0 | 78 | 0.0 / 0.0 | nan / 2.5 | 31.40 (0.51–1927.71) | — | nan | 1 | +0.0 (-4.7 až +65.8) | 0.0 / 0.0 | **nepreukázané** |
| korelované varianty (1 000 epoch) | 80 | 0 | 6 | 0 | 74 | 0.0 / 0.0 | nan / 7.5 | 11.46 (0.21–626.48) | — | nan | 1 | +0.0 (-4.9 až +39.0) | 0.0 / 0.0 | **nepreukázané** |
| náhodné široké plató (len L) | 80 | 0 | 75 | 0 | 5 | 0.0 / 0.0 | nan / 93.8 | 0.07 (0.00–4.04) | — | nan | 1 | +0.0 (-43.4 až +4.9) | 0.0 / 0.0 | **nepreukázané** |
| dočasná výhoda: celé L | 80 | 0 | 54 | 0 | 26 | 0.0 / 0.0 | nan / 67.5 | 0.49 (0.01–25.19) | — | nan | 1 | +0.0 (-12.9 až +6.6) | 0.0 / 0.0 | **nepreukázané** |
| dočasná výhoda: 1. polovica L | 80 | 0 | 0 | 0 | 80 | nan / 0.0 | nan / 0.0 | 161.00 (1.32–19680.27) | — | nan | 1 | +nan (+nan až +nan) | 0.0 / 0.0 | **nepreukázané** |
| autokorelácia výsledkov | 80 | 0 | 35 | 0 | 45 | 0.0 / 0.0 | nan / 43.8 | 1.28 (0.02–66.20) | — | nan | 1 | +0.0 (-7.9 až +9.9) | 0.0 / 0.0 | **nepreukázané** |
| zhluky volatility (GARCH) | 80 | 0 | 3 | 0 | 77 | 0.0 / 0.0 | nan / 3.8 | 22.14 (0.38–1288.46) | — | nan | 1 | +0.0 (-4.8 až +56.1) | 0.0 / 0.0 | **nepreukázané** |
| náhodná režimová výhoda | 80 | 0 | 12 | 0 | 68 | 0.0 / 0.0 | nan / 15.0 | 5.48 (0.10–289.22) | — | nan | 1 | +0.0 (-5.3 až +24.2) | 0.0 / 0.0 | **nepreukázané** |
| nulová čistá výhoda po nákladoch | 80 | 0 | 7 | 0 | 73 | 0.0 / 0.0 | nan / 8.8 | 9.80 (0.18–530.45) | — | nan | 1 | +0.0 (-5.0 až +35.4) | 0.0 / 0.0 | **nepreukázané** |
| referencia PF 1,30 / 1 000 | 542 | 30 | 229 | 22 | 261 | 11.6 / 7.8 | 57.7 / 46.7 | 1.55 (0.87–2.77) | 1.49 (0.88–2.52) | 0.065 | 0.146 | +3.8 (-1.2 až +9.0) | 5.5 / 4.6 | **nepreukázané** |
| referencia PF 1,50 / 1 000 | 623 | 307 | 153 | 98 | 65 | 66.7 / 60.1 | 75.8 / 70.2 | 1.33 (0.92–1.92) | 1.11 (0.96–1.28) | 0.061 | 0.152 | +6.6 (-1.8 až +15.3) | 49.3 / 48.0 | **nepreukázané** |
| PF 1,50, ES (L 10,7 r.) | 100 | 97 | 0 | 3 | 0 | 100.0 / 100.0 | 97.0 / nan | 27.86 (0.48–1618.94) | 1.00 (1.00–1.00) | nan | 1 | +0.0 (-3.8 až +56.1) | 97.0 / 97.0 | **nepreukázané** |
| PF 1,50, 6E (L 5,7 r.) | 99 | 72 | 14 | 10 | 3 | 83.7 / 76.9 | 87.8 / 82.4 | 1.54 (0.38–6.33) | 1.09 (0.80–1.49) | 0.061 | 0.692 | +6.8 (-10.7 až +34.7) | 72.7 / 72.0 | **nepreukázané** |
| PF 1,50, MGC (L 2,7 r.) | 100 | 44 | 21 | 25 | 10 | 67.7 / 71.4 | 63.8 / 67.7 | 0.84 (0.34–2.06) | 0.95 (0.72–1.24) | -0.039 | 0.822 | -3.7 (-20.9 až +15.6) | 44.0 / 44.9 | **nepreukázané** |
| PF 1,50, BTC (L 3,1 r.) | 100 | 44 | 39 | 14 | 3 | 53.0 / 82.4 | 75.9 / 92.9 | 0.24 (0.06–0.90) | 0.64 (0.48–0.87) | -0.223 | 0.0314 | -29.3 (-45.0 až -3.8) | 44.0 / 48.1 | **nepreukázané** |
| univerzálna výhoda s filtrom režimu | 100 | 17 | 29 | 28 | 26 | 37.0 / 51.9 | 37.8 / 52.7 | 0.54 (0.24–1.21) | 0.71 (0.45–1.13) | -0.149 | 0.161 | -14.9 (-32.7 až +4.5) | 17.0 / 20.7 | **nepreukázané** |
| výhoda len v režime vysokej volatility | 55 | 1 | 10 | 4 | 40 | 9.1 / 9.1 | 20.0 / 20.0 | 1.00 (0.10–9.96) | 1.00 (0.12–8.08) | 0.000 | 1 | +0.0 (-14.2 až +29.2) | 1.8 / 1.8 | **nepreukázané** |
| nové r130 (všetky, aj bez kroku 4) | 300 | 14 | 108 | 22 | 156 | 11.5 / 12.4 | 38.9 / 40.9 | 0.92 (0.45–1.88) | 0.93 (0.49–1.74) | -0.013 | 0.858 | -0.9 (-8.1 až +7.1) | 4.7 / 4.9 | **nepreukázané** |
| nové r130 (po kroku 4) | 259 | 14 | 98 | 17 | 130 | 12.5 / 11.6 | 45.2 / 43.0 | 1.09 (0.51–2.32) | 1.08 (0.56–2.10) | 0.014 | 0.848 | +0.9 (-7.0 až +9.4) | 5.4 / 5.2 | **nepreukázané** |
| nové h_ncost (všetky, aj bez kroku 4) | 50 | 0 | 4 | 0 | 46 | 0.0 / 0.0 | nan / 8.0 | 10.33 (0.18–585.83) | — | nan | 1 | +0.0 (-7.7 až +49.0) | 0.0 / 0.0 | **nepreukázané** |
| nové h_ncost (po kroku 4) | 24 | 0 | 4 | 0 | 20 | 0.0 / 0.0 | nan / 16.7 | 4.56 (0.08–261.64) | — | nan | 1 | +0.0 (-16.1 až +49.0) | 0.0 / 0.0 | **nepreukázané** |
| nové h_nmax (všetky, aj bez kroku 4) | 50 | 0 | 2 | 0 | 48 | 0.0 / 0.0 | nan / 4.0 | 19.40 (0.31–1195.39) | — | nan | 1 | +0.0 (-7.4 až +65.8) | 0.0 / 0.0 | **nepreukázané** |
| nové h_nmax (po kroku 4) | 23 | 0 | 1 | 0 | 22 | 0.0 / 0.0 | nan / 4.3 | 15.00 (0.21–1056.01) | — | nan | 1 | +0.0 (-14.9 až +79.3) | 0.0 / 0.0 | **nepreukázané** |

Overenie výpočtu: trezor aj WF K8 vyplnené pri 2439/2439 svetoch po kroku 4 v potvrdení.

- referencia PF 1,50 / 1 000: skutočná výhoda parametrov okien WF / kandidát kroku 4 — medián 0.871 (decily 0.76, 0.79, 0.82, 0.85, 0.87, 0.90, 0.93, 0.97, 1.06).
- referencia PF 1,30 / 1 000: skutočná výhoda parametrov okien WF / kandidát kroku 4 — medián 0.854 (decily 0.71, 0.77, 0.80, 0.83, 0.85, 0.89, 0.94, 1.01, 1.11).

## Q6 — kontrafaktuál bez kroku 4 (nové svety, bez skorého konca)

**r130** (n = 300, bez víťaza 0)

- krok 4 prejde: 259/300 = 86.3 % (81.9–90.0)
- so všetkými krokmi (🟡): 14/300 = 4.7 % (2.6–7.7)
- **bez kroku 4** (🟡, ten istý kandidát v krokoch 5, 9, 8): 14/300 = 4.7 % (2.6–7.7)
- medzi svetmi, ktoré krokom 4 neprešli (n = 41, orientačné): WF 10/41 = 24.4 % (12.4–40.3), trezor 5/41 = 12.2 % (4.1–26.2), WF ∧ trezor 0/41 = 0.0 % (0.0–8.6), všetky 5–8 (🟡) 0/41 = 0.0 % (0.0–8.6)

**h_ncost** (n = 50, bez víťaza 0)

- krok 4 prejde: 24/50 = 48.0 % (33.7–62.6)
- so všetkými krokmi (falošné (pravda v B ≤ 0)): 0/50 = 0.0 % (0.0–7.1)
- **bez kroku 4** (falošné (pravda v B ≤ 0), ten istý kandidát v krokoch 5, 9, 8): 0/50 = 0.0 % (0.0–7.1)
- medzi svetmi, ktoré krokom 4 neprešli (n = 26, orientačné): WF 0/26 = 0.0 % (0.0–13.2), trezor 0/26 = 0.0 % (0.0–13.2), WF ∧ trezor 0/26 = 0.0 % (0.0–13.2), všetky 5–8 (falošné (pravda v B ≤ 0)) 0/26 = 0.0 % (0.0–13.2)

**h_nmax** (n = 50, bez víťaza 0)

- krok 4 prejde: 23/50 = 46.0 % (31.8–60.7)
- so všetkými krokmi (falošné (pravda v B ≤ 0)): 0/50 = 0.0 % (0.0–7.1)
- **bez kroku 4** (falošné (pravda v B ≤ 0), ten istý kandidát v krokoch 5, 9, 8): 0/50 = 0.0 % (0.0–7.1)
- medzi svetmi, ktoré krokom 4 neprešli (n = 27, orientačné): WF 1/27 = 3.7 % (0.1–19.0), trezor 0/27 = 0.0 % (0.0–12.8), WF ∧ trezor 0/27 = 0.0 % (0.0–12.8), všetky 5–8 (falošné (pravda v B ≤ 0)) 0/27 = 0.0 % (0.0–12.8)

## Populačná výhoda kandidáta v trezore (klasifikácia podľa 08 § 1)

| skupina | n | PF_pop medián | ≤ 1,00 | (1,00; 1,10) | ≥ 1,10 | ≥ 1,15 | ≥ 1,20 | P(trezor) pri PF_pop ≥ 1,10 | P(trezor) pri (1,00; 1,10) |
|---|---|---|---|---|---|---|---|---|---|
| referencia PF 1,50 / 1 000 | 623 | 1.416 | 0 | 0 | 623 | 622 | 616 | 405/623 = 65 % (61–69) | — |
| referencia PF 1,30 / 1 000 | 542 | 1.219 | 0 | 15 | 527 | 484 | 344 | 52/527 = 10 % (7–13) | 0/15 = 0 % (0–22) |
| PF 1,50, ES (L 10,7 r.) | 100 | 1.427 | 0 | 0 | 100 | 100 | 100 | 100/100 = 100 % (96–100) | — |
| PF 1,50, 6E (L 5,7 r.) | 99 | 1.430 | 0 | 0 | 99 | 99 | 99 | 82/99 = 83 % (74–90) | — |
| PF 1,50, MGC (L 2,7 r.) | 100 | 1.408 | 0 | 0 | 100 | 100 | 100 | 69/100 = 69 % (59–78) | — |
| PF 1,50, BTC (L 3,1 r.) | 100 | 1.420 | 0 | 0 | 100 | 100 | 100 | 58/100 = 58 % (48–68) | — |
| univerzálna výhoda s filtrom režimu | 100 | 1.398 | 0 | 0 | 100 | 100 | 96 | 45/100 = 45 % (35–55) | — |
| výhoda len v režime vysokej volatility | 55 | 1.355 | 4 | 2 | 49 | 49 | 48 | 5/49 = 10 % (3–22) | 0/2 = 0 % (0–84) |

