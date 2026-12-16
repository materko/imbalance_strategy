# 40 — Audit seedov a centrálna evidencia (16. 12. 2026)

**Stav:**
- Audit na pokyn zo 16. 12. 2026 (bod 4). Podnet: rozsah navrhnutý pre E3 (3 800 000+) už použili confirm_alt a E0.
- Len čítanie `calibration_work/*/runs.jsonl`, dymových súborov v scratchpade a kódu. Výsledky experimentov ani
  produkcia sa nemenia.
- Skript: [40_audit_seedov.py](40_audit_seedov.py). Tabuľky: [40_AUDIT_SEEDOV_report.md](40_AUDIT_SEEDOV_report.md).
- Centrálna evidencia: `tester/calibration/seed_registry.json` (pridelené rozsahy + skutočne použité seedy).
- Predštartová kontrola: `tester/calibration/seedcheck.py`.

## 1. Ako seedy určujú náhodu (tri domény)

| doména | mechanizmus | kolízia znamená |
|---|---|---|
| **svet** | `world.World`: `default_rng(hash("world", scenár bez nákladu, seed, rozpätie, mierka))`, optimum `hash("optimum", scenár, seed)`; `e2.DegradedWorld` pridáva vlastné rozpätie (L … B + 12 mes.) a `hash("e2", seed, tvar, nástup, úroveň)` | **ten istý svet** len pri zhode scenára, seedu aj rozpätia; ten istý seed pri inom scenári alebo rozpätí = nezávislý svet |
| **optimalizátor** | Optuna v kroku 4 dostáva holý `seed`, kúsky WF `seed + i` (i < 8), audit optimalizátora `seed + 777` | rovnaký počiatočný náhodný výber parametrov; pri inom svete slabá väzba, nie ten istý svet |
| **vzorky bez sveta** | E1 `SeedSequence([3 200 000, časť, …])`, E1R koreň 3 600 000, E1H koreň 3 700 000; kalibračné vzorky `hash("sample", 9 000 000 001 / 002, i)`; bootstrap E3 `SeedSequence([seed sveta, 7])`; `experiments` `seed + 424242` | samostatné prúdy; kolízia len pri rovnakom koreni a indexoch |

## 2. Pridelené a skutočne použité rozsahy

| fáza | pridelené | skutočne použité | doména |
|---|---|---|---|
| pilot, pilot2 | 0–99 999 | 0–39, 10 000–10 005, 50 000–50 001 | svet |
| alt1 / alt2 | 0–99 (kalibračné) | 0–39 / 0–99 | svet |
| pilot E2-AC (δ, q) | 800 000–999 999 | výsledky mimo `calibration_work` | svet |
| confirm_alt | 2 000 000–4 200 099 (skupiny po 100 000) | 6 730 seedov, 23 blokov | svet |
| E0 | prepočet svetov confirm_alt + nové 3 000 000–3 002 049 | 2 919 | svet (prepočet = tie isté svety) |
| E1 | koreň 3 200 000; index e1mix = seedy kandidátov E0 | 1 165 indexov | vzorky |
| E2, E2-AC | 3 400 000–3 506 169, overenie 3 590 000–3 590 039 | 28 190 | svet (vlastné rozpätie) |
| E2-RT | 3 580 000–3 580 699 | 700 | svet (vlastné rozpätie) |
| E1R / E1H | korene 3 600 000 / 3 700 000 | — | vzorky |
| **E3** | **4 300 000–4 499 999** (plán 4 300 000–4 427 099) | zatiaľ nič | svet (vlastné rozpätie) |
| E5 / E4 (rezervované) | 4 500 000–4 699 999 / 4 700 000–4 899 999 | — | svet |
| dymové a technické | **4 900 000–4 999 999** (od 16. 12. 2026) | dymy E2-RT, E1H, E1R, E3 | všetky |
| kalibrácia | 9 000 000 001 / 9 000 000 002 | všetky fázy | vzorky |
| zapečatené | 10 000 000+ | — (okrem dvoch kalibračných hodnôt, iná doména) | — |

## 3. Prekrytia a ich posúdenie

### 3.1 Úmyselné párovanie (v poriadku)

- **E0 ↔ confirm_alt:** E0 prepočítal trezor na tých istých svetoch potvrdenia (2 606 svetov, metodika
  [08](08_METODIKA_E0.md)). Je to úmyselné párové porovnanie.
- **E1 ↔ E0:** e1mix používa seedy kandidátov E0 ako index v prúde s koreňom E1. Párovanie je úmyselné, prúd je iný.
- **alt1 ↔ alt2 ↔ pilot ↔ pilot2:** zdieľajú kalibračné seedy 0–39, resp. 0–99, a scenáre. Ide o **tie isté svety**
  (400 až 2 403 spoločných). Vo vývojových pilotoch bolo cieľom porovnať alternatívy párovo na tých istých svetoch.
  Výsledky týchto fáz sa nepoužívajú ako nezávislé potvrdenie.
- **Kalibračné vzorky** (9 000 000 001 a 002) sú zdieľané všetkými fázami úmyselne: rovnaká amplitúda pre rovnaký
  scenár.

### 3.2 Opätovné použitie holých seedov pri iných svetoch (slabá väzba, neželané, bez vplyvu na závery)

| fázy | spoločné holé seedy | spoločné svety | posúdenie |
|---|---|---|---|
| E0 (nové svety) ↔ confirm_alt | 140 (3 000 000+) | 0 (iné scenáre) | len prúd optimalizátora |
| E2 ↔ confirm_alt | 370 (3 400 000–3 400 199, 3 500 000–3 500 169) | 0 (iné rozpätie sveta) | len prúd optimalizátora |
| E2 ↔ E0 | 219 | 0 | len prúd optimalizátora |
| E1 ↔ confirm_alt, E0, E2 | 145–1 165 | 0 | E1 nemá optimalizátor; žiadny vplyv |

- **Prúd optimalizátora:** rovnaký holý seed dá Optune rovnaký počiatočný náhodný výber, ale nad iným svetom (iná
  účelová funkcia). Výsledky sa tým nestávajú závislými v zmysle rovnakej náhody sveta. Slabá väzba existuje aj vnútri
  každej fázy: kúsok WF sveta w má seed `w + 1`, rovnaký ako krok 4 sveta w + 1.
- Pri porovnaní medzi fázami (napríklad E2 a potvrdenie) to môže nepatrne zúžiť rozptyl rozdielu. Žiadny záver sa
  o takéto porovnanie neopiera ako o nezávislé.
- **Do budúcnosti:** predštartová kontrola odmietne holé seedy, ktoré použila iná fáza, ak nie je deklarované
  párovanie (§ 4).

### 3.3 Dymové a technické behy

| prípad | posúdenie |
|---|---|
| dymy kontroly B a koordinátora E2 na seedoch plánu E2 (50 + 43 svetov) | **známe** prekrytie ([20](20_DODATOCNE.md) § 1), citlivostná analýza bez nich je hotová |
| súbory kontroly B E2-RT (`cw_*`, 700 riadkov so seedmi plánu E2-RT) | **syntetické kópie:** 6 súborov (2 806 riadkov) má spolu len 6 rôznych obsahov: 3 dymové svety 4 900 001–003, 2 nulové svety E2 (seedy 3 473 000–002 z plánu E2, ktoré kontrola B prepočítala ako overenie reprodukovateľnosti po skončení E2) a 1 umelý chybový riadok, s prepísaným kľúčom a seedom. Na seedoch plánu E2-RT sa nič nepočítalo (overené aj kontrolou B E3). |
| dymy E1H, E1R a E3 | koreň alebo seedy 4 900 000+, žiadny prienik s plánmi |
| `smoke_e1`, `repwork/e1` | korene a indexy E1, vývoj reportu E1 pred jeho registráciou |

### 3.4 Pôvodný návrh rozsahu E3

- Dokument [21](21_METODIKA_E3.md) navrhoval 3 800 000–3 999 999, ale confirm_alt použil skupinové bloky
  3 800 000–3 800 069, 3 900 000–3 900 099 a 4 000 000–4 200 099 (skupiny po 100 000).
- E3 tieto seedy **nepoužil**. Prekrytie sa zistilo pred registráciou, E3 dostal 4 300 000+. **Na E3 nemá vplyv.**
- Príčina: rozsah sa prideľoval podľa dokumentácie, nie podľa skutočne použitých seedov. Rieši to register a
  predštartová kontrola.

## 4. Predštartová kontrola (od 16. 12. 2026)

- `seedcheck.preflight(stage, jobs)` sa volá v `cli.cmd_run` pred štartom každej izolovanej fázy okrem historických
  (confirm_alt, E0, E1, E2).
- Odmietne beh, ak skalárne seedy plánu:
  1. ležia mimo prideleného rozsahu fázy v `seed_registry.json`;
  2. sa prekrývajú so skutočne použitými seedmi inej fázy (`used`), okrem deklarovaného párovania (`paired_with`);
  3. ležia v dymovom rozsahu (4 900 000–4 999 999) alebo v zapečatenom rozsahu 10 000 000+.
- `used` sa obnoví spustením `40_audit_seedov.py` po každom behu, súčasťou je aj commit registra.
- **Overené:** E3 a E2-RT prejdú bez nálezu. Umelé plány E3 so seedmi E2, confirm_alt, dymovými a zapečatenými kontrola zastaví (mimo rozsahu fázy, prekrytie s použitými seedmi, dymový či zapečatený rozsah).
- **Nekontroluje:**
  - SeedSequence korene (pridelené v registri, unikátnosť sa overuje ručne);
  - prúdy optimalizátora `seed + i` medzi svetmi tej istej fázy.

## 5. Záver

- **Žiadne neželané opätovné použitie toho istého sveta** medzi výskumnými fázami E0–E2-RT, E1H a E1R audit nenašiel.
  Spoločné svety sú len vo vývojových pilotoch (úmyselne) a v dymoch (známe alebo syntetické).
- Opätovné použitie holých seedov pri iných svetoch (confirm_alt ↔ E0 ↔ E2) je slabá väzba prúdu optimalizátora bez
  vplyvu na závery. Do budúcnosti ju bráni predštartová kontrola.
- **E3 audit neblokuje:** jeho rozsah je voľný a prejde predštartovou kontrolou.
