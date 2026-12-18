# 52 — Metodika E3-C v2: profily TF, závislosť, rodiny, nízka frekvencia, dĺžka histórie a trezoru, náklady (18. 12. 2026)

**Stav:**
- Konečná metodika podľa schválenia z 18. 12. 2026 (C0–C5 so siedmimi doplnkami). Nahrádza návrh
  [47_METODIKA_E3C.md](47_METODIKA_E3C.md); 47 ostáva ako záznam návrhu.
- Pred ostrým behom sa commitne: táto metodika, kód (`tester/calibration/e3c.py`, rozšírenie `alternatives.alt_job`
  o výnimku, CLI), parametre generátora s overením (`tester/calibration/e3c_params.json`), profily TF
  (`e3c_profiles.json`, skript [51_profily.py](51_profily.py)), analytický skript `53_e3c_report.py` a testy
  generátora (`tester/tests/test_calibration_e3c.py`). Potom kontrola A → B → C, dymový beh a beh bez ďalšieho
  schválenia.
- Produkčné kritériá, prahy, WF, trezory, stratégie, register, hub ani chránené dáta sa nemenia. Trezory sa
  neotvárajú. Produkčný kód (`tester/register.py`, `tester/vault.py`, `tester/smernica/`) sa nemení; nové je len
  v `tester/calibration/`. `register.MARKETS` sa nemení (syntetický trh žije len v procese počas jednej úlohy, test).
- Výsledky sú vývojové. Pred akoukoľvek zmenou smernice treba nezávislé overenie na nových mechanizmoch
  generovania a na zapečatených seedoch 10 000 000+.
- E5 (verdikt F1_30 nepotvrdený) sa nemení; doplnok podľa N je [50_E5_DOPLNOK_report.md](50_E5_DOPLNOK_report.md).
  F1_30 nie je v žiadnom procese E3-C; v reporte sa zapíše len ako **diagnostické upozornenie** (koľko schválení by
  označil), bez vplyvu na rozhodnutie (pokyn 18. 12.).

## 0. Otázky

| | otázka | časť |
|---|---|---|
| C-H1 | sila a ochrana celej cesty podľa profilu TF (frekvencia, držanie, overnight, zhlukovanie) | C1 |
| C-H2 | vplyv sériovej závislosti obchodov (ρ₁ 0, +0,05, +0,10, −0,10) v každom profile, aj 4h | C1 |
| C-H3 | rodiny GARCH a režimy proti binárnej pri rovnakom N a PF | C2 |
| C-H4 | **nízka frekvencia (priorita):** 20, 30, 50, 75, 100, 150, 250 obchodov za rok (a 375 na oddelenie profilu 3m); výnimka 20/rok proti produkcii párovo | C3 |
| C-H5 | **dĺžka histórie a trezoru:** vplyv počtu obchodov oddelene od kalendárnej dĺžky, potrebné roky L a trezoru pri frekvenciách, 2,5–10 rokov | C4 |
| C-H6 | náklady podľa TF: PF pred nákladmi a po nákladoch, párovo | C5 |
| C-H7 | produkčné t proti min(EWC, mesačné) s t-referenciou na tých istých svetoch (výskumné) | všetky |
| C-H8 | praktická použiteľnosť pri skutočnom N kandidáta 150–1 000 (diagnostické) | C1, C3, C4 |

## 1. Generátor `ProfileWorld` (`tester/calibration/e3c.py`)

Podtrieda `e2.DegradedWorld` bez degradácie (κ = 1): tá istá 5-rozmerná mriežka, tvar výhody, prijímanie udalostí
konfiguráciou (podiel 30 %), rodiny, jedna pozícia naraz, pravda a celá cesta krokov 4–9 a 8 (`alternatives.alt_job`)
bez zmeny. Mení sa len vznik udalostí v čase a závislosť:

| vlastnosť | E3 | E3-C | stav |
|---|---|---|---|
| hodina vstupu | rovnomerne 14:30–21:00 UTC | rozdelenie hodín vstupu TF z L (24 košov) | simulované |
| držanie | U(30, 180) min | lognormálne s mediánom a p90 TF (kalendárne minúty, ako `trade_duration` na L) | simulované |
| overnight | nikdy | vyplynie z hodiny vstupu a držania; obchodný deň = dátum UTC času + 2 h (uzávierka 22:00 UTC); profil s overnight < 2 % zatvára najneskôr o 21:00 UTC svojho dňa | simulované |
| udalosti za deň | Poisson | záporne binomické (gama intenzita dňa, disperzia `nb_k`), alebo najviac 1 obchod konfigurácie za obchodný deň (`day_cap`) pri profile bez dní s ≥ 2 obchodmi | simulované, kalibrované |
| jedna pozícia | áno | áno (overnight obchod blokuje ďalší deň) | simulované |
| závislosť | nezávislé | Markov na vlastných obchodoch konfigurácie po jednej pozícii: P(V \| V) = p + (1 − p)ρ, P(V \| S) = p − pρ → marginálne p, populačný PF aj pravda bez zmeny, ρ₁ = ρ presne | simulované |
| rodiny | binárna | binárna, `garch` (t(4) + GARCH(1,1), orez −1 R) a `regime` (skrytý stav po udalostiach v čase, ±0,06) | simulované (C2) |
| náklad | 0,0329 R | 0,0329 R; C5 náklad TF; svet nezávisí od nákladu | simulované |
| trh | MNQ, 6E | MNQ; syntetický `SYN-<L>` (L rokov od 2. 1. 2001, B = 0,86 L, za L ďalších 10 rokov na horizonty trezoru, WF 18/6, okná L po rokoch produkčným pravidlom, **k a t_req pevne MNQ** zo snapshotu) | simulované |

**Čo generátor nepokrýva (výslovne):**
- tvar výsledku obchodu podľa TF (stop/cieľ v R je RR 1,5 všade; čiastočné výbery, trailing a koniec seansy ako
  výstup sa nemodelujú — overnight mení len čas, nie rozdelenie výsledku; **gap riziko overnight sa nemodeluje**);
- vnútrodenná cesta ceny a sklz závislý od volatility (náklad je konštanta v R na obchod);
- závislosť cez spoločný trhový režim viacerých hypotéz (E1R) a výber parametrov naprieč hypotézami (E4);
- režimy reálnej histórie pri dlhšom L (syntetický trh izoluje dĺžku, nie zmenu trhu);
- rozdiely trhov okrem kalendára (C4 je MNQ-podobný trh s jedným prahom);
- vstup na ďalšom bare po signáli: pravidlo jednej pozície (`emulated.one_position_mask`) má pevný bar 15 min pre
  všetky profily (pri 3m a 4h len časový posun vstupu, výsledok obchodu sa nemení);
- vstupy v piatok 22–23 UTC patria podľa definície obchodného dňa do soboty (zanedbateľný podiel).

### 1.1 Profily TF (z L, [51_profily.py](51_profily.py))

- Zdroj: obchody 892 hypotéz kroku 3 **len na L** (stage `ldiag`, tie isté ako [15](15_L_DIAGNOSTIKA.md)); hypotézy
  s ≥ 30 obchodmi; TF s ≥ 20 hypotézami sú **merané** (1m, 3m, 5m, 15m, 1h, 4h), ostatné z 12 požadovaných TF
  (2m, 10m, 20m, 30m, 45m, 2h, 3h) sú **interpolované** v log(minút TF) medzi susednými meranými (30m má len 3 hypotézy).
- Náklad v R z L je **odhad** (riadky ldiag nenesú stop: R = medián |hrubej straty| v hornej polovici strát).
  Profily aj náklad sú zmesou trhov (aj BTC 24/7). Náklad nie je v TF monotónny (3m 0,048 < 15m 0,072), preto sa
  C5 vykladá ako **citlivosť na úroveň nákladu** (0,031–0,072 R), nie ako čistý efekt TF. Náklad TF je medián
  všetkých hypotéz TF, profil je tercil okolo mediánu frekvencie.
- **Priamo simulované profily** (C1) = tercil hypotéz TF podľa frekvencie, ktorý obsahuje medián (frekvencia,
  zhlukovanie, držanie a overnight z tých istých hypotéz):

| profil | TF | obchodov za rok | držanie medián / p90 (min) | overnight | podiel obchodov v dňoch ≥ 2 | náklad TF (R, medián TF) |
|---|---|---|---|---|---|---|
| rýchly | 3m | 371 | 45 / 368 | 0,6 % | 0,73 | 0,048 |
| intraday | 15m | 255 | 29 / 59 | 0 % | 0,00 (1 obchod za deň) | 0,072 |
| hodinový | 1h | 163 | 122 / 365 | 18 % | 0,32 | 0,054 |
| swing | 4h | 47 | 535 / 3 240 | 62 % | 0,07 | 0,031 |

### 1.2 Parametre generátora a overenie (pred registráciou, technické seedy)

`python -m tester.calibration.e3c params` → `e3c_params.json` (commitnuté):
- hustota udalostí pre každú kombináciu (profil, frekvencia) plánu: bisekcia tak, aby optimum po jednej pozícii malo
  cieľovú frekvenciu na L (24 svetov, seedy 4 950 000+);
- `day_cap` pri profile s cieľom deň ≥ 2 pod 0,05 (intraday), inak disperzia `nb_k` na cieľ deň ≥ 2 pri vlastnej
  frekvencii profilu; ak už Poisson dáva viac ako cieľ, Poisson (vyššie zhlukovanie sa dá len pridať) a zapíše sa;
- amplitúda výhody pre každú (rodina, PF, náklad) plánu: `world.calibrate` (čistý PF optima na L, 10⁶ obchodov);
- **overenie** (seedy 4 955 000+, 40 svetov): PF optima na L aj v B pre každú amplitúdu na `ProfileWorld` (± 0,02),
  frekvencia každej kombinácie (± 5 %), držanie (± 10 %), overnight a deň ≥ 2 (± 0,05) profilov C1, ρ₁ každej
  závislosti v každom profile (± 0,02). **Pri odchýlke sa beh nespustí** (CLI to stráži); úprava generátora je pred
  registráciou, nie po behu. PF pri binárnej a režimoch sa overuje presnou pravdou (bez šumu výsledku), pri GARCH
  realizovaným PF na ≈ 2·10⁶ obchodoch.
- **Výsledok overenia (pred registráciou):** bez odchýlok. PF optima 0,997–1,003 pri cieli 1,00, 1,500–1,501 pri 1,50,
  1,751–1,752 pri 1,75, 1,997 pri 2,00 (GARCH 1,493 / 1,743, režimy 1,490 / 1,748); frekvencia v ± 3 %; ρ₁ v ± 0,015
  (swing `ac_stredna` 0,093, `ac_zaporna` −0,110); rýchly `nb_k` 11,2, swing 393, intraday 1 obchod za deň.
  **Známa odchýlka:** hodinový profil má pri Poissonovi deň ≥ 2 0,37 proti 0,32 na L — menej zhlukovania model
  nevie (len `day_cap`), zhlukovanie je mierne vyššie ako v dátach, teda konzervatívne; zapísané v `e3c_params.json`.
  Overnight 1h 15 % (L 18 %), 4h 58 % (L 62 %), v tolerancii.

### 1.3 Testy generátora (seedy 4 960 000+)

1. Odtlačky svetov E2, E3 a E5 na 20 seedoch bajtovo rovnaké ako pred E3-C.
2. Markov: ρ₁ = ρ a marginálne p bez zmeny (± 0,006 / 0,004 pri 400 000).
3. Jedna pozícia: obchody sa neprekrývajú, overnight obchod blokuje ďalší deň; `day_cap` = najviac 1 obchod za deň;
   profil bez overnight zatvára v tom istom obchodnom dni.
4. Bez výhody (amplitúda 0: hrubá stredná hodnota 0 ± 3 MCSE) pri každej rodine a závislosti; nulový scenár behu
   (amplitúda `binary|1.00|0.0329`, hrubý PF ≈ 1,06): čistá stredná hodnota optima ≈ 0.
5. Determinizmus; náklad, závislosť ani amplitúda nemenia udalosti (párovanie).
6. Syntetický trh: L a B/L sedia, k a t_req = MNQ, `register.MARKETS` a cache trhov po úlohe bez zmeny.
7. Plán: seedy v bloku, unikátne úlohy, závislosti C1 a C5 na tých istých svetoch, `alt_job` predvolene bez zmeny.

## 2. Procesy a výstup úlohy

| proces | definícia |
|---|---|
| **A · produkcia** | k4 (≥ 50 obchodov v každom roku L) ∧ k5 ∧ WF prod ∧ k9 ∧ k8 |
| **C · K8 · diag** | k4 ∧ k5 ∧ WF K8 diag ∧ k9 ∧ k8 |
| **E · bez WF** (výskumné) | k4 ∧ k5 ∧ k9 ∧ k8 |
| **X · výnimka § 16** (C3 pri ≤ 100/rok, C4 pri ≤ 50/rok) | samostatné hľadanie s dnom 20/rok (`build_plan(min_trades=20)`), kandidát kroku 4 s ≥ 20 v každom roku L, k5, WF prod s dnom 20/rok aj pri učení okien (ako produkcia `--min-trades 20`), k9, trezor s t_req + 0,5 a ≥ 150 obchodmi; ten istý svet a seed optimalizátora ako A (párovo); aj **X · K8 · diag** |
| **T · min(EWC, mesačné)** (C-H7, výskumné) | A, ale t trezoru = max p-hodnôt EWC (ν = ⌊0,4 n^{2/3}⌋, t_ν) a mesačného t (t_{M−1}) proti p produkčného t_req |

Úloha zapíše (ako E3 § 4): kroky a dôvody, N na L, v B, IS a OOS WF, obchody za rok po rokoch L, n_eff a ρ₁ na L a
v B, tvar obchodov kandidáta (držanie, overnight, deň ≥ 2), intervaly PF z dát (blokový bootstrap po mesiacoch),
populačný PF kandidáta a optima na L a v B, pri C4 trezor na horizontoch, pri výnimke celú druhú cestu.

## 3. Plán

Seedy: **5 000 000 + časť · 50 000 + bunka · 500 + svet** (časť C0 = 0 … C4 = 4; C5 nemá vlastné svety). Varianty
závislosti (C1), nákladu (C5), horizonty trezoru (C4) a výnimka (C3, C4) sú na tých istých svetoch s tým istým
seedom optimalizátora (párovo).

| časť | čo | bunky × svety | úloh |
|---|---|---|---|
| C0 | replika bunky E3 (MNQ, N 1 000, PF 1,50, pôvodný svet E2) — platnosť | 1 × 400 | 400 |
| C1 | 4 profily × PF {1,00: 400, 1,50: 150, 1,75: 150} × 4 závislosti (tie isté svety) | 12 × 150–400, × 4 | 11 200 |
| C2 | rodiny {binárna, GARCH, režimy} × N {1 000, 2 000} na L × PF {1,00: 400, 1,50: 150, 1,75: 150}; rýchly profil (intraday má 1 obchod za deň, 293–587/rok sa nedá) | 18 | 4 200 |
| C3 | MNQ, frekvencia {20, 30, 50, 75, 100, 150, 250, 375}/rok × PF {1,00: 400, 1,50, 1,75, 2,00: po 150}; profil hodinový (1h); výnimka pri ≤ 100; 375/rok oddelí profil 3m od frekvencie (§ 5.5) | 32 | 6 800 (+ 4 250 výnimiek) |
| C4 | syntetický trh L {2,5; 3,4; 5; 7; 10} rokov × frekvencia {20, 50, 100, 225}/rok × PF {1,00: 200, 1,50, 1,75, 2,00: po 150}; profil 1h; trezor B = 0,86 L a horizonty {1, 2, 3, 5, 7, 10} rokov za L; výnimka pri ≤ 50 | 80 | 13 000 (+ 6 500 výnimiek) |
| C5 | svety C1 `nez` PF 1,50 a 1,75 (4 × 300) druhýkrát s nákladom TF: (a) **rovnaká hrubá výhoda** (čistý PF po nákladoch TF klesne), (b) **rovnaký čistý PF po nákladoch TF** (amplitúda pre náklad TF, tie isté udalosti) | — | 2 400 |
| **spolu** | | | **38 000 úloh + 10 750 druhých hľadaní** |

- Čas: dymový beh (311 úloh, 7 procesov) 0,75 s steny na úlohu → **≈ 8 h pri 7 procesoch**, v pôvodnom
  odhade 8–11 h. Ak dymový beh ukáže > 12 h, poradie skrátenia je vopred: C2 len N 1 000
  (−2 100), potom C4 bez PF 1,75 (−3 000), potom C4 bez L 7 (−2 600).
- 10-ročná história je v C4 (L 10 aj horizonty trezoru do 10 rokov); výpočet pridá ≈ 15 % času C4.
- Frekvencie 20 a 30 v C3 pri L MNQ 3,4 roka dajú na L 68 a 102 obchodov a v trezore (2,9 roka) ≈ 58 a 87 — trezor
  nemôže mať 150 obchodov; C3 to zmeria a klasifikuje ako „nedostatok dát“. Dlhšiu históriu pre nízku frekvenciu
  meria C4.

## 4. Klasifikácia výsledku (každý svet, každý proces)

Ako [37](37_METODIKA_E3AB.md) § 6 (zamietajúci krok = prvý neúspešný v poradí 4 → 5 → 6 → 9 → 8; minimum vzorky
toho kroku; interval PF z jeho dát — L pri 4–6 a 9, B pri 8):

| stav (pokyn 18. 12.) | podmienka |
|---|---|
| **úspešné schválenie** | 🟡 alebo ✅ procesu |
| **nedostatok dát** | zamietnuté a minimum zamietajúceho kroku nesplnené: krok 4 bez víťaza alebo < 50 (pri výnimke < 20) obchodov za rok na L; WF najmenší OOS kúsok < 10 obchodov; trezor < 150 obchodov (⏳) |
| **preukázaná absencia výhody** | minimum splnené a horná 95 % hranica PF z dát zamietajúceho kroku ≤ 1,00 (absencia kladnej) alebo ≤ 1,10 (absencia ekonomicky dostatočnej; uvádza sa zvlášť) |
| **štatisticky nerozhodnuté** | minimum splnené, horná hranica PF > 1,10 |

## 5. Analýza (`53_e3c_report.py`, registrovaná pred behom)

### 5.1 Sila
- Sila = podiel úspešných schválení medzi svetmi s daným PF optima (nepodmienene), CP 95 %, MCSE, rozdelenie
  štyroch stavov; v každej bunke a procese.
- **Potrebné N a roky:** pre cieľ 50 / 80 % a PF 1,50 / 1,75 / 2,00 bod N\* (izotonicky vyhladená sila, ako E3 § 5),
  „štatisticky potvrdené“ (dolná CP ≥ cieľ pri tomto aj všetkých väčších hodnotách) a „nedosiahnuté v rozsahu“;
  **neextrapoluje sa**:
  - C3: v osi frekvencie pri L MNQ (N = frekvencia × 3,41);
  - C4: v osi rokov L pri každej frekvencii (B = 0,86 L) → **potrebné roky vývojových dát** — pre A, C, E aj X a XC
    (výnimka pri 20 a 50/rok); kde proces kandidáta pravidlom nepustí (A, C pod 50/rok), píše sa „neprípustné
    pravidlom“, nie „nedosiahnuté“. **Bez izotonického vyhladenia** (sila v L nemusí byť monotónna: počet okien WF
    prod rastie s L — 2 / 4 / 7 / 11 / 17 — a dno platí v každom roku): bod = najmenšie L, od ktorého bodová sila drží
    cieľ pri všetkých väčších L; pokles o > 10 b. b. medzi susednými L sa označí „nemonotónne“. Ku každej bunke
    (frekvencia × PF × L) rozklad zamietnutí podľa kroku (k4, k5, k6, k9, k8) pre A, C a X. Čistý vplyv kalendára sa vykladá primárne cez C (K = 8 stále)
    a E (bez WF); A len popisne;
  - C4 horizonty: **podmienená sila trezoru** (menovateľ = svety, ktorých kandidát prešiel krokmi 4–9 procesu, ten
    istý kandidát) v osi rokov trezoru → **potrebné roky trezoru** pri každej frekvencii a L; vedľa nepodmienená sila
    celého procesu.
- **Obchody proti kalendáru (C4):** logistická regresia úspechu na log(N na L) a log(rokov L) pri každom PF a procese
  (primárne C a E; A popisne; len bunky, kde dno frekvencie nevynucuje výsledok — bez 50/rok pri A, C, E; **výnimka X
  sa v osi L regresiou neodhaduje**, lebo bez 20/rok ostáva jediná frekvencia 50 a log N a log rokov sú kolineárne —
  vykladá sa len mapou potrebných rokov L), cez všetky frekvencie (pri jednej frekvencii sú log N
  a log rokov kolineárne), a úspechu trezoru na log(N v trezore) a log(rokov trezoru) z horizontov (len horizonty nad
  minimom vzorky trezoru, chyby robustné po svetoch); koeficient log(rokov) pri pevnom N meria čistý vplyv kalendára;
  pri (kvázi)separácii sa označí „koeficienty nespoľahlivé“. Plus priame dvojice s podobným N a rôznou dĺžkou bez
  väzby na dno (225/rok × 2,5 r. proti 100/rok × 5 r., 225 × 5 proti 100 × 10, 225 × 3,4 proti 100 × 7), C a E.
- **Skutočné N kandidáta (C-H8, diagnostické):** svety s kandidátom z C1, C3 a C4 (trezor 0,86 L) zatriedené podľa
  skutočného N v trezore a na L k najbližšiemu z {150, 200, 300, 400, 500, 750, 1 000}; sila a štyri stavy po PF.
  **Označené ako diagnostické** — skutočné N je výsledok hľadania a súvisí s vybranou konfiguráciou (výberové
  skreslenie); rozhodujú mapy podľa cieľovej frekvencie a dĺžky.

### 5.2 Ochrana (H3c) — limit falošných schválení < 1 %
- **Falošné schválenie** = úspešné schválenie na svete s PF optima 1,00 (bez čistej výhody). Diagnosticky aj
  schválenie kandidáta s populačným čistým PF v B ≤ 1,00 v svetoch s výhodou.
- **Jednotlivé scenáre, kde sa limit overuje** (bunka PF 1,00 s 400 svetmi; procesy A, C, a X kde sa počíta):
  - C1: 4 profily × 4 závislosti (16 buniek; závislosti sú na tých istých 400 svetoch profilu);
  - C2: 3 rodiny × 2 N (6 buniek);
  - C3: 8 frekvencií (8 buniek; X pri 5 frekvenciách ≤ 100); A a C pod 50/rok sú „netestované (neprípustné
    pravidlom)“, ak nemajú FP — štrukturálna nula nie je test.
- **Agregované skupiny (vopred):**
  - C1 podľa závislosti (4 × 1 600 svetov) a podľa profilu (4 × 400 rôznych svetov, závislosť `nez`);
  - C2 podľa rodiny (3 × 800);
  - C3 nízka frekvencia ≤ 75 (1 600) a všetky (3 200);
  - C4 (nulové bunky majú 200 svetov — **samostatne nepostačujú**): podľa frekvencie (4 × 1 000), podľa dĺžky L
    (5 × 800), spolu 4 000;
  - celý E3-C, proces A a C, závislosť `nez` (11 200 nulových svetov: C1 1 600, C2 2 400, C3 3 200, C4 4 000).
- **Dostatočnosť vzorky:** horná CP 95 % < 1 % vyžaduje pri 0 FP ≥ 368 svetov, pri 1 FP ≥ 556, pri 2 FP ≥ 722.
  Bunka, ktorá to nesplní, je **„nerozhodnuté (malá vzorka)“**, nie „splnené“.
- **Výrok bunky alebo skupiny:** „< 1 % splnené“ (horná CP < 1 %), „preukázane prekročené“ (dolná CP > 1 %),
  inak „nerozhodnuté“; „netestované“, ak má kandidáta kroku 4 < 50 % svetov a FP je 0 (E3 V7).
- **Agregát nesmie zakryť scenár:** skupina je „splnené“ len ak je jej horná CP < 1 % **a** žiadna členská bunka nie
  je „preukázane prekročená“ **a** žiadna členská bunka nemá FP podiel nad 2 % (bodovo). Bunky „netestované“ sa zo
  skupiny vynechajú (čitateľ aj menovateľ) a ich počet sa uvedie pri výroku; „netestované“ sa určuje podľa víťaza
  kroku 4 **toho istého procesu** (pri X podľa hľadania výnimky). Report vždy uvedie najhoršiu
  bunku skupiny a test homogenity (Monte Carlo presný permutačný test χ² na tabuľke 2 × K, 10⁵ permutácií, pevný seed). Simultánne cez všetky bunky je výrok orientačný.

### 5.3 Porovnania (deklarované rodiny, Bonferroni)

| porovnanie | párovanie | test | rodina |
|---|---|---|---|
| C1: každá závislosť proti `nez` v profile, A a C, PF 1,50 a 1,75 | **párovo** (tie isté svety) | presný test nesúhlasných párov (McNemar), CI rozdielu | 3 × 4 × 2 × 2 = 48, 0,05/48 |
| C1: profily navzájom (`nez`) | nepárovo | Newcombe | 6 × 2 × 2 = 24, 0,05/24 |
| C2: GARCH a režimy proti binárnej | nepárovo (iný šum výsledku z konštrukcie) | Newcombe | 2 × 2 × 2 × 2 = 16, 0,05/16 |
| C3: výnimka X proti A | **párovo** | McNemar | 5 × 3 = 15, 0,05/15 |
| C4: obchody proti kalendáru (koeficient log rokov) | nepárovo medzi L | logistická regresia | (C, E) × 3 PF × L + (C, E, X) × 3 PF × trezor = 15, 0,05/15; A popisne; neodhadnuteľný model (kolinearita, jedna trieda, < 30 pozorovaní, nekonečné chyby) sa vypíše ako „neodhadnuteľné“ s dôvodom |
| C4: horizonty trezoru | **párovo** (ten istý kandidát) | McNemar susedných horizontov | popisné |
| C5: náklad TF proti 0,0329 R, (a) aj (b) | **párovo** | McNemar | 4 × 2 × 2 × 2 = 32, 0,05/32 |
| C-H7: T proti A | **párovo** | McNemar, bez Bonferroniho | popisné |

### 5.4 Náklady (C5) — PF pred a po nákladoch
- Pri každej bunke sa uvedie PF optima **pred nákladmi (hrubý)** a **po nákladoch (čistý)** z overenia.
- C5 (a): hrubý PF rovnaký ako C1, čistý PF po nákladoch TF nižší (populačný, z pravdy) — „koľko stojí náklad TF“.
- C5 (b): čistý PF po nákladoch TF rovnaký ako C1 (hrubý vyšší) — „či stratégia s rovnakým čistým PF potrebuje
  pri drahšom TF viac obchodov“.

### 5.5 TF — priame a odvodené
- **Priamo simulované:** 3m, 15m, 1h, 4h (C1, C5) a frekvenčné rady s profilom 1h (C3, C4).
- **Odvodené (12 TF):** pre každý TF z 2m–4h tabuľka: typická frekvencia z L (p10, p50, p90), sila pri nich podľa
  frekvenčného radu C3 (profil 1h, interpolácia v log frekvencii, mimo 20–375/rok „mimo radu“), **korekcia profilu**
  = sila priameho profilu C1 − sila radu C3 pri jeho frekvencii (pre ostatné TF z najbližšieho priameho profilu
  v log minút TF) a **efekt nákladu** = C5 (a) najbližšieho priameho profilu, lineárne škálovaný v náklade TF
  (pri priamom profile s nákladom do 0,005 R od 0,0329 — swing — sa efekt nákladu označí „nedá sa odvodiť“).
  Najbližší priamy profil pri zhode vzdialenosti (30m, 2h) = nižší TF. Korekcia profilu 1h = 0 (ten istý generátor
  ako rad C3; rozdiel C1 − C3 sa uvedie len ako kontrola šumu). Každé číslo nesie označenie **„priamo simulované“** alebo **„odvodené“**; parametre
  interpolovaných TF sú označené **„interpolované z L“**.

### 5.6 Praktická tabuľka (výstup)
- Potrebný počet obchodov a rokov podľa PF (1,50 / 1,75 / 2,00) a frekvencie pre silu 50 a 80 % (A, C, X);
  **podľa TF**: potrebná frekvencia a N z radu C3 posunutého o korekciu profilu a efekt nákladu TF (§ 5.5; pri
  PF 2,00 korekcia profilu nemeraná = 0) a či typická frekvencia TF (p50) stačí; priamo simulované / odvodené
  označené; mimo rozsahu „nedosiahnuté“ bez extrapolácie.

- **Klasifikácia pri krokoch 5 a 9** berie interval PF na L hľadaného kandidáta, ktorý je výberom nadhodnotený;
  „nerozhodnuté“ preto prevláda a „preukázaná absencia“ na L sa vyhlasuje zdržanlivo (ako E3 § 6).
- **C-H7:** T proti A párovo (McNemar) v C1 `nez`, C3 a C4 po PF, popisne.
- **F1_30** (52 § 0): podiel schválení produkcie, ktoré by označil, s prahmi zo 44 (interpolované v log N, len N na
  L 750–3 000); bez vplyvu na rozhodnutie.

## 6. Platnosť (vopred)

- C0 bez preukázanej nezhody s E3 (🟡 K8 · diag 374/800; 99 % Newcombe, neplatné len ak interval vylučuje 0 a
  |Δ| ≥ 5 b. b.).
- Overenie generátora (§ 1.2) bez odchýlky; PF optima v B na svetoch behu (medián buniek) v tolerancii 0,03.
- Izolácia ako E5: izolovaný worktree, commitnutá metodika a kód, jeden odtlačok kódu, rovnaké vstupy (snapshot
  `vaults.json`, kalibrácia E3 pre C0, `e3c_params.json`, `e3c_profiles.json` so sha), presný plán, posledný segment
  neprerušený, chyby 0 (≤ 0,1 % len ak nie sú v jednej bunke).
- Report overí, že `53_e3c_report.py` a táto metodika sa od commitu behu nezmenili, a commit vypíše.
- **Príkaz behu** (z worktree; pracovný adresár experimentov hlavného klonu):
  `TRADEBOT_CALIBRATION_WORK=/Users/martin/IBS/tester/calibration_work .venv/bin/python -m tester.calibration run
  --stage e3c --jobs 7`, report `… 53_e3c_report.py` (bez argumentu = `e3c`).
- **Dôsledok neplatnosti:** report sa zapíše s označením „neplatné“, výsledky sa nevykladajú, nový beh je nová
  registrácia (nové seedy, A → B → C).

## 7. Seedy
- Výskum E3-C: **5 000 000 – 5 299 999** (`seed_registry.json`, predštartová kontrola `seedcheck.preflight`).
- Technické (dymový rozsah, nikdy výskum): parametre generátora 4 950 000+, overenie 4 955 000+, testy generátora
  4 960 000+, pilot času a dymový beh 4 970 000+. **Dymový beh** je stage `e3c_smoke` (`e3c.smoke_plan`: každá časť,
  bunka, závislosť a variant C5, 311 úloh, seedy prečíslované do 4 970 000+, párovanie zachované) cez to isté CLI a
  report (`53_e3c_report.py e3c_smoke`). Blok 4 700 000 – 4 899 999 ostáva E4; 10 000 000+ zapečatené.

## 8. Výstupy
- `53_E3C_report.md`, `53_E3C_cells.json`; výklad `54_E3C.md`: mapa sily a ochrany, nízka frekvencia, potrebné
  roky L a trezoru, TF tabuľka (priame / odvodené), praktická tabuľka, odporúčania pre V3.
- Ak E3-C ukáže, že súčasné požiadavky sú pri dostupnej histórii pre nízku frekvenciu nedosiahnuteľné, **samostatný
  návrh** experimentu alternatívnej validácie pre 200–500 obchodov (len návrh, produkčné prahy sa neznižujú).
- Metodika E4 a aktualizovaný zoznam experimentov do finálneho nezávislého potvrdenia V3.
- Riadok v [EXPERIMENTY.md](EXPERIMENTY.md).

## 9. Kontroly pred registráciou

**Kontrola A (18. 12. 2026): schválené po oprave** — 1 blokér, 8 závažných, 10 menších; všetko opravené:

| nález | oprava |
|---|---|
| **B1** WF vo výnimke učil s dnom 50/rok (produkcia pri výnimke `--min-trades 20`) | `alt_job`: plán kroku 6 s `min_trades` pri `few_trades`; test `test_exception_wf_uses_floor_20` |
| Z1 „netestované“ pri X z hľadania A | víťaz kroku 4 podľa procesu (`hasX`) |
| Z2 agregát zakryje netestovaný scenár | netestované bunky mimo čitateľa aj menovateľa, počet pri výroku |
| Z3 výnimka chýba v mapách rokov a praktickej tabuľke | X a XC v potrebných rokoch L a trezoru aj v tabuľke; „neprípustné pravidlom“ pri A a C pod 50/rok |
| Z4 chýba C-H7, McNemar horizontov; rodina regresie | doplnené; rodina regresie 18 (§ 5.3) |
| Z5 regresia skreslená štrukturálnymi nulami | len prípustné bunky, horizonty nad minimom trezoru, značka separácie |
| Z6 chýba PF pred nákladmi | `ProfileWorld.gross_pf`, hrubý PF optima a kandidáta v B v úlohe, overení a reporte |
| Z7 odvodené TF bez korekcií | korekcia profilu a škálovaný efekt nákladu (§ 5.5); bunka C3 375/rok pre 3m; p10 a p90 |
| Z8 dymový beh bez kódu | stage `e3c_smoke` (`e3c.smoke_plan`), report `53_e3c_report.py e3c_smoke` |
| M1 T s dnom 150 aj pri šikmosti | dno podľa stavu 8b (⏳) |
| M2 počet nulových svetov | opravené (11 200) |
| M3, M10 bar 15 min, piatok 22–23 UTC | v zozname nepokrytých vlastností |
| M4 náklad zmes trhov, nemonotónny | C5 = citlivosť na úroveň nákladu (§ 1.1) |
| M5 overenie len MNQ a 1 profil | overenie aj na SYN-2,5/5/10 a PF na všetkých 4 profiloch (bez odchýlok) |
| M6 Markov s premenlivým p | test `test_markov_variable_p_keeps_mean` |
| M7 nadhodnotený interval na L | zapísané v § 5 |
| M8 MCSE, GARCH bez pravdy | MCSE v tabuľkách sily; „mŕtvi“ kandidáti pri GARCH z `truth.cand_net_B` |
| M9 prahy F1 natvrdo | čítajú sa zo 44_E5_VYBER.json |

Po opravách: overenie generátora bez odchýlok, testy 65/65, dymový beh `e3c_smoke` 311 úloh, 0 chýb, report platný.

**Kontrola B (18. 12. 2026): schválené po oprave** — overila opravy A (všetky správne; predvolené správanie
existujúcich stage bez zmeny), bez blokérov, 3 závažné a 11 menších; všetko opravené:

| nález | oprava |
|---|---|
| Z1 sila v osi L nemonotónna (WF prod: viac okien, dno v každom roku), izotonika ju zakryje | bez izotoniky, značka „nemonotónne“, rozklad zamietnutí po krokoch, kalendár primárne cez C a E, A popisne, bunky s väzbou na dno mimo regresie a dvojíc |
| Z2 „potrebné roky trezoru“ boli nepodmienená sila | podmienená sila trezoru (menovateľ = prešli 4–9) s CP, nepodmienená vedľa |
| Z3 praktická tabuľka bez TF | tabuľka podľa TF (posunutý rad C3, p50 stačí / nestačí) |
| m1 zastarané čísla | opravené (8 frekvencií, 3 200, 311 úloh, 375 v C-H4) |
| m2 asymptotický χ² pri malých počtoch | Monte Carlo presný permutačný test |
| m3 tabuľka C5 | opravený oddeľovač |
| m4 zhoda vzdialeností TF | pri zhode nižší TF |
| m5 korekcia 1h je šum | korekcia 1h = 0, rozdiel len ako kontrola šumu |
| m6 tiché vynechanie nákladu | „nedá sa odvodiť“ |
| m7 platnosť PF bez C5 čistá | C5 `cista` v kontrole PF optima v B |
| m8 test bez výhody triviálny | test nulového scenára s amplitúdou behu |
| m9 44_E5_VYBER.json mimo FROZEN | doplnený |
| m10 štrukturálne nuly v skupinách | bunky neprípustné pravidlom s 0 FP = netestované |
| m11 spoločný bootstrap A a X | vlastný prúd X (`[seed, 8]`) |

**Kontrola C (18. 12. 2026): schválené po oprave** — opravy A a B správne a úplné; izolácia, seedy, snapshot,
pokračovanie po prerušení a nemenný produkčný kód overené; 1 závažný a 7 menších, všetko opravené:

| nález | oprava |
|---|---|
| Z1 regresia X v osi L neodhadnuteľná (jedna frekvencia), pritom v rodine | X v osi L len mapou rokov; rodina 15; `logit_fit` vracia dôvod pri kolinearite, NaN či nekonečných chybách |
| m1 tabuľka podľa TF ticho nuluje náklad | priamy TF = nameraný efekt C5; inde a pri PF 2,00 značka „nedá sa odvodiť / nemerané“ |
| m2 rozklad zamietnutí zlúčený | po PF, aj pre výnimku |
| m3 „potvrdené“ len v JSON | stĺpec v tabuľke trezoru |
| m4 tichý chýbajúci riadok regresie | „neodhadnuteľné (dôvod)“ |
| m5 príkaz behu | v § 6 |
| m6 report nekontroluje commit | kontrola `git diff` reportu a metodiky voči commitu behu, commit vo výstupe |
| m7 odkaz v teste | § 1.3 |
