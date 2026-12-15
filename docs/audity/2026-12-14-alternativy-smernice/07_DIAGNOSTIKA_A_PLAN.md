# 07 — Diagnostika smernice z potvrdenia a plán ďalšej výskumnej fázy (NÁVRH na kontrolu, 14. 12. 2026)

**Stav:** `prod · K8 · diag` je **výskumný kandidát** (čiastočne potvrdené, [06](06_POTVRDENIE.md)), nenasadzuje sa.

**Diagnostika (časti 1 a 2):**
- vychádza **len z existujúcich dát** `confirm_alt`, bez novej simulácie;
- skript: [07_lievik.py](07_lievik.py);
- úplné tabuľky vrátane všetkých nulových scenárov: [07_priloha_lievik.md](07_priloha_lievik.md).

**Plán (časti 3–6):** návrh na kontrolu. Nič sa nespúšťa.

**Dôležité pre ďalšie čítanie:** po tejto diagnostike sa dáta `confirm_alt` používajú na vývoj metodiky. **Nie sú už nezávislým potvrdením žiadnej novej verzie** (časť 6).

---

## 1. Lievik krokov (`prod · K8 · diag`, 1 000 obchodov na L, MNQ)

Poradie krokov: 4 → 5 → 6 → 9 → 8. **Trezor (krok 8) je posledná rozhodovacia podmienka.** Intervaly sú presné Clopper–Pearsonove 95 %.

### PF 1,50 (n = 625)

| krok | vstup | prešlo | zamietnuté | podmienene % | kumulatívne % | strata sily |
|---|---|---|---|---|---|---|
| 4 ladenie | 625 | 623 | 2 | 99,7 (98,8–100) | 99,7 (98,8–100) | 0,3 b. b. |
| 5 plató | 623 | 623 | 0 | 100 (99,4–100) | 99,7 | 0 |
| 6 WF K8 diag | 623 | 460 | 163 | 73,8 (70,2–77,2) | 73,6 (70,0–77,0) | **26,1 b. b.** |
| 9 odolnosť | 460 | 460 | 0 | 100 (99,2–100) | 73,6 | 0 |
| 8 trezor | 460 | 307 | 153 | 66,7 (62,2–71,0) | **49,1 (45,1–53,1)** | **24,5 b. b.** |

### PF 1,30 (n = 625)

| krok | vstup | prešlo | zamietnuté | podmienene % | kumulatívne % | strata sily |
|---|---|---|---|---|---|---|
| 4 ladenie | 625 | 542 | 83 | 86,7 (83,8–89,3) | 86,7 | **13,3 b. b.** |
| 5 plató | 542 | 542 | 0 | 100 (99,3–100) | 86,7 | 0 |
| 6 WF K8 diag | 542 | 259 | 283 | 47,8 (43,5–52,1) | 41,4 (37,5–45,4) | **45,3 b. b.** |
| 9 odolnosť | 259 | 254 | 5 | 98,1 (95,6–99,4) | 40,6 (36,8–44,6) | 0,8 b. b. |
| 8 trezor | 254 | 30 | 224 | 11,8 (8,1–16,4) | **4,8 (3,3–6,8)** | **35,8 b. b.** |

### Dôvody zamietnutia: prvý krok a súčasné zlyhania podmienok

Prvý neúspešný krok je riadok, kde svet z lievika vypadol. V rámci kroku sa uvádza **každá** neúspešná podmienka aj ich kombinácie.

**PF 1,50:**
- **Krok 4:** PF L < 1,25 (2).
- **WF (163 svetov):**
  - WFE < 0,5 zlyhalo v 148 svetoch, kladné okná < 75 % v 70, PF OOS < 1,15 v 46;
  - **samotné WFE 77**, všetky tri 30, WFE + kladné okná 25, PF OOS + WFE 16, samotné kladné okná 15.
- **Trezor (153):** t < t_req 153 (pri 3 súčasne PF trezoru < 1,10). Ostatné podmienky trezoru nezlyhali ani raz: ≥ 150 obchodov, PF ≥ 1,10, roky v pluse ≥ 60 %.

**PF 1,30:**
- **Krok 4:** PF L < 1,25 (83).
- **WF (283):**
  - WFE 242, kladné okná 200, PF OOS 192;
  - všetky tri súčasne 141, PF OOS + WFE 44, samotné WFE 37, samotné kladné okná 34.
- **Odolnosť:** tercil ATR (5).
- **Trezor (224):** t < t_req 224, pri 26 súčasne PF < 1,10.

### Nulové scenáre

Rovnaká diagnostika pre všetkých 15 nulových scenárov je v [prílohe](07_priloha_lievik.md), pri náročných nulách pre pevnú aj podmienenú vzorku. Pri nulách je dôležité, **ktorý krok je jediná zábrana**:

| náročná nula (80 po kroku 4) | falošné pri všetkých krokoch | bez trezoru | bez WF | bez WF a trezoru |
|---|---|---|---|---|
| náhodné maximá | 0 % | 0 % | 0 % | 12,5 % |
| korelované varianty | 0 % | 7,5 % | 0 % | 76,2 % |
| široké plató len v L | 0 % | **92,5 %** | 0 % | 95,0 % |
| dočasná výhoda, celé L | 0 % | **67,5 %** | 0 % | 100 % |
| dočasná výhoda, 1. polovica L | 0 % | 0 % | 0 % | 95,0 % |
| autokorelácia | 0 % | **37,5 %** | 0 % | 85,0 % |
| GARCH | 0 % | 3,8 % | 0 % | 56,2 % |
| náhodná režimová výhoda | 0 % | 0 % | 0 % | 6,2 % |
| nulová čistá výhoda | 0 % | 8,8 % | 0 % | 73,8 % |

- **Bez WF, ale s trezorom, nevzniklo na týchto nulách ani jedno falošné schválenie.** Bez trezoru, ale s WF, by ich vzniklo až 92,5 %.
- Ochranu teda **nesie trezor**. WF ochranu na týchto nulách **nepridal**, ale stojí 26 b. b. sily pri PF 1,50 a 45 b. b. pri PF 1,30.
- **Výhrada:** tieto nuly majú v B výhodu presne nulovú. Či WF chráni pri **čiastočnom** poklese výhody, kde trezor môže zlyhať, sa nemeralo. Odpovie na to experiment E2 (časť 4). **Pred ním sa o WF nedá nič rozhodnúť.**

## 2. Maximálna dosiahnuteľná sila

### Overenie výpočtu používateľa

| | podiel svetov, ktoré vstúpili do trezoru | podmienená priechodnosť trezoru |
|---|---|---|
| PF 1,50 | 460 / 625 = **73,6 %** (odhad používateľa 73,3 %) | 307 / 460 = 66,7 % |
| PF 1,30 | 254 / 625 = **40,6 %** (odhad používateľa 40 %) | 30 / 254 = 11,8 % |

- **Trezor je posledná podmienka**, takže samotná zmena trezoru zvýši silu najviac na 73,6 % (CI 70,0–77,0), resp. 40,6 %.
- **Cieľ 80 % sa samotnou zmenou trezoru dosiahnuť nedá.**

### Empirické stropy z existujúcich dát

Pre každý svet, ktorý prešiel krokom 4, potvrdenie spočítalo **všetky** ďalšie kroky, bez skorého konca. Kombinácie bez niektorých krokov sa preto dajú vyhodnotiť presne.

| platné podmienky | PF 1,50 | PF 1,30 |
|---|---|---|
| všetky (súčasný kandidát) | 49,1 (45,1–53,1) | 4,8 (3,3–6,8) |
| bez trezoru | 73,6 (70,0–77,0) | 40,6 (36,8–44,6) |
| bez WF | 64,8 (60,9–68,5) | 8,3 (6,3–10,8) |
| bez WF a bez trezoru | 99,7 (98,8–100) | 85,3 (82,3–88,0) |
| bez plató / bez odolnosti | 49,1 / 49,1 | 4,8 / 4,8 |
| len krok 4 | 99,7 (98,8–100) | 86,7 (83,8–89,3) |

**Pri nezmenených krokoch je strop 80 % nedosiahnuteľný:**
- **Samotný trezor** (spolu s krokom 4, bez WF) pustí najviac **64,8 %** pri PF 1,50 a **8,3 %** pri PF 1,30.
- **Samotné WF** (bez trezoru) pustí 73,6 % a 41,4 %.
- WF a trezor sú pri PF 1,50 **takmer nezávislé**: trezor pustí 66,7 % svetov, ktoré prešli WF, a 65,0 % všetkých po kroku 4. Ich straty sa preto násobia.
- Na 80 % pri PF 1,50 by musel **každý** z nich prepustiť približne 90 %.

**Prečo trezor stráca silu:**
- t sa porovnáva s **t_req 3,77**. Prah vychádza z BHY pri k_eff trezoru MNQ: korekcia na počet hypotéz, ktoré trezor videli.
- Trezor MNQ (B 2022-10 až 2025-09, ≈ 35 mesiacov) má ≥ 24 mesiacov, takže t = **min(t z obchodov, mesačné t)**. Ktoré z nich viaže, sa zo zapísaných dát určiť nedá (zapisuje sa len výsledné t). To je úloha E1.
- **PF 1,50:** medián t 4,19 (decily 2,68–5,53), t ≥ t_req v 65 %.
- **PF 1,30:** medián t 2,35, t ≥ t_req v 9,6 %.
- Pri ≈ 690 obchodoch v trezore (n_eff ≈ 670) by 80 % v normálnej aproximácii vyžadovalo strednú hodnotu t ≈ 4,61:
  - pri PF 1,50 to je ≈ **840 obchodov v trezore**;
  - pri PF 1,30 ≈ **2 700**.

  Je to len hrubý odhad pri nezmenenom prahu. E1 ho zmeria.

**Výber parametrov tiež stojí výhodu.** Skutočná čistá hodnota zvoleného kandidáta v B je mediánovo 86 % optima pri PF 1,50 a 76 % pri PF 1,30. Smernica teda testuje slabšiu výhodu, než má trh.

### Čo sa z existujúcich dát určiť nedá

1. **Krok 4 kontrafaktuálne:** pri svetoch, ktoré neprešli krokom 4, sa vďaka skorému koncu ďalej nepočítalo (2 svety pri PF 1,50 a 83 pri PF 1,30). Strop „bez kroku 4“ preto nie je známy.
   - Pilot ALT2 počítal všetko, ale len na 100 svetoch a so seedmi pilotu.
   - **Návrh:** malý diagnostický beh E0 bez skorého konca, opísaný nižšie.
2. **Zložky t v trezore** (t z obchodov, mesačné t, HAC) ani podiel rokov v pluse sa nezapisovali. Patria do E0 a E1.
3. **Vplyv počtu obchodov a čiastočnej degradácie** v dátach nie je, preto E2 a E3.

---

## 3–6. Plán výskumnej fázy

### Spoločné pravidlá (časť 6, ochrana pred overfittingom smernice)

**Účel:** všetky experimenty E0–E3 sú **diagnostické a mapovacie**.
- Neschvaľujú zmenu smernice a nič sa z nich automaticky nenasadzuje.
- **Prahy sa automaticky neznižujú.** Každá navrhnutá zmena prejde vlastným potvrdením.

**Seedy (rezervácia, zapíše sa do `EXPERIMENTY.md`):**

| rozsah | použitie |
|---|---|
| 0 – 999 999 | piloty a ladenie (použité) |
| 1 000 000 – 1 999 999 | rezerva stage `confirm` (nepoužité) |
| 2 000 000 – 2 999 999 | `confirm_alt` (použité; od tejto diagnostiky **vývojové dáta**) |
| **3 000 000 – 3 999 999** | vývojová fáza E0–E3 (každý experiment vlastný podrozsah po 200 000) |
| **10 000 000+** | **finálne potvrdenie budúcej verzie** (zapečatené, nepoužiť) |

**Nové mechanizmy generovania dát pre finálne potvrdenie** sa vo vývoji nepoužijú ani neimplementujú. Ide o zapečatený zoznam:
- Markovovo prepínanie režimov s inou dynamikou;
- skoky (jump-diffusion);
- blokový bootstrap reálnych výnosov futures s vloženou výhodou;
- iný model obchodov (viacnásobné výstupy, premenlivé RR).

Ich parametre sa určia až pred finálnym potvrdením.

**Pravidlá behu:**
- Každý experiment má metodiku commitnutú vopred.
- Beží zo zafixovaného worktree, so snapshotom vstupov, odtlačkom v každom riadku a kontrolou A → B → C (ako `confirm_alt`).
- Všetky behy aj neúspešné sa zapíšu do `EXPERIMENTY.md`. Nič sa nemaže.

**Viacnásobné testovanie:**
- Mapy (E1, E3) sú **odhady** s presnými intervalmi, nie testy. Pri porovnávaní variantov sa vopred deklaruje rodina a uvádzajú sa simultánne intervaly (Bonferroni cez deklarovanú rodinu).
- Pravidlo, ktoré z experimentu vznikne, sa vyhodnocuje **len** na nových seedoch a v konečnej fáze na nových mechanizmoch.

**Definície výhody** (pre E2 a E3, vopred):
- **štatisticky existujúca výhoda:** skutočná čistá stredná hodnota obchodu v B > 0 (čistý PF > 1,00);
- **ekonomicky dostatočná výhoda:** skutočný čistý PF v B ≥ **1,10** (= minimum PF trezoru). Citlivostne sa uvádza aj ≥ 1,15;
- **schválenie sveta so skutočným čistým PF v B ≤ 1,00** = falošné schválenie (FP);
- **schválenie pri 1,00 < PF < 1,10** = „schválenie ekonomicky nedostatočnej výhody“ (zvlášť, **nie FP**);
- **pri PF ≥ 1,10** sa meria sila.

Stratégia s čistým PF nad 1 sa nepovažuje za nulovú len preto, že jej výhoda zoslabla.

---

### E0 — Doplnková diagnostika z existujúcich svetov (malý beh, odporúčaný ako prvý)

**Hypotézy:**
- **H0a:** v trezore viaže mesačné t častejšie ako t z obchodov.
- **H0b:** svety, ktoré neprešli krokom 4 pri PF 1,30, by prešli WF a trezorom s nižšou pravdepodobnosťou ako svety, ktoré krokom 4 prešli.

**Postup:**
1. **Prepočet trezoru:** pre 1 250 referenčných svetov `confirm_alt` (rovnaké seedy, rovnaký kandidát z riadku) prepočítať len trezor a zapísať:
   - t z obchodov, HAC t, mesačné t;
   - ktoré t viaže;
   - podiel rokov v pluse a šikmosť (pri šikmosti < −1 sa prah zvyšuje o 0,3).

   Ide o deterministický prepočet tých istých svetov bez nového hľadania (≈ 0,3 s na svet). Prepočet musí dať rovnaký stav trezoru ako pôvodný beh.
2. **Beh bez skorého konca:** 400 svetov PF 1,30 / 1 000 na nových seedoch (3 000 000+). Strop „bez kroku 4“ z neho vyjde s presnosťou ±5 b. b.

**Výstup:**
- rozklad straty trezoru podľa zložky t;
- kontrafaktuálny strop kroku 4.

**Výpočet:** ≈ 0,1 h + 400 × 8 s ≈ 1 h jadra, čiže ≈ 15 min pri 6 procesoch.

### E1 — Kalibrácia trezoru (bod 3), mapa sily a ochrany jednotlivých kritérií

**Princíp:**
- Trezor sa skúma **samostatne**, na výsledkoch obchodov v B so známou skutočnou výhodou, bez krokov 4–9. Vďaka tomu je lacný a dá sa rozložiť na kritériá.
- Kandidátom je pevná konfigurácia sveta, aby sa oddelil vplyv výberu. Ten sa meria zvlášť (pomer kandidát / optimum z E0 a `confirm_alt`).

**Faktory (úplná mriežka):**

| faktor | úrovne |
|---|---|
| skutočný čistý PF v B | 0,90 · 1,00 · 1,05 · 1,10 · 1,20 · 1,30 · 1,40 · 1,50 |
| obchody v trezore N | 150 · 300 · 500 · 700 · 1 000 · 1 500 · 2 000 · 3 000 (dĺžka B pevná, mení sa frekvencia) |
| rodina výsledkov | binárne RR 1:1 · binárne RR 2:1 · RR 1:3 (vzácne veľké výhry) · ťažké chvosty t(3) s orezaním · extrémne obchody (1 % obchodov × 10 R) · GARCH(1,1) t(4) · autokorelácia (ρ₁ ≈ 0,1 a 0,3) |
| k (počet hypotéz) | 1 · 10 · 50 · k_eff MNQ (≈ 300) · 1 000 (t_req sa dopočíta z jedného výsledku) |

**Merané (každé kritérium zvlášť a v kombinácii):**
- t z obchodov, HAC t, mesačné t a min(…) proti t_req;
- PF ≥ 1,10;
- ≥ 150 obchodov;
- roky v pluse ≥ 60 %;
- šikmosť (prah + 0,3);
- n_eff.

**Hypotézy:**
- **H1a:** pri PF ≥ 1,30 tvorí ≥ 80 % straty sily trezoru kritérium t < t_req, nie PF ani roky.
- **H1b:** pri rovnakom PF a N sa sila medzi rodinami výsledkov líši o > 10 b. b. Rozdelenie, nie len PF, rozhoduje.
- **H1c:** pri autokorelácii a GARCH je **veľkosť testu** (FP pri PF ≤ 1,00) samotného t z obchodov nad nominálnou hladinou. Min(…, mesačné t) alebo HAC ju vracia pod hladinu. Kvantifikuje sa dodatočná ochrana každej zložky.
- **H1d:** potrebné N pre 80 % pri danom PF a k (krivka N(PF, k)).
- **H1e:** podiel „chýbajúca výhoda“ (skutočný PF ≤ 1) a „nedostatok dôkazov“ (skutočný PF ≥ 1,10, t < t_req) medzi zamietnutiami trezoru, pre každú bunku.

**Metriky:**
- sila pri PF ≥ 1,10;
- veľkosť testu (FP) pri PF ≤ 1,00, aj pre každú zložku zvlášť;
- marginálna strata sily každého kritéria (s ním proti bez neho, na tých istých dátach);
- marginálna ochrana každého kritéria (FP s ním proti bez neho).

**Veľkosť:** 8 PF × 8 N × 8 rodín (RR 1:1, RR 2:1, RR 1:3, t(3), extrémy, GARCH, autokorelácia 0,1 a 0,3) = 512 buniek.
- **Sila:** 400 svetov na bunku dáva ±5 b. b.
- **Veľkosť testu:** pri PF ≤ 1,00 sa bunky spájajú cez N v rámci rodiny: 8 × 400 = 3 200, horná hranica pri 0 FP 0,12 %.
- Ostatné úrovne k sa vyhodnotia na tých istých dátach bez dodatočného výpočtu.

**Kritériá výsledku** (diagnostické, nie schválenie):
- „Kritérium X je hlavná strata“, ak jeho marginálna strata ≥ 50 % celkovej straty trezoru v bunkách PF 1,30–1,50, N 500–1 000.
- „Kritérium X chráni“, ak jeho vypnutie zvýši FP nad 1 % v niektorej rodine (horná hranica simultánneho CI cez 8 rodín).
- **Žiadny prah sa nemení.** Výsledok je mapa a zoznam kritérií na samostatné potvrdenie.

**Viacnásobné testovanie:** H1a–H1e sú vopred deklarovaná rodina 5 hypotéz. Pri porovnaní kritérií Bonferroni cez 6 kritérií × 8 rodín = 48.

**Výpočet:**
- **Potrebný kód:** nové rodiny v `world.py` (RR 1:3, t(3), extrémy, autokorelácia na úrovni obchodov) a „trezor-len“ úloha.
- **Rozsah:** 512 × 400 ≈ 205 000 vyhodnotení trezoru, odhadom 0,1–0,3 s.
- **Čas:** ≈ 6–17 h jadra, čiže **≈ 1–3 h pri 6 procesoch**. Presný čas sa zmeria v teste na 1 000 vyhodnoteniach pred schválením rozsahu.

### E2 — Postupná degradácia výhody (bod 4)

**Princíp:**
- Celá cesta (kroky 4–8), varianty `prod · K8 · diag` (kandidát) a produkcia, párovo.
- Na L je skutočný čistý PF 1,50 (1 000 obchodov, MNQ). V B je cieľový čistý PF z mriežky.
- Amplitúda v L a v B sa kalibruje **zvlášť** na nezávislej vzorke (nový kód: `amp_B`).

**Cieľový čistý PF v B:** 1,50 · 1,40 · 1,30 · 1,20 · 1,15 · 1,10 · 1,05 · 1,00 · 0,95 · 0,90 · 0,80 (11 úrovní).

**Tvary poklesu (5):**

| tvar | čo sa deje v B |
|---|---|
| náhly | výhoda skočí na cieľ na začiatku B |
| lineárny | výhoda klesá lineárne od konca L po koniec B, priemer v B = cieľ |
| režimový | v B má výhodu len jeden pozorovaný režim, ostatné majú cieľ − Δ; priemer = cieľ |
| dočasné zmiznutie | prostredná tretina B bez výhody (PF 1,00), zvyšok kompenzuje na cieľ |
| náklady | hrubá výhoda ostáva ako v L, náklad v B rastie tak, aby čistý PF = cieľ |

**Hypotézy:**
- **H2a (ochrana):** pre každý tvar je podiel schválení pri cieľovom čistom PF ≤ 1,00 pod 1 %. Spájajú sa 4 úrovne (1,00; 0,95; 0,90; 0,80) v rámci tvaru.
- **H2b (WF):** pri čiastočnej degradácii **WF pridáva ochranu oproti samotnému trezoru**. Meria sa podiel schválení pri PF ≤ 1,00, keď je WF vypnutý a trezor ostáva. Ak je 0 ako v bode 1, WF na ochranu nie je potrebný. To je kľúčový podklad pre budúcu diskusiu o WF.
- **H2c (sila):** sila pri PF ≥ 1,10 ako funkcia cieľového PF a tvaru.
- **H2d:** podiel schválení ekonomicky nedostatočnej výhody (1,00 < PF < 1,10), ktorý nie je FP.

**Veľkosť:** 55 buniek.
- PF ≥ 1,05: 300 svetov na bunku (sila ±5,7 b. b.).
- PF ≤ 1,00: 400 svetov na bunku → 1 600 na tvar, horná hranica pri 0 FP 0,23 %.
- **Spolu:** 7 × 5 × 300 + 4 × 5 × 400 = **18 500 svetov**.

**Kritériá výsledku:**
- **H2a:** „ochrana pri degradácii splnená“, ak má každý tvar hornú hranicu < 1 %. Platí test typu intersection-union a simultánne intervaly sa uvádzajú cez 5 tvarov.
- **H2b:** „WF nepridáva ochranu“, len ak je FP bez WF pri každom tvare < 1 % (horná hranica). Inak sa WF považuje za potrebný.
- **Tri stavy ako v potvrdení:** splnené, nepreukázané, preukázane prekročené.

**Výpočet:**
- Kandidát aj produkcia: ≈ 7 s na svet, väčšina svetov krokom 4 prejde.
- ≈ 36 h jadra, čiže **≈ 6 h pri 6 procesoch** (napríklad cez noc).
- Alternatíva: dve dávky (najprv tvar „náhly“ a „náklady“, potom ostatné).

### E3 — Mapa sily podľa počtu obchodov (bod 5)

> **Doplnené 15. 12. 2026:** požiadavky používateľa na E3 (N aj 150, nižšia frekvencia, dĺžka držania, overnight, obchody v oknách WF a trezore, n_eff, nedostatok vzorky oproti absencii výhody) sú v [14_DLHODOBY_PLAN.md](14_DLHODOBY_PLAN.md) a majú prednosť pred týmto návrhom.

**Princíp:**
- Celá cesta, stabilná výhoda, MNQ, `prod · K8 · diag` aj produkcia párovo.
- Žiadna univerzálna povinnosť 1 000 obchodov: výsledok je mapa, nie pravidlo.

**Faktory:**
- obchody na L: 50 · 100 · 200 · 300 · 500 · 750 · 1 000 · 1 500 · 2 000 · 3 000;
- čistý PF: 1,00 · 1,10 · 1,20 · 1,30 · 1,40 · 1,50 · 1,75 · 2,00.

**Pre každý svet sa zapíše:**
- obchody celkom na L;
- IS (učenie WF);
- OOS (súčet okien WF);
- trezor;
- n_eff na L a v trezore.

Pri 50, 100 a 200 obchodoch na L (MNQ L 3,4 roka) pravidlo kroku 4 „≥ 50 obchodov za rok“ automaticky zamietne. Uvedie sa to zvlášť, aj s variantom výnimky 20 obchodov za rok, ktorá existuje v smernici.

**Hypotézy:**
- **H3a:** pre každý PF existuje N, pri ktorom sila prekročí 80 % (alebo neexistuje do 3 000).
- **H3b:** ktorý krok je pri malom N limitujúci (krok 4, WF alebo trezor).

**Veľkosť:** 80 buniek, dve fázy:
1. **Hrubá fáza:** 100 svetov na bunku (±10 b. b.), 8 000 svetov.
2. **Spresnenie:** 300 svetov v bunkách, kde CI pretína 80 % alebo kde sa mení limitujúci krok. Odhadom 20 buniek, 6 000 svetov.

PF 1,00 slúži ako kontrola FP. Pri 0 z 1 000 (10 N × 100) je horná hranica 0,37 %.

**Výpočet:**
- čas sveta rastie s N (≈ 1–15 s);
- hrubá fáza ≈ 15 h jadra, čiže **≈ 2,5 h pri 6 procesoch**;
- spresnenie ≈ 2 h.

---

## Odporúčané poradie a zdôvodnenie

| poradie | experiment | prečo | čas pri 6 procesoch |
|---|---|---|---|
| 1 | **E0** | lacný, doplní, čo z dát chýba (zložka t, strop kroku 4); potrebný na nastavenie E1 | ≈ 15 min |
| 2 | **E1** trezor | trezor je jediná doložená zábrana a hlavná strata sily; lacný, lebo nepotrebuje hľadanie | ≈ 1–3 h |
| 3 | **E2** degradácia | odpovie, či WF chráni pri čiastočnom poklese; bez neho sa o WF ani trezore nedá rozhodovať | ≈ 6 h |
| 4 | **E3** počet obchodov | najväčší, závisí od definícií a zistení E1/E2 | ≈ 4–5 h |

- Každý experiment dostane **vlastnú metodiku** (súbor `08_…`, `09_…`) a kontrolu A → B → C pred spustením.
- Pred každým sa pošle na schválenie.
- Výsledky E0–E3 sú vývojové. Prípadná nová verzia smernice sa potvrdí **na seedoch 10 000 000+ a na nových mechanizmoch generovania**.

**Spolu ≈ 12–15 h výpočtu pri 6 procesoch**, čiže 2–3 noci.

Hub sa nepoužije. Ak by bola potrebná kapacita srvprimary, rozhodne o tom používateľ zvlášť, bez zmeny metodiky.

## Čo potrebujem schváliť

1. Postup E0 (prepočet trezoru na existujúcich svetoch + 400 nových svetov bez skorého konca).
2. Definície výhody (štatisticky > 1,00, ekonomicky ≥ 1,10, citlivostne 1,15).
3. Rezerváciu seedov a zapečatený zoznam nových mechanizmov na finálne potvrdenie.
4. Poradie E0 → E1 → E2 → E3 a že ku každému pripravím samostatnú metodiku na schválenie.
