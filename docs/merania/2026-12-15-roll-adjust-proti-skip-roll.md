# Back-adjust pomerom proti skip-roll: `--roll-adjust on` proti `--skip-roll auto` (15. 12. 2026)

*Podklad pre U5.2 bod 6 v [U52_NAVRH.md](../audity/2026-11-27-smernica-v2/U52_NAVRH.md): rozhodnutie používateľa
o predvolenom režime a o vypnutí skip-roll. Otázka: dá back-adjust pomerom v okne rolovania obchody, ktoré nie sú
horšie než obchody mimo okna, a koľko mení obchody mimo okna?*

## Postup

- Profily `ZAKLAD_<trh>` (predvolené hodnoty kódu, bez ladenia), obdobie **L** každého trhu, fill v2,
  `--timeframe-detail 1m`, emulátor MultiCharts. Stratégie s C# portom bežia ako `…net`.
- Trhy s rolovaním a okná L: MNQ 20190505-20221001, MYM 20190602-20221001, MGC 20230101-20250904,
  6E 20160103-20211001, ES 20150101-20250904.
- Stratégie: jedna verzia každej stratégie s `roll_adjusted` a profilom `ZAKLAD_<trh>`. Kópie (`…eod`, `…eur`,
  `nocponmym` a ďalšie) a Python predlohy C# portov sa nemerali. Spolu 87 dvojíc (19 stratégií; `nyvaesnet` len ES,
  `nakedpoc` len MNQ).
- Tri behy na dvojicu, všetky cez hub:
  - `off` = `--roll-adjust off --skip-roll auto` (bez vstupov v deň rolovania + 1 seansa), commit `7bf2d98a9`;
  - `on` = `--roll-adjust on` (stav stratégie sa na bare rollu prenásobí skokom, okná `auto` sa nepoužijú),
    commit `f44266f2a`;
  - `raw` = `--roll-adjust off --skip-roll off` (surový rad bez okien, kontrolné rameno), commit `f44266f2a`.
- Commit `f44266f2a` mení len správanie pri `--roll-adjust on` (oprava H1 nižšie), beh `off` preto ostáva z `7bf2d98a9`.
  Hub uvádza pri behoch neprázdne `framework_dirty` agenta `srvprimary` (zoznam je orezaný). Presný stav kódu agenta
  sa preto nedá dokázať; dvojice zdieľajú ten istý stav agenta.
- Obchody behu `on` sú rozdelené na tie, ktoré vstúpili v okne rolovania (`tradebot.core.rolls.blocked_ranges`), a
  ostatné. t je Welchov test priemerného PnL obchodu v okne proti mimo okna, so stupňami voľnosti a obojstrannou p.
- „Presne“ je podiel obchodov `on` mimo okna, ktoré majú v `off` obchod s tým istým otvorením, smerom, zatvorením,
  počtom a PnL. „Off bez páru“ sú obchody `off`, ktorých otvorenie a smer v `on` nie sú.
- „Zrušené“ je počet vstupov zo starého kontraktu, ktoré emulátor v behu `on` zrušil na prvom bare nového.
- Behy a rozbor: [u52_bod5_behy.txt](../audity/2026-11-27-smernica-v2/u52_bod5_behy.txt),
  [u52_bod5_behy_v1.txt](../audity/2026-11-27-smernica-v2/u52_bod5_behy_v1.txt),
  [u52_bod5_analyza.py](../audity/2026-11-27-smernica-v2/u52_bod5_analyza.py) a
  [u52_bod5_cez_roll.py](../audity/2026-11-27-smernica-v2/u52_bod5_cez_roll.py). Nie je to pokus hypotézy, nič sa
  neladilo a trezor ani rok A sa nedotkli.

## Oprava emulátora počas merania (nález H1)

- Prvá sada behov `on` (commit `7bf2d98a9`) mala pri `mtkzonenet` 35 obchodov otvorených na prvom bare nového
  kontraktu. Všetky boli limitky, 29 z nich sa otvorilo aj zatvorilo v tej istej minúte, spolu −347 tis. USD.
- Príčina: limitka zadaná na poslednom bare starého kontraktu sa vyplnila na novom kontrakte za cenu starého. Engine
  ju precení až na konci baru rollu. Naživo leží taký order na starom kontrakte a na novom sa nevyplní.
- Oprava `f44266f2a`: pri `--roll-adjust on` emulátor (Python aj C#) zruší čakajúci vstup zo starého kontraktu pred
  plnením prvého baru nového. Behy `on` v tomto dokumente sú z opraveného kódu. Emulátor zrušil 103 vstupov, všetky
  pri `mtkzonenet`.
- Beh `raw` (bez back-adjustu, bez okien) opravu nemá. Ten istý artefakt v ňom ostáva pri každej stratégii, ktorej
  vstup čaká cez roll.

## Výsledok (fill v2)

PnL je v USD. „Rolov“ sú rolly v období L. Žiadny profil nečíta HTF ≥ 1 deň, preto `on` nepoužil okná nikde a `off`
ich použil pri všetkých 19 stratégiách.

| stratégia | trh | rolov | obchody off / on / raw | PF off / on / raw | on v okne | PF v okne on / raw | PF on mimo | t (df), p | zrušené | presne | off bez páru |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| asiasweep | 6E | 23 | 948 / 974 / 974 | 0.696 / 0.704 / 0.704 | 26 (2.7 %) | 1.027 / 1.027 | 0.696 | +0.86 (26), 0.397 | 0 | 100.00 % | 0 |
<!-- asiasweep 6E: off 20261215-173659-5aba93, on 20261215-211558-c4688f, raw 20261215-211603-b95460 -->
| asiasweep | ES | 42 | 1499 / 1544 / 1544 | 0.528 / 0.521 / 0.521 | 45 (2.9 %) | 0.320 / 0.320 | 0.528 | -1.63 (47), 0.109 | 0 | 100.00 % | 0 |
<!-- asiasweep ES: off 20261215-173659-e59324, on 20261215-211603-95d43f, raw 20261215-211603-9d7353 -->
| asiasweep | MGC | 14 | 351 / 366 / 366 | 0.726 / 0.711 / 0.711 | 15 (4.1 %) | 0.409 / 0.409 | 0.726 | -0.97 (16), 0.346 | 0 | 100.00 % | 0 |
<!-- asiasweep MGC: off 20261215-173659-ef767a, on 20261215-211553-c311da, raw 20261215-211553-c91213 -->
| asiasweep | MNQ | 14 | 504 / 512 / 512 | 0.721 / 0.716 / 0.716 | 8 (1.6 %) | 0.446 / 0.446 | 0.721 | -0.62 (7), 0.555 | 0 | 100.00 % | 0 |
<!-- asiasweep MNQ: off 20261215-173649-6f5f04, on 20261215-212105-115618, raw 20261215-211543-549319 -->
| asiasweep | MYM | 14 | 527 / 544 / 544 | 0.687 / 0.678 / 0.678 | 17 (3.1 %) | 0.441 / 0.441 | 0.687 | -0.83 (17), 0.417 | 0 | 100.00 % | 0 |
<!-- asiasweep MYM: off 20261215-173649-5c6c9f, on 20261215-211543-339122, raw 20261215-211543-4e83bb -->
| gap | 6E | 23 | 231 / 236 / 236 | 0.603 / 0.615 / 0.620 | 5 (2.1 %) | inf / inf | 0.603 | +4.87 (42), 0.000 | 0 | 100.00 % | 0 |
<!-- gap 6E: off 20261215-173527-afb88c, on 20261215-212035-d25eae, raw 20261215-211301-70a1f5 -->
| gap | ES | 42 | 231 / 239 / 237 | 0.649 / 0.587 / 0.632 | 8 (3.3 %) | 0.012 / 0.122 | 0.649 | -1.84 (7), 0.108 | 0 | 100.00 % | 0 |
<!-- gap ES: off 20261215-173528-6e38e6, on 20261215-211301-98b34c, raw 20261215-211301-789ef0 -->
| gap | MGC | 14 | 146 / 153 / 150 | 0.598 / 0.617 / 0.608 | 7 (4.6 %) | 4.645 / 2.697 | 0.598 | +2.51 (21), 0.020 | 0 | 100.00 % | 0 |
<!-- gap MGC: off 20261215-173519-909281, on 20261215-211241-3b5b70, raw 20261215-211251-84e6fa -->
| gap | MNQ | 14 | 234 / 238 / 239 | 0.916 / 0.939 / 0.934 | 4 (1.7 %) | inf / inf | 0.916 | +3.97 (5), 0.009 | 0 | 100.00 % | 0 |
<!-- gap MNQ: off 20261215-173507-e184d8, on 20261215-211231-ad67df, raw 20261215-211241-1bfef7 -->
| gap | MYM | 14 | 236 / 243 / 244 | 0.985 / 0.971 / 0.988 | 7 (2.9 %) | 0.468 / 1.129 | 0.985 | -0.74 (7), 0.486 | 0 | 100.00 % | 0 |
<!-- gap MYM: off 20261215-173517-9f27ca, on 20261215-211241-40b92b, raw 20261215-211241-8bbcdc -->
| ivb | 6E | 23 | 684 / 714 / 713 | 0.697 / 0.697 / 0.696 | 29 (4.1 %) | 0.657 / 0.657 | 0.699 | -0.17 (30), 0.866 | 0 | 99.85 % | 0 |
<!-- ivb 6E: off 20261215-173719-1e72fe, on 20261215-211633-3f3106, raw 20261215-211633-f0a14f -->
| ivb | ES | 42 | 1038 / 1064 / 1064 | 0.720 / 0.712 / 0.712 | 26 (2.4 %) | 0.470 / 0.470 | 0.720 | -1.03 (26), 0.314 | 0 | 100.00 % | 0 |
<!-- ivb ES: off 20261215-173720-2abdbd, on 20261215-211643-1bf0eb, raw 20261215-211653-aa4011 -->
| ivb | MGC | 14 | 266 / 282 / 282 | 1.011 / 1.024 / 1.024 | 16 (5.7 %) | 1.277 / 1.277 | 1.011 | +0.42 (17), 0.677 | 0 | 100.00 % | 0 |
<!-- ivb MGC: off 20261215-173719-8929d1, on 20261215-211633-ede180, raw 20261215-211633-754aa5 -->
| ivb | MNQ | 14 | 362 / 371 / 371 | 0.997 / 1.001 / 1.001 | 9 (2.4 %) | 1.179 / 1.179 | 0.997 | +0.23 (8), 0.826 | 0 | 100.00 % | 0 |
<!-- ivb MNQ: off 20261215-173709-6aaaf7, on 20261215-211613-ef0466, raw 20261215-211613-4f90f2 -->
| ivb | MYM | 14 | 334 / 349 / 349 | 0.903 / 0.888 / 0.888 | 15 (4.3 %) | 0.630 / 0.630 | 0.903 | -0.64 (15), 0.529 | 0 | 100.00 % | 0 |
<!-- ivb MYM: off 20261215-173709-ad037a, on 20261215-211623-ed25c5, raw 20261215-211633-51f46d -->
| mag7 | 6E | 23 | 208 / 217 / 217 | 0.606 / 0.619 / 0.619 | 9 (4.1 %) | 0.939 / 0.939 | 0.606 | +0.46 (8), 0.658 | 0 | 100.00 % | 0 |
<!-- mag7 6E: off 20261215-173739-85e4f8, on 20261215-211714-f6628e, raw 20261215-211724-18d74c -->
| mag7 | ES | 42 | 1690 / 1744 / 1743 | 0.659 / 0.664 / 0.664 | 54 (3.1 %) | 0.821 / 0.830 | 0.659 | +0.77 (56), 0.446 | 0 | 100.00 % | 0 |
<!-- mag7 ES: off 20261215-173739-e52d18, on 20261215-211724-18e4f8, raw 20261215-211724-3d25ae -->
| mag7 | MGC | 14 | 202 / 212 / 212 | 0.713 / 0.686 / 0.684 | 10 (4.7 %) | 0.275 / 0.262 | 0.713 | -1.37 (10), 0.200 | 0 | 100.00 % | 0 |
<!-- mag7 MGC: off 20261215-173739-6c9928, on 20261215-211714-2a9ecc, raw 20261215-211714-ca12f4 -->
| mag7 | MNQ | 14 | 551 / 565 / 565 | 1.108 / 1.139 / 1.139 | 16 (2.8 %) | 3.039 / 3.039 | 1.108 | +1.99 (16), 0.063 | 0 | 100.00 % | 2 |
<!-- mag7 MNQ: off 20261215-173729-93e40e, on 20261215-211653-5b78af, raw 20261215-211653-73d719 -->
| mag7 | MYM | 14 | 442 / 457 / 456 | 0.883 / 0.930 / 0.925 | 16 (3.5 %) | 3.400 / 3.079 | 0.887 | +2.69 (16), 0.016 | 0 | 100.00 % | 1 |
<!-- mag7 MYM: off 20261215-173739-028381, on 20261215-211653-6d6058, raw 20261215-211703-7becc0 -->
| mtkzonenet | 6E | 23 | 7583 / 7802 / 7798 | 0.281 / 0.280 / 0.276 | 218 (2.8 %) | 0.279 / 0.169 | 0.280 | -0.08 (237), 0.936 | 23 | 99.99 % | 0 |
<!-- mtkzonenet 6E: off 20261215-173910-5ee84b, on 20261215-211221-627aae, raw 20261215-211221-315b65 -->
| mtkzonenet | ES | 42 | 17173 / 17685 / 17684 | 0.295 / 0.295 / 0.295 | 508 (2.9 %) | 0.314 / 0.288 | 0.295 | +0.73 (540), 0.464 | 36 | 99.96 % | 3 |
<!-- mtkzonenet ES: off 20261215-173507-f4cabb, on 20261215-211221-97032e, raw 20261215-211231-6e23fe -->
| mtkzonenet | MGC | 14 | 5280 / 5515 / 5508 | 0.387 / 0.383 / 0.371 | 235 (4.3 %) | 0.313 / 0.181 | 0.387 | -1.65 (258), 0.101 | 16 | 99.98 % | 1 |
<!-- mtkzonenet MGC: off 20261215-173507-7c22d1, on 20261215-211211-11f315, raw 20261215-211221-16013d -->
| mtkzonenet | MNQ | 14 | 7565 / 7797 / 7793 | 0.575 / 0.572 / 0.572 | 230 (2.9 %) | 0.489 / 0.479 | 0.575 | -1.23 (243), 0.219 | 15 | 99.97 % | 0 |
<!-- mtkzonenet MNQ: off 20261215-173449-f21b1e, on 20261215-211201-888516, raw 20261215-211201-61b12d -->
| mtkzonenet | MYM | 14 | 7428 / 7659 / 7662 | 0.388 / 0.388 / 0.389 | 232 (3.0 %) | 0.398 / 0.419 | 0.388 | +0.21 (246), 0.834 | 13 | 100.00 % | 1 |
<!-- mtkzonenet MYM: off 20261215-173457-2c1b29, on 20261215-211201-1042f2, raw 20261215-211211-f15b9e -->
| nakedpoc | MNQ | 14 | 1272 / 1308 / 1304 | 0.931 / 0.934 / 0.940 | 44 (3.4 %) | 1.089 / 1.219 | 0.929 | +0.40 (46), 0.693 | 0 | 98.02 % | 33 |
<!-- nakedpoc MNQ: off 20261215-173810-444501, on 20261215-211814-9ca82b, raw 20261215-211814-9b809c -->
| noanet | 6E | 23 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- noanet 6E: off 20261215-173429-e85108, on 20261215-211110-a40308, raw 20261215-211110-f16864 -->
| noanet | ES | 42 | 79 / 83 / 83 | 0.676 / 0.635 / 0.635 | 4 (4.8 %) | 0.053 / 0.053 | 0.676 | -1.09 (4), 0.344 | 0 | 100.00 % | 0 |
<!-- noanet ES: off 20261215-173427-4e3b02, on 20261215-211120-ffdd99, raw 20261215-211120-7cff9b -->
| noanet | MGC | 14 | 564 / 590 / 590 | 0.910 / 0.912 / 0.912 | 26 (4.4 %) | 0.998 / 0.998 | 0.910 | +0.22 (30), 0.825 | 0 | 100.00 % | 0 |
<!-- noanet MGC: off 20261215-173427-aaf04c, on 20261215-211100-fe703b, raw 20261215-211110-53327d -->
| noanet | MNQ | 14 | 762 / 794 / 794 | 1.164 / 1.159 / 1.160 | 32 (4.0 %) | 1.061 / 1.076 | 1.164 | -0.11 (32), 0.915 | 0 | 100.00 % | 0 |
<!-- noanet MNQ: off 20261215-173417-6f4194, on 20261215-211050-79c0d5, raw 20261215-211050-f706ae -->
| noanet | MYM | 14 | 759 / 784 / 784 | 0.823 / 0.823 / 0.824 | 25 (3.2 %) | 0.824 / 0.859 | 0.823 | -0.07 (24), 0.941 | 0 | 100.00 % | 0 |
<!-- noanet MYM: off 20261215-173427-849744, on 20261215-211050-e39758, raw 20261215-211100-726987 -->
| nocpon | 6E | 23 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- nocpon 6E: off 20261215-173539-35f738, on 20261215-211332-f0d34c, raw 20261215-211332-95d59b -->
| nocpon | ES | 42 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- nocpon ES: off 20261215-173548-e7a569, on 20261215-211332-57cdd8, raw 20261215-211342-c50994 -->
| nocpon | MGC | 14 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- nocpon MGC: off 20261215-173539-fde85d, on 20261215-211321-8b1c6b, raw 20261215-211331-1f1039 -->
| nocpon | MNQ | 14 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- nocpon MNQ: off 20261215-173528-6d293f, on 20261215-211301-ae1cc5, raw 20261215-211308-c5a60b -->
| nocpon | MYM | 14 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- nocpon MYM: off 20261215-173538-fa15b5, on 20261215-211311-2f09b4, raw 20261215-211321-045e10 -->
| nyvaesnet | ES | 42 | 2463 / 2539 / 2539 | 0.607 / 0.597 / 0.597 | 76 (3.0 %) | 0.348 / 0.348 | 0.607 | -2.39 (80), 0.019 | 0 | 100.00 % | 0 |
<!-- nyvaesnet ES: off 20261215-173810-1156c3, on 20261215-211814-3d2f95, raw 20261215-211814-f2befb -->
| onbiasorbnet | 6E | 23 | 649 / 678 / 679 | 0.787 / 0.798 / 0.802 | 29 (4.3 %) | 1.312 / 1.204 | 0.781 | +1.05 (31), 0.304 | 0 | 91.53 % | 0 |
<!-- onbiasorbnet 6E: off 20261215-173336-096d01, on 20261215-210929-2c8488, raw 20261215-210929-621490 -->
| onbiasorbnet | ES | 42 | 818 / 843 / 841 | 0.868 / 0.875 / 0.874 | 23 (2.7 %) | 1.069 / 1.077 | 0.870 | +0.36 (23), 0.724 | 0 | 92.32 % | 1 |
<!-- onbiasorbnet ES: off 20261215-173346-a8d6e0, on 20261215-210929-c11439, raw 20261215-212035-f5536a -->
| onbiasorbnet | MGC | 14 | 254 / 267 / 267 | 1.092 / 1.110 / 1.114 | 13 (4.9 %) | 1.528 / 1.537 | 1.088 | +0.51 (13), 0.617 | 0 | 70.47 % | 0 |
<!-- onbiasorbnet MGC: off 20261215-173900-fd0202, on 20261215-212035-6b9072, raw 20261215-210908-829c20 -->
| onbiasorbnet | MNQ | 14 | 310 / 321 / 321 | 1.121 / 1.138 / 1.137 | 11 (3.4 %) | 1.647 / 1.646 | 1.122 | +0.54 (11), 0.598 | 0 | 94.19 % | 0 |
<!-- onbiasorbnet MNQ: off 20261215-173318-724b3c, on 20261215-210920-79a9f1, raw 20261215-210921-898eda -->
| onbiasorbnet | MYM | 14 | 339 / 349 / 349 | 1.087 / 1.069 / 1.068 | 10 (2.9 %) | 0.601 / 0.618 | 1.089 | -0.69 (9), 0.504 | 0 | 94.40 % | 0 |
<!-- onbiasorbnet MYM: off 20261215-173900-8c6dbd, on 20261215-210908-ad9897, raw 20261215-210908-61e592 -->
| orb15net | 6E | 23 | 1297 / 1338 / 1336 | 0.723 / 0.724 / 0.716 | 41 (3.1 %) | 0.725 / 0.506 | 0.723 | -0.05 (42), 0.958 | 0 | 100.00 % | 0 |
<!-- orb15net 6E: off 20261215-173407-1588f0, on 20261215-211030-8ef8f9, raw 20261215-211040-76b0e1 -->
| orb15net | ES | 42 | 2017 / 2080 / 2079 | 0.842 / 0.838 / 0.840 | 63 (3.0 %) | 0.722 / 0.807 | 0.842 | -0.54 (66), 0.590 | 0 | 100.00 % | 0 |
<!-- orb15net ES: off 20261215-173417-017974, on 20261215-211040-513049, raw 20261215-211050-ee846a -->
| orb15net | MGC | 14 | 587 / 614 / 612 | 0.875 / 0.876 / 0.895 | 27 (4.4 %) | 0.890 / 1.500 | 0.875 | +0.03 (28), 0.976 | 0 | 100.00 % | 0 |
<!-- orb15net MGC: off 20261215-173408-0e2307, on 20261215-211030-06071c, raw 20261215-211030-c67eb4 -->
| orb15net | MNQ | 14 | 795 / 822 / 822 | 1.079 / 1.075 / 1.075 | 27 (3.3 %) | 0.963 / 0.963 | 1.079 | -0.25 (28), 0.802 | 0 | 100.00 % | 0 |
<!-- orb15net MNQ: off 20261215-173406-6b3110, on 20261215-211010-bf5d26, raw 20261215-211020-9c97d6 -->
| orb15net | MYM | 14 | 748 / 774 / 774 | 0.911 / 0.908 / 0.905 | 26 (3.4 %) | 0.785 / 0.710 | 0.911 | -0.25 (27), 0.803 | 0 | 100.00 % | 0 |
<!-- orb15net MYM: off 20261215-173407-32c5c8, on 20261215-211030-ead401, raw 20261215-211020-66c47e -->
| sigmanet | 6E | 23 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- sigmanet 6E: off 20261215-173356-9b75cb, on 20261215-211000-44e85e, raw 20261215-211010-9b97c3 -->
| sigmanet | ES | 42 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- sigmanet ES: off 20261215-173356-3d3a1f, on 20261215-211010-63fb60, raw 20261215-212045-0e4c80 -->
| sigmanet | MGC | 14 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- sigmanet MGC: off 20261215-173348-fc2c1d, on 20261215-210949-a9fc82, raw 20261215-210948-e38e55 -->
| sigmanet | MNQ | 14 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- sigmanet MNQ: off 20261215-173346-d34059, on 20261215-210939-0f1e87, raw 20261215-210949-e03180 -->
| sigmanet | MYM | 14 | 9 / 9 / 9 | 0.637 / 0.637 / 0.637 | 0 (0.0 %) | inf / inf | 0.637 | — | 0 | 100.00 % | 0 |
<!-- sigmanet MYM: off 20261215-173338-ee5a37, on 20261215-210949-73c730, raw 20261215-210949-7ad77e -->
| silverbullet | 6E | 23 | 258 / 268 / 268 | 0.636 / 0.614 / 0.614 | 10 (3.7 %) | 0.158 / 0.158 | 0.636 | -1.94 (11), 0.079 | 0 | 100.00 % | 0 |
<!-- silverbullet 6E: off 20261215-173800-cd7a3c, on 20261215-211754-fe2b3b, raw 20261215-211754-e65955 -->
| silverbullet | ES | 42 | 412 / 420 / 420 | 0.837 / 0.826 / 0.826 | 8 (1.9 %) | 0.381 / 0.381 | 0.837 | -1.00 (7), 0.349 | 0 | 100.00 % | 0 |
<!-- silverbullet ES: off 20261215-173800-61a06a, on 20261215-211804-4f599e, raw 20261215-211804-36f9ef -->
| silverbullet | MGC | 14 | 120 / 130 / 130 | 0.885 / 0.888 / 0.888 | 10 (7.7 %) | 0.936 / 0.936 | 0.885 | +0.10 (11), 0.924 | 0 | 100.00 % | 0 |
<!-- silverbullet MGC: off 20261215-173759-44060a, on 20261215-211754-f67433, raw 20261215-211754-59709b -->
| silverbullet | MNQ | 14 | 178 / 182 / 182 | 1.061 / 1.078 / 1.078 | 4 (2.2 %) | 2.774 / 2.774 | 1.061 | +0.83 (3), 0.464 | 0 | 100.00 % | 0 |
<!-- silverbullet MNQ: off 20261215-173759-6dc2db, on 20261215-211734-6f3472, raw 20261215-211734-5c6636 -->
| silverbullet | MYM | 14 | 154 / 160 / 160 | 0.653 / 0.619 / 0.619 | 6 (3.8 %) | 0.000 / 0.000 | 0.653 | -7.39 (158), 0.000 | 0 | 100.00 % | 0 |
<!-- silverbullet MYM: off 20261215-173759-5f3d12, on 20261215-211744-ff9984, raw 20261215-211744-a25d5a -->
| svp | 6E | 23 | 559 / 573 / 569 | 0.571 / 0.573 / 0.570 | 14 (2.4 %) | 0.648 / 0.507 | 0.571 | +0.20 (14), 0.843 | 0 | 100.00 % | 0 |
<!-- svp 6E: off 20261215-173618-8d4156, on 20261215-211442-134213, raw 20261215-211442-cd4e8c -->
| svp | ES | 42 | 1574 / 1620 / 1610 | 0.667 / 0.673 / 0.681 | 46 (2.8 %) | 0.902 / 1.557 | 0.667 | +0.92 (47), 0.361 | 0 | 100.00 % | 0 |
<!-- svp ES: off 20261215-173619-5c54a8, on 20261215-211452-06f5f1, raw 20261215-211452-16cddc -->
| svp | MGC | 14 | 311 / 322 / 316 | 0.911 / 0.915 / 0.910 | 11 (3.4 %) | 1.024 / 0.864 | 0.911 | +0.18 (11), 0.857 | 0 | 100.00 % | 0 |
<!-- svp MGC: off 20261215-173618-7b1ee8, on 20261215-211438-4aa37c, raw 20261215-211442-1f6cb2 -->
| svp | MNQ | 14 | 558 / 568 / 568 | 0.914 / 0.929 / 0.935 | 10 (1.8 %) | 2.191 / 3.418 | 0.914 | +1.31 (9), 0.221 | 0 | 100.00 % | 0 |
<!-- svp MNQ: off 20261215-173608-aa4c56, on 20261215-211422-769b30, raw 20261215-212035-47330f -->
| svp | MYM | 14 | 498 / 518 / 514 | 0.695 / 0.689 / 0.691 | 20 (3.9 %) | 0.550 / 0.582 | 0.695 | -0.46 (21), 0.652 | 0 | 100.00 % | 0 |
<!-- svp MYM: off 20261215-173618-c5f2a0, on 20261215-211432-5f95a4, raw 20261215-211432-693cad -->
| tksnet | 6E | 23 | 2452 / 2526 / 2527 | 0.670 / 0.668 / 0.668 | 75 (3.0 %) | 0.630 / 0.638 | 0.669 | -0.24 (79), 0.811 | 0 | 100.00 % | 1 |
<!-- tksnet 6E: off 20261215-173236-9adeae, on 20261215-210808-f03011, raw 20261215-210808-03519b -->
| tksnet | ES | 42 | 4430 / 4550 / 4551 | 0.681 / 0.684 / 0.682 | 125 (2.7 %) | 0.760 / 0.708 | 0.682 | +0.60 (131), 0.552 | 0 | 100.00 % | 5 |
<!-- tksnet ES: off 20261215-173236-8deb54, on 20261215-210808-a5cb6d, raw 20261215-210808-02dc6d -->
| tksnet | MGC | 14 | 992 / 1040 / 1040 | 0.842 / 0.834 / 0.834 | 48 (4.6 %) | 0.670 / 0.681 | 0.842 | -0.75 (52), 0.458 | 0 | 100.00 % | 0 |
<!-- tksnet MGC: off 20261215-173236-185a93, on 20261215-210748-a8b09f, raw 20261215-210748-6ae6df -->
| tksnet | MNQ | 14 | 1403 / 1448 / 1449 | 0.966 / 0.968 / 0.967 | 48 (3.3 %) | 1.074 / 1.024 | 0.965 | +0.36 (50), 0.718 | 0 | 100.00 % | 3 |
<!-- tksnet MNQ: off 20261215-173236-b30408, on 20261215-210748-bbcadb, raw 20261215-210748-d323e2 -->
| tksnet | MYM | 14 | 1388 / 1438 / 1437 | 0.794 / 0.798 / 0.798 | 51 (3.5 %) | 0.926 / 0.929 | 0.793 | +0.53 (54), 0.595 | 0 | 100.00 % | 1 |
<!-- tksnet MYM: off 20261215-173236-5ed7a6, on 20261215-210747-e4ab59, raw 20261215-210747-3d5995 -->
| tmr | 6E | 23 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- tmr 6E: off 20261215-173559-cd7014, on 20261215-211412-1843ef, raw 20261215-211412-eaa7c2 -->
| tmr | ES | 42 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- tmr ES: off 20261215-173608-a03a93, on 20261215-211412-738ae0, raw 20261215-211412-a51cfb -->
| tmr | MGC | 14 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- tmr MGC: off 20261215-173559-021957, on 20261215-211402-6da01c, raw 20261215-211402-7f8573 -->
| tmr | MNQ | 14 | 0 / 0 / 0 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 0.00 % | 0 |
<!-- tmr MNQ: off 20261215-173548-6778ff, on 20261215-211342-869b64, raw 20261215-211352-25be0e -->
| tmr | MYM | 14 | 1 / 1 / 1 | inf / inf / inf | 0 (0.0 %) | inf / inf | inf | — | 0 | 100.00 % | 0 |
<!-- tmr MYM: off 20261215-173558-13aec3, on 20261215-211352-46b980, raw 20261215-211352-74451d -->
| varev | 6E | 23 | 282 / 291 / 287 | 0.715 / 0.720 / 0.734 | 9 (3.1 %) | 0.870 / 2.054 | 0.715 | +0.19 (8), 0.853 | 0 | 100.00 % | 0 |
<!-- varev 6E: off 20261215-173638-3a2b2d, on 20261215-211523-b04005, raw 20261215-211523-fac8a5 -->
| varev | ES | 42 | 486 / 494 / 489 | 0.705 / 0.692 / 0.700 | 8 (1.6 %) | 0.166 / 0.000 | 0.705 | -1.91 (8), 0.094 | 0 | 100.00 % | 0 |
<!-- varev ES: off 20261215-173649-55d68a, on 20261215-211523-042915, raw 20261215-211523-6493e1 -->
| varev | MGC | 14 | 138 / 141 / 142 | 0.761 / 0.756 / 0.794 | 3 (2.1 %) | 0.482 / 2.610 | 0.761 | -0.25 (2), 0.821 | 0 | 100.00 % | 0 |
<!-- varev MGC: off 20261215-173638-cc7d51, on 20261215-211522-82134e, raw 20261215-211523-e3c504 -->
| varev | MNQ | 14 | 153 / 158 / 160 | 0.750 / 0.734 / 0.720 | 5 (3.2 %) | 0.299 / 0.174 | 0.750 | -0.84 (5), 0.444 | 0 | 100.00 % | 0 |
<!-- varev MNQ: off 20261215-173628-4ec3ca, on 20261215-211502-f8462b, raw 20261215-211502-6d1cb5 -->
| varev | MYM | 14 | 161 / 164 / 163 | 0.993 / 0.968 / 0.976 | 3 (1.8 %) | 0.000 / 0.000 | 0.993 | -7.10 (154), 0.000 | 0 | 100.00 % | 0 |
<!-- varev MYM: off 20261215-173628-a92a10, on 20261215-211502-c525b9, raw 20261215-211502-7f418d -->
| voltbreaknet | 6E | 23 | 849 / 877 / 875 | 0.869 / 0.856 / 0.864 | 26 (3.0 %) | 0.690 / 0.700 | 0.862 | -0.48 (27), 0.632 | 0 | 99.18 % | 5 |
<!-- voltbreaknet 6E: off 20261215-173318-80e4a0, on 20261215-210828-9f18d8, raw 20261215-210828-863744 -->
| voltbreaknet | ES | 42 | 1686 / 1733 / 1730 | 0.959 / 0.958 / 0.964 | 44 (2.5 %) | 1.149 / 1.149 | 0.953 | +0.50 (45), 0.616 | 0 | 99.35 % | 8 |
<!-- voltbreaknet ES: off 20261215-173318-e78a36, on 20261215-212035-1c9bb7, raw 20261215-210919-212396 -->
| voltbreaknet | MGC | 14 | 413 / 439 / 437 | 1.085 / 1.090 / 1.086 | 24 (5.5 %) | 1.112 / 1.112 | 1.089 | +0.01 (26), 0.989 | 0 | 99.28 % | 1 |
<!-- voltbreaknet MGC: off 20261215-173335-435120, on 20261215-210828-4d0404, raw 20261215-210828-a577d9 -->
| voltbreaknet | MNQ | 14 | 609 / 631 / 631 | 1.189 / 1.183 / 1.183 | 22 (3.5 %) | 1.024 / 1.024 | 1.189 | -0.28 (22), 0.779 | 0 | 100.00 % | 0 |
<!-- voltbreaknet MNQ: off 20261215-173236-ad756d, on 20261215-210808-b82626, raw 20261215-210808-c362fe -->
| voltbreaknet | MYM | 14 | 542 / 561 / 561 | 0.842 / 0.828 / 0.828 | 19 (3.4 %) | 0.558 / 0.558 | 0.842 | -0.84 (19), 0.413 | 0 | 100.00 % | 0 |
<!-- voltbreaknet MYM: off 20261215-173316-4d177c, on 20261215-210828-02d511, raw 20261215-210828-bb8fb8 -->
| vwapadxnet | 6E | 23 | 812 / 841 / 841 | 0.302 / 0.291 / 0.291 | 29 (3.4 %) | 0.095 / 0.095 | 0.302 | -2.18 (30), 0.038 | 0 | 100.00 % | 0 |
<!-- vwapadxnet 6E: off 20261215-173447-54c641, on 20261215-211141-acf2fc, raw 20261215-211151-07400b -->
| vwapadxnet | ES | 42 | 1351 / 1391 / 1391 | 0.231 / 0.230 / 0.230 | 40 (2.9 %) | 0.200 / 0.200 | 0.231 | -0.82 (41), 0.418 | 0 | 100.00 % | 0 |
<!-- vwapadxnet ES: off 20261215-173449-1974ff, on 20261215-211151-f2b69b, raw 20261215-211151-14bd0d -->
| vwapadxnet | MGC | 14 | 293 / 306 / 306 | 0.366 / 0.358 / 0.358 | 13 (4.2 %) | 0.227 / 0.227 | 0.366 | -0.73 (13), 0.481 | 0 | 100.00 % | 0 |
<!-- vwapadxnet MGC: off 20261215-173447-78e408, on 20261215-211140-74d4c2, raw 20261215-211140-0cb528 -->
| vwapadxnet | MNQ | 14 | 404 / 420 / 420 | 0.706 / 0.684 / 0.684 | 16 (3.8 %) | 0.272 / 0.272 | 0.706 | -1.17 (18), 0.257 | 0 | 100.00 % | 0 |
<!-- vwapadxnet MNQ: off 20261215-173437-8fd652, on 20261215-211120-1892ba, raw 20261215-211130-c0e159 -->
| vwapadxnet | MYM | 14 | 377 / 393 / 393 | 0.385 / 0.412 / 0.412 | 16 (4.1 %) | 1.745 / 1.745 | 0.385 | +1.17 (16), 0.261 | 0 | 100.00 % | 0 |
<!-- vwapadxnet MYM: off 20261215-173437-4ff795, on 20261215-211130-504fbe, raw 20261215-211130-e9215f -->

Párov s obchodmi 73: PF on > off v 34, PF on < off v 37, rovnaké v 2.

| stratégia | trhov s p | spolu z (Stouffer) | v okne horšie / lepšie | trhov s ≥ 10 v okne | spolu z z nich |
|---|---:|---:|---|---:|---:|
| asiasweep | 5 | -1.39 | 4 / 1 | 4 | -1.25 |
| gap | 5 | +3.10 | 2 / 3 | 0 | — |
| ivb | 5 | -0.52 | 3 / 2 | 4 | -0.69 |
| mag7 | 5 | +1.87 | 1 / 4 | 4 | +1.87 |
| mtkzonenet | 5 | -0.90 | 3 / 2 | 5 | -0.90 |
| nakedpoc | 1 | +0.40 | 0 / 1 | 1 | +0.40 |
| noanet | 4 | -0.45 | 3 / 1 | 3 | +0.02 |
| nyvaesnet | 1 | -2.35 | 1 / 0 | 1 | -2.35 |
| onbiasorbnet | 5 | +0.78 | 1 / 4 | 5 | +0.78 |
| orb15net | 5 | -0.48 | 4 / 1 | 5 | -0.48 |
| silverbullet | 5 | -3.89 | 3 / 2 | 2 | -1.17 |
| svp | 5 | +0.92 | 1 / 4 | 5 | +0.92 |
| tksnet | 5 | +0.23 | 2 / 3 | 5 | +0.23 |
| varev | 5 | -4.06 | 4 / 1 | 0 | — |
| voltbreaknet | 5 | -0.48 | 3 / 2 | 5 | -0.48 |
| vwapadxnet | 5 | -1.61 | 4 / 1 | 5 | -1.61 |

Bez obchodov v oboch behoch: noanet 6E, nocpon 6E, nocpon ES, nocpon MGC, nocpon MNQ, nocpon MYM, sigmanet 6E, sigmanet ES, sigmanet MGC, sigmanet MNQ, tmr 6E, tmr ES, tmr MGC, tmr MNQ.

## Dvojice bez obchodov alebo s neúplným obdobím (fill v2)

- 14 dvojíc nemá obchod v žiadnom režime: `nocpon` (5), `tmr` (4), `sigmanet` (4) a `noanet` 6E. `tmr` MYM má 1 obchod
  a `sigmanet` MYM 9. Príčina je mimo U5.2 a platí aj pre `--roll-adjust off`.
- Fill v2 zapne riziko testu (§17, `TEST_RISK_DOLLAR` 1000 USD, `entry_sizing.test_risk_config`). Pevný počet
  kontraktov sa vypne a obal `EntrySizingEngine` vynechá vstup, pri ktorom strata na stope prekročí riziko.
- `nocpon` nemá stop, len poistku 10 % ceny. Engine nastaví počet aspoň na 1 kontrakt (`nocpon/engine.py`), ale
  1 kontrakt MNQ pri cene 12 800 × poistka 10 % × 2 USD ≈ 2 560 USD je viac než riziko, a obal vstup vynechá.
  Ladiaci skript mimo repozitára ukázal 50 vstupov enginu za január a február 2021 a žiadny vstup za obalom.
- `tmr` má tiež `stopPct` 0. `sigmanet` a `noanet` sú C# s vlastnými obalmi vstupov (`native_entry_layers`), obal
  Pythonu sa na ne nepoužije. `noa` má `hardStopPct` 1: na 6E je to ~1 % × 1,1 × 125 000 ≈ 1 375 USD na kontrakt.
  `sigma` má `slPct` 0. Príčinu v C# obale som neoveril.
- `noanet` ES má obchody len od 2015-01-06 do 2016-06-27 (1,5 z 10,7 roka L, 6 rollov): pri vyššej cene ES stop
  prekročí riziko.
- S `--fill v1` (pevný počet z profilu) dá `nocpon` MNQ 20210101-20211001 170 obchodov (beh `20261215-174321-921bc1`).
  Preto sú `nocpon` a `tmr` zmerané ešte raz s `--fill v1` (nižšie), len ako porovnanie režimov. Trezor ani odolnosť
  sa s v1 nevyhodnotia. `sigma` a `noa` 6E nemajú obchody ani v tomto meraní.

## Porovnanie s fill v1: `nocpon` a `tmr`

`nocpon` má okrem okien `auto` vlastné okno rollu (`skipRoll`, 7. až 16. deň marca, júna, septembra a decembra).
Ono ostáva zapnuté vo všetkých troch režimoch.

| stratégia | trh | rolov | obchody off / on / raw | PF off / on / raw | on v okne | PF v okne on / raw | PF on mimo | t (df), p | zrušené | presne | off bez páru |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nocpon | 6E | 23 | 619 / 558 / 635 | 0.847 / 0.879 / 0.875 | 9 (1.6 %) | 2.475 / 2.849 | 0.859 | +1.23 (8), 0.254 | 0 | 99.27 % | 71 |
<!-- nocpon 6E: off 20261215-174650-488860, on 20261215-211914-372296, raw 20261215-211914-ca93d8 -->
| nocpon | ES | 42 | 1864 / 1895 / 1902 | 1.044 / 1.070 / 1.078 | 37 (2.0 %) | 3.375 / 3.719 | 1.039 | +2.19 (37), 0.035 | 0 | 98.55 % | 30 |
<!-- nocpon ES: off 20261215-174701-cde26c, on 20261215-211914-e91030, raw 20261215-212125-9a3e7b -->
| nocpon | MGC | 14 | 531 / 523 / 560 | 1.253 / 1.243 / 1.246 | 25 (4.8 %) | 1.145 / 1.111 | 1.248 | -0.22 (28), 0.829 | 0 | 99.40 % | 35 |
<!-- nocpon MGC: off 20261215-174821-383f3c, on 20261215-211854-de3a07, raw 20261215-211914-81c30a -->
| nocpon | MNQ | 14 | 515 / 523 / 524 | 1.371 / 1.377 / 1.383 | 9 (1.7 %) | 1.820 / 1.820 | 1.365 | +0.51 (8), 0.624 | 0 | 99.81 % | 2 |
<!-- nocpon MNQ: off 20261215-174620-c20cea, on 20261215-211854-7b0a2c, raw 20261215-212125-4a72d3 -->
| nocpon | MYM | 14 | 460 / 472 / 468 | 1.110 / 1.108 / 1.127 | 9 (1.9 %) | 1.736 / 1.724 | 1.090 | +0.47 (8), 0.652 | 0 | 99.35 % | 0 |
<!-- nocpon MYM: off 20261215-174620-f82c80, on 20261215-211854-9a77a9, raw 20261215-211854-97c0df -->
| tmr | 6E | 23 | 120 / 135 / 135 | 1.002 / 0.953 / 0.953 | 15 (11.1 %) | 0.658 / 0.658 | 1.002 | -0.49 (16), 0.628 | 0 | 100.00 % | 0 |
<!-- tmr 6E: off 20261215-174921-53a225, on 20261215-212005-9ec4a4, raw 20261215-212005-151d3c -->
| tmr | ES | 42 | 220 / 240 / 240 | 1.515 / 1.534 / 1.534 | 21 (8.8 %) | 1.775 / 1.775 | 1.515 | +0.18 (24), 0.858 | 0 | 100.00 % | 1 |
<!-- tmr ES: off 20261215-174751-263f8a, on 20261215-212015-7383ff, raw 20261215-212015-f47074 -->
| tmr | MGC | 14 | 63 / 65 / 65 | 2.151 / 2.199 / 2.199 | 2 (3.1 %) | inf / inf | 2.151 | +0.53 (4), 0.628 | 0 | 100.00 % | 0 |
<!-- tmr MGC: off 20261215-174731-54095a, on 20261215-211955-8f63fb, raw 20261215-211955-20db0d -->
| tmr | MNQ | 14 | 77 / 87 / 87 | 2.239 / 2.657 / 2.657 | 10 (11.5 %) | inf / inf | 2.239 | +1.44 (11), 0.176 | 0 | 100.00 % | 0 |
<!-- tmr MNQ: off 20261215-174841-507224, on 20261215-211935-2beec0, raw 20261215-211935-57ee95 -->
| tmr | MYM | 14 | 71 / 77 / 77 | 1.263 / 1.327 / 1.327 | 6 (7.8 %) | 4.921 / 4.921 | 1.263 | +0.53 (6), 0.614 | 0 | 100.00 % | 0 |
<!-- tmr MYM: off 20261215-174721-635c9c, on 20261215-211945-e3adf8, raw 20261215-211945-e42103 -->

Párov s obchodmi 10: PF on > off v 7, PF on < off v 3, rovnaké v 0.

| stratégia | trhov s p | spolu z (Stouffer) | v okne horšie / lepšie | trhov s ≥ 10 v okne | spolu z z nich |
|---|---:|---:|---|---:|---:|
| nocpon | 5 | +1.78 | 1 / 4 | 2 | +1.34 |
| tmr | 5 | +0.91 | 1 / 4 | 3 | +0.60 |

Bez obchodov v oboch behoch: žiadna dvojica.

## Obchody cez roll

- Obchod cez roll je otvorený pred 00:00 UTC dňa rollu a zatvorený po ňom. Skip-roll blokuje len vstupy a back-adjust
  nemení otvorenú pozíciu, preto sú tieto obchody v `off` a `on` rovnaké. Jediná výnimka je `nocpon` MGC s fill v1:
  13 obchodov v `off` a 12 v `on`.
- „Z toho skok“ je odhad: cena zatvorenia × (1 − 1 / skok) × počet × hodnota bodu, so znamienkom smeru. Odhad
  počíta s cenou zatvorenia, nie s cenou pri rolle. Preto môže byť väčší než celé PnL (napr. `ivb` 6E).

| stratégia, trh (`on`) | cez roll | PnL | z toho skok |
|---|---:|---:|---:|
| ivb 6E | 1 | 581 | 6444 |
| ivb ES | 1 | 412 | 1165 |
| ivb MNQ | 1 | 604 | 816 |
| mag7 6E | 1 | 1303 | 1087 |
| mag7 ES | 4 | 375 | -1254 |
| mag7 MGC | 2 | -5453 | -5558 |
| mag7 MNQ | 2 | 463 | 385 |
| mag7 MYM | 1 | 1433 | -22 |
| mtkzonenet ES | 4 | -9850 | -1685 |
| mtkzonenet MGC | 1 | -13197 | -13198 |
| nakedpoc MNQ | 6 | -454 | 15 |
| nocpon MGC | 12 | 3661 | 3298 |
| nyvaesnet ES | 1 | 800 | 1553 |
| silverbullet 6E | 1 | 1050 | 4221 |
| silverbullet ES | 1 | -1900 | -1400 |
| silverbullet MGC | 1 | 1737 | 5038 |
| svp 6E | 1 | -1016 | -1344 |
| svp MGC | 2 | -13816 | -13407 |
| tksnet 6E | 5 | -9472 | -7936 |
| tksnet ES | 8 | 1550 | 6183 |
| tksnet MGC | 5 | -7937 | -6985 |
| tksnet MNQ | 5 | -1257 | 288 |
| tksnet MYM | 3 | -1141 | -669 |
| tmr MGC | 2 | 536 | 778 |
| varev MNQ | 1 | 2821 | -20 |
| varev MYM | 2 | 1132 | 476 |

## Zistenia

- **Obchody mimo okna sa menia málo.** 52 zo 73 dvojíc s obchodmi má obchody mimo okna rovnaké v oboch smeroch
  (otvorenie, smer, zatvorenie, počet, PnL). Ostatné:
  - `onbiasorbnet` na všetkých 5 trhoch: presne 70,47 % (MGC) až 94,40 %. Podľa kontroly A sú rozdiely aj pred prvým
    rollom L, zdrojom je pravdepodobne predhistória cez `scale_to`.
  - `nakedpoc` MNQ: v `on` chýba 33 obchodov `off`; `voltbreaknet` 6E, ES a MGC 5, 8 a 1; `tksnet` 1 až 5 na štyroch
    trhoch; `mtkzonenet`, `mag7` a `onbiasorbnet` ES do 3. Časť obchodov chýba preto, lebo pozícia otvorená v okne
    prekryje neskorší vstup.
  - `ivb` 6E (99,85 %) a `mtkzonenet` 6E a MNQ (99,99 % a 99,97 %) majú mimo okna obchody `on`, ktoré `off` nemá,
    bez chýbajúcich obchodov `off`.
- **Okno pridá 3,1 % obchodov.** 3 005 obchodov v okne z 96 279; na dvojici 1,6 % až 7,7 %, 25 zo 71 dvojíc je mimo
  2 až 4 %.
- **PF sa mení málo.** PF on − off: medián −0,001, rozsah −0,062 (`gap` ES) až +0,047 (`mag7` MYM), PF on > off
  na 34 dvojiciach a PF on < off na 37. PF on − raw: medián 0,000, rozsah −0,045 (`gap` ES) až +0,014 (`varev` MNQ).
- **Obchody v okne nie sú jednotne horšie.** PF v okne je menší než PF mimo okna na 37 zo 71 dvojíc s obchodom
  v okne, medián t −0,11. p < 0,05 má 8 zo 71 dvojíc. Pri nezávislých platných testoch by sa čakalo ~3,6, ale 3 z 8 sú
  degenerované (nižšie). 5 z 8 má v okne 3 až 7 obchodov (`gap` 6E, MGC a MNQ, `silverbullet` MYM, `varev` MYM).
- **Spolu za stratégiu:** v stĺpci s ≥ 10 obchodmi v okne je najnižšie `nyvaesnet` −2,35 (1 trh), `vwapadxnet`
  −1,61 a `asiasweep` −1,25, najvyššie `mag7` +1,87. Hranica Bonferroni pre 16 stratégií je ~2,96 a žiadna ju
  neprekročí. Filter ≥ 10 je zvolený po prvom výsledku.
- V nefiltrovanom stĺpci hranicu prekročia `gap` (+3,10), `silverbullet` (−3,89) a `varev` (−4,06). Ich z sú
  degenerované: `silverbullet` MYM má v okne 6 a `varev` MYM 3 straty po ~1 000 USD (riziko testu), rozptyl v okne je
  ~0. `gap` má v okne 6E 5 z 5 a MNQ 4 z 4 výhier (PF inf). ES, MNQ a MYM majú tie isté dátumy rollov, testy preto nie sú nezávislé.
- **`mtkzone` po oprave H1:** spolu z −0,90 (pred opravou −2,84, `mtkzonenet` 4 z 5 trhov horšie, teraz 3 z 5).
  PF v okne on / raw: 6E 0,279 / 0,169, ES 0,314 / 0,288, MGC 0,313 / 0,181, MNQ 0,489 / 0,479, MYM 0,398 / 0,419.
  Beh `raw` nesie artefakt H1. Meranie 30. 11. (príznak `prior_session` pre `mtkzone`) porovnávalo skip-roll on proti
  off bez back-adjustu, teda rovnako s artefaktom; bolo aj s inou veľkosťou pozície (riziko testu platí od 7. 12.).
  Či príznak stál na artefakte, toto meranie neoveruje.
- **Fill v1 `nocpon` a `tmr`:** PF on > off na 7 z 10 dvojíc, spolu z +1,78 (`nocpon`) a +0,91 (`tmr`). `nocpon` má
  v `on` menej obchodov než v `off` aj `raw` na 6E (558 / 619 / 635) a MGC (523 / 531 / 560); v `on` chýba 71 a 35
  obchodov `off`. Rozdiel je mimo okna a meranie jeho príčinu nehľadalo.
- **Pozícia cez roll:** `nocpon` drží nočnú pozíciu cez roll len na MGC (12 obchodov v `on`, PnL 3 661 USD, z toho
  skok ~3 298 USD); na indexoch a 6E ju vynechá vlastné okno `skipRoll`. Iné stratégie majú obchody cez roll tiež.
  1 obchod môže niesť skoro celé PnL zo skoku: `mtkzonenet` MGC −13 197 USD (skok ~−13 198). `svp` MGC má 2 obchody,
  spolu −13 816 USD (skok ~−13 407). Back-adjust ani skip-roll to nemenia.
- Výhrady: profily ZAKLAD sú prevažne stratové (PF < 1), meria sa len rozdiel v okne. 14 dvojíc s fill v2 nemá
  obchody a `noanet` ES pokrýva len 1,5 roka. `svp`, `nyva` a `EntryOrderEngine` o zrušenom vstupe nevedia (známe
  obmedzenie v U52_NAVRH). Emulátor ruší len pri prázdnej pozícii; pri otvorenej pozícii emulátor čakajúci vstup
  nedrží, takže nie je čo zrušiť.

## Záver

Záver a rozhodnutie bodu 6 (predvolený režim `--roll-adjust`, vypnutie skip-roll) dopíše používateľ.
