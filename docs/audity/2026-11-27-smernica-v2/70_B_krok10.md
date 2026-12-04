# 70_B — Krok 10, kolo 2: opravy B k 68_C

*4. 12. 2026, agent B. Len kód a testy. Nič nespustené (dávka, T1, T4b ani robust), nič nestiahnuté ani
necommitnuté. `tester/audit.json` som nechal tak.*

## Povinné
- **C1 — parita už nesiaha za L.**
  - `run_step1` posiela do `csharp_parity.compare` ako `date_to` posledný deň L, teda `b − 1` deň. `compare` berie
    `date_to` vrátane celého dňa.
  - Test `test_c1_parita_konci_poslednym_dnom_l` overuje MGC, ES, 6E a MNQ: `date_to == L[1]` a okno je celé v L.
- **C2 — hypotéza s `## Krok 10` sa odmietne už pred behom.** Nová funkcia `register.check_krok10` odmietne:
  - zdroj ≠ manual,
  - 8c,
  - konfiguráciu mimo hlavičky,
  - chýbajúci odtlačok konfigurácie (pri `need_config`).

  Kde sa volá:
  - **`check_run_request`** (webapp `BacktestRunner.submit`, webapp API, hub): beh s iným zdrojom alebo konfiguráciou
    neprebehne. Webapp API ešte nepozná config, preto kontroluje len zdroj; config kontroluje `submit` pred zaradením.
  - **`cli run`**: pred každou vetvou, teda aj pred trezorom a rokom A, a vždy s konfiguráciou.
  - **`cli plateau --v2 --hypothesis`**: odmietne sa.
  - **`walkforward`**: pri `## Krok 10` je len pevný režim (ako publikovaná hypotéza). `--param` sa odmietne a profil
    musí byť v hlavičke.
  - **`tester.robust`**: kontrola ide pred načítaním dát. Hypotézu `legacy-*` bez hlavičky kroku 10 odmietne.
  - **`append_event`** ako poistka:
    - `robust`, `step1` a `wf_result` len s `config_id` z hlavičky, `wf_result` len s `fixed`,
    - `legacy-*` bez hlavičky kroku 10 nedostane `robust` ani `step1`.

  Testy: `test_c2_krok10_odmietne_pred_behom`, `test_c2_walkforward_a_robust_cli`.

## Ďalšie
- **C3 — brána 10.1 len pre hypotézy s `## Krok 10`.** `gates(krok10=)` sa nastavuje z `context()["krok10"]`.
  - Hypotéza s legacy N bez tejto časti má pôvodnú legacy bránu. `test_overfit.py` je preto opäť zhodný s HEAD.
- **C4 — verdikty.**
  - Nový príkaz `legacy_gate verdict --hypothesis H --key K (--status ❌|⚠|⏳ | --clear) --reason … --source …
    [--config ID]`.
  - `verdicts --apply` zapíše len kľúče, ktoré **ešte nemajú žiadny verdikt**. Zrušený „⚠ do T1“ sa tak opätovným
    `--apply` nevráti (test `test_c4_…`).
- **C5 — výnimka SPRÁVY.** Generátor hlavičiek pozná výnimky `FEW_TRADES_EXCEPTIONS`. `legacy-spravy.md` dostane do
  `## Výnimka` text rozhodnutia používateľa zo 4. 12. 2026 a `header_flags` z neho prečíta `few_trades` (test).
- **C6 — zoznam profilov je v repe:** `docs/audity/2026-11-27-smernica-v2/krok10_profily.json`.
  - 41 profilov zo zdroja `4929f9510^:tester/webapp_vyber.json`.
  - Pri každom: `origin` a `origin_sha256` (blob v gite), `profile` a `sha256` (fixture). Parametre a
    `_instrument`/`_timeframe` sú zhodné pri všetkých 41 (overené skriptom).
  - `spravyeurnet` už ukazuje na správny súbor `fixtures/profiles/spravyeurnet/configs/profil_1.json` (6E). Plán ho
    vyradí pre kalendár (od 2021-01-01, L 6E od 2016).
  - Plán bez verdiktov: 37 spustiteľných, 25 rodín.
- **C7 — len poznámka:** N `legacy-spravy` (126) je podhodnotené, `.nightsearch/spravy*` má tisíce profilov. Pred
  trezorom alebo C treba riadok `register legacy` s odhadom N od používateľa alebo z Mac mini. Pre krok 10 je DSR len
  informácia.
- **C9 — `--jobs` je pripravené.**
  - Výsledok (`Report`, `Job`) sa dá preniesť medzi procesmi (pickle, test).
  - Do registra zapisuje len hlavný proces.
  - Dymová skúška ostáva na C (`--jobs 1`, jeden profil).
- **C10 — zlyhaný krok 1 je v správe `run` zvlášť.** Blok „KROK 1 NEPREŠIEL“ vypíše kľúč, profil, hypotézu a config.
  Stav je ⏳ (chyba kódu, nie dôkaz proti edge).

## T1 a T4b
Nové príkazy `python -m tester.legacy_gate t1 | t4b [--apply]`. Bez `--apply` len vypíšu výsledok, s ním zapíšu
verdikt. Bežia len na oknách v L (`check_windows`), s fill v2 a skip-roll auto, a mimo histórie behov (nie sú v N
rodiny, rovnako ako hovorí 68_C).

- **T4b — ORB 15/5 ES:**
  - Profil `PRESIEL_SMERNICAMI_ORB_15_5_ES_1`, okná po rokoch 2015-01 až 2021-10, fill v2 bez prepínača (v2 = +1 tick).
  - Hodnotí sa celkové PF: < 1,00 → ❌, 1,00–1,03 → ⏳, ≥ 1,03 → zrušenie ⚠.
- **T1 — IBS EZ:**
  - MNQ: `ibsentrynet`, `SMERNICE_CS_IBS_Entry_Zone_1`, pomer 0,686.
  - MYM: `ibsentrymymnet`, `PRESIEL_SMERNICAMI_IBS_EZ_MYM_1`, pomer 0,845.
  - Prepočítajú sa všetky polia `SIZE_FIELDS` v abs a ticks. Ticky sa zaokrúhlia, aspoň 1. Polia pct, atr a *MaxBars
    sa nemenia; MYM profil má prahy už v ATR, preto sa v ňom nemení nič.
  - Okná: 6/2019–6/2020, 6/2020–6/2021, 6/2021–10/2021 (MYM od 2. 6. 2019).
  - Prejde = PF ≥ 1,10 a ≥ 2 z 3 rokov v pluse na oboch trhoch. Vtedy sa ⚠ zruší pre `ibsentry`, `ibsentrynet`,
    `ibsentryneteod`, `ibsentrymym` a `ibsentrymymnet`. Inak ❌.
- Test `test_t1_t4b_verdikty` (s podstrčeným behom): prepočet 40 → 27 tickov a 8 → 5,488 b., hranice T1 a T4b,
  okná celé v L.

## Overenie
- `ruff check .` je čistý.
- `test_legacy_gate.py`: 18 passed.
- 25 súborov testov, ktoré sa dotýkajú registra, overfitu, robust, WF, webapp a hubu: 631 passed a 6 failed
  v `test_walkforward`. Príčinou boli stuby `header_path` s jedným argumentom; testy som doplnil o stub
  `header_krok10` a `test_walkforward.py` má teraz 9 passed. Celú sadu som po tej oprave znova nepúšťal, takže zvyšné
  dva počty sú z behu pred ňou.

## Zmenené súbory
- `tester/register.py`
- `tester/overfit.py`
- `tester/robust.py`
- `tester/walkforward.py`
- `tester/webapp/cli/run.py`
- `tester/webapp/cli/sweep.py`
- `tester/legacy_gate.py` (nový)
- `tester/tests/test_legacy_gate.py` (nový)
- `tester/tests/test_walkforward.py`
- `docs/audity/2026-11-27-smernica-v2/krok10_profily.json` (nový)
- `docs/REGISTER.md`
- `docs/audity/2026-11-27-smernica-v2/POKRACOVANIE.md` (z kola 1)
