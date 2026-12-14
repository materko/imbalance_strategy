# 08 — Metodika E0: doplnková diagnostika trezoru, WF a kroku 4 (vopred, 14. 12. 2026)

**Schválené používateľom 14. 12. 2026:** poradie E0 → E1 → E2 → E3, postup E0, rezervácia seedov, zapečatenie nových generátorov a pracovné definície výhody s doplneniami. Metodika sa commitne pred behom a počas behu sa nemení.

Ide o **diagnostiku, nie o schválenie**:
- produkčná smernica, WF, trezor, krok 4, stratégie, hub ani chránené dáta sa nemenia;
- žiadny prah sa neznižuje.

**Analýza** (tabuľky, intervaly, kritériá) je určená týmto textom. Kód reportu sa napíše po behu presne podľa neho. Kód výpočtu (`tester/calibration/e0.py`) je zafixovaný commitom.

## 1. Pracovné definície výhody (výskumné, nie produkčné)

**Klasifikácia** sa robí podľa **populačného čistého PF generátora** pre vybranú konfiguráciu a dané obdobie, **nikdy** nie podľa realizovaného PF vzorky trezoru:
- **binárna rodina:** výsledok obchodu +RR alebo −1 R (RR = 1,5), náklad c = 0,0329 R z každého obchodu. PF je lineárny v pravdepodobnosti výhry p, takže je presný:
  - p̄ = (1 + μ_g) / (1 + RR), kde μ_g je hrubá populačná stredná hodnota konfigurácie v období (`World.true_mean_r(..., net=False)`);
  - **PF_net = p̄·(RR − c) / ((1 − p̄)·(1 + c))**;
  - orezanie p do [0, 1] sa zanedbá;
  - zapisuje sa ako `pf_true_B` (`e0.pf_net`);
- **iné rodiny** (GARCH s orezaním straty): presný prevod neexistuje (`pf_true_B` = None). Ak by ich bolo treba klasifikovať, použije sa nezávislý odhad s ≥ 1 000 000 obchodmi.
  - Pri `nacorr` (binárna rodina so skrytým stavom, ktorého stredná hodnota je 0) je vzorec populačne presný.
  - Pravda (`true_mean_r`) je priemer cez všetky udalosti konfigurácie v období, nie len cez podmnožinu, ktorú obchoduje trezor pri jednej pozícii naraz. Pri stabilnej výhode je to to isté. Pri režimových scenároch a scenároch s poľom výhody je to len približne to isté.
  - V E0 sa tieto svety klasifikujú len podľa znamienka čistej strednej hodnoty. Pri nulách je podľa konštrukcie ≤ 0.

| trieda | populačný čistý PF |
|---|---|
| bez kladnej výhody | ≤ 1,00 |
| slabá kladná výhoda | > 1,00 a < 1,10 |
| pracovná hranica ekonomickej dostatočnosti | ≥ 1,10 (citlivostne 1,15 a 1,20) |

**Tri rozlíšené pojmy:**
1. **existencia kladnej populačnej výhody** (μ_net > 0);
2. **štatistický dôkaz** (trezor ju preukáže);
3. **ekonomická dostatočnosť** (PF ≥ 1,10). Neskôr sa doplní o expectancy, náklady, frekvenciu, kapitál a riziko.

PF 1,10 **nie je** univerzálna produkčná hranica.

## 2. Otázky E0

| | otázka | zdroj |
|---|---|---|
| Q1 | samostatný vplyv obchodného t, mesačného t a HAC t a spôsob ich kombinácie | prepočet |
| Q2 | presný pôvod t_req = 3,77; vplyv N, N_eff a N_family | výpočet z registra a prepočet |
| Q3 | vplyv autokorelácie a efektívnej veľkosti vzorky | prepočet nulových svetov |
| Q4 | svety, ktoré zlyhali **práve na jednej** podmienke, proti **viacerým naraz** | dáta a prepočet |
| Q5 | závislosť WF a trezoru | dáta `confirm_alt` a nové svety |
| Q6 | kontrafaktuál bez kroku 4: strata sily **aj** ochranný prínos | nové svety |

## 3. Postup

### 3.1 Pôvod t_req (Q2), výpočet bez simulácie

**Ako sa prah počíta:**
- prah trezoru: `register.vault_t_req` → `smernica.rules.bhy_t_req(m, others)`;
- použije sa snapshot `vaults.json` z potvrdenia (sha `d00f4888…`; stage `e0` ho kopíruje z `confirm_alt/inputs` a overí sha proti meta potvrdenia);
- **m** = k_eff trezoru B: hypotézy so zhlukmi kľúčov plus otvorenia a pozretia;
- **BHY (Benjamini–Hochberg–Yekutieli), step-up:**
  - p_max = α · r* / (m · c(m)), kde c(m) = Σ_{i=1..m} 1/i a α = 0,025 jednostranne;
  - t_req = Φ⁻¹(1 − p_max).

**Rozklad pre MNQ:**

| krok rozkladu | hodnota |
|---|---|
| α = 0,025 jednostranne bez korekcie | t = 1,96 |
| Bonferroni pri m = k_eff = 64 | t ≈ 3,36 |
| BHY pri r* = 1 (žiadne iné otvorenie s výsledkom) | navyše deliteľ c(64) = 4,744 → p_max = 8,23·10⁻⁵ → **t_req = 3,768** |

- **BHY je pri jedinom otvorení prísnejšia než Bonferroni**, lebo platí aj pri ľubovoľnej závislosti.
- k = 167 (všetky kľúče) proti k_eff = 64 (zhluky): report uvedie oba.

Report uvedie pre MNQ, ES, 6E, MGC a BTC: k, k_eff, others, r*, c(m), p_max, t_req a porovnanie s Bonferronim a s m = 1.

**t_req nezávisí od N ani od n_eff.** Tie pôsobia len cez t.

**Úpravy prahu:**
- `economic` a `few_trades` sú v kalibrácii vždy vypnuté;
- uplatniť sa môže len +0,3 pri šikmosti < −1. Zapisuje sa pri každom svete.

**N_family:** pre m ∈ {1, 10, 64, 167, 500} sa zapíše t_req podľa Bonferroniho aj BHY (r* = 1) a prechod pri danom t. Je to výpočet z toho istého t, bez novej simulácie.

### 3.2 Prepočet trezoru na svetoch `confirm_alt` (Q1–Q5)

**Svety:** všetky svety `confirm_alt`, ktoré prešli krokom 4, v 23 skupinách:
- referencie, trhy, režimy;
- 9 náročných núl (všetky prechody krokom 4, nie len prvých 80);
- 6 pôvodných núl (12 prechodov).

Spolu **≈ 2 606 svetov**.

**Ktoré vzorky vstupujú do Q4 a Q5:**
- **náročné nuly:**
  - primárne podmienená vzorka potvrdenia (prvých 80 po kroku 4 v poradí seedu, `confirm_alt.sample`);
  - sekundárne všetky prechody;
- **referencie a trhy:** pevná vzorka.

**Výpočet je ten istý ako v potvrdení:**
- ten istý svet (scenár, seed, amplitúda z `calibration.json`);
- ten istý kandidát (parametre kroku 4 z riadku);
- ten istý snapshot trezoru.

**Kontrola:**
- stav aj t sa musia **zhodovať** s pôvodným riadkom (`match`);
- ak nesedia, je to technická chyba a svet sa vyradí;
- ak je takých viac ako 0,5 %, prepočet je neplatný.

Kontrola A to overila na 51 svetoch (3 z každej skupiny): všetky sedeli.

**Zapíše sa:**
- **t-štatistiky:**
  - obchodné t (i. i. d.);
  - HAC t (Newey–West);
  - mesačné t (≥ 24 mesiacov);
  - výsledné t podľa pravidla 8b: min(obchodné, mesačné), pod 24 mesiacov HAC;
  - ktoré z nich viaže;
- **kontrafaktuálne príznaky Q1:**
  - či by prešlo samotné obchodné t, samotné mesačné t, samotné HAC t a výsledné t (`t_*_ok`);
  - ostatné kritériá trezoru zvlášť (`n_ok`: ≥ 150 obchodov, pri šikmosti < −1 ≥ 250; `pf_ok`, `years_ok`);
  - „viaže“ sa teda vyhodnotí len pri svetoch, kde t je podmienka, ktorá rozhoduje;
- **ďalšie vlastnosti trezoru:**
  - počet mesiacov (MNQ, BTC a MGC majú 36, 6E 48, ES 55; **HAC sa preto v žiadnom rozhodnutí potvrdenia neuplatnil**);
  - šikmosť;
  - PF;
  - obchody;
  - podiel rokov v pluse;
- **n_eff a ρ₁** (`alternatives.n_eff`):
  - odhad zahŕňa kladné autokorelácie po prvé ρ_k ≤ 0;
  - pri i. i. d. je mierne podhodnotený, približne o 5–6 % pri n ≈ 690;
  - je v poradí obchodov, takže nevidí kalendárne zhluky;
  - uvádza sa vedľa pomeru t_trades / t_hac;
- **citlivosť na N, skrátením trezoru:**
  - t pri prvých n ∈ {150, 300, 500} obchodoch v čase, teda kratší trezor s menej mesiacmi; pod 24 mesiacov sa uplatní HAC, ako v produkcii;
  - zapíše sa aj prechod pri t_req celého trezoru (vrátane prípadnej úpravy +0,3 za šikmosť z celej vzorky);
  - ide len **smerom nadol**, zo skutočných ≈ 690 obchodov;
  - **extrapolácia nahor** (odhady 840 a 2 700) sa **v E0 neoveruje**, patrí do E1 s dlhším syntetickým trezorom;
  - pokrytie sa uvádza pre každé n, lebo svety s ≤ n obchodmi danú hodnotu nemajú;
- **populačná pravda:** `truth_B`, `truth_B_gross`, `pf_true_B`.

### 3.3 Nové svety bez skorého konca (Q5, Q6)

**Celá cesta** `alt_job` bez skorého konca, schémy WF prod a K8. Pri každom svete, aj pri takom, ktorý neprešiel krokom 4, sa vyhodnotia:
- kroky 5, 9 a 8 na **tom istom** vybranom kandidátovi (PLATEAU kroku 4);
- krok 6 (WF) ako proces;
- zložky trezoru.

Ak krok 4 nemá víťaza s obchodmi („bez víťaza“), kandidát neexistuje. Svet sa počíta ako neúspech a uvádza sa zvlášť. V `confirm_alt` sa to pri r130 nestalo.

**Rozdelenie** (seedy E0: 3 000 000 – 3 199 999, skupiny bez prekrytia):

| skupina | scenár (ako v potvrdení) | svetov | seedy | účel |
|---|---|---|---|---|
| `n_r130` | stabilná výhoda, čistý PF 1,30, 1 000 obchodov | 300 | 3 000 000 + i | strata sily krokom 4; strop bez kroku 4 |
| `n_h_ncost` | nulová čistá výhoda po nákladoch (300 obchodov) | 50 | 3 001 000 + i | ochranný prínos kroku 4 (≈ 63 % neprejde) |
| `n_h_nmax` | náhodné maximá (300 obchodov, 1 000 epoch) | 50 | 3 002 000 + i | ochranný prínos kroku 4 (≈ 54 % neprejde) |

**Očakávaná presnosť** (95 % CI, z výsledkov `confirm_alt`):

| metrika | očakávanie | presnosť | hodnotenie |
|---|---|---|---|
| strop bez kroku 4, P(5 ∧ 6 ∧ 9 ∧ 8), PF 1,30 | ≈ 5–8 % | ± 3 b. b. | dostatočná |
| replikácia P(krok 4), PF 1,30 | 86,7 % | ± 4 b. b. | kontrola zhody s potvrdením |
| P(WF ∧ trezor \| krok 4 zlyhal), PF 1,30 | ≈ 40 svetov | ± 12–15 b. b. | **len orientačná** |
| falošné schválenie bez kroku 4 (nuly, ktoré krokom 4 neprešli) | ≈ 55 svetov | pri 0 falošných horná hranica ≈ 6,5 % | **len orientačná** |

Úplný ochranný prínos kroku 4 na všetkých nulách aj pri degradácii patrí do **E2**.

### 3.4 Závislosť WF a trezoru (Q5)

**Čo sa testuje v ktorom kroku:**
- **WF netestuje toho istého kandidáta ako trezor.** `wf_custom` v každom okne vyberá parametre znova (`select="best"`), takže WF hodnotí **proces** výberu. Kandidát kroku 4 vo WF slúži len na očakávaný počet obchodov a pokrytie.
- **Trezor, plató a odolnosť** hodnotia **toho istého** kandidáta kroku 4.
- Report porovná skutočnú výhodu parametrov okien WF (`fold_g`) so skutočnou výhodou kandidáta (`truth.cand_g`). Parametre okien sa nezapisujú, takže ich zhoda s kandidátom sa neuvádza.

**Výpočet:** report overí na dátach, že trezor a WF K8 sú vyplnené u 100 % svetov po kroku 4 (skorý koniec je len po kroku 4). Kontrola A to potvrdila.

**Kontingenčná tabuľka 2 × 2:**
- **Ktoré svety:** po kroku 4, osobitne pre každú skupinu.
- **Čo:** WF K8 · diag (prejde / neprejde) × trezor (prejde / neprejde).
- **Skupiny:**
  - PF 1,50 a 1,30;
  - 4 trhy;
  - 2 režimy;
  - 9 náročných núl (podmienená vzorka);
  - nové svety.

**Pri každej tabuľke sa uvedie:**
- P(trezor | WF) a P(trezor | ¬WF);
- P(WF | trezor) a P(WF | ¬trezor);
- **pomer šancí (OR)** s 95 % CI (log-Wald, pri nulovej bunke Haldaneova korekcia 0,5);
- **pomer rizík** P(trezor | WF) / P(trezor | ¬WF) s 95 % CI;
- φ;
- presný Fisherov test;
- rozdiel P(trezor | WF) − P(trezor | ¬WF) s Newcombovým CI.

**Kritérium „takmer nezávislé“** (vopred, na **multiplikatívnej** škále, lebo absolútny rozdiel je pri nízkych podieloch zavádzajúci):
- **takmer nezávislé:** 95 % CI pomeru šancí leží celý v **[0,67; 1,5]**;
- **preukázaná závislosť:** CI leží celý mimo tohto pásma, smer sa uvedie;
- **nepreukázané:** inak;
- **sekundárne:** absolútny rozdiel s CI a porovnanie P(WF ∧ trezor) s P(WF)·P(trezor).

Tento záver sa robí pre PF 1,50 a 1,30. Simultánne CI (Bonferroni cez počet tabuliek) sa uvedú vedľa.

**Degradujúce scenáre** v dátach nie sú. Patria do E2 a v E0 sa uvedie, že nie sú dostupné.

### 3.5 Jedna podmienka proti viacerým (Q4)

**Podmienky** (pre každý svet po kroku 4):

| krok | podmienky |
|---|---|
| plató | medián ≥ 0,85, minimum ≥ 0,70 |
| WF K8 | PF OOS ≥ 1,15, WFE ≥ 0,5, kladné okná ≥ 75 % |
| odolnosť | 2× náklad PF ≥ 1,05, oneskorenie, tercily ATR |
| trezor | ≥ 150 obchodov, t ≥ t_req, PF ≥ 1,10, roky v pluse ≥ 60 % |

**Zapíše sa:**
- počet svetov s **práve jednou** neúspešnou podmienkou, rozdelený podľa podmienky;
- počet svetov s **viacerými** neúspešnými podmienkami a ich najčastejšie kombinácie.

## 4. Metriky a intervaly

**Intervaly:**
- **podiely:** presný Clopper–Pearson 95 %;
- **rozdiely:** Newcombe (metóda 10 pri párových, metóda 11 pri nepárových);
- **OR:** log-Wald s Haldaneovou korekciou;
- **RR:** log-Wald.

**Viacnásobnosť:** E0 je diagnostika, nie test hypotéz. Pri Q5 sa uvedú aj simultánne CI.

**Vzťah počtov obchodov** (MNQ, referencia 1 000 obchodov):
- **„1 000 obchodov“** je cieľový počet obchodov **optimálnej konfigurácie na L** (2019-05 až 2022-09, ≈ 3,4 roka, ≈ 300 za rok). Kandidát kroku 4 má na L medián ≈ 805.
- **Súčet OOS WF** (K8, posledných ≈ 23 mesiacov L, **vnútri** L) má ≈ 450 obchodov.
- **Trezor B** (2022-10 až 2025-09, ≈ 35 mesiacov, mimo L) má ≈ 690 obchodov a n_eff ≈ 670.

**Odhady 840 a 2 700 obchodov z [07](07_DIAGNOSTIKA_A_PLAN.md):**
- sú normálna aproximácia **len pre kritérium t ≥ t_req** pri kandidátovi kroku 4;
- týkajú sa **cieľa 1: 80 % podmienenej priechodnosti trezoru**, a ani to nie všetkých jeho kritérií;
- **nie sú odhadom pre 80 % sily celého procesu (cieľ 2)**: ten je zhora obmedzený ostatnými krokmi (WF 73,6 % pri PF 1,50);
- E0 ich neoveruje nahor (časť 3.2). Overí ich E1.

## 5. Izolácia a reprodukovateľnosť

**Stage `e0`:**
- kód aj metodika sú commitnuté a čisté;
- beh zo samostatného git worktree na tomto commite (`TRADEBOT_CALIBRATION_WORK` → hlavný klon);
- **snapshot vstupov:**
  - `vaults.json` potvrdenia (kópia z `confirm_alt/inputs` s kontrolou sha);
  - `calibration.json` z ALT2;
  - kópia `confirm_alt/runs.jsonl` (pred kópiou sa overí: počet riadkov = ok + chyby z meta potvrdenia a odtlačok kódu v každom riadku = odtlačok potvrdenia);
  - sha všetkých vo vstupoch;
- odtlačok kódu a vstupov v každom riadku;
- kontrola pred štartom a na konci;
- zákaz `--limit`;
- pri chybe jedno zopakovanie.

**Plán** je pevný a nemá adaptívnu časť.

**Determinizmus:**
- skrátenie trezoru je deterministické (prvých n v čase), bez náhodného výberu;
- svety, optimalizátor aj prepočet sú deterministické zo (scenár, seed), ako v potvrdení.

**Seedy** 3 000 000+ sa s ničím predchádzajúcim neprekrývajú ([07](07_DIAGNOSTIKA_A_PLAN.md)).

## 6. Výstup

Report `09_E0.md` obsahuje:
- odpovede na Q1–Q6 s intervalmi;
- **dvojaké** odhady pre E1 (cieľ 1: priechodnosť trezoru; cieľ 2: sila celého procesu);
- detailnú metodiku E1 na schválenie.

E1–E4 sa nespúšťajú.

## 7. Výpočet

| časť | rozsah | čas |
|---|---|---|
| prepočet | ≈ 2 606 × ≈ 0,3 s | ≈ 13 min jadra |
| nové svety | 300 × ≈ 6 s + 100 × ≈ 9 s | ≈ 45 min jadra |

Pri 6 procesoch na Mac mini to je ≈ 10 min.

## Kontrola A → B → C (14. 12. 2026)

### A: 1 blokér, 5 vážnych a 7 menších námietok, všetky opravené

**Blokér:**
1. **Chybný prevod strednej hodnoty na PF.** Generátor má RR 1,5 a náklad z každého obchodu, nie 1:1.
   - **Oprava:** presný vzorec v `e0.pf_net`.

**Vážne:**
2. **WF netestuje toho istého kandidáta**, lebo v každom okne vyberá parametre znova.
   - **Oprava:** opravené v § 3.4.
3. **Kritérium nezávislosti na absolútnom rozdiele bolo zle postavené.**
   - **Oprava:** pomer šancí s CI v [0,67; 1,5].
4. **Snapshot trezoru sa bral zo živého registra.**
   - **Oprava:** kópia z potvrdenia s kontrolou sha.
5. **Preriedenie nemeralo vplyv N.**
   - **Oprava:** skrátenie trezoru v čase, len smerom nadol. Extrapolácia nahor patrí do E1.
6. **Q6 merala len stratu sily.**
   - **Oprava:** pridaných 100 núl na ochranný prínos kroku 4.

**Menšie:**
- kontrafaktuálne príznaky zložiek t namiesto označenia „viaže“;
- mriežka BHY pre rôzne m;
- odchýlka n_eff;
- pôvodné nuly v prepočte;
- zaradenie odhadov 840 a 2 700 (len cieľ 1);
- `plan` pred prvým behom;
- testy.

### B: všetkých 13 overených ako opravené

- Prepočet sa zhodoval s potvrdením na 116 / 116 svetoch.
- Zistenia bez blokéra, opravené:
  - prevod pri `nacorr` je presný;
  - 250 obchodov pri šikmosti;
  - porovnanie `fold_g` s `cand_g`;
  - docstring;
  - kontrola integrity kópie `runs.jsonl` potvrdenia (počet riadkov a odtlačok).

### C: schválené na spustenie

- Overené:
  - kontrola integrity na skutočných súboroch (prejde) aj na upravených (odmietne);
  - zhoda dokumentu s kódom;
  - bezpečnosť spustenia;
  - `ruff check .` a 28 testov kalibrácie.
- Menšie poznámky, bez vplyvu na tento beh: kontrola počtu riadkov berie posledné meta potvrdenia, čo pri pokračovaných behoch odmietne aj platný súbor (bezpečná strana).
