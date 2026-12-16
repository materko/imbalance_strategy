# Riziko testu §17: vynechané vstupy po stratégiách a trhoch L (16. 12. 2026)

*Podklad pre U5.2 úlohu 6 krok 3 v [U52_ZVYSOK_PLAN.md](../audity/2026-11-27-smernica-v2/U52_ZVYSOK_PLAN.md):
rozhodnutie používateľa o zmene §17. Otázka: koľko vstupov vynechá `EntrySizingEngine` pri riziku testu 1000 USD
na každej stratégii a každom trhu L?*

Možnosti rozhodnutia z plánu:
- (a) najmenej 1 kontrakt aj nad rizikom, prekročenie sa zapíše;
- (b) mikro kontrakt pre trh, kde je;
- (c) stratégiu bez stopu v rozumnej vzdialenosti označiť ako netestovateľnú podľa §17.

## Postup

- Riziko na obchod pri teste je `TEST_RISK_DOLLAR` = 1000 USD (§17, `tradebot/core/entry_sizing.py`).
  `EntrySizingEngine` vstup vynechá, keď 1 kontrakt × vzdialenosť stopu × hodnota bodu > 1000 USD.
- `skipped_risk` je počet signálov: prvý bar súvislého radu barov, na ktorých engine vstup vynechal.
  `skipped_risk_orders` je počet vynechaných orderov. Súhrn behu nesie oba kľúče len nad 0 (commit `c4fe6088c`).
  Chýbajúci kľúč je 0.
- Podiel vynechaných = skipped_risk / (skipped_risk + obchody). Podiel ráta 1 vynechaný signál ako 1 možný obchod.
- Profily `ZAKLAD_<trh>`: predvolené hodnoty kódu, prahy v bodoch prepočítané na trh, bez ladenia.
  - 22 stratégií má v ZAKLAD prepočítané cenové polia (`PRICE_FIELDS`). 4 stratégie `aos*` (`aosgapfill`, `aosgapgo`,
    `aosgapretest`, `aosovngap`) majú prepočítaný prah `m` v bodoch. 3 stratégie `aos*` majú v profile len `refData`.
  - TF grafu je `_timeframe` profilu. Profily `_1H` sa nemerali.
- Obdobie L každého trhu z `tester.register`: MNQ 20190505-20221001, MYM 20190602-20221001, ES 20150101-20250904,
  MGC 20230101-20250904, 6E 20160103-20211001, BTC 20190908-20221001.
- Emulátor MultiCharts na všetkých trhoch, aj na BTC (`BTC/USDT:USDT`), lebo behy Freqtrade počty nenesú.
  Fill v2, `--timeframe-detail 1m`, `--skip-roll auto`, `--roll-adjust` predvolený (on). Back-adjust platí len
  pri stratégiách s `roll_adjusted` (88 behov).
- Stratégie: jedna verzia každej stratégie. Stratégia s C# portom beží ako `…net`.
  - Nemerali sa kópie `…eod`, kópie trhov (`…mym`, `…eur`, `…btc`, `…mgc`, `…es` a ich `…net`) a Python predlohy
    C# portov.
  - Kópia `spravy` pre 6E (`spravyeur`, `spravyeurnet`) sa nemerala. `spravynet` beží len na MGC.
  - Kópia trhu je stratégia s `market`, ktorej kľúč začína kľúčom `logic_of` s vlastnými profilmi ZAKLAD.
  - `mtkorbnet` sa meral ako samostatná stratégia. Má logiku `orb15`, ale jeho meno nemá tvar kópie trhu.
  - Stratégie pre jeden trh bez všeobecnej verzie bežia len na svojom trhu: `ema821`, `nakedpoc`, `nyrange`, `orbgap`
    (MNQ), `nyvaesnet` (ES), `sdeurnet` (6E), `mtkorbnet` a `spravynet` (MGC).
- Spolu 119 stratégií (61 `aos*`) a 674 dvojíc, všetky cez hub (`cli run --remote --queue --plan-total 674`).
- Všetkých 674 behov je hotových. Hub 7 výpočtov prvého zadania ukončil chybou „agent v1 sa odmlčal“: `ibszones` ES,
  `m2` BTC, MGC, MNQ a MYM, `mag7` ES a MGC. Tieto výpočty sa zadali znova s tými istými nastaveniami a poznámkami
  (`--plan-total 7`).
- Kód: zadaný bol `fbbe0bd52`. Všetkých 674 behov má `repo_version` `55034d029` (agenti srvprimary 429, v1 143,
  srvnas 67, v2 35).
  - `55034d029` obsahuje `c4fe6088c` aj `fbbe0bd52` (`git merge-base --is-ancestor`).
  - Medzi `fbbe0bd52` a `55034d029` sa mení len `docs/` a `tester/calibration/` s testom. Behy emulátora tieto
    súbory nepoužívajú.
  - Hub uvádza pri behoch neprázdne `framework_dirty` agenta (zoznam je orezaný na 20 položiek). Presný stav kódu
    agenta sa preto nedá dokázať.
- Behy: [u52_u6_behy.txt](../audity/2026-11-27-smernica-v2/u52_u6_behy.txt). Súbor má 674 riadkov s id behu, TF,
  oknom, agentom, kódom, obchodmi, počtami, PF a PnL.
- Nie je to pokus hypotézy. Nič sa neladilo. Trezor B, rok A ani C sa nedotkli.

## Výsledok (fill v2)

### Po trhoch

Druhý stĺpec je vzdialenosť stopu, pri ktorej 1 kontrakt stratí 1000 USD. BTC má najmenší objem 0,001 BTC
a 1000 USD zodpovedá posunu ceny o 1 000 000 USD.

| trh | L, rokov | 1000 USD na stope pri 1 kontrakte | behov | skipped_risk > 0 | podiel ≥ 50 % | 0 obchodov | skipped_risk spolu | skipped_risk za rok |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| MNQ | 3,4 | 500 bodov (2 USD za bod) | 115 | 24 | 4 | 4 | 7 002 | 2 054 |
| MYM | 3,3 | 2000 bodov (0,5 USD za bod) | 111 | 4 | 4 | 1 | 6 926 | 2 079 |
| ES | 10,7 | 20 bodov (50 USD za bod) | 112 | 106 | 12 | 4 | 61 402 | 5 752 |
| MGC | 2,7 | 100 bodov (10 USD za bod) | 113 | 5 | 4 | 4 | 5 788 | 2 164 |
| 6E | 5,7 | 0,008 = 160 tickov (125 000 USD za bod) | 112 | 60 | 6 | 5 | 18 087 | 3 149 |
| BTC | 3,1 | 1 000 000 USD ceny (najmenej 0,001 BTC) | 111 | 0 | 0 | 1 | 0 | 0 |

Mikro kontrakty pre možnosť (b):
- ES → MES: ten istý cenový rad, 5 USD za bod. 1000 USD je 200 bodov.
- 6E → M6E: 12 500 USD za bod. 1000 USD je 0,08 = 1 600 tickov 6E.
- MNQ, MYM a MGC sú už mikro kontrakty. Menší kontrakt repozitár nemá.
- BTC má najmenší objem 0,001 BTC.
- `tradebot/core/instruments_databento.json` nemá nástroj `mes` ani `m6e`. Možnosť (b) preto potrebuje nové
  špecifikácie nástroja na tom istom cenovom rade.

- skipped_risk > 0 má 199 zo 674 dvojíc a 108 zo 119 stratégií aspoň na 1 trhu.
- Podiel ≥ 50 % má 30 dvojíc v 12 stratégiách. Podiel 10 % až 50 % má 39 dvojíc (35 ES), podiel pod 10 % 130 dvojíc.
- 0 obchodov má 19 dvojíc. 18 z nich má skipped_risk > 0. `aosovngap` BTC má 0 obchodov a skipped_risk 0.
- 474 dvojíc má skipped_risk 0 a obchody > 0. Tieto dvojice sú len v zozname behov.

### Stratégie z plánu (nocpon, tmr, sigma, noa) a wpr

`sigma`, `noa` a `wpr` bežia ako `sigmanet`, `noanet` a `wprnet`. `wpr` plán nemenuje. §18 bod 1 ju menuje spolu
so `sigma` a `noa`.

| stratégia | trh | obchody | skipped_risk | skipped_risk_orders | podiel vynechaných | PF | PnL USD | beh |
|---|---|---:|---:|---:|---:|---:|---:|---|
| nocpon | MNQ | **0** | 623 | 623 | 100,0 % | — | 0 | `20261216-135350-b3e273` |
| nocpon | MYM | **0** | 561 | 561 | 100,0 % | — | 0 | `20261216-135351-3e7abc` |
| nocpon | ES | **0** | 2262 | 2262 | 100,0 % | — | 0 | `20261216-135351-7104b9` |
| nocpon | MGC | **0** | 623 | 623 | 100,0 % | — | 0 | `20261216-135352-6c4e76` |
| nocpon | 6E | **0** | 665 | 665 | 100,0 % | — | 0 | `20261216-135352-a9b6c2` |
| nocpon | BTC | 370 | 0 | 0 | 0,0 % | 0,957 | −1 530 | `20261216-135352-6a9450` |
| tmr | MNQ | **0** | 88 | 88 | 100,0 % | — | 0 | `20261216-135557-e669e5` |
| tmr | MYM | 1 | 77 | 77 | 98,7 % | inf | 1 026 | `20261216-135557-fd2573` |
| tmr | ES | **0** | 242 | 242 | 100,0 % | — | 0 | `20261216-135557-20c916` |
| tmr | MGC | **0** | 66 | 66 | 100,0 % | — | 0 | `20261216-135557-7195f8` |
| tmr | 6E | **0** | 136 | 136 | 100,0 % | — | 0 | `20261216-135607-e53683` |
| tmr | BTC | 80 | 0 | 0 | 0,0 % | 0,959 | −640 | `20261216-133803-7cc8ef` |
| sigmanet | MNQ | **0** | 2626 | 28229 | 100,0 % | — | 0 | `20261216-135506-4573e9` |
| sigmanet | MYM | 9 | 2608 | 26437 | 99,7 % | 0,637 | −477 | `20261216-135506-dad044` |
| sigmanet | ES | **0** | 9044 | 87193 | 100,0 % | — | 0 | `20261216-135506-cdcf9c` |
| sigmanet | MGC | **0** | 2065 | 21669 | 100,0 % | — | 0 | `20261216-135506-1fdcd5` |
| sigmanet | 6E | **0** | 4834 | 45458 | 100,0 % | — | 0 | `20261216-135506-0c2199` |
| sigmanet | BTC | 1738 | 0 | 0 | 0,0 % | 0,779 | −23 881 | `20261216-135506-1f88ec` |
| noanet | MNQ | 794 | 0 | 0 | 0,0 % | 1,159 | 21 318 | `20261216-135144-040d5b` |
| noanet | MYM | 784 | 0 | 0 | 0,0 % | 0,823 | −24 021 | `20261216-135144-6dc480` |
| noanet | ES | 83 | 8487 | 8487 | 99,0 % | 0,635 | −6 675 | `20261216-135145-66d57b` |
| noanet | MGC | 590 | 0 | 0 | 0,0 % | 0,912 | −5 110 | `20261216-135149-30480f` |
| noanet | 6E | **0** | 4255 | 4255 | 100,0 % | — | 0 | `20261216-135350-fb5c4c` |
| noanet | BTC | 706 | 0 | 0 | 0,0 % | 0,824 | −56 229 | `20261216-135350-5f017b` |
| wprnet | MNQ | **0** | 3615 | 3615 | 100,0 % | — | 0 | `20261216-135659-6cebee` |
| wprnet | MYM | 15 | 3680 | 3680 | 99,6 % | 1,291 | 183 | `20261216-135659-cbb789` |
| wprnet | ES | **0** | 11916 | 11916 | 100,0 % | — | 0 | `20261216-135659-6013e6` |
| wprnet | MGC | **0** | 3016 | 3016 | 100,0 % | — | 0 | `20261216-135709-55a37b` |
| wprnet | 6E | **0** | 7478 | 7478 | 100,0 % | — | 0 | `20261216-135709-8be885` |
| wprnet | BTC | 2674 | 0 | 0 | 0,0 % | 0,852 | −12 286 | `20261216-135709-011140` |

### Vzdialenosť stopu vynechaných signálov (odhad)

Toto je odhad z kódu a z rozsahu cien L. Meranie vzdialenosť stopu vynechaného signálu nezapisuje.

- `nocpon`, `tmr`, `sigma` a `wpr` majú v ZAKLAD `stopPct` alebo `slPct` 0. Pri 0 dáva kód poistný stop 10 % od vstupu
  (`_FAR_STOP = 0.10` v `tradebot/strategies/{nocpon,tmr,sigma,wpr}/engine.py`, C# `FarStop = 0.10` v `SigmaEngine.cs`
  a `WprEngine.cs`).
- `noa` má `hardStopPct` 1.0 (`tradebot/strategies/noa/config.py`, C# `NoaConfig.cs`).
- Rozsah cien L je najnižšia a najvyššia vstupná cena `m2` na danom trhu. `m2` beží na grafe 1m a má na každom trhu
  21 794 až 63 650 obchodov.
- Strata 1 kontraktu na stope = cena × podiel stopu × hodnota bodu.

| trh | rozsah cien L | 10 % stop, USD | 1 % stop (`noa`), USD |
|---|---|---:|---:|
| ES | 1 806 – 6 521 | 9 030 – 32 605 | 903 – 3 261 |
| MES (cena ES) | 1 806 – 6 521 | 903 – 3 261 | 90 – 326 |
| MNQ | 6 660 – 16 750 | 1 332 – 3 350 | — |
| MYM | 18 102 – 36 819 | 905 – 1 841 | — |
| MGC | 1 814 – 3 639 | 1 814 – 3 639 | — |
| 6E | 1,0377 – 1,2575 | 12 971 – 15 718 | 1 297 – 1 572 |
| M6E (cena 6E) | 1,0377 – 1,2575 | 1 297 – 1 572 | 130 – 157 |

- 10 % stop je pod 1000 USD len na MYM pri cene pod 20 000 bodov a na MES pri cene ES pod 2 000 bodov.
  - MYM: cena pod 20 000 bodov je v L len v 03/2020. Všetky obchody `tmr` (1), `sigmanet` (9) a `wprnet` (15) na MYM
    sú z 03/2020.
  - MES: cena ES pod 2 000 bodov je v L len v rokoch 2015 a 2016.
- Dôsledok pre (b) pri `nocpon`, `tmr`, `sigma` a `wpr`: M6E stratégiám obchody nedá (1 297 – 1 572 USD). MES im dá
  obchody len v rokoch 2015 a 2016. Na MNQ, MYM a MGC menší kontrakt nie je.
- Dôsledok pre (b) pri `noa`: na MES (90 – 326 USD) a na M6E (130 – 157 USD) je 1 % stop vždy pod 1000 USD. (b) dá
  `noa` obchody na ES aj na 6E. Všetkých 83 obchodov `noanet` na ES je z rokov 2015 a 2016 pri cene ES pod 2 000 bodov.
- Pri ostatných dvojiciach ES (`aos*`, `gap`, `sweepengulf`, `mtkemasnet` a ďalšie) vzdialenosť stopu nie je zmeraná.
  Na to treba počítadlo `sl_distance` vynechaného plánu v súhrne emulátora.

### Po stratégiách: trhy s podielom ≥ 50 %

Tabuľka má 12 stratégií, ktoré majú podiel ≥ 50 % aspoň na 1 trhu. Ostatné stratégie:
- 96 stratégií má skipped_risk > 0 na 1 až 3 trhoch, všade s podielom pod 50 %.
- 11 stratégií má skipped_risk 0 na všetkých trhoch: `dailyopen`, `ema821`, `fpc`, `fvgpolarity`, `mtkorbnet`,
  `nakedpoc`, `nyrange`, `orbgap`, `scalp3ma`, `voltbreaknet`, `vwapdrift`.

| stratégia | trhov zmeraných | trhov s podielom ≥ 50 % | z toho 0 obchodov | trhov so skipped_risk > 0 | trhy s podielom ≥ 50 % |
|---|---:|---:|---:|---:|---|
| nocpon | 6 | 5 | 5 | 5 | 6E, ES, MGC, MNQ, MYM |
| sigmanet | 6 | 5 | 4 | 5 | 6E, ES, MGC, MNQ, MYM |
| tmr | 6 | 5 | 4 | 5 | 6E, ES, MGC, MNQ, MYM |
| wprnet | 6 | 5 | 4 | 5 | 6E, ES, MGC, MNQ, MYM |
| aostsmom | 6 | 2 | 0 | 3 | 6E, ES |
| noanet | 6 | 2 | 1 | 2 | 6E, ES |
| aossupertrend | 6 | 1 | 0 | 3 | ES |
| aoszscore | 6 | 1 | 0 | 3 | ES |
| gap | 6 | 1 | 0 | 3 | ES |
| sweepengulf | 6 | 1 | 0 | 3 | ES |
| aoskeltner | 6 | 1 | 0 | 2 | ES |
| mtkemasnet | 6 | 1 | 0 | 2 | ES |

### Všetky dvojice so skipped_risk > 0 alebo s 0 obchodmi

200 dvojíc, zoradené podľa podielu vynechaných. PnL je v USD. Pri BTC je to USDT, ktorú dokument počíta ako USD.
- **0** v stĺpci obchodov je dvojica bez obchodu. PF „—“ je beh bez obchodu.
- PF „inf“ je beh bez stratového obchodu. `run.json` vtedy zapisuje ako PF hrubý zisk. Dokument ukazuje „inf“.
- **1m** pri trhu je beh na grafe 1m (pozri Výhrady).

| stratégia | trh | obchody | skipped_risk | skipped_risk_orders | podiel vynechaných | PF | PnL USD |
|---|---|---:|---:|---:|---:|---:|---:|
| wprnet | ES | **0** | 11916 | 11916 | 100,0 % | — | 0 |
| sigmanet | ES | **0** | 9044 | 87193 | 100,0 % | — | 0 |
| wprnet | 6E | **0** | 7478 | 7478 | 100,0 % | — | 0 |
| sigmanet | 6E | **0** | 4834 | 45458 | 100,0 % | — | 0 |
| noanet | 6E | **0** | 4255 | 4255 | 100,0 % | — | 0 |
| wprnet | MNQ | **0** | 3615 | 3615 | 100,0 % | — | 0 |
| wprnet | MGC | **0** | 3016 | 3016 | 100,0 % | — | 0 |
| sigmanet | MNQ | **0** | 2626 | 28229 | 100,0 % | — | 0 |
| nocpon | ES | **0** | 2262 | 2262 | 100,0 % | — | 0 |
| sigmanet | MGC | **0** | 2065 | 21669 | 100,0 % | — | 0 |
| nocpon | 6E | **0** | 665 | 665 | 100,0 % | — | 0 |
| nocpon | MGC | **0** | 623 | 623 | 100,0 % | — | 0 |
| nocpon | MNQ | **0** | 623 | 623 | 100,0 % | — | 0 |
| nocpon | MYM | **0** | 561 | 561 | 100,0 % | — | 0 |
| tmr | ES | **0** | 242 | 242 | 100,0 % | — | 0 |
| tmr | 6E | **0** | 136 | 136 | 100,0 % | — | 0 |
| tmr | MNQ | **0** | 88 | 88 | 100,0 % | — | 0 |
| tmr | MGC | **0** | 66 | 66 | 100,0 % | — | 0 |
| sigmanet | MYM | 9 | 2608 | 26437 | 99,7 % | 0,637 | −477 |
| wprnet | MYM | 15 | 3680 | 3680 | 99,6 % | 1,291 | 183 |
| aostsmom | ES | 1 | 109 | 218 | 99,1 % | inf | 4 300 |
| noanet | ES | 83 | 8487 | 8487 | 99,0 % | 0,635 | −6 675 |
| tmr | MYM | 1 | 77 | 77 | 98,7 % | inf | 1 026 |
| aostsmom | 6E | 2 | 49 | 98 | 96,1 % | 0,000 | −5 500 |
| aossupertrend | ES | 379 | 962 | 963 | 71,7 % | 0,617 | −52 550 |
| gap | ES | 239 | 578 | 578 | 70,7 % | 0,587 | −8 775 |
| mtkemasnet | ES | 149 | 229 | 229 | 60,6 % | 0,870 | −8 873 |
| aoszscore | ES | 565 | 770 | 770 | 57,7 % | 0,908 | −19 575 |
| aoskeltner | ES | 850 | 1061 | 1062 | 55,5 % | 0,830 | −50 600 |
| sweepengulf | ES | 378 | 392 | 403 | 50,9 % | 0,797 | −45 512 |
| aosexhaust | ES | 283 | 217 | 225 | 43,4 % | 0,828 | −12 375 |
| vwaporbnet | ES | 1172 | 898 | 898 | 43,4 % | 0,783 | −86 888 |
| aosapt | ES | 695 | 529 | 595 | 43,2 % | 1,091 | 26 175 |
| aossar | ES | 1854 | 1408 | 1432 | 43,2 % | 0,727 | −260 438 |
| aosatrpull | ES | 648 | 328 | 348 | 33,6 % | 0,511 | −99 362 |
| aostsmom | MNQ | 2 | 1 | 2 | 33,3 % | inf | 7 737 |
| aosvolume | ES | 2683 | 1126 | 1362 | 29,6 % | 0,778 | −191 875 |
| fibo | ES | 2646 | 1079 | 1079 | 29,0 % | 0,771 | −306 500 |
| aossqueeze | ES | 442 | 172 | 172 | 28,0 % | 0,776 | −37 050 |
| aosovngap | ES | 8 | 3 | 3 | 27,3 % | 1,671 | 1 788 |
| aosatrexp | ES | 3856 | 1437 | 1693 | 27,1 % | 0,675 | −451 288 |
| aosdonchian | ES | 2040 | 740 | 801 | 26,6 % | 0,744 | −172 725 |
| sweepfvg | ES | 1404 | 507 | 3681 | 26,5 % | 0,813 | −160 550 |
| divergence | ES | 27 | 9 | 9 | 25,0 % | 0,559 | −9 771 |
| aosnvdalead | ES | 581 | 173 | 173 | 22,9 % | 0,505 | −205 375 |
| onbiasorbnet | ES | 843 | 249 | 249 | 22,8 % | 0,875 | −42 000 |
| structure | ES | 5052 | 1485 | 1486 | 22,7 % | 0,753 | −823 925 |
| aosrsirev | ES | 1108 | 322 | 322 | 22,5 % | 0,802 | −107 412 |
| aosadx | ES | 667 | 189 | 215 | 22,1 % | 0,613 | −84 950 |
| flashorb | ES | 1767 | 500 | 500 | 22,1 % | 0,980 | −23 725 |
| aosabsorb | ES | 1089 | 285 | 289 | 20,7 % | 0,749 | −105 312 |
| aoscvd | ES | 2900 | 733 | 878 | 20,2 % | 0,600 | −499 412 |
| aosfibo | ES | 2478 | 568 | 643 | 18,6 % | 0,553 | −517 850 |
| orb15net | ES | 2080 | 460 | 460 | 18,1 % | 0,838 | −170 450 |
| jss | ES | 392 | 86 | 24920 | 18,0 % | 0,609 | −118 712 |
| orbnet | ES | 2614 | 544 | 544 | 17,2 % | 0,813 | −236 150 |
| aoscorrdiv | ES | 461 | 89 | 89 | 16,2 % | 0,724 | −74 325 |
| aosroc | ES | 4204 | 802 | 844 | 16,0 % | 0,609 | −910 300 |
| tksnet | ES | 4544 | 860 | 860 | 15,9 % | 0,683 | −743 814 |
| aosinside | ES | 1096 | 203 | 203 | 15,6 % | 0,633 | −186 925 |
| aosstacked | ES | 948 | 175 | 216 | 15,6 % | 0,508 | −213 588 |
| aosfvgrev | ES | 3129 | 568 | 570 | 15,4 % | 0,589 | −643 725 |
| aosengulf | ES | 3491 | 535 | 543 | 13,3 % | 0,551 | −810 762 |
| nb | ES | 213 | 31 | 40 | 12,7 % | 0,660 | −59 138 |
| spravynet | MGC | 131 | 18 | 18 | 12,1 % | 1,418 | 20 416 |
| aostriple | ES | 487 | 64 | 64 | 11,6 % | 0,355 | −253 525 |
| aosdeltadiv | ES | 2966 | 373 | 381 | 11,2 % | 0,666 | −492 612 |
| aossupertrend | 6E | 498 | 60 | 60 | 10,8 % | 1,026 | 3 725 |
| gap | 6E | 236 | 27 | 27 | 10,3 % | 0,615 | −8 825 |
| aosrelstr | ES | 572 | 61 | 61 | 9,6 % | 0,575 | −215 850 |
| aosnr4 | ES | 3804 | 395 | 398 | 9,4 % | 0,556 | −955 238 |
| aosvolorb | ES | 786 | 81 | 81 | 9,3 % | 0,903 | −51 100 |
| aosnr7 | ES | 1481 | 151 | 151 | 9,3 % | 0,531 | −404 538 |
| ivb | ES | 1064 | 105 | 116 | 9,0 % | 0,712 | −115 112 |
| varev | ES | 494 | 48 | 48 | 8,9 % | 0,692 | −124 362 |
| aoszscore | 6E | 683 | 65 | 65 | 8,7 % | 0,842 | −41 038 |
| aosretest | ES | 1609 | 150 | 156 | 8,5 % | 0,608 | −443 475 |
| sweepengulf | 6E | 329 | 29 | 30 | 8,1 % | 0,885 | −21 978 |
| aosfvgpull | ES | 1832 | 150 | 150 | 7,6 % | 0,686 | −421 188 |
| aosvwapdev | ES | 7492 | 610 | 694 | 7,5 % | 0,536 | −1 788 150 |
| silverbullet | ES | 420 | 34 | 123 | 7,5 % | 0,829 | −45 988 |
| nyvaesnet | ES | 2539 | 203 | 203 | 7,4 % | 0,597 | −567 850 |
| aosapt | 6E | 565 | 45 | 45 | 7,4 % | 0,737 | −52 112 |
| aosrangesweep | ES | 3661 | 283 | 288 | 7,2 % | 0,717 | −797 475 |
| aosbbrev | ES | 5362 | 412 | 439 | 7,1 % | 0,651 | −1 352 400 |
| aosfirsthalf | ES | 2450 | 188 | 188 | 7,1 % | 0,512 | −449 400 |
| aosrestofday | ES | 2460 | 188 | 188 | 7,1 % | 0,564 | −388 550 |
| mag7 | ES | 1744 | 133 | 133 | 7,1 % | 0,664 | −395 613 |
| aosvolexh | ES | 40 | 3 | 3 | 7,0 % | 0,370 | −10 300 |
| svp | ES | 1620 | 119 | 1956 | 6,8 % | 0,673 | −341 712 |
| breakout | ES | 2565 | 181 | 181 | 6,6 % | 0,705 | −376 075 |
| crt | ES | 4706 | 323 | 325 | 6,4 % | 0,675 | −1 138 612 |
| aosexhaust | 6E | 168 | 11 | 11 | 6,1 % | 1,101 | 3 300 |
| aosdoubletop | ES | 758 | 48 | 48 | 6,0 % | 0,553 | −310 288 |
| aosrsidiv | ES | 591 | 33 | 33 | 5,3 % | 0,523 | −271 675 |
| aosmacddiv | ES | 500 | 27 | 27 | 5,1 % | 0,652 | −169 525 |
| aospairs | ES | 1031 | 48 | 48 | 4,4 % | 0,801 | −199 000 |
| gap | MNQ | 238 | 11 | 11 | 4,4 % | 0,939 | −1 233 |
| ibsfvg | ES | 2531 | 93 | 95 | 3,5 % | 0,662 | −452 475 |
| aosvwappull | ES | 16843 | 613 | 693 | 3,5 % | 0,377 | −7 295 300 |
| aossar | 6E | 1335 | 47 | 47 | 3,4 % | 0,737 | −150 494 |
| ibsentrynet | ES | 2954 | 102 | 104 | 3,3 % | 0,656 | −540 875 |
| aossupertrend | MNQ | 317 | 10 | 10 | 3,1 % | 1,015 | 1 390 |
| aossqueeze | 6E | 352 | 11 | 11 | 3,0 % | 0,629 | −44 225 |
| aoskeltner | 6E | 766 | 22 | 22 | 2,8 % | 0,831 | −38 562 |
| aosopenvol | ES | 2310 | 65 | 68 | 2,7 % | 0,430 | −548 750 |
| aosatrpull | 6E | 435 | 12 | 12 | 2,7 % | 0,701 | −34 838 |
| ibsnet | ES | 1047 | 28 | 28 | 2,6 % | 0,692 | −166 175 |
| vwapadxnet | ES **1m** | 1391 | 36 | 36 | 2,5 % | 0,230 | −550 338 |
| ibszones | ES | 1329 | 33 | 33 | 2,4 % | 0,689 | −214 988 |
| liquidity | ES | 4006 | 86 | 86 | 2,1 % | 0,563 | −1 303 825 |
| aosabsorb | 6E | 540 | 10 | 10 | 1,8 % | 0,671 | −63 925 |
| aosvolume | 6E | 1415 | 26 | 26 | 1,8 % | 0,714 | −113 206 |
| sweepfvg | 6E | 799 | 14 | 49 | 1,7 % | 0,859 | −73 816 |
| aosmomentum | ES | 28980 | 505 | 522 | 1,7 % | 0,267 | −10 241 012 |
| aosdonchian | 6E | 1296 | 22 | 22 | 1,7 % | 0,610 | −153 600 |
| sdeurnet | 6E | 962 | 16 | 16 | 1,6 % | 0,696 | −178 059 |
| aosgapgo | ES | 998 | 16 | 16 | 1,6 % | 0,669 | −172 325 |
| mtkemasnet | 6E | 194 | 3 | 3 | 1,5 % | 0,868 | −11 206 |
| aosgapfill | ES | 1102 | 17 | 17 | 1,5 % | 0,462 | −302 262 |
| aosovnrev | ES | 2689 | 40 | 40 | 1,5 % | 0,668 | −597 425 |
| aosorb | ES | 10466 | 149 | 154 | 1,4 % | 0,316 | −4 589 488 |
| jss | 6E | 211 | 3 | 573 | 1,4 % | 0,609 | −66 034 |
| aosema | ES | 10823 | 150 | 157 | 1,4 % | 0,542 | −4 344 262 |
| aosvwap | ES | 7247 | 96 | 103 | 1,3 % | 0,562 | −2 735 238 |
| aosovernight | ES | 2721 | 35 | 35 | 1,3 % | 0,198 | −2 477 962 |
| aosatrexp | 6E | 2600 | 33 | 35 | 1,3 % | 0,712 | −241 894 |
| aosroc | 6E | 2063 | 26 | 26 | 1,2 % | 0,648 | −328 731 |
| sdzone | ES | 5835 | 72 | 72 | 1,2 % | 0,548 | −2 262 438 |
| aosfibo | 6E | 1491 | 17 | 17 | 1,1 % | 0,714 | −174 256 |
| aosrsi | ES | 31764 | 361 | 496 | 1,1 % | 0,417 | −16 348 675 |
| demo_breakout | ES | 34353 | 388 | 564 | 1,1 % | 0,516 | −14 787 425 |
| aoszscore | MNQ | 355 | 4 | 4 | 1,1 % | 0,916 | −11 581 |
| aospowerhour | ES | 3971 | 44 | 44 | 1,1 % | 0,322 | −1 741 962 |
| asiasweep | ES | 1544 | 17 | 17 | 1,1 % | 0,521 | −662 088 |
| fibo | 6E | 1746 | 19 | 19 | 1,1 % | 0,845 | −134 622 |
| aosapt | MNQ | 378 | 4 | 4 | 1,0 % | 1,063 | 7 569 |
| range | ES | 8205 | 77 | 77 | 0,9 % | 0,462 | −3 675 725 |
| nqprec | ES **1m** | 880 | 8 | 8 | 0,9 % | 0,061 | −173 838 |
| aosasia | ES | 3083 | 28 | 28 | 0,9 % | 0,354 | −1 244 400 |
| percoco | ES **1m** | 1226 | 11 | 146 | 0,9 % | 0,632 | −444 362 |
| aoscvd | 6E | 2427 | 21 | 21 | 0,9 % | 0,676 | −332 300 |
| aoseuronight | ES | 2734 | 23 | 23 | 0,8 % | 0,395 | −919 012 |
| vwapop | ES | 2287 | 18 | 18 | 0,8 % | 0,539 | −931 225 |
| structure | 6E | 2340 | 18 | 18 | 0,8 % | 0,739 | −422 800 |
| aosrelstr | 6E | 923 | 7 | 7 | 0,8 % | 0,406 | −364 919 |
| aoscandle | ES | 45825 | 327 | 351 | 0,7 % | 0,245 | −30 915 175 |
| aosatrpull | MNQ | 299 | 2 | 2 | 0,7 % | 1,412 | 29 286 |
| vwaporbnet | 6E | 1250 | 8 | 8 | 0,6 % | 0,797 | −95 338 |
| mtkzonenet | ES | 17681 | 110 | 5121 | 0,6 % | 0,296 | −11 193 275 |
| aosfvgrev | 6E | 1866 | 11 | 11 | 0,6 % | 0,636 | −295 788 |
| aosgapretest | ES | 3394 | 19 | 19 | 0,6 % | 0,355 | −1 988 438 |
| aosdeltadiv | 6E | 1817 | 10 | 10 | 0,5 % | 0,741 | −205 350 |
| aosexhaust | MNQ | 188 | 1 | 1 | 0,5 % | 0,927 | −3 594 |
| sweepengulf | MNQ | 190 | 1 | 1 | 0,5 % | 0,924 | −8 631 |
| trendlines | ES | 4810 | 25 | 25 | 0,5 % | 0,277 | −3 895 750 |
| aosmacddiv | 6E | 424 | 2 | 2 | 0,5 % | 0,335 | −259 669 |
| aosengulf | 6E | 1914 | 9 | 9 | 0,5 % | 0,781 | −186 444 |
| aoslondon | ES | 2608 | 11 | 11 | 0,4 % | 0,342 | −1 277 562 |
| aosnyrev | ES | 3343 | 14 | 14 | 0,4 % | 0,345 | −1 557 300 |
| aosdoubletop | 6E | 479 | 2 | 2 | 0,4 % | 0,646 | −136 788 |
| aosfvgpull | 6E | 1013 | 4 | 4 | 0,4 % | 0,519 | −329 125 |
| aostriple | 6E | 290 | 1 | 1 | 0,3 % | 0,423 | −126 150 |
| aosrelstr | MNQ | 613 | 2 | 2 | 0,3 % | 1,137 | 45 754 |
| aosinside | 6E | 715 | 2 | 2 | 0,3 % | 0,526 | −149 381 |
| orbnet | 6E | 364 | 1 | 1 | 0,3 % | 0,892 | −17 000 |
| aosnr4 | 6E | 2374 | 6 | 6 | 0,3 % | 0,511 | −590 644 |
| aosabsorb | MNQ | 411 | 1 | 1 | 0,2 % | 0,851 | −23 191 |
| tksnet | 6E | 2526 | 6 | 6 | 0,2 % | 0,672 | −462 453 |
| aosrsidiv | 6E | 437 | 1 | 1 | 0,2 % | 0,548 | −184 406 |
| aosnr7 | 6E | 1329 | 3 | 3 | 0,2 % | 0,412 | −401 194 |
| aosvolume | MNQ | 902 | 2 | 2 | 0,2 % | 1,073 | 16 984 |
| aosstacked | 6E | 485 | 1 | 1 | 0,2 % | 0,627 | −74 394 |
| aospairs | 6E | 1076 | 2 | 2 | 0,2 % | 0,414 | −491 025 |
| aoscvd | MNQ | 1153 | 2 | 2 | 0,2 % | 0,907 | −41 906 |
| lliq | ES | 581 | 1 | 1 | 0,2 % | 0,376 | −280 662 |
| orb15net | 6E | 1338 | 2 | 2 | 0,1 % | 0,724 | −222 575 |
| aosrsirev | 6E | 735 | 1 | 1 | 0,1 % | 0,813 | −70 469 |
| aosvwapdev | 6E | 3723 | 5 | 9 | 0,1 % | 0,616 | −738 959 |
| aosatrexp | MNQ | 1576 | 2 | 2 | 0,1 % | 1,047 | 22 388 |
| aosvwappull | 6E | 8305 | 10 | 10 | 0,1 % | 0,559 | −2 191 175 |
| aosdonchian | MNQ | 890 | 1 | 1 | 0,1 % | 1,101 | 24 068 |
| aosfibo | MNQ | 896 | 1 | 1 | 0,1 % | 1,023 | 7 345 |
| trendlines | 6E | 2709 | 3 | 3 | 0,1 % | 0,326 | −1 867 362 |
| aosengulf | MNQ | 1060 | 1 | 1 | 0,1 % | 0,976 | −11 747 |
| aosdeltadiv | MNQ | 1075 | 1 | 1 | 0,1 % | 0,865 | −67 459 |
| aosrangesweep | 6E | 2151 | 2 | 2 | 0,1 % | 0,694 | −500 209 |
| aosfvgrev | MNQ | 1196 | 1 | 1 | 0,1 % | 0,946 | −28 086 |
| flashorb | 6E | 1239 | 1 | 1 | 0,1 % | 0,719 | −277 509 |
| tksnet | MNQ | 1448 | 1 | 1 | 0,1 % | 0,968 | −22 304 |
| aoseuronight | 6E | 1483 | 1 | 1 | 0,1 % | 0,546 | −518 438 |
| aosbbrev | 6E | 3319 | 2 | 2 | 0,1 % | 0,665 | −801 356 |
| aosroc | MNQ | 1695 | 1 | 1 | 0,1 % | 0,858 | −115 705 |
| crt | 6E | 2625 | 1 | 1 | 0,0 % | 0,691 | −613 662 |
| sdzone | 6E | 3123 | 1 | 1 | 0,0 % | 0,650 | −895 150 |
| aosmomentum | 6E | 17493 | 4 | 4 | 0,0 % | 0,344 | −5 118 975 |
| aosorb | 6E | 5773 | 1 | 1 | 0,0 % | 0,362 | −2 343 788 |
| m2 | ES **1m** | 63650 | 11 | 11 | 0,0 % | 0,260 | −64 827 962 |
| aoscandle | 6E | 26059 | 3 | 3 | 0,0 % | 0,329 | −13 842 338 |
| aosovngap | BTC | **0** | 0 | 0 | — | — | 0 |

## Zistenia

- **`nocpon`, `tmr`, `sigmanet` a `wprnet` majú 0 obchodov na 4 až 5 z 5 trhov futures. `noanet` má 0 obchodov len na 6E.**
  - `nocpon`: 0 obchodov na MNQ, MYM, ES, MGC a 6E (561 až 2 262 signálov). BTC má 370 obchodov a skipped_risk 0.
  - `tmr`: 0 obchodov na MNQ, ES, MGC a 6E. MYM má 1 obchod a 77 vynechaných signálov (98,7 %). BTC má 80 obchodov
    a skipped_risk 0.
  - `sigmanet`: 0 obchodov na MNQ, ES, MGC a 6E. MYM má 9 obchodov a 2 608 vynechaných signálov (99,7 %).
    skipped_risk_orders je 9× až 11× skipped_risk, lebo sigma posiela nový order každý bar.
  - `noanet`: 0 obchodov na 6E (4 255 signálov). ES má 83 obchodov a 8 487 vynechaných signálov (99,0 %). MNQ, MYM,
    MGC a BTC majú skipped_risk 0.
  - `wprnet` má ten istý obraz ako `sigmanet`: 0 obchodov na MNQ, ES, MGC a 6E, MYM 15 obchodov pri 99,6 %.
- **Mimo týchto 5 stratégií má podiel ≥ 50 % 7 stratégií.** Na ES: `aossupertrend` 71,7 %, `gap` 70,7 %,
  `mtkemasnet` 60,6 %, `aoszscore` 57,7 %, `aoskeltner` 55,5 % a `sweepengulf` 50,9 %. `aostsmom` má 99,1 % na ES
  (1 obchod) a 96,1 % na 6E (2 obchody).
- **ES má najviac vynechaných vstupov.** skipped_risk > 0 má 106 zo 112 dvojíc ES, podiel ≥ 50 % 12 dvojíc. ES dáva
  61 402 z 99 205 vynechaných signálov (62 %). L ES má 10,7 roka. Za rok je to 5 752 signálov, 38 % zo súčtu
  za rok všetkých trhov (15 198). Stop 1000 USD je na ES 20 bodov. `tradebot/core/instruments_databento.json`
  uvádza pri ES mikro kontrakt MES s tým istým cenovým radom a bodom 5 USD.
- **6E je druhý.** skipped_risk > 0 má 60 dvojíc, podiel ≥ 50 % 6 dvojíc (`nocpon`, `tmr`, `sigmanet`, `noanet`, `wprnet`
  a `aostsmom`). Stop 1000 USD je na 6E 160 tickov.
- **MNQ, MYM a MGC sú mikro kontrakty.** skipped_risk > 0 má na MNQ 24 dvojíc, na MGC 5 a na MYM 4. Podiel ≥ 50 % majú
  na týchto trhoch len `nocpon`, `tmr`, `sigmanet` a `wprnet`.
- **BTC nemá vynechaný vstup.** Najmenší objem je 0,001 BTC. Ten stratí 1000 USD až pri stope 1 000 000 USD.
- **skipped_risk_orders > skipped_risk** má 47 stratégií. Pri nich engine posiela viac orderov na 1 signál (na viacerých
  baroch alebo na 1 bare).
- **PF a PnL pri vysokom podiele.** Obchody, ktoré ostanú, sú signály so stopom do 1000 USD. PF a PnL takej dvojice sú
  z menšiny signálov, ktorú vyberá vzdialenosť stopu.
- `aosovngap` BTC má 0 obchodov a skipped_risk 0. Príčina nie je riziko testu. Meranie ju nehľadalo.
- Výhrady:
  - Profily ZAKLAD sú neladené a prevažne stratové (PF < 1).
  - Podiel ráta 1 signál ako 1 možný obchod. Pri stratégii s 1 pozíciou naraz by vynechaný signál mohol obchod
    nahradiť alebo prekryť.
  - 31 dvojíc beží na grafe 1m, lebo profil ZAKLAD má `_timeframe` 1m. Pravidlo repozitára hovorí, že stratégia
    nebeží na grafe 1m (limity `*MaxBars` sú v baroch). Čísla týchto dvojíc preto treba čítať oddelene:
    - `fpc`, `m2`, `nqprec`, `percoco` a `vwapadxnet` na všetkých 6 trhoch (30 dvojíc);
    - `nyrange` MNQ.
  - Z nich má skipped_risk > 0 len ES: `vwapadxnet` 36, `m2` 11, `percoco` 11 a `nqprec` 8 signálov, všetky pod 3 %.
    V tabuľke majú pri trhu značku **1m**.
  - Stav kódu agenta je dokázaný len cez `repo_version` (`framework_dirty` je neprázdny).
- **Vzťah k §18 ([SMERNICA_TESTOVANIA.md](../SMERNICA_TESTOVANIA.md), 9. 12. 2026).**
  - §18 bod 1: „Obchod, pri ktorom by aj 1 kontrakt stratil na stope viac než 1000 $ (§17 bod 1), sa pri teste
    **nespraví** — aj keď je stop len poistka portu a predloha ho nemá (sigma, wpr: `slPct` / `stopPct` 0 = 10 % od
    vstupu; noa: `hardStopPct` 1 %).“
  - §18 bod 1 ďalej: „Na futures s veľkou hodnotou bodu také stratégie s predvolenými parametrami neurobia ani jeden
    obchod (sigma a wpr na MNQ, MYM, MGC, ES; noa na ES). Výsledok takého testu je „0 obchodov“, nie chyba kódu.“
  - Meranie sa od tohto zoznamu líši:
    - `sigmanet` a `wprnet` majú obchody na MYM (9 a 15, všetky z 03/2020) a 0 obchodov aj na 6E.
    - `noanet` má obchody na ES (83, roky 2015 a 2016) a 0 obchodov na 6E.
    - `nocpon` a `tmr` majú 0 obchodov na 5 a 4 trhoch futures. §18 ich nemenuje.
  - §18 bod 1 je pravidlo používateľa: stratégia nad rizikom testu obchod nespraví. (a) aj (b) toto pravidlo menia.
  - §18 bod 2: „Keď treba takú stratégiu otestovať, nastaví sa inak — kód stratégie sa nemení. Parameter stopu, ktorý
    stratégia už má (`slPct`, `stopPct`, `hardStopPct`), sa zapíše do hlavičky hypotézy („Odchýlky od ZAKLADu“) alebo
    do `--set` behu tak, aby 1 kontrakt na stope stál najviac 1000 $.“ Spolu s výsledkom „0 obchodov“ z bodu 1 je
    to postup blízky (c).

## Záver

Záver a rozhodnutie kroku 3 (zmena §17: (a), (b) alebo (c)) doplní človek.
