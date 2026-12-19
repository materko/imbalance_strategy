# 55 — Návrh: samostatná validácia stratégií s 200–500 obchodmi (NÁVRH v2, 19. 12. 2026)

**Stav:**
- Podrobná verzia podľa bodu 4 schválenia z 19. 12. 2026 (priorita pre praktickú použiteľnosť V3).
- **Nespúšťa sa** a nič sa neregistruje.
- Produkčné prahy sa neznižujú. Produkcia, trezory ani stratégie sa nemenia.
- Pred spustením treba:
  - schválenie;
  - metodiku, kód a analytický skript commitnuté pred behom;
  - kontrolu A → B → C;
  - oddelené seedy a dymový beh.
- Verzia 1 je v histórii gitu.

## 1. Prečo

**Fakty z E3-C a doplnku ([54](54_E3C.md), [59](59_E3C_DOPLNOK.md)):**
- **Sila produkcie pri 200–500 obchodoch v trezore** (1h, L 3,4 r.):
  - PF 1,50: 1–7 %;
  - PF 1,75: 7–39 %;
  - PF 2,00: 19–59 %.
- **Kde vzniká strata:**
  - Pri produkcii je pod 250 obchodmi za rok úzkym hrdlom **WF**: k trezoru dôjde len 10–60 % kandidátov, hlavne
    pre povinnú stabilitu parametrov.
  - Bez povinnej stability (A') dôjde k trezoru 29–93 % kandidátov a úzkym hrdlom je **trezor**. Pri PF 1,50 ho
    prejde 4–33 %, pri 1,75 26–84 % a pri 2,00 57–99 %.
- **Ochrana je so zásobou:** 0 FP vo všetkých bunkách, aj pri A' (0 zo 16 000).
- **Robustný t-test trezoru** by silu pri malom N znížil ďalej (−16 až −27 b. b. pri svetoch blízko prahu,
  [59](59_E3C_DOPLNOK.md) § 6).

**Fakty z E4 ([61](61_E4.md) § 4):**
- Strata výberom parametrov pri B ≈ 290 obchodoch je 0,16–0,28 PF (pri ≥ 700 obchodoch 0,05–0,10).
- U schválených je PF trezoru nadhodnotený o +0,07 až +0,34 (B ≈ 290) a o +0,01 až +0,16 (B ≈ 440); medián
  r = populačné / realizované R na obchod 0,55–0,96, resp. 0,76–1,01.
- Žiadna korekcia PF neprešla; K4 je najbližšie. Menej ladených parametrov zvyšuje silu (2 namiesto 5: +23–27 b. b.
  pri širokom optime).
- Preto má V4 najväčší potenciál a V1 rieši aj nadhodnotenie (druhá vzorka nie je podmienená schválením v B).
  Každá cesta bude hlásiť aj skreslenie PF schválených (K0B, K4) po bunkách.

**Dôsledok:** 200–500 obchodov potrebuje viac nezávislých dôkazov, nie nižšie prahy. Najlacnejší zisk je odstrániť
stratu vo WF (A'). Zvyšok musí prísť z ďalšej vzorky.

## 2. Otázka

Existuje validačná cesta, ktorá pri 200–500 obchodoch v trezore:
1. drží falošné schválenia **< 1 % v každej vopred určenej nulovej bunke** (nie len v priemere);
2. nezhorší schvaľovanie zaniknutej výhody (M3) proti produkcii o viac ako 2 b. b.;
3. má vyššiu silu ako produkcia na tých istých svetoch (párovo);
4. nepoužíva nižšie prahy produkcie, ale **viac nezávislých dôkazov**?

## 3. Kandidátske cesty

Každá cesta je samostatný proces, párovo proti produkcii (W0) a proti A' (W3 z [60](60_METODIKA_POROVNANIE_WF.md)).

### V1 — predĺžený trezor dopredu (sekvenčný test)

**Postup:**
- Po trezore B beží stratégia ďalej bez zmeny parametrov (paper alebo forward), 1 obchod = 1 pozorovanie.
- Rozhoduje sekvenčný pravdepodobnostný test (SPRT) na strednej hodnote R na obchod:
  - H₀: μ = μ₀ zodpovedá PF 1,00;
  - H₁: μ = μ₁ zodpovedá PF 1,30;
  - rozptyl z L (binárny prevod, pri GARCH empirický).
- Hranice Walda: A = (1 − β)/α_f, B = β/(1 − α_f).
- Najdlhší horizont 24 mesiacov. Bez rozhodnutia je výsledok ⏳.

**Spojenie s trezorom:**
- Schválenie = trezor B dal t ≥ t_req_V1 **a** SPRT prijal H₁.
- Chybovosť sa delí vopred: α_B · α_f ≤ α_prod. α_prod je jednostranná hladina t_req produkcie pri k_eff registra.
- Návrh: t_req_V1 = t pri α_B = √α_prod, α_f = √α_prod. Pri t_req 3,77 je α_prod ≈ 8,2 · 10⁻⁵, teda α_B = α_f ≈ 0,009
  a t_req_V1 ≈ 2,36.

**Predpoklady:**
- Výsledky obchodov po B majú tú istú populačnú výhodu ako v B (stacionarita). Pri degradácii po B to neplatí a
  SPRT je navrhnutý tak, aby vtedy prijal H₀.
- Nezávislosť: pri ρ₁ ≠ 0 sa rozptyl opraví faktorom n/n_eff z L.

**Silná stránka:** rozhodnutie sa len odloží, prah sa neznižuje. **Slabá:** potrebuje reálny čas (mesiace).

### V2 — príbuzné trhy

**Postup:**
- Ten istý kód a parametre na 1–2 príbuzných trhoch: NAS100 ↔ MNQ, US500 ↔ ES, DJ30 ↔ MYM.
- Spojený dôkaz je Stouffer: z = (z₁ + z₂) / √(2 + 2ρ̂), kde ρ̂ je korelácia denného PnL kandidáta na L medzi trhmi.
  Pri ρ̂ ≥ 0,9 sa druhý trh nepočíta (nezávislá informácia ≈ 0).
- Schválenie: z ≥ t_req (ten istý prah ako produkcia) a na každom trhu t ≥ 1,0 a PF ≥ 1,10.

**Predpoklady:**
- Korelácia odhadnutá na L platí aj v B.
- Výsledky na príbuznom trhu nie sú ladené (parametre sú z hlavného trhu).

**Riziko:** CFD a futures toho istého podkladu majú ten istý trezor (SMERNICA V2). V2 má zmysel len pri trhoch
s rozdielnym podkladom alebo sesionou, inak je ρ̂ ≈ 1 a cesta nič nepridá.

### V3 — história pred L

**Postup:**
- Pri trhoch s dlhšou históriou (ES, MGC od 2010) sa obdobie pred L použije ako druhý trezor.
- Obdobie pred L sa pri hľadaní nikdy nečíta (rovnaká ochrana ako trezor).
- Spojený dôkaz: Stouffer zo dvoch t vážený √n. Schválenie pri z ≥ t_req a pri t ≥ 1,0 v každej vzorke.

**Predpoklady:**
- Výhoda pred L je tá istá ako v L a B. Pri zmene trhu sa to porušuje proti stratégii, takže konzervatívne.
- Obdobie pred L nebolo použité pri vývoji stratégie. Treba to procesne preukázať v registri (hash kódu pred prvým
  behom, zoznam okien).

**Riziko:** platí len pre niektoré trhy. Režimy reálnej histórie syntetický svet nenesie.

### V4 — pevné parametre bez optimalizácie

**Postup:**
- Hypotéza s parametrami určenými vopred a zapísanými do registra pred prvým behom.
- Bez kroku 4 (hľadanie) a bez WF.
- Kontrola L (krok 4 ako dno PF a rokov), krok 9 a trezor ostávajú.
- k_eff sa berie z registra pre rodinu hypotéz autora, nie 1. Výber medzi hypotézami ostáva (E1R).

**Predpoklady:**
- Parametre sa naozaj neladili. Procesná kontrola registra:
  - hash kódu a parametrov pred prvým behom;
  - žiadny beh na L pred registráciou.
- V simulácii sa parameter zvolí náhodne okolo optima so vzdialenosťou s ∈ {0,10; 0,20; 0,30} v [0, 1]⁵. To je kvalita
  apriórnej znalosti autora.

**Prínos:** odstráni stratu výberom (E4 Q1) aj stratu vo WF. Pri zlej apriórnej znalosti (s 0,30) ale stratí
výhodu.

### V5 — WF bez povinnej stability s dnom obchodov na okno

**Postup:**
- A' (produkčné okná, stabilita len diagnosticky) alebo K8 · diag, podľa víťaza porovnania WF (60).
- Navyše dno 20 obchodov v každom OOS okne. Okno pod dnom sa spojí so susedným.
- E5 diagnostika (F1_30) sa zapíše, nerozhoduje.

**Predpoklad:** stabilita nie je potrebná na ochranu pri stabilnej výhode (doplnok E3-C). Pri neskorej degradácii
to treba overiť (M3, podmienka 2 v § 2).

**Prínos:** najlacnejší, bez nového dôkazu. Odstráni hlavné úzke hrdlo pri ≤ 250 obchodoch za rok.

### Kombinácie (vopred, najviac 3)

- **V5 + V1:** WF bez povinnej stability a sekvenčný trezor dopredu.
- **V5 + V3:** WF bez povinnej stability a história pred L.
- **V4 + V1:** pevné parametre a sekvenčný trezor dopredu.

## 4. Svety a rozsah

**Svet:** E3-C (ProfileWorld) pre V1, V3, V4 a V5.
- Profil 1h, rodiny binárna a GARCH, závislosť `nez` a `ac_stredna` (ρ₁ +0,10, kde doplnok ukázal stratu sily).
- Profil 4h sa nepoužije: pri jeho frekvencii (≈ 47 za rok) má trezor ≈ 140 obchodov, mimo 200–500, a vyššie
  frekvencie 4h nie sú kalibrované.
- Neskorá degradácia (`sudden_trans`, `linear_inside`, T 1,00) z rozšírenia generátora v 60 § 3.2.

**Rozsah:**
- N v trezore ≈ 220 / 290 / 440 cez frekvenciu 75 / 100 / 150 za rok pri L 3,4 r. Parametre generátora pre tieto
  frekvencie sú už kalibrované (`e3c_params.json`), nová kalibrácia netreba.
- PF optima: 1,00 / 1,50 / 1,75 / 2,00.
- **Nulové bunky:** 2 rodiny × 2 závislosti × 3 N = 12 buniek × **400 svetov** (0 FP dá hornú CP 0,92 %).
- **Výkonové bunky:** 12 × 3 PF × 150 svetov.
- **Degradácia:** 2 režimy × 3 N × 1h binárna × 200 svetov.

**V2** potrebuje svet s dvoma koreláciou previazanými trhmi: spoločné udalosti s pravdepodobnosťou ρ_e, vlastný šum
výsledku. To je rozšírenie generátora, preto ide ako **samostatná fáza** po V1, V3–V5.

**Úlohy:** 4 800 nulových + 5 400 výkonových + 1 200 degradačných ≈ 11 400 svetov. Každá úloha spočíta všetky
cesty na tom istom svete a kandidátovi.

## 5. Štatistické predpoklady (spoločné)

1. **Nezávislosť obchodov** alebo známa závislosť: rozptyl sa koriguje n_eff z L. Pri ρ₁ ≤ 0,10 je oprava malá (E3-C).
2. **Stacionarita výhody** medzi L, B, obdobím pred L a obdobím po B. Porušenie sa testuje degradačnými scenármi.
3. **Rozdelenie výsledku:** binárne RR 1,5 a GARCH (ťažké chvosty) ako citlivosť. Pri GARCH sa nepoužíva binárny
   prevod PF ↔ μ, ale empirický rozptyl.
4. **k_eff z registra** je správny odhad počtu nezávislých pokusov rodiny (E1R). Cesty ho nemenia.
5. **Žiadne dvojité použitie dát:** každá vzorka (L, B, pred L, po B, druhý trh) sa číta v jednej úlohe, pri hľadaní
   len L.

## 6. Rozhodovacie kritériá

**Prípustná cesta (každá podmienka v každej bunke):**
1. **Ochrana M1:** horná CP < 1 % v každej z 12 nulových buniek. Bunka s menšou vzorkou je „nerozhodnutá“ a cestu
   nepustí. Skupina nesmie skryť bunku nad 2 %.
2. **Neskorá degradácia M3:** horná 95 % hranica párového rozdielu cesta − produkcia ≤ +2 b. b.
3. **Štyri stavy výsledku:** cesta nesmie zvýšiť podiel „preukázanej absencie“ vo svetoch s výhodou (párovo, horná
   hranica ≤ +2 b. b.).
4. **PF pred aj po nákladoch** sa hlási. Rozhoduje čistý PF.

Bodové podmienky „v každej bunke“ sa pred registráciou overia orákulom (E4 § 4.4); nulové bunky obsahujú aj ťažké
nuly ALT2 (náhodné maximá, široké náhodné plató, dočasná výhoda len v L), lebo ochrana A' je overená len na čistých
nulách.

**Prínos:**
- Párovo proti produkcii McNemar, Bonferroni cez cesty × bunky.
- Cesta má prínos, ak je súhrnný rozdiel sily ≥ +10 b. b. s dolnou hranicou > 0 a žiadna bunka nie je významne
  horšia.

**Víťaz a potvrdenie:**
- Víťaz je prípustná cesta s najväčším súhrnným prínosom na výberovej sade.
- Víťaz musí 1–3 a prínos zopakovať na samostatnej potvrdzovacej sade.
- Až potom ide do návrhu V3 a ešte cez nezávislé overenie na seedoch 10 000 000+.

**Doplnkové výstupy:**
- Pri V1 rozdelenie času do rozhodnutia (medián, 90. percentil v mesiacoch).
- Pri V4 sila podľa kvality apriórnej znalosti s.

## 7. Čas a seedy

- **Kód:**
  - V4 a V5 sú malé zmeny procesu.
  - V1 potrebuje SPRT nad horizontmi E3-C za B (existujú do 10 r.).
  - V3 potrebuje syntetický trh s obdobím pred L.
  - Odhad 1 deň práce vrátane A → B → C a dymového behu.
- **Beh (V1, V3, V4, V5 a kombinácie):** ≈ 11 400 svetov × ≈ 7 s (kroky 4, 5, 9, 8, dve WF, SPRT, druhý trezor)
  / 7 procesov ≈ 3,2 h výberová sada a ≈ 1,6 h potvrdenie.
- **V2:** samostatne, ≈ 3–4 h po rozšírení generátora.
- **Seedy:** návrh 5 300 000 – 5 399 999 pre výber a 5 400 000 – 5 499 999 pre potvrdenie. Zaregistrujú sa až po
  schválení. Dymové 4 980 000 – 4 984 999. 10 000 000+ ostáva zapečatené.

## 8. Riziká a obmedzenia

- **V1** dáva skôr „kedy rozhodnúť“ ako „rozhodni hneď“. Prakticky to znamená ⏳ na mesiace pri reálnom obchodovaní
  malým rizikom.
- **V2** je pri vysokej korelácii trhov bez prínosu a pri CFD toho istého podkladu nepoužiteľná.
- **V3** platí len pre trhy s dlhou históriou. Reálne režimy pred L môžu výhodu skryť, čo je konzervatívne.
- **V4** je čestná len pri dôkaze, že sa parametre neladili. Bez procesnej kontroly je to najrizikovejšia cesta.
- **V5** závisí od výsledku porovnania WF (60) pri neskorej degradácii.
- **Spoločné:** všetko je syntetický svet. Výsledok je návrh postupu, nie dôkaz o konkrétnej stratégii.
