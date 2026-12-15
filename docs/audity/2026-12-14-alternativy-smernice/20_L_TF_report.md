# 20 — Diagnostika L podľa signálneho TF (výstup `20_dodatocne.py ltf`)

*Dodatočná analýza mimo preregistrácie, z hotových čísel [15_l_diag.json](15_l_diag.json), bez prepočtu.*

## Pokrytie

- hypotéz v registri 1007; bez profilu kroku 3 111 → **pokus o prepočet 896**; chyba prepočtu 4 → prepočítaných 892; pod 30 obchodov na L 62 → **analyzovaných 830**
- chyby prepočtu: mnq-ibsentryneteod-k17, mnq-noaneteod-k17, mnq-vwaporbneteod-k17, noa-clanok
- pod 30 obchodov podľa TF: 5m 14, 15m 16, 1h 11, 4h 15, 1d 6
- bez profilu podľa stavu v registri: bez stavu 51, ⏳ 29, ⚠ 1, ❌ 27, 🟡 3

## Identifikácia preukázateľnej autokorelácie

- z = ρ̂₁ · √n, obojstranné p pri nezávislosti, **Benjamini–Hochberg (FDR 5 %) cez všetkých 830 analyzovaných hypotéz naraz**; to je postup, ktorým vzniklo 18 hypotéz v [15](15_L_DIAGNOSTIKA.md).
- BH: kladných 18, záporných 0; prísnejšie Bonferroni (FWER 5 %, p ≤ 0,05/830): kladných 14, záporných 0
- Test z predpokladá nezávislosť pod nulou a konečný rozptyl; pri ťažkých chvostoch je mierne liberálny. Skreslenie ρ̂₁ ≈ −1/n posúva malé vzorky k zápornej hodnote, takže záporné zamietnutia sú pri malom n mierne pravdepodobnejšie, kladné menej.
- **Dostatočná vzorka** (dodatočná definícia): n ≥ 300 obchodov na L — SE ρ̂₁ ≈ 0,058, ρ₁ 0,15 zistiteľné s pravdepodobnosťou ≈ 0,8 pri α 0,05 jednotlivo. BH cez 830 testov je prísnejší, takže pri TF s malým n „0 preukázaných“ neznamená neprítomnosť závislosti.

## Tabuľka podľa TF

| TF | analyzovaných | n ≥ 300 | ρ₁ > 0 preukázané (BH) | ρ₁ < 0 preukázané (BH) | ρ₁ medián / p90 / p95 / p99 | ρ₁ \|PnL\| medián / p95 | obchodov (medián) | n_eff / n (medián) |
|---|---|---|---|---|---|---|---|---|
| 1m | 26 | 21 | 7 (26,9 %) | 0 (0,0 %) | 0,021 / 0,092 / 0,103 / 0,103 | 0,062 / 0,218 | 2523 | 0,86 |
| 3m | 50 | 50 | 0 (0,0 %) | 0 (0,0 %) | 0,005 / 0,042 / 0,050 / 0,056 | 0,015 / 0,093 | 1403 | 0,99 |
| 5m | 146 | 124 | 7 (4,8 %) | 0 (0,0 %) | 0,000 / 0,063 / 0,070 / 0,128 | 0,029 / 0,205 | 795 | 1,00 |
| 15m | 96 | 81 | 3 (3,1 %) | 0 (0,0 %) | 0,002 / 0,044 / 0,069 / 0,118 | 0,008 / 0,184 | 862 | 0,99 |
| 30m | 3 | 3 | 0 (0,0 %) | 0 (0,0 %) | 0,045 / 0,045 / 0,045 / 0,045 | 0,193 / 0,193 | 609 | 0,92 |
| 1h | 252 | 204 | 1 (0,4 %) | 0 (0,0 %) | -0,011 / 0,036 / 0,057 / 0,113 | -0,004 / 0,080 | 646 | 1,00 |
| 4h | 257 | 74 | 0 (0,0 %) | 0 (0,0 %) | -0,011 / 0,070 / 0,108 / 0,180 | -0,017 / 0,135 | 185 | 1,00 |
| **spolu** | 830 | 557 | 18 (2,2 %) | 0 (0,0 %) | -0,004 / 0,057 / 0,079 / 0,149 | 0,001 / 0,146 | 541 | 1,00 |

Pri 30m (3 hypotézy) sú percentily len popisné; všetkých 6 hypotéz na 1d má pod 30 obchodov a v tabuľke nie je. TF 2m, 10m, 20m, 45m, 2h a 3h v registri nie sú — pre budúci výskum ([14](14_DLHODOBY_PLAN.md)) údaj chýba.

## 18 hypotéz s preukázateľne kladnou autokoreláciou (BH)

| hypotéza | trh | TF | n | ρ₁ | p | Bonferroni |
|---|---|---|---|---|---|---|
Kópie s rovnakými obchodmi (`-k17`, `-p16`, `…eur`, `…mgc`, `…es`) majú tú istú hodnotu; rôznych radov je 12.

| es-m2-k17 | ES | 1m | 63650 | 0,103 | 1.2e-148 | áno |
| es-m2-p16 | ES | 1m | 63650 | 0,103 | 1.2e-148 | áno |
| es-m2 | ES | 1m | 63650 | 0,103 | 1.2e-148 | áno |
| 6e-m2 | 6E | 1m | 36193 | 0,070 | 4.1e-40 | áno |
| 6e-m2eur-k17 | 6E | 1m | 36193 | 0,070 | 4.1e-40 | áno |
| btc-demobreakout | BTC | 5m | 15054 | 0,066 | 3.8e-16 | áno |
| btc-aosorb | BTC | 5m | 5398 | 0,101 | 1.2e-13 | áno |
| mgc-aosovernight | MGC | 15m | 685 | 0,283 | 1.4e-13 | áno |
| mgc-m2 | MGC | 1m | 21794 | 0,047 | 4.2e-12 | áno |
| mgc-m2mgc-k17 | MGC | 1m | 21794 | 0,047 | 4.2e-12 | áno |
| es-aosorb | ES | 5m | 10466 | 0,064 | 6.4e-11 | áno |
| mnq-ema821-k17 | MNQ | 15m | 7050 | 0,049 | 4.5e-05 | áno |
| mnq-ema821 | MNQ | 15m | 7050 | 0,049 | 4.5e-05 | áno |
| mnq-aoscandle | MNQ | 5m | 14773 | 0,033 | 5.8e-05 | áno |
| btc-aosretest | BTC | 1h | 476 | 0,178 | 1.1e-04 | nie |
| es-lliq | ES | 5m | 581 | 0,139 | 8.1e-04 | nie |
| es-lliqes-k17 | ES | 5m | 581 | 0,139 | 8.1e-04 | nie |
| mgc-aospowerhour | MGC | 5m | 828 | 0,115 | 9.2e-04 | nie |

