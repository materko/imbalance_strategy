# 47 — Metodika E3-C: držanie, overnight, závislosť, rodiny, výnimka 20/rok, dĺžka histórie a náklady podľa TF (NÁVRH, 18. 12. 2026)

**Stav:**
- **Návrh na schválenie. Nespúšťa sa.** Po schválení: implementácia rozšírenia generátora s vlastnými testami,
  kontrola A → B → C, commit konečnej metodiky a kódu, zápis do [EXPERIMENTY.md](EXPERIMENTY.md), až potom beh.
- Nadväzuje na [21_METODIKA_E3.md](21_METODIKA_E3.md) § 2 (E3-C), [37_METODIKA_E3AB.md](37_METODIKA_E3AB.md) (čo sa
  z E3-A/B presunulo sem), [39_E3.md](39_E3.md) (výsledky E3-A/B), [28_E1H.md](28_E1H.md) (odolné t) a
  [46_E5.md](46_E5.md) (žiadny filter degradácie sa neodporúča, E3-C ho preto nepoužíva).
- Produkčné kritériá, prahy, WF, trezor, stratégie, register, hub ani chránené dáta sa nemenia. Trezory sa
  neotvárajú. Produkčný kód (`tester/register.py`, `tester/vault.py`, `tester/smernica/`) sa nemení; všetko nové je
  v `tester/calibration/`.
- Výsledky sú vývojové. Pred akoukoľvek zmenou smernice treba nezávislé overenie na nových mechanizmoch generovania
  a na zapečatených seedoch 10 000 000+.

## 0. Prečo E3-C

E3-A/B zmerali silu a ochranu celej cesty na stabilnom svete E2: binárna RR 1,5, náklad 0,0329 R, obchody 30–180 min
bez overnight, nezávislé výsledky, MNQ kalendár. Mimo zostalo:

| téma | prečo na tom záleží | odkiaľ |
|---|---|---|
| držanie a overnight podľa TF | jedna pozícia naraz ubera obchody; dlhé držanie spája dni a mení n_eff | 21 § 2 |
| časové zhlukovanie a spoločné dni | viac obchodov v jeden deň = menej nezávislej informácie | 21 § 2, 38 § 8 |
| závislosť výsledkov vrátane zápornej, aj pri 4h | t je liberálne pri kladnej závislosti (E1H); na 4h ju L nevie vylúčiť | 25 § 4, 28 |
| rodiny výsledkov (GARCH, režimy) | `DegradedWorld` ich nepodporuje (kontrola A E3, B1); E1 ukázal 1,3–3,5× viac N | 37 B1 |
| výnimka 20 obchodov za rok | produkcia ju má (§ 16: min. 20/rok, t_req + 0,5, ≥ 150 v trezore), E3-A/B ju nemeria | 37 B3 |
| kontrolovaná dĺžka histórie | E3-B (6E proti MNQ) mení naraz trh, kalendár, WF, B/L aj prah | 37 § 8 |
| náklady podľa TF | fill v2 je v tickoch, v R rastie pri menšom stope krátkych TF | 38 § 8 |

E3-C **nie je pravidlo**. Je to mapa so známymi intervalmi; rozhodovacie pravidlo má len ochrana (H3c, § 6).

## 1. Otázky

| | otázka | časť |
|---|---|---|
| **C-H1** | Ako sa mení sila a ochrana celej cesty pri profiloch TF (frekvencia, držanie, overnight, zhlukovanie) pri typickom N | C1 |
| **C-H2** | Čo spraví sériová závislosť (slabá, stredná kladná, záporná) v každom profile, aj pri 4h | C1 |
| **C-H3** | Ako sa mení sila pri rodinách GARCH a režimy proti binárnej pri rovnakom N a PF | C2 |
| **C-H4** | Čo dáva výnimka 20/rok nízkofrekvenčným hypotézam proti produkčnej bráne 50/rok (párovo) a či drží ochranu | C3 |
| **C-H5** | Vplyv dĺžky histórie pri rovnakom generátore, WF, pomere B/L a prahu (a) pri pevnej frekvencii, (b) pri pevnom N | C4 |
| **C-H6** | Koľko sily stoja realistické náklady podľa TF pri rovnakej hrubej výhode (párovo) | C5 |
| **C-H7** | Produkčné t proti min(EWC, mesačné) s t-referenciou na tých istých svetoch (párovo, len výskumné) | všetky |

## 2. Rozšírenie generátora (vyžaduje vývoj a vlastné testy)

Nový svet `e3c.ProfileWorld(DegradedWorld)` s κ = 1 (stabilná výhoda, úroveň 1,50 ako v E3). Všetko je v
`tester/calibration/e3c.py`; `World` ani `DegradedWorld` sa správaním pre existujúce stage nemenia (test: odtlačky
svetov E2, E3 a E5 na 20 seedoch sú bajtovo rovnaké pred a po).

### 2.1 Mechanizmy

| mechanizmus | dnes | E3-C |
|---|---|---|
| **držanie** | U(30, 180) min | lognormálne s mediánom a p90 profilu (§ 3) |
| **overnight** | nikdy (seansa 14:30–21:00 UTC) | obchod, ktorého držanie presiahne koniec seansy, sa zatvorí v ďalší obchodný deň v čase podľa zvyšku držania; podiel kalibrovaný na profil |
| **zhlukovanie dní** | Poisson udalostí na deň | záporne binomické počty na deň (disperzia profilu) — podiel obchodov optima v dňoch s ≥ 2 obchodmi podľa L |
| **závislosť po obchodoch** | len denný Markov (E2-AC) | skrytý stav po **udalostiach** (prepnutie s pravdepodobnosťou f, posun p o ±δ); f < 0,5 kladná, f > 0,5 záporná |
| **rodiny** | `DegradedWorld._outcome` binárny | `garch` (t(4) + GARCH(1,1), orez −1 R, ako `World`) a `regime` (skrytý stav, posun p 0,06, ako `World`) aj v `ProfileWorld` |
| **náklad** | 0,0329 R | profilový (§ 3.2), svet nezávisí od nákladu (párovo) |
| **kalendár** | trh z `register.MARKETS` | aj syntetický trh `SYN-<roky>` len v `tester/calibration` (§ 5.4); `register.MARKETS` sa nemení (test) |

### 2.2 Cieľ závislosti je ρ₁ obchodov optima, nie parametra

Stav po udalostiach sa pri jednej pozícii a podiele udalostí optima riedi. Preto:
- cieľ je **ρ₁ PnL obchodov optima na L** (po jednej pozícii): `nez` 0, `ac_slaba` +0,05, `ac_stredna` +0,10,
  `ac_zaporna` −0,10;
- (f, δ) sa pre každý profil kalibruje na veľkej vzorke (1 000 000 obchodov optima, seed kalibrácie) tak, aby
  realizované ρ₁ bolo v ± 0,02 od cieľa a marginálny PF optima v ± 0,02;
- ak cieľ nie je dosiahnuteľný (napr. −0,10 pri 4h a overnight), bunka sa vopred označí „cieľ nedosiahnutý, skutočné
  ρ₁ = …“ a meria sa pri najbližšej dosiahnuteľnej hodnote. Nemení sa po pohľade na výsledky behu;
- `ac_stredna` +0,10 zodpovedá p95 až p99 ρ₁ na L pri 3m–15m ([20_l_tf.json](20_l_tf.json)); záporná −0,10 je mimo
  pozorovaného (zápornú závislosť nemá žiadna hypotéza po BH), meria sa ako stres.

### 2.3 Testy generátora (pred behom, seedy 4 900 000+)

1. Odtlačky existujúcich stage bez zmeny (§ 2).
2. Na 40 svetoch na bunku mimo plánu: medián držania, p90 držania, podiel overnight, podiel obchodov v dňoch s ≥ 2,
   ρ₁ a N optima na L v tolerancii (držanie ± 10 %, overnight ± 3 b. b., ρ₁ ± 0,02, N ± 5 %, PF ± 0,02).
3. Bez výhody (PF 1,00): hrubá stredná hodnota optima 0 pri každej rodine a závislosti (± 3 MCSE).
4. Jedna pozícia: žiadne dva obchody konfigurácie sa neprekrývajú; overnight obchod blokuje ďalší deň.
5. Determinizmus: ten istý seed = ten istý svet; náklad nemení svet.
6. Syntetický trh: L, B, okná L po rokoch a WF 18/6 sedia s definíciou § 5.4; `register.MARKETS` je po importe
   rovnaký.

## 3. Profily TF

### 3.1 Parametre (z diagnostiky L, [15](15_L_DIAGNOSTIKA.md), [20](20_DODATOCNE.md) § 2)

| profil | TF | obchodov za rok p50 (p10) | držanie medián (p90) | overnight | zhlukovanie (podiel v dňoch ≥ 2) | N na L MNQ (3,4 r.) p50 |
|---|---|---|---|---|---|---|
| **rýchly** | 1m–3m | 500 (180) | 15 min (60) | 0 % | z L | ≈ 1 700 |
| **intraday** | 5m–30m | 225 (90) | 45 min (180) | 1 % | z L | ≈ 765 |
| **hodinový** | 1h–2h | 150 (55) | 2 h (8 h) | 11 % | z L | ≈ 510 |
| **swing** | 3h–4h | 45 (15) | 8 h (40 h) | 54 % | z L | ≈ 153 |

- Presné hodnoty (mediány, p10, p90, podiel v dňoch ≥ 2) spočíta pred registráciou skript `47_profily.py` z riadkov
  [15_l_diag.json](15_l_diag.json) a histórie behov kroku 3 **len na L** (bez trezoru, roka A, C). Výstup
  `47_profily.json` sa commitne s konečnou metodikou a ide do snapshotu vstupov. Hodnoty v tabuľke sú orientačné.
- Swing pri p50 (45/rok) neprejde produkčnou bránou 50/rok; preto je v C1 a zároveň jadrom C3.

### 3.2 Náklad podľa profilu (C5)

- Náklad v R = (poplatok + ½ spreadu + sklz SL podľa `tradebot/core/fill_v2.json`, MNQ) / riziko obchodu.
- Riziko obchodu = medián vzdialenosti počiatočného SL × hodnota bodu z obchodov behov kroku 3 na L podľa TF
  (`initial_stop_loss_abs`, `open_rate`), spočíta `47_profily.py`.
- Ak pre profil chýba ≥ 20 hypotéz so stopom, použije sa mriežka 0,0329 × {1, 2, 3} R a bunka sa označí
  „modelované“.
- Orientačne: rýchly ≈ 0,08–0,12 R, intraday ≈ 0,04–0,06, hodinový ≈ 0,03, swing ≈ 0,015–0,02.

## 4. Proces a metriky (ako E3, párovo na každom svete)

| proces | definícia |
|---|---|
| **produkcia** | k4 (min. 50/rok) ∧ k5 ∧ WF prod ∧ k9 ∧ k8 |
| **K8 · diag** | k4 ∧ k5 ∧ WF K8 diag ∧ k9 ∧ k8 |
| **bez WF** (výskumné) | k4 ∧ k5 ∧ k9 ∧ k8 |
| **výnimka 20/rok** (C3, a ako diagnostika pri swing v C1) | hľadanie s min. 20/rok, krok 4 s 20/rok, t_req + 0,5, ≥ 150 obchodov v trezore; WF prod a K8 · diag |
| **t-alternatíva** (C-H7, výskumné) | to isté ako produkcia, ale trezor s min(EWC, mesačné) s t-referenciou (E1H) namiesto produkčného t |

Na každom svete sa zapíše (ako E3 § 3):
- N na L, IS (prvý učiaci blok WF), OOS po kúskoch, N v trezore, obchody za rok po rokoch L;
- n_eff / n (L, B), ρ₁ a ρ₁ |PnL| obchodov kandidáta, medián držania a podiel overnight kandidáta;
- výsledok a dôvod každého kroku pre každý proces; populačný PF kandidáta na L, v B a realizovaný PF;
- trojstavová klasifikácia zamietnutia (E3 § 4; CI PF blokovým bootstrapom obchodov, blok = 5 obchodných dní);
- t trezoru produkčné a t-alternatíva, t_req.

## 5. Plán

PF optima: **1,00** (ochrana) a **1,50, 1,75** (sila). Na bunku: PF 1,00 **400** svetov (0 FP → horná CP 0,92 %),
PF 1,50 a 1,75 po **150** (polovičná šírka CP ≈ 8 b. b.).

### 5.0 Platnosť (C0, 400 svetov)
- Replika bunky E3: pôvodný svet E2 (držanie 30–180 min, nezávislé, binárna), MNQ, N 1 000, PF 1,50, náklad 0,0329 R,
  na nových seedoch. 🟡 K8 · diag sa porovná s E3 374/800 testom nezhody z E5 (99 % Newcombe, neplatné len ak
  interval vylučuje 0 a |Δ| ≥ 5 b. b.).

### 5.1 C1 — profil × závislosť (MNQ, N p50 profilu, binárna, náklad 0,0329 R)
- 4 profily × 4 závislosti (`nez`, `ac_slaba`, `ac_stredna`, `ac_zaporna`) × (400 + 150 + 150) = **11 200**.
- Rovnaké úrovne závislosti aj pri 4h (21 aktualizácia 16. 12.).

### 5.2 C2 — rodiny (intraday profil, MNQ, nezávislé okrem rodiny `regime`)
- 3 rodiny (`binary`, `garch`, `regime`) × N {1 000, 2 000} × 700 = **4 200**.
- Binárna je v bunke, aby porovnanie bolo pri tom istom profile a kalibrácii.

### 5.3 C3 — výnimka 20/rok (MNQ, swing profil držania)
- Frekvencie {20, 35, 50, 75} obchodov za rok (N na L ≈ 68, 119, 170, 255).
- PF 1,00 (400), 1,50, 1,75, **2,00** (po 150) = 850 na frekvenciu → **3 400**.
- Na každom svete oba procesy (produkcia aj výnimka) = dve hľadania kroku 4 (čas ≈ 1,6×).
- Vopred známe obmedzenie: MNQ B má 2,9 roka, takže pri < 52/rok nemá trezor 150 obchodov a výnimka nemôže prejsť.
  C3 to zmeria (nie predpokladá) a pri 75/rok ukáže, či výnimka niečo pridá nad produkciu.

### 5.4 C4 — kontrolovaná dĺžka histórie (syntetický trh)
- `SYN-<roky>`: MNQ kalendár obchodných dní posunutý tak, aby L malo {2,5; 3,4; 5; 7} roka, B = 0,86 × L (pomer MNQ),
  WF 18/6, okná L po rokoch podľa toho istého pravidla, **t_req pevne MNQ** (3,768 zo snapshotu), k_eff pevne MNQ.
- (a) pevná frekvencia 225/rok (N rastie s dĺžkou), (b) pevné N 1 000 (frekvencia klesá s dĺžkou).
- Intraday profil, nezávislé, binárna. 4 dĺžky × 2 dizajny × 700 = **5 600**.
- MNQ dĺžka 3,4 je v oboch dizajnoch (kontrola zhody so skutočným MNQ kalendárom ± CI).

### 5.5 C5 — náklad podľa TF (párovo, bez nových svetov)
- Svety C1 `nez` pri PF 1,50 a 1,75 (4 profily × 300 = 1 200) sa vyhodnotia druhýkrát s nákladom profilu (§ 3.2).
  Hrubá výhoda je rovnaká, čistý PF klesne; zapíše sa aj nový populačný čistý PF.
- 1 200 ďalších vyhodnotení celej cesty.

### 5.6 Rozsah a čas

| časť | svetov | vyhodnotení |
|---|---|---|
| C0 | 400 | 400 |
| C1 | 11 200 | 11 200 |
| C2 | 4 200 | 4 200 |
| C3 | 3 400 | 6 800 (dve hľadania) |
| C4 | 5 600 | 5 600 |
| C5 | 0 | 1 200 |
| **spolu** | **24 800** | **29 400** |

- Odhad ≈ 5–7 s na vyhodnotenie a jadro (E3 3,9 s, E5 6,6 s; rýchly profil a overnight viac) → pri 5 procesoch
  **≈ 8–11 h**, beh cez noc. Kalibrácia amplitúd a závislosti (≈ 110 scenárov) ≈ 1–2 h pred behom.
- Ak dymový beh ukáže > 12 h, poradie skrátenia je vopred: C2 na N 1 000 len (−2 100), potom C4 bez 7 r. (−1 400).

## 6. Rozhodovacie pravidlo a štatistika

- **H3c (ochrana), jediné pravidlo:** v každej bunke PF 1,00 a každom procese 0 FP zo 400 → horná CP 0,92 %
  → „< 1 % splnené“. Pri ≥ 1 FP: „preukázane prekročené“ (dolná CP > 1 %) alebo „nerozhodnuté“. Simultánne cez bunky
  je tvrdenie orientačné (ako E3).
- **Porovnania (deklarovaná rodina, Bonferroni):**
  - C1: každá závislosť proti `nez` v tom istom profile, 🟡 K8 · diag aj produkcia pri PF 1,50 a 1,75
    (4 × 3 × 2 × 2 = 48 porovnaní, nepárové, Newcombe, 0,05/48);
  - C2: `garch` a `regime` proti `binary` pri tom istom N (2 × 2 × 2 × 2 = 16, 0,05/16);
  - C3: výnimka proti produkcii na tých istých svetoch (párovo, presný test nesúhlasných párov, 4 × 3 = 12, 0,05/12);
  - C4: trend sily v log(dĺžky) v každom dizajne a procese (logistická regresia, sklon s 95 % CI; Bonferroni 0,05/8);
  - C5: profilový náklad proti 0,0329 R párovo (4 × 2 × 2 = 16, 0,05/16);
  - C-H7: t-alternatíva proti produkcii párovo, len výskumné, bez Bonferroniho, uvedené ako popis.
- MCSE pri každom podiele, CP 95 %; „netestované“ pri < 50 % svetov s kandidátom kroku 4 (E3 V7).

## 7. Platnosť (vopred)

- C0 bez preukázanej nezhody s E3 (§ 5.0).
- Kalibrácia: PF optima na L a v B, ρ₁, držanie, overnight a zhlukovanie v tolerancii § 2.3 na overovacej vzorke
  (seed overenia), každý scenár.
- Izolácia ako E5: izolovaný worktree, jeden odtlačok kódu, rovnaké vstupy, presný plán, posledný segment neprerušený,
  chyby 0 (≤ 0,1 % len ak chyba nie je v jednej bunke; inak neplatné).
- **Dôsledok neplatnosti:** report sa zapíše s označením „neplatné“, výsledky sa nevykladajú, príčina sa opíše a nový
  beh je nová registrácia (nové seedy, A → B → C).

## 8. Seedy

- Výskum E3-C: **5 000 000 – 5 299 999** (nový blok; 4 700 000 – 4 899 999 je rezervované pre E4, 4 900 000 –
  4 999 999 pre dymové behy). Vzorec: 5 000 000 + časť · 100 000 + bunka · 1 000 + i.
- Kalibrácia a overenie: `CALIBRATION_SAMPLE_SEED` a `VERIFY_SAMPLE_SEED` so značkou `e3c` (ako doteraz).
- Dymové a technické testy, testy generátora, pilot času: len 4 900 000 – 4 999 999, nikdy v rozsahu výskumu.
- Zápis do `seed_registry.json` a predštartová kontrola `40_audit_seedov.py` (žiadne prekrytie).
- 10 000 000+ ostáva zapečatené.

## 9. Výstupy

- `48_E3C_report.md`, `48_E3C_cells.json` (všetky bunky, procesy, intervaly);
- výklad `49_E3C.md`: mapa sily a ochrany podľa profilu TF a závislosti, rodiny, výnimka, dĺžka histórie, náklady;
- aktualizovaná tabuľka „TF → N, frekvencia, sila, FP“ (39 § 8) s riadkami **merané v E3-C** namiesto „modelované“
  tam, kde profil zodpovedá;
- riadok v [EXPERIMENTY.md](EXPERIMENTY.md).

## 10. Obmedzenia (vopred)

- Syntetický svet: jedna stratégia s mriežkou, binárny výsledok v jadre (okrem C2). Profil TF je frekvencia, držanie,
  overnight a zhlukovanie, nie sviečky; overnight nemení rozdelenie výsledku (gap riziko sa nemodeluje).
- Strata výhody výberom parametrov (E4), závislosť medzi hypotézami (E1R) a degradácia (E2, E5) sa tu nemerajú.
- Náklad v R z mediánu stopu je hrubý; rozptyl stopov v rámci TF sa nemodeluje.
- Syntetický trh v C4 izoluje dĺžku, ale nie režimy reálnej histórie (dlhšia skutočná história má viac režimov).
- Produkcia sa nemení. Návrh zmeny smernice by vyžadoval samostatné rozhodnutie, nezávislé overenie na nových
  mechanizmoch a zapečatených seedoch.

## 11. Čo treba schváliť

1. Rozsah C0–C5 a veľkosti buniek (§ 5), spolu ≈ 24 800 svetov, ≈ 8–11 h.
2. Úrovne závislosti ako ρ₁ obchodov optima vrátane −0,10 (§ 2.2).
3. Náklad podľa profilu z obchodov kroku 3 na L (§ 3.2), s náhradnou mriežkou.
4. Syntetický trh pre C4 s pevným t_req a k_eff MNQ (§ 5.4).
5. Seedy 5 000 000 – 5 299 999 (§ 8).
6. Postup: vývoj generátora a testy → kontrola A → B → C → commit metodiky v2 a kódu → dymový beh na 4 900 000+ →
   beh bez ďalšieho schválenia → report a výklad.
