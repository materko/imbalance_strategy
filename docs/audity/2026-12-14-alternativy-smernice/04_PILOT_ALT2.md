# 04 — Pilot alternatív `alt2` (14. 12. 2026)

**Rozsah behu:**
- Metodika: [03_METODIKA_ALT2.md](03_METODIKA_ALT2.md), commitnutá pred behom v `122313051`.
- 1 500 svetov, 0 chýb, 76 min (2,5 h jadra) pri 2 procesoch, medián 5,5 s na svet.
- 24 variantov (plató × WF × brána) na tých istých svetoch.
- Plný report: [04_PILOT_ALT2_report.md](04_PILOT_ALT2_report.md).

**Izolácia:**
- Kód pred aj po behu: `122313051` + prázdny diff.
- Snapshot `vaults.json` (sha256 `d00f4888…`) sa nezmenil a ani hash živého registra sa počas behu nezmenil.
- Produkčné kritériá, register, trezory ani živé obchodovanie sa nemenili. Zamietnuté stratégie sa neprehodnocovali.

## Hlavné zistenia

### 1. Falošné schválenia: 0 vo všetkých 24 variantoch, tentoraz aj za krokom 4

| skupina | n | prešlo krokom 4 | falošné (každý variant) | 95 % CI |
|---|---|---|---|---|
| pôvodné nuly (nepodmienene) | 240 | — | 0 | 0–1,6 % |
| náročné nuly (podmienene po kroku 4) | 900 | 480 (53 %) | 0 | 0–0,8 % |

- Horná hranica s Bonferroniho korekciou na 24 variantov je 1,9 %.
- Náročné nuly sa za krok 4 dostali v dostatočnom počte. Zastavili ich kroky 5–8, preto sa tentoraz otestovali aj tieto kroky.
- Podiel po druhoch: dočasná výhoda 99 %, široké plató 92 %, 1. polovica L 75 %, režimová 62 %, náhodné maximá 54 %, nulová čistá výhoda 42 %, korelované varianty 33 %, autokorelácia 20 %, GARCH 3 %.
- GARCH sa za krok 4 takmer nedostane (3 z 100), takže jeho podmienené FP sa nedá zmerať (CI 0–56 %).

**Kto ich zastavil** (produkcia → `prod · K8 · diag`):

| nula | produkcia | bez tvrdej stability |
|---|---|---|
| široké plató len v L | WF 33, trezor 56 | trezor 86 |
| dočasná výhoda (celé L) | WF 75, trezor 23 | WF 29, trezor 69 |
| výhoda v 1. polovici L | WF 75 | WF 75 |
| náhodné maximá | plató 37, WF 15 | plató 37, WF 14, trezor 3 |
| korelované varianty, autokorelácia, nulová čistá výhoda | WF | WF, pár trezor |
| náhodná režimová výhoda | plató 60 | plató 60 (bez plató: WF 59) |

**Pozor:** keď je stabilita len diagnostická, ochranu pri výhode, ktorá v B zmizne, nesie **takmer výlučne trezor**. Zachytil všetkých 86 + 69 takých svetov, pri skutočnej výhode v B = 0 spoľahlivo. Pri čiastočnom poklese výhody to pilot nemeral.

### 2. Sila: cieľ 80 % pri ≤ 1 % FP nesplnil žiadny variant

| variant | PF 1,50 / 1 000 | PF 1,30 / 1 000 |
|---|---|---|
| produkcia `prod · prod · hard` | 27 % (19–36) | 1 % (0–5) |
| `prod · prod · diag` | 49 % (39–59) | 3 % (1–8) |
| `prod · K4 · diag` | 54 % (44–63) | 4 % (2–10) |
| `prod · K8 · diag` | **57 % (47–66)** | 4 % (2–10) |
| `prod · K8 · hard` | 9 % (5–16) | 0 % (0–4) |

Kde sa referenčná výhoda stráca (podmienene):

| výhoda | variant | WF | trezor |
|---|---|---|---|
| PF 1,50 | produkcia | 35 % | 77 % |
| PF 1,50 | K8 · diag | 79 % | 74 % |
| PF 1,30 | produkcia | 22 % | 6 % |
| PF 1,30 | K8 · diag | 45 % | 11 % |

- Pri PF 1,30 / 1 000 je hlavnou prekážkou **trezor**, nie WF.
- Cieľ 80 % sa preto pri nezmenených prahoch kroku 4 a trezoru nedá dosiahnuť žiadnou alternatívou WF ani plató.

### 3. WF: tvrdá stabilita je hlavná strata, počet okien je druhoradý

- Prechod na `diag` zdvojnásobí silu pri PF 1,50 vo všetkých delenia WF (27 → 49–57 %).
- Pri tvrdej stabilite viac okien škodí: K8 má 9 %.
- Na krátkych históriách:

| trh (PF 1,50, 300 obch./rok) | K prod | prod · hard | K4 · hard | prod · diag | K4 · diag | K8 · diag |
|---|---|---|---|---|---|---|
| ES (L 10,7 r.) | 17 | 0 % | 20 % | 90 % | 85 % | 95 % |
| 6E (L 5,7 r.) | 8 | 15 % | 35 % | 85 % | 85 % | 90 % |
| MGC (L 2,7 r.) | 2 | 40 % | 30 % | 45 % | 50 % | 45 % |
| BTC (L 3,1 r.) | 3 | 20 % | 20 % | 30 % | 40 % | 40 % |

- Bez tvrdej stability sa závislosť od dĺžky L takmer stráca. ES a 6E prestávajú byť znevýhodnené.
- **Pokrytie okien:** K8 na MGC má najmenšie okno s mediánom 28 OOS obchodov. To je pod hranicou 30 a nastáva v 1 okne. Pri ostatných trhoch a schémach sú všetky okná ≥ 40.
- **Minimum obchodov jedného režimu v okne** je skoro všade 0. Režim vysokej volatility sa sústreďuje do niekoľkých období, takže pri K ≥ 4 vždy niektoré okno nemá ani jeden obchod v jednom z režimov. Výnimkou sú dlhé L: ES K4 má 118 a K8 24.

### 4. Plató: prínos 0, ale ani neškodí

- Na náročných nulách plató v žiadnom variante nezastavilo svet, ktorý by bez neho prešiel do 🟡. Pri náhodných maximách a režimovej výhode ho síce zastavilo, no rovnaké svety by inak zastavil WF.
- Na referenčných výhodách nestratilo ani jeden svet.
- **Produkčná brána sa podľa zadania nemení.** Pilot len hovorí, že sa jej ochranná funkcia v týchto nulách nedá preukázať.

### 5. Režimy

| scenár | krok 4 | plató `prod` | plató `cat` | 🟡 produkcia | 🟡 `prod · K8 · diag` | 🟡 `cat · K8 · diag` |
|---|---|---|---|---|---|---|
| `runi` (univerzálna výhoda PF 1,50) | 100 % | 92 % | 100 % | 2 % | 28 % | 28 % |
| `rtrue` (výhoda len pri vysokej volatilite) | 62 % | 12 % | 100 % | 0 % | 0 % | 0 % |
| `rfake` (falošná režimová výhoda) | 62 % | 3 % | 100 % | 0 % | 0 % | 0 % |
| `rnull` | 10 % | 25 % | 100 % | 0 % | 0 % | 0 % |

- `cat` (kategorický filter nie je sused) prepustí krokom 5 všetkých kandidátov s filtrom. Falošné schválenie tým nevzniklo: `rfake` aj `rnull` zastaví WF.
- Skutočnú režimovú výhodu (`rtrue`) **nevie schváliť žiadny variant**: `cat` 5 %, ostatné 2 % cez WF a trezor 0 %. Príčinou je pokrytie (bod 3): okno WF často nemá obchody v režime 3. Plató tu nie je obmedzením.
- Samostatné plató pre režimové stratégie má zmysel, len ak sa súčasne vyrieši WF, napríklad delením okien podľa režimu. To je mimo rozsahu ALT2.

### 6. Náklad

- Všetky varianty majú rovnaký náklad: 3,0–3,3 s na svet a variant, medián 5,5 s na celý svet.
- Potvrdenie s ~1 900 svetmi trvá ~1,5 h pri 2 procesoch.

## Výber podľa § 6

- Pravidlo spĺňa všetkých 24 variantov: 0 FP nepodmienene aj podmienene.
- **Poradie podľa sily pri PF 1,50:**
  1. `best · K8 · diag`, `cat · K8 · diag`, `none · K8 · diag` a `prod · K8 · diag`, všetky 57 %;
  2. ďalej K4 · diag s 54 %.
- Prvé dva sa nelíšia. Podľa § 6 sa preto vyberá variant s najmenším počtom zmien oproti produkcii. Je ním **`prod · K8 · diag`**: produkčné plató sa zachováva a výsledky má totožné na všetkých scenároch.

**Kandidát na nezávislé potvrdenie: `prod · K8 · diag`.** Mení dve veci:
1. WF má pevne 8 OOS okien, nezávisle od dĺžky L;
2. stabilita parametrov sa len zapisuje a nie je podmienkou.

Kroky 4, 5, 9 a 8 a všetky ich prahy sú produkčné.

**Výhrady k výberu:**
- Výber je optimisticky skreslený, lebo sa vyberalo z 24 variantov.
  - Rozdiel K8 proti K4 (57 proti 54 %) aj proti produkčnému deleniu s `diag` (49 %) je v rámci CI.
  - Skutočný prínos nesie prechod na `diag`, nie K8.
- K8 má na krátkom L (MGC, 2,7 roka) okná okolo 28 obchodov. K4 · diag má rovnakú ochranu a silu v rámci CI pri dvojnásobných oknách. **Ak používateľ uprednostní pokrytie pred bodovým odhadom, náhradníkom je `prod · K4 · diag`.** Toto je odchýlka od pravidla a musí ju schváliť používateľ.
- Ani kandidát nesplní cieľ 80 % pri PF 1,30 / 1 000 (4 %), ani pri PF 1,50 (57 %).

## Návrh potvrdenia (čaká na schválenie)

- **Variant:** jeden (`prod · K8 · diag`). Produkcia sa ráta párovo zadarmo, iba ako porovnanie.
- **Seedy:** nové, od 1 000 000. V pilotoch sa nepoužili.

| skupina | svetov | dôvod |
|---|---|---|
| náročné nuly | 9 × 80 = 720 | ≈ 380 po kroku 4 pri 53 %; pri 0 falošných horná hranica < 1 % (treba 368) |
| referencia PF 1,50 / 1 000 | 385 | sila ±4 b. b. |
| referencia PF 1,30 / 1 000 | 385 | sila ±4 b. b. |
| pôvodné nuly | 6 × 40 = 240 | nepodmienené FP |
| trhy ES, 6E, MGC, BTC | 4 × 40 = 160 | závislosť od dĺžky L |
| **spolu** | **1 890** | ≈ 1,5 h pri 2 procesoch |

**Kritérium potvrdenia (vopred):**
- 0 falošných v nepodmienených nulách;
- horná hranica 95 % CI (Clopper–Pearson) podmieneného FP < 1 %;
- žiadny druh náročnej nuly > 5 %.

Silu potvrdenie len zmeria. Cieľ 80 % nesplní a to treba povedať vopred.

Nič z toho nie je produkčná zmena. O zmene smernice rozhoduje používateľ až po potvrdení.
