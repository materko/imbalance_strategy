# 42 — Doplnenie vyhodnotenia E3 (výstup 42_e3_doplnok.py)

*Dodatočná analýza mimo preregistrácie (pokyn zo 17. 12. 2026), len z hotových riadkov E3-A (MNQ). Intervaly Clopper–Pearson 95 % obojstranne; simultánne cez 11 hodnôt N na hladine 0,05/11.*

## 1. Ochrana pri PF 1,00 (hraničná nula)

Nulový svet = svet s PF optima 1,00 (každý svet je nezávislý, vlastný seed). Tvrdenie „limit 1 % preukázaný“ = horná CP hranica < 1 %. Pri 0 FP to vyžaduje ≥ 368 svetov (individuálne) alebo ≥ 591 (simultánne cez 11 N). Svet bez kandidáta FP mať nemôže — testované sú len N, kde má kandidáta aspoň polovica svetov.

| N | nulových svetov | s kandidátom | produkcia: FP, 95 % CP | individuálne | simultánne (0,05/11) | K8 · diag: FP, 95 % CP | individuálne | simultánne |
|---|---|---|---|---|---|---|---|---|
| 50 | 400 | 0 (0 %) | 0 (0,00–0,92 %) | netestované | netestované (horná 1,51 %) | 0 (0,00–0,92 %) | netestované | netestované (horná 1,51 %) |
| 100 | 400 | 0 (0 %) | 0 (0,00–0,92 %) | netestované | netestované (horná 1,51 %) | 0 (0,00–0,92 %) | netestované | netestované (horná 1,51 %) |
| 150 | 400 | 90 (22 %) | 0 (0,00–0,92 %) | netestované | netestované (horná 1,51 %) | 0 (0,00–0,92 %) | netestované | netestované (horná 1,51 %) |
| 200 | 400 | 400 (100 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) |
| 300 | 400 | 400 (100 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) |
| 500 | 400 | 400 (100 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) |
| 750 | 400 | 400 (100 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) |
| 1000 | 400 | 400 (100 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) |
| 1500 | 400 | 400 (100 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) |
| 2000 | 400 | 400 (100 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) |
| 3000 | 400 | 400 (100 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) | 0 (0,00–0,92 %) | **preukázané** | nerozhodnuté (horná 1,51 %) |

## 2. Hranice 80 % sily

Pre každý PF: prvé N s **bodovým odhadom** ≥ 80 % (surová bunka), prvé N s **dolnou CP hranicou** ≥ 80 % (individuálne 95 % a simultánne cez 11 N). Pri tomto N skutočné mediány obchodov kandidáta (svety s kandidátom): L, WF OOS (súčet a najmenší kúsok), trezor. „—“ = v rozsahu 50–3 000 nedosiahnuté.

| proces | PF | prvé N bod ≥ 80 % | sila (CP) | obchody L / WF OOS (min) / trezor | prvé N dolná CP ≥ 80 % (indiv.) | obchody L / WF OOS / trezor | prvé N dolná CP ≥ 80 % (simult.) |
|---|---|---|---|---|---|---|---|
| produkcia | 1,10 | — | — | — | — | — | — |
| produkcia | 1,20 | — | — | — | — | — | — |
| produkcia | 1,22 | — | — | — | — | — | — |
| produkcia | 1,30 | — | — | — | — | — | — |
| produkcia | 1,40 | — | — | — | — | — | — |
| produkcia | 1,42 | — | — | — | — | — | — |
| produkcia | 1,50 | — | — | — | — | — | — |
| produkcia | 1,75 | 2000 | 86 % (78–92) | 1354 / 758 (163) / 1152 | 3000 | 1736 / 966 (207) / 1492 | 3000 |
| produkcia | 2,00 | 1500 | 86 % (78–92) | 1104 / 618 (132) / 942 | 2000 | 1348 / 756 (164) / 1154 | 2000 |
| K8 · diag | 1,10 | — | — | — | — | — | — |
| K8 · diag | 1,20 | — | — | — | — | — | — |
| K8 · diag | 1,22 | — | — | — | — | — | — |
| K8 · diag | 1,30 | — | — | — | — | — | — |
| K8 · diag | 1,40 | — | — | — | — | — | — |
| K8 · diag | 1,42 | 3000 | 83 % (74–90) | 1738 / 967 (208) / 1491 | — | — | — |
| K8 · diag | 1,50 | 2000 | 86 % (78–92) | 1348 / 752 (161) / 1151 | 3000 | 1738 / 970 (210) / 1484 | 3000 |
| K8 · diag | 1,75 | 750 | 84 % (75–91) | 634 / 356 (76) / 540 | 1000 | 810 / 448 (95) / 687 | 1500 |
| K8 · diag | 2,00 | 500 | 84 % (75–91) | 447 / 249 (52) / 382 | 750 | 637 / 356 (76) / 542 | 750 |

## 3. Porovnávacia tabuľka produkcia / K8 · diag (sila v %; párový rozdiel K8 − produkcia v b. b., Newcombe 95 %)

| PF \ N | 50 | 100 | 150 | 200 | 300 | 500 | 750 | 1000 | 1500 | 2000 | 3000 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1,00 | 0 / 0 (+0; -1 až 1) | 0 / 0 (+0; -1 až 1) | 0 / 0 (+0; -1 až 1) | 0 / 0 (+0; -1 až 1) | 0 / 0 (+0; -1 až 1) | 0 / 0 (+0; -1 až 1) | 0 / 0 (+0; -1 až 1) | 0 / 0 (+0; -1 až 1) | 0 / 0 (+0; -1 až 1) | 0 / 0 (+0; -1 až 1) | 0 / 0 (+0; -1 až 1) |
| 1,10 | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) |
| 1,20 | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 1 / 3 (+2; -2 až 7) |
| 1,22 | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 2 (+2; -2 až 7) | 1 / 1 (+0; -4 až 4) | 3 / 6 (+3; -3 až 9) |
| 1,30 | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 1 / 4 (+3; -1 až 8) | 2 / 6 (+4; -1 až 10) | 6 / 8 (+2; -3 až 8) | 11 / 26 (+15; 7 až 23) | 19 / 44 (+25; 16 až 34) |
| 1,40 | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 1 / 10 (+9; 3 až 17) | 7 / 18 (+11; 4 až 19) | 17 / 37 (+20; 10 až 29) | 42 / 58 (+16; 5 až 27) | 51 / 77 (+26; 16 až 35) |
| 1,42 | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 1 / 1 (+0; -5 až 5) | 1 / 3 (+2; -3 až 8) | 11 / 16 (+5; -2 až 12) | 9 / 28 (+19; 10 až 28) | 31 / 57 (+26; 15 až 36) | 33 / 62 (+29; 18 až 39) | 51 / 83 (+32; 20 až 42) |
| 1,50 | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 1 (+1; -3 až 5) | 0 / 1 (+1; -3 až 5) | 3 / 13 (+10; 4 až 18) | 18 / 40 (+22; 12 až 31) | 23 / 47 (+24; 20 až 27) | 51 / 74 (+23; 12 až 33) | 49 / 86 (+37; 26 až 47) | 73 / 98 (+25; 16 až 34) |
| 1,75 | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 1 / 4 (+3; -2 až 9) | 7 / 10 (+3; -3 až 10) | 25 / 49 (+24; 15 až 33) | 50 / 84 (+34; 23 až 44) | 59 / 91 (+32; 22 až 42) | 74 / 97 (+23; 14 až 33) | 86 / 99 (+13; 7 až 21) | 95 / 100 (+5; 0 až 11) |
| 2,00 | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 0 / 0 (+0; -4 až 4) | 3 / 12 (+9; 4 až 16) | 23 / 49 (+26; 14 až 37) | 46 / 84 (+38; 27 až 48) | 63 / 97 (+34; 24 až 44) | 74 / 100 (+26; 18 až 35) | 86 / 100 (+14; 7 až 22) | 94 / 100 (+6; 1 až 12) | 99 / 100 (+1; -3 až 5) |

*Bunka: produkcia / K8 · diag (K8 − produkcia; 95 % interval). Pri PF 1,00 je to podiel falošných schválení.*
