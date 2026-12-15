# 14 — Dlhodobý výskumný plán: požiadavky používateľa (od 15. 12. 2026)

Záväzné požiadavky na výskum po kalibrácii smernice. Nemenia produkciu, existujúce stratégie ani rozbehnuté
experimenty (E2, E2-AC, diagnostika L); zohľadnia sa pri príprave metodiky E3 a v ďalšom výskume stratégií.

## 1. Timeframy budúceho výskumu AOS (aktualizácia 15. 12. 2026)

> **Nahrádza** pôvodný bod z 15. 12. 2026 („nové stratégie len na signálnom TF 15m–4h, pod 15m nie“). Obmedzenie
> od 15m už neplatí.

Budúci výskum AOS smie testovať stratégie na signálnom TF **2m, 3m, 5m, 10m, 15m, 20m, 30m, 45m, 1h, 2h, 3h a 4h**.

**Pravidlá:**
- **Každá kombinácia stratégie a TF je samostatný experiment** a v registri sa tak eviduje.
- **Viacnásobné testovanie a závislosť medzi TF:** pokusy na všetkých TF jednej stratégie sa započítajú do N
  hypotézy. Susedné TF tej istej stratégie sú silno závislé; korekcia (k_eff, N_eff) ich nesmie rátať ako nezávislé
  pokusy ani ich ignorovať. Ako presne, navrhne E1R.
- **TF sa nevyberá podľa trezoru.** Vyberá sa výhradne na vývojových dátach L podľa pravidiel definovaných vopred
  v hlavičke hypotézy, pred prvým behom. Trezor (B), rok A ani C sa pri výbere TF nepoužijú.
- **Rovnaké štandardy** robustnosti a štatistického dokazovania pre všetky TF.
- **Rozdiely medzi TF sa zohľadnia:** náklad a sklz na obchod (fill v2), počet obchodov a efektívna veľkosť vzorky (n_eff).
- **Simulácia exekúcie na 1m** (`--timeframe-detail 1m`) ostáva pri každom TF. Stratégia sa nespúšťa priamo na 1m grafe.
- **E3** zohľadní rozdielnu frekvenciu obchodovania jednotlivých TF (bod 2).
- **Report úspešnosti podľa TF:** samostatný report (po TF koľko hypotéz prešlo krokmi 4, 5, 6, 9 a 8 a pri akom N
  a n_eff), aby bolo vidno, na ktorých TF je najviac robustných výhod. Prieskum sa normuje počtom pokusov na TF,
  inak by TF s viac hypotézami vyzeral úspešnejší.

Toto je len záznam do budúceho plánu. Rozbehnuté E2 a E2-AC sa kvôli nemu nemenia, neprerušujú ani nerozširujú.
Produkčná smernica, existujúce stratégie ani chránené dáta sa nemenia.

## 2. Požiadavky na E3 (štatistická sila podľa počtu obchodov)

E3 musí pokryť aj stratégie s **nižšou frekvenciou obchodovania** (vyššie TF) a rozdielnu frekvenciu všetkých TF z bodu 1.

**Počet obchodov:** 50 · 100 · 150 · 200 · 300 · 500 · 750 · 1 000 · 1 500 · 2 000 · 3 000. Pôvodný návrh
v [07](07_DIAGNOSTIKA_A_PLAN.md) nemal 150; doplní sa.

**Faktory, ktorých vplyv sa preskúma:**
- dĺžka historických dát (dĺžka L a trezoru);
- počet obchodov za rok, pri tom istom celkovom N;
- dĺžka držania pozície;
- overnight pozície, teda prekrytie obchodov cez noc a spoločné obchodné dni;
- počet obchodov v jednotlivých oknách WF;
- počet obchodov v trezore;
- efektívny počet nezávislých obchodov (n_eff).

**Nedostatok vzorky sa odlišuje od preukázanej absencie výhody.** Výsledok kroku sa klasifikuje troma stavmi:
- *zamietnuté pre nedostatok vzorky*: brána počtu obchodov alebo nedostatočná sila pri danom N, pričom CI výhody
  zahŕňa aj ekonomicky významnú výhodu;
- *preukázane bez výhody*: horná hranica CI výhody ≤ 1,00, prípadne < 1,10 pri ekonomickej výhode;
- *nerozhodnuté*.

Rovnaké rozlíšenie sa uvedie v mapách sily: koľko zamietnutí pri danom N je len pre vzorku.

Konkrétny návrh dostane E3 v samostatnej metodike na schválenie, s kontrolou A → B → C. Rozsah sa prispôsobí
času výpočtu; ak by faktorov bolo priveľa na jeden beh, rozdelí sa na E3 (N × PF) a doplnkové časti.
