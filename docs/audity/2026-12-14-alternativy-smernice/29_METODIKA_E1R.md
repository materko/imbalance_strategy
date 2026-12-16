# 29 — Metodika E1R: viacnásobné testovanie celej rodiny hypotéz trezoru (16. 12. 2026)

**Stav:**
- Registrovaná pred behom, schválená v bode 4 pokynu zo 16. 12. 2026.
- Verzia 2.2 po kontrolách A, B a C: prehľad opráv je v § 12–14.
- Spustí sa až po:
  - kontrole A → B → C;
  - commite tohto dokumentu, kódu (`tester/calibration/e1r.py`, stage `e1r` v `cli.py`) a reportu (`30_e1r_report.py`);
  - **dobehnutí E1H** (hotové 16. 12., `536bdc41f`, spúšťač doplnku nenastal).
- Metodika sa commituje pred vyhodnotením E1H. Väzba na E1H je vopred určená v § 9.
- Návrh je v [19_NAVRH_E1R_E1H.md](19_NAVRH_E1R_E1H.md), časť A.
- Produkčná korekcia, prahy, trezor ani register sa nemenia. Výsledky sú vývojové.

## 1. Otázky (bod 4 pokynu)

1. Skutočné FWER a FDR produkčného postupu pri rôznom podiele π₁ skutočne výhodných hypotéz.
2. Platnosť k_eff namiesto celkového k.
3. Závislosti medzi podobnými stratégiami (korelácia mesačného PnL kľúčov na L) a medzi TF jednej stratégie (varianty
   kľúča s ρ_TF).
4. Postupné otváranie trezorov a opakované testovanie podobných konfigurácií (varianty `-htf`, `-k17`, `-p16`, `-r2`).
5. Rast registra hypotéz v čase: neskoré kľúče mimo k0 a rast na 1 000 hypotéz na trezor.
6. Dopad duplicitných stratégií.
7. Produkčná BY korekcia proti alternatívam.
8. **Oddelene:**
   - **jednorazové testovanie celej rodiny** (kľúče k0 naraz);
   - **postupné testovanie v čase** (hypotézy registra v poradí príchodu, rozhodnutie pri otvorení platí).

## 2. Čo sa meria a čo nie

- E1R meria **t-kritérium trezoru a korekciu na viacnásobné testovanie**, nie celé schválenie (V2).
- Nemodeluje sa:
  - +0,3 pri šikmosti < −1;
  - +0,5 pri výnimke pod 50 obchodov;
  - 250 obchodov pri šikmosti;
  - podmienky PF, počtu obchodov a rokov v trezore.
- Pri FWER je to konzervatívne (skutočná smernica schváli menej), pri sile liberálne.
- Pri π₁ = 0 je FWER = FDR. Informáciu nesú len otázky m < k, závislosti a marginálov (V15).

## 3. Model rodiny (vstupy len na čítanie, snapshot so sha)

- **Rodina trezoru** = kľúče k0 trezoru B jedného trhu s mesačnými radmi na L, z commitu
  (`tester/register/k_eff/<TRH>.json`):
  - MNQ 161 kľúčov (+3 jednotky bez kľúča), 6E 153 (+1), BTC 155 (+2), MGC 157 (+2), MYM 155 (+1);
  - ES má 3 kľúče, rodina sa na ňom skúmať nedá.
- **k_eff a pozretia** sú z commitnutého `vaults.json` (`k_eff.B`, `peeks` so zónou B): MNQ 61 / 3, 6E 68 / 0,
  MGC 50 / 1, MYM 46 / 0.
  - Pri BTC zapísané k_eff ešte nie je; produkčným `smernica.rules.k_eff` vychádza 91 / 1.
- **Závislosť latentných z** = korelácia mesačného PnL kľúčov na L. Kľúč s menej ako 6 mesiacmi s obchodom nekoreluje,
  ako v k_eff. Matica sa upraví na PSD.
- **Hypotézy postupného režimu (B3, V1):**
  - z registra, kľúč sa berie z poľa `key` udalostí, nie z mena súboru;
  - legacy kľúč k0 bez hypotézy na trhu = 1 hypotéza od začiatku;
  - kľúč k0 s hypotézami = jeho hypotézy (H = 1–4);
  - neskorý kľúč (mimo k0, väčšinou AOS: MNQ 63, ostatné 61) = jeho hypotézy;
  - spolu MNQ 360, 6E 265, BTC 262, MGC 268, MYM 260 hypotéz;
  - variant kľúča má z = ρ_TF · z_kľúča + √(1 − ρ_TF²) ε, primárne ρ_TF = 0,8;
  - neskorý kľúč nemá rad na L, preto je nezávislý od ostatných (optimistické, § 11);
  - **rast na 1 000:** ďalšie neskoré kľúče s počtom hypotéz z rozdelenia registra, na koniec poradia.
- **Marginály (B2):**
  - **`exact` (primárne):** nula má t = z, teda p rovnomerné. Je to čistá otázka multiplicity a závislosti.
  - **`b15`, `garch` (E1, nezávislé výsledky)** a **`mk10`, `mk30` (E1, sériová závislosť).** Ukazujú, čo s rodinou
    urobí konzervatívne alebo liberálne t. Nulové sú z krivky prekročení E1-N (2 · 10⁶, N 150 / 690 / 3 000),
    výhodné z kvantilov hlavnej mriežky E1 (1 000 vzoriek, PF 1,10 / 1,22 / 1,30 / 1,42 / 1,50).
  - Výhodné hypotézy pri `exact` majú kvantily `b15`.
  - Pole t v E1 je min(obchodné, mesačné), bez pravidla šikmosti.
- **N kľúča** = obchody za rok na L z diagnostiky L × dĺžka trezoru B daného trhu (MNQ 2,92 r., 6E 3,92 r., V4),
  najbližší bod mriežky E1.
  - Kľúč bez diagnostiky (≈ 80 %) a neskoré kľúče dostanú medián trhu.
  - Pri `exact` sa N pri nule nepoužije.
- **Výhodné:** round(π₁ · počet kľúčov) náhodných kľúčov v každej rodine, PF rovnomerne z {1,10 … 1,50}. Varianty
  zdieľajú pravdu kľúča.

## 4. Postupy

**Jednorazovo** (všetkých k kľúčov otvorí trezor, α = 0,025 jednostranne):

| postup | pravidlo |
|---|---|
| **`prod`** | produkcia (`register.k_eff_of` + `bhy_t_req`): m = k_eff + **všetky otvorenia (k kľúčov)** + pozretia; BHY step-up |
| `keff_only` | BHY s m = k_eff (bez otvorení): **otázka platnosti k_eff** |
| `by_k` | BHY s m = k |
| `bonf_k`, `holm_k`, `bh_k`, `storey_k` (λ 0,5) | menovateľ k |
| `bonf_keff`, `holm_keff`, `bh_keff` | menovateľ k_eff < k, **len diagnostika** |

**Postupne** (rozhodnutie pri otvorení platí; každá hypotéza otvorí trezor s pravdepodobnosťou q, primárne 0,30; podľa E2
je P(prejde krokmi 4–9) 0,28–0,36 a od výhody takmer nezávisí):

| postup | pravidlo |
|---|---|
| **`prod_seq`** | produkcia: m = k_eff (commitnuté, zamrznuté) + otvorenia **vrátane aktuálneho** + pozretia; iné = p doterajších otvorených; `bhy_t_req` |
| `prod_seq_once` | m = k_eff + pozretia (otvorenie sa nepripočíta) |
| `keff_prefix` | m = k_eff kľúčov k0, ktoré doteraz prišli, + neskoré kľúče ako vlastné zhluky + otvorenia |
| `keff_prefix_once` | to isté bez otvorení |
| `lord` | LORD++ (Javanmard–Montanari 2018), W₀ = α/2 |
| `saffron` | SAFFRON (Ramdas a kol. 2018, alg. 1), λ 0,5, W₀ = α/2 |
| `spend` | α-spending α γ_j |

γ_j = 0,0772 log(max(j, 2)) / (j e^{√log j}), súčet ≤ 1. Online postupy indexujú len otvorené hypotézy.

`bhy_t_req` je implementované vektorovo. Pred registráciou sa porovnalo s `smernica.rules.bhy_t_req` na 3 000
náhodných prípadoch (m 1–120, 0–60 iných) s výsledkom 0 nezhôd.

## 5. Scenáre (vopred)

**Jednorazovo:**

| závislosť | čo | marginály |
|---|---|---|
| `none` | nezávislé kľúče | všetkých 5 |
| `half` | mimodiagonála × 0,5 | všetkých 5 |
| **`real`** | korelácia z celého L | všetkých 5 |
| `strong` | mimodiagonála × 1,5 (orezané ±0,99, PSD) | všetkých 5 |
| **`split`** | korelácia z **druhej polovice** mesiacov L, k_eff ostáva z celého L (V6: k_eff je odhad, nie pravda) | všetkých 5 |
| `tcop` | `real` cez t-kopulu ν 4 | exact, b15, mk10 |
| `dup` | **stres:** `real` + 19 % kľúčov ešte raz (ρ = 1, tá istá pravda, k sa zväčší, k_eff nie). Rady už kópie obsahujú, preto je to len horná citlivosť (V10) | exact, b15, mk10 |

**Postupne:**
- **primárne:** závislosť `real`, ρ_TF 0,8, q 0,3, poradie registra; marginály exact, b15, mk10; rast „teraz“
  (hypotézy registra) a „1 000“.
- **citlivosť** (π₁ 0 a 0,10, exact, rast „teraz“): ρ_TF 0,5 a 0,95; q 0,05 a 1,0; náhodné poradie.
  - Pri náhodnom poradí sa k_eff prefixu odhaduje úmerne počtu kľúčov k0.

**Globálne cez trhy (V8):**
- spoločná kopula všetkých 781 kľúčov 5 trhov (kontrola B, BB1):
  - blok trhu = jeho vlastná matica `real`;
  - medzi trhmi Pearson len na spoločných mesiacoch ich L, bez spoločných mesiacov 0 (MGC);
  - ak spojená matica nie je PSD, medzitrhové bloky sa zmenšia jedným faktorom λ ≤ 1 (bisekcia, bloky trhov ostanú
    presne). λ sa zapíše (`cross_scale`).
  - Pri príprave vyšlo λ ≈ 0,0015. Bloky trhov sú takmer singulárne (kľúčov je viac ako mesiacov L), takže každá
    medzitrhová korelácia mimo ich priestoru rozbije PSD (kontrola C, V-C1). Globálne FWER je preto
    prakticky FWER nezávislých trhov, čo je pri kladnej závislosti trhov konzervatívne (horná hranica).
- každý trh rozhoduje svojou korekciou;
- FWER = falošné schválenie aspoň v jednom trhu;
- marginál exact, π₁ 0 a 0,10.

## 6. Overenie tvaru kopuly (vopred, rozhoduje o výklade)

- Na každom trhu sa simuluje **priamo**:
  - mesačné PnL všetkých kľúčov ako viacrozmerné t₄ s koreláciou `real` na 35 mesiacoch;
  - z nich mesačné t každého kľúča;
  - **200 000 rodín** na trh (kontrola C, C1: pri 20 000 by pravidlo pri presnej kopule prešlo len s ≈ 70 %, pri
    pomere 1,06 s ≈ 30 %; pri 200 000 je chyba logaritmu pomeru ≈ 0,02).
- Výsledok sa porovná s gaussovskou a t₄ kopulou na tých istých koreláciách s marginálom z priamej simulácie.
- **Primeraná (V5, jednostranne):** pri Bonferronim (k) aj BHY pri k_eff je na každom trhu FWER priamo ≤ 1,15 × gauss
  bodovo a dolná CP priamo ≤ horná CP gauss (jednostranne, kontrola B, VB1). Nebezpečný je len smer, keď kopula
  podhodnocuje. Dymový test pri 20 000 rodinách dal pomer 0,97–1,11, prah 1,15 rozhodne tesne.
- t-kopula dáva asi tretinu FWER priamej simulácie, preto je `tcop` optimistická citlivosť, nie stres.
- **Ak nie je primeraná,** „drží“ sa nevyhlasuje a všetky tabuľky sú len citlivosť.
- Toto overuje len tvar kopuly pri danej matici. Predpoklad „korelácia t ≈ korelácia PnL na L“ overuje závislosť
  `split`.

## 7. Rozsah (pevný) a seedy

| časť | kombinácie | rodín na kombináciu | úloh |
|---|---|---|---|
| jednorazovo | 5 trhov × 5 π₁ × (5 × 5 + 2 × 3) | 40 000 pri π₁ 0, inak 10 000 | 2 480 |
| postupne, primárne | 5 × 5 π₁ × 3 marginály × 2 rasty | 20 000 pri π₁ 0, inak 10 000 | 360 |
| postupne, citlivosť | 5 × 2 π₁ × 5 variantov | 20 000 / 10 000 | 150 |
| globálne | 2 π₁ | 40 000 | 16 |
| overenie kopuly | 5 trhov | 200 000 | 200 |

- Spolu **3 206 úloh** po 5 000 rodinách.
- **Čas (dymové testy kontroly B):** jednorazovo ≈ 0,1–0,2 s / 1 000 rodín, postupne ≈ 3 s (teraz; q 1,0 ≈ 5 s)
  až 20 s (1 000 hypotéz) / 1 000 rodín; ≈ 7 h CPU (z toho 5 h rast 1 000), ≈ 2 h pri 4 procesoch. Rast 1 000 potrebuje ≈ 2 GB na proces, preto 4 procesy (17 GB RAM, VB5).
  **Pamäť:** úloha s rastom 1 000 ≈ 2 GB, postupne „teraz“ ≈ 1 GB, ostatné < 0,4 GB na proces.
- **Seedy:** `SeedSequence([3 600 000, časť, …])`, podrozsah E1R, nikdy nepoužitý. Nekoliduje s E1 (3 200 000),
  E1H (3 700 000) ani E2 / E2-RT (skalárne 3 4xx xxx / 3 58x xxx).
- **Dymové testy** len s koreňom 4 900 000 – 4 999 999.

## 8. Metriky a rozhodovacie pravidlá (vopred)

**Metriky:**
- FWER na trezor trhu (CP 95 %);
- FDR (normálny 95 % interval);
- sila;
- párové rozdiely FWER v tých istých rodinách (Newcombe 95 %):
  - `keff_only − by_k`, `prod − by_k`, `keff_only − bonf_k`;
  - postupne `prod_seq − prod_seq_once` a `prod_seq − keff_prefix`;
- postupne aj FWER po prvých 100 / 300 / 1 000 hypotézach (rast registra);
- globálne FWER.

**Pravidlá (každé zvlášť pre skupinu marginálov `exact` (primárne), {b15, garch} a {mk10, mk30}):**
- **Postupne** sa verdikt počíta len z primárnych riadkov (rast „teraz“ aj „1 000“). Citlivosti (ρ_TF, q, poradie)
  sa uvádzajú zvlášť a o verdikte nerozhodujú (kontrola B, VB2).
- **Drží FWER:** horná CP ≤ **2,5 %** (produkčná α, jednostranne) pri π₁ = 0 vo všetkých trhoch a závislostiach
  daného režimu, bez stresovej `dup`. Sekundárne pri 5 %.
- **Drží FDR:** horná hranica FDR ≤ 2,5 % pri každom π₁ > 0 (závislosť `real`).
- **k_eff je platné** v štruktúre, kde `keff_only` drží FWER, a párový rozdiel `keff_only − by_k` sa uvedie s intervalom.
  Kde `keff_only` zlyhá, k_eff podhodnocuje počet testov. Produkcia ho môže kompenzovať pripočítaním otvorení (`prod`).
- **Opakované otvorenia:** `prod_seq − prod_seq_once`.
- **Rast registra:** priebeh v čase a rast 1 000 proti „teraz“.
- **Duplicity:** `dup` proti `real` (nezávislé úlohy, Newcombov hybridný interval).
- Všetko platí len pri primeranej kopule (§ 6).
- Žiadny výsledok nemení produkciu. Návrh zmeny by potreboval nezávislé overenie na nových mechanizmoch generovania.

## 9. Väzba na E1H (vopred, bod 4 pokynu; V14 a V-1 kontroly B E1H)

- Hlavné pravidlá E1R stoja na marginále `exact`, ktorý od E1H nezávisí. Skupiny E1 sú doplnok. E1R sa preto spustí
  podľa tejto metodiky bez ohľadu na výsledok E1H.
- **Spúšťač doplnku:** v E1H je produkčné t (vrstva 1, hladina t_req) v **realistickej** rodine, ktorú E1 nemá
  (`mkn10`, `clus`, `dayre`, `dmkn`, `dvol`), pri N 150, 690 alebo 3 000 preukázane liberálne a jeho dolná simultánna
  hranica pomeru je nad hornou hranicou `mk30` pri tom istom N.
- Ak spúšťač nastane, používateľovi sa predloží **doplnkový beh E1R** s touto rodinou ako ďalším marginálom (z nulových
  počtov E1H). Bez súhlasu sa nespustí.
- Stresová `dmkp` spúšťač nemá, pretože je mimo pásma ukotveného v L.
- Report E1H spúšťač vyhodnotí automaticky.

## 10. Izolácia, reprodukovateľnosť, výstupy

- Izolovaná stage `e1r`, rovnaké stráže ako E2 a E1H.
- **Vstupy sa pripravia raz do snapshotu** `inputs/e1r_inputs.json` so sha:
  - rady k_eff a `vaults.json` z commitu registrácie (`git show`);
  - diagnostika L ([15_l_diag.json](15_l_diag.json), sha v `sources`);
  - `e1/runs.jsonl`: počet riadkov proti meta E1 a izolácia E1, sha zapísané v `sources` (meta E1 sha svojich riadkov
    nemá, V12);
  - hypotézy registra z worktree commitu registrácie.
  - Snapshot `vaults.json` potvrdenia, ktorý stage kopíruje ako ostatné, E1R nepoužíva. Prah sa počíta z k_eff,
    netreba t_req.
- Beh vo worktree na commite registrácie, **4 procesy**, hub sa nepoužije. Príprava vstupov odmietne štart, ak
  `tester/register` nie je zhodný s commitom (hypotézy sa čítajú zo stromu; VB3).
  Príkaz (z worktree): `TRADEBOT_CALIBRATION_WORK=/Users/martin/IBS/tester/calibration_work OMP_NUM_THREADS=1 nice /Users/martin/IBS/.venv/bin/python -m tester.calibration run --stage e1r --jobs 4`
- Výstupy:
  - `tester/calibration_work/e1r/`;
  - report `30_E1R_report.md` a `30_E1R_cells.json`, výklad `31_E1R.md`;
  - riadok v [EXPERIMENTY.md](EXPERIMENTY.md).

## 11. Obmedzenia (vopred)

- Konfigurácie skúšané hľadaním vo vnútri kľúča sa nerátajú. Ošetrujú ich kroky 4–9.
- Korelácia na L nemusí platiť v trezore. Robustnosť testuje `split`.
- Neskoré kľúče nemajú rad na L, a preto sú nezávislé od ostatných (optimistické pre k_eff, neutrálne pre `prod_seq`).
- Marginály E1 sú zo syntetických rodín. Ich chvost pri `by_k` (≈ 45 prekročení na krivke) má relatívnu chybu ≈ 15 %,
  ktorú CP interval neobsahuje (V3). Preto je primárny `exact`.
- Nezávislé otváranie s pravdepodobnosťou q je zjednodušenie (citlivosť q 0,05 / 0,3 / 1, V7).
- Poradie príchodu má mnoho legacy kľúčov bez dátumu, ktoré idú prvé v abecednom poradí. Citlivosťou je náhodné poradie.
- **Rozdiely od produkcie (kontrola B, VB4):**
  - produkcia pripočíta za otvorenie počet kľúčov otvorenia (`len(keys)`), E1R +1 za hypotézu;
  - existujúce otvorenie MGC sa nezapočíta;
  - BTC nemá commitnuté k_eff a produkcia tam dnes používa k (E1R počíta s vypočítaným k_eff 91);
  - overenie kopuly má 35 mesiacov aj pre 6E (trezor 47 mesiacov).
- Storey-BH má menovateľ k vrátane jednotiek bez kľúča (p = 1).

## 12. Kontrola A (verzia 1 → 2)

| nález | oprava |
|---|---|
| B1 „prod“ nebol produkčný | `prod` / `prod_seq` = k_eff + otvorenia vrátane aktuálneho + pozretia; pôvodné varianty ako `keff_only`, `keff_prefix(_once)` |
| B2 marginály E1 prekryjú multiplicitu | primárny `exact`, verdikty po skupinách marginálov, párové rozdiely proti `by_k` / `bonf_k` |
| B3 rodina bez rastu a variantov | hypotézy registra (varianty ρ_TF, neskoré kľúče), rast na 1 000, kontrolné body 100 / 300 / 1 000 |
| V1 poradie a kľúč z mena súboru | kľúč z poľa `key`, citlivosť s náhodným poradím |
| V4 dĺžka trezoru | dĺžka B daného trhu, N bez diagnostiky = medián trhu |
| V5 overenie kopuly | jednostranné kritérium 1,15, produkcia skutočná, `split` pre predpoklad korelácie |
| V6 k_eff z tej istej matice | závislosť `split` |
| V7 q | citlivosť 0,05 / 1,0 |
| V8 globálne FWER | spoločná kopula cez 5 trhov |
| V9 pozretia | v `prod` |
| V10 `dup` | len stres, bez vplyvu na verdikt |
| V11 report bez pravidiel § 8 | párové rozdiely a verdikty po skupinách v reporte |
| V12 vstupy | sha `e1/runs.jsonl` v `sources`, text opravený |
| V13 dokumentácia | docstringy opravené, `*_keff` ako diagnostika |
| V14 spúšťač | operacionalizovaný v § 9, len realistické rodiny, doplnok len so súhlasom |
| V2, V3, V15 | § 2, § 11 |

## 13. Kontrola B (verzia 2 → 2.1)

| nález | oprava |
|---|---|
| BB1 spoločná matica cez trhy | bloky trhov presne, medzi trhmi len spoločné mesiace L, zmenšenie λ; § 5 |
| VB1 overenie kopuly | jednostranné kritérium; `tcop` ako optimistická citlivosť |
| VB2 verdikt postupne | len primárne riadky |
| VB3 register zo stromu | príprava odmietne nezhodný `tester/register`, `git` s `cwd` |
| VB4 rozdiely od produkcie | § 11 |
| VB5 pamäť | 4 procesy |
| zmeny B priamo | Storey s menovateľom k, report: `prod_seq − keff_prefix`, `dup − real`, platnosť k_eff po skupinách; § 7 čas a pamäť |

## 14. Kontrola C (verzia 2.1 → 2.2)

| nález | oprava |
|---|---|
| C1 overenie kopuly príliš hlučné pri 20 000 | 200 000 rodín na trh, plán 3 206 úloh |
| V-C1 vysvetlenie λ | § 5 |
| V-C2 FWER × pomer priamo / gauss | report uvádza pomer pri každom trhu; výklad v 31_E1R.md |
| V-C3, V-C4 | beh z worktree podľa § 10; zvyšky neúspešnej prípravy sú ten istý snapshot |
| zmeny C priamo | docstring `_glob`; FDR postupne z primárnych riadkov oboch rastov |

