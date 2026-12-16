# 34 — E1R: globálne FWER cez trhy (výstup 34_e1r_globalne.py)

*Dodatočná analýza mimo preregistrácie (pokyn zo 16. 12. 2026), len z hotových riadkov E1R. FWER trhu = P(aspoň jedno falošné schválenie v trezore trhu) pri π₁ = 0 a 0,10, marginál exact, závislosť real, jednorazovo (všetky kľúče k0 otvoria trezor). Intervaly CP 95 %; pri union bound simultánne cez 5 trhov (0,05/5).*

## π₁ = 0,00

| trh | n | FWER prod (95 %) | FWER keff_only (95 %) | FWER by_k (95 %) |
|---|---|---|---|---|
| MNQ | 40000 | 0,25 (0,20–0,30) | 1,33 (1,22–1,45) | 0,37 (0,31–0,43) |
| 6E | 40000 | 0,29 (0,24–0,35) | 1,14 (1,04–1,25) | 0,42 (0,36–0,49) |
| BTC | 40000 | 0,24 (0,20–0,30) | 0,76 (0,68–0,85) | 0,43 (0,36–0,49) |
| MGC | 40000 | 0,28 (0,23–0,34) | 1,61 (1,49–1,74) | 0,36 (0,30–0,42) |
| MYM | 40000 | 0,32 (0,26–0,37) | 1,77 (1,64–1,90) | 0,45 (0,39–0,52) |

| postup | nezávislosť: 1 − Π(1 − p_m) (bod / z horných CP) | union bound Σ p_m (bod / Σ horných CP pri 0,05/5) | simulácia so spoločnou maticou (λ ≈ 0,0015) |
|---|---|---|---|
| prod | 1,37 / 1,65 | 1,38 / **1,75** | 1,37 (1,26–1,49) |
| keff_only | 6,45 / 7,00 | 6,62 / **7,38** | 6,57 (6,33–6,82) |
| by_k | 2,01 / 2,34 | 2,02 / **2,47** | 1,97 (1,83–2,11) |

## π₁ = 0,10

| trh | n | FWER prod (95 %) | FWER keff_only (95 %) | FWER by_k (95 %) |
|---|---|---|---|---|
| MNQ | 10000 | 0,79 (0,63–0,98) | 4,86 (4,45–5,30) | 1,26 (1,05–1,50) |
| 6E | 10000 | 1,27 (1,06–1,51) | 5,18 (4,75–5,63) | 2,15 (1,87–2,45) |
| BTC | 10000 | 0,96 (0,78–1,17) | 3,47 (3,12–3,85) | 1,58 (1,34–1,84) |
| MGC | 10000 | 0,96 (0,78–1,17) | 6,38 (5,91–6,88) | 1,40 (1,18–1,65) |
| MYM | 10000 | 0,36 (0,25–0,50) | 2,90 (2,58–3,25) | 0,48 (0,35–0,64) |

| postup | nezávislosť: 1 − Π(1 − p_m) (bod / z horných CP) | union bound Σ p_m (bod / Σ horných CP pri 0,05/5) | simulácia so spoločnou maticou (λ ≈ 0,0015) |
|---|---|---|---|
| prod | 4,27 / 5,22 | 4,34 / **5,66** | 4,63 (4,43–4,84) |
| keff_only | 20,84 / 22,58 | 22,79 / **25,58** | 21,27 (20,87–21,67) |
| by_k | 6,69 / 7,83 | 6,87 / **8,48** | 7,07 (6,82–7,32) |

## Konzistencia medzitrhovej korelačnej matice

- λ (zmenšenie medzitrhových blokov, aby spojená matica bola PSD): **0.0015**
- MNQ: kľúčov 161, vlastné čísla matice trhu ≤ 10⁻⁴: 111 (hodnosť ≈ 50); najmenšie -3.28e-06
- 6E: kľúčov 153, vlastné čísla matice trhu ≤ 10⁻⁴: 81 (hodnosť ≈ 72); najmenšie 1.00e-06
- BTC: kľúčov 155, vlastné čísla matice trhu ≤ 10⁻⁴: 60 (hodnosť ≈ 95); najmenšie -1.37e-06
- MGC: kľúčov 157, vlastné čísla matice trhu ≤ 10⁻⁴: 114 (hodnosť ≈ 43); najmenšie -5.07e-06
- MYM: kľúčov 155, vlastné čísla matice trhu ≤ 10⁻⁴: 114 (hodnosť ≈ 41); najmenšie -3.04e-06

