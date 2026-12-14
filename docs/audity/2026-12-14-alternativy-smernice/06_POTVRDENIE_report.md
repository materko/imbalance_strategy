# Nezávislé potvrdenie `prod · K8 · diag` — confirm_alt

Svetov 6730 (trvalé technické chyby 0, zopakované 0), 8.31 h jadra. Izolácia OK: spustení 1, s koncovým záznamom 1 (prerušených 0), odtlačkov 1; kód c15d32e90fc39b62; vstupy calibration.json 6a0b51cb845a, vaults.json d00f48887d2f.

## Verdikt (05_PLAN_POTVRDENIA.md, časť E)

| otázka | výsledok |
|---|---|
| ochrana pred falošnými schváleniami | **splnená** — H1 agregát splnené, H3 pôvodné nuly splnené, H4 GARCH nepodmienene splnené, H2 druhy: nmax splnené, ncorr splnené, nwide splnené, lonly splnené, lpart splnené, nacorr splnené, garch splnené, rfake splnené, ncost splnené |
| dosiahnutá sila (PF 1,50 / PF 1,30) | pozri sekciu Sila |
| cieľ 80 % | PF 1,50: preukázane nesplnený, PF 1,30: preukázane nesplnený |
| nedostatočná vzorka | nie; technicky neplatné skupiny (chyby > 1 %): žiadne |
| **celkovo** | **čiastočne potvrdené (cieľ 80 % — PF 1,50 preukázane nesplnený, PF 1,30 preukázane nesplnený)** |

## Ochrana pred falošnými schváleniami (primárny variant `prod · K8 · diag`)

Individuálne intervaly: presné 95 %. Simultánne: Bonferroni cez 21 intervalov ochrany (spoločná hladina 95 %). Rozhoduje individuálne kritérium každej podmienky; všetky musia platiť naraz (intersection-union).

### Náročné nuly po druhoch

| druh | svetov (pevná predpona / spolu) | P(krok 4) v predpone | nepodmienené FP, 95 % | simultánne | podmienené: prvých 80 po kroku 4 | 95 % | MCSE (b. b.) | simultánne | z toho pravda v B > 0 | kritérium < 5 % |
|---|---|---|---|---|---|---|---|---|---|---|
| náhodné maximá (1 000 epoch, málo korelované varianty) | 190 / 190 | 46 % | 0/190 = 0.00 % (0.00–1.92) | do 3.48 % | 80 | 0/80 = 0.0 % (0.0–4.5) | 0.0 | do 8.1 % | 0 | **splnené** |
| korelované varianty (1 000 epoch) | 300 / 300 | 36 % | 0/300 = 0.00 % (0.00–1.22) | do 2.22 % | 80 | 0/80 = 0.0 % (0.0–4.5) | 0.0 | do 8.1 % | 0 | **splnené** |
| náhodné široké plató (len L) | 110 / 110 | 94 % | 0/110 = 0.00 % (0.00–3.30) | do 5.94 % | 80 | 0/80 = 0.0 % (0.0–4.5) | 0.0 | do 8.1 % | 0 | **splnené** |
| dočasná výhoda: celé L | 110 / 110 | 98 % | 0/110 = 0.00 % (0.00–3.30) | do 5.94 % | 80 | 0/80 = 0.0 % (0.0–4.5) | 0.0 | do 8.1 % | 0 | **splnené** |
| dočasná výhoda: 1. polovica L | 140 / 140 | 62 % | 0/140 = 0.00 % (0.00–2.60) | do 4.70 % | 80 | 0/80 = 0.0 % (0.0–4.5) | 0.0 | do 8.1 % | 0 | **splnené** |
| autokorelácia výsledkov | 500 / 500 | 17 % | 0/500 = 0.00 % (0.00–0.74) | do 1.34 % | 80 | 0/80 = 0.0 % (0.0–4.5) | 0.0 | do 8.1 % | 0 | **splnené** |
| zhluky volatility (GARCH) | 2700 / 2700 | 4 % | 0/2700 = 0.00 % (0.00–0.14) | do 0.25 % | 80 | 0/80 = 0.0 % (0.0–4.5) | 0.0 | do 8.1 % | 0 | **splnené** |
| náhodná režimová výhoda | 170 / 170 | 51 % | 0/170 = 0.00 % (0.00–2.15) | do 3.88 % | 80 | 0/80 = 0.0 % (0.0–4.5) | 0.0 | do 8.1 % | 0 | **splnené** |
| nulová čistá výhoda po nákladoch | 240 / 240 | 37 % | 0/240 = 0.00 % (0.00–1.53) | do 2.77 % | 80 | 0/80 = 0.0 % (0.0–4.5) | 0.0 | do 8.1 % | 0 | **splnené** |

**Agregované podmienené FP** — rovnomerne vážená zmes deviatich druhov náročných núl po prechode krokom 4 (80 svetov na druh): 0/720 = 0.00 % (0.00–0.51), MCSE 0.0 b. b., simultánne do 0.93 %. Kritérium < 1 %: **splnené**.

Interval agregátu je binomický pre n = 720 pri rôznych p druhov (Poissonovo-binomické rozdelenie). Pri pevnom počte svetov na druh je P(K ≤ c) ≤ P(Bin(n, p̄) ≤ c) pre c ≤ n·p̄ − 1 (Hoeffding 1956, veta 4); pri limite 1 % je n·p̄ = 7.2, takže pre c ≤ 6 je horná hranica konzervatívna (platná).

Stĺpec „pravda v B > 0“: svety po kroku 4, ktorých kandidát má v B skutočnú kladnú čistú hodnotu (napr. `rfake`, keď náhodný režim B zhodou padne na výhodný). Podľa definície z ALT2 nemôžu byť falošným schválením a zostávajú v menovateli; uvádzajú sa, aby bolo vidno, koľko z nich nie je nulou.

### Nepodmienené falošné schválenia

| skupina | 95 % | MCSE (b. b.) | simultánne | kritérium |
|---|---|---|---|---|
| bez výhody, 600 obchodov | 0/70 = 0.00 % (0.00–5.13) | 0.0 | | |
| bez výhody, 1 000 obchodov | 0/70 = 0.00 % (0.00–5.13) | 0.0 | | |
| bez výhody, 2 000 obchodov | 0/70 = 0.00 % (0.00–5.13) | 0.0 | | |
| bez výhody, ES | 0/70 = 0.00 % (0.00–5.13) | 0.0 | | |
| bez výhody, MGC | 0/70 = 0.00 % (0.00–5.13) | 0.0 | | |
| filter režimu bez výhody | 0/70 = 0.00 % (0.00–5.13) | 0.0 | | |
| **pôvodné nuly spolu** | 0/420 = 0.00 % (0.00–0.87) | 0.0 | do 1.59 % | 0 FP a < 1 %: **splnené** |
| **GARCH nepodmienene (hlavná metrika GARCH, H4)** | 0/2700 = 0.00 % (0.00–0.14) | 0.0 | do 0.25 % | < 1 %: **splnené** |
| celý proces: všetky nulové svety (pevné vzorky) | 0/4880 = 0.00 % (0.00–0.08) | 0.0 | do 0.14 % | len report |
| celý proces: priemer cez 15 scenárov s rovnakou váhou | 0.00 % | | | len report |

Nepodmienené FP každého druhu náročnej nuly sa počíta len z **pevnej predpony** seedov (pevné n, nezávislé od priebehu), nie z adaptívne predĺženej vzorky; preto je bežný binomický interval platný. Podmienená vzorka = prvých 80 prechodov krokom 4 v poradí seedu: svety sú nezávislé a o zaradení rozhoduje len krok 4, takže je to i. i. d. vzorka pevnej veľkosti z podmieneného rozdelenia.

## Štatistická sila

| scenár | variant | n | 🟡 | sila, 95 % CI | MCSE (b. b.) | FN | cieľ 80 % |
|---|---|---|---|---|---|---|---|
| referencia PF 1,50 / 1 000 | `prod · K8 · diag` | 625 | 307 | 307/625 = 49.1 % (45.1–53.1) | 2.0 | 50.9 % | preukázane nesplnený |
| referencia PF 1,50 / 1 000 | `prod · prod · hard` | 625 | 159 | 159/625 = 25.4 % (22.1–29.0) | 1.7 | 74.6 % |  |
| referencia PF 1,50 / 1 000 | `prod · K4 · diag` | 625 | 302 | 302/625 = 48.3 % (44.3–52.3) | 2.0 | 51.7 % |  |
| referencia PF 1,50 / 1 000 | `prod · K8b75 · diag` | 625 | 301 | 301/625 = 48.2 % (44.2–52.2) | 2.0 | 51.8 % |  |
| referencia PF 1,30 / 1 000 | `prod · K8 · diag` | 625 | 30 | 30/625 = 4.8 % (3.3–6.8) | 0.9 | 95.2 % | preukázane nesplnený |
| referencia PF 1,30 / 1 000 | `prod · prod · hard` | 625 | 9 | 9/625 = 1.4 % (0.7–2.7) | 0.5 | 98.6 % |  |
| referencia PF 1,30 / 1 000 | `prod · K4 · diag` | 625 | 26 | 26/625 = 4.2 % (2.7–6.0) | 0.8 | 95.8 % |  |
| referencia PF 1,30 / 1 000 | `prod · K8b75 · diag` | 625 | 26 | 26/625 = 4.2 % (2.7–6.0) | 0.8 | 95.8 % |  |
| PF 1,50, ES (L 10,7 r.) | `prod · K8 · diag` | 100 | 97 | 97/100 = 97.0 % (91.5–99.4) | 1.7 | 3.0 % | splnený |
| PF 1,50, ES (L 10,7 r.) | `prod · prod · hard` | 100 | 0 | 0/100 = 0.0 % (0.0–3.6) | 0.0 | 100.0 % |  |
| PF 1,50, ES (L 10,7 r.) | `prod · K4 · diag` | 100 | 100 | 100/100 = 100.0 % (96.4–100.0) | 0.0 | 0.0 % |  |
| PF 1,50, ES (L 10,7 r.) | `prod · K8b75 · diag` | 100 | 98 | 98/100 = 98.0 % (93.0–99.8) | 1.4 | 2.0 % |  |
| PF 1,50, 6E (L 5,7 r.) | `prod · K8 · diag` | 100 | 72 | 72/100 = 72.0 % (62.1–80.5) | 4.5 | 28.0 % | nepreukázaný |
| PF 1,50, 6E (L 5,7 r.) | `prod · prod · hard` | 100 | 13 | 13/100 = 13.0 % (7.1–21.2) | 3.4 | 87.0 % |  |
| PF 1,50, 6E (L 5,7 r.) | `prod · K4 · diag` | 100 | 74 | 74/100 = 74.0 % (64.3–82.3) | 4.4 | 26.0 % |  |
| PF 1,50, 6E (L 5,7 r.) | `prod · K8b75 · diag` | 100 | 74 | 74/100 = 74.0 % (64.3–82.3) | 4.4 | 26.0 % |  |
| PF 1,50, MGC (L 2,7 r.) | `prod · K8 · diag` | 100 | 43 | 43/100 = 43.0 % (33.1–53.3) | 5.0 | 57.0 % | preukázane nesplnený |
| PF 1,50, MGC (L 2,7 r.) | `prod · prod · hard` | 100 | 39 | 39/100 = 39.0 % (29.4–49.3) | 4.9 | 61.0 % |  |
| PF 1,50, MGC (L 2,7 r.) | `prod · K4 · diag` | 100 | 54 | 54/100 = 54.0 % (43.7–64.0) | 5.0 | 46.0 % |  |
| PF 1,50, MGC (L 2,7 r.) | `prod · K8b75 · diag` | 100 | 52 | 52/100 = 52.0 % (41.8–62.1) | 5.0 | 48.0 % |  |
| PF 1,50, BTC (L 3,1 r.) | `prod · K8 · diag` | 100 | 44 | 44/100 = 44.0 % (34.1–54.3) | 5.0 | 56.0 % | preukázane nesplnený |
| PF 1,50, BTC (L 3,1 r.) | `prod · prod · hard` | 100 | 29 | 29/100 = 29.0 % (20.4–38.9) | 4.5 | 71.0 % |  |
| PF 1,50, BTC (L 3,1 r.) | `prod · K4 · diag` | 100 | 42 | 42/100 = 42.0 % (32.2–52.3) | 4.9 | 58.0 % |  |
| PF 1,50, BTC (L 3,1 r.) | `prod · K8b75 · diag` | 100 | 38 | 38/100 = 38.0 % (28.5–48.3) | 4.9 | 62.0 % |  |
| univerzálna výhoda s filtrom režimu | `prod · K8 · diag` | 100 | 17 | 17/100 = 17.0 % (10.2–25.8) | 3.8 | 83.0 % | preukázane nesplnený |
| univerzálna výhoda s filtrom režimu | `prod · prod · hard` | 100 | 6 | 6/100 = 6.0 % (2.2–12.6) | 2.4 | 94.0 % |  |
| univerzálna výhoda s filtrom režimu | `prod · K4 · diag` | 100 | 28 | 28/100 = 28.0 % (19.5–37.9) | 4.5 | 72.0 % |  |
| univerzálna výhoda s filtrom režimu | `prod · K8b75 · diag` | 100 | 26 | 26/100 = 26.0 % (17.7–35.7) | 4.4 | 74.0 % |  |
| výhoda len v režime vysokej volatility | `prod · K8 · diag` | 100 | 0 | 0/100 = 0.0 % (0.0–3.6) | 0.0 | 100.0 % | preukázane nesplnený |
| výhoda len v režime vysokej volatility | `prod · prod · hard` | 100 | 0 | 0/100 = 0.0 % (0.0–3.6) | 0.0 | 100.0 % |  |
| výhoda len v režime vysokej volatility | `prod · K4 · diag` | 100 | 0 | 0/100 = 0.0 % (0.0–3.6) | 0.0 | 100.0 % |  |
| výhoda len v režime vysokej volatility | `prod · K8b75 · diag` | 100 | 0 | 0/100 = 0.0 % (0.0–3.6) | 0.0 | 100.0 % |  |

## Kroky — `prod · K8 · diag`

Bunka: počet svetov po kroku · kumulatívne % / podmienené %. Základ je **pevná vzorka** skupiny (pri náročných nulách pevná predpona); pri náročných nulách druhý riadok „podmienene“ = prvých 80 prechodov krokom 4 (kroky 5–8). Svety z predĺženia sú len v stĺpci „spolu“ (bez intervalu: n je adaptívne).

| skupina | vzorka | n | spolu (chyby / zopakované) | 4 ladenie | 5 plató | 6 WF | 9 odolnosť | 8 trezor | 🟡 (95 %) | MCSE (b. b.) | s / svet |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bez výhody, 600 obchodov | pevná | 70 | 70 (0 / 0) | 1 · 1 / 1 | 1 · 1 / 100 | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0/70 = 0.0 % (0.0–5.1) | 0.0 | 1 |
| bez výhody, 1 000 obchodov | pevná | 70 | 70 (0 / 0) | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0 · 0 / — | 0 · 0 / — | 0/70 = 0.0 % (0.0–5.1) | 0.0 | 2 |
| bez výhody, 2 000 obchodov | pevná | 70 | 70 (0 / 0) | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0 · 0 / — | 0 · 0 / — | 0/70 = 0.0 % (0.0–5.1) | 0.0 | 2 |
| bez výhody, ES | pevná | 70 | 70 (0 / 0) | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0 · 0 / — | 0 · 0 / — | 0/70 = 0.0 % (0.0–5.1) | 0.0 | 4 |
| bez výhody, MGC | pevná | 70 | 70 (0 / 0) | 4 · 6 / 6 | 4 · 6 / 100 | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0/70 = 0.0 % (0.0–5.1) | 0.0 | 1 |
| filter režimu bez výhody | pevná | 70 | 70 (0 / 0) | 7 · 10 / 10 | 1 · 1 / 14 | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0/70 = 0.0 % (0.0–5.1) | 0.0 | 1 |
| náhodné maximá (1 000 epoch, málo korelované varianty) | pevná | 190 | 190 (0 / 0) | 87 · 46 / 46 | 14 · 7 / 16 | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0/190 = 0.0 % (0.0–1.9) | 0.0 | 5 |
| náhodné maximá (1 000 epoch, málo korelované varianty) | podmienene | 80 |  | 80 · 100 / 100 | 14 · 18 / 18 | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0/80 = 0.0 % (0.0–4.5) | 0.0 |  |
| korelované varianty (1 000 epoch) | pevná | 300 | 300 (0 / 0) | 107 · 36 / 36 | 107 · 36 / 100 | 7 · 2 / 7 | 7 · 2 / 100 | 0 · 0 / 0 | 0/300 = 0.0 % (0.0–1.2) | 0.0 | 5 |
| korelované varianty (1 000 epoch) | podmienene | 80 |  | 80 · 100 / 100 | 80 · 100 / 100 | 6 · 8 / 8 | 6 · 8 / 100 | 0 · 0 / 0 | 0/80 = 0.0 % (0.0–4.5) | 0.0 |  |
| náhodné široké plató (len L) | pevná | 110 | 110 (0 / 0) | 103 · 94 / 94 | 99 · 90 / 96 | 97 · 88 / 98 | 97 · 88 / 100 | 0 · 0 / 0 | 0/110 = 0.0 % (0.0–3.3) | 0.0 | 8 |
| náhodné široké plató (len L) | podmienene | 80 |  | 80 · 100 / 100 | 76 · 95 / 95 | 74 · 92 / 97 | 74 · 92 / 100 | 0 · 0 / 0 | 0/80 = 0.0 % (0.0–4.5) | 0.0 |  |
| dočasná výhoda: celé L | pevná | 110 | 110 (0 / 0) | 108 · 98 / 98 | 108 · 98 / 100 | 70 · 64 / 65 | 70 · 64 / 100 | 0 · 0 / 0 | 0/110 = 0.0 % (0.0–3.3) | 0.0 | 8 |
| dočasná výhoda: celé L | podmienene | 80 |  | 80 · 100 / 100 | 80 · 100 / 100 | 54 · 68 / 68 | 54 · 68 / 100 | 0 · 0 / 0 | 0/80 = 0.0 % (0.0–4.5) | 0.0 |  |
| dočasná výhoda: 1. polovica L | pevná | 140 | 140 (0 / 0) | 87 · 62 / 62 | 87 · 62 / 100 | 1 · 1 / 1 | 1 · 1 / 100 | 0 · 0 / 0 | 0/140 = 0.0 % (0.0–2.6) | 0.0 | 8 |
| dočasná výhoda: 1. polovica L | podmienene | 80 |  | 80 · 100 / 100 | 80 · 100 / 100 | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0/80 = 0.0 % (0.0–4.5) | 0.0 |  |
| autokorelácia výsledkov | pevná | 500 | 500 (0 / 0) | 86 · 17 / 17 | 86 · 17 / 100 | 36 · 7 / 42 | 31 · 6 / 86 | 0 · 0 / 0 | 0/500 = 0.0 % (0.0–0.7) | 0.0 | 1 |
| autokorelácia výsledkov | podmienene | 80 |  | 80 · 100 / 100 | 80 · 100 / 100 | 35 · 44 / 44 | 30 · 38 / 86 | 0 · 0 / 0 | 0/80 = 0.0 % (0.0–4.5) | 0.0 |  |
| zhluky volatility (GARCH) | pevná | 2700 | 2700 (0 / 0) | 121 · 4 / 4 | 121 · 4 / 100 | 4 · 0 / 3 | 3 · 0 / 75 | 0 · 0 / 0 | 0/2700 = 0.0 % (0.0–0.1) | 0.0 | 1 |
| zhluky volatility (GARCH) | podmienene | 80 |  | 80 · 100 / 100 | 80 · 100 / 100 | 3 · 4 / 4 | 3 · 4 / 100 | 0 · 0 / 0 | 0/80 = 0.0 % (0.0–4.5) | 0.0 |  |
| náhodná režimová výhoda | pevná | 170 | 170 (0 / 0) | 87 · 51 / 51 | 5 · 3 / 6 | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0/170 = 0.0 % (0.0–2.1) | 0.0 | 9 |
| náhodná režimová výhoda | podmienene | 80 |  | 80 · 100 / 100 | 5 · 6 / 6 | 0 · 0 / 0 | 0 · 0 / — | 0 · 0 / — | 0/80 = 0.0 % (0.0–4.5) | 0.0 |  |
| nulová čistá výhoda po nákladoch | pevná | 240 | 240 (0 / 0) | 89 · 37 / 37 | 89 · 37 / 100 | 7 · 3 / 8 | 7 · 3 / 100 | 0 · 0 / 0 | 0/240 = 0.0 % (0.0–1.5) | 0.0 | 1 |
| nulová čistá výhoda po nákladoch | podmienene | 80 |  | 80 · 100 / 100 | 80 · 100 / 100 | 7 · 9 / 9 | 7 · 9 / 100 | 0 · 0 / 0 | 0/80 = 0.0 % (0.0–4.5) | 0.0 |  |
| referencia PF 1,30 / 1 000 | pevná | 625 | 625 (0 / 0) | 542 · 87 / 87 | 542 · 87 / 100 | 259 · 41 / 48 | 254 · 41 / 98 | 30 · 5 / 12 | 30/625 = 4.8 % (3.3–6.8) | 0.9 | 8 |
| referencia PF 1,50 / 1 000 | pevná | 625 | 625 (0 / 0) | 623 · 100 / 100 | 623 · 100 / 100 | 460 · 74 / 74 | 460 · 74 / 100 | 307 · 49 / 67 | 307/625 = 49.1 % (45.1–53.1) | 2.0 | 8 |
| PF 1,50, ES (L 10,7 r.) | pevná | 100 | 100 (0 / 0) | 100 · 100 / 100 | 100 · 100 / 100 | 97 · 97 / 97 | 97 · 97 / 100 | 97 · 97 / 100 | 97/100 = 97.0 % (91.5–99.4) | 1.7 | 15 |
| PF 1,50, 6E (L 5,7 r.) | pevná | 100 | 100 (0 / 0) | 99 · 99 / 99 | 99 · 99 / 100 | 86 · 86 / 87 | 86 · 86 / 100 | 72 · 72 / 84 | 72/100 = 72.0 % (62.1–80.5) | 4.5 | 12 |
| PF 1,50, MGC (L 2,7 r.) | pevná | 100 | 100 (0 / 0) | 100 · 100 / 100 | 100 · 100 / 100 | 65 · 65 / 65 | 64 · 64 / 98 | 43 · 43 / 67 | 43/100 = 43.0 % (33.1–53.3) | 5.0 | 8 |
| PF 1,50, BTC (L 3,1 r.) | pevná | 100 | 100 (0 / 0) | 100 · 100 / 100 | 100 · 100 / 100 | 83 · 83 / 83 | 83 · 83 / 100 | 44 · 44 / 53 | 44/100 = 44.0 % (34.1–54.3) | 5.0 | 8 |
| univerzálna výhoda s filtrom režimu | pevná | 100 | 100 (0 / 0) | 100 · 100 / 100 | 92 · 92 / 92 | 41 · 41 / 45 | 40 · 40 / 98 | 17 · 17 / 42 | 17/100 = 17.0 % (10.2–25.8) | 3.8 | 7 |
| výhoda len v režime vysokej volatility | pevná | 100 | 100 (0 / 0) | 55 · 55 / 55 | 5 · 5 / 9 | 1 · 1 / 20 | 1 · 1 / 100 | 0 · 0 / 0 | 0/100 = 0.0 % (0.0–3.6) | 0.0 | 9 |

## Dôvody zamietnutia (prvý neúspešný krok, `prod · K8 · diag`)

| skupina | dôvody | trezor: medián t / t_req (dosiahli trezor) |
|---|---|---|
| bez výhody, 600 obchodov | 4 ladenie 69, 6 WF (pf_ok, wfe_ok, positive_ok) 1 | — |
| bez výhody, 1 000 obchodov | 4 ladenie 70 | — |
| bez výhody, 2 000 obchodov | 4 ladenie 70 | — |
| bez výhody, ES | 4 ladenie 70 | — |
| bez výhody, MGC | 4 ladenie 66, 6 WF (pf_ok, wfe_ok, positive_ok) 2, 6 WF (pf_ok, positive_ok) 1, 6 WF (positive_ok) 1 | — |
| filter režimu bez výhody | 4 ladenie 63, 5 plató 6, 6 WF (pf_ok, wfe_ok, positive_ok) 1 | — |
| náhodné maximá (1 000 epoch, málo korelované varianty) | 4 ladenie 103, 5 plató 73, 6 WF (pf_ok, wfe_ok, positive_ok) 13, 6 WF (pf_ok, wfe_ok) 1 | — |
| náhodné maximá (1 000 epoch, málo korelované varianty) — podmienene | 5 plató 66, 6 WF (pf_ok, wfe_ok, positive_ok) 13, 6 WF (pf_ok, wfe_ok) 1 | — |
| korelované varianty (1 000 epoch) | 4 ladenie 193, 6 WF (pf_ok, wfe_ok, positive_ok) 80, 6 WF (positive_ok) 15, 8 trezor 7, 6 WF (pf_ok, wfe_ok) 2, 6 WF (pf_ok, positive_ok) 2, 6 WF (wfe_ok) 1 | 0.66 / 3.77 |
| korelované varianty (1 000 epoch) — podmienene | 6 WF (pf_ok, wfe_ok, positive_ok) 60, 6 WF (positive_ok) 9, 8 trezor 6, 6 WF (pf_ok, wfe_ok) 2, 6 WF (pf_ok, positive_ok) 2, 6 WF (wfe_ok) 1 | 0.24 / 3.77 |
| náhodné široké plató (len L) | 8 trezor 97, 4 ladenie 7, 5 plató 4, 6 WF (wfe_ok, positive_ok) 2 | -0.69 / 3.77 |
| náhodné široké plató (len L) — podmienene | 8 trezor 74, 5 plató 4, 6 WF (wfe_ok, positive_ok) 2 | -0.70 / 3.77 |
| dočasná výhoda: celé L | 8 trezor 70, 6 WF (pf_ok, wfe_ok, positive_ok) 15, 6 WF (wfe_ok) 9, 6 WF (positive_ok) 6, 6 WF (wfe_ok, positive_ok) 5, 6 WF (pf_ok, wfe_ok) 3, 4 ladenie 2 | -0.50 / 3.77 |
| dočasná výhoda: celé L — podmienene | 8 trezor 54, 6 WF (pf_ok, wfe_ok, positive_ok) 11, 6 WF (wfe_ok) 6, 6 WF (wfe_ok, positive_ok) 3, 6 WF (pf_ok, wfe_ok) 3, 6 WF (positive_ok) 3 | -0.65 / 3.77 |
| dočasná výhoda: 1. polovica L | 6 WF (pf_ok, wfe_ok, positive_ok) 66, 4 ladenie 53, 6 WF (wfe_ok, positive_ok) 9, 6 WF (pf_ok, wfe_ok) 8, 6 WF (wfe_ok) 3, 8 trezor 1 | -1.41 / 3.77 |
| dočasná výhoda: 1. polovica L — podmienene | 6 WF (pf_ok, wfe_ok, positive_ok) 62, 6 WF (wfe_ok, positive_ok) 8, 6 WF (pf_ok, wfe_ok) 8, 6 WF (wfe_ok) 2 | — |
| autokorelácia výsledkov | 4 ladenie 414, 8 trezor 31, 6 WF (pf_ok, wfe_ok, positive_ok) 27, 6 WF (positive_ok) 8, 9 odolnosť 5, 6 WF (wfe_ok) 5, 6 WF (wfe_ok, positive_ok) 4, 6 WF (pf_ok, positive_ok) 3, 6 WF (pf_ok, wfe_ok) 2, 6 WF (pf_ok) 1 | -0.34 / 3.77 |
| autokorelácia výsledkov — podmienene | 8 trezor 30, 6 WF (pf_ok, wfe_ok, positive_ok) 25, 6 WF (positive_ok) 5, 9 odolnosť 5, 6 WF (wfe_ok) 5, 6 WF (wfe_ok, positive_ok) 4, 6 WF (pf_ok, positive_ok) 3, 6 WF (pf_ok, wfe_ok) 2, 6 WF (pf_ok) 1 | -0.23 / 3.77 |
| zhluky volatility (GARCH) | 4 ladenie 2579, 6 WF (pf_ok, wfe_ok, positive_ok) 83, 6 WF (positive_ok) 20, 6 WF (pf_ok, positive_ok) 10, 6 WF (pf_ok) 3, 8 trezor 3, 6 WF (wfe_ok, positive_ok) 1, 9 odolnosť 1 | -2.27 / 3.77 |
| zhluky volatility (GARCH) — podmienene | 6 WF (pf_ok, wfe_ok, positive_ok) 57, 6 WF (positive_ok) 12, 6 WF (pf_ok, positive_ok) 6, 8 trezor 3, 6 WF (pf_ok) 2 | -2.27 / 3.77 |
| náhodná režimová výhoda | 4 ladenie 83, 5 plató 82, 6 WF (pf_ok, wfe_ok, positive_ok) 5 | — |
| náhodná režimová výhoda — podmienene | 5 plató 75, 6 WF (pf_ok, wfe_ok, positive_ok) 5 | — |
| nulová čistá výhoda po nákladoch | 4 ladenie 151, 6 WF (pf_ok, wfe_ok, positive_ok) 64, 6 WF (wfe_ok, positive_ok) 8, 8 trezor 7, 6 WF (pf_ok, wfe_ok) 4, 6 WF (pf_ok) 3, 6 WF (pf_ok, positive_ok) 2, 6 WF (positive_ok) 1 | -0.76 / 3.77 |
| nulová čistá výhoda po nákladoch — podmienene | 6 WF (pf_ok, wfe_ok, positive_ok) 58, 8 trezor 7, 6 WF (wfe_ok, positive_ok) 7, 6 WF (pf_ok, wfe_ok) 4, 6 WF (pf_ok) 2, 6 WF (pf_ok, positive_ok) 2 | -0.76 / 3.77 |
| referencia PF 1,30 / 1 000 | 8 trezor 224, 6 WF (pf_ok, wfe_ok, positive_ok) 141, 4 ladenie 83, 6 WF (pf_ok, wfe_ok) 44, 6 WF (wfe_ok) 37, 6 WF (positive_ok) 34, 🟡 30, 6 WF (wfe_ok, positive_ok) 20, 6 WF (pf_ok, positive_ok) 5, 9 odolnosť 5, 6 WF (pf_ok) 2 | 2.50 / 3.77 |
| referencia PF 1,50 / 1 000 | 🟡 307, 8 trezor 153, 6 WF (wfe_ok) 77, 6 WF (pf_ok, wfe_ok, positive_ok) 30, 6 WF (wfe_ok, positive_ok) 25, 6 WF (pf_ok, wfe_ok) 16, 6 WF (positive_ok) 15, 4 ladenie 2 | 4.23 / 3.77 |
| PF 1,50, ES (L 10,7 r.) | 🟡 97, 6 WF (wfe_ok) 3 | 5.61 / 3.17 |
| PF 1,50, 6E (L 5,7 r.) | 🟡 72, 8 trezor 14, 6 WF (wfe_ok) 9, 6 WF (positive_ok) 3, 6 WF (pf_ok, wfe_ok) 1, 4 ladenie 1 | 5.08 / 3.79 |
| PF 1,50, MGC (L 2,7 r.) | 🟡 43, 8 trezor 21, 6 WF (pf_ok, wfe_ok, positive_ok) 11, 6 WF (positive_ok) 10, 6 WF (wfe_ok, positive_ok) 7, 6 WF (wfe_ok) 4, 6 WF (pf_ok, wfe_ok) 3, 9 odolnosť 1 | 4.34 / 3.70 |
| PF 1,50, BTC (L 3,1 r.) | 🟡 44, 8 trezor 39, 6 WF (wfe_ok) 7, 6 WF (wfe_ok, positive_ok) 3, 6 WF (positive_ok) 3, 6 WF (pf_ok, wfe_ok) 2, 6 WF (pf_ok, wfe_ok, positive_ok) 2 | 4.15 / 4.03 |
| univerzálna výhoda s filtrom režimu | 8 trezor 23, 6 WF (pf_ok, wfe_ok, positive_ok) 18, 🟡 17, 6 WF (wfe_ok, positive_ok) 12, 6 WF (positive_ok) 10, 5 plató 8, 6 WF (wfe_ok) 7, 6 WF (pf_ok, wfe_ok) 4, 9 odolnosť 1 | 3.63 / 3.77 |
| výhoda len v režime vysokej volatility | 5 plató 50, 4 ladenie 45, 8 trezor 1, 6 WF (positive_ok) 1, 6 WF (pf_ok, positive_ok) 1, 6 WF (pf_ok, wfe_ok, positive_ok) 1, 6 WF (pf_ok, wfe_ok) 1 | 1.20 / 3.77 |

## Obchody a efektívny počet pozorovaní (kandidát kroku 4; mediány cez svety)

n_eff = n / (1 + 2 Σ ρ_k), súčet autokorelácií výsledkov obchodov v poradí uzavretia po prvé ρ_k ≤ 0 (najviac 20 oneskorení); záporná autokorelácia sa nezapočíta, takže n_eff ≤ n (`alternatives.n_eff`).

| skupina | obchody L | n_eff L | ρ₁ L | obchody po rokoch L | WF K8: okno min / medián | okien < 30 | min. obch. režimu v okne | obchody trezor | n_eff trezor |
|---|---|---|---|---|---|---|---|---|---|
| bez výhody, 600 obchodov | 525 | 509 | 0.016 | 161 / 155 / 143 / 66 | 28 / 37 | 1 | 0 | 464 | 464 |
| bez výhody, 1 000 obchodov | — | | | | | | | | |
| bez výhody, 2 000 obchodov | — | | | | | | | | |
| bez výhody, ES | — | | | | | | | | |
| bez výhody, MGC | 628 | 617 | -0.006 | 235 / 240 / 152 | 28 / 36 | 1 | 0 | 722 | 722 |
| filter režimu bez výhody | 294 | 242 | 0.061 | 99 / 73 / 61 / 40 | 8 / 53 | 2 | 0 | 223 | 218 |
| náhodné maximá (1 000 epoch, málo korelované varianty) | 281 | 266 | -0.008 | 83 / 83 / 82 / 33 | 14 / 20 | 8 | 0 | 240 | 227 |
| korelované varianty (1 000 epoch) | 282 | 271 | -0.016 | 81 / 82 / 83 / 34 | 14 / 20 | 8 | 0 | 239 | 232 |
| náhodné široké plató (len L) | 803 | 786 | -0.001 | 235 / 236 / 236 / 95 | 48 / 57 | 0 | 0 | 692 | 672 |
| dočasná výhoda: celé L | 804 | 777 | 0.001 | 237 / 237 / 234 / 99 | 47 / 57 | 0 | 0 | 689 | 676 |
| dočasná výhoda: 1. polovica L | 806 | 783 | 0.001 | 237 / 237 / 236 / 96 | 48 / 57 | 0 | 0 | 692 | 684 |
| autokorelácia výsledkov | 807 | 622 | 0.037 | 236 / 237 / 236 / 97 | 48 / 57 | 0 | 0 | 693 | 403 |
| zhluky volatility (GARCH) | 804 | 611 | 0.049 | 234 / 238 / 236 / 96 | 48 / 57 | 0 | 0 | 690 | 664 |
| náhodná režimová výhoda | 616 | 588 | -0.004 | 200 / 154 / 154 / 76 | 0 / 105 | 2 | 0 | 470 | 442 |
| nulová čistá výhoda po nákladoch | 278 | 267 | -0.015 | 81 / 82 / 82 / 33 | 13 / 20 | 8 | 0 | 240 | 230 |
| referencia PF 1,30 / 1 000 | 805 | 789 | -0.003 | 236 / 235 / 236 / 97 | 48 / 57 | 0 | 0 | 689 | 670 |
| referencia PF 1,50 / 1 000 | 806 | 790 | -0.006 | 237 / 236 / 236 / 97 | 48 / 57 | 0 | 0 | 692 | 674 |
| PF 1,50, ES (L 10,7 r.) | 2567 | 2538 | -0.002 | 242 / 244 / 242 / 237 / 240 / 242 / 241 / 238 / 241 / 241 / 162 | 242 / 263 | 0 | 22 | 1098 | 1080 |
| PF 1,50, 6E (L 5,7 r.) | 1380 | 1364 | -0.003 | 239 / 240 / 241 / 238 / 240 / 178 | 101 / 114 | 0 | 0 | 944 | 919 |
| PF 1,50, MGC (L 2,7 r.) | 638 | 632 | -0.015 | 239 / 240 / 160 | 29 / 36 | 1 | 0 | 723 | 703 |
| PF 1,50, BTC (L 3,1 r.) | 733 | 721 | -0.008 | 238 / 240 / 254 | 39 / 47 | 0 | 0 | 701 | 692 |
| univerzálna výhoda s filtrom režimu | 800 | 780 | -0.005 | 232 / 235 / 231 / 95 | 0 / 54 | 2 | 0 | 682 | 644 |
| výhoda len v režime vysokej volatility | 613 | 587 | 0.009 | 170 / 158 / 169 / 90 | 0 / 112 | 2 | 0 | 504 | 476 |

## Párové porovnania (exploratívne, bez vplyvu na verdikt)

Pevné vzorky (pri náročných nulách aj podmienená vzorka). b = schválil primárny a porovnávaný nie, c = naopak; p = presný McNemar; rozdiel = primárny − porovnávaný v b. b., 95 % CI Newcombe (metóda 10).

| skupina | porovnávaný | n | primárny / porovnávaný 🟡 | b / c | p | rozdiel (95 % CI) |
|---|---|---|---|---|---|---|
| referencia PF 1,30 / 1 000 | `prod · prod · hard` | 625 | 30 / 9 | 24 / 3 | 4.92e-05 | +3.4 (+1.8 až +5.2) |
| referencia PF 1,30 / 1 000 | `prod · K4 · diag` | 625 | 30 / 26 | 13 / 9 | 0.523 | +0.6 (-0.9 až +2.3) |
| referencia PF 1,30 / 1 000 | `prod · K8b75 · diag` | 625 | 30 / 26 | 13 / 9 | 0.523 | +0.6 (-0.9 až +2.3) |
| referencia PF 1,50 / 1 000 | `prod · prod · hard` | 625 | 307 / 159 | 173 / 25 | 2.01e-28 | +23.7 (+19.6 až +27.6) |
| referencia PF 1,50 / 1 000 | `prod · K4 · diag` | 625 | 307 / 302 | 53 / 48 | 0.691 | +0.8 (-2.4 až +4.0) |
| referencia PF 1,50 / 1 000 | `prod · K8b75 · diag` | 625 | 307 / 301 | 61 / 55 | 0.643 | +1.0 (-2.4 až +4.3) |
| PF 1,50, ES (L 10,7 r.) | `prod · prod · hard` | 100 | 97 / 0 | 97 / 0 | 1.26e-29 | +97.0 (+90.4 až +99.0) |
| PF 1,50, ES (L 10,7 r.) | `prod · K4 · diag` | 100 | 97 / 100 | 0 / 3 | 0.25 | -3.0 (-8.5 až +1.2) |
| PF 1,50, ES (L 10,7 r.) | `prod · K8b75 · diag` | 100 | 97 / 98 | 1 / 2 | 1 | -1.0 (-6.4 až +4.0) |
| PF 1,50, 6E (L 5,7 r.) | `prod · prod · hard` | 100 | 72 / 13 | 59 / 0 | 3.47e-18 | +59.0 (+47.9 až +67.5) |
| PF 1,50, 6E (L 5,7 r.) | `prod · K4 · diag` | 100 | 72 / 74 | 4 / 6 | 0.754 | -2.0 (-8.6 až +4.6) |
| PF 1,50, 6E (L 5,7 r.) | `prod · K8b75 · diag` | 100 | 72 / 74 | 6 / 8 | 0.791 | -2.0 (-9.6 až +5.6) |
| PF 1,50, MGC (L 2,7 r.) | `prod · prod · hard` | 100 | 43 / 39 | 11 / 7 | 0.481 | +4.0 (-4.4 až +12.3) |
| PF 1,50, MGC (L 2,7 r.) | `prod · K4 · diag` | 100 | 43 / 54 | 6 / 17 | 0.0347 | -11.0 (-20.0 až -1.6) |
| PF 1,50, MGC (L 2,7 r.) | `prod · K8b75 · diag` | 100 | 43 / 52 | 6 / 15 | 0.0784 | -9.0 (-17.7 až +0.0) |
| PF 1,50, BTC (L 3,1 r.) | `prod · prod · hard` | 100 | 44 / 29 | 22 / 7 | 0.00813 | +15.0 (+4.6 až +24.9) |
| PF 1,50, BTC (L 3,1 r.) | `prod · K4 · diag` | 100 | 44 / 42 | 10 / 8 | 0.815 | +2.0 (-6.4 až +10.4) |
| PF 1,50, BTC (L 3,1 r.) | `prod · K8b75 · diag` | 100 | 44 / 38 | 14 / 8 | 0.286 | +6.0 (-3.3 až +15.1) |
| univerzálna výhoda s filtrom režimu | `prod · prod · hard` | 100 | 17 / 6 | 12 / 1 | 0.00342 | +11.0 (+4.0 až +18.9) |
| univerzálna výhoda s filtrom režimu | `prod · K4 · diag` | 100 | 17 / 28 | 3 / 14 | 0.0127 | -11.0 (-19.2 až -2.9) |
| univerzálna výhoda s filtrom režimu | `prod · K8b75 · diag` | 100 | 17 / 26 | 3 / 12 | 0.0352 | -9.0 (-16.9 až -1.3) |

Nevýznamný rozdiel nie je dôkaz rovnocennosti.

## Technické chyby

Žiadne trvalé.

