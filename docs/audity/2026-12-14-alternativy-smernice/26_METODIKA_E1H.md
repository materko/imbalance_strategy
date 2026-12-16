# 26 — Metodika E1H: t-štatistiky odolné voči závislosti a tvaru výsledkov (16. 12. 2026)

**Stav:**
- Registrovaná pred behom, schválená v bode 3 pokynu zo 16. 12. 2026.
- Spustí sa až po kontrole A → B → C a commite tohto dokumentu, kódu (`tester/calibration/e1h.py`, stage `e1h`
  v `cli.py`) a reportu (`27_e1h_report.py`).
- Verzia 2.1: kontrola A (B1–B6, V1–V12) je zapracovaná v § 10, kontrola B (B-1, B-2, V-1 až V-6) v § 11.
- Návrh je v [19_NAVRH_E1R_E1H.md](19_NAVRH_E1R_E1H.md), časť B.
- Produkčné t, prahy, trezor ani register sa nemenia. Výsledok je vývojový. Zmena smernice by vyžadovala nezávislé
  overenie na nových mechanizmoch generovania (seedy 10 000 000+ a zapečatené generátory sa nepoužívajú).

## 1. Otázka

Ktorá štatistika udrží nominálnu veľkosť testu pri:
- kladnej a zápornej autokorelácii;
- závislosti volatility (GARCH, volatilita dňa);
- šikmosti a ťažkých chvostoch;
- zhlukovaní obchodov, nepravidelnej frekvencii a viacerých obchodoch v jeden deň;
- rôznej veľkosti vzorky?

A koľko pritom stratí sily proti produkčnému t?

**Poradie hodnotenia (pokyn):**
1. Najprv skutočná veľkosť testu na nulách.
2. Potom sila pri nominálnom prahu.
3. Potom sila pri porovnateľnej empirickej chybovosti.

## 2. Generátor: vzorky trezoru bez sveta (ako E1)

**Spoločné:**
- trezor B trhu MNQ (20221001–20250904, 36 kalendárnych mesiacov 2022-10 až 2025-09, `vault.months_of`), náklad 0,0329 R z každého obchodu;
- populačný čistý PF presný. Pri PF 1,00 je stredná hodnota čistého R 0, čo je nulová hypotéza.
  - Výnimka je `garch`: PF 0,99977 z kalibrácie E1, stredná hodnota ≈ −1 · 10⁻⁴ R, pomer veľkosti tým klesne o
    ≈ 3 % (kontrola A, V1).
- Deň aj mesiac obchodu sa určujú podľa uzavretia (otvorenie + 1 h), ako `vault.t_stats`.

**Rodiny (13).** Mechanizmy pochádzajú len z vývoja:
- rodiny E1;
- syntetický svet `world.World`: obchodné dni Po–Pi, seansa 14:30–21:00 UTC, Poissonove počty obchodov dňa,
  log-AR(1) volatilita dňa φ 0,985 so šumom 0,08;
- E2-AC: dvojstavový Markov po dňoch s udalosťami p ± δ, veľkosť × volatilita^γ.

Novinkou sú len **kombinácie** a parametre (napríklad γ = 1 pri `dvol`). Nový typ generátora nie je. Zapečatené generátory
ostávajú nedotknuté.

| rodina | čo zachytáva | mechanizmus |
|---|---|---|
| `b15` | nezávislé, referencia | binárna RR 1,5, časy rovnomerne (E1) |
| `b033` | záporná šikmosť | binárna RR 1 : 3 (E1) |
| `b30` | kladná šikmosť | binárna RR 3 : 1 (E1) |
| `t3` | ťažké chvosty | t(3) orezané na [−3, +6] R (E1) |
| `garch` | závislosť volatility | GARCH(1,1) s t(4), obchody = 30 % krokov reťazca (E1) |
| `mk10`, `mk30` | kladná autokorelácia obchodov | skrytý stav po obchodoch, ρ₁ +0,1 a +0,3, φ 0,7 (E1) |
| `mkn10` | **záporná autokorelácia obchodov** | ten istý mechanizmus E1 s ρ₁ −0,1, φ −0,7 |
| `clus` | zhluky, nepravidelná frekvencia, viac obchodov v deň | obchodné dni sveta, obchody len v dňoch horného tercilu volatility sveta (ako `World.hi_vol` zo `world.py`: pravdivý horný tercil, tu cez dni trezoru; nie oneskorený pozorovateľný `regf`), v nich Poissonove počty podmienené súčtom n; nezávislé výsledky |
| `dayre` | spoločný stav dňa | Markov po dňoch s obchodmi δ 0,12, prepnutie 0,5 (bez pamäti), časy ako svet |
| `dmkp` | kladná závislosť dní | Markov po dňoch s obchodmi δ 0,17, prepnutie 0,05 (parametre `ac_mid` E2-AC; prepína sa po dňoch s obchodmi vzorky, nie po dňoch s udalosťami sveta, preto pri malom N silnejšie), časy ako svet |
| `dmkn` | striedanie dní | Markov po dňoch s obchodmi δ 0,28, prepnutie 0,95 (parametre `ac_neg`, prepínanie ako pri `dmkp`), časy ako svet |
| `dvol` | volatilita dňa bez závislosti znamienka | čisté R × volatilita dňa sveta (γ 1, priemer 1 cez trezor), časy ako svet |

- Pri `dmkn` znamienko autokorelácie **obchodov** závisí od N: obchody jedného dňa zdieľajú stav (kladne), susedné
  dni s obchodmi sa striedajú (záporne). Dymový test (koreň 4 900 000+): ρ̂₁ −0,24 pri N 150, −0,08 pri N 690,
  +0,17 pri N 3 000. Zápornú autokoreláciu obchodov pri každom N pokrýva `mkn10`.
- **Realistické a stresové rodiny (vopred, kontrola A, V2):**
  - realistická = pomer dlhodobého rozptylu n · E[x̄²] / E[s²] na nulách pri N 690 ≤ 1,5;
  - hranica je ukotvená v L: n_eff / n má p5 0,68, čo zodpovedá 1,47 ([15](15_L_DIAGNOSTIKA.md)).
  - Dymový test (koreň 4 900 000, len vlastnosť generátora) dal: mk30 2,7, dmkp 4,3, garch 1,8, mk10 1,6, ostatné
    0,76–1,07. Rozhoduje hodnota z behu.
- **Veľkosti vzorky** N: 150, 300, 690, 1 500, 3 000.

## 3. Porovnávané štatistiky (pravidlá vopred)

**Pravidlo šikmosti** platí pre všetky štatistiky rovnako (kontrola A, B2), ako `vault`:
- pri šikmosti vzorky < −1 sa t zníži o 0,3;
- pri n < 250 test neprejde vôbec.
- `prod_raw` (produkcia bez tohto pravidla) je len porovnanie s E1.

| štatistika | pravidlo (vopred pevné, bez výberu podľa výsledku) | referencia vrstvy 2 |
|---|---|---|
| obchodné t | x̄ / (s/√n) | t_{n−1} |
| mesačné t | všetky mesiace trezoru, prázdny = 0 (ako `vault.t_stats`) | t_{M−1} = t₃₅ |
| **produkcia** | min(obchodné, mesačné) pri ≥ 24 mesiacoch (vždy splnené) | max p-hodnôt |
| HAC Newey–West | Bartlett, šírka ⌊4(n/100)^{2/9}⌋ (`vault.newey_west_t`) | N(0, 1) |
| HAC Andrews | Bartlett, S = 1,1447 (α̂ n)^{1/3}, α̂ = 4ρ̂²/((1−ρ̂)²(1+ρ̂)²), ρ̂ orezané na ±0,97, S ≤ n/2. Bez korekcie stupňov voľnosti pri S < 1 (V12) | N(0, 1) |
| HAC denné súčty | súčet R za kalendárny deň (deň bez obchodu = 0), NW pravidlo na počte dní | N(0, 1) |
| t · √(n_eff/n) | produkčné n_eff (`alternatives.n_eff`) | N(0, 1) |
| **SB** | t s presným očakávaným rozptylom priemeru stacionárneho bootstrapu (Politis–Romano 1994, kruhové autokovariancie). Blok Politis–White (2004) s opravou Patton–Politis–White (2009): K_n = max(5, ⌈√log₁₀ n⌉), prah 2√(log₁₀ n / n), flat-top okno, D̂_SB = 2ĝ², b ∈ [1, min(3√n, n/3)] | N(0, 1) |
| **CBB** | t s rozptylom priemeru kruhového blokového bootstrapu, blok l = round(b_CB), D̂_CB = 4/3 ĝ² (to isté PW); pri n nedeliteľnom l približne (−3 až +5 %, kontrola B) | N(0, 1) |
| **EWC (fixed-b)** | equal-weighted cosine, ν = ⌊0,4 n^{2/3}⌋ (Lazarus, Lewis, Stock a Watson 2018): ν = 11 / 31 / 83 pri N 150 / 690 / 3 000 | t_ν |
| EWC denné súčty | to isté na denných súčtoch (ν = 41) | t_ν |
| min(Andrews, mes.), min(SB, mes.), min(EWC, mes.) | kombinácie vopred | max p-hodnôt |
| SB blok 5 a 20, HAC šírka 5 a 20 | **len citlivosť**, nie kandidát | N(0, 1) |
| percentilový-t SB (orientačne) | T = x̄/se_NW, T* z B = 499 replikácií SB s blokom PW; α 0,05 a 0,01; 8 rodín, N 690, 5 000 vzoriek. Pri α 0,01 je kvantil z 499 replikácií hrubý (V10) | — |

**Dve vrstvy hodnotenia** (kontrola A, B3):
- **vrstva 1:** štatistika proti normálnemu prahu, ako produkcia dnes;
- **vrstva 2:** p-hodnota z vlastného referenčného rozdelenia štatistiky.
  - Pri N 150 už nezávislé t₁₄₉ prekročí 3,768 1,44-krát častejšie, než hovorí normálne rozdelenie. Mesačné t s 35
    stupňami voľnosti 3,7-krát.
  - Vrstva 1 tak mieša malú vzorku so závislosťou, vrstva 2 ich oddelí.
- Kandidát môže vzísť z ktorejkoľvek vrstvy, vrstva sa uvedie. Kandidát z vrstvy 2 by v produkcii potreboval prah
  z referenčného rozdelenia.

**Prečo SB a CBB cez presný rozptyl:** p-hodnota percentilového bootstrapu sa pri t_req (8,2 · 10⁻⁵) nedá odhadnúť.
Očakávaný rozptyl priemeru je známy vzorec, takže t je deterministické a dá sa hodnotiť na miliónoch núl.

**Čo sa nezaraďuje (V7, B4):**
- **Wild bootstrap:** zachová heteroskedasticitu, nie sériovú závislosť.
- **Dependent wild bootstrap** (Shao 2010): asymptoticky je to HAC s jadrom, pokrýva ho HAC, SB a CBB.
- **Self-normalization** (Shao 2010): kritické hodnoty pri 10⁻⁴ nie sú tabelované a ten istý princíp fixed-b pokrýva
  EWC s presnou t_ν referenciou.
- **Subsampling:** pri N 150 a chvoste 10⁻⁴ je nepoužiteľný.
- **Odchýlky od návrhu 19:**
  - N mriežky 690 namiesto 775 a 3 000 namiesto 2 400, aby sa dalo porovnať s E1 a pokryť rozsah E3;
  - 2 · 10⁶ núl ako v E1-N;
  - CBB doplnené.

## 4. Rozsah (pevný)

| časť | bunky | vzoriek na bunku | spolu |
|---|---|---|---|
| nuly (PF 1,00) | 13 rodín × 5 N = 65 | **2 · 10⁶** | 1,3 · 10⁸ |
| sila (PF 1,22 a 1,42) | 13 × 2 × N {300, 690, 1 500, 3 000} = 104 | 20 000 | 2,08 · 10⁶ |
| percentilový-t SB | 8 rodín × N 690 | 5 000 (B 499) | 40 000 |

**Prečo 2 · 10⁶** (kontrola A, B1). Operačná charakteristika pravidla § 6 pri t_req, teda P(všetkých 65 buniek
v tolerancii) pri skutočnom pomere r:

| nul na bunku | očakávaných prekročení (r = 1) | r 0,8 | r 1,0 | r 1,1 | r 1,2 |
|---|---|---|---|---|---|
| 10⁶ (pôvodné pravidlo: horná ≤ 1,5) | 82 | 0,71 | ≈ 0 | ≈ 0 | ≈ 0 |
| **2 · 10⁶ (pravidlo § 6)** | 165 | 1,00 | **0,93** | 0,08 | ≈ 0 |

Pri 10⁻³ (2 000 očakávaných prekročení) je to 1,00 / 1,00 / 1,00 / 0,26.

- **Seedy:** `SeedSequence([3 700 000, časť, len(ix), *ix])` s ix = (rodina, N, …, kus); podrozsah E1H (3 700 000+),
  nezávisí od počtu procesov. Nekoliduje s E1 (3 200 000), E1R (3 600 000) ani E2 / E2-RT.
- **Dymové a technické testy:** len koreň 4 900 000 (rozsah 4 900 000 – 4 999 999). Pred registráciou sa ním meral
  čas, pamäť a overil report; výsledky sa nevyhodnocujú.
- **Čas a pamäť:**
  - ≈ 0,05–0,5 ms na vzorku, ≈ 7–14 h CPU (kontrola B nameral ≈ 7 h na nuly), pri 6 procesoch ≈ 1,5–3 h;
  - dávka ≤ 1 800 vzoriek a ≤ 2 · 10⁶ / max(n, 1 100) prvkov (B6), ≈ 0,7 GB na proces.
- **Vstupy:**
  - snapshot `vaults.json` (t_req) potvrdenia (`confirm_alt`), ten istý ako v E1 a E2;
  - kalibrácia rodín `families.json` z E1 (t3, garch).
  Obe sú kópie so sha256 overeným proti koncovej meta zdrojovej stage. Pri nezhode beh odmietne štart.

## 5. Metriky

- **Veľkosť:** podiel prekročení pri PF 1,00 v oboch vrstvách na hladinách 10⁻² (sekundárne), **10⁻³ a t_req**
  (primárne, nominálne 8,23 · 10⁻⁵).
  - Pomer = veľkosť / nominál.
  - CP intervaly simultánne cez **130 kontrol** na štatistiku a vrstvu (65 buniek × 2 primárne hladiny, 0,05/130, V8).
- **Sila pri nominálnom prahu t_req** pre PF 1,22 a 1,42 v oboch vrstvách:
  - párový rozdiel proti produkcii na tých istých vzorkách (Newcombe).
- **Sila pri porovnateľnej empirickej chybovosti (V3):**
  - prah mriežky (0,00 … 6,00 po 0,01 a 6,05 … 15,00 po 0,05; pri silnej závislosti prah presiahne 6), pri ktorom je empirická veľkosť v tej istej rodine a N ≤ 10⁻³, a zvlášť ≤ α_req;
  - **prah kalibrovaný na najhoršiu rodinu** daného N (α_req) a sila pri ňom. To je jediný z týchto prahov, ktorý by
    sa dal použiť v praxi bez znalosti rodiny.
- **Diagnostika generátora:**
  - priemer ρ̂₁;
  - medián bloku PW a šírky Andrews, ako priemer mediánov dávok (V11);
  - pomer dlhodobého rozptylu;
  - podiel vzoriek so šikmosťou < −1.

## 6. Rozhodovacie pravidlo (vopred)

**Stav bunky** (štatistika × vrstva × rodina × N × hladina):
- **10⁻² a 10⁻³:** v tolerancii, ak je pomer ≤ 1,25 bodovo a horná simultánna hranica ≤ 1,5.
- **t_req:** v tolerancii, ak je pomer ≤ 1,25 bodovo a test nie je preukázane liberálny.
- **Preukázane liberálny:** dolná simultánna hranica > 1,25.
- Inak nerozhodnuté.

**Kandidát na náhradu produkčného t** (v danej vrstve) musí:
1. byť na 10⁻³ **a** t_req v tolerancii vo **všetkých 13 rodinách a 5 N** (130 kontrol);
2. pri PF 1,42, N 690, rodine `b15` a prahu t_req stratiť proti produkcii **najviac 5 b. b.** sily (bodovo, v tej
   istej vrstve).

- **Sekundárne:** to isté len na realistických rodinách.
- Citlivostné varianty, `prod_raw` a produkcia sama kandidátmi nie sú.

**Výstupy:**
- **Žiadny kandidát:** uvedie sa hranica. To sú najlepšie štatistiky podľa počtu buniek v tolerancii a sila pri prahu
  kalibrovanom na najhoršiu rodinu.
- **Produkcia** dostane ten istý verdikt veľkosti, aj kde je preukázane liberálna a o koľko.
- **Viac kandidátov:** neurčuje sa víťaz. Výber by bol nové rozhodnutie s rizikom preučenia výberu metódy
  a vyžaduje nezávislé overenie.
- **Spúšťač doplnku E1R** ([29](29_METODIKA_E1R.md) § 9) vyhodnotí report automaticky:
  - platí len pre realistické rodiny, ktoré E1 nemá (`mkn10`, `clus`, `dayre`, `dmkn`, `dvol`); stresová `dmkp` ho nemá;
  - nastane, ak je produkcia vo vrstve 1 pri t_req pri N 150, 690 alebo 3 000 preukázane liberálna a dolná
    simultánna hranica jej pomeru je nad hornou simultánnou hranicou `mk30` pri tom istom N;
  - výsledkom nie je zastavenie E1R, ale návrh doplnkového behu E1R používateľovi (bez súhlasu sa nespustí).

## 7. Izolácia a reprodukovateľnosť

- Izolovaná stage `e1h`:
  - commitnutá metodika, kód aj report, čistý `tester/calibration`;
  - odtlačok kódu a vstupov v každom riadku, bez `--limit`;
  - pokračovanie len s tým istým odtlačkom.
- `python -m tester.calibration report --stage e1h` odkáže na vlastný report (V6).
- **Beh v samostatnom worktree** na commite registrácie, 6 procesov, hub sa nepoužije. Príkaz (z worktree):
  `TRADEBOT_CALIBRATION_WORK=/Users/martin/IBS/tester/calibration_work OMP_NUM_THREADS=1 nice /Users/martin/IBS/.venv/bin/python -m tester.calibration run --stage e1h --jobs 6`
- Výsledky:
  - `tester/calibration_work/e1h/`;
  - report `27_E1H_report.md` a `27_E1H_cells.json`, výklad `28_E1H.md`;
  - riadok v [EXPERIMENTY.md](EXPERIMENTY.md).

## 8. Obmedzenia (vopred)

- Rodinu hypotéz rieši E1R, degradáciu výhody E5, frekvenciu a počet obchodov stratégií E3.
- Prekrývajúce sa pozície sa nesimulujú, lebo trezor hodnotí jednu pozíciu naraz. Viac obchodov v deň pokrývajú
  `clus`, `dayre`, `dmkp`, `dmkn` a denné súčty.
- Zhlukovanie aktivity naprieč mesiacmi („rušné mesiace“) je len cez pomalú volatilitu sveta v `clus` (obchody len v dňoch horného tercilu) (V9).
- Vrstva 2 pri `b15` a malom N je konzervatívna, nie presne nominálna (kladná šikmosť; kontrola B: obchodné t pri N 150 pomer 0,62 pri 10⁻³).
- Pri E1 rodinách sú časy rovnomerne cez všetky kalendárne dni, aj víkendy. Pri denných rodinách sú víkendy
  štrukturálne nulové dni denných súčtov, rovnako 1–2 sviatočné dni bez obchodu (V4).

## 9. Čo E1H nerieši

Produkčné kritériá. Ani kandidát neznamená zmenu smernice.

## 10. Kontrola A (verzia 1 → 2)

| nález | oprava |
|---|---|
| B1 10⁶ núl nestačí pri t_req | 2 · 10⁶, pravidlo pri t_req „bod ≤ 1,25 a nie preukázane liberálny“, OC v § 4 |
| B2 chýba pravidlo šikmosti | pravidlo pre všetky štatistiky, `prod_raw` na porovnanie |
| B3 normálny prah mieša malé n a závislosť | vrstva 2 s vlastnou referenciou |
| B4 chýba fixed-b | EWC na obchodoch a denných súčtoch (t_ν), CBB; zdôvodnenie vynechaných |
| B5 nové mechanizmy | denné rodiny len z mechanizmov sveta a E2-AC (Markov po dňoch s obchodmi, log-AR(1) sveta, Poisson) |
| B6 pamäť | dávka ≤ 1 800 a ≤ 2·10⁶ / max(n, 1 100) |
| V1–V12 | text § 2–8, simultánne 0,05/130, deň podľa uzavretia, sila pri α_req a najhoršej rodine, report stage |

## 11. Kontrola B (verzia 2 → 2.1)

| nález | oprava |
|---|---|
| B-1 `clus` viazal intenzitu na volatilitu (vo svete nie je) | obchody len v dňoch horného tercilu volatility, existujúci filter sveta `hi_vol` / `regf` |
| B-2 mriežka 0–6 nestačí na prah najhoršej rodiny (`dmkp` ≈ 12) | mriežka rozšírená po 15 (seedy sa nemenia) |
| V-1 spúšťač E1R | v [29](29_METODIKA_E1R.md) § 9 a v reporte len realistické rodiny mimo E1, dolná hranica nad hornou mk30, výsledok = návrh doplnku (§ 6) |
| V-2 až V-5 | označenie `ac_mid`/`ac_neg`, konzervatívnosť vrstvy 2, CBB približné, čas |
| zmeny B priamo | 36 mesiacov (t₃₅), oprava OC 10⁶ pri r 0,8, znamienko autokorelácie `dmkn` závisí od N, SIZES 2·10⁶ v cli, izolovaný import fáz, číslovanie a spúšťač v reporte |

