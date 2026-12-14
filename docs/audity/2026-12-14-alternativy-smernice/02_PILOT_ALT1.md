# 02 — Pilot alternatív `alt1` (14. 12. 2026)

**Rozsah behu:**
- Metodika: [00_METODIKA.md](00_METODIKA.md), commitnutá pred behom v `aba35fa2d`.
- 792 svetov, 0 chýb, 6,1 h jadra pri 2 procesoch.
- Vyhodnotených je 90 variantov (plató × delenie WF × brána) na tých istých svetoch.
- Plný report je v [02_PILOT_ALT1_report.md](02_PILOT_ALT1_report.md).
- Produkčné kritériá, register ani trezory sa nezmenili.
- Počas behu pribudli do `tester/register` len commity automatu V2-16 (krok 1–6 hypotéz MYM). Kontrola izolácie preto hlási „POZOR“. Kalibrácia do registra nezapisuje, výsledky to neovplyvňuje.

Pilot má na každý scenár 20 svetov s výhodou a 40 bez nej. Intervaly sú preto široké a poradie variantov je len orientačné.

## Hlavné zistenia

### 1. Falošné schválenia: 0 vo všetkých 90 variantoch, ale test je slabý

- Žiadny svet bez výhody (280 svetov) neprešiel krokom 4.
- Najvyšší PF kandidáta bez výhody na L bol 1,23 (medián 1,03).
- Kroky 5–8 sa preto na čistej nule **vôbec neotestovali**. Výsledok „0 % FP“ meria len krok 4, nie zvyšok smernice.
- Pravidlo výberu (§ 9) teda nerozlišuje: spĺňa ho všetkých 90 variantov.
- Horná hranica 95 % CI je 1,4 %. Na preukázanie ≤ 1 % treba ≥ 370 svetov bez výhody **a** takých, ktoré sa dostanú za krok 4.

**Kde sa ochrana naozaj prejavila:** v blízkych nulách, teda pri výhode, ktorá v B zmizne alebo je nestabilná.

| scenár | čo zastavilo |
|---|---|
| `degrade` (výhoda v L, v B nie je) | trezor 0 % vo všetkých variantoch |
| `spike` | krok 4 |
| `narrow` | krok 4 a WF |

Tieto scenáre prešli bez falošného schválenia aj vo variantoch bez stability a bez plató.

### 2. Sila pri referenčnej výhode (PF 1,30, 1 000 obchodov) je ďaleko od 80 %

| variant | sila ref. | PF 1,50 / 1 000 | sila všetky s výhodou |
|---|---|---|---|
| produkcia `prod · prod · hard` | 15 % (5–36) | 55 % | 20 % (17–24) |
| najlepšie `none/prod · K8 · diag` | 20 % (8–42) | 80 % | 38 % (33–43) |

Kde sa referenčná výhoda stráca (produkcia, podmienene):

| krok | prejde |
|---|---|
| krok 4 | 80 % |
| WF | 38 % |
| trezor | 50 % |

- Ani jeden variant nedosiahol pri referenčnej výhode viac ako 20 %.
- **Cieľ ≥ 80 % pri PF 1,30 / 1 000 nie je pri súčasných prahoch kroku 4 a trezoru reálny.** Tie sa podľa zadania nemenia.
- 80–100 % sa dosahuje až pri PF 1,50 s ≥ 1 000 obchodmi alebo pri PF 1,30 s 2 000 obchodmi a viac (55 %).

### 3. R1 — delenie WF

**Hlavná príčina zamietnutí je kritérium stability parametrov, nie počet okien.**

Prechod WF na svetoch s výhodou, ktoré sa dostali za plató:

| kritérium | pri produkčnom delení prejde | čo spraví jeho vypustenie |
|---|---|---|
| kladné okná | 90 % | 50 → 50 % |
| PF OOS | 81 % | 50 → 50 % |
| WFE | 70 % | 50 → 53 % |
| stabilita | 56 % | 50 → 68 % |

**Viac okien so stabilitou prudko znižuje silu.** Skoky parametrov rastú s K.

| delenie (s tvrdou stabilitou) | sila spolu |
|---|---|
| K4 | 22 % |
| K6 | 14 % |
| K8 | 9 % |
| T50 | 4 % |
| T30 | 1 % |

Bez stability (`diag`) sú K4, K6, K8 aj T100 vyrovnané (35–38 %).

**Minimum obchodov na okno:**
- T30 a T50 sú najhoršie aj bez stability (28–32 %).
- Na referenčnej výhode dávajú 18 a 11 okien s 31 a 50 OOS obchodmi na okno a len 16 až 27 epoch na okno.
- Okná sú teda príliš malé na stabilné PF.

**Rozpočet:**
- Rozpočet 75 epoch na okno pomôže len s tvrdou stabilitou (K8: 9 → 15 %, T30: 1 → 6 %).
- Bez stability nemení nič (38 → 37 %).
- Stojí 1,4 až 2,6× viac času.

**Produkčné delenie má na rôznych trhoch rôzny počet okien.** Rovnaká výhoda PF 1,50 teda prechádza veľmi rôzne:

| trh | K | sila pri PF 1,50 |
|---|---|---|
| ES | 17 | 0 % |
| 6E | 8 | 20 % |
| MNQ | 4 | 55 % |
| BTC | 3 | 60 % |
| MGC | 2 | 45 % |

ES zabíja stabilita (PF OOS, WFE aj kladné okná prešli). Je to vedľajší účinok dĺžky L, nie vlastnosť stratégie. Pevné K4 dáva ES 50 % a 6E 45 %.

### 4. R2 — stabilita

| brána | FP | sila spolu | sila ref. |
|---|---|---|---|
| `hard` (produkcia) | 0 | 20 % | 15 % |
| `diag` (stabilita len evidovaná) | 0 | 36 % | 15 % |
| `perf` (stabilita výkonnosti) | 0 | 36 % | 15 % |

- `perf` je takmer totožný s `diag`. Kontrola PF ≥ 1 v oboch polovičkách okien takmer nič navyše nezastaví.
- Žiaden z blízkych núl (`degrade`, `spike`, `narrow`) nezastavila stabilita. `degrade` zastaví trezor.
- V pilote teda tvrdá stabilita neprispela k ochrane, len ubrala silu. Na čistej nule sa nedala overiť (pozri bod 1).

### 5. R3 — plató

- **Prínos k ochrane: 0.** Plató v žiadnom variante nezastavilo svet bez výhody, ktorý by inak prešiel do 🟡.
- Pri K8 zastavilo 2 svety s výhodou.
- Plató okolo BEST sa správa ako produkčné.
- **Výnimka: režimové stratégie.** Produkčné plató zamietlo 100 % kandidátov `rtrue`. Krok 5: 14 kandidátov z 20 malo filter 3, plató prešlo 0 %. Okolie kategorického filtra (iný režim) nie je „sused“, takže plató výhodu viazanú na režim vždy vyhodnotí ako úzky vrchol.

### 6. R4 — trezor

| scenár | podmienená sila trezoru (produkcia) | pri `K8 · diag` |
|---|---|---|
| referenčná výhoda | 50 % | 50 % |
| PF 1,50 / 1 000 | 92 % | 89 % |
| PF 1,50 / 600 | 50 % | 46 % |
| GARCH (volatilita mení veľkosť R) | 10 % | 25 % |
| `degrade` | 0 % (správne) | 0 % (správne) |

- Trezor je jediný krok, ktorý zastavil `degrade`, takže je hlavnou ochranou v blízkej nule.
- Pri heteroskedastickom trhu (GARCH) stráca silu. Skutočná čistá hodnota schválených tam bola len +0,11 R oproti +0,23 R pri stabilnej výhode.

### 7. R5 — režimové stratégie

| scenár | krok 4 | 🟡 produkcia | 🟡 `none · K8 · diag` |
|---|---|---|---|
| `runi` (univerzálna výhoda) | 100 % | 10 % | 35 % |
| `rtrue` (výhoda len pri pozorovanej vysokej volatilite) | 70 % (filter 3: 14 / 20) | 0 % | 10 % |
| `rnull` (bez výhody, filter dovoľuje vyberať obdobia) | 0 % | 0 % | 0 % |

- Výber ziskových období z náhody (`rnull`) neprešiel ani krokom 4. Smernica ho teda odlíši, ale už na prvom kroku, takže zvyšok sa neotestoval.
- Skutočnú režimovú výhodu smernica takmer nevie schváliť: produkcia 0 %, najlepší variant 10 %. Príčiny sú plató (bod 5) a WF (21 % podmienene). Pri WF má každé okno len tretinu obchodov v režime 3.

### 8. T2 — rýchly model proti plnému emulátoru

- **Zjednotený model sa zhoduje s emulátorom na 100 %** v každom kroku aj v 🟡. Platí to pre 3 scenáre × 8 svetov a všetky 4 sledované varianty.
- Má aj rovnaký počet obchodov (804 = 804, 521,5 ≈ 520).
- Pôvodný rýchly model sa zhodoval na 62–100 % na krok. Rozchádzal sa hlavne vo WF a trezore, oboma smermi.
- Rýchly model nadhodnocuje obchody o 17–25 %, lebo nemá pravidlo jednej pozície.
- **Záver:** rozdiely boli spôsobené tromi vecami, nie emulátorom:
  - súbežné pozície;
  - náklad 0,05 namiesto 0,0329 R;
  - chyba nosiča (opravená).
- Ďalšie behy sa majú počítať zjednoteným modelom.

### 9. Náklad výpočtu

| varianty | čas na svet |
|---|---|
| bežné delenia | 2,7–3,1 s |
| K8b75 | 4,1 s |
| T30b75 | 7,5 s |
| plný emulátor | 232 s, ~80× viac |

Zjednotený model stojí 13 s na celý svet, oproti 12 s pri pôvodnom.

## Čo z toho vyplýva pre potvrdenie

1. **Pred potvrdzovacími seedmi treba tvrdšiu nulu.** Súčasné nulové svety neprejdú krokom 4, takže FP kroku 5–8 sa nedá zmerať. Návrh `alt2`:
   - „blízke nuly“, ktoré krokom 4 prejdú:
     - výhoda len v L, v B nie je;
     - výhoda len v časti L;
     - širšia mriežka parametrov, teda viac pokusov;
   - ≥ 370 takých svetov, aby sa dalo dokázať ≤ 1 %;
   - 100 svetov na referenčnej výhode (CI ±10 b. b.).
2. **Kandidáti na potvrdenie (predbežne):**
   - stabilita ako diagnostika (`diag`);
   - delenie K4 alebo K8 (pevný počet okien nezávislý od dĺžky L trhu);
   - plató ponechať (produkčná brána), ale doriešiť jeho správanie pri kategorických filtroch.
   Poradie medzi K4 a K8 pilot nerozlíši: sila ref. 20 % pri oboch, CI 8–42.
3. **Cieľ ≥ 80 % sily pri PF 1,30 / 1 000** pri nezmenených prahoch kroku 4 a trezoru nie je dosiahnuteľný. Najvyššia nameraná sila je 20 %. Treba ho buď presunúť na väčšiu výhodu (PF 1,50 / ≥ 1 000, kde K8·diag dáva 80 %), alebo rozhodnúť o prahoch. To je rozhodnutie používateľa, nie experimentu.

Nič z toho nie je odporúčanie na produkčnú zmenu, kým to nepotvrdia nezávislé seedy.
