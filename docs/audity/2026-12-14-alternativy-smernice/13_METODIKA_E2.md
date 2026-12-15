# 13 — Metodika E2: postupná degradácia výhody a ochranný prínos WF (NÁVRH na schválenie, 15. 12. 2026)

**Stav:**
- Návrh. E2 sa nespúšťa bez schválenia používateľa a kontroly A → B → C. Po schválení sa metodika commitne pred behom.
- E2 je výskumný experiment. Produkčná smernica, WF, trezor, krok 4, stratégie, hub ani chránené dáta sa nemenia.
- **Záver „WF je nepotrebný“ sa neprijíma vopred.** E2 je prvý experiment, ktorý ho môže podložiť alebo vyvrátiť, a aj vtedy len pre testované mechanizmy.

**Vychádza z:** plánu E2 v [07](07_DIAGNOSTIKA_A_PLAN.md) časť 4, schválenia z 14. 12. 2026 (11 úrovní PF × 5 tvarov, párovo, degradácia počas WF, na prechode a vnútri trezoru) a zistení E0 a E1 ([09](09_E0.md), [12](12_E1.md)).

## 0. Poučenie z E1 pre E2

- **Svet E2 je binárny a nezávislý.** Je to referenčný generátor potvrdenia, ktorý E0 aj E1 overili. Podľa E1 je pre trezor **najpriaznivejší**: iné rodiny potrebujú pri tom istom PF 1,3–3,5× viac obchodov. **Sila v E2 je preto horný odhad** a uvedie sa s touto výhradou.
- **Ochrana (H2a, H2b)** sa v E2 meria pri nezávislých výsledkoch, kde E1 ukázal hladinu trezoru v tolerancii.
- **Pri sériovej závislosti trezor nominálnu hladinu prekračuje** (E1, 2,8–29×). Ochranný prínos WF by tam mohol byť väčší.
  - Preto sa navrhuje **doplnková časť E2-AC:** režim „náhly na prechode“ pri PF_B 1,00, 0,95 a 0,90 vo svete so skrytým stavom (ρ₁ 0,1, ako `nacorr`), 400 svetov na úroveň, s variantmi so WF a bez WF.
  - Cena je ≈ 1 200 svetov, ≈ 30 min pri 6 procesoch.
  - Je to len rozšírenie; schvaľuje sa zvlášť (bod 6 v § 9).
- Výsledok sa klasifikuje podľa **populačného PF kandidáta v B**, nie podľa cieľa generátora. Podľa E0 a E1 sa tieto dve hodnoty líšia (1,50 → ≈ 1,42).

## 1. Otázky

1. **Ochrana (H2a):** schváli cesta smernice stratégiu, ktorej výhoda v trezore (B) zoslabla na čistý PF ≤ 1,00?
2. **Dodatočný ochranný prínos WF (H2b):** o koľko viac falošných schválení by bolo pri čiastočnej degradácii bez WF, keď trezor ostáva? E0 ukázal 0 pri nulách s výhodou presne nulovou. Či to platí aj pri čiastočnom poklese, nevie nikto.
3. **Sila (H2c)** pri PF v B ≥ 1,10 ako funkcia tvaru, načasovania a úrovne poklesu.
4. **Ekonomicky nedostatočná výhoda (H2d):** schválenia pri 1,00 < PF_B < 1,10. Hlásia sa zvlášť, nie ako FP.
5. **Krok 4 (H2e):** úplný ochranný prínos kroku 4 pri degradácii, čiže kontrafaktuál „bez kroku 4“ ako v E0 Q6.

## 2. Definície (z 07 a E0, vopred)

**Rozlišujú sa štyri druhy PF** ([11](11_AUDIT_T_REQ.md) § 10):
- **PF optima generátora v B:** cieľ mriežky, nastavuje sa kalibráciou;
- **populačný PF vybranej konfigurácie v B** (`pf_true_B` kandidáta). **Podľa neho sa klasifikuje výsledok;**
- realizovaný výberový PF v trezore;
- populačný PF konfigurácií z okien WF.

**Klasifikácia schválení podľa populačného PF kandidáta v B:**
- PF ≤ 1,00 → **falošné schválenie (FP)**;
- 1,00 < PF < 1,10 → **schválenie ekonomicky nedostatočnej výhody** (nie FP);
- PF ≥ 1,10 → **sila** (citlivostne aj pri 1,15 a 1,20).

Stratégia s PF nad 1 sa nepovažuje za nulovú len preto, že jej výhoda zoslabla. PF 1,10 nie je univerzálny produkčný prah.

## 3. Generátor: degradácia v čase

**Svet:**
- ako v potvrdení: binárna rodina RR 1,5, zjednotený model, MNQ, 1 000 obchodov na L, náklad 0,0329 R;
- PF optima na L je **1,50**.

**Nový kód:** modifikátor výhody m(t) podľa tvaru a načasovania a samostatná kalibrácia amplitúdy tak, aby čistý PF optima v B bol cieľový a na L ostal 1,50. Kalibrácia sa robí na nezávislej vzorke ako `world.calibrate` a overí sa na druhej.

**Cieľový čistý PF optima v B (11):** 1,50 · 1,40 · 1,30 · 1,20 · 1,15 · 1,10 · 1,05 · 1,00 · 0,95 · 0,90 · 0,80.

**Tvary poklesu (5):**

| tvar | čo sa deje |
|---|---|
| **náhly** | výhoda skočí na cieľ v okamihu nástupu |
| **lineárny** | výhoda klesá lineárne od nástupu po koniec B; priemer v B = cieľ |
| **režimový** | od nástupu má výhodu len jeden pozorovaný režim, ostatné cieľ − Δ; priemer v B = cieľ |
| **dočasné zmiznutie** | prostredná tretina B bez výhody (PF 1,00), zvyšok B kompenzuje na cieľ |
| **náklady** | hrubá výhoda ostáva, náklad rastie od nástupu tak, aby čistý PF v B = cieľ |

**Načasovanie nástupu (3)**, požiadavka „počas WF, na prechode a vnútri trezoru“:

| nástup | kedy | čo to testuje |
|---|---|---|
| **počas WF** | posledná tretina L (posledné okná WF K8) | či WF zachytí začínajúci pokles skôr než trezor |
| **na prechode** | začiatok B | pokles neviditeľný na L, celý len v trezore |
| **vnútri trezoru** | stred B | polovica trezoru ešte s výhodou L |

**Pri nástupe počas WF:**
- PF na L klesne pod 1,50.
- Kalibrácia drží **PF optima na celom L = 1,50 pred poklesom**. Skutočný PF optima na L sa zapíše.
- Ako vplýva na krok 4, sa meria, nekompenzuje sa.

**Kombinácie:**
- tvary náhly a lineárny × 3 načasovania;
- režimový, dočasné zmiznutie a náklady len „na prechode“. Ich definícia je viazaná na B; ostatné načasovania by sa s inými tvarmi prekrývali.
- Spolu **9 režimov degradácie** × 11 PF = **99 buniek**.

## 4. Postup v každom svete (párovo)

**Varianty na tom istom svete a tom istom kandidátovi kroku 4:**
1. produkcia;
2. `prod · K8 · diag` (výskumný kandidát);
3. **bez WF:** kroky 4, 5, 9 a 8;
4. **bez trezoru:** kroky 4–6 a 9;
5. **bez kroku 4:** ten istý kandidát v krokoch 5, 6, 9 a 8 aj pri neúspešnom kroku 4 (ako E0 Q6).

**Všetky kroky sa spočítajú pri každom svete, bez skorého konca.** Zapíšu sa:
- pravda (štyri druhy PF);
- zložky trezoru ako v E0 (obchodné, mesačné a HAC t, PF, roky);
- výhoda okien WF.

## 5. Hypotézy a rozhodnutia (vopred)

**Tri stavy pri každom rozhodnutí:** splnené, nepreukázané, preukázane prekročené. Intervaly sú Clopper–Pearsonove a simultánne cez deklarovanú rodinu.

- **H2a (ochrana).** Pre každý z 9 režimov degradácie je podiel FP (svety s populačným PF kandidáta v B ≤ 1,00) < 1 %.
  - *Splnené:* horná hranica simultánneho CI cez 9 režimov < 1 % (intersection-union).
  - *Preukázane prekročené:* dolná hranica > 1 % v niektorom režime.
- **H2b (WF).** Pre každý režim sa meria **dodatočná ochrana WF** = P(FP | bez WF) − P(FP | so WF), párovo (McNemar, Newcombe), na tých istých svetoch.
  - „WF nepridáva ochranu“ sa uzná len vtedy, keď P(FP | bez WF) má hornú hranicu < 1 % **v každom** režime.
  - Inak „WF pridáva ochranu“ v režimoch, kde je párový rozdiel preukázaný, a „nepreukázané“ v ostatných.
  - **Ani výsledok „nepridáva“ neznamená, že WF je nepotrebný.** Platí len pre tieto mechanizmy degradácie a odporúčanie vyžaduje nezávislé potvrdenie na nových seedoch a nových generátoroch.
- **H2c (sila).** Priechodnosť celej cesty pri populačnom PF kandidáta v B ≥ 1,10 podľa režimu a cieľového PF, s CI. Je to mapa, nie test.
- **H2d.** Podiel schválení pri 1,00 < PF_B < 1,10 podľa režimu.
- **H2e (krok 4).** Párovo P(🟡 | bez kroku 4) − P(🟡 | s krokom 4) zvlášť pri PF_B ≤ 1,00 (ochrana) a PF_B ≥ 1,10 (strata sily).
- **H2f (WF ako skorá výstraha).** Pri nástupe „počas WF“ sa porovná P(WF neprejde) s nástupom „na prechode“ pri tom istom cieľovom PF, párovo po seede (ten istý svet pred poklesom).

## 6. Veľkosť vzorky

| bunky | svetov na bunku | účel | presnosť |
|---|---|---|---|
| PF_B ≥ 1,05 (7 úrovní × 9 režimov = 63) | 200 | sila (mapa) | ±6,9 b. b. |
| PF_B ≤ 1,00 (4 úrovne × 9 režimov = 36) | 400 | ochrana; spoja sa 4 úrovne → 1 600 na režim | pri 0 FP horná hranica 0,23 % jednotlivo, 0,39 % simultánne cez 9 |
| **spolu** | | | **12 600 + 14 400 = 27 000 svetov** |

**Výpočet:**
- ≈ 8 s na svet (5 variantov, bez skorého konca), čiže ≈ 60 h jadra a **≈ 10 h pri 6 procesoch** na Mac mini.
- Kalibračný modul hub nepodporuje a hub sa nemení.
- **Alternatíva so 100 svetmi v bunkách sily** (±9,8 b. b.): ≈ 47 h jadra, ≈ 8 h.
- **Na rozhodnutie používateľa:** rozsah sily (200 alebo 100) a či E2 pobeží cez noc.

**Pred štartom:** pilot časovania na pilotných seedoch (0–999 999). Ak by odhad presiahol 14 h pri 6 procesoch, zmenší sa počet svetov v bunkách sily. Ochranná časť sa nezmenšuje.

## 7. Izolácia, seedy a ochrana výskumu

- **Seedy:** vývojový podrozsah 3 400 000 – 3 599 999 (E2). Zapečatené seedy 10 000 000+ a nové generátory sa nepoužijú.
- **Izolovaná stage `e2`:**
  - metodika, kód a report commitnuté a zmrazené pred behom;
  - samostatný worktree;
  - snapshot `vaults.json` potvrdenia;
  - odtlačok kódu a vstupov v každom riadku;
  - koncový záznam aj pri prerušení;
  - bez `--limit`.
- **Kontrola zhody:** režim „náhly na prechode“ s cieľom 1,50 je svet potvrdenia r150 (bez poklesu). Jeho 🟡 musí sedieť s potvrdením (49,1 %, 45–53 %) v rámci CI, inak je E2 neplatný.
- Výsledky E2 sú vývojové a nie sú nezávislé potvrdenie. Všetko ide do [EXPERIMENTY.md](EXPERIMENTY.md).

## 8. Čo E2 neodpovie

- Výber parametrov pri optimalizácii (strata výhody výberom), to je E4.
- Sila pri inom počte obchodov na L, to je E3.
- Kalibrácia korekcie viacnásobného testovania celej rodiny, to je návrh E1R ([10](10_METODIKA_E1.md) § 10).
- Mechanizmy degradácie mimo 9 režimov, napríklad zmena štruktúry trhu so zmenou optima. Tie patria do nezávislého potvrdenia na nových generátoroch.

## 9. Na schválenie

1. 9 režimov degradácie (5 tvarov, z toho náhly a lineárny × 3 načasovania) × 11 PF.
2. Varianty: produkcia, K8 · diag, bez WF, bez trezoru, bez kroku 4, párovo.
3. Rozhodovacie pravidlá H2a–H2f a výhrada k záveru o WF.
4. Veľkosť: 200 alebo 100 svetov v bunkách sily, 400 v ochranných; ≈ 10 h, prípadne ≈ 8 h, pri 6 procesoch.
5. Seedy 3 400 000+ a kontrola zhody s potvrdením.
6. Doplnková časť E2-AC: ochrana pri sériovej závislosti, ≈ 1 200 svetov (§ 0). Áno alebo nie.
