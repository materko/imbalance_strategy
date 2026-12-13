# Výskumné úlohy 13. 12. 2026 (výskum udalostí, §19 smernice)

- Desať úloh schválil používateľ 13. 12. 2026. AI výskumník (relácia Claude Code) ich spustil cez `task run`.
- Všetky čísla sú z obdobia L trhu. Trezor B, rok A ani C výskum nečítal.
- Pravdou je udalosť `research` v `tester/register/rs-*.jsonl`. Reporty sú v `tester/research_runs/` (gitignored).
- Výsledok v ATR je čistý výsledok po nákladoch `fill_v2.json`, ak riadok nehovorí inak; ATR(14) je ATR baru TF úlohy.

## Prehľad

| úloha | hypotéza | experiment | stav | čo ukázal |
|---|---|---|---|---|
| `rt-intraday-momentum-idx` | `rs-imom-30m` | rx-11aa0a9cdfaa | NO_EDGE_DETECTED | meranie s chybou histórie (68 % udalostí ES vylúčených), pozri nižšie |
| | `rs-imom-30m-full` | rx-37a0717f24ba | NO_EDGE_DETECTED | ES pred nákladmi 0,000 ATR (p 0,51); MNQ +0,064 (p 0,025), po nákladoch +0,001 |
| | `rs-imom-30m-strong` | rx-d4ea588df840 | NO_EDGE_DETECTED | pri veľkom pohybe dňa výsledok horší, opak zdroja |
| `rt-fx-fix-6e` | `rs-fix-wmr-after` | rx-6893e4d98ee7 | NO_EDGE_DETECTED | 6E po fixingu WM/R pred nákladmi +0,015 až +0,038 ATR, bez významnosti |
| | `rs-fix-wmr-before` | rx-1e5e2b56f73a | NO_EDGE_DETECTED | 6E pred fixingom pred nákladmi +0,001 až +0,040 ATR, bez významnosti |
| `rt-overnight-idx` | `rs-overnight-long` | rx-e61f30e6eb40 | COST_SENSITIVE | noc pred nákladmi ES +0,146 (p 0,001), MNQ +0,203, MYM +0,223 ATR; po nákladoch bez významnosti |
| | `rs-intraday-long` | rx-84cb73886683 | NO_EDGE_DETECTED | hlavná seansa bez výhody; MYM pod nepodmieneným výnosom |
| `rt-turn-of-month-idx` | `rs-tom-long` | rx-55551f75f76d | INSUFFICIENT_SAMPLE | ES 4 dni na prelome mesiaca o 0,33 ATR pod náhodným 4-dňovým držaním |
| `rt-pre-fomc-idx` | `rs-prefomc-long` | rx-8e92110d951e | NO_EDGE_DETECTED | ES 24 h pred FOMC +0,39 ATR (p_adj 0,37), horná hranica CI 1,12 pod `min_effect` 2,0 |
| `rt-pre-holiday-idx` | `rs-preholiday-long` | rx-696c78fbd203 | NO_EDGE_DETECTED | ES deň pred sviatkom do 13:00 +0,19 ATR (p_adj 0,51), horná hranica CI 0,62 pod `min_effect` 1,0 |
| `rt-pre-ecb-6e` | `rs-preecb-long` | rx-563a7e34889d | NO_EDGE_DETECTED | 6E 24 h pred ECB +0,60 ATR (p 0,21), horná hranica CI 2,13 pod `min_effect` 3,0 |
| | `rs-preecb-short` | rx-9b08eb2fa722 | NO_EDGE_DETECTED | zrkadlo longu, −1,04 ATR (p 0,92) |
| `rt-pre-ecb-6e-r2` | `rs-preecb-long-r2` | rx-de7d3f5bc5b8 | INCONCLUSIVE | `roll: adjust`, všetkých 46 udalostí: +1,53 ATR (p 0,030, p_adj 0,16), CI 0,09 až 3,27 |
| | `rs-preecb-short-r2` | rx-bcc83026db4f | NO_EDGE_DETECTED | zrkadlo longu, −1,98 ATR (p_adj 1,00), horná hranica CI −0,50 |
| `rt-gap-fade-es` | `rs-gapfade-es` | rx-6fb2da841b4b | NO_EDGE_DETECTED | ES proti gapu nad 2 ATR do 16:00 pred nákladmi +0,01 ATR, po nákladoch −0,25 |
| `rt-monday-btc` | `rs-monday-btc` | rx-2f76f6376e27 | INVALID_DATA | kontrola ticku 0,1 odmietla ceny BTC na mriežke 0,01 pred 12. 5. 2022, pozri nižšie |
| | `rs-monday-btc-r2` | rx-0fd1691d710b | NO_EDGE_DETECTED | BTC pondelok +0,13 ATR (p 0,37), horná hranica CI 0,80 pod `min_effect` 1,0 |

## Závery

1. Žiadna úloha nedala RESEARCH_CANDIDATE. Do automatu smernice nejde žiadna hlavička.
2. Jediný efekt s významnosťou pred nákladmi je prémia noci na ES, MNQ a MYM.
   - Na ES je náklad (asi 0,18 ATR na 30m) väčší ako efekt.
   - Na MNQ a MYM ostane po nákladoch +0,10 až +0,14 ATR, ale L má len 3 roky a korekcia BHY v rodine dá p 0,6 až 0,9.
   - Prémiu noci na MNQ meral aj skorší prieskum ([VIDEA_MATFINOG.md](VIDEA_MATFINOG.md), 21. 10. 2026) na dátach
     vrátane roka A; nápad „noc po červenom dni“ z neho preto nie je nápad pred pohľadom na dáta.
3. Intradenné momentum (Gao a kol. 2018) a fixing 6E (Krohn a kol. 2024) sa v L nepotvrdili ani pred nákladmi.
4. Efekt prelomu mesiaca (McConnell, Xu 2008) sa v L 2015 až 2025 nepotvrdil.
5. Drift pred FOMC (Lucca, Moench 2015) sa v L 2015 až 2025 nepotvrdil, ako predpovedali Kurov, Wolfe, Gilbert (2021).
   - ES má 84 plánovaných zasadnutí; CI vylučuje drift veľkosti zdroja (asi 3 ATR na 30m).
   - To isté okno posunuté o 5 alebo 20 barov skôr dá +0,86 a +0,81 ATR; výsledok teda nie je viazaný na FOMC.
6. Efekt dňa pred sviatkom (Ariel 1990) sa v L 2015 až 2025 nepotvrdil.
   - ES má 97 udalostí; CI vylučuje efekt 0,21 % a viac (1,0 ATR na 1h), efekt zdroja 0,36 % je ďaleko mimo.
   - Okno posunuté o 1 až 20 dní dá na ES +0,18 až +0,66 ATR a na MNQ +0,3 až +1,2 ATR; výsledok nie je viazaný na sviatok.
7. Drift 6E pred rozhodnutím ECB sa v L 2016 až 2021 nepotvrdil, ako pri akciách Brusa, Savor, Wilson (2020).
   - Prvá úloha vylúčila 14 zo 46 udalostí, lebo deň rolovania 6E bol v okne ±1 deň od horizontu. Sú to zasadnutia
     v marci, júni, septembri a decembri (s projekciami ECB). Na 32 ostatných CI oboch smerov vylučuje drift 3,0 ATR.
   - Úloha `rt-pre-ecb-6e-r2` opakuje oba smery s `roll: adjust` na všetkých 46 udalostiach. Long dá +1,53 ATR
     (p 0,030); po korekcii na 4 hypotézy rodiny `pre-ecb-6e` je p_adj 0,16 a stav INCONCLUSIVE. CI 0,09 až 3,27
     (bez korekcie) nevylúči `min_effect` 3,0.
   - 14 vrátených udalostí má priemer +3,66 ATR, 32 ostatných +0,60 ATR. Hypotéza „len štvrťročné zasadnutia“
     by bola výber po výsledku na tom istom L, preto sa nenavrhuje.
8. Návrat ES po veľkom gape do 9:30 (pri akciách Branch, Ma 2012) sa v L 2015 až 2025 nepotvrdil.
   - Do 16:00 je výsledok pred nákladmi nula (k = 2: +0,01 ATR, 1 402 udalostí; k = 3: −0,09 ATR, 928 udalostí).
   - Do 10:30 ide cena ďalej v smere gapu (k = 3: pred nákladmi −0,22 ATR pre návrat). To je pozorovanie po výsledku;
     hypotéza z neho by bola výber po výsledku a do tejto úlohy nejde.
   - Pokračovanie v smere gapu do 10:30 by po nákladoch bolo záporné (k = 3: +0,22 − 0,25 ATR), preto sa nespustilo.
9. Efekt pondelka pri BTC (Caporale, Plastun 2019) sa v L 2019 až 2022 nepotvrdil.
   - 159 pondelkov; CI vylučuje efekt 1,0 ATR (asi 1 %) a viac. Okno posunuté na iné dni dá −0,26 až +0,36 ATR.

## Chyby a poučenia

1. **História premenných dňa (opravené, 4a813f63a):** história `prev_day_*`, `day_gap` a `prev_week_*` bola v 1m baroch,
   ale použila sa v baroch TF. Na 30m sa 2000 barov bralo ako 41 dní a vylúčenie rolovania zahodilo 68 % udalostí ES.
   Experiment `rs-imom-30m` ostáva v registri; `rs-imom-30m-full` ho opakuje so všetkými udalosťami.
2. **Kalendár sviatkov (opravené, commit „Oprav kalendár sviatkov USA…“ 13. 12. 2026):** `tester.calendar.us_holidays` mal 31. 12. za sviatok pri Novom roku
   v sobotu. NYSE vtedy obchoduje (Rule 7.2); chyba by platila aj 31. 12. 2027.
3. **`hour_matched` pri udalosti v pevnom čase dňa:** vzorka losuje tie isté hodiny ako hypotéza, preto výhodu ukázať
   nemôže. Úlohy `rt-overnight-idx` a `rt-turn-of-month-idx` ju vynechali vopred; kontrolu dali `random`,
   `circular_shift` a `unconditional`.
4. **`min_effect` pri dlhom horizonte:** 0,05 ATR pri 92 baroch 1h je mimo mierky jedného výsledku (rozptyl niekoľko ATR).
   Sila testu potom chce stovky tisíc udalostí a stav je takmer vždy INSUFFICIENT_SAMPLE. Úloha s dlhým horizontom
   má `min_effect` úmerný horizontu.
5. **Krátke L pre MNQ a MYM:** 3 roky dajú pri dennej udalosti asi 800 udalostí a pri mesačnej asi 40. Efekt pod
   0,1 ATR tam test nerozlíši od nuly.
6. **Odhad rozptylu pre silu testu:** rozptyl 46-barového výnosu ES 30m zo všetkých barov bol 5,7 ATR, v čase
   udalostí FOMC 3,0 ATR. Odhad zo všetkých barov silu testu podceňuje; úloha `rt-pre-fomc-idx` potrebovala 23 udalostí,
   plán rátal s 85.
7. **Dátumy FOMC 2015 až 2020** boli pri experimente `rs-prefomc-long` v `tester/research/fomc_2015_2020.json`, lebo
   `tester/calendar_us.json` vtedy začínal rokom 2021. Používateľ potom schválil rozšírenie kalendára na 2010 (aj pre okno
   správ fill v2); od toho dňa premenná `minutes_to_fomc` číta len `calendar_us.json` a súbor výskumu je odstránený.
   Dátumy 2015 až 2020 sú v oboch zhodné, takže výsledok experimentu platí ďalej.
8. **Tick BTC (opravené, commit „Ber v kontrole kvality výskumu ceny na 10× jemnejšej mriežke…“):** Binance mal pri
   BTCUSDT tick 0,01 do 12. 5. 2022, nástroj má len dnešný tick 0,1. Kontrola kvality preto robila z celého L BTC
   INVALID_DATA. Ceny na 10× jemnejšej mriežke sú teraz upozornenie; `rs-monday-btc-r2` meranie opakuje.
   Fill v2 počíta BTC stále s tickom 0,1 a tick podľa dátumu netreba: náklad a sklz BTC sú v % ceny, tick určuje len
   prechod TP a limitky o 1 tick. Rozdiel 0,09 $ je pri cene 7 000 až 60 000 $ asi 0,0002 až 0,001 % ceny, viac ako
   40× menej ako poplatok na stranu (0,05 %).

9. **Pravidlo ±1 deň pri rolovaní:** `roll_cross` vylúči udalosť, keď je deň rolovania do 1 dňa od horizontu, aj keď horizont
   prepnutím kontraktu (00:00 UTC dňa rolovania) neprejde. Roll 6E je v piatok, rozhodnutie ECB vo štvrtok, takže všetkých 14
   vylúčených udalostí `rt-pre-ecb-6e` bolo celých na jednom kontrakte. Pri `roll: adjust` (commit „Pridaj do hypotézy výskumu
   pole roll…“) sa také udalosti započítajú bez úpravy a pri `rs-preecb-long-r2` mal každý horizont delitel 1. Spresnenie
   predvoleného `exclude` by zmenilo staré výsledky, preto ostáva len pomenované.

## Rozpočet

| úloha | hypotézy | varianty | experimenty | stav úlohy |
|---|---|---|---|---|
| `rt-intraday-momentum-idx` | 3/4 | 12/48 | 3/6 | stojí (3 bez pokroku) |
| `rt-fx-fix-6e` | 2/4 | 2/24 | 2/6 | beží; hypotéza ECB sa nespustila (plán len po výsledku) |
| `rt-overnight-idx` | 2/4 | 6/24 | 2/6 | beží; nový filter by bol výber po výsledku |
| `rt-turn-of-month-idx` | 1/3 | 3/18 | 1/4 | beží |
| `rt-pre-fomc-idx` | 1/3 | 3/12 | 1/4 | beží |
| `rt-pre-holiday-idx` | 1/3 | 3/12 | 1/4 | beží |
| `rt-pre-ecb-6e` | 2/2 | 2/8 | 2/3 | hypotézy vyčerpané |
| `rt-pre-ecb-6e-r2` | 2/2 | 2/8 | 2/3 | hypotézy vyčerpané |
| `rt-gap-fade-es` | 1/2 | 2/8 | 1/3 | beží |
| `rt-monday-btc` | 2/2 | 2/4 | 2/3 | hypotézy vyčerpané |
