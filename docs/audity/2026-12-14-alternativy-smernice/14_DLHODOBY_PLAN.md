# 14 — Dlhodobý výskumný plán: požiadavky používateľa (od 15. 12. 2026)

Záväzné požiadavky na výskum po kalibrácii smernice. Nemenia produkciu, existujúce stratégie ani rozbehnuté
experimenty (E2, E2-AC, diagnostika L); zohľadnia sa pri príprave metodiky E3 a v ďalšom výskume stratégií.

## 1. Timeframy nových stratégií (15. 12. 2026)

Po dokončení kalibrácie smernice sa nové obchodné stratégie prioritne vyvíjajú a testujú na **signálnom TF
15m, 30m, 1h, 2h a 4h**.

- **Signálny TF pod 15m sa do nového výskumu nezaraďuje.**
- **Nižšie TF ostávajú** na presnejšiu simuláciu exekúcie: plnenie objednávok, SL, TP a pohyb vnútri baru
  (`--timeframe-detail 1m` sa nemení).
- Existujúce stratégie a hypotézy v registri a automate sa kvôli tomu nemenia ani nevyraďujú.

## 2. Požiadavky na E3 (štatistická sila podľa počtu obchodov)

E3 musí pokryť aj stratégie s **nižšou frekvenciou obchodovania**, typické pre 1h–4h.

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
