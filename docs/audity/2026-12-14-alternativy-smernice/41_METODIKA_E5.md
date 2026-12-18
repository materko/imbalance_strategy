# 41 — Metodika E5: detekcia degradácie výhody pred nasadením (v2, 18. 12. 2026)

**Stav:**
- **v2 = finálna registrácia pred spustením.** Zapracúva schválenie zo 17. 12. 2026 (body 1–9). Táto verzia sa
  commitne pred štartom stage `e5`. Počas behu sa metodika, kód ani konfigurácia nemenia.
- Vychádza z návrhu [32_NAVRH_E5.md](32_NAVRH_E5.md) a z výsledkov E2 ([18](18_E2.md), [24](24_INTERPRETACIA_E2.md)),
  E1H ([28](28_E1H.md)) a E3 ([39](39_E3.md), doplnok [42](42_E3_DOPLNOK_report.md)).
- Kód: `tester/calibration/e5.py` (svety, úloha), stage `e5` a `e5c` v `tester/calibration/cli.py`, analýza
  `43_e5_report.py` (fázy `vyber` a `potvrdenie`).
- Spustenie po kontrole A → B → C a commite bez ďalšieho schválenia (bod 9).
- Produkčná smernica, WF, trezor, stratégie, hub ani chránené dáta sa nemenia. Výsledky sú vývojové.
- Zmena smernice by vyžadovala nezávislé overenie na nových mechanizmoch generovania (seedy 10 000 000+).

**Zmeny proti v1:**
- tri referenčné body (§ 3);
- presný popis pokrytých scenárov (§ 3.1);
- sekvenčné filtre kalibrované na „aspoň jeden poplach počas B“ (§ 4.2);
- F7 parametrizovaný referenčnou hodnotou namiesto ARL₀ (§ 4.1);
- 19 variantov namiesto 18, v1 F11 nezapočítala (§ 4.1);
- metriky v troch vrstvách (§ 6);
- kombinácie A–F (§ 6.4);
- pravidlá prípustnosti, výberu, remízy a „žiadny filter“ s presnosťou (§ 7);
- dvojstupňové spustenie (§ 5);
- plán finálneho porovnania WF (§ 11).

## 1. Cieľ a otázky

**Cieľ:** znížiť pravdepodobnosť schválenia stratégie, ktorej populačná výhoda pred nasadením zaniká. Metrika je M3:
🟡 pri PF po trezore ≤ 1,00. Filter nesmie neprimerane znížiť silu a nesmie zamietať stabilné výhody pre prirodzené
stratové obdobia.

| | otázka |
|---|---|
| H5a | Zníži filter M3 pri neskorej degradácii (produkcia aj K8 · diag)? O koľko, párovo na tých istých svetoch? |
| H5b | Koľko stabilných výhod filter zamietne navyše (falošné zamietnutie)? Platí to aj pri prirodzenom drawdowne a pri dočasnom oslabení so zotavením? |
| H5c | Ako rýchlo filter degradáciu zachytí (obchody a dni od nástupu)? S akými falošnými poplachmi? |
| H5d | Závisí zachytenie od N, hĺbky (T 1,00 / 0,90), tvaru a času nástupu? |
| H5e | Aká je výhoda schválených po trezore (populačná a realizovaná) s filtrom a bez neho? |
| H5f | Aký je prínos filtra k WF (produkcia, K8 · diag, bez WF)? Dosiahne K8 · diag + filter ochranu produkcie pri vyššej sile? |

## 2. Zásady (vopred)

1. **Žiadny filter nepoužije budúcu informáciu.**
   - Štatistiky sa počítajú len z obchodov kandidáta na L a v B do konca trezoru.
   - Sekvenčný kontrolný bod t vidí len prvých t obchodov B.
2. **Obdobie po trezore** (12 syntetických mesiacov ako v E2) slúži výhradne na hodnotenie: populačný PF_post
   a realizovaný PF po B. Do žiadnej štatistiky filtra nevstupuje.
3. **Kalibrácia na úplnej populácii svetov s kandidátom kroku 4**, nie na schválených. Realizované hodnoty schválených
   sú výberom nadhodnotené ([24](24_INTERPRETACIA_E2.md) § 3).
4. **Tri disjunktné sady seedov:**
   - vývoj: kalibrácia prahov;
   - výber: prípustnosť a výber;
   - potvrdenie: raz, so zafixovaným výberom.

   Potvrdzovacia sada sa na ladenie nepoužije. Vzniká až v druhej stage po commite výberu.
5. Filter je **doplnková podmienka** k smernici a schválenie s ním je podmnožinou schválení bez neho. Produkcia sa
   nemení.

## 3. Svety (mechanizmy E2, jedna nová poloha medzery)

**Základ:**
- svet E2 r150 (binárna RR 1,5, náklad 0,0329 R, MNQ), `e2.DegradedWorld`;
- rozpätie L … koniec B + 12 mesiacov;
- amplitúdy výhody sú prevzaté z overenej kalibrácie E3 (`e3/calibration.json`, tolerancia PF optima 0,02 na L aj
  v B; kópia so sha z koncovej meta E3). Nič sa neprepočítava.

**Pravda** (kandidát kroku 4):
- zanikajúca výhoda = populačný PF_post ≤ 1,00;
- stabilná výhoda = bunky skupiny „stabilná“ (κ = 1 počas celého rozpätia).

| skupina | scenár (tvar, nástup) | T | N | PF optima | bunky |
|---|---|---|---|---|---|
| stabilná | bez zmeny (úroveň 1,50 → κ = 1) | — | 1 000, 3 000 | 1,30 / 1,50 / 1,75 | 6 |
| stabilná — referenčné body K8 · diag (E3) | bez zmeny | — | 2 000 / 750 | 1,50 / 1,75 | 2 |
| neskorá strata | `linear_inside`, `sudden_inside`, `linear_trans` | 1,00 a 0,90 | 1 000, 3 000 | 1,50 | 12 |
| neskorá strata — referenčný bod | `linear_inside` | 1,00 | 2 000 | 1,50 | 1 |
| dočasné oslabenie so zotavením | `gap_mid` = `gap` E2 (stredná tretina B bez výhody) a `gap_early` (prvá tretina B, podtrieda `EarlyGapWorld`) | 1,50 po medzere | 1 000, 3 000 | 1,50 | 4 |
| raná strata | `sudden_trans` | 1,00 | 1 000, 3 000 | 1,50 | 2 |

**Spolu 27 buniek.** Referenčné body (bod 3 schválenia) sú pri N, kde E3 ukázal ≥ 80 % sily K8 · diag
([42](42_E3_DOPLNOK_report.md) § 2). Výpočet ich unesie (§ 5), preto nejdú do samostatného experimentu.

### 3.1 Pokrytie scenárov (bod 2 schválenia)

| scenár | pokrytie v E5 |
|---|---|
| stabilná výhoda | **pokrytý** — stabilné bunky (3 PF × 2 N + 2 referenčné body) |
| prirodzený drawdown | **pokrytý** — horný kvartil realizovaného drawdownu v B v rámci každej stabilnej bunky |
| dočasný prepad so zotavením | **pokrytý** — `gap_mid` (stred B) a `gap_early` (začiatok B), po medzere plná výhoda aj po B |
| náhla strata | **pokrytý** — `sudden_inside` (v strede B) a `sudden_trans` (od začiatku B) |
| postupná strata | **pokrytý** — `linear_inside` (od stredu B) a `linear_trans` (od začiatku B) |
| neskorá strata | **pokrytý** — `*_inside`, nástup v strede B |
| skorá strata | **čiastočne** — `sudden_trans` (od začiatku B; trezor ju už chráni, E2). **Nepokrytá** je strata so začiatkom vo WF (`*_wf` v E2) — tú chráni WF a trezor, nie filter B |

**Mimo E5, na doplnkový experiment:**
- postupná strata s nástupom vo WF;
- zmena volatility bez zmeny výhody;
- režimové striedanie;
- iné rodiny výnosov (autokorelácia, zhluky, ťažké chvosty — rodiny E3-C);
- iné trhy a dĺžky histórie.

## 4. Kandidátske filtre (pevný zoznam, 19 variantov)

Každý filter dostane obchody kandidáta (zisk v $, poradie uzavretia, deň uzavretia) z L a z B. Hlási poplach
(„degradácia“). Stratégia s poplachom smernicou neprejde.

### 4.1 Štatistiky (vysoká hodnota = degradácia)

| # | filter | štatistika | varianty |
|---|---|---|---|
| F1 | posledných x % B | −t priemeru posledných x % obchodov B (HAC NW) | x ∈ {10, 20, 30, 50} % |
| F2 | kĺzavý PF | −minimum PF cez všetky kĺzavé okná w obchodov B | w ∈ {100, 200} |
| F3 | kĺzavá expectancy | −t priemeru posledných w obchodov | w ∈ {100, 200} |
| F4 | časovo vážený priemer | −t lineárne váženého priemeru B (váhy 1 … n) | — |
| F5 | exponenciálne váženie | −t EWMA priemeru B, polčas h obchodov | h ∈ {50, 150} |
| F6 | štrukturálna zmena | sup-F zlomu priemeru v L ∪ B (orezanie 15 %), ak je priemer po zlome ≤ 0, inak 0 | — |
| F7 | CUSUM | Page CUSUM poklesu proti priemeru L μ̂_L, referenčná hodnota k = q·\|μ̂_L\| | q ∈ {0,5; 0,25} |
| F8 | BOCPD | Adams–MacKay 2007, normálny-gama model na R/σ̂_L, hazard 1/λ; P(priemer aktuálneho režimu ≤ 0) | λ ∈ {300, 1 000} |
| F9 | trend v B | −t sklonu OLS regresie zisku na poradí obchodu; rozptyl = NW dlhodobý rozptyl rezíduí / Σ(i − ī)² (zjednodušený HAC) | — |
| F10 | rozdiel polovíc B | t rozdielu priemerov prvej a druhej polovice B (HAC) | — |
| F11 | kombinácia | F1 (50 %) ∧ F7 (q 0,25), spoločne kalibrované; CUSUM zložka = maximum cez celé B (po obchodoch), rozhoduje sa raz na konci B | — |

- HAC: produkčné pravidlo NW s šírkou `⌊4(n/100)^{2/9}⌋`.
- F7: v1 mala ARL₀ ∈ {2 000, 5 000}. Prah sa kalibruje na hladinu poplachu počas B (§ 4.2), takže ARL₀ by bolo
  odvodené, nie voľné. Druhým voľným parametrom CUSUM je referenčná hodnota k a tá je variantom.

### 4.2 Kalibrácia (bod 5 schválenia)

- **Primárne 5 % falošných poplachov.**
  - Prah = (1 − 0,05) kvantil štatistiky na stabilných svetoch s kandidátom kalibračnej bunky **vývojovej sady**.
  - Prah sa počíta zvlášť pre každé N:
    - N 1 000, 2 000, 3 000: stabilná PF 1,50;
    - N 750: stabilná PF 1,75, jediná bunka s N 750.
  - Kalibruje sa na úplnej populácii svetov s kandidátom (≈ 200 na bunku).
- **Jednorazové filtre** (F1, F4, F6, F9, F10): štatistika na konci B.
- **Sekvenčné filtre** (F2, F3, F5, F7, F8):
  - kontrolné body každých 50 obchodov B od 100 a posledný obchod B;
  - poplach = štatistika nad prahom v aspoň jednom bode;
  - prah je kvantil **maxima cez body**, takže riadená veličina je **P(aspoň jeden falošný poplach počas celého B)**.
- **F11:** najmenšia spoločná kvantilová hladina oboch zložiek, pri ktorej P(obe) ≤ 5 %.
- **Diagnostika:** 1 / 2,5 / 10 % z tých istých vývojových dát. Na výberovej sade sa len ukážu, na výber sa
  nepoužijú.

## 5. Rozsah, seedy, čas, presnosť (bod 7)

| fáza | stage | sada | svetov | seedy |
|---|---|---|---|---|
| kalibrácia prahov | `e5` | vývoj | 27 × 200 = 5 400 | 4 500 000 – 4 526 199 |
| prípustnosť a výber | `e5` | výber | 27 × 200 = 5 400 | 4 560 000 – 4 586 199 |
| potvrdenie | `e5c` | potvrdenie | 27 × 200 = 5 400 | 4 620 000 – 4 646 199 |

**Seedy:**
- seed sveta = 4 500 000 + sada · 60 000 + bunka · 1 000 + svet;
- v registri `seed_registry.json`: `e5` 4 500 000 – 4 619 999, `e5c` 4 620 000 – 4 699 999;
- predštartová kontrola kolízií (`seedcheck.preflight`) beží pri každom štarte;
- dymové a technické testy len 4 900 000+.

**Čas:**
- ≈ 5 s na svet (N 1 000) až 9 s (N 3 000);
- `e5` ≈ 10 800 svetov ≈ 21 h CPU;
- procesy podľa pamäte Mac mini (≈ 1,3 GB na proces, voľná pamäť ≥ 25 %), predvolene 5, teda ≈ 4–5 h;
- `e5c` ≈ 2–3 h.

**Uložené obchody:**
- každý riadok nesie obchody kandidáta na L a v B (zisk v desatinách $, deň od začiatku L);
- prahy a filtre sa počítajú v analýze bez novej simulácie;
- konfigurácia a svety sa výberom nemenia.

**Presnosť** (minimálna, pri 200 svetoch na bunku a sadu):

| metrika | podmnožina na výberovej sade | najväčšia polovičná šírka CP 95 % | Bonferroni 0,05/19 |
|---|---|---|---|
| podiel v bunke | 200 | ± 7,1 b. b. | ± 10,7 b. b. |
| falošný poplach / strata sily pre PF (N 1 000 + 3 000) | 400 | ± 5,0 b. b. | ± 7,6 b. b.; horná hranica straty ≤ 5 % pri ≤ 7 stratách |
| zachytenie zániku (neskoré bunky N 1 000 a 3 000) | 2 400 × podiel svetov so zánikom | ≈ ± 2–3 b. b. | ≈ ± 3–4 b. b. |
| dočasné oslabenie | 800 | ± 3,5 b. b. | ± 5,4 b. b. |

- Kalibračný kvantil 95 % z ≈ 200 svetov má MC chybu skutočnej hladiny ≈ ± 1,5 b. b.
- Skutočná hladina sa preto **zmeria** na nezávislej výberovej sade a na potvrdení (stĺpec „falošný poplach“).

**Očakávanie uskutočniteľnosti (vopred, z E3 [42](42_E3_DOPLNOK_report.md) § 3):**
- 🟡 pri stabilnej PF 1,50: produkcia 23 % (N 1 000) a 73 % (N 3 000), K8 · diag 47 % a 98 %;
  pri PF 1,75: produkcia 59 % a 95 %, K8 · diag 91 % a 100 %;
- K8 · diag má pri PF 1,50 ≈ 290 schválení z 400. Keby bol poplach nezávislý od schválenia, 5 % poplachov by odobralo
  ≈ 14 schválení, čo je viac ako 7 povolených bodom 2 (§ 7);
- filter prejde len vtedy, keď sa jeho poplachy sústredia na kandidátov, ktorí smernicou aj tak neprejdú;
- výsledok „žiadny prípustný filter“ je preto vopred pravdepodobný a je to platný výsledok, nie chyba návrhu.
  Pravidlá sa kvôli tomu nemenia.

**Spustenie:**
1. stage `e5` (vývoj + výber);
2. `43_e5_report.py vyber` zapíše report a, ak je beh platný (§ 9), `44_E5_VYBER.json` (prahy, víťaz, náhradník,
   odtlačok kódu, sha vstupov, commit);
3. commit výberu;
4. stage `e5c` z toho istého worktree. Štart odmietne, keď:
   - `44_E5_VYBER.json` nie je commitnutý;
   - výber nemá víťaza;
   - odtlačok kódu alebo sha vstupov sa líšia od výberu;
5. `43_e5_report.py potvrdenie` (odmietne zmenený výber a beh s iným kódom či vstupmi).

**Počty svetov podľa výsledku výberu:**
- bez víťaza: `e5c` 0 svetov, spolu 10 800;
- s víťazom (a prípadne náhradníkom): `e5c` 5 400 svetov, oba filtre sa hodnotia na tej istej sade; spolu 16 200.

## 6. Metriky (bod 4)

Všetky podiely s presným CP (Clopper–Pearson). Párové rozdiely na tých istých svetoch:
- filter je podmnožina, preto presný CP z nesúhlasných párov;
- nevnorené porovnania (D − A) cez Newcombe.

CP interval je zároveň MC neistota simulácie (svety sú nezávislé).

### 6.1 Chyby filtra bez ohľadu na ostatné kroky (svety s kandidátom kroku 4)

- falošný poplach pri stabilnej výhode, aj podľa PF a N, a zvlášť podľa pravdy kandidáta (PF_post > 1,00 / ≤ 1,00;
  pri PF 1,30 má časť kandidátov kroku 4 zanikajúcu výhodu a poplach je tam správny);
- poplach pri prirodzenom drawdowne (horný kvartil v bunke);
- zamietnutie dočasného oslabenia so zotavením;
- zachytenie zanikajúcej výhody pri neskorej strate (bunky N 1 000 a 3 000): celkom, podľa N, režimu a T, podľa času
  nástupu (stred B / začiatok B); referenčná bunka N 2 000 zvlášť, do pravidiel § 7 nevstupuje;
- poplach pri ranej strate (len informatívne).

### 6.2 Chyby medzi kandidátmi, ktorí prešli ostatnými krokmi

- poplach pri stabilnej výhode medzi 🟡 A a 🟡 C;
- zachytenie zániku medzi 🟡 A, C a E.

### 6.3 Celý proces

- **M3** A → B, C → D, E → F: počet schválení zanikajúcej výhody bez filtra a s ním. Absolútne zníženie v b. b.
  s presným intervalom, celkom aj podľa N.
- **Strata sily** pri stabilnej PF 1,30 / 1,50 / 1,75 (N 1 000 + 3 000, aj zvlášť) a v referenčných bodoch.
- Strata pri prirodzenom drawdowne a pri dočasnom oslabení.
- **Výhoda schválených po trezore:**
  - medián populačného a realizovaného PF po B, bez filtra a s ním;
  - podiel schválených so zanikajúcou výhodou.
- Schválenia ranej straty (PF_B ≤ 1,00) s filtrom. Filter ich nemôže zvýšiť (podmnožina), preto len informatívne.

### 6.4 Kombinácie na tých istých svetoch (bod 6)

| | proces |
|---|---|
| A | produkcia |
| B | produkcia + filter |
| C | K8 · diag |
| D | K8 · diag + filter |
| E | bez WF (výskumné) |
| F | bez WF + filter (výskumné) |

- Pre víťaza (a na potvrdení pre oba vybrané filtre): 🟡 v každej skupine.
- Párové rozdiely D − A a B − A v absolútnych b. b.
- E a F sú len výskumné, nikdy nie kandidát smernice.

### 6.5 Čas do detekcie

Na svetoch so zanikajúcou výhodou (neskorá strata):
- sekvenčný filter: prvý kontrolný bod nad prahom;
- jednorazový filter: koniec B (rozhoduje raz).

Výstup:
- obchody B od nástupu degradácie a dni od nástupu (medián, p90), len z poplachov po nástupe;
- počet poplachov pred nástupom zvlášť (do časov detekcie nevstupujú).

Mediány PF po trezore (§ 6.3) majú pre víťaza bootstrapový 95 % interval rozdielu (svety, 2 000 opakovaní).

## 7. Rozhodovacie pravidlá (vopred, bod 7)

**Prípustnosť** (výberová sada, intervaly s Bonferronim 0,05/19). Variant je prípustný, keď platí:
1. **Ochrana:**
   - pri neskorej strate (neskoré bunky N 1 000 a 3 000, zanikajúca výhoda; bez referenčnej bunky N 2 000) zníži M3
     aspoň o polovicu: dolná CP hranica podielu zachytených medzi schválenými so zanikajúcou výhodou ≥ 50 %
     (tento podiel je presne relatívne zníženie M3; pri 10 schváleniach to vyžaduje zachytiť všetkých 10);
   - platí to pre produkciu aj K8 · diag;
   - proces s < 10 schváleniami zanikajúcej výhody bez filtra je nehodnotiteľný a vynechá sa;
   - ak sú nehodnotiteľné oba, variant nie je prípustný.
2. **Sila:**
   - pri stabilnej výhode PF 1,50 aj 1,75 (N 1 000 + 3 000 spolu, 400 svetov) je horná hranica straty sily ≤ 5 b. b.
     pre produkciu aj K8 · diag;
   - v podmnožine s prirodzeným drawdownom (PF 1,50 a 1,75, N 1 000 a 3 000) ≤ 10 b. b.
3. **Dočasné oslabenie:** horná hranica straty schválení ≤ 10 b. b. (produkcia aj K8 · diag).

Zmeny proti v1:
- Bod 2 je spojený cez N. Pri 200 svetoch na bunku by Bonferroniho horná hranica 5 b. b. pripustila najviac jednu
  stratu, teda nerealistickú presnosť. Výsledok podľa N sa uvedie.
- Bod 4 v1 (raná strata) vypadol ako kritérium: filter schválenia len ubera, takže ochranu ranej straty zhoršiť
  nemôže. Uvádza sa informatívne.

**Výber víťaza:**
- najväčšie absolútne zníženie M3 pri K8 · diag (C → D) medzi prípustnými;
- **remíza** = do 1 b. b. od najlepšieho; rozhodne menšia strata sily C pri PF 1,50, potom jednoduchší filter
  (F1 < F3 < F2 < F10 < F9 < F4 < F5 < F7 < F6 < F8 < F11), potom poradie v zozname;
- **náhradník** = najlepší prípustný z inej rodiny, rovnakým pravidlom; F11 patrí do rodiny F1 aj F7;
- do potvrdenia idú najviac dva.

**Žiadny prípustný filter:**
- výsledkom je mapa chýb;
- `e5c` sa nespúšťa a jej seedy ostanú nepoužité;
- nový variant ani iný prah sa po pohľade na výberovú sadu nepridá.

**Viacnásobné porovnania:** Bonferroni cez 19 variantov pri výbere. Na potvrdení individuálne 95 % intervaly, lebo
idú najviac dva vopred zafixované filtre a každý sa hodnotí samostatne.

**Potvrdenie:**
- jediný beh s prahmi z `44_E5_VYBER.json`;
- filter je potvrdený, ak body 1–3 platia s individuálnymi 95 % intervalmi;
- inak je nepotvrdený a neodporúča sa.

**Žiadny výsledok nemení produkciu.** Potvrdený filter je len kandidát pre návrh finálnej smernice V3 a pre nezávislé
overenie na nových mechanizmoch generovania.

## 8. Ochrana proti preučeniu výberu metódy

- Tri sady seedov sú disjunktné.
- Prahy sú len z vývojovej sady.
- Zoznam 19 variantov a pravidlá § 7 sú pevné.
- Bonferroni pri výbere.
- `44_E5_VYBER.json` sa commitne pred vznikom potvrdzovacích svetov a `e5c` bez neho neštartuje.
- 44 nesie sha metodiky a kódu analýzy (41, 43, 17_e2_report); potvrdenie s inými odmietne.
- Analýza `potvrdenie` odmietne necommitnutý alebo zmenený výber.

## 9. Platnosť a výstupy

**Platnosť** (report § 0):
- 🟡 K8 · diag stabilnej PF 1,50 / N 1 000 bez preukázanej nezhody s bunkou platnosti E3 (800 svetov):
  neplatné, ak 99 % Newcombov interval rozdielu vylučuje 0 a zároveň |Δ| ≥ 5 b. b. E5 a E3 počítajú bunku tým istým
  mechanizmom, takže test hľadá chybu implementácie; pravdepodobnosť falošnej neplatnosti je ≈ 1 % (simulácia: 0,9 % pri 400, 1,1 % pri 200 svetoch; v1 požadovala
  celý interval v ± 10 b. b., čo by pri 400 / 200 svetoch zneplatnilo náhodou ≈ 19 % / 54 % behov — kontrola C);
- medián PF optima po B v každej bunke v tolerancii 0,02 od cieľa (T, pri stabilných a dočasných PF optima);
- riadky presne podľa plánu stage, izolácia (každá koncová meta má `isolation_ok`), jeden odtlačok kódu, rovnaké
  vstupy vo všetkých segmentoch, posledný segment neprerušený a bez chýb;
- tvrdé prerušenie (výpadok, kill) nechá štartovú meta bez koncovej. Je to **prerušenie, nie porušenie izolácie**:
  pokračovanie `cmd_run` povolí len s tým istým kódom a vstupmi a každý riadok nesie odtlačok. Počet prerušených
  segmentov report uvedie;
- beh ide pod `caffeinate -i` z izolovaného worktree; `e5c` z toho istého worktree, `44_E5_VYBER.json` sa commitne do
  jeho vetvy (odtlačok kódu musí ostať rovnaký);
- príkazy: `TRADEBOT_CALIBRATION_WORK=/Users/martin/IBS/tester/calibration_work .venv/bin/python -m
  tester.calibration.cli run --stage e5 --jobs 5` a analýza s tou istou premennou z worktree.

**Dôsledok neplatnosti (vopred):**
- report sa zapíše s označením „beh nie je platný na výber“;
- `44_E5_VYBER.json` sa nezapíše a `e5c` sa nespustí;
- príčina sa opíše a nový beh je nová registrácia (nové seedy, kontrola A → B → C).

**Výstupy:**
- `43_E5_VYBER_report.md`, `43_e5_vyber.json`, `44_E5_VYBER.json` (commitnutý výber);
- `45_E5_POTVRDENIE_report.md`;
- výklad `46_E5.md`;
- riadky v [EXPERIMENTY.md](EXPERIMENTY.md).

## 10. Väzby a obmedzenia

- Filter má zmysel len tam, kde smernica niečo schvaľuje (E3: N ≥ 1 000 pri PF ≥ 1,50).
- Ochrana (degradácia) sa meria len pri PF optima 1,50 a N 1 000 / 2 000 / 3 000. Pri PF 1,75 a pri N 750 sa meria
  len strata sily, nie ochrana.
- Syntetický svet: binárna rodina, degradácia = zmena pravdepodobnosti výhry optima.
- Monitoring po nasadení (denný stop, CUSUM naživo) nie je predmetom E5. Čas do detekcie sekvenčných filtrov je preň
  podkladom.

## 11. Mimo E5: finálne porovnanie variantov WF (bod 8; plán, nespúšťa sa)

Samostatný experiment pre návrh finálnej kandidátskej smernice V3. Má vlastnú metodiku, seedy a kontrolu A → B → C.

**Varianty** na tých istých svetoch:
- WF tvrdé proti diagnostickému (stabilita ako podmienka proti len hláseniu);
- K4 proti K8;
- produkčné WFE;
- alternatívne WFE (napr. pomer mediánov OOS/IS, podiel kladných okien);
- diagnostické WFE;
- každý variant samostatne a v kombinácii s filtrom vybraným v E5.

**Metriky:**
- ochrana (FP pri nulovej výhode, M3 pri degradácii);
- sila podľa N a PF (mriežka E3);
- výhoda schválených po trezore.

**Podmienky:**
- E5 dokončené a potvrdené;
- výsledok ide len do návrhu V3, produkcia sa nemení.
