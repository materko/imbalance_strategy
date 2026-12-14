# 10 — Metodika E1: kalibrácia trezoru (NÁVRH na schválenie, 14. 12. 2026)

**Stav:** návrh. E1 sa nespúšťa bez schválenia používateľa a kontroly A → B → C. Po schválení sa táto metodika commitne pred behom.

**Rámec:**
- E1 je **mapovanie**, nie zmena smernice. Prahy trezoru sa **automaticky neznižujú**.
- Výsledkom je mapa sily a ochrany a zoznam kritérií na samostatné potvrdenie: nové seedy 10 000 000+ a nové generátory.

## 1. Účel a dva ciele

E1 meria **samotný trezor** (krok 8) na vzorkách obchodov so **známou populačnou výhodou**. Odpovedá na dve odlišné otázky:

1. **Cieľ 1 — podmienená priechodnosť trezoru:**
   - P(trezor prejde | populačný čistý PF, N, rodina výsledkov, m);
   - kedy dosiahne 60, 70, 80 a 90 %.
2. **Cieľ 2 — sila celého procesu:**
   - P(🟡) = P(kroky 4–9) × P(trezor | …);
   - prvý činiteľ sa vezme z E0 a potvrdenia (WF 73,6 % pri PF 1,50 a 41,4 % pri PF 1,30);
   - E0 ukázal, že WF a trezor nie sú preukázane nezávislé (OR 1,33, CI 0,92–1,92), preto sa súčin uvádza **ako aproximácia s touto výhradou**;
   - presnú silu celého procesu meria E3 (celá cesta).

Odhady **840 a 2 700 obchodov** ([07](07_DIAGNOSTIKA_A_PLAN.md), [09](09_E0.md)) patria k **cieľu 1**, a to len k t-kritériu. E1 ich overí priamo: bunky PF 1,42 a 1,22 (populačné PF kandidátov z E0) pri N 840 a 2 700.

## 2. Hypotézy (vopred, rodina 6)

- **H1a:** pri PF ≥ 1,20 a N 500–1 000 tvorí ≥ 80 % straty priechodnosti trezoru t-kritérium. PF ≥ 1,10, roky v pluse ani počet obchodov ju netvoria.
- **H1b:** pravidlo min(obchodné, mesačné t) stojí ≥ 5 b. b. priechodnosti proti samotnému obchodnému t pri PF 1,40 a N ≈ 690. Pri autokorelovaných výsledkoch zároveň **znižuje veľkosť testu** pri PF = 1,00. Merajú sa obe strany.
- **H1c:** pri rovnakom PF a N sa priechodnosť medzi rodinami výsledkov líši o > 10 b. b.
- **H1d:** veľkosť testu (prechod trezorom pri populačnom PF presne 1,00) je pre každú rodinu ≤ nominálnej hladine α_m = p_max zodpovedajúceho prahu. Ak rodina hladinu prekročí, uvedie sa, o koľko, a ktoré kritérium to opravuje.
- **H1e:** potrebné N pre 60, 70, 80 a 90 % podmienenej priechodnosti (cieľ 1) ako funkcia PF, rodiny a m. Pri PF 1,42 a N 840 je priechodnosť ≈ 80 %, pri PF 1,22 a N 2 700 tiež ≈ 80 %, čím sa overia odhady.
- **H1f:** pri PF ≤ 1,00, PF v (1,00; 1,10) a PF ≥ 1,10 sa zamietnutia rozdelia na:
  - „chýbajúca výhoda“ (PF_pop ≤ 1,00);
  - „slabá výhoda“;
  - „nedostatok dôkazov“ (PF_pop ≥ 1,10 a t < t_req).

## 3. Generátor vzoriek trezoru

**Vzorka sa generuje priamo**, bez sveta a hľadania:
- N obchodov rozložených rovnomerne v čase (Poisson) v trezore dĺžky D mesiacov;
- dátumy nesú mesačné t aj roky;
- výsledky z danej rodiny s **presne kalibrovaným** populačným čistým PF:
  - binárne rodiny analyticky;
  - ostatné nezávislým odhadom s ≥ 10⁶ obchodmi, ako sa uvedie v reporte.

**Náklad:** 0,0329 R z každého obchodu (ako v potvrdení).

**Rodiny výsledkov (8):**
1. binárna RR 1,5 : 1, ako generátor potvrdenia (kontrola zhody s E0);
2. binárna RR 1 : 1;
3. binárna RR 3 : 1 (zriedkavé veľké výhry);
4. ťažké chvosty: t(3), orezané na [−3, +6] R a posunuté na cieľový PF;
5. extrémne obchody: binárna RR 1,5 : 1 a 1 % obchodov × 10 R výhra (PF kalibrovaný vrátane nich);
6. GARCH(1,1) s t(4), parametre ako v potvrdení;
7. autokorelácia AR(1) na skrytom stave pravdepodobnosti výhry, ρ₁ výsledkov ≈ 0,1;
8. to isté pri ρ₁ ≈ 0,3.

**Kontrola zhody s E0:**
- Rodina 1 pri N ≈ 690, D = 36 a PF 1,416 a 1,219 musí reprodukovať priechodnosť trezoru z E0: 65 % a 10 %, v rámci 95 % CI.
- Ak nie, E1 je neplatný a generátor sa opraví pred akoukoľvek interpretáciou.
- Rozdiel môže vzniknúť tým, že kandidáti v E0 nemajú v B homogénnu výhodu. Vtedy sa pridá rodina „zmes výhod“ podľa rozdelenia `truth_B` z E0.

## 4. Mriežka

| faktor | úrovne |
|---|---|
| populačný čistý PF | 0,90 · 1,00 · 1,05 · 1,10 · 1,15 · 1,20 · **1,22** · 1,30 · **1,42** · 1,50 (10) |
| N obchodov v trezore | 150 · 300 · 500 · 690 · **840** · 1 000 · 1 500 · 2 000 · **2 700** · 3 000 (10) |
| dĺžka trezoru D | 36 mesiacov (MNQ) pre celú mriežku; pre rodinu 1 navyše 24 a 60 mesiacov (oddelí N od dĺžky) |
| rodina | 8 (časť 3) |
| m | z toho istého t sa post hoc vyhodnotí m ∈ {1, 10, 64, 167, 500} a BHY (r* = 1) aj Bonferroni |

**Merané v každej vzorke:**
- t z obchodov, HAC t, mesačné t a výsledné t;
- šikmosť (prah +0,3 pri < −1, 250 obchodov);
- PF vzorky, roky v pluse, n_eff, ρ₁;
- stav trezoru (`vault.evaluate`, ten istý kód ako produkcia);
- každé kritérium zvlášť.

## 5. Veľkosť vzorky

**Bunky so silou** (PF ≥ 1,05): **400 vzoriek na bunku**, polovičná šírka 95 % CI ≤ 4,9 b. b.

**Veľkosť testu** (PF 0,90 a 1,00):
- 2 000 vzoriek na bunku;
- pri PF = 1,00 je cieľom odhad veľkosti s hornou hranicou (Clopper–Pearson);
- nominálna hladina pri m = 64 je p_max = 8,2·10⁻⁵, takže **priamo sa dá overiť len veľkosť testu pri malom m**: pri m = 1 je nominál 2,5 %, pri 2 000 vzorkách ±0,7 b. b.;
- pre veľké m sa veľkosť odhadne z rozdelenia t pod nulou: kvantily a porovnanie s N(0,1), Kolmogorov–Smirnov a chvost P(t > x) pre x do 3.

**Počty:**

| časť | výpočet | vzoriek |
|---|---|---|
| hlavná mriežka, sila | 8 rodín × 8 PF × 10 N × 400 | 256 000 |
| hlavná mriežka, nuly | 8 × 2 PF × 10 N × 2 000 | 320 000 |
| dĺžky trezoru 24 a 60 mesiacov (rodina 1) | 2 × (8 × 10 × 400 + 2 × 10 × 2 000) | 144 000 |
| **spolu** | | **≈ 720 000 vyhodnotení trezoru** |

## 6. Metriky a kritériá výsledku (diagnostické)

**Pre každú bunku:**
- priechodnosť trezoru (cieľ 1) a každého kritéria zvlášť, s presným CI;
- **marginálna strata kritéria:** priechodnosť bez neho mínus s ním, na tých istých vzorkách, párovo s Newcombovým CI;
- **marginálna ochrana kritéria:** prechod pri PF ≤ 1,00 bez neho mínus s ním.

**Mapa potrebného N** pre 60, 70, 80 a 90 % (cieľ 1):
- najmenšie N v mriežke, pri ktorom **dolná** hranica CI ≥ cieľ (konzervatívne);
- navyše bodový odhad z logistickej interpolácie v N.

**Cieľ 2 (aproximácia):** P(kroky 4–9 | PF, N) z E0 a potvrdenia × P(trezor). Uvedie sa len pre PF 1,30 a 1,50 pri N ≈ 1 000 na L, kde sú dáta, s výhradou závislosti.

**Kritériá výsledku:**
- „Kritérium X je hlavná strata“, ak jeho marginálna strata ≥ 50 % celkovej straty v bunkách PF 1,20–1,50, N 500–1 000.
- „Kritérium X chráni“, ak jeho vypnutie zvýši prechod pri PF ≤ 1,00 nad nominálnu hladinu α_m v niektorej rodine. Rozhoduje horná hranica simultánneho CI cez 8 rodín.
- „Veľkosť testu prekročená“, ak dolná hranica CI veľkosti pri PF = 1,00 a m = 1 > 2,5 %.
- **Nič z toho nemení prah.** Výsledok je mapa a podklad pre rozhodnutie používateľa.

**Viacnásobné testovanie:**
- H1a–H1f tvoria vopred deklarovanú rodinu 6 hypotéz.
- Pri porovnaní kritérií Bonferroni cez 7 kritérií × 8 rodín = 56 intervalov.
- Mapy sú odhady s presnými CI, nie testy.

## 7. Izolácia, seedy a ochrana výskumu

- **Seedy:** 3 200 000 – 3 399 999 (podrozsah E1). Seed vzorky je odvodený z (rodina, PF, N, D, index) cez sha256, takže je deterministický a nezávisí od počtu procesov.
- **Izolovaná stage `e1`** ako `confirm_alt` a `e0`:
  - metodika a kód commitnuté a čisté;
  - samostatný worktree;
  - snapshot `vaults.json` z potvrdenia;
  - odtlačok v každom riadku;
  - bez `--limit`;
  - jedno zopakovanie pri chybe.
- **Nové generátory** pre finálne potvrdenie sa v E1 nepoužijú. Rodiny 2–8 sú vývojové a nie sú zo zapečateného zoznamu ([07](07_DIAGNOSTIKA_A_PLAN.md)).
- Výsledky E0 a E1 sú vývojové a nemôžu slúžiť ako nezávislé potvrdenie.

## 8. Výpočet

- **Odhad:** jedno vyhodnotenie trezoru (`vault.evaluate` + t_stats) trvá podľa N ≈ 2–20 ms, čiže ≈ 720 000 × ≈ 8 ms ≈ 1,6 h jadra. Pri 6 procesoch na Mac mini to je ≈ **20 min**.
- **Pred schválením rozsahu** sa čas zmeria na 2 000 vyhodnoteniach. Ak by presiahol 3 h pri 6 procesoch, zmenší sa počet vzoriek v nulových bunkách pri veľkom N, čo sa uvedie.
- **Kód, ktorý treba napísať:**
  - generátor vzoriek trezoru s 8 rodinami a presnou kalibráciou PF;
  - stage `e1`;
  - testy (kalibrácia PF, determinizmus, zhoda rodiny 1 so svetom potvrdenia).

## 9. Čo sa predkladá na schválenie

1. Hypotézy H1a–H1f a dva ciele.
2. Rodiny výsledkov (8) a mriežka (10 PF × 10 N × 3 dĺžky pre rodinu 1).
3. Veľkosti: 400 pri sile a 2 000 pri nulách. Veľkosť testu pri veľkom m sa odhaduje z rozdelenia t, nie priamo.
4. Kontrola zhody s E0 ako podmienka platnosti.
5. Seedy 3 200 000+ a izolácia.
