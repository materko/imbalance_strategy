# 41 — Metodika E5: detekcia degradácie výhody pred nasadením (NA SCHVÁLENIE, 16. 12. 2026)

**Stav:**
- **Detailná metodika na schválenie. Nespúšťa sa.** Vychádza z návrhu [32_NAVRH_E5.md](32_NAVRH_E5.md) a z výsledkov
  E2 ([18](18_E2.md), [24](24_INTERPRETACIA_E2.md)), E1H ([28](28_E1H.md)) a E3 ([39](39_E3.md)).
- Pred spustením treba:
  - schválenie;
  - kód (`tester/calibration/e5.py`, stage `e5`) a report (`43_e5_report.py`);
  - kontrolu A → B → C a commit;
  - predštartovú kontrolu seedov.
- Produkčná smernica, WF, trezor ani stratégie sa nemenia. Výsledky sú vývojové. Zmena smernice by vyžadovala
  nezávislé overenie na nových mechanizmoch generovania (seedy 10 000 000+).

## 1. Cieľ a otázky

**Cieľ:** znížiť pravdepodobnosť schválenia stratégie, ktorej populačná výhoda pred nasadením zaniká (metrika M3:
🟡 pri PF po trezore < 1,00), bez neprimeranej straty sily a bez zamietania stabilných výhod pre prirodzené stratové
obdobia.

| | otázka |
|---|---|
| H5a | Zníži filter M3 pri neskorej degradácii (produkcia aj K8 · diag)? O koľko, párovo na tých istých svetoch? |
| H5b | Koľko stabilných výhod filter zamietne navyše (falošné zamietnutie), aj pri prirodzenom drawdowne a dočasnom oslabení so zotavením? |
| H5c | Ako rýchlo filter degradáciu zachytí (obchody a mesiace od nástupu) a s akými falošnými poplachmi? |
| H5d | Koľko obchodov v trezore treba na spoľahlivú detekciu podľa hĺbky degradácie? |
| H5e | Aká je výkonnosť schválených po trezore (populačne a realizovane) s filtrom a bez neho? |
| H5f | Aký je prínos filtra k WF (produkcia, K8 · diag, bez WF)? Nahrádza alebo dopĺňa ochranu WF pri neskorej strate? |

## 2. Zásady (vopred)

1. **Žiadny filter nepoužije budúcu informáciu.** Vidí len obchody kandidáta na L, vo WF a v B do konca trezoru.
2. **Obdobie po trezore** (12 syntetických mesiacov ako v E2) slúži **výhradne na hodnotenie** (pravda PF_post,
   realizovaný PF po B).
3. **Kalibrácia filtrov na úplnej populácii svetov s kandidátom**, nie na schválených. Realizované hodnoty schválených
   sú v trezore výberom nadhodnotené o ≈ 0,12 PF ([24](24_INTERPRETACIA_E2.md) § 3).
4. **Preučenie výberu metódy:**
   - tri oddelené sady seedov (vývoj, overenie výberu, potvrdenie);
   - vopred pevný zoznam kandidátov a parametrov;
   - prahy podľa pravidla falošného poplachu, nie podľa výsledku;
   - Bonferroni cez počet variantov pri výbere.
5. Filter je **doplnková podmienka** k trezoru. Produkcia sa nemení.

## 3. Svety (existujúce mechanizmy E2, jedna nová poloha medzery)

**Základ:**
- svet E2 r150 (binárna RR 1,5, náklad 0,0329 R, MNQ), `e2.DegradedWorld`;
- N optima na L 1 000 a 3 000. Pri N ≤ 750 je podľa E3 sila produkcie < 20 % pri PF ≤ 1,50 a schválení by bolo
  priveľa málo;
- základný PF optima 1,50.

| skupina | scenár | úrovne | čo filter má robiť |
|---|---|---|---|
| **stabilná výhoda** | bez degradácie (úroveň 1,50 pri PF optima 1,30 / 1,50 / 1,75) | PF 1,30, 1,50, 1,75 | **neprekážať** |
| **prirodzený drawdown** | podmnožina stabilných svetov s najhlbším realizovaným drawdownom v B (horný kvartil v rámci bunky) | — | neprekážať |
| **dočasné oslabenie a zotavenie** | `gap` E2 (stredná tretina B bez výhody, potom T 1,50) a **nová poloha medzery: prvá tretina B** (podtrieda v `e5.py`, `e2.py` sa nemení) | T 1,50 po medzere | neprekážať (výhoda po B ostáva) |
| **neskorá strata** | `linear_inside`, `sudden_inside`, `linear_trans` | T 1,00 a 0,90 | **zachytiť** |
| **raná strata** | `sudden_trans` | T 1,00 | trezor už chráni; filter nemá pridať falošné poplachy (kontrola) |

**Pravda pre hodnotenie** (populačná, kandidát kroku 4):
- zanikajúca výhoda = PF_post ≤ 1,00;
- stabilná výhoda = PF_B aj PF_post ≥ 1,10 (ako E2).

## 4. Kandidátske filtre (vopred pevný zoznam, 18 variantov)

Každý filter dostane obchody kandidáta (R v poradí uzavretia) z L, WF a B a vráti „degradácia áno / nie“. Stratégia
prejde smernicou s filtrom len pri „nie“.

| # | filter | štatistika („degradácia“, ak …) | varianty |
|---|---|---|---|
| F1 | posledných x % B | t priemeru R posledných x % obchodov B (HAC NW pravidlo) < c | x ∈ {10, 20, 30, 50} % |
| F2 | kĺzavý PF | minimum PF v kĺzavom okne w obchodov cez B < c | w ∈ {100, 200} |
| F3 | kĺzavá expectancy | horná 1 − α hranica priemeru R v poslednom okne w obchodov < 0 | w ∈ {100, 200} |
| F4 | časovo vážený priemer | t lineárne váženého priemeru R v B (váhy rastú v čase) < c | — |
| F5 | exponenciálne váženie | t EWMA priemeru R, polčas h obchodov < c | h ∈ {50, 150} |
| F6 | štrukturálna zmena | sup-F zlomu priemeru R v L ∪ B (Andrews 1993, orezanie 15 %) významný na hladine c a priemer po zlome ≤ 0 | — |
| F7 | CUSUM | Page CUSUM poklesu priemeru R proti priemeru L, hranica h kalibrovaná na ARL₀ | ARL₀ ∈ {2 000, 5 000} obchodov |
| F8 | bayesovská detekcia zmeny | BOCPD (Adams–MacKay 2007), normálny-gama model, hazard 1/λ; P(priemer aktuálneho režimu ≤ 0) > π* | λ ∈ {300, 1 000} |
| F9 | trend v B | t sklonu regresie R na poradí obchodu v B (HAC) < −c | — |
| F10 | rozdiel polovíc B | t rozdielu priemerov B1 − B2 (HAC) > c | — |
| F11 | kombinácia | F1 (50 %) ∧ F7 (ARL₀ 5 000): obe hlásia degradáciu | — |

- **HAC:** produkčné pravidlo NW `⌊4(n/100)^{2/9}⌋`. Ako citlivosť EWC s t_ν, najodolnejšie podľa E1H.
- **Kalibrácia prahov c, h, π\*:** na vývojovej sade, aby **falošný poplach na stabilnej výhode PF 1,50 bol 5 %**
  (sekundárne 2 % a 10 %), zvlášť pre N 1 000 a 3 000. Prah je kvantil štatistiky na stabilných svetoch, nie výsledok
  na degradovaných.
- **Porovnanie pri rovnakom falošnom poplachu.** Ako referencia sa uvedú aj prirodzené prahy (t < 0, PF < 1).

## 5. Rozsah, seedy, čas (pevný po schválení)

- **Bunky:**
  - stabilná 3 PF × 2 N = 6;
  - neskorá 3 režimy × 2 T × 2 N = 12;
  - dočasná 2 polohy × 2 N = 4;
  - raná 1 × 2 N = 2;
  - spolu **24 buniek**.
- **Svetov:** 200 na bunku a sadu × 3 sady = **14 400** (vývoj 4 800, overenie výberu 4 800, potvrdenie 4 800).
- **Seedy:** 4 500 000 – 4 699 999, rezervované v registri. Vývoj 4 500 000+, overenie 4 560 000+, potvrdenie
  4 620 000+. Predštartová kontrola. Dymové testy len 4 900 000+.
- **Čas:** ≈ 6 s na svet (N 1 000) až 10 s (N 3 000), ≈ 32 h CPU, ≈ 6 h pri 6 procesoch.
  - Filtre sú lacné, ak sa uložia obchody kandidáta v B a na L (R a časy, ≈ 10 kB na svet).
  - Prahy a filtre sa potom prepočítajú bez novej simulácie.

## 6. Metriky (všetky s CP 95 % alebo Newcombovým intervalom)

- **M3 s filtrom a bez neho:** P(🟡 ∧ filter „nie“ | PF_post ≤ 1,00) pre produkciu, K8 · diag a bez WF. Párový rozdiel
  na tých istých svetoch (presný CP z nesúhlasných párov, filter je podmnožina).
- **Zachytenie bez ohľadu na schválenie:** P(filter „áno“ | PF_post ≤ 1,00) na všetkých svetoch s kandidátom.
  Schválení je pri neskorej strate málo, takže táto metrika nesie väčšinu informácie.
- **Falošné zamietnutie:** P(filter „áno“ | stabilná výhoda) celkom, pri prirodzenom drawdowne (horný kvartil) a pri
  dočasnom oslabení so zotavením. Strata sily = P(🟡) − P(🟡 ∧ filter „nie“) pri stabilnej výhode.
- **Rýchlosť detekcie:** filter spustený postupne po každom obchode B. Prvý poplach po nástupe degradácie v obchodoch
  a mesiacoch (medián, p90). **ARL₀** = obchody do prvého poplachu na stabilných svetoch.
- **Potrebný počet obchodov:** krivka zachytenia podľa obchodov B od nástupu a podľa hĺbky (T 1,00 a 0,90).
  Najmenší počet pre 80 % zachytenia.
- **Výkonnosť po trezore schválených:** populačný a realizovaný PF_post (medián), podiel stratových, s filtrom a bez
  neho.
- **Prínos k WF:** všetky metriky pre produkciu, K8 · diag a bez WF. Ukáže, či filter + K8 · diag dosiahne ochranu
  produkcie pri neskorej strate pri vyššej sile.

## 7. Rozhodovacie pravidlá (vopred)

**Výber na overovacej sade.** Filter je kandidát, ak pri N 1 000 aj 3 000:
1. zníži M3 pri `linear_inside` T 1,00 (produkcia aj K8 · diag) aspoň o polovicu, s dolnou hranicou párového rozdielu
   > 0;
2. pri stabilnej výhode PF 1,50 a 1,75 zvýši zamietnutie najviac o 5 b. b. (horná hranica párového rozdielu),
   aj v podmnožine s prirodzeným drawdownom najviac o 10 b. b.;
3. pri dočasnom oslabení so zotavením zvýši zamietnutie najviac o 10 b. b.;
4. nezhorší ochranu pri ranej strate (FP_B ostáva 0 / horná < 1 %).

- Intervaly na overovacej sade sú Bonferroniho cez 18 variantov.
- **Výber:** najviac dvaja kandidáti s najväčším znížením M3 pri splnení 2–4. Pri viacerých sa neurčuje víťaz nad
  rámec tohto pravidla.

**Potvrdenie:** jediný beh vybraných filtrov s pevnými prahmi na potvrdzovacej sade.
- Potvrdené, ak body 1–4 platia s individuálnymi 95 % intervalmi.
- Inak nepotvrdené. Výsledok sa uvedie, filter sa neodporúča.

**Žiadny výsledok nemení produkciu.** Potvrdený filter je kandidát na nezávislé overenie na nových mechanizmoch
generovania.

## 8. Ochrana proti preučeniu výberu metódy

- Tri sady seedov sú disjunktné.
- Prahy sa kalibrujú len na vývojovej sade a na overovacej ani potvrdzovacej sa nemenia.
- Zoznam 18 variantov je pevný, nový variant po pohľade na overovaciu sadu nie je prípustný.
- Bonferroni cez 18 variantov pri výbere.
- Potvrdzovacia sada sa otvorí raz.

## 9. Platnosť a výstupy

- **Platnosť:**
  - stabilné bunky PF 1,50 / N 1 000 majú 🟡 K8 · diag v zhode s E2 a E3 (± 10 b. b., Newcombe);
  - degradované bunky majú PF_post optima v tolerancii 0,02 od T;
  - izolácia a jeden odtlačok kódu.
- **Výstupy:**
  - report `43_E5_report.md`, výklad `44_E5.md`;
  - mapa „zníženie M3 proti strate sily“ pre každý filter;
  - krivky detekcie;
  - riadok v [EXPERIMENTY.md](EXPERIMENTY.md).

## 10. Väzby a obmedzenia

- N a sila podľa E3: filter má zmysel len tam, kde smernica vôbec niečo schvaľuje (N ≥ 1 000 pri PF ≥ 1,50).
- Syntetický svet: binárna rodina, degradácia výhody ako zmena pravdepodobnosti výhry. Iné tvary (rast volatility
  bez zmeny výhody, režimové striedanie) nie sú pokryté.
- Monitoring po nasadení (denný stop, CUSUM naživo) nie je predmetom E5. Výsledky CUSUM a BOCPD sú však preň
  podkladom.
