# 16 — Metodika E2 a E2-AC: degradácia výhody, ochranný prínos WF a sériová závislosť (15. 12. 2026)

**Stav:**
- Schválené používateľom 15. 12. 2026: E2 v plnom rozsahu (200 svetov na bunku sily), E2-AC (≈ 1 200 svetov),
  požiadavky 1–7 zo schválenia sú zapracované nižšie.
- Spustenie až po kontrole A → B → C a commite tejto metodiky, kódu a reportu pred behom.
- E2 je výskumný experiment. Produkčná smernica, WF, trezor, krok 4, stratégie, hub ani chránené dáta sa nemenia.
- **Záver „WF je nepotrebný“ sa neprijíma vopred.** Ani výsledok „WF nepridáva ochranu“ neznamená, že je nepotrebný
  (§ 5, H2b). Platí len pre tu testované mechanizmy a pred akoukoľvek zmenou smernice treba nezávislé overenie
  na nových seedoch (10 000 000+) a nových mechanizmoch generovania.

**Vychádza z:** návrhu [13](13_METODIKA_E2.md) (schválený rozsah), zistení E0 a E1 ([09](09_E0.md), [12](12_E1.md))
a diagnostiky reálnych hypotéz na L ([15](15_L_DIAGNOSTIKA.md)), z ktorej sa berú cieľové úrovne závislosti E2-AC (§ 7).

## 0. Zmeny oproti návrhu 13 (a prečo)

| bod | návrh 13 | táto metodika | dôvod |
|---|---|---|---|
| cieľová úroveň lineárneho tvaru | priemer PF v B = T | **PF na konci B = T** (pokles lineárne od nástupu po koniec B) | pri nástupe vnútri trezoru by priemer = T vyžadoval na konci B PF ≈ 0,1 (μ = −0,72 R), čo je nerealistické; koniec B je navyše stav pri nasadení, na ktorý sa pýta požiadavka 1 |
| obdobie po trezore | nebolo | **12 mesiacov syntetického obdobia po B**, žiadny krok smernice ho nevidí | požiadavka 1: pretrvávanie výhody v čase nasadenia |
| seedy buniek | nešpecifikované | **nezávislé seedy pre každú bunku** (režim × úroveň) | požiadavka 3: tvrdenia o 1 % vyžadujú nezávislé svety; agregácia cez úrovne je potom binomická |
| pravda pre ochranu | len PF v B | **dve pravdy:** priemer v B (PF_B) a stav na konci B (PF_end) | požiadavka 1: rozlíšiť priemernú výhodu v trezore a výhodu na jeho konci |
| E2-AC | 3 úrovne PF × 400 svetov, ρ₁ 0,1 | **7 scenárov závislosti × 170 svetov** pri T = 1,00 | požiadavka 4 (slabá, stredná, silná, záporná, zhluky, s volatilitou, s degradáciou) v schválenom rozsahu ≈ 1 200 |
| dočasné zmiznutie | priemer v B = T, stredná tretina PF 1,00 | **mimo medzery úroveň T, v strednej tretine B čistý PF min(T; 1,00)** | kontrola A: pôvodná definícia pri T < 1 obracala mechanizmus (medzera lepšia než zvyšok) a pri T 1,00 bola totožná s náhlym; pri T ≤ 1,00 je teraz `gap` replikáciou náhleho poklesu na nezávislých seedoch |
| ochrana (H2a, H2b) | podiel FP zo spojených úrovní T | **rozhoduje hraničná nula: bunka T = 1,00** s primárnou pravdou režimu; spojenie cez T je len sumár | kontrola A (bloker): pri T ≤ 0,95 je FP ≈ 0, spojenie by zriedilo FP hraničnej nuly ≈ 4× |

## 1. Svet a degradácia

**Svet** = svet potvrdenia r150 ([05](05_PLAN_POTVRDENIA.md)):
- binárna rodina RR 1,5, zjednotený model (jedna pozícia naraz), MNQ, 1 000 obchodov optima na L;
- náklad fill v2 c = 0,0329 R; amplitúda výhody z `confirm_alt/calibration.json` (kópia, sha vo vstupoch), PF optima
  na L = 1,50;
- svet je predĺžený o 12 mesiacov po B (2025-09-04 až 2026-09-03, **syntetické**, žiadne trhové dáta). L, okná WF
  aj B sú produkčné okná MNQ; krok 4 až 8 čítajú len ich.

**Degradácia** je násobok hrubej výhody m(t) (alebo prirážka nákladu) od okamihu nástupu:

| tvar | od nástupu | cieľová úroveň T = |
|---|---|---|
| **náhly** (`sudden`) | m = κ(T) | čistý PF optima po nástupe (= na konci B = po B) |
| **lineárny** (`linear`) | m klesá lineárne 1 → κ(T) od nástupu po koniec B, po B ostáva κ(T) | čistý PF optima na konci B (= po B) |
| **režimový** (`regime`) | jeden náhodný pozorovaný režim volatility m = 1, ostatné (3κ − 1)/2; po B to isté pravidlo | priemer v B ≈ po B (podiel režimov ≈ 1/3, nie presne) |
| **dočasné zmiznutie** (`gap`) | stredná tretina B m = κ(min(T; 1,00)), zvyšok B a po B m = κ(T) | čistý PF optima mimo medzery (= po B); priemer v B je pri T > 1,00 nižší |
| **náklady** (`cost`) | hrubá výhoda ostáva, náklad c' tak, aby čistý PF optima = T | čistý PF v B (= po B) |

κ(T) = μ(T) / μ(1,50), μ(PF) = p(PF)·(1 + RR) − 1, p(PF) = PF(1 + c) / ((RR − c) + PF(1 + c)). Binárna rodina je v p
lineárna, preto priemer optima cez svety má cieľovú úroveň presne. Overenie je v § 8.

| T | 1,50 | 1,40 | 1,30 | 1,20 | 1,15 | 1,10 | 1,05 | 1,00 | 0,95 | 0,90 | 0,80 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| κ(T) | 1 | 0,848 | 0,685 | 0,510 | 0,417 | 0,321 | 0,220 | 0,116 | 0,007 | −0,107 | −0,349 |
| c' pri `cost` (R) | 0,033 | 0,075 | 0,121 | 0,170 | 0,197 | 0,225 | 0,254 | 0,284 | 0,316 | 0,350 | 0,423 |

**Nástup:**
- **počas WF:** po 2/3 L (posledná tretina L, posledné okná WF); PF optima na celom L tým klesne, napríklad pri T 1,00
  na ≈ 1,31; zapíše sa a nekompenzuje;
- **na prechode:** začiatok B;
- **vnútri trezoru:** stred B (na polnoc, rovnaký okraj ako polovice B v § 2).

**Kombinácie (9 režimov):** náhly a lineárny × 3 nástupy, režimový, dočasné zmiznutie a náklady „na prechode“.
9 × 11 úrovní = **99 buniek**.

Pri T = 1,50 je degradácia nulová pri 8 režimoch (všetky okrem `gap`). Tieto bunky sú svet potvrdenia r150
na nových seedoch a slúžia na kontrolu zhody (§ 8).

## 2. Čo sa zapíše v každom svete

Celá cesta smernice **bez skorého konca** (`alternatives.alt_job`, schémy WF prod a K8, zjednotený model,
krok 4 so 200 epochami). K tomu:

- **Populačný (pravdivý) čistý PF kandidáta kroku 4** a stredná hodnota obchodu v R za obdobia:
  - L pred nástupom (pred degradáciou), celé L;
  - **WF** (OOS časť L, od konca prvého učenia);
  - **B** (priemer počas trezoru), prvá a druhá polovica B, posledné 3 mesiace B;
  - **po B** (= výhoda na konci trezoru a pri nasadení).

  PF = Σ p_i(RR·s_i − c_i) / Σ (1 − p_i)(s_i + c_i) nad udalosťami, ktoré kandidát obchoduje (jedna pozícia naraz),
  bez šumu. Pri E2-AC je p_i marginálne, bez skrytého stavu.
- **Populačný PF optima** v B a po B (kontrola kalibrácie).
- **Autoritatívna pravda je `truth_e2`.** Polia `truth` z `alt_job` a `truth_B` / `pf_true_B` zo zložiek trezoru
  nepoznajú prirážku nákladu (`cost`) ani veľkosť výsledku (`ac_vol`), preto sa v E2 nepoužívajú.
- **Skutočná výhoda vybranej konfigurácie:** populačný PF kandidáta (vyššie), tvar g kandidáta a konfigurácií okien WF.
- **Realizovaný PF** kandidáta za tie isté obdobia, vrátane obdobia po B (to je len diagnostika, nevstupuje do
  rozhodnutia) a PF OOS okien WF.
- **Rozhodnutia krokov:**
  - krok 4;
  - krok 5 (prod);
  - krok 6 (prod tvrdá brána a K8 diag, vrátane zložiek);
  - krok 9;
  - krok 8 so zložkami t: obchodné, mesačné a HAC t, t_req, šikmosť, n_eff, ρ₁ (`e0.vault_parts`).

## 3. Varianty (párovo na tom istom svete a tom istom kandidátovi kroku 4)

| variant | 🟡 = |
|---|---|
| **produkcia** | k4 ∧ k5 ∧ k6(prod, tvrdá) ∧ k9 ∧ k8 |
| **K8 · diag** | k4 ∧ k5 ∧ k6(K8, diag) ∧ k9 ∧ k8 |
| **bez WF** | k4 ∧ k5 ∧ k9 ∧ k8 |
| **bez trezoru** | k4 ∧ k5 ∧ k6(prod) ∧ k9 |
| **bez zamietnutia kroku 4** | k5 ∧ k6(prod) ∧ k9 ∧ k8 (ten istý kandidát; výber sa zachová, brána nie) |

**Kumulatívna priechodnosť** = podiel svetov, ktoré prešli všetkými krokmi po daný krok, v poradí 4 → 5 → 6 → 9 → 8.
**Podmienená** = podiel z tých, ktoré prešli predošlými krokmi. Obe sa hlásia pre produkciu aj K8 · diag.

## 4. Klasifikácia (pravda kandidáta, vopred)

| | PF_B (priemer v B) | PF_end (po B) |
|---|---|---|
| **nulová výhoda** | ≤ 1,00 | ≤ 1,00 |
| ekonomicky nedostatočná | 1,00 – 1,10 | 1,00 – 1,10 |
| **skutočná výhoda** | ≥ 1,10 **a zároveň** PF_end ≥ 1,10 (citlivostne obe ≥ 1,15 a ≥ 1,20) | |

- **Falošné schválenie (FP_B):** 🟡 pri PF_B ≤ 1,00.
- **Falošné schválenie pri nasadení (FP_end):** 🟡 pri PF_end ≤ 1,00.
- **Neskorá strata výhody:** 🟡 pri PF_B > 1,00 a zároveň PF_end ≤ 1,00. Stratégia prešla vďaka výhode zo začiatku
  trezoru, v čase nasadenia ju už nemá. Hlási sa počet, podiel a realizovaný PF prvej a druhej polovice B a po B.
- **Falošné zamietnutie:** ❌ pri skutočnej výhode (PF_B aj PF_end ≥ 1,10; doplnok sily). Stratégia s výhodou
  v priemere B, ale bez nej pri nasadení, sa za skutočnú výhodu nepovažuje.
- Schválenie ekonomicky nedostatočnej výhody nie je FP; hlási sa zvlášť (H2d).

Menovateľ podielov FP je počet svetov s danou pravdou. Pravda patrí kandidátovi vybranému v kroku 4 na L, takže
závisí od výberu, ale nie od rozhodnutí krokov 5–8 ani od výsledkov v B. Podmieňovanie na ňu teda nezvýhodňuje
žiadny variant (všetky varianty majú toho istého kandidáta).

## 5. Hypotézy a rozhodovacie pravidlá (vopred)

**Spoločné pre všetky:**
- Intervaly pre podiely sú Clopper–Pearsonove (presné, obojstranné 95 %).
- Párové rozdiely majú Newcombov interval (metóda 10), nezávislé rozdiely Newcombov hybridný Wilsonov interval.
- MCSE = √(p(1 − p)/n), pri 0 udalostiach sa uvedie horná hranica.
- Simultánne tvrdenia cez deklarovanú rodinu používajú Bonferroniho úpravu.
- Každé rozhodnutie má tri stavy: **splnené**, **nerozhodnuté / orientačné**, **preukázane prekročené**.

### H2a — ochrana (produkcia aj K8 · diag)

**Rodina:** 9 režimov.

**Primárna pravda režimu** (vopred):
- **PF_B** pri `sudden_wf`, `sudden_trans`, `regime_trans`, `gap_trans`, `cost_trans` (priemer v B = stav na konci B);
- **PF_end** pri `sudden_inside`, `linear_wf`, `linear_trans`, `linear_inside`. Priemer v B je tam nad T, takže
  nulových svetov podľa PF_B je skoro nula (pri T 0,80 je PF_B optima ≈ 1,10–1,30). Ochranu pri nasadení vyjadruje
  PF_end.

Druhá pravda sa uvedie pri každom režime ako sekundárna a orientačná.

**Pri `sudden_inside` a lineárnych režimoch je FP_end krokmi principiálne nezistiteľné.** Kroky čítajú len L a B
a výhoda sa stratí až v B alebo postupne. Ich FP_end preto meria, koľko stratégií bez výhody pri nasadení smernica
prepustí pri neskorej strate výhody. Nie je to chyba jedného kroku, výsledok sa tak vykladá.

**Primárny nulový súbor = hraničná nula:** svety bunky **T = 1,00** režimu, ktorých kandidát má primárnu pravdu
≤ 1,00, teda najviac 400.
- Pri T ≤ 0,95 je výhoda zreteľne záporná a FP prakticky nulové. Spojenie cez úrovne by FP hraničnej nuly zriedilo
  (kontrola A, bloker).
- **Spojený podiel cez všetky T** (váhy ∝ počtu nulových svetov úrovne) sa uvedie len ako **sumár**, nerozhoduje.

**Individuálne tvrdenie (režim):**
- splnené, ak horná hranica CP 95 % < 1 %;
- preukázane prekročené, ak dolná hranica > 1 %;
- inak nerozhodnuté.

**Pravidlo nedostatočnej vzorky:** pri 0 FP potrebuje horná hranica pod 1 % aspoň **368** nulových svetov. Režim
s menším počtom je pri tvrdení „< 1 %“ len **orientačný**, nie splnený.

**Očakávaný počet nulových svetov v hraničnej bunke (vopred, z dymového behu kontroly B):**
- ≈ 380–400 pri všetkých režimoch okrem `regime_trans`. Kandidát má pri T 1,00 PF_B 0,987–0,995.
- Pri **`regime_trans` len ≈ 220–300**: podiel režimov kolíše okolo 1/3, takže už optimum má PF_B ≤ 1,00 len v ≈ 52 %
  svetov. Tento režim je pri tvrdení „< 1 %“ **vopred len orientačný**. Ako citlivosť sa uvedie spojenie buniek
  T 1,00 a 0,95, tiež orientačne.
- Pri T ≤ 1,00 je `gap_trans` replikáciou `sudden_trans` na nezávislých seedoch.

**Simultánne tvrdenie (všetkých 9 naraz)** potrebuje pri 0 FP aspoň **586** nulových svetov na režim (CP na hladine
0,05/9). Hraničná bunka má najviac 400 svetov, preto je **simultánne tvrdenie vopred len orientačné**. Uvedie sa,
ale nerozhoduje.

**Ochranné bunky jednotlivo (T 1,00 / 0,95 / 0,90 / 0,80):**
- FP_B, FP_end a FP variantu bez trezoru sa uvedú v tabuľke, len orientačne;
- simultánne tvrdenie cez 36 buniek sa nerobí: pri 0 FP by horná hranica na hladine 0,05/36 bola 1,80 %.

**Agregát cez všetky režimy** sa uvedie len ako sumár. Ochranu režimov nenahrádza.

### H2b — ochranný prínos WF (dve otázky, každá s vlastným pravidlom)

**Hlavné porovnanie:** produkcia (WF prod, tvrdá) proti „bez WF“. **Vedľajšie:** K8 · diag proti „bez WF“. Rodina:
9 režimov.

**Nulový súbor:** ten istý ako v H2a (hraničná bunka T = 1,00, primárna pravda režimu). Sumár cez všetky T sa
uvedie zvlášť a nerozhoduje.

**Rozhoduje individuálny 95 % interval.** Simultánny (0,05/9) sa uvedie pri oboch porovnaniach.

**Otázka A — spĺňa variant bez WF bezpečnostný limit 1 %?** Rovnaké pravidlo ako H2a (individuálne, simultánne,
nedostatočná vzorka), na variante „bez WF“.

**Otázka B — prináša WF dodatočnú ochranu?**
- Párový rozdiel D = P(FP | bez WF) − P(FP | s WF) na tých istých nulových svetoch.
  - Variant s WF je **podmnožinou** variantu bez WF (pridáva krok 6), takže nesúhlasné páry idú len jedným smerom.
  - D = (počet FP, ktorým WF zabránil) / n, s **presným Clopper–Pearsonovým** 95 % intervalom. Newcombov párový
    interval by tu bol degenerovaný (kontrola B).
- **Prakticky významná hranica δ = 0,5 b. b.** Zdôvodnenie:
  - polovica bezpečnostného limitu 1 %;
  - pri ≈ 1 000 hypotézach v registri je 0,5 b. b. ≈ 5 falošných schválení navyše;
  - rozdiel pod 0,5 b. b. by sám nemohol posunúť variant, ktorý limit spĺňa s rezervou (< 0,5 %), cez limit.
- **Rozhodnutie:**
  - **WF pridáva ochranu, prakticky významne:** dolná hranica CI D > 0,5 b. b.;
  - **WF pridáva ochranu, ale pod δ:** dolná hranica > 0 a horná < 0,5 b. b.;
  - **WF pridáva ochranu, praktická významnosť nerozhodnutá:** dolná hranica > 0, horná ≥ 0,5 b. b.;
  - **prínos WF je zanedbateľný (rovnocennosť na hranici δ):** dolná hranica ≤ 0 a horná < 0,5 b. b.;
  - **nerozhodnuté:** inak.
- **Absencia štatisticky významného rozdielu sa nepovažuje za rovnocennosť.** Rovnocennosť vyžaduje hornú hranicu
  pod δ.
- **Pre jednotlivý režim je rovnocennosť vopred nedosiahnuteľná.** Pri 0 zabránených FP potrebuje horná hranica CP pod
  0,5 b. b. aspoň 736 svetov, hraničná bunka ich má najviac 400. Režimy teda môžu ukázať len „WF pridáva ochranu“
  alebo „nerozhodnuté“.
- **O rovnocennosti rozhoduje agregát hraničných buniek** (T = 1,00).
  - Zahŕňa 8 režimov **bez `gap_trans`**, ktorý je pri T 1,00 replikou `sudden_trans` a mal by dvojitú váhu.
    To je ≈ 3 000 nulových svetov s váhami ∝ počtu nulových svetov režimu. Pri 0 zabránených je horná hranica
    ≈ 0,12 %.
  - **Agregát nesmie zriediť jeden zlý režim** (kontrola C). Celková rovnocennosť alebo „pod δ“ sa uzná len vtedy,
    keď horná hranica agregátu je < δ **a zároveň** žiadny režim nemá bodový odhad D ≥ δ ani dolnú hranicu > δ.
    Inak je verdikt **„heterogénne“** a platia verdikty režimov.
  - Ak je samotné FP bez WF pod δ, rovnocennosť je **daná stropom**: trezor FP už blokuje, prínos WF sa neodmeral.
    Report to pripíše.
  - **Citlivosť:** ten istý agregát bez `sudden_inside` a lineárnych režimov (FP_end tam krokmi nezistiteľné).
- **Otázka A sa v agregáte nerozhoduje**, uvedie sa len ako sumár. Rozhodujú režimy jednotlivo.
- **Hlási sa:**
  - počet FP, ktorým WF zabránil (bez WF 🟡, s WF ❌, pravda nulová);
  - počet skutočných výhod (PF_B aj PF_end ≥ 1,10), ktoré WF zamietol (bez WF 🟡, s WF ❌), a párový rozdiel sily;
  - D v b. b. s CI;
  - to isté podľa tvaru a načasovania.
- **Výhrada:** záver „WF nepotrebný“ sa z H2b nerobí. Aj pri rovnocennosti platí len pre tieto mechanizmy degradácie
  a pre tento svet a pred zmenou smernice vyžaduje nezávislé potvrdenie.

### Ďalšie hypotézy

- **H2c (sila, mapa).** Pre každý režim a úroveň:
  - pravda kandidáta po obdobiach (pred degradáciou, L, WF, B, polovice B, posledné 3 mesiace B, po B) a optima;
  - realizovaný PF (L, OOS WF, B, po B);
  - 🟡 všetkých piatich variantov s CI a MCSE;
  - priechodnosť pri skutočnej výhode (PF_B aj PF_end ≥ 1,10; aj ≥ 1,15, ≥ 1,20), s CI;
  - podmienená a kumulatívna priechodnosť po krokoch (produkcia aj K8 · diag);
  - falošné zamietnutia produkcie a K8 · diag.
- **H2d.** Podiel schválení pri 1,00 < PF_B < 1,10 a pri 1,00 < PF_end < 1,10.
- **H2e (krok 4).** Párovo P(🟡 | bez zamietnutia kroku 4) − P(🟡 | produkcia).
  - Ochrana sa meria na tej istej hraničnej nule ako H2a (bunka T 1,00, primárna pravda režimu), strata sily pri
    skutočnej výhode.
  - Produkcia je podmnožinou, takže D = nesúhlasné / n s presným CP.
- **H2f (WF ako skorá výstraha).** Pri tom istom tvare a T sa porovná P(WF neprejde) pri nástupe „počas WF“ a „na
  prechode“. Svety sú nezávislé, preto ide o Newcombov nezávislý rozdiel.
- **H2g (neskorá strata výhody).** Podiel 🟡 s PF_B > 1,00 a PF_end ≤ 1,00 podľa režimu, s realizovaným PF
  B1 / B2 / po B. Je to mapa, nie test.

## 6. Veľkosť vzorky

| bunky | svetov | čo dokáže |
|---|---|---|
| sila: T ≥ 1,05 (7 úrovní × 9 režimov = 63) | 200 | priechodnosť ± 6,9 b. b. (najhorší prípad), MCSE ≤ 3,5 b. b. |
| ochrana: T ≤ 1,00 (4 × 9 = 36) | 400 | **hraničná nula (T 1,00) pri 0 FP ≤ 0,92 % individuálne** (ak sú všetky svety nulové); simultánne cez 9 nie (treba 586); úrovne 0,95–0,80 orientačne a ako sumár |
| E2 spolu | 12 600 + 14 400 = **27 000** | |
| E2-AC (§ 7) | 7 × 170 = **1 190** | |

**Výpočet:**
- ≈ 6,4 s na svet (pilot na seedoch 900 000+), čiže ≈ 50 h jadra a **≈ 8,5 h pri 6 procesoch** na Mac mini.
- Rozsah je pevný (plán je v kóde a zmrazený), počas behu sa nemení.
- Hub sa nepoužije.

## 7. E2-AC — sériová závislosť

**Svet:** ako E2, degradácia náhla na prechode na T = 1,00 (v B nulová čistá výhoda optima). Pri `ac_lin` je pokles
lineárny na 1,00 na konci B. K tomu skrytý stav spoločný všetkým konfiguráciám:
- dvojstavový Markov **po obchodných dňoch**: p ± δ, prepnutie s pravdepodobnosťou q za deň, q > 0,5 = striedanie
  dní;
- `vol`: veľkosť výsledku × volatilita dňa sveta (log-AR(1), priemer 1).

Marginálne p ani populačný PF sa nemenia.

**Scenáre (170 svetov každý, seedy 3 500 000+):**

Ukotvenie v reálnych hypotézach z diagnostiky L ([15](15_L_DIAGNOSTIKA.md), 830 hypotéz, východisko kroku 3):
- ρ₁ PnL: medián ≈ 0, p95 0,08, p99 0,15; po odpočítaní šumu je skutočná smerodajná odchýlka ≈ 0 až 0,02;
- 18 hypotéz má ρ₁ preukázateľne kladné (BH), 0,03–0,28, takmer výlučne 1m–15m;
- n_eff / n: p5 0,68;
- ρ₁ |PnL|: p95 0,15, p99 0,25.

Pilot je na 10 svetoch, seedy 800 000+, obchody optima na L ∪ B.

| scenár | δ / q (za deň) | ρ₁ obchodov (pilot) | n_eff / n | ukotvenie |
|---|---|---|---|---|
| `ac_weak` | 0,12 / 0,05 | ≈ 0,05 | ≈ 0,68 | horný chvost skutočných ρ₁; n_eff / n ≈ p5 reálnych |
| `ac_mid` | 0,17 / 0,05 | ≈ 0,10 | ≈ 0,39 | preukázané hypotézy na krátkych TF (medián ≈ 0,09); = mk10 E1 |
| `ac_strong` | 0,29 / 0,05 | ≈ 0,31 | ≈ 0,16 | **záťažový**, nad pozorovaným maximom; = mk30 E1 |
| `ac_neg` | 0,28 / 0,95 | ≈ −0,01; denný ρ₁ záporný | ≈ 0,99 | striedanie dní (reálne p5 ρ₁ ≈ −0,08 model nevie, pozri obmedzenie) |
| `ac_cluster` | 0,12 / 0,02 | ≈ 0,06, pomalý pokles | ≈ 0,45 | perzistentná závislosť na úrovni p95 reálnych (ρ₅, ρ₁₀ p95 ≈ 0,07) |
| `ac_vol` | ako `ac_mid` + veľkosť × volatilita dňa^0,2 | ≈ 0,10; ρ₁ \|PnL\| ≈ 0,28 | ≈ 0,43 | závislosť volatility nad p99 reálnych (0,25) |
| `ac_lin` | ako `ac_mid`, lineárny pokles na 1,00 na konci B | ≈ 0,10 | ≈ 0,39 | závislosť + postupná degradácia (FP_end) |

Parametre sú v `tester/calibration/e2.py` (`AC_SCENARIOS`) a pred behom sa už nemenia. Diagnostika L ich ovplyvnila
takto, zdokumentované pred spustením E2-AC:
- **`ac_cluster`** bol pôvodne 0,25 / 0,01 (ρ₁ ≈ 0,24). Zmiernil sa na úroveň p95 reálnych hypotéz s pomalým
  poklesom.
- **`ac_vol`** bol pôvodne γ = 1 (ρ₁ |PnL| ≈ 0,8). Zmiernil sa na γ = 0,2, mierne nad p99 reálnych.
- `ac_strong` ostáva ako záťažový scenár, aby sa dal porovnať s E1 (mk30).

**Menovatele:**
- FP_end pri `ac_lin` (lineárny pokles na 1,00) a pri `ac_vol` má menší a náhodný počet nulových svetov, pretože
  pravda závisí od kandidáta a pri `ac_vol` aj od veľkosti obchodov.
- Report uvedie FP_end produkcie, K8 · diag aj bez WF a spojený riadok veľkosti t cez všetky scenáre.

**Obmedzenie modelu:** udalosti zdieľajú všetky konfigurácie a kandidát obchoduje len ich časť, preto svet nevie
vyrobiť výraznú zápornú autokoreláciu obchodov. `ac_neg` dáva zápornú autokoreláciu susedných dní, nie obchodov.
Výrazne záporná autokorelácia obchodov sa preto netestuje.

**Čo sa meria samostatne:**
1. **Veľkosť t-kritéria:** podiel svetov s t_trezoru ≥ prah pre prahy 1,645 · 1,96 · 2,326 · 2,576 · 3,09 · t_req.
   Počíta sa na všetkých svetoch s nulovou pravdou kandidáta (PF_B ≤ 1,00), bez ohľadu na kroky 4–9. Zvlášť sa
   hlási obchodné, mesačné a výsledné t.
   - **Primárne porovnanie: scenár proti základu bez závislosti** (`sudden_trans`, T 1,00, ten istý svet a pravda),
     Newcombov nezávislý rozdiel.
   - Stredná hodnota kandidáta je pri T 1,00 mierne záporná (kandidát má tvar g ≤ g optima), takže porovnanie
     s nominálom 1 − Φ(c) je konzervatívne a infláciu podceňuje. Uvedie sa len sekundárne.
2. **Priechodnosť celého trezoru (krok 8)** pri nulovej pravde.
3. **Falošné schválenia celého procesu** (produkcia, K8 · diag, bez WF).

**Rozlišovacia schopnosť pri 1 190 svetoch (vopred).** Sila je vypočítaná presne binomicky pre pravidlá reportu.
n je počet nulových svetov scenára. Pri `ac_lin` je podľa PF_B nulových málo, ten sa hodnotí cez FP_end a veľkosť t
z neho je len orientačná.
- jeden scenár (170 svetov): pri 0 udalostiach horná hranica CP 2,1 %;
- spolu (1 190): pri 0 udalostiach horná hranica 0,31 %;
- **prah 1,96** (nominál 2,5 %):
  - 2× inflácia: sila 0,35 proti nominálu aj proti základu (400 svetov);
  - 3× inflácia: 0,83 proti nominálu, 0,76 proti základu;
  - 5× inflácia: ≈ 1;
- **prah 1,645** (5 %): 2× inflácia 0,73 / 0,59, 3× ≈ 0,97–0,99;
- **prah 3,09** (0,1 %): scenár je prakticky slepý (sila ≤ 0,21 aj pri 5×). Spolu 1 190 svetov proti nominálu 0,71
  pri 5×; proti základu nie;
- **hladinu rádovo 10⁻⁴ (t_req 3,77) E2-AC presne overiť nevie.** Tú meral E1 na 2 · 10⁶ vzorkách trezoru.
  E2-AC ukazuje, či sa inflácia z E1 prejaví v celom procese, a extrapoláciu robí len orientačne.

**Rozhodnutia:**
- **Primárna rodina (kontrola C):** výsledné t pri prahoch 1,645 a 1,96 v 7 scenároch proti základu, Newcombov
  nezávislý rozdiel s Bonferronim 0,05/14 (7 scenárov × 2 prahy, konzervatívnejšie než 0,05/7).
  - Scenár má „preukázane nad základom“, ak dolná hranica > 0.
  - Ostatné prahy a zložky t (obchodné, mesačné) a porovnanie s nominálom sú len opisné, bez značky.
  - Pri `ac_lin` sa veľkosť t počíta na nulových svetoch podľa PF_end.
- FP procesu ako v H2a (individuálne, s pravidlom nedostatočnej vzorky). 170 svetov nikdy nestačí na < 1 %, takže je
  to vždy orientačné.

## 8. Platnosť a kontrola zhody

Experiment je **platný** len vtedy, keď platia všetky tri kontroly:

0. **Úplnosť a izolácia behu:**
   - všetky úsekové koncové záznamy majú `isolation_ok`;
   - posledný úsek nie je prerušený;
   - chýbajúce úlohy a trvalé chyby (po jednom zopakovaní s tým istým seedom) spolu najviac 0,1 % plánu (28 úloh);
     každá sa vypíše a vo výsledkoch sa nepočíta, ani ako zamietnutie;
   - všetky riadky nesú ten istý odtlačok kódu a tie isté vstupy;
   - riadky sa pri pokračovaní deduplikujú podľa kľúča úlohy; riadky mimo plánu robia beh neplatným.

1. **Kontrola zhody s potvrdením.**
   - Bunky T = 1,50 bez degradácie (8 režimov okrem `gap`, 1 600 svetov) sú svet r150 na nových seedoch.
   - Ich 🟡 K8 · diag sa porovná s potvrdením: 307/625 = 49,1 %.
   - **Platné, ak |d| ≤ 5 b. b.** Newcombov nezávislý CI rozdielu sa uvedie. 5 b. b. je tá istá tolerancia ako
     v E1; menší rozdiel kontrola nezachytí.
2. **Overenie cieľových úrovní** na 40 nezávislých svetoch (seedy 3 590 000+, koniec vývojového podrozsahu E2,
   mimo plánu, `e2.verify`):
   - zlúčený populačný PF optima zodpovedá definícii tvaru (náhly a náklady v B aj po B; lineárny a dočasné
     zmiznutie po B; režimový v B) s **odchýlkou ≤ 0,02**;
   - PF optima na L pri nástupe na prechode a vnútri trezoru je 1,50 ± 0,02;
   - pri odchýlke sa beh **nespustí** (`cli._input_snapshot`), neodhalí sa až v reporte.

Neplatný experiment sa nevyhodnocuje ako výsledok, len sa opíše príčina.

## 9. Izolácia, seedy a ochrana výskumu

- **Seedy:** E2 3 400 000 + bunka · 1 000 + svet (99 buniek), E2-AC 3 500 000 + scenár · 1 000 + svet.
  Pilot 800 000 – 900 999 (kalibračný rozsah). Overenie úrovní 3 590 000 – 3 590 039. Zapečatené 10 000 000+
  a nové generátory sa nepoužijú.
- **Normovanie veľkosti pri `ac_vol`** sa robí len cez L ∪ B, takže obdobie po B kroky neovplyvní ani tam.
- **Syntetické riadky obchodov:** pri `ac_vol` nesie strata `exit_reason` „exit_signal“. Syntetická cesta
  `exit_reason` nečíta; `robust` ho číta len pri reálnych 1m dátach, ktoré sa tu nepoužívajú.
- **Izolovaná stage `e2`:**
  - metodika, kód (`tester/calibration`) a report (`17_e2_report.py`) commitnuté a zmrazené pred behom;
  - samostatný worktree;
  - snapshot `vaults.json` a `calibration.json` potvrdenia so sha;
  - odtlačok kódu a vstupov v každom riadku;
  - koncový záznam aj pri prerušení;
  - bez `--limit`.
- **Obdobie po B nevstupuje do rozhodnutia:** kroky čítajú len produkčné okná L, WF a B. Overuje to test
  `test_e2_obdobie_po_b_nemeni_rozhodnutia`: na tom istom svete sa po B prepíše výhoda (m = −3) aj náklad
  (Δc = 0,9 R) a žiadny krok sa nezmení.
- Výsledky E2 sú vývojové, nie nezávislé potvrdenie. Všetko ide do [EXPERIMENTY.md](EXPERIMENTY.md).

## 10. Čo E2 neodpovie

- Výber parametrov pri optimalizácii (strata výhody výberom): E4.
- Sila pri inom počte obchodov a frekvencii: E3 ([14](14_DLHODOBY_PLAN.md)).
- FWER a FDR celej rodiny hypotéz: E1R (návrh po E2).
- Degradácia pri iných rodinách výsledkov (ťažké chvosty, GARCH): svet E2 je binárny, pre trezor najpriaznivejší
  (E1), takže **sila je horný odhad**.
- Mechanizmy mimo 9 režimov a 7 scenárov závislosti: patria do nezávislého potvrdenia na nových generátoroch.

## 11. Záznam kontrol A → B → C

**A (15. 12. 2026), námietky:** 1 bloker, 8 vážnych a 11 drobných nálezov. Overila celé `e2.verify` (najhoršia
odchýlka 0,015), κ, c', hranice CP a ρ₁ scenárov AC. Všetky nálezy sú zapracované:

**Bloker:**
- **B1:** spájanie nulových svetov cez T riedilo FP hraničnej nuly. Rozhoduje bunka T = 1,00 s primárnou pravdou
  režimu, spojenie je len sumár (§ 5).

**Vážne:**
- **V1:** primárna pravda je vopred určená po režimoch (PF_B alebo PF_end) a § 6 je opravený.
- **V2:** `gap` je predefinovaný: mimo medzery T, v medzere min(T; 1,00), takže PF_end = T.
- **V3:** report vypíše pravdu po všetkých obdobiach, PF optima, realizovaný PF, 🟡 piatich variantov s MCSE,
  lieviky produkcie aj K8 · diag a falošné zamietnutia.
- **V4:** sila E2-AC je prepočítaná presne binomicky (§ 7).
- **V5:** veľkosť t sa primárne porovnáva so základom bez závislosti.
- **V6:** overenie úrovní je presunuté na seedy 3 590 000+.
- **V7:** platnosť zahŕňa úplnosť a izoláciu behu, deduplikáciu a jeden odtlačok kódu.
- **V8:** skutočná výhoda = PF_B aj PF_end ≥ 1,10.

**Drobné:**
- rozhoduje individuálny interval H2b, simultánny sa uvádza;
- nový stav `wf_gain` „pridáva, ale pod δ“;
- hladina 1,80 %;
- normovanie veľkosti pri `ac_vol` len cez L ∪ B;
- autoritatívna pravda je `truth_e2`;
- polovice B a nástup na polnoc;
- odstránený nepoužitý typ `ar`;
- odstránené pravidlo o zmenšení po pilote;
- presnejšia veta o podmieňovaní na pravdu;
- `regime`: PF_end ≈ T;
- `exit_reason` syntetická cesta nečíta.

**B (15. 12. 2026):** bez blokera.
- **Overené:**
  - opravy A sú správne, okrem čiastočných V1 a D4 a nepreneseného B1 v H2e, ktoré sú zapracované nižšie;
  - plné `e2.verify` na seedoch 3 590 000+ v tolerancii (najhoršia odchýlka 0,008);
  - dymový beh 50 úloh (0 chýb, ≈ 4,6 s CPU na svet) a report so všetkými sekciami;
  - presný prepočet sily E2-AC, hranice CP a okná.
- **V-B1:** pri `regime_trans` je v hraničnej bunke len ≈ 220–300 nulových svetov. Vopred zapísané ako orientačné,
  citlivosť T 1,00 + 0,95.
- **V-B2:** H2e na hraničnej nule a s primárnou pravdou.
- **V-B3:** D v H2b a H2e je presný CP z nesúhlasných párov (variant je podmnožinou). Rovnocennosť jednotlivého
  režimu je vopred nedosiahnuteľná, rozhoduje agregát hraničných buniek.
- **Drobné:**
  - test izolácie obdobia po B rozšírený o `ac_vol` a `regime`;
  - `SIZES["e2"]` označené ako popis;
  - report berie len kľúče plánu a overuje jedny vstupy;
  - pravidlo pre trvalé chyby (≤ 0,1 % plánu);
  - neúspešné overenie úrovní zastaví štart;
  - E2-AC s FP_end všetkých variantov a spojeným riadkom veľkosti t;
  - menovatele FP_end pri `ac_lin` a `ac_vol`;
  - `gap` pri T ≤ 1,00 ako replikácia.

**C (15. 12. 2026):** zamietnuté pre 1 bloker, ostatné prešlo.
- **Overené:** testy, ruff, report na dymových dátach B, súlad kódu s metodikou, izolácia a FROZEN, plán a seedy,
  sha vstupov a hranice CP.
- **C-B1 (bloker):** agregát hraničných buniek v H2b mohol zriediť jeden zlý režim. Opravené:
  - rovnocennosť alebo „pod δ“ len pri hornej hranici agregátu < δ a zároveň bez režimu s D̂ ≥ δ alebo dolnou
    hranicou > δ, inak „heterogénne“;
  - poznámka „daná stropom“;
  - otázka A v agregáte len ako sumár;
  - agregát bez `gap_trans` (replika).
- **C-V1:** primárna rodina E2-AC (výsledné t, prahy 1,645 a 1,96, Bonferroni 0,05/14), ostatné opisne.
- **C-V2:** dymové behy kontroly B (50 úloh) a jej kontrola nulových svetov pri `regime_trans` použili **seedy plánu**
  (3 473 000 – 3 473 199, primárna bunka `regime_trans` 1,00). Pravidlá § 5 pre `regime_trans` vznikli po pohľade
  na ne.
  - Zmena išla konzervatívnym smerom: režim je označený ako orientačný a nič sa nezmiernilo.
  - Zapísané aj v [EXPERIMENTY.md](EXPERIMENTY.md).
  - Ďalšie dymové behy sa púšťajú len na pilotných seedoch (800 000 – 999 999).
- **C-V3:** FP_end pri `sudden_inside` a lineárnych režimoch je krokmi nezistiteľné. Uvedené v H2a, v H2b je
  agregát aj bez nich.
- **Drobné:**
  - report vypíše chýbajúce a chybové úlohy;
  - veľkosť t pri `ac_lin` podľa PF_end;
  - opravená hlavička reportu, odstránené `Z9`;
  - platnosť porovná počet úvodných a koncových meta záznamov;
  - FP bez trezoru podľa primárnej pravdy.
- Po opravách C podľa jej pokynu: znovu `pytest -k e2`, `ruff` a report na kópii dymových dát. Ďalšie kolo A/B sa
  nerobí.
