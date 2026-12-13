# 06 — Pilot kalibrácie (13. 12. 2026)

Pilot podľa doplnku 1 metodiky: rozpočet ~6 % plného behu (3 090 z 52 500 úloh), seedy kalibrácie (`CAL_SEED_BASE`),
potvrdzovacie seedy nedotknuté. Produkčné kritériá sa nemenili. Úplný report:
[06_PILOT_report.md](06_PILOT_report.md) (vygenerovaný `python -m tester.calibration report --stage pilot`).

**Výsledky pilotu nie sú závery.** Pri n = 12 svetov na scenár majú intervaly šírku ±25 p. b. Slúžia na kontrolu
generátorov, napojenia a výstupov; čísla sily a falošného prechodu sa merajú až v plnom behu.

## 1. Beh a izolácia

| | |
|---|---|
| commit | `112f6b5ae` |
| stroj, čas | Mac mini, 19:04–20:08 (64 min, 2 procesy) |
| úloh | 3 090: cesta 2 472, hľadanie 378, WF 240 |
| úspešne | 2 913 |
| chyby | **177 (5,7 %)**, všetky rovnaké, pozri § 3.1 |
| register, trezory, živé | hash registra pred aj po rovnaký (`2f99…78a5`), nič sa neotvorilo ani nezapísalo |
| reprodukovateľnosť | checkpoint `runs.jsonl` po úlohách, obnova podľa kľúča overená; meta s verziami (Python 3.12.14, numpy 2.5.3, optuna 5.0.0) |
| čas na úlohu | medián 2,0 s; plný beh (52 500 úloh) ≈ 30 h jadra → pri 2 procesoch ~15 h, pri 9 ~3,5 h |

## 2. Čo funguje

- **Generátory.** Tri typy trhu (binárny, GARCH s t-chvostami, Markovove režimy), sedem tvarov výhody. Skutočný
  čistý PF optima overený na nezávislej vzorke (60 svetov, iný seed): 146 zo 176 scenárov má cieľ v 95 % CI; zvyšných
  30 sa líši o ≤ 0,025 PF (napr. cieľ 1,25 → 1,239; 1,75 → 1,732). Nulové svety majú čistý PF 0,85–0,93
  (po nákladoch), teda naozaj bez výhody.
- **Napojenie.** Cesta volá produkčné funkcie bez zmeny: `run_search`, `candidate_ok`, `v2_neighbours`/`v2_gate`,
  `walk_forward`/`wf_gates`, `robust.evaluate`, `vault.evaluate`, `vault_t_req`, `k_eff_of`.
- **Výstupy.** Kumulatívne, podmienené a marginálne pravdepodobnosti po krokoch; Wilsonove 95 % CI pri všetkom;
  BEST a PLATEAU z toho istého hľadania; konvergencia; počet kúskov WF; ukazovatele stability.

## 3. Čo pilot našiel a treba vyriešiť pred plným behom

### 3.1 BUG 02 — krok 9 spadne pri veľmi silnej výhode (produkčný kód)

`overfit.haircut_hl` (`tester/overfit.py:213`): keď je t-štatistika Sharpe > ~8,3, `NormalDist().cdf(t)` vráti
presne 1,0, p = 0, p_bhy = 0 a `inv_cdf(1 − 0/2)` = `inv_cdf(1.0)` vyhodí `StatisticsError`. Volá ho
`robust.evaluate`. **Automat by teda krok 9 zhodil práve pri najsilnejších kandidátoch** (Sharpe ~3 a viac na
8 rokoch L). Verdikt kroku 9 (fee2, delay, atr) sa pritom spočíta ešte pred haircutom.

- V pilote: 177 úloh, všetky so silnou výhodou (PF 1,75–2,00, alebo 1,50 pri 2 000 obchodoch). Tieto behy v reporte
  chýbajú, takže sila pri silnej výhode je **podhodnotená** a n v týchto riadkoch je malé (napr. stable PF 2,00
  n=2000: 1 beh z 12).
- Návrh opravy: orezať p_adj zdola (`max(p_adj, 1e-300)`) alebo pri p_adj = 0 dať ratio = 1. Kritérium sa tým
  nemení, len sa odstráni pád. Ide o kód smernice, takže cez kontrolu A → B → C a s regresným testom.
- **Treba tvoje rozhodnutie:** opraviť v produkcii (odporúčam), alebo ho len obísť v kalibrácii?

### 3.2 Plató (krok 5) sa v tomto generátore nedá zmerať

Krok 5 prešiel v **100 %** behov, aj na nulových svetoch (533 z 533; najnižší medián pomeru susedov 0,898). Príčina
je v generátore, nie v smernici: susedná konfigurácia (o 1 krok mriežky) zdieľa > 70 % obchodov so stredom, takže
jej PF je takmer rovnaký vždy, aj bez výhody. Reálne stratégie sa so susedmi tiež prekrývajú, ale o koľko, nevieme.

- Návrh: v plnom behu nastaviť prekrytie susedov podľa nameraného prekrytia reálnych stratégií z histórie behov
  (len čítanie). Pridal by som aj druhý polomer (menšie prekrytie) ako citlivostný test. Kým sa to nespraví, závery
  o kroku 5 nerobiť.

### 3.3 Presnosť kalibrácie sily

30 zo 176 scenárov je mimo CI (odchýlka ≤ 0,025 PF). Pre plný beh zvýšim vzorku kalibrácie z 200 000 na
1 000 000 obchodov a scenár mimo CI pred behom prekalibrujem.

### 3.4 Ešte neurobené (z doplnkov)

- **T2 (doplnok 4):** porovnanie rýchleho modelu s plným emulátorom na rovnakých scenároch nie je hotové. Potrebuje
  stratégiu so zasadenou výhodou v C# jadre a syntetické 1m sviečky mimo archívu. Návrh pošlem zvlášť.
- **BUG 01 (doplnok 11):** čas výstupu `session_end` ešte nie je opravený; čaká na rozhodnutie, či ostane konvencia
  TradingView, alebo sa použije skutočný čas plnenia.

## 4. Predbežné pozorovania (len smer, nie závery)

1. **Falošný prechod do 🟡: 0 z 600** nulových svetov (95 % CI 0–0,6 %). Krok 4 na nulových svetoch prepustí až
   25 % pri 300 obchodoch (výber z 200 epoch); zastaví ich WF (0 z 32).
2. **Sila je nízka a hlavnou príčinou je WF.** Stabilná výhoda PF 1,50 (600 obchodov na L): ladenie prejde 92–100 %,
   WF len 18–58 % (podmienene podľa typu trhu), 🟡 na konci 6 % (CI 2–18 %). Pri PF 1,25–1,30 a ≤ 1 000 obchodoch je 🟡 takmer 0 %.
3. **Stabilita parametrov nerozlišuje stabilnú výhodu od driftu.** Stabilná výhoda prešla stabilitou v 40 %
   (CI 22–61 %), driftujúca v 70 % (48–86 %). Pravidlo meria ostrosť vrcholu, nie stálosť výhody: pri plochom
   optime optimalizátor pobehuje po rovnako dobrých bodoch a „skáče“. 354 WF neprešlo **len** pre stabilitu, rovnaký
   obraz ako v registri (20 z 30 zamietnutí jediným kritériom).
4. **Počet kúskov WF:** pri rovnakej výhode (PF 1,50) prešiel WF na MGC (2 kúsky) v 30 %, na MNQ (4) v 40 %, na 6E (8)
   v 5 % a na ES (17) v 0 %. S pevnými 75 epochami na kúsok je to 60 / 40 / 25 / 5 %. Viac kúskov = viac šancí na skok,
   takže ES a 6E sú v nevýhode bez ohľadu na rozpočet.
5. **Optimalizátor** je obmedzený šumom dát, nie rozpočtom. Pri stabilnej výhode stojí medián g víťaza okolo 0,67
   od 75 až po 1 000 epoch. BEST a PLATEAU sa líšia v rámci šumu.
6. **Trezor** odmieta frekvenciu pod ~150 obchodov na B (pravidlo ≥ 150), takže scenáre so 150 a 300 obchodmi na L
   nemôžu prejsť bez ohľadu na výhodu. Je to vlastnosť smernice, nie chyba.

## 5. Odporúčanie pred plným behom

1. Opraviť BUG 02 (A → B → C, regresný test), aby silné výhody nepadali.
2. Upraviť generátor kroku 5 podľa prekrytia reálnych susedov a pridať citlivostný polomer.
3. Kalibráciu sily spresniť na 1 000 000 obchodov.
4. Navrhnúť a schváliť T2; vyriešiť BUG 01.
5. Potom plný beh (seedy kalibrácie), nakoniec potvrdzovací beh (oddelené seedy, výsledky sa nepoužijú na ladenie).

Kritériá smernice sa nemenia; pozorovania 2–4 sú podklad na neskoršiu diskusiu, nie návrh zmeny.
