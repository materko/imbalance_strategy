# 60 — Metodika finálneho porovnania variantov WF (NÁVRH na schválenie, 19. 12. 2026)

**Stav:**
- Návrh podľa bodu 3 schválenia z 19. 12. 2026. **Nespúšťa sa** a nič sa neregistruje.
- Pred behom treba:
  - schválenie;
  - kód (rozšírenie generátora podľa § 3.2) a analytický skript commitnuté pred behom;
  - kontrolu A → B → C;
  - oddelené seedy a dymový beh.
- Produkčné WF, prahy, trezor, stratégie ani hub sa nemenia. Výsledok je len návrh do V3.
- F1_30 ostáva len diagnostikou: zapíše sa, nerozhoduje (E5, [46](46_E5.md)).

## 1. Prečo a čo už vieme

| zdroj | zistenie | čo z toho pre porovnanie |
|---|---|---|
| E3-C, doplnok [59](59_E3C_DOPLNOK.md) § 1–2 | povinná stabilita parametrov zlyháva s rastúcim počtom okien; bez nej (A') má produkcia silu ako K8 · diag a 0 FP na 16 000 nulových svetoch | stabilita je hlavný kandidát na zmenu, ochranu treba overiť mimo stabilnej výhody |
| E2, [24](24_INTERPRETACIA_E2.md) § 2 | pri `linear_inside` T 1,00 schváli K8 · diag zaniknutú výhodu v 17,0 % svetov, produkcia v 5,5 % (D −11,5 b. b.) | povinná stabilita čiastočne chráni pri neskorej degradácii; variant bez nej musí túto ochranu nahradiť alebo ju aspoň zmerať |
| E5, [46](46_E5.md) | filter degradácie F1_30 sa nepotvrdil (strata sily pri PF 1,50) | náhradná ochrana nemôže byť F1_30 ako brána |
| E3-C § 5, doplnok § 4 | pri 50 obchodoch za rok má najmenšie okno K8 v mediáne 0–6 obchodov | adaptívny počet okien podľa obchodov je nutný pri nízkej frekvencii |
| E4, [61](61_E4.md) § 1 body 6 a 10 | pri úzkom optime má produkcia o +8,5 až +13 b. b. vyššiu silu ako pri širokom; plató ostáva najlepší výber | tvar `uzke` ostáva v P5; stabilitné varianty (W0, W4–W7) sa hodnotia aj podľa rozdielu sily úzke − široké |

## 2. Varianty (vopred vymenované, všetky na tých istých svetoch)

Všetky varianty majú tie isté kroky 4, 5, 9 a trezor. Mení sa len krok 6 (WF). Okná sú definované vopred z kalendára
alebo z počtu obchodov kandidáta v prvom učení, nikdy z výsledkov.

| kód | variant | okná | povinné podmienky | v kóde |
|---|---|---|---|---|
| W0 | súčasná produkcia | 6-mesačné kúsky trhu (K rastie s L) | PF OOS, WFE, kladné okná, stabilita | `prod`, `hard` |
| W1 | K4 s diagnostickou stabilitou | K = 4 | PF OOS, WFE, kladné | `K4`, `diag` |
| W2 | K8 s diagnostickou stabilitou | K = 8 | PF OOS, WFE, kladné | `K8`, `diag` |
| W3 | produkcia so stabilitou ako diagnostikou (A') | ako W0 | PF OOS, WFE, kladné | `prod`, `diag` |
| W4 | obmedzený maximálny počet okien | K = min(K_prod, 6) | ako W0 vrátane stability | nové delenie `cap6` |
| W5 | adaptívny počet okien podľa obchodov | K = ⌊E / 50⌋ obmedzené na 2–8; E = očakávané OOS obchody z frekvencie v 1. učení | ako W0 vrátane stability | `T50` s horným obmedzením 8 (`T50c8`) |
| W5d | ako W5, stabilita diagnosticky | ako W5 | PF OOS, WFE, kladné | `T50c8`, `diag` |
| W6 | mäkká stabilita parametrov | ako W0 | ako W0, ale prípustných je ⌊(K − 1)/4⌋ skokov a nikdy dva po sebe idúce | nové `soft` |
| W7 | stabilita výkonnosti namiesto vzdialenosti parametrov | ako W0 | PF OOS, WFE, kladné + výkonnostná stabilita (§ 2.1) | `perf` rozšírené |
| W8 | kontrola bez WF | — | — | proces E |

### 2.1 Stabilita výkonnosti (W7), definícia vopred

Variant prejde, ak platia obe podmienky:
1. **Zameniteľnosť víťazov:** pre každý prechod okien k → k + 1 je pomer
   PF víťaza okna k na učiacich dátach okna k + 1 / PF víťaza okna k + 1 na tých istých dátach ≥ 0,80
   aspoň v ¾ prechodov (`perf_ratio` z auditu optimalizátora).
2. **Výkonnosť po polovičkách:** PF spojených OOS obchodov prvej aj druhej polovice okien ≥ 1,0 (doterajší `perf`).

Diagnosticky sa zapíše aj podobnosť obchodných výsledkov: korelácia denného PnL víťazov susedných okien na
spoločných učiacich dátach. Tá nerozhoduje.

## 3. Scenáre a svety

### 3.1 Scenáre

| scenár | svet | úrovne | čo meria |
|---|---|---|---|
| stabilná výhoda | `ProfileWorld` E3-C | PF optima 1,50 / 1,75 / 2,00 | sila |
| nulová výhoda | to isté | PF 1,00 | falošné schválenie M1 |
| dočasné oslabenie so zotavením | `gap_mid` a `gap_early` (E5) | po medzere PF 1,50 | falošné zamietnutie |
| neskorá degradácia | `sudden_wf`, `sudden_trans`, `linear_trans`, `linear_inside` (E2) | T 1,00 a 1,10 | schválenie zaniknutej výhody M3 (E2 § 24) |
| dĺžka histórie | syntetický trh E3-C | L 2,5 / 3,4 / 5 / 10 r. | sila a ochrana podľa L |
| nízka frekvencia | profil 1h | 50 / 75 / 100 / 150 / 225 za rok | sila, priechodnosť WF |
| tvar optima | `E4World` | `siroke`, `uzke` (podľa výsledku E4 Q5) | citlivosť stabilitných variantov |

### 3.2 Čo treba doplniť v generátore

- **Degradácia v `ProfileWorld`:** dnes je pevne bez degradácie (κ = 1). `DegradedWorld` už tvary a nástupy má,
  `ProfileWorld` ich len nepustí. Rozšírenie: tvar, nástup a úroveň z úlohy, zvyšok bez zmeny.
  - Kontrola zhody: pri T 1,50 musí dať tie isté udalosti ako dnes.
  - Úrovne T sa overia na 1 000 nezávislých svetoch, ako E2 § 8.
- **Delenia `cap6`, `T50c8` a brány `soft` a `perf_ratio`** v `alternatives.py`. Bez nich je beh starých experimentov
  totožný.

## 4. Plán (návrh)

| časť | scenár | bunky | svety na bunku | úlohy |
|---|---|---|---|---|
| P1 | stabilná výhoda, 1h, frekvencia 50 / 100 / 150 / 225 × L 2,5 / 3,4 / 5 / 10 × PF 1,50 / 1,75 | 32 | 150 | 4 800 |
| P2 | nulová výhoda, tie isté frekvencie a L | 16 | 400 | 6 400 |
| P3 | neskorá degradácia, 4 režimy × T 1,00 / 1,10 × frekvencia 150 / 375 (3m), L 3,4 | 16 | 200 | 3 200 |
| P4 | dočasné oslabenie, 2 režimy × frekvencia 150 / 375, L 3,4 | 4 | 200 | 800 |
| P5 | tvar `uzke`, stabilná a nulová, frekvencia 150 / 225, L 3,4 / 10 | 8 | 150 / 400 | 2 200 |

- **Spolu:** ≈ 17 400 svetov vo výberovej sade.
- **Výpočet variantov:** každá úloha spočíta všetky varianty WF na tom istom kandidátovi, párovo. W1, W2, W5 a W7
  majú vlastné hľadanie po oknách, W3, W6 a W8 len iné brány.
- **Čas:** ≈ 5 hľadaní WF na úlohu (≈ 1,6 s každé) + kroky 4, 5, 9, 8 ≈ 10 s.
  - Výberová sada: 17 400 × 10 s / 7 procesov ≈ 7 h.
  - Potvrdzovacia sada (polovičná, len prípustní): ≈ 3,5 h.
  - Spolu ≈ 10–11 h.
- **Seedy:** návrh 5 500 000 – 5 599 999 pre výber a 5 600 000 – 5 699 999 pre potvrdenie. Zaregistrujú sa až po
  schválení. Dymové 4 985 000 – 4 989 999.

## 5. Metriky a rozhodovacie pravidlá (návrh)

**Metriky na variant a bunku:**
- sila;
- M1 na PF 1,00;
- M3 pri neskorej degradácii;
- falošné zamietnutie pri dočasnom oslabení;
- štyri stavy výsledku (E3-C);
- priechodnosť WF a podmienená priechodnosť trezoru;
- počet okien a obchodov v najmenšom okne.

**Párovo proti W0 a W3:** McNemar s Newcombovým intervalom.

**Prípustný variant (každá podmienka v každej bunke):**
1. **Ochrana M1:** horná Clopper–Pearson hranica < 1 % v každej nulovej bunke so 400 svetmi. Skupina nesmie skryť
   bunku nad 2 %.
2. **Neskorá degradácia M3:** horná 95 % hranica párového rozdielu variant − W0 ≤ +2 b. b. v každej bunke P3.
   - Rozdiel sa vzťahuje k produkcii, lebo absolútny limit M3 nemá dnes ani produkcia (E2).
   - Variant, ktorý M3 zhorší, je neprípustný bez ohľadu na silu.
3. **Dočasné oslabenie:** falošné zamietnutie nie je vyššie ako W0 o viac ako 5 b. b. (horná hranica).
4. **Dĺžka histórie:** v bunkách P1 s L 5 a 10 r. nie je sila nižšia ako pri L 3,4 r. tej istej frekvencie a PF
   (bodovo). Tým sa odstráni paradox E3-C.

**Víťaz:**
- Víťaz je prípustný variant s najvyšším priemerom sily cez bunky P1 (každá bunka rovnakou váhou).
- Remíza do 2 b. b. sa rozhodne menším počtom povinných podmienok (jednoduchší variant).
- Potvrdenie: víťaz bez zmeny musí na potvrdzovacej sade splniť 1–4. Inak „nepotvrdené“ a W0 sa nemení.
- Kandidát by aj tak smel ísť do V3 až po nezávislom overení na seedoch 10 000 000+.

**Poznámka ku kritériám (kontrola C, C3):** bodové pravidlá „v každej bunke“ (body 2 a 4) sa pred registráciou
overia orákulom ako v E4 § 4.4 (správny variant musí prejsť ≥ 80 %); ak nie, prepíšu sa na intervaly.

## 6. Riziká a čo porovnanie nepokryje

- **Reálne tvary optima:** E4 dá len citlivosť na troch tvaroch. Ak je reálne optimum užšie, stabilita sa bude
  správať lepšie ako v syntetickom svete.
- **Neskorá degradácia po trezore** je principiálne neviditeľná pre všetky varianty, ktoré čítajú len L a B (E2 § 1).
  Porovnanie meria len rozdiel medzi variantmi, nie absolútnu ochranu.
- **Režimy reálnej histórie pri L 10 r.:** syntetický trh izoluje dĺžku, nie zmenu trhu.
- **Ochrana A' (W3) je zatiaľ overená len na čistých nulách** (E3-C, PF 1,00), nie na ťažkých nulách ALT2
  (náhodné maximá, korelované varianty, široké náhodné plató, dočasná výhoda len v L). Návrh: P2 doplniť o tieto
  rodiny so 400 svetmi na bunku, ak to čas dovolí; inak ich zapísať ako otvorené.
- **W7 je nový** a nemá predchodcu v E2 ani E3-C. Jeho prah 0,80 a ¾ prechodov je vopred pevný, po pohľade na
  výsledky sa nemení.
