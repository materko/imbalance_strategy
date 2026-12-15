# 10 — Metodika E1: kalibrácia trezoru (finálna verzia, 15. 12. 2026)

**Stav:**
- Schválené používateľom 15. 12. 2026 s požiadavkami 1–8. Táto verzia ich zapracúva.
- Metodika aj kód sa commitnú **pred behom**, po kontrole A → B → C (§ 14).
- E1 je výskumný experiment. Produkčné prahy, trezor, WF, krok 4, stratégie, chránené dáta ani hub sa nemenia.

**Súvisiace dokumenty:**
- [11_AUDIT_T_REQ.md](11_AUDIT_T_REQ.md): audit pôvodu t_req (požiadavka 1), dopad prevodu PF a štyri druhy PF (požiadavka 2).
- [09_E0.md](09_E0.md): vstupy z E0.

## 1. Účel a dva ciele

E1 meria **samotný trezor** (krok 8) na vzorkách obchodov so **známym populačným čistým PF**, bez sveta a bez hľadania. Rozlišujú sa dve otázky, ktoré sa nezamieňajú:

1. **Cieľ 1 — podmienená priechodnosť trezoru:** P(trezor prejde | populačný PF, N, D, rodina výsledkov, m). Toto E1 meria priamo.
2. **Cieľ 2 — sila celého procesu:** P(🟡) = P(kroky 4–9) × P(trezor | …).
   - E1 ju **nemeria**. Uvedie sa len ako aproximácia súčinom s prvým činiteľom z E0 a potvrdenia.
   - Výhrada: nezávislosť WF a trezoru je nepreukázaná (OR 1,33, CI 0,92–1,92).
   - Silu celého procesu meria E3.

**Odhady 840 a 2 700 obchodov** ([07](07_DIAGNOSTIKA_A_PLAN.md), [09](09_E0.md)) patria k cieľu 1. E1 ich overí a určí, pre aký populačný PF platia (§ 8).

**Druhy PF:** všetky výsledky E1 sa vzťahujú na **populačný PF vzorky** (generátor), čiže na „populačný PF vybranej konfigurácie“. Realizovaný výberový PF sa uvádza zvlášť. Optimum generátora ani okná WF E1 nemá. Ich vzťah k populačnému PF je v [11](11_AUDIT_T_REQ.md) § 10.

## 2. Hypotézy (vopred)

Rodina 8 hypotéz:

- **H1a — hlavná strata.** Pri populačnom PF 1,20–1,50 a N 500–1 000 tvorí ≥ 50 % straty priechodnosti trezoru t-kritérium. PF ≥ 1,10, roky v pluse ani počet obchodov ju netvoria.
  - *Rozhodnutie:* bunky sa spoja (pool) pre každú rodinu. H1a platí, ak je marginálna strata t ≥ 50 % celkovej straty vo všetkých 9 rodinách (§ 8 bod 4).
- **H1b — pravidlo minima.** min(obchodné, mesačné t) stojí ≥ 5 b. b. priechodnosti proti samotnému obchodnému t pri PF 1,42 a N 690. Pri autokorelácii a GARCH zároveň znižuje hladinu pri PF = 1,00 (E1-N).
  - *Rozhodnutie (strata):* b15, PF 1,42, N 690. Platí, ak je párový rozdiel ≥ 5 b. b. a dolná hranica Newcombovho CI > 0.
  - *Ochrana:* P(obchodné) − P(min) pri PF 1,00 z E1-N, s presným CI (opisne, pri každej bunke).
- **H1c — rodiny.** Pri rovnakom PF a N sa priechodnosť medzi rodinami výsledkov líši o > 10 b. b. aspoň v jednej bunke s PF ≥ 1,20.
- **H1d — hladina testu.** Pri populačnom PF presne 1,00 je produkčné t-kritérium (BHY, m = 64, min, úprava šikmosti a pravidlo 250 obchodov) pre každú rodinu a N **v tolerancii** okolo nominálnej hladiny p_max = 8,23·10⁻⁵ (E1-N, pravidlo a jeho sila v § 5.3).
- **H1e — potrebné N.** Pre 50, 60, 70, 80 a 90 % priechodnosti ako funkcia PF, rodiny a D, zvlášť pre t-kritérium a celý trezor. Očakáva sa, že pri PF 1,42 a N 840 aj pri PF 1,22 a N 2 700 je t-kritérium ≈ 80 % (b15, D 36).
  - *Rozhodnutie:* „≈ 80 %“ znamená bodový odhad v [75; 85] %. H1e (overenie) platí, ak to splnia obe bunky.
- **H1f — dôvody zamietnutí.** Zamietnutia sa rozdelia na:
  - chýbajúcu výhodu (PF_pop ≤ 1,00);
  - slabú výhodu (1,00 < PF_pop < 1,10);
  - nedostatok dôkazov (PF_pop ≥ 1,10 a t < t_req).
- **H1g — normálna aproximácia.** Samotné mesačné t má pri D 36 a PF 1,00 hladinu nad nominálom (iid odhad ≈ 3,7×, [11](11_AUDIT_T_REQ.md) § 6). Samotné obchodné t má pri autokorelácii a GARCH tiež hladinu nad nominálom. Minimum oboch je v tolerancii okolo nominálu (ako H1d).
  - *Rozhodnutie:* platí, ak dolná hranica simultánneho CI hladiny je nad nominálom pre mesačné t (b15, D 36, všetky 3 N) aj pre obchodné t (mk10, mk30, garch, všetky N) a H1d platí.
- **H1h — korekcie.** Porovnanie metód v modeli prvého otvorenia je opisné (§ 6). Nejde o test kontroly FWER ani FDR.

## 3. Generátor vzoriek trezoru

**Vzorka:**
- **Počet obchodov N je pevný.** Časy otvorenia sú rovnomerne v trezore dĺžky D mesiacov (podmienený Poissonov proces), zoradené, najneskôr hodinu pred koncom. Uzavretie nastáva o hodinu neskôr.
- **Trezor:** pri D = 36 je to MNQ B (2022-10-01 až 2025-09-03, 36 kalendárnych mesiacov). Pri D = 24 a 60 je syntetický, s rovnakým začiatkom.
- **Vyhodnotenie:** každá vzorka ide cez **produkčný `vault.evaluate`** (prah zo snapshotu `vaults.json` potvrdenia: MNQ, k_eff 64, BHY t_req 3,768, úprava šikmosti), ako v E0.
- **Náklad:** 0,0329 R z každého obchodu.

**Rodiny výsledkov (9)** a kalibrácia populačného čistého PF:

| kľúč | rodina | kalibrácia PF |
|---|---|---|
| b15 | binárna +1,5 / −1 R (ako potvrdenie a E0) | analyticky: p = PF(1 + c) / ((RR − c) + PF(1 + c)) |
| b10 | binárna RR 1 : 1 | analyticky |
| b30 | binárna RR 3 : 1 (zriedkavé veľké výhry) | analyticky |
| b033 | binárna RR 1 : 3 (šikmosť ≈ −1,3: pravidlo 250 obchodov a +0,3) | analyticky |
| t3 | Student t(3) orezané na [−3, +6] R, posunuté | numerická integrácia (hmoty na okrajoch), presnosť ≈ 10⁻⁸ |
| ext | binárna RR 1,5 + 1 % obchodov × 10 R | analyticky |
| garch | max(−1, μ + Z − z_off), Z = GARCH(1,1) s t(4), ω 0,02, α 0,08, β 0,90 ako svet potvrdenia. Reťazec beží po všetkých udalostiach a obchody vzorky sú náhodných 30 % jeho krokov (`world.ACCEPT`). Ďalšie riedenie pravidlom jednej pozície sa nemodeluje | 5·10⁸ ťahov v jemných košoch (5 000 reťazcov × 10⁵, 500 krokov zahodených), overenie na nezávislých 5·10⁸. SE kalibrácie zo 50 skupín reťazcov: v pilote ≈ 3·10⁻⁴ v PF a overenie −2,4·10⁻⁴. Zapíše sa do `families.json` a reportu |
| mk10 | binárna RR 1,5, skrytý stav ±d, zotrvanie φ = 0,7, ρ₁ výsledkov 0,1 (n_eff / n ≈ 0,60, ako `nacorr` v E0 len v n_eff, nie v štruktúre: `nacorr` má ρ₁ ≈ 0,05 s dlhou pamäťou) | analyticky (stredná p = p̄ v stacionárnom stave) |
| mk30 | to isté pri ρ₁ 0,3 (n_eff / n ≈ 0,33) | analyticky |

**Pozorovanie z pilotu na pilotných seedoch** (900 000+, mimo E1):
- Pri GARCH a orezaní straty na −1 R závisí podmienená stredná hodnota od σ_t. Výsledky sú preto kladne autokorelované aj bez skrytého stavu.
- Pri reťazci bez riedenia (prvá verzia) malo samotné obchodné t pri PF 1,00 a prahu 1,96 hladinu 7–11 %.
- Po riedení na 30 % (ako svet) to je 3,0 / 4,4 / 5,7 % pri N 150 / 690 / 3 000. Mesačné t a minimum sú 1,2–2,4 %.
- Riedenie zaviedla kontrola A (V4). Ide o vlastnosť rodiny GARCH sveta potvrdenia a vyhodnotí sa v H1g.

## 4. Mriežka

| faktor | úrovne |
|---|---|
| populačný čistý PF | 0,90 · 1,00 · 1,05 · 1,10 · 1,15 · 1,20 · **1,22** · 1,30 · **1,42** · 1,50 (10). 1,22 a 1,42 sú populačné PF kandidátov z E0 (11 § 10) |
| N obchodov | 150 · 300 · 500 · 690 · **840** · 1 000 · 1 500 · 2 000 · **2 700** · 3 000 (10) |
| D (mesiace) | 36 pre všetky rodiny; pre b15 navyše 24 a 60 (oddelí N od dĺžky trezoru) |
| rodina | 9 (§ 3) |
| m a metóda | post hoc z toho istého t (§ 6) |

**Zapisuje sa každá vzorka:** prechod trezorom, výsledné t, obchodné, HAC a mesačné t, šikmosť, realizovaný PF, podiel rokov v pluse, n_eff, ρ₁, t_req (s úpravou šikmosti), N a podiel prázdnych mesiacov.

## 5. Veľkosť vzorky (požiadavka 3)

### 5.1 Simulácie a vyhodnotenia

| časť | bunky | nezávislých vzoriek na bunku | **nezávislých simulácií spolu** |
|---|---|---|---|
| hlavná mriežka, PF ≥ 1,05 | 9 × 8 × 10 = 720 (D 36) | 1 000 | 720 000 |
| hlavná mriežka, PF 0,90 a 1,00 | 9 × 2 × 10 = 180 (D 36) | 2 000 | 360 000 |
| D 24 a 60 (b15) | 2 × 100 | 1 000 / 2 000 | 240 000 |
| **hlavná mriežka spolu** | 1 100 | | **1 320 000** |
| presná nulová časť E1-N (PF = 1,00) | 9 rodín × N {150, 690, 3 000} (D 36) + b15 N 690 pri D 24 a 60 = 29 | **2 000 000** | 58 000 000 |
| kontrola zhody s E0 | 1 165 kandidátov E0 (r150: 623, r130: 542) | 5 na kandidáta | 5 825 (nezávislou jednotkou je kandidát) |

**Vyhodnotenia:**
- Každá vzorka hlavnej mriežky sa vyhodnotí raz produkčným `vault.evaluate`.
- Post hoc sa vyhodnotí pri 21 odlišných prahoch: bez korekcie (= Bonferroni = BY pri m = 1), Bonferroni × 10 m a BY × 10 m. Každý prah pre 4 kritériá: obchodné t, mesačné t, minimum a celý trezor. To je ≈ 84 vyhodnotení na vzorku, ≈ 1,1·10⁸ spolu.
- Vzorky E1-N sa vyhodnotia:
  - pri 601 prahoch mriežky (0,00 … 6,00) pre 4 štatistiky;
  - **pri 24 presných prahoch:** produkčný 3,7678 zo snapshotu, bez korekcie, Bonferroni × 11 m a BY × 11 m. Pri každom pre obchodné t, mesačné t, minimum, minimum s úpravou šikmosti a produkčné pravidlo (aj 250 obchodov pri šikmosti < −1).
- **Opakované vyhodnotenia tej istej vzorky pri inom m alebo metóde nie sú nezávislé simulácie.** Odhady pre rôzne m sú na tých istých vzorkách párové a navzájom korelované.

**Seedy:**
- Každá úloha má vlastný prúd `numpy.random.SeedSequence([3 200 000, časť, dĺžka, rodina, PF·100, N, D, kúsok])`.
  - Slovo dĺžky bráni kolízii predpôn: SeedSequence ignoruje koncové nuly.
  - Kalibrácia GARCH má prúdy `[3 200 000, 9, 0]` a `[3 200 000, 10, 0]`, ktoré sa s úlohami nezhodujú (časť 9 a 10).
- Úloh je 7 605: hlavná 5 280 × 250 vzoriek, E1-N 1 160 × 50 000 a zhoda 1 165 × 5. Pridávajú sa 2 prúdy kalibrácie GARCH.
- **Nezávislých prúdov je 7 607.** Vzorky v jednom prúde sú nezávislé ťahy.

### 5.2 Presnosť (Monte Carlo SE a polovičná šírka 95 % CI)

| metrika | n | MCSE (najhorší prípad p = 0,5) | polovičná šírka 95 % CI |
|---|---|---|---|
| priechodnosť v bunke so silou | 1 000 | 1,6 b. b. | ≤ 3,2 b. b. (Clopper–Pearson; 3,15 pri p = 0,5) |
| hladina celého trezoru pri PF 1,00 a m = 1 (nominál 2,5 %) | 2 000 | 0,35 b. b. | ±0,7 b. b. |
| párový rozdiel kritérií v bunke (Newcombe) | 1 000 | podľa nesúhlasných párov | ≤ 3,1 b. b. |
| potrebné N pre q % | 10 buniek × 1 000 | parametrický bootstrap (1 000 opakovaní) | uvedie sa pri každom odhade |
| hladina t-kritéria pri PF 1,00 (E1-N) | 2·10⁶ | √(α/n) | relatívne ±1,96/√(α·n) |

### 5.3 Postačuje počet pri PF = 1,00? (požiadavka 3, osobitne)

**Pravidlo merateľnosti (vopred):**
- Hladina metódy pri danom m je **merateľná**, ak pri nominálnej hladine α_m vychádza očakávaný počet prekročení α_m · n ≥ 16 (relatívna polovičná šírka CI ≤ 50 %).
- Inak je výsledok **orientačný**: uvedie sa len horná hranica CI.

| metóda a m | α_m | hlavná mriežka (n = 2 000) | E1-N (n = 2·10⁶) |
|---|---|---|---|
| bez korekcie (m = 1) | 2,5·10⁻² | merateľná (50) | merateľná |
| Bonferroni m = 64 | 3,9·10⁻⁴ | orientačná (0,8) | merateľná (781) |
| **BHY m = 64 (produkcia)** | **8,2·10⁻⁵** | orientačná | **merateľná (165; ±15 % jednotlivý, ±24 % simultánny CI)** |
| BHY m = 250 | 1,6·10⁻⁵ | orientačná | merateľná (33) |
| BHY m = 500 | 7,4·10⁻⁶ | orientačná | **orientačná** (15) |
| BHY m = 1 000 | 3,3·10⁻⁶ | orientačná | orientačná (7) |
| Bonferroni m = 1 000 | 2,5·10⁻⁵ | orientačná | merateľná (50) |

**Záver k veľkosti nulovej časti:**
- Hlavná mriežka stačí na hladinu len pri m = 1.
- **Pre produkčný prah je preto zaregistrovaná samostatná presná nulová časť E1-N.** Je súčasťou E1, lebo stojí ≈ 22 min pri 6 procesoch.
- E1-N meria len t-kritérium. Ostatné podmienky trezoru hladinu len znižujú, takže hladina t-kritéria je horná hranica hladiny celého trezoru.
- BHY pri m ≥ 500 ostane orientačná. Presnejšie meranie by potrebovalo ≥ 10⁷ vzoriek na bunku a navrhne sa len na požiadanie.

**Primárne bunky H1d:**
- 28 buniek E1-N pri **presnom** produkčnom prahu 3,7678 a s produkčným pravidlom (min, +0,3 a 250 obchodov pri šikmosti < −1).
- Bunka b033 / N 150 je nedostatočná vzorka (produkcia dá vždy ⏳) a do H1d nevstupuje.

**Rozhodnutie je trojstavové**, so simultánnym CI (Clopper–Pearson, 1 − 0,05/28) a pri každej bunke s pomerom hladina / nominál a jeho CI:
- **v tolerancii:** bodový pomer ≤ 1,25 **a** horná hranica ≤ 1,5 × nominál;
- **prekročená:** dolná hranica > nominál;
- **nerozhodnuté:** inak.

**H1d platí**, ak je všetkých 28 buniek v tolerancii.

**Sila pravidla pri n = 2·10⁶** (očakávaný počet 165 pri nominále):

| skutočná hladina / nominál | P(v tolerancii) | P(prekročená) |
|---|---|---|
| 1,0 | 99,5 % | 0,1 % |
| 1,1 | 90 % | 3 % |
| 1,25 | 31 % | 48 % |
| 1,4 | 1,6 % | 94,5 % |
| 1,5 | 0,1 % | 99,6 % |

(Poissonov výpočet: v tolerancii ⇔ k ≤ 198, prekročená ⇔ k ≥ 207.)

Prvá verzia (horná hranica ≤ 1,25×) by pri skutočnej hladine presne na nominále dala „v tolerancii“ len s 41 % (kontrola B, V-B1).

**Bunky GARCH** sú navyše zaťažené chybou kalibrácie PF (SE ≈ 3·10⁻⁴). Na 1 SE posúva hladinu približne o ±1 % (N 150) až ±6 % (N 3 000). Do CI sa nezapočíta, uvedie sa pri výsledku.
- SE PF je aproximácia: SE priemeru max(−1, Z) zo skupín reťazcov × dPF/dμ.
- Zlom funkcie je pri Z = z_off − 1 − μ, nie pri −1, ale overenie na nezávislej vzorke (−2,4·10⁻⁴ pri SE ≈ 2,9·10⁻⁴) je s ňou v súlade.

## 6. Porovnanie korekcií (požiadavka 4)

**Metódy z tých istých t:** bez korekcie, Bonferroni, Holm, Benjamini–Hochberg, Benjamini–Yekutieli a produkčná implementácia (BHY nad k_eff s úpravou šikmosti).

**m:** 1, 5, 10, 25, 50, 64, 100, 167, 250, 500, 1 000.

**Model prvého otvorenia**, ktorý E1 vie vyhodnotiť: jedna testovaná hypotéza a m − 1 ostatných bez výsledku (p = 1, ako `rules.bhy_t_req`). V tomto modeli platí:

| metóda | prah pri prvom otvorení |
|---|---|
| bez korekcie | Φ⁻¹(1 − α) = 1,96 |
| Bonferroni | Φ⁻¹(1 − α/m) |
| Holm | prvý krok = Bonferroni (zhodné) |
| Benjamini–Hochberg | r* = 1 → α/m = Bonferroni (zhodné) |
| Benjamini–Yekutieli | α/(m·c(m)) |
| produkcia | BY nad k_eff + 0,3 pri šikmosti < −1 |

**Holm a BH sú v tomto modeli totožné s Bonferronim.** Rozdiel medzi nimi vzniká až pri viacerých hypotézach s výsledkom (poradie p-hodnôt). E1 preto porovná len tri odlišné prahy: bez korekcie, Bonferroni (= Holm = BH) a BY (= produkcia pri danom m). Uvedie to výslovne.

**Pre každú metódu a m sa zapíše:**
- **pravdepodobnosť falošného schválenia jednej stratégie:** hladina pri PF 1,00 z E1-N a hlavnej mriežky;
- **priechodnosť:** pri PF 1,05–1,50.

**Čo E1 neukáže:**
- **Kontrolu FWER ani FDR celej rodiny E1 neukáže.** Na to treba spoločné rozdelenie p-hodnôt celej rodiny: korelované hypotézy, podiel pravdivých núl, poradie otvorení a step-up pri pribúdajúcich výsledkoch.
- Porovnanie prahov v E1 sa ako dôkaz kontroly FWER alebo FDR **neinterpretuje**. Takýto experiment je navrhnutý samostatne ako E1R (§ 10) a nespúšťa sa.

## 7. Obchodné a mesačné t (požiadavka 5)

**Pre každú bunku sa uvedie zvlášť:**
- priechodnosť obchodného t, mesačného t, minima (produkcia) a HAC t (len informácia);
- **strata sily kombináciou:** P(obchodné prejde) − P(min prejde) pri PF > 1. Párovo, s Newcombovým CI.
- **dodatočná ochrana kombináciou:** P(obchodné prejde) − P(min prejde) pri PF = 1,00. Z E1-N pri každom prahu, s CI.

**Správanie pri autokorelácii, GARCH, šikmosti a extrémoch:** porovnanie rodín mk10, mk30, garch, b033, ext a t3 s b15 v tých istých bunkách.

**N a kalendárne mesiace:**
- D 24, 36 a 60 pri tom istom N oddelí počet obchodov od počtu mesiacov.
- D 36 (MNQ B) má posledný mesiac len 3 dni (expozícia ≈ 35,1 mesiaca). D 24 a 60 sú celé mesiace.
- V reporte je pri každej bunke N aj D (mesiace) a podiel prázdnych mesiacov zo záznamu každej vzorky.

**Nedostatočná vzorka:**
- Bunky, kde vzorky nespĺňajú minimum obchodov (N < 150, alebo < 250 pri šikmosti < −1, čo sa týka b033 pri N 150), sa označia **„nedostatočná vzorka“**. Ich priechodnosť sa neinterpretuje ako sila.
- Bunky s podielom prázdnych mesiacov > 10 % sa označia.
- Menej ako 24 mesiacov (HAC namiesto mesačného t) v mriežke nie je, lebo trezor má podľa smernice ≥ 2 roky.

## 8. Výstupy (požiadavka 6)

1. **Mapy priechodnosti** PF × N pre každú rodinu (a D pri b15), zvlášť:
   - pre samotné t-kritérium;
   - pre celý trezor so všetkými produkčnými podmienkami (počet obchodov, t, PF ≥ 1,10, roky v pluse ≥ 60 %).

   V tabuľke je bod. Presné počty a 95 % CI (Clopper–Pearson) každej bunky sú v strojovej prílohe `12_E1_cells.json`. Šírka je najviac ±3,2 b. b. (n = 1 000) alebo ±2,2 b. b. (n = 2 000).
2. **Potrebné N pre 50, 60, 70, 80 a 90 % priechodnosti** pre každú rodinu, PF a D, zvlášť pre t-kritérium a celý trezor:
   - **bodový odhad:** probitová regresia P = Φ(a + b·√N) metódou ML na 10 bunkách N (t rastie s √N, E0). N_q = ((Φ⁻¹(q) − a)/b)²;
   - **neistota:** 95 % percentilový interval z parametrického bootstrapu: 1 000 opakovaní binomických počtov z prispôsobeného probitu. Replikácia s b ≤ 0 dáva N = ∞ a nezahadzuje sa;
   - **do fitu nevstupujú** bunky „nedostatočná vzorka“ (§ 7);
   - **celý trezor pri PF ≤ 1,10 je nedefinovaný:** podmienka PF vzorky ≥ 1,10 pri veľkom N smeruje k ≤ 50 %, takže model Φ(a + b√N) neplatí;
   - **konzervatívna hodnota:** najmenšie N mriežky, pri ktorom dolná hranica CI ≥ q;
   - **mimo mriežky:** ak q nedosiahne ani N 3 000, uvedie sa „> 3 000“ a extrapolácia sa len označí;
   - **zlé prispôsobenie probitu** (deviance p < 0,01): uvedie sa len konzervatívna hodnota.
3. **Overenie 840 a 2 700:**
   - priechodnosť t-kritéria a celého trezoru v bunkách (b15, D 36, PF 1,42, N 840) a (PF 1,22, N 2 700);
   - **inverzne:** populačný PF, pri ktorom N 840 a N 2 700 dáva 80 % (interpolácia v PF na mriežke). To je PF, pre ktorý odhady platia.
4. **Rozklad straty podľa kritérií (H1a):**
   - v bunkách PF 1,20–1,50 a N 500–1 000 (D 36);
   - celková strata = 1 − P(celý trezor);
   - marginálna strata kritéria X = P(prejde bez X) − P(prejde so všetkými), na tých istých vzorkách;
   - X ∈ {t, PF ≥ 1,10, roky ≥ 60 %, počet obchodov};
   - H1a platí, ak marginálna strata t ≥ 50 % celkovej straty pre každú rodinu.
   - **Dôvody zamietnutí (H1f).**
   - **H1c:** rodiny 2–9 proti b15 v bunkách PF ≥ 1,20 (celý trezor, D 36), Newcombov CI rozdielu simultánne (Bonferroni cez všetky porovnania). H1c platí, ak CI aspoň jedného porovnania leží celý mimo ±10 b. b.
5. **Hladina a sila podľa metódy a m** (§ 6), s označením merateľnosti (§ 5.3).

**Priechodnosť trezoru sa nikde nezamieňa so silou celého procesu.** Cieľ 2 sa uvádza len ako aproximácia (§ 1).

## 9. Kontrola zhody s E0 (podmienka platnosti)

**Postup:**
- Pre každého kandidáta E0 po kroku 4 (r150: 623, r130: 542) sa generuje 5 vzoriek b15 s **jeho** populačným PF (`pf_true_B`) a **jeho** počtom obchodov v trezore, pri D 36.
- Takto sa reprodukuje heterogénne rozdelenie výhod kandidátov, nie jeden PF.

**Porovnanie:**
- priechodnosť t-kritéria a celého trezoru s E0 (r150 a r130 zvlášť);
- párovo po kandidátoch: rozdiel = priemer 5 vzoriek E1 − výsledok E0;
- normálny CI priemeru párových rozdielov, simultánny 1 − 0,05/4.
- V E0 je prechod trezorom totožný s t-kritériom (ostatné podmienky nerozhodli), takže efektívne ide o 2 porovnania.

**Pravidlo (vopred):**
- E1 je **neplatný**, ak |rozdiel| > 5 b. b. v niektorom porovnaní.
- Vtedy sa výsledky neinterpretujú a generátor sa opraví (nová metodika).

**Citlivosť pravidla.** SE párového rozdielu je ≈ 1,9 b. b. (r150) a ≈ 1,1 b. b. (r130). Rozptyl tvorí strana E0, takže viac opakovaní E1 nepomôže.
- Skutočný posun 3 b. b. pri r150 prejde s ≈ 85 %.
- Posun 5 b. b. prejde s ≈ 50 %.
- **Systematický rozdiel do ≈ 5 b. b. pravidlo spoľahlivo nezachytí.** Uvedie sa ako obmedzenie.

**Doplnkovo (opis, nerozhoduje):** TOST, teda či simultánny CI leží celý v ±6 b. b.

Predchádzajúca formulácia „CI celý mimo ±3 b. b.“ by nikdy nerozhodla (kontrola B, V-B2).
- Bunka b15 / PF 1,42 / N 690 sa uvedie len informatívne (homogénna výhoda).

## 10. Návrh samostatného experimentu E1R (nespúšťa sa)

**Účel:** kalibrácia korekcie viacnásobného testovania celej rodiny hypotéz trezoru (požiadavky 4 a 7).

**Model:**
- **Rodina:** m hypotéz s blokovou koreláciou t-štatistík podľa zhlukov k_eff MNQ (ρ v zhluku 0,5–0,9, medzi zhlukmi 0–0,2).
- **Pravdivé nuly:** podiel π₀ ∈ {1, 0,95, 0,8}.
- **Výhody:** nenulové výhody z rozdelenia populačných PF kandidátov (E0).
- **Poradie otvorení:** postupné otvárania v náhodnom poradí so step-up BHY pri pribúdajúcich výsledkoch, ako `bhy_t_req` s `others_t`.

**Metódy:** bez korekcie, Bonferroni, Holm, BH, BY nad k a produkcia (BY nad k_eff), plus citlivosť na chybné zhlukovanie.

**Metriky:** FWER, FDR, pravdepodobnosť falošného schválenia jednej stratégie a sila (podiel schválených skutočných výhod).

**Odhad:** 10⁴ rodín × 6 metód × 3 π₀ × 3 korelácie, rádovo minúty. Metodika sa predloží na schválenie samostatne, po E1.

## 11. Izolácia, seedy a ochrana výskumu

**Seedy:** koreň entropie 3 200 000 (podrozsah E1 vývojovej fázy 3 200 000 – 3 399 999). Zapečatené seedy 10 000 000+ a nové generátory pre finálne potvrdenie sa nepoužijú. Rodiny 2–9 sú vývojové, nie zo zapečateného zoznamu ([07](07_DIAGNOSTIKA_A_PLAN.md)).

**Izolovaná stage `e1`** (`tester/calibration/e1.py`, `cli.py`):
- tester/calibration, táto metodika, [11](11_AUDIT_T_REQ.md) a skript reportu `12_e1_report.py` sú commitnuté a čisté (`FROZEN`);
- beh zo samostatného worktree s `TRADEBOT_CALIBRATION_WORK=/Users/martin/IBS/tester/calibration_work`;
- bez `--limit`, jedno zopakovanie pri chybe;
- odtlačok kódu a vstupov sa kontroluje v každom riadku a pred každým kolom;
- koncový záznam sa zapíše aj pri prerušení.

**Vstupy so sha256:**
- `vaults.json`: kópia snapshotu potvrdenia, overená proti jeho meta;
- `e0_runs.jsonl`: kópia `e0/runs.jsonl`, overená počtom riadkov, izoláciou a odtlačkom proti meta E0;
- `families.json`: kalibrácia rodín, vypočíta sa raz pri prvom behu.

Výsledky E1 sú vývojové a nemôžu slúžiť ako nezávislé potvrdenie. História pokusov ostáva v [EXPERIMENTY.md](EXPERIMENTY.md).

## 12. Výpočet

**Zmerané na pilotných seedoch:**
- produkčné vyhodnotenie trvá ≈ 0,6–0,9 ms pri N 150, 2,7–4,4 ms pri N 690 a 11–13 ms pri N 3 000. Priemer cez mriežku je ≈ 5 ms;
- E1-N trvá na 2·10⁶ vzoriek ≈ 15–40 s (N 150), 75–260 s (N 690) a 550–1 200 s (N 3 000, GARCH najdlhšie). E1-N spolu ≈ 2,2 h jadra (≈ 22 min pri 6 procesoch);
- kalibrácia GARCH (2 × 5·10⁸) trvá ≈ 0,5 min.

**Odhad celkom:** ≈ 4 h jadra, čiže **≈ 40–45 min pri 6 procesoch** na Mac mini. Pamäť je ≈ 0,5–0,75 GB na proces. Pred štartom sa overí zaťaženie stroja.

**Report:** `12_e1_report.py` je súčasťou zmrazených súborov (`FROZEN`) a commitne sa pred behom. Pravidlá vyhodnotenia sa po pohľade na dáta nemenia.

## 13. Nadväznosť

- **E2:** postupná degradácia výhody a dodatočný ochranný prínos WF (11 PF × 5 režimov, párovo). Metodika sa pripraví po E1.
- **E3:** sila celého procesu pri rôznych počtoch obchodov.
- **E4:** strata výhody výberom parametrov (len budúca úloha).
- **E1R** (§ 10): po E1 sa rozhodne, či je potrebný.
- Ďalší experiment sa bez schválenia nespúšťa.

## 14. Záznam kontrol A → B → C

**C (15. 12. 2026), pripravenosť:** PRIPRAVENÉ. Overené:
- počty úloh a vzoriek;
- presné prahy (produkčný 3,767810724);
- zhoda polí;
- rovnaké definície všetkých rozhodnutí v metodike aj v reporte;
- `TRADEBOT_CALIBRATION_WORK` a git vo worktree;
- vstupy prejdú `_input_snapshot` (skúška na kópii);
- 35 testov a ruff;
- produkcia sa nemení, seedy 3 200 000.

Sedem drobných textových nezrovnalostí opravených pred commitom:
- docstring 2·10⁶;
- 22 min;
- súbor 12 v § 11;
- formulácia H1g;
- súhrn H1e;
- b033 / N 150 mimo H1c;
- PF 1,05 v tabuľke potrebného N.

**A (15. 12. 2026), námietky:** 1 bloker, 6 vážnych a 11 drobných nálezov. Všetky sú zapracované:
- **B1:** report nebol zmrazený a líšil sa od metodiky. Pridaný do `FROZEN` a zosúladený: bootstrap 1 000 parametrický, b ≤ 0 = ∞, CI buniek v prílohe, platnosť podľa § 9.
- **V1:** pravidlo platnosti zmenené na ekvivalenčné so simultánnym CI.
- **V2:** H1d je trojstavové s toleranciou 1,25×.
- **V3:** prázdne mesiace sa zapisujú pri každej vzorke.
- **V4:** GARCH je riedený na 30 % ako svet.
- **V5:** kalibrácia GARCH má 5·10⁸ ťahov a SE v `families.json`.
- **V6:** probit bez buniek s nedostatočnou vzorkou, celý trezor pri PF ≤ 1,10 nedefinovaný.
- **Drobné:**
  - presné prahy v E1-N;
  - CP cez beta.ppf;
  - slovo dĺžky v SeedSequence;
  - presnejšia formulácia auditu § 4;
  - produkčné pravidlo 250 obchodov v E1-N;
  - kontrola, že E0 počítal s tým istým snapshotom `vaults.json`;
  - testy so snapshotom potvrdenia, tolerancia 10⁻⁴, testy GARCH a presných prahov;
  - assert prahu v reporte;
  - spresnenia v § 3, 5 a 7;
  - definícia H1a a H1c.

**B (15. 12. 2026):** bez blokera. Opravy A overené ako správne a úplné. Jadro výpočtu (snapshot, prah 3,767811 vo workeri, prepočet stavu 22 000 / 22 000, presné prahy) overené dymovým behom na pilotných seedoch. Nálezy:
- **V-B1:** H1d s hornou hranicou ≤ 1,25× by pri hladine na nominále zlyhalo v 59 %. Pravidlo je teraz bod ≤ 1,25 a horná hranica ≤ 1,5, so silou uvedenou vopred (§ 5.3).
- **V-B2:** pravidlo platnosti fakticky znamenalo |d| ≤ 5 b. b. Prepísané úprimne a s citlivosťou, TOST len opisne.
- **V-B3:** `report --stage e1` odmietne a odkáže na skript. Chybové riadky e1 nesú `job_kind` a `scenario`.
- **V-B4:** report číta `TRADEBOT_CALIBRATION_WORK`.
- **Drobné:**
  - strojové rozhodnutia H1a, H1b, H1e a H1g v reporte;
  - ochrana minima z E1-N s CI;
  - hladina celého trezoru z hlavnej mriežky v tabuľke metód;
  - bootstrap raz na riadok pre všetky q;
  - report sa nevyrobí, ak chýba celá bunka;
  - časy E1-N spresnené;
  - `families.json` s odtlačkom kódu a atómovým zápisom;
  - poznámka k SE GARCH;
  - b033 / N 150 mimo H1d (28 buniek);
  - 21 odlišných prahov;
  - ±24 % simultánne;
  - testy (tolerancia, e1mix, načítanie rodín z prostredia);
  - kontrola generátora v reporte (ρ₁, n_eff / n, realizovaný PF).
