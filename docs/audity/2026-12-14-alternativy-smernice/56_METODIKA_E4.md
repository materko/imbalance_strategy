# 56 — Metodika E4: strata výhody pri výbere parametrov a korekcia odhadu PF (verzia 2, 19. 12. 2026)

**Stav:**
- Verzia 2 podľa schválenia z 19. 12. 2026 (bod 2). Verzia 1 je v histórii gitu.
- Beh až po kontrole A → B → C, registrácii metodiky, kódu (`tester/calibration/e4.py`) a analytického skriptu
  (`57_e4_report.py`) commitom, overení izolácie a seedov a dymovom behu. Potom sa spustí bez ďalšieho schválenia,
  ak odhad času ostane približne 5 h (§ 2.4).
- **E4 nič neschvaľuje a nemení.** Produkčné prahy, WF, trezor, stratégie, register ani hub sa nemenia. Závery idú
  len ako návrh do V3.

**Zmeny proti verzii 1:**
- Pribudli otázky Q3–Q8 zo schválenia: počet pokusov, počet parametrov, tvar optima, výber najlepšieho proti stabilnej
  oblasti, lepší výber bez straty ochrany a malé vzorky.
- PF 1,30 je nahradený PF 2,00. Pre 1,30 nie je kalibrovaná amplitúda a nová kalibrácia by bola zásah do generátora.
- GARCH vypadol. Korekcie prevádzajú PF na strednú hodnotu binárnym vzorcom, ktorý pri GARCH neplatí (§ 6).
- WF K8 sa v E4 nepočíta. Zapisuje sa produkčné WF s tvrdou aj diagnostickou stabilitou, preto sa dá vyhodnotiť
  aj proces A' z doplnku E3-C ([59](59_E3C_DOPLNOK.md)).

## 1. Otázky (vopred)

| | otázka zo schválenia | čo sa meria |
|---|---|---|
| Q1 | koľko skutočnej výhody strácame výberom parametrov | **strata výberom** = populačný PF optima v B − populačný PF kandidáta v B |
| Q2 | populačný PF optima, kandidáta a realizovaný PF | všetky tri na L, vo WF OOS a v B; **optimizmus** = realizovaný − populačný PF kandidáta; pre všetkých kandidátov, schválených A a A' |
| Q3 | vplyv počtu optimalizačných pokusov | rozpočet kroku 4: 50 / 200 (produkcia) / 800 epoch na tých istých svetoch |
| Q4 | vplyv počtu optimalizovaných parametrov | 2 / 3 / 5 (produkcia) parametrov; ostatné drží svet na optime |
| Q5 | široké a úzke optimum | `siroke` σ 0,30 (E3-C), `uzke` σ 0,15, `dvojvrchol` (druhý vrchol 0,85, σ 0,18) na tých istých udalostiach |
| Q6 | najlepší výsledok proti stabilnej oblasti | výbery z toho istého hľadania: `prod` (plató, produkcia), `best` (najnižšia strata), `smooth`, `top10` (§ 3.1) |
| Q7 | lepší výber kandidáta bez zníženia ochrany | víťaz Q6 podľa § 4.3 prejde celou cestou v potvrdzovacej sade proti produkcii: ochrana na PF 1,00, sila, strata výberom |
| Q8 | správanie pri 200–500 obchodoch | frekvencie 100 a 150 za rok, trezor ≈ 290 a 440 obchodov; všetky metriky Q1–Q7 a Q9 osobitne |
| Q9 | korekcie odhadu PF (pôvodné Q3) | K0–K5 a dve kombinácie (§ 3.2): skreslenie, RMSE, pokrytie 90 % intervalu |
| Q10 | dopad (pôvodné Q4) | podiel schválených s populačným PF v B < 1,10; realizovaný proti korigovanému PF; čo by to znamenalo pre `riskDollar` (len popis) |

**Hypotézy (len smer, nič sa nimi nerozhoduje):**
- H1: optimizmus na L je ≥ 0,05 PF pri N ≤ 1 000 (E2 a E3 dali ≈ 0,1).
- H2: strata výberom rastie pri užšom optime a klesá s počtom obchodov.
- H3: viac pokusov zvýši optimizmus na L, ale stratu výberom zníži len málo.

## 2. Svety a plán

### 2.1 Svet

- `ProfileWorld` E3-C (`tester/calibration/e3c.py`): profil 1h, binárna rodina, MNQ, nezávislé obchody.
  - Frekvencie z kalibrovaných `e3c_params.json`, amplitúdy E3-C pre PF optima 1,00 / 1,50 / 1,75 / 2,00.
  - Náklad 0,0329 R. Generátor ani kalibrácia sa nemenia.
- Rozšírenie `E4World` (`tester/calibration/e4.py`) mení len tvar g(x) a počet voľných parametrov, nie udalosti.
  - Optimum aj druhý vrchol sú pri tom istom seede totožné, takže tvary sú párové.
  - Druhý vrchol má výšku 0,85 a vzdialenosť 0,3–0,45 v každom parametri, rovnako ako v E2.
- Frekvencie 100 / 150 / 250 / 375 za rok dávajú N na L ≈ 340 / 510 / 850 / 1 280 a trezor ≈ 290 / 440 / 725 /
  1 095 obchodov (E3-C § 3 doplnku).

### 2.2 Výberová sada (stage `e4`, 16 920 úloh)

| časť | tvar | PF | frekvencia | variant | svety na bunku | úlohy |
|---|---|---|---|---|---|---|
| `main` | 3 | 1,00 / 1,50 / 1,75 / 2,00 | 100 / 150 / 250 / 375 | rozpočet 200, 5 parametrov, výber `prod` | 200 | 9 600 |
| `var` | 3 | 1,00 / 1,50 | 150 / 250 | `b50`, `b800`, `p2`, `p3` | 150 (prvé svety `main`) | 7 200 |
| `boot` (K5) | 3 | 1,50 / 1,75 | 250 | 30 bootstrapov hľadania | 20 (prvé svety `main`) | 120 |

- Každá úloha `main` a `var` zapíše výbery `prod`, `best`, `smooth` a `top10` z toho istého hľadania.
  - Pre každý výber: g, PF na L, populačný PF na L a v B.
  - Celú cestu (krok 5, WF, krok 9, trezor) ide len produkčný kandidát.
- PF 1,00 slúži na kontrolu ochrany a ako nulová referencia straty výberom.
- `p2` a `p3` hľadajú v prvých 2 alebo 3 parametroch mriežky (len, slopeLen, bodyMin). Ostatné drží svet na optime.
  - Je to najpriaznivejší prípad: pevné parametre sú správne.
  - Optimum je rovnaké ako pri 5 parametroch, takže strata výberom sa dá porovnať priamo.

### 2.3 Potvrdzovacia sada (stage `e4c`)

Spustí sa až po commite `57_E4_VYBER.json`, ktorý zapíše report výberovej sady (§ 4.3, § 4.4), s tým istým odtlačkom
kódu a vstupov. Plán závisí len od tohto súboru.

| časť | čo | tvar | PF | frekvencia | svety | úlohy |
|---|---|---|---|---|---|---|
| `conf` | potvrdenie korekcie | 3 | 1,50 / 1,75 / 2,00 | 150 / 250 / 375 | 200 | 5 400 |
| `selnull` | ochrana víťazného výberu a produkcie, párovo | 3 | 1,00 | 150 / 250 | 400 | 2 × 2 400 |
| `sel` | sila víťazného výberu; produkčný pár je `conf` na tých istých svetoch | 3 | 1,50 / 1,75 | 150 / 250 | 200 | 2 400 |

Časti `selnull` a `sel` sa plánujú len vtedy, keď výberová sada dá víťaza Q6. Inak má `e4c` 5 400 úloh.

### 2.4 Čas a seedy

- **Čas:** zmerané na dymových úlohách.
  - Úloha `main` trvá 2–4 s, `b800` 5–6 s a `boot` ≈ 60 s.
  - `e4` ≈ 52 000 s jadra, pri 7 procesoch ≈ 2,1 h.
  - `e4c` ≈ 1,3 h s víťazom výberu, 0,6 h bez neho.
  - Spolu ≈ 3,5 h.
  - Ak by beh vychádzal nad 8 h, preruší sa a ozvem sa.
- **Seedy:**
  - výberová sada: 4 700 000 + index PF · 20 000 + index frekvencie · 2 000 + svet (register `e4`
    4 700 000 – 4 799 999);
  - potvrdzovacia sada: to isté od 4 800 000 (register `e4c` 4 800 000 – 4 899 999);
  - dymové: 4 995 000 – 4 999 999.
  - Tvary, varianty a výbery majú ten istý seed sveta aj optimalizátora. Párovanie je zámerné (spoločné náhodné čísla).
  - Bloky 10 000 000+ ostávajú zapečatené.

## 3. Definície

### 3.1 Výbery kandidáta (Q6)

Všetky výbery pracujú s tým istým hľadaním (Optuna, produkčný plán, strata = −skóre najhoršieho roka L) a len
s použiteľnými epochami.
- `prod`: produkčný výber plató (`run_search(select="plateau")`).
- `best`: epocha s najnižšou stratou.
- `smooth`: epocha s najnižšou priemernou stratou epoch v okolí.
  - Okolie = RMS vzdialenosť voľných parametrov v [0, 1] ≤ 0,15, vrátane samej seba.
  - V okolí musia byť aspoň 3 epochy. Bez takej epochy nastupuje `prod`.
- `top10`: ťažisko 10 epoch s najnižšou stratou vo voľných parametroch, zaokrúhlené na mriežku.

### 3.2 Korekcie odhadu PF (Q9)

**Cieľ:** populačný čistý PF kandidáta v B (`truth_e2.B.pf`).

**Prevod PF ↔ stredná hodnota:** všetky odhady sa prevádzajú binárnym vzorcom sveta (RR 1,5, náklad c = 0,0329 R):
- p = PF(1 + c) / ((1,5 − c) + PF(1 + c));
- μ = 2,5 p − 1 − c;
- sd = 2,5 √(p(1 − p)).

**Interval:** pri každej korekcii μ̂ ± 1,645 se, prevedené späť na PF. Pri K4 sú hranice podmienené kvantily.

| kód | odhad μ̂ | se | vstup |
|---|---|---|---|
| K0 | realizovaný PF kandidáta na L | sd/√n_L | L |
| K0B | realizovaný PF v trezore B | sd/√n_B | B |
| K1 | K0 − se · E[max k N(0,1)], k = počet rôznych použiteľných konfigurácií hľadania (Blomova aproximácia) | ako K0 | L, hľadanie |
| K2 | empirický Bayes k susedom plató: w μ₀ + (1 − w) m̄; τ² = max(0, var(μ susedov a stredu) − priemer sd²/n); w = τ² / (τ² + se₀²) | √w · se₀ | L, susedia kroku 5 |
| K3 | PF OOS produkčného WF | sd/√n_OOS | WF OOS |
| K4 | podmienený mediánovo nestranný odhad z trezoru pri výbere t ≥ t_req: θ rieši F_θ(t_obs) = 0,5, kde F_θ(t) = [Φ(t − θ) − Φ(a − θ)] / [1 − Φ(a − θ)], a = min(t_req, t_obs − 10⁻⁶), t_obs = μ̂_B / se_B; μ = θ · se_B | hranice F_θ = 0,95 a 0,05 | B, t_req |
| K3 + K4 | priemer K3 a K4 s váhami 1/se² (se K4 = šírka intervalu / 3,29) | 1/√(Σ váh) | WF, B |
| K2 + K4 | to isté s K2 | 1/√(Σ váh) | L, B |
| K5 | K0 − optimizmus bootstrapu. Optimizmus = priemer cez 30 bootstrapov dní L: PF víťaza na bootstrape − jeho PF na L | len popis (bez intervalu) | L, 30 hľadaní |

K5 má len 120 svetov bez podmienky schválenia. Do výberu korekcie preto nevstupuje, hlási sa len popisne (skreslenie
a RMSE proti pravde).

## 4. Metriky a rozhodovacie pravidlá

### 4.1 Q1, Q2, Q5, Q8 (popisné)

- **Bunka:** tvar × PF × frekvencia v časti `main`.
- **Metriky:**
  - podiel svetov s kandidátom;
  - medián a priemer populačného PF optima a kandidáta v B, pred aj po nákladoch;
  - strata výberom;
  - realizovaný PF na L, vo WF OOS a v B;
  - optimizmus na L, vo WF OOS a v B.
- **Intervaly:** 95 % bootstrap intervaly priemeru cez svety (2 000 opakovaní, pevný seed 20261219).
- **Skupiny:** všetci kandidáti, schválení A (produkcia) a schválení A' (produkcia so stabilitou ako diagnostikou).
- **Párové porovnania** na tých istých svetoch: tvary proti `siroke`, frekvencie proti 375.
- **Sila A a A'** sa hlási ako kontrola zhody s E3-C.

### 4.2 Q3, Q4 (párovo)

- **Páry:** variant proti `main` na tom istom svete a tvare (prvých 150 svetov bunky).
- **Rozdiely:**
  - strata výberom;
  - optimizmus na L;
  - populačný PF kandidáta v B;
  - sila A (McNemar).
- **Hlásenie:** priemer rozdielu, 95 % párový bootstrap interval a významnosť s Bonferronim cez 4 varianty
  × 12 buniek (0,05/48).

### 4.3 Q6, Q7 — výber víťaza (výberová sada)

**Rozdiel:** pre výber S ∈ {`best`, `smooth`, `top10`} a svet `main` s PF ≥ 1,50 a s oboma kandidátmi
D = populačný PF v B kandidáta S − populačný PF v B kandidáta `prod`.

**Výber je prípustný, ak platí všetko:**
1. priemer D cez 36 buniek (tvar × PF × frekvencia, každý svet rovnakou váhou) ≥ 0,01;
2. dolná hranica 95 % bootstrapu je > 0 (prevzorkovanie svetov v rámci buniek);
3. v žiadnej bunke nie je priemer D významne záporný (párový t-test, jednostranne 0,05/36).

**Víťaz:**
- Víťaz je prípustný výber s najväčším priemerom D.
- Bez prípustného výberu sa Q7 končí odpoveďou „lepší výber sa nenašiel“ a `e4c` nemá časti `selnull` a `sel`.

**Potvrdenie víťaza (potvrdzovacia sada) — odporúčanie do V3 len vtedy, keď platí všetko:**
1. **Ochrana:**
   - v každej zo 6 nulových buniek `selnull` je horná Clopper–Pearson hranica podielu schválených < 1 %
     (0 schválení zo 400 dá 0,92 %);
   - podiel schválených s populačným PF v B ≤ 1,00 sa hlási aj vo výkonových bunkách.
2. **Sila:** v žiadnej z 12 buniek `sel` nie je sila víťaza významne nižšia ako produkcia (McNemar, 0,05/12)
   a súhrnný rozdiel sily je ≥ 0.
3. **Strata výberom:** priemer D v potvrdzovacej sade má dolnú 95 % hranicu > 0.

Inak sa výsledok hlási ako „nepotvrdené“ a výber sa neodporúča.

### 4.4 Q9 — výber korekcie (výberová sada) a potvrdenie

**Prípustné bunky:** bunky `main` (tvar × PF 1,50 / 1,75 / 2,00 × frekvencia) s ≥ 60 schválenými A. V menej
početnej bunke sa korekcia hlási, ale bunka nerozhoduje.

**V každej prípustnej bunke sa počíta:**
- skreslenie (priemer odhad − pravda, v PF);
- RMSE;
- pokrytie 90 % intervalu s Clopper–Pearson intervalom.

**Prípustná korekcia** má v každej prípustnej bunke |skreslenie| ≤ 0,02 PF a pokrytie 85–95 % (bodovo).

**Víťaz:**
- Víťaz je prípustná korekcia s najnižším priemerom RMSE cez prípustné bunky.
- Pri menej ako 3 prípustných bunkách je výsledok „nerozhodnuté“ a víťaz nie je.

**Potvrdenie:** víťaz bez zmeny musí na časti `conf` splniť tie isté podmienky v každej prípustnej bunke. Inak
„nepotvrdené“ a žiadna korekcia sa neodporúča.

**Popisne bez rozhodovania:** korekcie pre schválených A' a pre všetkých kandidátov a K5.

### 4.5 Q10 a ochrana

- **Q10:** podiel schválených A s populačným PF v B < 1,10 a < 1,00 po bunkách.
  - Pomer realizovaného a populačného očakávaného R na obchod.
  - Pomer realizovaného a korigovaného (víťaz Q9) R na obchod.
- **Popis pre `riskDollar`:** pri pevnom riziku na obchod znamená pomer r < 1, že očakávaný zisk je r-krát nižší,
  ako ukazuje trezor. Nič sa nemení.
- **Ochrana:** podiel schválených A na PF 1,00 po bunkách s CP intervalom. Očakáva sa zhoda s E3-C (0 FP).
  E4 nič neschvaľuje.

### 4.6 Zápis výberu

- Report výberovej sady zapíše `57_E4_VYBER.json`:
  - víťaza Q6 a Q9 (alebo `null`) s dôvodmi;
  - odtlačok kódu a sha vstupov z riadkov.
- Súbor sa commitne pred `e4c`.
- Report odmietne riadky iného kódu, chyby nad 0,1 % plánu, nezhodu plánu, prerušenie a zmenu reportu alebo
  metodiky od commitu behu.

## 5. Izolácia a reprodukovateľnosť

- **Izolácia:** stage `e4` a `e4c` sú izolované (worktree, commitnutá metodika, `tester/calibration` a report).
  - Snapshot vstupov so sha: `vaults.json`, `e3c_params.json`, `e3c_profiles.json`.
  - Odtlačok kódu v každom riadku.
- **Seedy:** predštartová kontrola registra seedov. Prekrytie s inou fázou beh zastaví.
- **Dymový beh:** `e4_smoke`, 153 úloh, seedy 4 995 000+.
  - Obsahuje každú časť, tvar, PF, frekvenciu, variant a výber vrátane potvrdzovacej časti s výberom `smooth`.
  - Testuje beh aj bránu reportu.
- **Bez zmeny pre staršie experimenty:**
  - `alternatives.alt_job` dostal tri voliteľné argumenty (`space`, `search_hook`, `select_fn`). Bez nich je beh
    totožný s doterajším.
  - `ProfileWorld` sa nemení.

## 6. Čo E4 nemeria a návrhy samostatných experimentov

**Nemeria:**
- **Viac ako 5 parametrov a korelované parametre:** generátor má 5 rozmerov s nezávislým tvarom. Návrh: rozšírenie
  generátora o 8 rozmerov a o tvar s koreláciou parametrov (samostatný experiment).
- **GARCH a režimy:** korekcie stoja na binárnom prevode. Návrh: K4 a K3 s empirickým rozptylom na GARCH svetoch
  (samostatne).
- **Výber naprieč hypotézami jedného autora:** to je rodina E1R.
- **Reálny tvar optima stratégií:** E4 dáva tri tvary ako citlivosť. Návrh: odhad plochosti optima z hotových
  hľadaní registra, len čítanie existujúcich behov a bez trezoru.
- **Nesprávne pevné parametre pri `p2` a `p3`:** E4 meria najpriaznivejší prípad. Pevné parametre mimo optima by
  znížili optimum aj PF kandidáta.

**Väzby:**
- na E3-C (profily, N) a doplnok E3-C (A');
- výsledok Q8 a Q9 vstupuje do návrhu validácie 200–500 obchodov ([55](55_NAVRH_VALIDACIA_200_500.md)).
