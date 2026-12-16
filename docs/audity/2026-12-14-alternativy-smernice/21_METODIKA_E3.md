# 21 — Metodika E3: štatistická sila a ochrana podľa počtu obchodov, frekvencie a TF (NÁVRH, 15. 12. 2026, aktualizované 16. 12. 2026)

**Stav:**
- **Návrh na schválenie. Nespúšťa sa.** Pred spustením treba schválenie, kontrolu A → B → C, commit konečnej
  metodiky a kódu a zápis do [EXPERIMENTY.md](EXPERIMENTY.md).
- Záväzné vstupy:
  - [14_DLHODOBY_PLAN.md](14_DLHODOBY_PLAN.md) § 1 a 2 (TF 2m–4h, zoznam N vrátane 150, faktory, tri stavy);
  - výsledky E1 ([12](12_E1.md)) a E2 ([18](18_E2.md));
  - diagnostika L ([15](15_L_DIAGNOSTIKA.md), [20](20_DODATOCNE.md) § 2).
- Produkčné prahy, WF, trezor, stratégie, register, hub ani chránené dáta sa nemenia. Trezory sa neotvárajú.
- Výsledky E3 sú vývojové. Pred akoukoľvek zmenou smernice treba nezávislé potvrdenie na seedoch 10 000 000+
  a na nových mechanizmoch generovania.

## Aktualizácia 16. 12. 2026 (po E2-RT, E1H a doplnení výkladu E2)

- **E2-RT** ([23](23_E2RT.md)): ochrana pri režimovej zmene je preukázaná. E3 preto netreba rozširovať o režimy.
- **E1H** ([28](28_E1H.md)):
  - produkčné t je v realistických rodinách prevažne konzervatívne;
  - liberálne je len pri spoločnom stave dňa a N 3 000 (1,64×) a pri silnej kladnej závislosti;
  - E3 preto meria **produkčné t a ako sekundárne aj min(EWC, mesačné) s t-referenciou** (najodolnejšie v E1H).
    Ide len o porovnanie, nie zmenu kroku;
  - **záporná autokorelácia obchodov** sa dá generovať mechanizmom E1 (skrytý stav s φ < 0, `mkn10`), takže E3-C ju
    teraz pokrýva (§ 2, E3-C).
- **Diagnostika L** ([25](25_L_DEDUP.md)):
  - na 4h test autokorelácie nevie zistiť ani ρ₁ 0,10 (sila 2 %);
  - E3-C preto pri nízkofrekvenčných profiloch použije **ten istý rozsah závislosti ako pri krátkych TF**, nie
    „nezávislé“ ako jedinú úroveň.
- **Výklad E2** ([24](24_INTERPRETACIA_E2.md)): pri hodnotení E3 sa rozlišujú metriky M1–M4. Ochrana H3c je M1 (PF 1,00
  bez degradácie). Degradácia patrí E5, nie E3.
- **E1R** ([31](31_E1R.md)): korekcia rodiny drží s veľkou rezervou a k_eff je platné. E3 hodnotí jednu hypotézu pri
  produkčnom prahu t_req. Preklad H3h uvedie, že skutočný prah na trezore rastie s otvoreniami (m = k_eff +
  otvorenia + pozretia), takže sila v E3 je horná hranica pre neskoré otvorenia.
- **Zachované:** nízkofrekvenčné stratégie a **všetky TF 2m–4h**, vrátane 4h (medián 45 obchodov za rok) a výnimky
  20 obchodov za rok.
- **Dymové a pilotné behy** od 16. 12. 2026 len v rozsahu **4 900 000 – 4 999 999** (§ 7).

- **Doplnenie 16. 12. 2026 (pri registrácii E3-A/B, [37](37_METODIKA_E3AB.md)):** do **E3-C** sa presúvajú
  - citlivosť na rodinu výsledkov (GARCH, režimy), ktorú svet E2 nepodporuje;
  - proces s výnimkou 20 obchodov za rok (hľadanie s min. 20, t_req + 0,5);
  - **kontrolovaný experiment s rôznymi dĺžkami histórie** pri rovnakom generátore a porovnateľných ostatných
    podmienkach (syntetický kalendár s rovnakým WF, pomerom B/L, frekvenciou a prahom; mení sa len dĺžka).
  E3-B (6E proti MNQ) je len porovnanie dvoch trhov s rozdielnou históriou.

## 0. Prečo E3 a čo z E1/E2 preberá

- **E1:** sila trezoru určuje N, nie dĺžka. 80 % pri PF 1,42 potrebuje ≈ 775 obchodov v trezore, pri PF 1,22 ≈ 2 400.
  Iné rodiny výsledkov potrebujú 1,3–3,5× viac.
- **E2:** pri N ≈ 1 000 na L má celá cesta silu len 21–27 % (produkcia) a 44–53 % (K8 · diag) aj pri PF 1,50.
  Bez trezoru je FP na hranici 33–43 %, takže trezor nesie ochranu.
- **Neznáme:** ako sa to mení s N, frekvenciou, dĺžkou histórie, držaním pozície a n_eff. Reálne hypotézy majú na L
  medián 174 obchodov pri 4h a 2 500 pri 1m ([20](20_DODATOCNE.md)).
- **E3 nie je pravidlo.** Je to mapa so známymi intervalmi. Univerzálna povinnosť „N ≥ X“ z nej nevyplýva bez
  ďalšieho schválenia.

## 1. Otázky a hypotézy

| | otázka | typ |
|---|---|---|
| **H3a** | Pre každý PF: najmenšie N na L, pri ktorom celá cesta dosiahne silu 80 % (alebo že do 3 000 neexistuje) | mapa |
| **H3b** | Ktorý krok je pri danom N limitujúci (brána počtu obchodov kroku 4, plató, WF, sila/stabilita, trezor) | mapa |
| **H3c** | Ochrana pri PF 1,00 podľa N: drží FP < 1 % aj pri malom N (aproximácia t, ťažké chvosty)? | **test** |
| **H3d** | Pri rovnakom N: vplyv dĺžky histórie (krátka hustá vs. dlhá riedka vzorka) | mapa |
| **H3e** | Pri rovnakom N: vplyv počtu obchodov v oknách WF a v trezore (frekvencia, nie N) | mapa |
| **H3f** | Dĺžka držania, overnight a spoločné dni → n_eff → veľkosť t a sila | mapa + test veľkosti |
| **H3g** | Rozlíšenie troch stavov: zamietnuté pre nedostatok vzorky / preukázane bez výhody / nerozhodnuté | mapa |
| **H3h** | Preklad na TF 2m–4h: aká sila a ochrana zodpovedá typickej frekvencii každého TF | odvodené z H3a–H3f |

Rozhodovacie pravidlo má len **H3c**. Ostatné sú odhady s intervalmi.

## 2. Svet a faktory

**Základ:** svet E2 bez degradácie (binárna RR 1,5, náklad 0,0329 R, MNQ, stabilná výhoda), celá cesta krokov 4–8
párovo vo variantoch **produkcia**, **K8 · diag**, **bez WF**, **bez trezoru**, **bez zamietnutia kroku 4**, plus
**výnimka 20 obchodov za rok** (existuje v smernici). Žiadny nový krok, žiadna zmena prahov.

### E3-A — jadro N × PF (bez nových mechanizmov)

- **N na L:** 50 · 100 · 150 · 200 · 300 · 500 · 750 · 1 000 · 1 500 · 2 000 · 3 000 (11 úrovní).
- **Čistý PF:** 1,00 · 1,10 · 1,20 · 1,30 · 1,40 · 1,50 · 1,75 · 2,00 (8 úrovní).
- N sa mení hustotou udalostí pri pevnej dĺžke L a B (MNQ), takže trezor má N_B ≈ N · |B| / |L|.
- **Svetov:** 100 na bunku pri PF > 1,00; **400 pri PF 1,00** (ochrana, 0 FP → horná hranica 0,92 %).
  Spolu 77 × 100 + 11 × 400 = **12 100**.
- **Spresnenie** (druhá fáza, len so súhlasom): +200 svetov v bunkách, kde CI sily pretína 80 % alebo sa mení
  limitujúci krok. Odhad ≈ 20 buniek, 4 000 svetov.
- **Citlivosť na rodinu výsledkov** (E1: iné rodiny 1,3–3,5× viac N): t3 a GARCH pri N 150, 500, 1 500 a PF 1,00,
  1,30, 1,50; 100 svetov, pri PF 1,00 400. Spolu ≈ 3 000.

### E3-B — dĺžka histórie a frekvencia pri pevnom N

- **N na L:** 150, 500, 1 500.
- **Dĺžka L:** 2, 3,4 (MNQ) a 6 rokov; trezor v rovnakom pomere. Pri 6 rokoch sa použije kalendár trhu s dlhším L
  (6E alebo MGC) len ako časová os, výsledky sú syntetické.
- Z toho vyplýva frekvencia 25–750 obchodov za rok a počet obchodov v okne WF (18/6) aj v trezore.
- **PF:** 1,00 (400 svetov) a 1,30, 1,50 (100 svetov). Spolu 3 × 3 × (400 + 200) = **5 400**.

### E3-C — držanie pozície, overnight a n_eff (vyžaduje rozšírenie generátora)

- Súčasný svet má jednu pozíciu s výsledkom bez trvania. Pre E3-C treba **rozšíriť generátor**:
  - dĺžku držania;
  - prekrytie cez noc;
  - spoločné obchodné dni;
  - dennú závislosť (Markov z E2-AC).
- Rozšírenie má vlastné testy a overenie pred behom.
- **Parametre z diagnostiky L podľa TF** (medián):

  | profil | zodpovedá TF | obchodov za rok | držanie | overnight |
  |---|---|---|---|---|
  | rýchly | 1m–3m | 400–750 | 3–30 min | 0 % |
  | intraday | 5m–30m | 200–250 | 30–60 min | 0–1 % |
  | hodinový | 1h–2h | 150 | 2 h | 11 % |
  | swing | 3h–4h | 45 | 8 h | 54 % |

- **Pri každom profile rovnaké úrovne závislosti** (aktualizácia 16. 12.):
  - nezávislá;
  - `ac_weak` (ρ₁ ≈ 0,05);
  - `ac_mid` (ρ₁ ≈ 0,10);
  - záporná ρ₁ −0,1 (mechanizmus `mkn10` z E1);
  - aj pri 4h, lebo L tam závislosť nevie vylúčiť ([25](25_L_DEDUP.md) § 4).
- **N:** typické pre profil (p50) a p10; PF 1,00 (400) a 1,30, 1,50 (100). Odhad ≈ 4 × 4 × 2 × 600 ≈ **19 000**.
- E1H je hotový. E3-C meria produkčné t aj min(EWC, mesačné) s t-referenciou na tých istých svetoch (párovo).

## 3. Čo sa zapíše pre každý svet

- N na L, v IS a v OOS každého okna WF (min, medián, počet okien s < 10 obchodmi), N v trezore;
- obchody za rok (po rokoch L);
- n_eff na L a v trezore, ρ₁, ρ₁ |PnL|;
- držanie (medián) a podiel overnight (E3-C);
- výsledok a dôvod každého kroku, populačný PF kandidáta (pravda) na L, v B a po B, realizovaný PF;
- **trojstavová klasifikácia** (H3g, § 4).

## 4. Tri stavy výsledku (H3g)

Pri každom zamietnutí (kandidát neprešiel celou cestou) sa vyhodnotí 95 % interval PF z dát, ktoré krok čítal (L pri
krokoch 4–6/9, B pri kroku 8):

| stav | podmienka |
|---|---|
| **zamietnuté pre nedostatok vzorky** | zamietla brána počtu obchodov, alebo horná hranica CI PF ≥ 1,10 (CI zahŕňa ekonomicky významnú výhodu) |
| **preukázane bez výhody** | horná hranica CI PF ≤ 1,00 |
| **ekonomicky nedostatočné** | horná hranica CI PF v (1,00; 1,10) |
| **nerozhodnuté** | ostatné |

- CI PF: percentilový bootstrap obchodov (blokový pri E3-C), 2 000 replikácií.
- Pri pravde PF ≥ 1,10 je „preukázane bez výhody“ chybou merania. Jeho podiel sa uvedie ako diagnostika
  (má byť ≤ 2,5 %).
- **Mapa sily** sa uvedie s rozkladom zamietnutí: koľko je pre vzorku a koľko preukázane.

## 5. Rozhodovacie pravidlo a štatistika

- **H3c (ochrana):** pri každom N jednotlivo pri PF 1,00 a 0 FP z 400 je horná hranica CP 0,92 % → „< 1 % splnené“.
  - Pri ≥ 1 FP: preukázane prekročené (dolná hranica > 1 %) alebo nerozhodnuté.
  - Simultánne cez 11 N (0,05/11) treba 0 FP z ≥ 573 svetov, preto je simultánne tvrdenie orientačné. Rovnako
    agregát cez N (len sumár).
  - E3-B a E3-C rovnako po bunkách.
- **H3a:** N\*(PF) = najmenšie N s bodovým odhadom ≥ 80 % pri monotónnom (izotonickom) vyhladení.
  - 95 % interval N\* sa určí bootstrapom svetov.
  - „Neexistuje do 3 000“ len ak horná hranica CP pri N = 3 000 je < 80 %.
- **Porovnanie variantov:** párovo, vnorené varianty presný CP z nesúhlasných párov (ako E2).
  - Deklarovaná rodina: produkcia vs. K8 · diag, bez WF, výnimka 20 za rok; Bonferroni 0,05/3.
- **MCSE** pri každom podiele; intervaly CP 95 %.
- Pri malom N (50–150) sa samostatne uvedie, koľko svetov vôbec nemá kandidáta alebo nemá okno WF s obchodmi.

## 6. Platnosť

- **Zhoda s E2:** bunka N 1 000, PF 1,50 má mať 🟡 K8 · diag 49 % ± 5 b. b. (E2 48,8 %, potvrdenie 49,1 %).
- **Zhoda s E1:** sila samotného trezoru pri N_B a PF z mapy E1 ± 5 b. b.
- Overenie N a PF (populačná pravda) na 40 svetoch mimo plánu, tolerancia 0,02 PF a ± 5 % N.
- Izolácia, jeden odtlačok kódu, chyby ≤ 0,1 %, snapshot vstupov (ako E2).

## 7. Seedy a rozsah

- **Seedy:**
  - E3: **4 300 000 – 4 499 999** (oprava 16. 12. 2026: blok 3 800 000 – 4 200 099 už použili skalárne seedy
    confirm_alt a E0; E1R a E1H majú korene SeedSequence 3 600 000 a 3 700 000);
  - dymové a technické behy len 4 900 000 – 4 999 999 (pravidlo zo 16. 12. 2026; poučenie z prekrytia seedov v E2,
    [20](20_DODATOCNE.md) § 1);
  - 10 000 000+ a nové generátory zostávajú zapečatené.
- **Čas** (svet rastie s N, ≈ 1–15 s):

  | časť | svetov | odhad pri 6 procesoch |
  |---|---|---|
  | E3-A (jadro + citlivosť rodiny) | 15 100 | ≈ 4–5 h |
  | E3-B | 5 400 | ≈ 2 h |
  | E3-C | ≈ 19 000 | ≈ 7 h, po vývoji generátora |
  | spresnenie | ≈ 4 000 | ≈ 1,5 h, len so súhlasom |

- Odporúčanie: schváliť **E3-A + E3-B** spolu (jeden beh cez noc). E3-C samostatne po E1H.

## 8. Výstupy

- **Report E3:** mapy sily a ochrany, limitujúci krok, trojstavová klasifikácia, vplyv frekvencie a dĺžky.
- **Preklad na TF (H3h):** tabuľka „TF → typické N a frekvencia → očakávaná sila a FP“. Je to vstup pre budúci
  report úspešnosti podľa TF ([14](14_DLHODOBY_PLAN.md) § 1), ktorý sa normuje počtom pokusov na TF.
- **Nízkofrekvenčné stratégie** (4h, medián 45 obchodov za rok, 174 na L) sa uvedú zvlášť. Brána kroku 4 (50 za rok)
  ich pri MNQ L zamietne automaticky; E3 ukáže, či je to strata sily, alebo ochrana.

## 9. Obmedzenia (vopred)

- Svet je syntetický (jedna stratégia s mriežkou parametrov, binárny výsledok v jadre). Strata výhody výberom
  parametrov (E4) a závislosť medzi hypotézami (E1R) sa tu nemerajú.
- Zápornú autokoreláciu obchodov pokrýva E3-C mechanizmom `mkn10` z E1 (aktualizácia 16. 12.). Svet E2 ju nemá,
  preto ju E3-A a E3-B nemerajú.
- TF sa simuluje profilom frekvencie a držania, nie skutočnými sviečkami. Náklad a sklz podľa TF (fill v2) sa
  premietnu len cez náklad na obchod v R.
