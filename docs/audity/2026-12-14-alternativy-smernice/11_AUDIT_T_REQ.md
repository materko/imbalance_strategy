# 11 — Audit pôvodu prahu t_req a prevodu PF (15. 12. 2026)

**Rámec:** diagnostika k bodom 1 a 2 schválenia E1. Žiadny prah sa nemení ani neznižuje. Zdroj čísel: kód
(`tester/register.py`, `tester/smernica/rules.py`, `tester/vault.py`) a snapshot `vaults.json` potvrdenia
(`calibration_work/confirm_alt/inputs/vaults.json`, ten istý v E0 a E1).

## 1. Ako vzniklo k = 167 (trezor B, MNQ)

**Počiatočné k0 = 164** (`register.initial_k`, 5. 12. 2026). Ide o prísny horný odhad podľa §1 a §9.

| zložka | počet |
|---|---|
| kľúče stratégií s behom, ktorého obdobie sa dotklo trezoru B (história aj archív, 6 021 behov) | 79 |
| všetky kľúče registra, lebo referenčné okná 10/2021–9/2026 sa prekrývajú s B | 153 |
| zjednotenie kľúčov (rodiny aj kópie) | **161** |
| štúdie §1, ktoré obdobie B videli (KLZAKY-STUDIA, NASDAQ-STUDIUM, prieskum nocpon) | 3 |
| **k0** | **164** |

**Pozretia (`--peek`) so zónou B po výpočte k0:** 3 záznamy, každý kľúč +1 (`register.k_of`):
- noanet (5. 12.);
- onbiasorb (7. 12.);
- onbiasorb (7. 12., druhý záznam v ten istý deň).

**k = 164 + 3 = 167.** Žiadna hypotéza trezor MNQ B zatiaľ neotvorila.

## 2. Ako sa z k vypočítalo k_eff = 64

`rules.k_eff` (§13 bod 1, výpočet 5. 12. 2026, pravidlá V2-13):
1. **Zhluky.** Zo 161 kľúčov má 151 aspoň 6 mesiacov s obchodom na L (41 mesiacov mesačného PnL). Prechádzajú sa podľa abecedy. Kľúč sa pridá do prvého zhluku, s ktorého zástupcom (prvým kľúčom) má |ρ| mesačného PnL > 0,5. Inak založí nový zhluk. Vzniklo **48 zhlukov** (najväčšie majú 18, 13, 10 a 9 kľúčov).
2. **Kľúče bez radu.** 10 kľúčov bez dostatočného radu je každý vlastným zhlukom.
3. **Štúdie.** 3 štúdie bez kľúča sú vlastné jednotky.
4. **Súčet** 48 + 10 + 3 = 61. Podlaha ⌈k / 50⌉ = 4 sa neuplatní.
5. **Pozretia po výpočte** sa pripočítajú: **61 + 3 = 64** (`register.k_eff_of`).

**Poznámky:**
- Zhlukovanie je hladové a závisí od poradia (abeceda) aj od zvoleného zástupcu zhluku. Ide o heuristiku, nie o odhad počtu nezávislých testov z vlastných čísel korelačnej matice (Nyholt 2004, Li a Ji 2005).
- **Pri skutočnom prvom otvorení bude m = 65, nie 64.** `open_vault` zapíše otvorenie a `vault_t_req` ráta m vrátane otvárajúcej hypotézy, každý jej kľúč +1, aj keď už je v k0. Prah by bol 3,772 namiesto 3,768.
- Kalibrácia (ALT2, potvrdenie, E0, E1) používa m = 64 zo snapshotu. Rozdiel je 0,005 v t, čiže zanedbateľný, ale je v smere menej prísnom než produkcia.

## 3. Čo je jedna hypotéza v korekcii

- **Jedna hypotéza = jeden kľúč stratégie, ktorý obdobie trezoru „videl“**, plus každá štúdia a každé pozretie či otvorenie.
- **Nie je to optimalizačný pokus ani konfigurácia.** Pokusy v rámci kľúča sa do k nerátajú. Výber parametrov rieši cesta krokov 4–6 a register N. N, N_eff a PBO slúžia DSR, PBO a haircutu, a tie sú podľa §13 bod 3 len informácia (`rules.INFO`). O stave nerozhodujú.
- **Každý trh má vlastné k aj vlastný trezor.** Trhy sa nesčítavajú.

## 4. Ako sa zohľadňuje závislosť

**Dva mechanizmy pôsobia proti sebe:**
1. **k_eff** znižuje m zlúčením kľúčov s koreláciou mesačného PnL na L nad 0,5. Predpokladá, že korelácia na L predstavuje závislosť testov na B.
2. **Faktor c(m) = Σ 1/i metódy Benjamini–Yekutieli** (pri m = 64 je 4,744) zvyšuje prah. Je to cena za záruku FDR pri *ľubovoľnej* závislosti.

**Zdôvodnenie dosadenia k_eff do BHY:**
- **Záruka BY (Benjamini a Yekutieli 2001, veta 1.3) platí pre skutočný počet hypotéz m.** Dosadenie efektívneho počtu do BY veta nepokrýva. Metódy efektívneho počtu testov (Cheverud 2001, Nyholt 2004, Li a Ji 2005) sú odvodené pre Šidákovu alebo Bonferroniho korekciu FWER, nie pre BY.
- **Pri prvom otvorení (r* = 1) je to napriek tomu formálne v poriadku, za troch podmienok.** Produkčná hranica p_max = 8,23·10⁻⁵ je *prísnejšia* než Bonferroni nad celým k = 167 (α/k = 1,50·10⁻⁴, t = 3,616). Platí teda P(falošné schválenie testovanej hypotézy pri prvom otvorení) ≤ p_max < α/k, bez ohľadu na zhlukovanie. Podmienky:
  1. jednotlivé p sú platné, teda skutočná hladina t-kritéria ≤ nominálu, čo overuje E1-N (§ 6: samotné mesačné t môže byť nad nominálom);
  2. jedna hypotéza = jeden kľúč s jednou commitnutou konfiguráciou;
  3. Bonferroni nad k nerieši výber na referenčných oknách, ktoré sa s B prekrývajú.
- **Pri ďalších otvoreniach (r* > 1) už táto záruka neplatí.**
  - Produkčná hranica α·r*/(64·4,744) je 3,1× menej prísna než BY nad celým k (α·r*/(167·5,698)).
  - Je však stále prísnejšia než Benjamini–Hochberg nad celým k (α·r*/167). BH platí pri kladnej regresnej závislosti (PRDS), ktorá je pri stratégiach na tom istom trhu prijateľný, ale neoverený predpoklad.
  - Kontrola FDR pri neskorších otvoreniach preto stojí na heuristike k_eff. Overiť ju môže len simulácia celej rodiny (návrh E1R v [10](10_METODIKA_E1.md) § 10).

## 5. Hypotézy bez výsledku otvorenia

V `rules.bhy_t_req` majú p = 1. Rátajú sa do m, ale k poradiu r* neprispejú nikdy. Kým nemajú výsledok, sú konzervatívne a správajú sa ako najhorší prípad.

## 6. Hladina, smer testu a rozdelenie

- **Nominálna hladina:** α = 0,025, **jednostranný** test (H₁: stredná čistá hodnota obchodu > 0). Zodpovedá obojstrannému 0,05 (`rules.ALPHA`).
- **Prevod p na t_req:** **normálne rozdelenie N(0, 1)** (`statistics.NormalDist`), **bez stupňov voľnosti**. Platí pre obchodné t, mesačné t aj HAC t. Iné t hypotéz sa na p prevádzajú tiež normálne.
- **Úpravy prahu:**
  - +0,3 pri šikmosti R < −1 (spolu s ≥ 250 obchodmi);
  - −0,3 za ekonomický dôvod;
  - +0,5 pri výnimke pod 50 obchodov za rok.
- **Dôsledok normálnej aproximácie** pri iid normálnych mesačných súčtoch (Studentovo t, chvost pri danom prahu proti normálnemu):

| prah | n = 24 mesiacov | 36 mesiacov | 60 mesiacov | 150 obchodov | 690 obchodov |
|---|---|---|---|---|---|
| 1,96 (m = 1) | 1,24× | 1,16× | 1,09× | 1,04× | 1,01× |
| 3,359 (Bonferroni, m = 64) | 3,5× | 2,4× | 1,8× | 1,3× | 1,06× |
| **3,768 (BHY, m = 64)** | 6,1× | **3,7×** | 2,3× | 1,4× | 1,09× |

- **Samotné mesačné t by pri 36 mesiacoch mohlo mať skutočnú hladinu približne 3,7× nominálnej.** Výsledné t je však min(obchodné, mesačné), takže spoločná hladina je nanajvýš hladina obchodného t. Skutočnú hladinu každej zložky aj minima pri populačnom PF presne 1,00 meria **presná nulová časť E1** (E1-N).

## 7. Ako sa t_req mení s m a s pribúdajúcimi výsledkami

**Prvé otvorenie (r* = 1):**

| m | BHY (produkcia) | Bonferroni | p_max BHY |
|---|---|---|---|
| 1 | 1,960 | 1,960 | 2,5·10⁻² |
| 5 | 2,849 | 2,576 | 2,2·10⁻³ |
| 10 | 3,137 | 2,807 | 8,5·10⁻⁴ |
| 25 | 3,468 | 3,090 | 2,6·10⁻⁴ |
| 50 | 3,692 | 3,291 | 1,1·10⁻⁴ |
| **64** | **3,768** | 3,359 | 8,2·10⁻⁵ |
| 100 | 3,900 | 3,481 | 4,8·10⁻⁵ |
| 167 | 4,044 | 3,616 | 2,6·10⁻⁵ |
| 250 | 4,153 | 3,719 | 1,6·10⁻⁵ |
| 500 | 4,333 | 3,891 | 7,4·10⁻⁶ |
| 1 000 | 4,504 | 4,056 | 3,3·10⁻⁶ |

**S výsledkami iných otvorení** (m = 64, BHY step-up):

| iné otvorenia s výsledkom | ich t | r* | t_req |
|---|---|---|---|
| 0 | — | 1 | 3,768 |
| 1 | 3,0 | 1 | 3,768 (neprekročí hranicu) |
| 1 | 5,0 | 2 | 3,591 |
| 3 | 5,0 | 4 | 3,406 |
| 5 | 5,0 | 6 | 3,294 |
| 10 | 4,0 alebo 5,0 | 11 | 3,120 |
| 20 | 4,5 | 21 | 2,924 |

**Zhrnutie:**
- **Prah klesá len vtedy, keď iné hypotézy trezor preukázateľne prejdú.** Zlyhané otvorenia ho neznižujú, iba zvyšujú m.
- **Každé otvorenie či pozretie zvýši m o počet svojich kľúčov.** Pri m okolo 64 to pridá ≈ +0,005 t na kľúč.

## 8. Nezapočítava sa niečo viackrát?

| zdroj | čo sa deje | vplyv na t_req MNQ | hodnotenie |
|---|---|---|---|
| **faktor c(m) metódy BY spolu s k_eff** | korekcia na ľubovoľnú závislosť *a zároveň* zníženie m za závislosť | 3,359 → **3,768 (+0,41)** | najväčší zdroj prísnosti; pri r* = 1 prísnejší než Bonferroni nad celým k |
| **k0 ako horný odhad** | všetkých 153 kľúčov registra sa ráta, lebo referenčné okná sa prekrývajú s B, aj keby ich výsledky na B výber neovplyvnili | neznámy; časť z 61 zhlukov | zámerne prísne (§9) |
| **pozretie kľúča, ktorý už je v k0** | noanet a onbiasorb sú v k0 a pozretie ich pridá znova; onbiasorb má 2 záznamy v ten istý deň | m 61 → 64: 3,753 → 3,768 (+0,015) | malý; dvojitý záznam onbiasorb je pravdepodobne duplicita v logu |
| **otvárajúca hypotéza, ktorej kľúč už je v k0** | `k_eff_of` pripočíta kľúč otvorenia aj vtedy, keď ho k0 obsahuje | 64 → 65: +0,005 | malý |
| optimalizačné pokusy (N) | do k sa nerátajú; N slúži len informačným bránam (DSR, PBO) | 0 | bez dvojitého rátania |
| kroky 4–6 a 9 | nemajú korekciu na viacnásobnosť | 0 | bez dvojitého rátania |

**Záver auditu:**
- Úmyselné ani neúmyselné dvojité započítanie s významným vplyvom sa nenašlo. Pozretia a otvorenia kľúčov, ktoré už sú v k0, pridávajú +0,015 až +0,02 t.
- **Prísnosť prahu tvorí z väčšej časti voľba BY (faktor c(m))**, nie počet hypotéz:
  - pri prvom otvorení stojí +0,41 t;
  - pri PF 1,50 to podľa E0 znamená 14 b. b. sily trezoru.
- Je to vedomá voľba smernice (§13 bod 2), nie chyba implementácie.
- Ako sa voľba metódy prejaví na hladine a sile, ukáže E1 (časť 4 metodiky). Kontrolu FDR alebo FWER celej rodiny môže preukázať len samostatný experiment E1R.

## 9. Prevod strednej hodnoty na PF (oprava z kontroly A E0): rozsah dopadu

- **Kde bol prevod:** jedine `e0.pf_net`, ktorý pridal commit `5cb8b33ce`. Chybnú verziu z návrhu zachytila kontrola A **pred behom E0** a opravila sa v tom istom commite. Beh E0 už použil opravený vzorec.
- **Generovanie svetov prevod nepoužíva.** Amplitúda výhody sa kalibruje empiricky: čistý PF optima na nezávislej vzorke 10⁶ obchodov (`world.calibrate`, `_pf_of`), nie vzorcom.
- **Referenčné hodnoty** (PF 1,30 a 1,50 optima generátora) pochádzajú z tejto empirickej kalibrácie (`alt2/calibration.json`).
- **ALT1, ALT2 a confirm_alt** pravdu zapisujú ako strednú hodnotu v R (`truth.cand_net_B` a ďalšie), nie ako PF. Reporty `report_confirm.py` a `07_lievik.py` prevod nepoužívajú (kontrola `grep`).
- **Nezávislé overenie opraveného vzorca** na svetoch potvrdenia:
  - `pf_net` hrubej strednej hodnoty optima dáva 1,4995 a 1,5029 (r150, seedy 1 a 2) proti empirickej kalibrácii 1,4950 a 1,4995 na L a B;
  - pri r130 dáva 1,2939 a 1,2947 proti 1,2932 a 1,2955;
  - pri nule 0,9469 proti 0,9498 a 0,9443.
- **Záver:** chyba ovplyvnila len návrh interpretačného výpočtu E0 a bola opravená pred behom. Svety, referenčné hodnoty ani závery ALT1, ALT2, confirm_alt a E0 nezasiahla.

## 10. Štyri rôzne PF (rozlišujú sa vo všetkých ďalších reportoch)

| veličina | čo to je | r150 (medián, decily) | r130 |
|---|---|---|---|
| **PF optima generátora** | čistý PF najlepšej konfigurácie sveta, empirická kalibrácia | 1,501 (1,499–1,503) | 1,295 (1,294–1,296) |
| **populačný PF vybranej konfigurácie** | skutočný čistý PF kandidáta kroku 4 v trezore (`pf_true_B`) | **1,416** (1,317–1,474) | **1,219** (1,149–1,266) |
| **realizovaný výberový PF** | PF obchodov kandidáta v trezore (vzorka) | 1,404 (1,246–1,550) | 1,211 (1,081–1,345) |
| **populačný PF konfigurácií vybraných v oknách WF** | medián cez 8 okien K8 (`fold_g`, prevod μ = A·g je presný pre stabilnú binárnu rodinu) | 1,351 (1,284–1,409) | 1,181 (1,138–1,215) |
| to isté, najslabšie okno | minimum cez 8 okien | 1,211 (1,126–1,302) | 1,093 (1,037–1,144) |

**Výpočet:** svety po kroku 4 v potvrdení (r150: 623, r130: 542) a dáta E0. Nič sa nepočítalo nanovo.

**Pre interpretáciu:**
- **Referencia „PF 1,50“ je optimum generátora.** Trezor testuje konfiguráciu s populačným PF ≈ 1,42.
- **WF hodnotí ešte slabšie konfigurácie:** medián okna ≈ 1,35, najslabšie okno ≈ 1,21.
- Pri referencii „1,30“ sú to ≈ 1,22, ≈ 1,18 a ≈ 1,09.
