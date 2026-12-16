# 32 — Návrh E5: detekcia degradácie výhody pred nasadením (NÁVRH, 16. 12. 2026)

**Stav:**
- Len metodický návrh podľa bodu 5 pokynu zo 16. 12. 2026. **Nespúšťa sa.**
- Pred spustením treba samostatné schválenie, commitnutú metodiku, oddelené seedy a kontrolu A → B → C.
- Produkčná smernica, WF, trezor ani stratégie sa nemenia.

## 1. Prečo a cieľ

- E2 ukázal, že pri neskorej strate výhody smernica schváli stratégie, ktorých populačná výhoda po trezore zanikla
  (M3 v [24](24_INTERPRETACIA_E2.md)):
  - `linear_inside` T 1,00: produkcia 5,5 %, K8 · diag 17 %;
  - `sudden_inside` a `linear_trans`: K8 · diag 2,25 %.
- Trezor hodnotí priemer B, ktorý je ešte kladný. Pokles medzi B1 a B2 je pritom skutočný a viditeľný (populačne
  1,44 → 1,16).
- **Cieľ:** znížiť pravdepodobnosť schválenia stratégie, ktorej výhoda pred nasadením zaniká, bez neprimeranej straty
  sily. Filter nesmie zamietať kvalitnú stratégiu len pre prirodzené stratové obdobie.

## 2. Zásady (vopred)

1. **Žiadny filter nepoužije budúcu informáciu.** Vidí len to, čo smernica pri rozhodnutí: L, WF, B, obchody do konca
   B.
2. **Syntetické obdobie po trezore** (12 mesiacov, ako v E2) slúži **výhradne na hodnotenie**: populačná pravda
   PF_post a realizovaný výsledok po B.
3. **Kalibrácia na úplnej populácii svetov, nie na schválených.** Realizované hodnoty schválených sú v trezore výberom
   nadhodnotené o ≈ 0,12 PF ([24](24_INTERPRETACIA_E2.md) § 3).
4. **Ochrana proti preučeniu výberu metódy** (§ 7): tri oddelené sady seedov (vývoj, overenie výberu, potvrdenie),
   vopred pevný zoznam kandidátov, prahy kalibrované pravidlom a nie podľa výsledku.
5. Filter je **doplnková podmienka** k súčasnému trezoru, nie jeho náhrada. Produkcia sa nemení, kým E5 neprejde
   potvrdením a nezávislým overením na nových mechanizmoch generovania.

## 3. Scenáre (svety E2 a ich rozšírenie z existujúcich mechanizmov)

| skupina | scenáre | čo filter má robiť |
|---|---|---|
| **stabilná výhoda** | PF 1,15 / 1,30 / 1,50 bez degradácie; to isté s GARCH, s denným Markovom (`ac_mid`) a s ťažkými chvostmi | **neprekážať** (zamietnutie = falošný poplach) |
| **prirodzený drawdown** | stabilná výhoda, svety s najhlbším drawdownom v B (horný decil podľa realizácie, výber podľa realizácie, nie pravdy) | neprekážať |
| **dočasné oslabenie a zotavenie** | `gap_trans` (stredná tretina B bez výhody, potom návrat T); nový variant „pokles na začiatku B a zotavenie“ z toho istého mechanizmu (posunutá medzera) | neprekážať, ak je výhoda po B |
| **raná strata** | `sudden_wf`, `sudden_trans`, `regime_trans`, `cost_trans` | trezor už chráni; filter nemá pridať falošné poplachy |
| **neskorá strata** | `sudden_inside`, `linear_trans`, `linear_inside` pri T 0,80–1,10 | **zachytiť** |
| **pomalý pokles bez straty** | `linear_*` pri T 1,15–1,30 | neprekážať (výhoda po B ostáva) |

- Mechanizmy sú zo `world.py` a `e2.DegradedWorld`. Rozšírenie je len nová poloha medzery `gap`.
- N v B: 300 / 690 / 1 500 obchodov, frekvencie a dĺžky z E3.
- **Pravda pre hodnotenie:**
  - zanikajúca výhoda = PF_post ≤ 1,00;
  - stabilná = PF_B aj PF_post ≥ 1,10 (ako E2).

## 4. Kandidátske filtre (vopred pevný zoznam)

Každý filter vráti „degradácia áno / nie“ len z obchodov L ∪ WF ∪ B v poradí. Stratégia prejde smernicou len pri
„nie“.

| # | filter | štatistika | parameter (vopred) |
|---|---|---|---|
| F0 | pôvodný trezor | — (referencia) | — |
| F1 | posledných x % B | t priemeru obchodov posledných x % B < c (jednostranne) | x ∈ {10, 20, 30, 50} % |
| F2 | kĺzavý PF | minimum PF v kĺzavom okne w obchodov cez B < c | w ∈ {100, 200} |
| F3 | kĺzavá expectancy | horná hranica (1 − α) priemeru R v poslednom okne w < 0 | w ∈ {100, 200} |
| F4 | časovo vážený priemer | t priemeru s lineárnymi váhami rastúcimi v čase B | — |
| F5 | exponenciálne váženie | t EWMA priemeru, polčas h obchodov | h ∈ {50, 150} |
| F6 | štrukturálna zmena | sup-F (Andrews 1993) zmeny priemeru v L ∪ B s orezaním 15 %; degradácia, ak je zlom významný a priemer po zlome ≤ 0 | — |
| F7 | CUSUM | Page CUSUM poklesu priemeru proti priemeru L, hranica h kalibrovaná na ARL₀ | ARL₀ ∈ {2 000, 5 000} obchodov |
| F8 | bayesovská detekcia zmeny | BOCPD (Adams–MacKay 2007), normálne-gama model, hazard 1/λ; degradácia, ak P(priemer aktuálneho režimu ≤ 0) > π* | λ ∈ {300, 1 000} |
| F9 | trend v B | t sklonu regresie R na čase (HAC) < −c | — |
| F10 | rozdiel B1 − B2 | t rozdielu priemerov polovíc B (HAC) > c | — |
| F11 | kombinácia | F1 (50 %) ∧ F7: obe musia hlásiť degradáciu | — |

- **Prahy c, h, π* sa nekalibrujú podľa výsledku.** Pravidlo: falošný poplach na stabilných výhodách (PF 1,30,
  vývojová sada) = **5 %**, sekundárne 2 % a 10 %.
- Všetky filtre sa porovnávajú pri **rovnakej miere falošných poplachov** (§ 5). Na porovnanie bez nej sa uvedú aj
  prirodzené prahy (napríklad t < 0).
- Odolnosť: HAC (pravidlo z E1H) tam, kde ide o t.

## 5. Metriky

- **P(schválenie | zanikajúca výhoda)** (M3) s filtrom a bez neho. Párový rozdiel na tých istých svetoch.
- **P(zamietnutie | stabilná výhoda)**: falošné zamietnutie kvalitnej stratégie, osobitne pri prirodzenom drawdowne
  a dočasnom oslabení so zotavením.
- **Rýchlosť detekcie:** pri postupnom spracovaní obchodov B počet obchodov a mesiacov od nástupu degradácie po
  poplach (medián, p90).
- **Falošné poplachy** pri postupnom spracovaní: ARL₀ na stabilných svetoch.
- **Potrebný počet obchodov:** krivka sily detekcie podľa N v B a hĺbky degradácie (T). Najmenšie N pre 80 %
  detekciu pri T 1,00.
- **Výkonnosť po trezore** schválených (populačný aj realizovaný PF_post, medián a podiel stratových) s filtrom
  a bez neho.
- **Dodatočný prínos oproti WF:** všetko pre produkciu (WF prod) aj K8 · diag a pre variant bez WF. Ukáže, či filter
  nahrádza alebo dopĺňa ochranu, ktorú WF dáva pri neskorej strate (H2b, D 17,5 b. b.).

## 6. Rozhodovacie pravidlá (návrh)

Filter je kandidát, ak na overovacej sade (§ 7):
1. zníži M3 pri `linear_inside` T 1,00 (produkcia aj K8 · diag) aspoň o polovicu, s dolnou hranicou párového
   rozdielu > 0;
2. pri stabilnej výhode PF 1,30 a 1,50 zvýši zamietnutie najviac o 5 b. b. (horná hranica párového rozdielu);
3. pri dočasnom oslabení so zotavením zvýši zamietnutie najviac o 10 b. b.;
4. nezhorší ochranu v ranom režime (FP_B ostáva v limite 1 %).

Ak kandidátov je viac, **neurčuje sa víťaz** na overovacej sade. Uvedú sa všetci a do potvrdenia idú najviac dvaja,
vopred určení pravidlom (najväčšie zníženie M3 pri splnení 2–4).

## 7. Preučenie výberu metódy

- **Tri sady seedov z nového podrozsahu 4 500 000 – 4 699 999** (oprava 16. 12. 2026: 4 000 000 – 4 200 099
  použil confirm_alt; E3 má 4 300 000 – 4 499 999, dymové 4 900 000+):
  - **vývoj:** kalibrácia prahov podľa pravidla falošného poplachu;
  - **overenie výberu:** vyhodnotenie všetkých kandidátov a výber podľa § 6;
  - **potvrdenie:** jediný beh vybraných filtrov s pevnými prahmi.
- Výber z ≈ 20 variantov (F1–F11 × parametre) je viacnásobné porovnanie. Na overovacej sade sa intervaly zúžia
  Bonferronim cez počet variantov.
- Nezávislé overenie na nových mechanizmoch generovania (seedy 10 000 000+) ostáva podmienkou pred akýmkoľvek
  nasadením.

## 8. Rozsah a cena (odhad)

- Svety E2 s uloženými obchodmi B (nie len súhrnmi): ≈ 6,4 s CPU na svet.
- ≈ 60 buniek (scenár × T × N) × 200 svetov × 3 sady ≈ 36 000 svetov, ≈ 64 h CPU, ≈ 11 h pri 6 procesoch.
- Filtre sú lacné. Ak sa obchody B uložia, prahy aj filtre sa prepočítajú bez novej simulácie.

## 9. Väzby a poradie

- **Až po E1H a E3:** HAC pravidlo pre filtre berie z E1H, N a frekvencie z E3.
- E5 nerieši sledovanie po nasadení (denný stop, monitoring naživo). CUSUM a BOCPD sú však prirodzené aj pre
  monitoring a výsledok E5 sa dá použiť ako podklad.
