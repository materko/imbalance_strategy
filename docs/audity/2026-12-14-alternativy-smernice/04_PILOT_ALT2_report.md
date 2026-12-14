# Alternatívy smernice V2 — alt2

Behov 1500 (chýb 0), 2.46 h jadra, medián 5.5 s. Variantov 24. Všetky svety zjednoteným modelom (jedna pozícia, náklad fill v2 0,0329 R), vstupy trezoru zo snapshotu experimentu.

## Technické zlyhania (evidované zvlášť, nie sú to zamietnutia)

Žiadne.

## Súhrn variantov

Pravidlo výberu (03_METODIKA_ALT2 § 6). Spĺňa ho 24 z 24 variantov; poradie: `best · K8 · diag`, `cat · K8 · diag`, `none · K8 · diag`, `prod · K8 · diag`, `best · K4 · diag`. Výber z 24 variantov na tých istých svetoch je optimisticky skreslený — rozhoduje potvrdenie.

| variant (plató · WF · brána) | spĺňa § 6 | FP nepodmienené | FP po kroku 4 (95 % CI) | horná hranica Bonferroni ×24 | najhorší druh nuly | sila PF 1,50 / 1 000 | sila PF 1,30 / 1 000 | s / svet |
|---|---|---|---|---|---|---|---|---|
| `prod · prod · hard` (produkcia) | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 27 (19–36) | 1 (0–5) | 3.3 |
| `prod · prod · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 49 (39–59) | 3 (1–8) | 3.3 |
| `prod · K4 · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 27 (19–36) | 1 (0–5) | 3.1 |
| `prod · K4 · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 54 (44–63) | 4 (2–10) | 3.1 |
| `prod · K8 · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 9 (5–16) | 0 (0–4) | 3.2 |
| `prod · K8 · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 57 (47–66) | 4 (2–10) | 3.2 |
| `none · prod · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 27 (19–36) | 1 (0–5) | 3.2 |
| `none · prod · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 49 (39–59) | 3 (1–8) | 3.2 |
| `none · K4 · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 27 (19–36) | 1 (0–5) | 3.0 |
| `none · K4 · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 54 (44–63) | 4 (2–10) | 3.0 |
| `none · K8 · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 9 (5–16) | 0 (0–4) | 3.1 |
| `none · K8 · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 57 (47–66) | 4 (2–10) | 3.1 |
| `best · prod · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 27 (19–36) | 1 (0–5) | 3.2 |
| `best · prod · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 49 (39–59) | 3 (1–8) | 3.2 |
| `best · K4 · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 27 (19–36) | 1 (0–5) | 3.1 |
| `best · K4 · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 54 (44–63) | 4 (2–10) | 3.1 |
| `best · K8 · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 9 (5–16) | 0 (0–4) | 3.2 |
| `best · K8 · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 57 (47–66) | 4 (2–10) | 3.2 |
| `cat · prod · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 27 (19–36) | 1 (0–5) | 3.2 |
| `cat · prod · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 49 (39–59) | 3 (1–8) | 3.2 |
| `cat · K4 · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 27 (19–36) | 1 (0–5) | 3.0 |
| `cat · K4 · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 54 (44–63) | 4 (2–10) | 3.0 |
| `cat · K8 · hard` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 9 (5–16) | 0 (0–4) | 3.1 |
| `cat · K8 · diag` | ✓ | 0/240 | 0/480 = 0.0 (0.0–0.8) | 1.9 % | 0 % nulová čistá výhoda po nákladoch | 57 (47–66) | 4 (2–10) | 3.1 |

## Náročnejšie nuly — podmienene po kroku 4

P(krok 4) = podiel svetov, ktoré prejdú krokom 4 (kandidát PLATEAU); ďalej len tieto svety. Bunka = falošné schválenie po kroku 4 v %, 95 % CI (falošné = 🟡 a skutočná čistá hodnota kandidáta v B ≤ 0).

| nula | n | P(krok 4) | `prod · prod · hard` | `best · K8 · diag` | `cat · K8 · diag` | `none · K8 · diag` |
|---|---|---|---|---|---|---|
| náhodné maximá (1 000 epoch, málo korelované varianty) | 100 | 54 (44–63) | 0 (0–7) | 0 (0–7) | 0 (0–7) | 0 (0–7) |
| korelované varianty (1 000 epoch) | 100 | 33 (25–43) | 0 (0–10) | 0 (0–10) | 0 (0–10) | 0 (0–10) |
| náhodné široké plató (len L) | 100 | 92 (85–96) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| dočasná výhoda: celé L | 100 | 99 (95–100) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| dočasná výhoda: 1. polovica L | 100 | 75 (66–82) | 0 (0–5) | 0 (0–5) | 0 (0–5) | 0 (0–5) |
| autokorelácia výsledkov | 100 | 20 (13–29) | 0 (0–16) | 0 (0–16) | 0 (0–16) | 0 (0–16) |
| zhluky volatility (GARCH) | 100 | 3 (1–8) | 0 (0–56) | 0 (0–56) | 0 (0–56) | 0 (0–56) |
| náhodná režimová výhoda | 100 | 62 (52–71) | 0 (0–6) | 0 (0–6) | 0 (0–6) | 0 (0–6) |
| nulová čistá výhoda po nákladoch | 100 | 42 (33–52) | 0 (0–8) | 0 (0–8) | 0 (0–8) | 0 (0–8) |
| **spolu** | 900 | 480 svetov | 0.0 (0.0–0.8) | 0.0 (0.0–0.8) | 0.0 (0.0–0.8) | 0.0 (0.0–0.8) |

Kde sa náročné nuly zastavili (prvý neúspešný krok po kroku 4), produkcia a vybrané varianty:

| nula | variant | 5 plató | 6 WF | 9 odolnosť | 8 trezor | 🟡 |
|---|---|---|---|---|---|---|
| náhodné maximá (1 000 epoch, málo korelované varianty) | `prod · prod · hard` | 37 | 15 | 0 | 2 | 0 |
| náhodné maximá (1 000 epoch, málo korelované varianty) | `best · K8 · diag` | 48 | 5 | 0 | 1 | 0 |
| náhodné maximá (1 000 epoch, málo korelované varianty) | `cat · K8 · diag` | 37 | 14 | 0 | 3 | 0 |
| náhodné maximá (1 000 epoch, málo korelované varianty) | `none · K8 · diag` | 0 | 48 | 0 | 6 | 0 |
| korelované varianty (1 000 epoch) | `prod · prod · hard` | 0 | 33 | 0 | 0 | 0 |
| korelované varianty (1 000 epoch) | `best · K8 · diag` | 0 | 31 | 0 | 2 | 0 |
| korelované varianty (1 000 epoch) | `cat · K8 · diag` | 0 | 31 | 0 | 2 | 0 |
| korelované varianty (1 000 epoch) | `none · K8 · diag` | 0 | 31 | 0 | 2 | 0 |
| náhodné široké plató (len L) | `prod · prod · hard` | 3 | 33 | 0 | 56 | 0 |
| náhodné široké plató (len L) | `best · K8 · diag` | 3 | 3 | 0 | 86 | 0 |
| náhodné široké plató (len L) | `cat · K8 · diag` | 3 | 3 | 0 | 86 | 0 |
| náhodné široké plató (len L) | `none · K8 · diag` | 0 | 5 | 1 | 86 | 0 |
| dočasná výhoda: celé L | `prod · prod · hard` | 0 | 75 | 1 | 23 | 0 |
| dočasná výhoda: celé L | `best · K8 · diag` | 0 | 29 | 1 | 69 | 0 |
| dočasná výhoda: celé L | `cat · K8 · diag` | 0 | 29 | 1 | 69 | 0 |
| dočasná výhoda: celé L | `none · K8 · diag` | 0 | 29 | 1 | 69 | 0 |
| dočasná výhoda: 1. polovica L | `prod · prod · hard` | 0 | 75 | 0 | 0 | 0 |
| dočasná výhoda: 1. polovica L | `best · K8 · diag` | 0 | 75 | 0 | 0 | 0 |
| dočasná výhoda: 1. polovica L | `cat · K8 · diag` | 0 | 75 | 0 | 0 | 0 |
| dočasná výhoda: 1. polovica L | `none · K8 · diag` | 0 | 75 | 0 | 0 | 0 |
| autokorelácia výsledkov | `prod · prod · hard` | 0 | 20 | 0 | 0 | 0 |
| autokorelácia výsledkov | `best · K8 · diag` | 0 | 13 | 0 | 7 | 0 |
| autokorelácia výsledkov | `cat · K8 · diag` | 0 | 13 | 0 | 7 | 0 |
| autokorelácia výsledkov | `none · K8 · diag` | 0 | 13 | 0 | 7 | 0 |
| zhluky volatility (GARCH) | `prod · prod · hard` | 0 | 3 | 0 | 0 | 0 |
| zhluky volatility (GARCH) | `best · K8 · diag` | 0 | 3 | 0 | 0 | 0 |
| zhluky volatility (GARCH) | `cat · K8 · diag` | 0 | 3 | 0 | 0 | 0 |
| zhluky volatility (GARCH) | `none · K8 · diag` | 0 | 3 | 0 | 0 | 0 |
| náhodná režimová výhoda | `prod · prod · hard` | 60 | 2 | 0 | 0 | 0 |
| náhodná režimová výhoda | `best · K8 · diag` | 61 | 1 | 0 | 0 | 0 |
| náhodná režimová výhoda | `cat · K8 · diag` | 0 | 59 | 0 | 3 | 0 |
| náhodná režimová výhoda | `none · K8 · diag` | 0 | 59 | 0 | 3 | 0 |
| nulová čistá výhoda po nákladoch | `prod · prod · hard` | 0 | 40 | 2 | 0 | 0 |
| nulová čistá výhoda po nákladoch | `best · K8 · diag` | 0 | 40 | 2 | 0 | 0 |
| nulová čistá výhoda po nákladoch | `cat · K8 · diag` | 0 | 40 | 2 | 0 | 0 |
| nulová čistá výhoda po nákladoch | `none · K8 · diag` | 0 | 40 | 2 | 0 | 0 |

## Plató — prínos na náročnejších nulách

Ten istý WF a brána, mení sa len krok 5. „Zastavil navyše“ = svety, ktoré by bez plató (`none`) prešli do 🟡 a plató ich zastavilo: náročné nuly po kroku 4 (falošné) / referenčné výhody (stratená sila).

| WF · brána | plató | FP po kroku 4 | sila PF 1,50 | sila PF 1,30 | zastavil navyše: nuly / výhody |
|---|---|---|---|---|---|
| prod · hard | prod | 0.0 (0.0–0.8) | 27 (19–36) | 1 (0–5) | 0 / 0 |
| prod · hard | none | 0.0 (0.0–0.8) | 27 (19–36) | 1 (0–5) | — |
| prod · hard | best | 0.0 (0.0–0.8) | 27 (19–36) | 1 (0–5) | 0 / 0 |
| prod · hard | cat | 0.0 (0.0–0.8) | 27 (19–36) | 1 (0–5) | 0 / 0 |
| prod · diag | prod | 0.0 (0.0–0.8) | 49 (39–59) | 3 (1–8) | 0 / 0 |
| prod · diag | none | 0.0 (0.0–0.8) | 49 (39–59) | 3 (1–8) | — |
| prod · diag | best | 0.0 (0.0–0.8) | 49 (39–59) | 3 (1–8) | 0 / 0 |
| prod · diag | cat | 0.0 (0.0–0.8) | 49 (39–59) | 3 (1–8) | 0 / 0 |
| K4 · hard | prod | 0.0 (0.0–0.8) | 27 (19–36) | 1 (0–5) | 0 / 0 |
| K4 · hard | none | 0.0 (0.0–0.8) | 27 (19–36) | 1 (0–5) | — |
| K4 · hard | best | 0.0 (0.0–0.8) | 27 (19–36) | 1 (0–5) | 0 / 0 |
| K4 · hard | cat | 0.0 (0.0–0.8) | 27 (19–36) | 1 (0–5) | 0 / 0 |
| K4 · diag | prod | 0.0 (0.0–0.8) | 54 (44–63) | 4 (2–10) | 0 / 0 |
| K4 · diag | none | 0.0 (0.0–0.8) | 54 (44–63) | 4 (2–10) | — |
| K4 · diag | best | 0.0 (0.0–0.8) | 54 (44–63) | 4 (2–10) | 0 / 0 |
| K4 · diag | cat | 0.0 (0.0–0.8) | 54 (44–63) | 4 (2–10) | 0 / 0 |
| K8 · hard | prod | 0.0 (0.0–0.8) | 9 (5–16) | 0 (0–4) | 0 / 0 |
| K8 · hard | none | 0.0 (0.0–0.8) | 9 (5–16) | 0 (0–4) | — |
| K8 · hard | best | 0.0 (0.0–0.8) | 9 (5–16) | 0 (0–4) | 0 / 0 |
| K8 · hard | cat | 0.0 (0.0–0.8) | 9 (5–16) | 0 (0–4) | 0 / 0 |
| K8 · diag | prod | 0.0 (0.0–0.8) | 57 (47–66) | 4 (2–10) | 0 / 0 |
| K8 · diag | none | 0.0 (0.0–0.8) | 57 (47–66) | 4 (2–10) | — |
| K8 · diag | best | 0.0 (0.0–0.8) | 57 (47–66) | 4 (2–10) | 0 / 0 |
| K8 · diag | cat | 0.0 (0.0–0.8) | 57 (47–66) | 4 (2–10) | 0 / 0 |

## WF — produkcia, 4 a 8 okien × tvrdá / diagnostická stabilita

Plató `prod`. Bunka = P(🟡) v %, 95 % CI, na identických svetoch.

| scenár | prod · hard | prod · diag | K4 · hard | K4 · diag | K8 · hard | K8 · diag |
|---|---|---|---|---|---|---|
| stable-binary-pf1.30-n1000-MNQ | 1 (0–5) | 3 (1–8) | 1 (0–5) | 4 (2–10) | 0 (0–4) | 4 (2–10) |
| stable-binary-pf1.50-n1000-MNQ | 27 (19–36) | 49 (39–59) | 27 (19–36) | 54 (44–63) | 9 (5–16) | 57 (47–66) |
| stable-binary-pf1.50-n1722-6E | 15 (5–36) | 85 (64–95) | 35 (18–57) | 85 (64–95) | 15 (5–36) | 90 (70–97) |
| stable-binary-pf1.50-n3202-ES | 0 (0–16) | 90 (70–97) | 20 (8–42) | 85 (64–95) | 10 (3–30) | 95 (76–99) |
| stable-binary-pf1.50-n802-MGC | 40 (22–61) | 45 (26–66) | 30 (15–52) | 50 (30–70) | 10 (3–30) | 45 (26–66) |
| stable-binary-pf1.50-n918-BTC | 20 (8–42) | 30 (15–52) | 20 (8–42) | 40 (22–61) | 5 (1–24) | 40 (22–61) |
| náhodné maximá (1 000 epoch, málo korelované varianty) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| korelované varianty (1 000 epoch) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| náhodné široké plató (len L) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| dočasná výhoda: celé L | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| dočasná výhoda: 1. polovica L | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| autokorelácia výsledkov | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| zhluky volatility (GARCH) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| náhodná režimová výhoda | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| nulová čistá výhoda po nákladoch | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |

Pokrytie okien (kandidát kroku 4 na svetoch s výhodou; len počty): K, OOS obchodov na okno (medián / najmenšie okno, medián cez svety), najmenší počet obchodov jedného pozorovaného režimu v okne, dĺžka L a OOS časti.

| scenár | schéma | K | OOS obch./okno | najmenšie okno | min. obch. režimu v okne | okien < 30 obch. | L rokov | OOS mesiacov |
|---|---|---|---|---|---|---|---|---|
| stable-binary-pf1.30-n1000-MNQ | prod | 4 | 118 | 96 | 0 | 0 | 3.4 | 23 |
| stable-binary-pf1.30-n1000-MNQ | K4 | 4 | 115 | 102 | 0 | 0 | 3.4 | 23 |
| stable-binary-pf1.30-n1000-MNQ | K8 | 8 | 57 | 48 | 0 | 0 | 3.4 | 23 |
| stable-binary-pf1.50-n1000-MNQ | prod | 4 | 118 | 97.5 | 0 | 0 | 3.4 | 23 |
| stable-binary-pf1.50-n1000-MNQ | K4 | 4 | 115 | 104 | 0 | 0 | 3.4 | 23 |
| stable-binary-pf1.50-n1000-MNQ | K8 | 8 | 57 | 48 | 0 | 0 | 3.4 | 23 |
| stable-binary-pf1.50-n1722-6E | prod | 8 | 123 | 58 | 0 | 0 | 5.7 | 45 |
| stable-binary-pf1.50-n1722-6E | K4 | 4 | 228.5 | 214.5 | 12.5 | 0 | 5.7 | 45 |
| stable-binary-pf1.50-n1722-6E | K8 | 8 | 114 | 101 | 0 | 0 | 5.7 | 45 |
| stable-binary-pf1.50-n3202-ES | prod | 17 | 122 | 105 | 0 | 0 | 10.7 | 104 |
| stable-binary-pf1.50-n3202-ES | K4 | 4 | 526.5 | 502.5 | 118.5 | 0 | 10.7 | 104 |
| stable-binary-pf1.50-n3202-ES | K8 | 8 | 263.5 | 245 | 24 | 0 | 10.7 | 104 |
| stable-binary-pf1.50-n802-MGC | prod | 2 | 159 | 121.5 | 6.5 | 0 | 2.7 | 14 |
| stable-binary-pf1.50-n802-MGC | K4 | 4 | 74 | 62.5 | 0 | 0 | 2.7 | 14 |
| stable-binary-pf1.50-n802-MGC | K8 | 8 | 36.5 | 28 | 0 | 1 | 2.7 | 14 |
| stable-binary-pf1.50-n918-BTC | prod | 3 | 125.5 | 115 | 2 | 0 | 3.1 | 19 |
| stable-binary-pf1.50-n918-BTC | K4 | 4 | 98.5 | 86 | 0 | 0 | 3.1 | 19 |
| stable-binary-pf1.50-n918-BTC | K8 | 8 | 48 | 40 | 0 | 0 | 3.1 | 19 |

## Režimy a plató

`prod` = produkčné plató (zmena filtra režimu je sused), `cat` = susedia menia len numerické parametre, filter ostáva. `rfake` = výhoda v L v náhodnom režime, v B v inom (falošná); `rnull` = bez výhody s filtrom.

| scenár | krok 4 | filter kandidáta 0/1/2/3 | plató `prod` | plató `cat` | 🟡 `prod · prod · hard` | 🟡 `best · K8 · diag` | 🟡 `cat · K8 · diag` | 🟡 `none · K8 · diag` |
|---|---|---|---|---|---|---|---|---|
| runi-binary-pf1.50-n1000-MNQ | 100 (91–100) | 30/4/3/3 | 92 (80–97) | 100 (91–100) | 2 (0–13) | 25 (14–40) | 28 (16–43) | 28 (16–43) |
| rtrue-binary-pf1.50-n1000-MNQ | 62 (47–76) | 13/2/3/22 | 12 (4–30) | 100 (87–100) | 0 (0–9) | 0 (0–9) | 0 (0–9) | 0 (0–9) |
| rfake-binary-pf1.40-n1000-MNQ | 62 (52–71) | 29/15/35/21 | 3 (1–11) | 100 (94–100) | 0 (0–4) | 0 (0–4) | 0 (0–4) | 0 (0–4) |
| rnull-binary-pf0-n1000-MNQ | 10 (4–23) | 32/0/6/2 | 25 (5–70) | 100 (51–100) | 0 (0–9) | 0 (0–9) | 0 (0–9) | 0 (0–9) |

Pri `rfake` a `rnull` sú bunky 🟡 falošné schválenia (na všetkých svetoch, nie podmienene).

## Kroky (kumulatívne / podmienené), trezor

Bunka: kumulatívna P(prešli všetky kroky po tento) / podmienená P(krok | predošlé prešli), v %.

### `prod · prod · hard` (produkcia)

| scenár | n | 4 ladenie | 5 plató | 6 WF | 9 odolnosť | 8 trezor | 🟡 (95 % CI) |
|---|---|---|---|---|---|---|---|
| stable-binary-pf1.30-n1000-MNQ | 100 | 86 / 86 | 86 / 100 | 19 / 22 | 18 / 95 | 1 / 6 | 1 (0–5) |
| stable-binary-pf1.50-n1000-MNQ | 100 | 99 / 99 | 99 / 100 | 35 / 35 | 35 / 100 | 27 / 77 | 27 (19–36) |
| rtrue-binary-pf1.50-n1000-MNQ | 40 | 62 / 62 | 8 / 12 | 0 / 0 | — / — | — / — | 0 (0–9) |
| runi-binary-pf1.50-n1000-MNQ | 40 | 100 / 100 | 92 / 92 | 2 / 3 | 2 / 100 | 2 / 100 | 2 (0–13) |
| stable-binary-pf1.50-n1722-6E | 20 | 100 / 100 | 100 / 100 | 15 / 15 | 15 / 100 | 15 / 100 | 15 (5–36) |
| stable-binary-pf1.50-n3202-ES | 20 | 100 / 100 | 100 / 100 | 0 / 0 | — / — | — / — | 0 (0–16) |
| stable-binary-pf1.50-n802-MGC | 20 | 100 / 100 | 100 / 100 | 50 / 50 | 50 / 100 | 40 / 80 | 40 (22–61) |
| stable-binary-pf1.50-n918-BTC | 20 | 100 / 100 | 100 / 100 | 45 / 45 | 45 / 100 | 20 / 44 | 20 (8–42) |
| null-binary-pf0-n300-MNQ-j0.3 | 100 | 54 / 54 | 17 / 31 | 2 / 12 | 2 / 100 | 0 / 0 | 0 (0–4) |
| null-binary-pf0-n300-MNQ | 100 | 33 / 33 | 33 / 100 | 0 / 0 | — / — | — / — | 0 (0–4) |
| nwide-binary-pf1.40-n1000-MNQ | 100 | 92 / 92 | 89 / 97 | 56 / 63 | 56 / 100 | 0 / 0 | 0 (0–4) |
| lonly-binary-pf1.40-n1000-MNQ | 100 | 99 / 99 | 99 / 100 | 24 / 24 | 23 / 96 | 0 / 0 | 0 (0–4) |
| lpart-binary-pf1.40-n1000-MNQ | 100 | 75 / 75 | 75 / 100 | 0 / 0 | — / — | — / — | 0 (0–4) |
| nacorr-binary-pf0-n1000-MNQ | 100 | 20 / 20 | 20 / 100 | 0 / 0 | — / — | — / — | 0 (0–4) |
| null-garch-pf0-n1000-MNQ | 100 | 3 / 3 | 3 / 100 | 0 / 0 | — / — | — / — | 0 (0–4) |
| rfake-binary-pf1.40-n1000-MNQ | 100 | 62 / 62 | 2 / 3 | 0 / 0 | — / — | — / — | 0 (0–4) |
| stable-binary-pf1.00-n300-MNQ | 100 | 42 / 42 | 42 / 100 | 2 / 5 | 0 / 0 | — / — | 0 (0–4) |
| null-binary-pf0-n600-MNQ | 40 | 5 / 5 | 5 / 100 | 0 / 0 | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n1000-MNQ | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n2000-MNQ | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n3202-ES | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n802-MGC | 40 | 2 / 2 | 2 / 100 | 0 / 0 | — / — | — / — | 0 (0–9) |
| rnull-binary-pf0-n1000-MNQ | 40 | 10 / 10 | 2 / 25 | 0 / 0 | — / — | — / — | 0 (0–9) |

### `best · K8 · diag`

| scenár | n | 4 ladenie | 5 plató | 6 WF | 9 odolnosť | 8 trezor | 🟡 (95 % CI) |
|---|---|---|---|---|---|---|---|
| stable-binary-pf1.30-n1000-MNQ | 100 | 86 / 86 | 86 / 100 | 39 / 45 | 38 / 97 | 4 / 11 | 4 (2–10) |
| stable-binary-pf1.50-n1000-MNQ | 100 | 99 / 99 | 99 / 100 | 78 / 79 | 77 / 99 | 57 / 74 | 57 (47–66) |
| rtrue-binary-pf1.50-n1000-MNQ | 40 | 62 / 62 | 5 / 8 | 2 / 50 | 2 / 100 | 0 / 0 | 0 (0–9) |
| runi-binary-pf1.50-n1000-MNQ | 40 | 100 / 100 | 82 / 82 | 42 / 52 | 42 / 100 | 25 / 59 | 25 (14–40) |
| stable-binary-pf1.50-n1722-6E | 20 | 100 / 100 | 100 / 100 | 95 / 95 | 95 / 100 | 90 / 95 | 90 (70–97) |
| stable-binary-pf1.50-n3202-ES | 20 | 100 / 100 | 100 / 100 | 100 / 100 | 100 / 100 | 95 / 95 | 95 (76–99) |
| stable-binary-pf1.50-n802-MGC | 20 | 100 / 100 | 100 / 100 | 65 / 65 | 65 / 100 | 45 / 69 | 45 (26–66) |
| stable-binary-pf1.50-n918-BTC | 20 | 100 / 100 | 100 / 100 | 75 / 75 | 75 / 100 | 40 / 53 | 40 (22–61) |
| null-binary-pf0-n300-MNQ-j0.3 | 100 | 54 / 54 | 6 / 11 | 1 / 17 | 1 / 100 | 0 / 0 | 0 (0–4) |
| null-binary-pf0-n300-MNQ | 100 | 33 / 33 | 33 / 100 | 2 / 6 | 2 / 100 | 0 / 0 | 0 (0–4) |
| nwide-binary-pf1.40-n1000-MNQ | 100 | 92 / 92 | 89 / 97 | 86 / 97 | 86 / 100 | 0 / 0 | 0 (0–4) |
| lonly-binary-pf1.40-n1000-MNQ | 100 | 99 / 99 | 99 / 100 | 70 / 71 | 69 / 99 | 0 / 0 | 0 (0–4) |
| lpart-binary-pf1.40-n1000-MNQ | 100 | 75 / 75 | 75 / 100 | 0 / 0 | — / — | — / — | 0 (0–4) |
| nacorr-binary-pf0-n1000-MNQ | 100 | 20 / 20 | 20 / 100 | 7 / 35 | 7 / 100 | 0 / 0 | 0 (0–4) |
| null-garch-pf0-n1000-MNQ | 100 | 3 / 3 | 3 / 100 | 0 / 0 | — / — | — / — | 0 (0–4) |
| rfake-binary-pf1.40-n1000-MNQ | 100 | 62 / 62 | 1 / 2 | 0 / 0 | — / — | — / — | 0 (0–4) |
| stable-binary-pf1.00-n300-MNQ | 100 | 42 / 42 | 42 / 100 | 2 / 5 | 0 / 0 | — / — | 0 (0–4) |
| null-binary-pf0-n600-MNQ | 40 | 5 / 5 | 5 / 100 | 2 / 50 | 2 / 100 | 0 / 0 | 0 (0–9) |
| null-binary-pf0-n1000-MNQ | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n2000-MNQ | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n3202-ES | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n802-MGC | 40 | 2 / 2 | 2 / 100 | 0 / 0 | — / — | — / — | 0 (0–9) |
| rnull-binary-pf0-n1000-MNQ | 40 | 10 / 10 | 2 / 25 | 2 / 100 | 2 / 100 | 0 / 0 | 0 (0–9) |

### `cat · K8 · diag`

| scenár | n | 4 ladenie | 5 plató | 6 WF | 9 odolnosť | 8 trezor | 🟡 (95 % CI) |
|---|---|---|---|---|---|---|---|
| stable-binary-pf1.30-n1000-MNQ | 100 | 86 / 86 | 86 / 100 | 39 / 45 | 38 / 97 | 4 / 11 | 4 (2–10) |
| stable-binary-pf1.50-n1000-MNQ | 100 | 99 / 99 | 99 / 100 | 78 / 79 | 77 / 99 | 57 / 74 | 57 (47–66) |
| rtrue-binary-pf1.50-n1000-MNQ | 40 | 62 / 62 | 62 / 100 | 5 / 8 | 5 / 100 | 0 / 0 | 0 (0–9) |
| runi-binary-pf1.50-n1000-MNQ | 40 | 100 / 100 | 100 / 100 | 52 / 52 | 52 / 100 | 28 / 52 | 28 (16–43) |
| stable-binary-pf1.50-n1722-6E | 20 | 100 / 100 | 100 / 100 | 95 / 95 | 95 / 100 | 90 / 95 | 90 (70–97) |
| stable-binary-pf1.50-n3202-ES | 20 | 100 / 100 | 100 / 100 | 100 / 100 | 100 / 100 | 95 / 95 | 95 (76–99) |
| stable-binary-pf1.50-n802-MGC | 20 | 100 / 100 | 100 / 100 | 65 / 65 | 65 / 100 | 45 / 69 | 45 (26–66) |
| stable-binary-pf1.50-n918-BTC | 20 | 100 / 100 | 100 / 100 | 75 / 75 | 75 / 100 | 40 / 53 | 40 (22–61) |
| null-binary-pf0-n300-MNQ-j0.3 | 100 | 54 / 54 | 17 / 31 | 3 / 18 | 3 / 100 | 0 / 0 | 0 (0–4) |
| null-binary-pf0-n300-MNQ | 100 | 33 / 33 | 33 / 100 | 2 / 6 | 2 / 100 | 0 / 0 | 0 (0–4) |
| nwide-binary-pf1.40-n1000-MNQ | 100 | 92 / 92 | 89 / 97 | 86 / 97 | 86 / 100 | 0 / 0 | 0 (0–4) |
| lonly-binary-pf1.40-n1000-MNQ | 100 | 99 / 99 | 99 / 100 | 70 / 71 | 69 / 99 | 0 / 0 | 0 (0–4) |
| lpart-binary-pf1.40-n1000-MNQ | 100 | 75 / 75 | 75 / 100 | 0 / 0 | — / — | — / — | 0 (0–4) |
| nacorr-binary-pf0-n1000-MNQ | 100 | 20 / 20 | 20 / 100 | 7 / 35 | 7 / 100 | 0 / 0 | 0 (0–4) |
| null-garch-pf0-n1000-MNQ | 100 | 3 / 3 | 3 / 100 | 0 / 0 | — / — | — / — | 0 (0–4) |
| rfake-binary-pf1.40-n1000-MNQ | 100 | 62 / 62 | 62 / 100 | 3 / 5 | 3 / 100 | 0 / 0 | 0 (0–4) |
| stable-binary-pf1.00-n300-MNQ | 100 | 42 / 42 | 42 / 100 | 2 / 5 | 0 / 0 | — / — | 0 (0–4) |
| null-binary-pf0-n600-MNQ | 40 | 5 / 5 | 5 / 100 | 2 / 50 | 2 / 100 | 0 / 0 | 0 (0–9) |
| null-binary-pf0-n1000-MNQ | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n2000-MNQ | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n3202-ES | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n802-MGC | 40 | 2 / 2 | 2 / 100 | 0 / 0 | — / — | — / — | 0 (0–9) |
| rnull-binary-pf0-n1000-MNQ | 40 | 10 / 10 | 10 / 100 | 2 / 25 | 2 / 100 | 0 / 0 | 0 (0–9) |

### `none · K8 · diag`

| scenár | n | 4 ladenie | 5 plató | 6 WF | 9 odolnosť | 8 trezor | 🟡 (95 % CI) |
|---|---|---|---|---|---|---|---|
| stable-binary-pf1.30-n1000-MNQ | 100 | 86 / 86 | 86 / 100 | 39 / 45 | 38 / 97 | 4 / 11 | 4 (2–10) |
| stable-binary-pf1.50-n1000-MNQ | 100 | 99 / 99 | 99 / 100 | 78 / 79 | 77 / 99 | 57 / 74 | 57 (47–66) |
| rtrue-binary-pf1.50-n1000-MNQ | 40 | 62 / 62 | 62 / 100 | 5 / 8 | 5 / 100 | 0 / 0 | 0 (0–9) |
| runi-binary-pf1.50-n1000-MNQ | 40 | 100 / 100 | 100 / 100 | 52 / 52 | 52 / 100 | 28 / 52 | 28 (16–43) |
| stable-binary-pf1.50-n1722-6E | 20 | 100 / 100 | 100 / 100 | 95 / 95 | 95 / 100 | 90 / 95 | 90 (70–97) |
| stable-binary-pf1.50-n3202-ES | 20 | 100 / 100 | 100 / 100 | 100 / 100 | 100 / 100 | 95 / 95 | 95 (76–99) |
| stable-binary-pf1.50-n802-MGC | 20 | 100 / 100 | 100 / 100 | 65 / 65 | 65 / 100 | 45 / 69 | 45 (26–66) |
| stable-binary-pf1.50-n918-BTC | 20 | 100 / 100 | 100 / 100 | 75 / 75 | 75 / 100 | 40 / 53 | 40 (22–61) |
| null-binary-pf0-n300-MNQ-j0.3 | 100 | 54 / 54 | 54 / 100 | 6 / 11 | 6 / 100 | 0 / 0 | 0 (0–4) |
| null-binary-pf0-n300-MNQ | 100 | 33 / 33 | 33 / 100 | 2 / 6 | 2 / 100 | 0 / 0 | 0 (0–4) |
| nwide-binary-pf1.40-n1000-MNQ | 100 | 92 / 92 | 92 / 100 | 87 / 95 | 86 / 99 | 0 / 0 | 0 (0–4) |
| lonly-binary-pf1.40-n1000-MNQ | 100 | 99 / 99 | 99 / 100 | 70 / 71 | 69 / 99 | 0 / 0 | 0 (0–4) |
| lpart-binary-pf1.40-n1000-MNQ | 100 | 75 / 75 | 75 / 100 | 0 / 0 | — / — | — / — | 0 (0–4) |
| nacorr-binary-pf0-n1000-MNQ | 100 | 20 / 20 | 20 / 100 | 7 / 35 | 7 / 100 | 0 / 0 | 0 (0–4) |
| null-garch-pf0-n1000-MNQ | 100 | 3 / 3 | 3 / 100 | 0 / 0 | — / — | — / — | 0 (0–4) |
| rfake-binary-pf1.40-n1000-MNQ | 100 | 62 / 62 | 62 / 100 | 3 / 5 | 3 / 100 | 0 / 0 | 0 (0–4) |
| stable-binary-pf1.00-n300-MNQ | 100 | 42 / 42 | 42 / 100 | 2 / 5 | 0 / 0 | — / — | 0 (0–4) |
| null-binary-pf0-n600-MNQ | 40 | 5 / 5 | 5 / 100 | 2 / 50 | 2 / 100 | 0 / 0 | 0 (0–9) |
| null-binary-pf0-n1000-MNQ | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n2000-MNQ | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n3202-ES | 40 | 0 / 0 | — / — | — / — | — / — | — / — | 0 (0–9) |
| null-binary-pf0-n802-MGC | 40 | 2 / 2 | 2 / 100 | 0 / 0 | — / — | — / — | 0 (0–9) |
| rnull-binary-pf0-n1000-MNQ | 40 | 10 / 10 | 10 / 100 | 2 / 25 | 2 / 100 | 0 / 0 | 0 (0–9) |

## Presnosť pre potvrdenie

- Podiel náročných núl, ktoré prejdú krokom 4: 53 % (480 z 900).
- Aby pri 0 falošných bola horná hranica 95 % CI (Clopper–Pearson) pod 1 %, treba 368 svetov po kroku 4, teda ≈ 690 náročných núl. Pri 1 falošnom ≈ 560 po kroku 4.
- Pri korekcii na 24 porovnaných variantov (Bonferroni) by to bolo 684 po kroku 4. Na potvrdení sa testuje **jeden** vopred zvolený variant, takže korekcia tam netreba; v pilote sa uvádza pri výbere (stĺpec „horná hranica Bonferroni“).
- Sila 80 % s polovičnou šírkou 95 % CI ±5 / ±4 / ±3 b. b.: 246 svetov (±5), 385 svetov (±4), 683 svetov (±3) na každú referenčnú výhodu.


