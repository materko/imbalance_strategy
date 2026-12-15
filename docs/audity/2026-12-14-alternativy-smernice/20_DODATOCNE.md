# 20 — Dodatočné analýzy E2 a diagnostiky L (mimo preregistrácie, 15. 12. 2026)

> **Dodatočné analýzy mimo pôvodnej preregistrácie** ([16_METODIKA_E2.md](16_METODIKA_E2.md)). Zadané používateľom
> 15. 12. 2026 počas behu E2. Beh E2 sa kvôli nim nezmenil ani neprerušil. Preregistrovaný výsledok je
> v [17_E2_report.md](17_E2_report.md) a [18_E2.md](18_E2.md) a ostáva rozhodujúci. Tento dokument ho nenahrádza.

**Súbory:**
- skript [20_dodatocne.py](20_dodatocne.py);
- citlivosť [20_E2_bez_dymu_report.md](20_E2_bez_dymu_report.md) a [20_E2_bez_dymu_cells.json](20_E2_bez_dymu_cells.json);
- zoznam dotknutých svetov [20_dymove_seedy.json](20_dymove_seedy.json);
- diagnostika L podľa TF [20_L_TF_report.md](20_L_TF_report.md) a [20_l_tf.json](20_l_tf.json).

## 1. Prekrytie seedov dymových behov s plánom E2

### Čo sa stalo

Pred uzamknutím metodiky (commit `0875c5632`) sa na seedoch **samotného plánu E2** spustili tri dymové behy (C-V2 v
[16](16_METODIKA_E2.md) § 11, riadok 8 v [EXPERIMENTY.md](EXPERIMENTY.md)). Zoznam svetov je zrekonštruovaný zo
súborov dymových behov a porovnaný s plánom podľa (seed, režim, úroveň, tvar, nástup, AC).

| beh | kto, kedy | svety plánu | čo bolo známe | čo z neho vyplynulo |
|---|---|---|---|---|
| `koord_dym` (`t5.py`) | koordinátor, 15. 12. 12:17 | 48 (35 s parametrami zhodnými s plánom, 13 AC so staršími parametrami AC) | výsledky všetkých krokov a variantov | technické opravy reportu (pády, dvojité počítanie); žiadne pravidlo v prospech variantu |
| `B_dym` (`e2b/smoke.py`) | kontrola B, 15. 12. ≈ 13:45 | 50 (9 režimov pri T 1,00 po 2, výber T 1,50 / 1,20 / 0,80, 7 scenárov AC po 2) | výsledky krokov; report na nich (všetky sekcie) | V-B3: degenerovaný Newcombov interval pri 0 nesúhlasných pároch → presný CP `nested()`; pravidlo agregátu |
| `B_regime_null` (`regime_null.py`) | kontrola B | **200 (seedy 3 473 000 – 3 473 199 = polovica bunky `regime_trans` T 1,00)** | **len populačná pravda optima** (PF_B, PF po B), nie výsledky krokov | V-B1: odhad ≈ 220–300 nulových svetov → `regime_trans` vopred **orientačný**; citlivosť T 1,00 + 0,95; očakávaný počet nulových svetov v ostatných režimoch |

**Rozsah:**
- **289 rôznych svetov z 28 190 = 1,03 % experimentu.**
- Z toho **201 v bunke `regime_trans` T 1,00**: 50 % bunky, 83 % jej nulových svetov, ktoré sa skúmali.
- **Ostatných 88** je rozptýlených po 1–8 na bunku v 31 bunkách, vrátane všetkých 7 scenárov AC (2–4 na scenár).

**Dotknuté hypotézy:**
- **H2a a H2b** v hraničných bunkách. Prakticky len `regime_trans`; inde 1–8 z 400 svetov.
- **E2-AC (H2-AC)** po 2–4 svetoch na scenár.
- **H2c–H2g** okrajovo.

**Parametre AC:** 13 svetov AC z `koord_dym` bežalo so staršími parametrami (`ac_cluster` 0,25/0,01, `ac_vol` γ 1).
- Parametre sa zmenili o 7 minút neskôr (12:26). Zdôvodnenie je ukotvené v diagnostike L ([16](16_METODIKA_E2.md)
  § 7, [15](15_L_DIAGNOSTIKA.md) § 3).
- Výsledky týchto 8 úloh AC však boli v tej chvíli viditeľné. Nedá sa vylúčiť, že zmenu ovplyvnili. Smer zmeny je
  zmiernenie dvoch najsilnejších scenárov smerom k reálnym hodnotám L, nie úprava v prospech niektorého variantu.

**Úpravy, ktoré z dymových behov vyplynuli, išli konzervatívnym smerom alebo boli technické:**
- `regime_trans` označený ako orientačný;
- presnejší interval;
- prísnejšie pravidlo agregátu (C-B1).

Nijaké pravidlo sa nezmiernilo a nijaký prah sa neposunul.

### Citlivostná analýza: zamrznutý report bez všetkých 289 dotknutých svetov

Kód reportu 17 je nezmenený. Z plánu aj z riadkov sa vynechali dotknuté seedy (`20_dodatocne.py citlivost`). Plán
má potom 27 901 úloh a beh je úplný a izolovaný.

| hypotéza / bunka | preregistrované (všetky svety) | bez dotknutých svetov | záver sa mení? |
|---|---|---|---|
| platnosť (T 1,50, K8 · diag) | 48,8 % (46,3–51,3), d −0,3 b. b. | 48,9 % (46,4–51,4), d −0,3 b. b. | nie, platné |
| H2a `sudden_wf` / `sudden_trans` / `gap` / `cost` | 0/399–400, horná ≤ 0,92 % → splnené | 0/395–398, horná 0,92–0,93 % → splnené | nie |
| H2a `sudden_inside` (PF_end) | prod 1,75 % (0,71–3,57), K8 2,25 % (1,03–4,23) | prod 1,76 % (0,71–3,60), K8 2,27 % (1,04–4,26) | nie |
| H2a `linear_trans` (PF_end) | prod 0,75 % (0,15–2,18), K8 2,25 % (1,03–4,23) | prod 0,76 % (0,16–2,21), K8 2,28 % (1,05–4,29) | nie |
| H2a `linear_inside` (PF_end) | prod 5,50 % (3,48–8,21), K8 17,0 % | prod 5,61 % (3,55–8,37), K8 17,1 % | nie |
| **H2a `regime_trans`** | **0/242, horná 1,51 % → orientačné** | **0/124, horná 2,93 % → orientačné** | **verdikt nie; interval sa takmer zdvojnásobí** |
| `regime_trans` citlivosť T 1,00 + 0,95 | 0/596, horná 0,62 % (orientačne) | 0/478, horná 0,77 % (orientačne) | nie |
| H2b agregát (bez gap) | D prod 2,70 (2,15–3,34), K8 0,85 (0,56–1,25), heterogénne | D prod 2,80 (2,23–3,47), K8 0,90 (0,59–1,31), heterogénne | nie |
| H2b bez neskorej straty | 0/1 441, horná 0,26 %, rovnocennosť daná stropom | 0/1 313, horná 0,28 %, rovnocennosť daná stropom | nie |
| H2b `linear_inside` | D prod 17,5 (13,9–21,6), K8 6,0 (3,9–8,8) | D prod 17,6 (14,0–21,7), K8 6,1 (4,0–9,0) | nie |
| E2-AC FP celej cesty | 0/1 019 (horná 0,36 %) | 0/1 000 (horná 0,37 %) | nie |
| E2-AC primárna rodina (↑ Bonferroni) | 1,645: `ac_mid`, `ac_strong`, `ac_cluster`, `ac_vol`, `ac_lin`; 1,96: `ac_mid`, `ac_lin` | rovnaké | nie |
| H2d, H2e, H2f, H2g | — | odchýlky ≤ 0,2 b. b. | nie |

**Záver citlivosti:**
- Mimo `regime_trans` je prekrytie metodicky nevýznamné: 1–8 svetov z 400, žiadny verdikt ani interval sa
  podstatne nezmení.
- Pri **`regime_trans` T 1,00 je prekrytie metodicky významné.** Polovica bunky bola pred uzamknutím videná (len
  pravda, nie výsledky krokov) a je zdrojom pravidla „orientačný“. Bez nej má bunka len 124 nulových svetov.
- **Ani preregistrovaný výsledok (horná 1,51 %), ani citlivosť (2,93 %) nepodporujú záver o splnení limitu 1 %.
  Taký záver sa nepríjme.**

### Návrh nezávislého prepočtu (nespúšťa sa)

- **Čo:** `regime_trans` T 1,00 (a ako citlivosť T 0,95) na nových seedoch z vývojového podrozsahu E2, ktoré sa
  nikdy nepoužili (3 580 000 – 3 589 999). Kód a metodika ostávajú zamrznuté (`0875c5632`), len iný zoznam seedov.
- **Veľkosť:** pre individuálne tvrdenie < 1 % treba ≥ 368 nulových svetov a podiel nulových je ≈ 60 %, teda
  ≈ **650 svetov** v T 1,00 (+ 400 pri T 0,95 voliteľne).
- **Čas:** ≈ 6,4 s CPU na svet, ≈ 15–20 min pri 6 procesoch.
- **Rozhodovacie pravidlo** vopred: rovnaké ako H2a (0 FP z ≥ 368 → splnené; inak orientačné alebo prekročené
  podľa CP).
- **Priorita: nízka.** Režim neovplyvní žiadny iný záver a produkčné kritériá sa nemenia. Odporúčam ho pripojiť
  k najbližšiemu schválenému behu ([18](18_E2.md) § 11).

## 2. Diagnostika L podľa signálneho TF

Z hotových čísel diagnostiky L ([15_l_diag.json](15_l_diag.json)), bez prepočtu. Celá tabuľka je
v [20_L_TF_report.md](20_L_TF_report.md).

| TF | analyzovaných | n ≥ 300 | ρ₁ > 0 preukázané (BH) | ρ₁ < 0 preukázané (BH) | ρ₁ medián / p90 / p95 / p99 | ρ₁ \|PnL\| medián / p95 | obchodov (medián) | n_eff / n (medián) |
|---|---|---|---|---|---|---|---|---|
| 1m | 26 | 21 | 7 (26,9 %) | 0 | 0,021 / 0,092 / 0,103 / 0,103 | 0,062 / 0,218 | 2 523 | 0,86 |
| 3m | 50 | 50 | 0 | 0 | 0,005 / 0,042 / 0,050 / 0,056 | 0,015 / 0,093 | 1 403 | 0,99 |
| 5m | 146 | 124 | 7 (4,8 %) | 0 | 0,000 / 0,063 / 0,070 / 0,128 | 0,029 / 0,205 | 795 | 1,00 |
| 15m | 96 | 81 | 3 (3,1 %) | 0 | 0,002 / 0,044 / 0,069 / 0,118 | 0,008 / 0,184 | 862 | 0,99 |
| 30m | 3 | 3 | 0 | 0 | 0,045 (3 hodnoty, len popis) | 0,193 | 609 | 0,92 |
| 1h | 252 | 204 | 1 (0,4 %) | 0 | −0,011 / 0,036 / 0,057 / 0,113 | −0,004 / 0,080 | 646 | 1,00 |
| 4h | 257 | 74 | 0 | 0 | −0,011 / 0,070 / 0,108 / 0,180 | −0,017 / 0,135 | 185 | 1,00 |
| **spolu** | **830** | **557** | **18 (2,2 %)** | **0** | −0,004 / 0,057 / 0,079 / 0,149 | 0,001 / 0,146 | 541 | 1,00 |

**Postup identifikácie:**
- z = ρ̂₁ · √n, obojstranné p pri nezávislosti.
- **Benjamini–Hochberg (FDR 5 %) cez všetkých 830 analyzovaných hypotéz naraz.** Týmto postupom vzniklo
  18 hypotéz v [15](15_L_DIAGNOSTIKA.md).
- Prísnejší Bonferroni (FWER 5 %) ich nechá 14.
- 18 hypotéz zodpovedá len **12 rôznym radom obchodov**, zvyšok sú kópie s rovnakými obchodmi (`-k17`, `-p16`).
- Ljung–Box Q(10) mal vlastný BH (44 z 830).

**Dostatočná vzorka** (dodatočná definícia, nebola vopred): n ≥ 300 obchodov na L.
- SE ρ̂₁ ≈ 0,058; ρ₁ 0,15 je jednotlivo zistiteľné s pravdepodobnosťou ≈ 0,8.
- BH cez 830 testov je prísnejší. Pri 4h (medián 185 obchodov, len 74 z 257 s n ≥ 300) preto „0 preukázaných“
  neznamená neprítomnosť závislosti. Horný chvost 4h (p99 0,18) je široký hlavne pre malé n.

**Čo to znamená:**
- Preukázateľná kladná závislosť je sústredená na **1m (27 %) a 5m/15m (3–5 %)**.
- 3m (50 hypotéz, všetky s n ≥ 300) nemá žiadnu, takže nejde o jednoduchú funkciu TF; rozhoduje stratégia (`m2`,
  `aosorb`, `ema821`).
- Preukázateľne zápornú autokoreláciu nemá žiadna hypotéza.
- **TF 2m, 10m, 20m, 45m, 2h a 3h v registri nie sú.** O nich diagnostika nič nehovorí a pred budúcim výskumom
  ([14](14_DLHODOBY_PLAN.md) § 1) treba závislosť zmerať na L každej novej hypotézy.

### Od 1 007 k 830 hypotézam a možné skreslenie

| krok | hypotéz | dôvod vyradenia |
|---|---|---|
| register | 1 007 | |
| bez profilu kroku 3 | −111 → **896 pokusov o prepočet** | legacy záznamy a štúdie bez východiskového profilu (stav: 51 bez stavu, 29 ⏳, 27 ❌, 3 🟡, 1 ⚠) |
| chyba prepočtu | −4 → 892 | EOD kópie `mnq-ibsentryneteod-k17`, `mnq-noaneteod-k17`, `mnq-vwaporbneteod-k17` a `noa-clanok` (emulátor nevrátil obchody) |
| pod 30 obchodov na L | −62 → **830 analyzovaných** | 5m 14, 15m 16, 1h 11, 4h 15, 1d 6 (všetky na 1d) |

**Možné skreslenie výberu:**
- **Zriedkavé stratégie sú podzastúpené.** Vypadli všetky 1d a časť 4h, presne nízkofrekvenčné stratégie, ktoré
  budúci výskum chce. Pri < 30 obchodoch sa ρ₁ odhadnúť nedá, takže nejde o chybu postupu, ale vzorka o nich
  nehovorí.
- **Legacy hypotézy bez profilu** (111) zahŕňajú 3 🟡 a všetky hypotézy, ktoré prešli WF alebo trezorom.
  Analyzovaná vzorka teda žiadnu „úspešnú“ hypotézu nemá. Ak úspešné stratégie majú inú závislosť (napríklad
  vyhladenejší rad), diagnostika ju nevidí.
- **EOD kópie** (3) majú rovnakú logiku ako ich predlohy (bez EOD), ktoré v analýze sú. Strata je zanedbateľná.
- **Kópie a viac trhov:** 830 hypotéz zodpovedá 159 kľúčom. Súhrn „jedna hodnota na kľúč“ ([15](15_L_DIAGNOSTIKA.md)
  § 4) dáva rovnaký stred, takže kópie závery neposúvajú. Počty preukázaných hypotéz ale nafukujú (18 → 12 radov).
