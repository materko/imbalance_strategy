# 03 — Metodika pilotu ALT2 (vopred, 14. 12. 2026)

Táto metodika vychádza zo schválenia používateľa zo 14. 12. 2026 po pilote [alt1](02_PILOT_ALT1.md).

- Produkčné kritériá, prahy, register, trezory ani živé obchodovanie sa nemenia.
- Zamietnuté stratégie sa neprehodnocujú.
- Táto metodika je commitnutá **pred** behom. Pravidlo výberu (§ 6) sa po behu nemení.

## 1. Model a izolácia

**Model:**
- Všetky svety počíta **zjednotený model**: jedna pozícia naraz, náklad fill v2 0,0329 R a vstup o sviečku neskôr.
- V T2 pilotu alt1 sa s plným emulátorom zhodol na 100 % v každom kroku.
- Amplitúda výhody sa kalibruje pri tom istom náklade.

**Izolácia:**
- **Commit jadra:** pri štarte a konci behu sa zapíše `commit + hash necommitnutých zmien kódu` (tester/, tradebot/). Ak sa líšia, beh je neplatný.
- **Snapshot vstupného registra:** pri prvom spustení stage sa skopíruje `tester/register/vaults.json` do `tester/calibration_work/alt2/inputs/` a uloží sa jeho sha256.
  - Trezor sveta (k_eff, t_req) sa počíta len zo snapshotu (`CALIBRATION_VAULTS`).
  - Commity automatu do živého registra preto výpočty neovplyvnia. Zmena živého registra sa len zapíše.
  - Zmena kódu alebo snapshotu beh zneplatní.
- Seedy sú kalibračné 0–99. Potvrdzovacie seedy (≥ 1 000 000) sa v pilote nepoužijú.

## 2. Scenáre

Spolu 1 500 svetov na MNQ, ak nie je uvedené inak.

**A. Pôvodné nepodmienené nuly (40 svetov každá):**
- bez hrubej výhody pri 600, 1 000 a 2 000 obchodoch na L;
- ES a MGC (300 obchodov za rok);
- `rnull` (filter režimu bez výhody).
- Reportujú sa nepodmienene.

**B. Náročnejšie nuly (100 svetov každá).** Žiadna nemá skutočnú výhodu v B (pravda modelu ≤ 0 po nákladoch). Reportujú sa **podmienene po kroku 4**.

| # | zadanie | scenár |
|---|---|---|
| 1 | náhodné maximá po veľkom počte pokusov | bez výhody, 300 obchodov, 1 000 epoch kroku 4, málo korelované varianty (Jaccard suseda 0,3) |
| 2 | korelované parametrické varianty | to isté, ale pôvodný silný prekryv susedov |
| 3 | náhodné široké plató | hladké náhodné pole (4 vrcholy so znamienkom, σ 0,30) len v L; čistý PF optima na L 1,40; v B nič |
| 4 | dočasná výhoda vo vývoji | široký vrch, výhoda len v L (PF 1,40), v B nič |
| 4b | dočasná výhoda v časti vývoja | výhoda len v 1. polovici L (PF L spolu 1,40) |
| 5 | zdanlivá výhoda z autokorelácie | bez výhody; spoločný skrytý stav všetkých konfigurácií, prepnutie 0,3 % na udalosť, ±0,12 k pravdepodobnosti výhry |
| 6 | zhlukovanie volatility | bez výhody, rodina GARCH(1,1) s t(4) |
| 7 | náhodná režimová výhoda | výhoda v L v náhodnom pozorovanom režime, v B v inom (PF L 1,40) |
| 8 | nulová čistá výhoda po nákladoch | hrubá výhoda = náklad (čistý PF optima 1,00), 300 obchodov |

**C. Referenčné výhody (100 svetov každá), stabilný široký vrch:**
- PF 1,30 pri 1 000 obchodoch: dlhodobý výskumný cieľ;
- PF 1,50 pri 1 000 obchodoch: aktuálny referenčný cieľ kalibrácie.

**D. Režimy (40 svetov každý):**
- `runi`: univerzálna výhoda PF 1,50 / 1 000;
- `rtrue`: výhoda len pri pozorovanej vysokej volatilite.

**E. Dĺžka histórie (20 svetov každý):**
- stabilná výhoda PF 1,50 pri 300 obchodoch za rok na ES, 6E, MGC a BTC;
- produkčné delenie WF má na nich K = 17, 8, 2 a 3 okien.

Pozorovaný režim je tercil ATR dňa d − 1 voči 250 dňom pred ním. Dá sa teda určiť pred prvým obchodom dňa.

## 3. Varianty (24, párovo na tých istých svetoch)

Každý variant je kombinácia plató × WF × brána: 4 × 3 × 2.

| komponent | možnosti |
|---|---|
| plató (krok 5) | `prod`: produkčná brána na kandidátovi |
| | `none`: bez brány |
| | `best`: okolie najlepšej konfigurácie |
| | `cat`: produkčná brána, ale susedia menia len numerické parametre; kategorický filter režimu nie je sused. Pri scenároch bez filtra je `cat` = `prod`. |
| WF (krok 6) | `prod`: produkčné delenie |
| | `K4`, `K8`: pevne 4 alebo 8 rovnako dlhých OOS okien |
| | Pri všetkých troch je učenie posledných 18 alebo 24 mesiacov a rozpočet 300 / K epoch. |
| brána WF | `hard`: PF OOS, WFE, kladné okná a stabilita parametrov |
| | `diag`: bez stability; skoky parametrov sa zapisujú |

Produkcia = `prod · prod · hard`.

Kandidát pre kroky 6, 9 a 8 je vždy PLATEAU kandidát kroku 4. Krok 4, odolnosť (9) a trezor (8) sú produkčné.

## 4. Definície

- **Falošné schválenie:** 🟡 (prešli kroky 4, 5, 6, 9, 8) a skutočná čistá stredná hodnota kandidáta v B ≤ 0.
- **Podmienené FP:** falošné schválenia medzi náročnými nulami, ktoré prešli krokom 4. Uvádza sa spolu aj po druhoch nuly.
- **Nepodmienené FP:** 🟡 medzi pôvodnými nulami (skupina A).
- **Sila:** P(🟡) pri referenčnej výhode.
- **FN** = 1 − sila.
- **Intervaly:** Wilson 95 %. Pri výbere sa ukazuje aj horná hranica s Bonferroniho korekciou na 24 variantov (z = 3,08).
- **Pokrytie okien WF** (len počty, nie výsledky):
  - K;
  - OOS obchody na okno (medián a najmenšie okno);
  - najmenší počet obchodov jedného pozorovaného režimu v okne;
  - počet okien pod 30 obchodov;
  - dĺžka L a OOS časti.

## 5. Výstupy

**Pre každý variant:**
- FP nepodmienené a podmienené;
- sila a FN pri PF 1,30 aj 1,50, s 95 % CI;
- kumulatívny a podmienený úspech krokov;
- prvý neúspešný krok pri náročných nulách;
- prínos plató (svety, ktoré plató zastavilo navyše oproti `none`);
- režimy (`prod` proti `cat`);
- WF na trhoch s rôznou dĺžkou L;
- náklad výpočtu.

**Ďalej:**
- počet svetov potrebný na potvrdenie (§ 7).

## 6. Pravidlo výberu kandidáta (pevné)

**Variant je prípustný, ak:**
1. má 0 falošných schválení v nepodmienených nulách;
2. podmienené FP po kroku 4 spolu je ≤ 1 % (bodový odhad);
3. žiadny druh náročnej nuly nemá podmienené FP > 5 %.

**Poradie prípustných:**
1. sila pri PF 1,50 / 1 000;
2. potom sila pri PF 1,30 / 1 000;
3. potom názov.

**Kandidát na potvrdenie:** prvý v poradí. Ak sa sila prvých dvoch líši menej, ako je polovičná šírka CI, odporučí sa ten s menším počtom zmien oproti produkcii. Zdôvodnenie sa uvedie.

Pilot má 100 svetov na referenčnú výhodu. Poradie preto berie do úvahy, že sa porovnávalo 24 variantov a výber je optimisticky skreslený.

## 7. Potvrdenie (po pilote, len so schválením)

Potvrdzuje sa **jeden** vopred zvolený variant. Seedy budú nové a nezávislé (od 1 000 000), na výber sa nepoužili.

**Falošné schválenia:**
- Pri 0 falošných treba **≥ 368 svetov po kroku 4**, aby horná hranica 95 % CI (Clopper–Pearson) bola pod 1 %.
- Počet náročných núl sa preto stanoví z podielu, ktorý v pilote prešiel krokom 4.
- Pri 1 falošnom by to bolo ≈ 560 svetov.

**Sila:**
- 80 % s CI ±4 b. b. = 385 svetov na každú referenčnú výhodu.
- Pri ±5 b. b. = 246 svetov.

Presné počty dopočíta report pilotu (sekcia „Presnosť pre potvrdenie“) a predložia sa na schválenie pred spustením.
