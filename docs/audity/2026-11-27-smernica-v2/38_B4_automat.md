# 38_B4 — Inžinier B: automat `.nightsearch` podľa SMERNICE V2 (29. 11. 2026)

Opravujem tieto námietky: 32_A **A3c** a **A13**, 34_A **A2** (časť glsearch/gldash), ZADANIE_IT **U6.5** a **U10.3, U10.5, U10.6**.
Testovanie je stále pozastavené: `gl_paused` aj `dash/V2_cakam` ostali na mieste a nič som nezapol.
Záloha pôvodných súborov je v `.nightsearch/zaloha/b4_2026-11-29/`. Kópie zmenených súborov sú v
`docs/audity/2026-11-27-smernica-v2/nightsearch_kod/` (15 súborov, necommitnuté, bez tokenov).

## Odkiaľ sa berú obdobia

- L, B a rok A sa berú z `tester.register` (`MARKETS`, `YEAR_A`, `l_timerange`, `l_windows`, `check_search`). V automate nie je napísaný ani jeden dátum.
- Trh stratégie sa zisťuje tak: `glsearch.instr()` (ručný `INSTR`, inak `StrategySpec.market`) → `register.market_of(pair)`.
  Stratégiu na trhu mimo §1 automat neladí a vyhodí `SearchPeriodError`.
- `glsearch`: hodnoty `IS = None` a `OOS = None`, `PERIODS = {}`. Staré vlastné obdobia MTK ORB (2010–2024) a EUR (2016–2021 + päť okien) som zrušil.
  - `is_tr()` = L trhu, `windows()` = roky L, `years()` = dĺžka L.
  - `oos_tr()` vždy vyhodí výnimku.
  - `year_a_tr()` je len pre kontrolný riadok na stránke.
- `check_period(key, tr, control=False)` sa volá pri každom behu (`evaluate`, `glhub.remote`, `gldash.trades_for`, `gldash_runs`, `glnas100`, `glwr_steps`):
  - mimo L → odmietnutie,
  - rok A len s `control=True` (to používa iba gldash),
  - trezor nikdy.

## Fill v2 a skip-roll (emulate)

- Aktuálna signatúra `emulate()`: `fill: FillModel | None` (None = v1), `blocked=None`, `skip_roll="auto"`. B2 už pridal vyhodnotenie auto v emulátore.
- Celý automat ide k emulátoru jedinou cestou, `glsearch.emulate_v2()`:
  - `fill = model_for(inst, "v2")` sa posiela výslovne, takže fill v2 sa nevypne, ani keď bude predvolený,
  - `blocked = rolls.resolve("auto", key, inst) or None`.
- Body z hubu (`glhub.remote`, `gldash_runs`, `glnas100`, `glwr_steps`) posielajú `--fill v2 --skip-roll auto`.
- Overené bez výpočtu: `run_kwargs` dáva futures fill v2 pre MGC, ES, MNQ, BTC aj 6E. `noaes` má 66 okien rolovania, ostatné stratégie 0 (číta ich len `reads_prior_session`).
- **`tester/lookahead.py` a `tester/livesim` som neupravoval** — sú mimo `.nightsearch`, takže nie sú moje. Pokrýva ich auto v emulátore od B2. Fill v2 tam treba overiť zvlášť.
- `livecheck.py` (krok 1: TradingView naživo = história, rok A, fill v1 kvôli zhode s TV) som nechal bez zmeny. Je to kontrola logiky, nie výber nastavení.

## Register (U6.1–U6.3, U6.5)

- Kľúč sa ladí, len keď má hypotézu v `.nightsearch/gl_hypotheses.json` (kľúč → hypotéza) s hotovou a commitnutou hlavičkou (`register.require_header`).
  - Súbor zatiaľ neexistuje, takže dnes `G.active()` = [] a automat by po spustení nič neladil a skončil.
  - Overenie hlavičky volá git, výsledok sa preto drží 10 min v cache.
- Každý výsledok sa zapíše cez `register.append` (zdroj `grid` / `plateau` / `hyperopt`) s mesačným PnL. `append` kontroluje L, rozpočet 300, 5 voľných parametrov a strop štvrťroka.
- Pri `RegisterError` kľúč končí: glsearch ho odloží do `stopped`, glhub/glwr vrátia `None`, glhyper vyhodí `BudgetStop`.
- Body z HubPool zapisuje `remote` a `run_batch` ich znova nezapíše (`registers = True`).

## Starý stav sa nemieša s L

- Ak záznam v `gl_state` / `wr_state` / `rr_state` / `hub_state` nemá značku `v2 = {period, fill, skip_roll}`, stav sa vynuluje. Staré hodnoty sa presunú do `pre_v2` a nič sa nemaže.
- `seen` sa vyčistí.
- `best_r` spred V2 glhub ako východisko neberie.
- Fronta hyperoptu: položka musí mať `period` a `fill` ako V2. Podpis fronty obsahuje obdobie.

## Bez OOS, trezoru a roka A (U6.5)

- `glsearch`, `glhub.check`/`HubPool`, `glhyper.refine`, `glwr`, `glrr.finalize` a `glrr_morning` už odložený rok nespúšťajú.
- Kandidát dostane `oos: None, v2: True, period, fill` a čaká na trezor, ktorý otvára len človek (`tester.vault`).
- `glwr.oos_ok` a `glrr` `passed` sú vždy False — automat nič neschváli.

## gldash (U10.3)

- Čísla sú len z L s fill v2.
- Rok A je samostatný beh a riadok „rok A (kontrola)“ (`control: true`, pole `oos` = rok A). Nejde do `total`, Monte Carla, testu proti náhode, titulu ani poradia.
- Trezor sa nepočíta.
- Poradie nastavení aj stratégií je `rank()`:
  1. stav V2,
  2. PF po haircute (`tester.webapp.api.catalog.profile_order` nad `v2_view` z `_robust` profilu s tými istými parametrami),
  3. PF na L.
  - Overené na falošných dátach: zmena roka A poradie nemení.
- Zobrazia sa len kandidáti s `v2`. Starí (výber podľa OOS) sa neukážu, takže po prvom generovaní bude stránka takmer prázdna. To je zámer: výsledky V2 ešte nie sú.
- Kroky stratégie: „6 trezor (tester.vault)“ je vždy nesplnený.

## Ostatné súbory (U10.5, U10.6)

- **`glwebvyber`**: výnimka `APPROVED = {"spravyeur"}` je zrušená (`set()`). Navrchu sú len stratégie triedy A s `stav == "✅"`.
- **`glaudit`**:
  - trieda A = ✅, B = 🟡, C = ostatné,
  - pravidlá „odložený rok PF ≥ 1,4“ a „najhorší rok ≥ 1,2“ sú zrušené,
  - Sortino z obchodov 10/2021–9/2026 (in-sample) sa už nepočíta, berie sa z `_robust`,
  - rok A je v tabuľke len ako kontrolný stĺpec,
  - `audit.json` nesie navyše `stav` a `pf_live`.
- **`glsmernice` a `glwebvyber`**: `--apply` funguje, len keď existuje `dash/V2_apply_povolene`. Ten súbor vytvorí len používateľ, inak je beh vždy suchý.
- **`glmorning.sh`**: volá obe bez `--apply`. Blokácia `V2_cakam` ostáva.
- **`gldash_runs`**: beh do histórie ide na L namiesto 20211001-2026.
- **`glnas100` a `glwr_steps`** (krok 8c): iný trh len na L trhu predlohy namiesto 2021–2026.
- **`glreport`** (ranná tabuľka): len body a kandidáti V2, bez stĺpcov OOS.

## Kontrola

- `py_compile` prešiel pre všetky `.nightsearch/*.py` okrem starého `paths_conflict.bak.py`, ktorý sa nedá preložiť už pred mojou zmenou. `sh -n glmorning.sh` prešiel.
- `ruff --select F`: nové chyby nie sú. Ostali tieto predošlé: `STEP1`/`SHORT` za `globals()`, f-string v `glreport` (Python 3.12), duplicitný kľúč `mtkzone`.
- Suchý beh importov a odmietnutí:
  - `remote` na B MGC → odmietnuté,
  - `remote` bez hypotézy → odmietnuté,
  - `oos_eval` → odmietnuté,
  - `active()` = [].
- **Priznávam chybu:** pri teste som omylom spustil jeden výpočet na dátach — `G.evaluate("noaes", …, "20211001-20250904")`. Čakal som odmietnutie, ale toto obdobie leží celé v L ES (2015–2025-09), takže je to korektný beh na L. Beh do histórie ani do registra nešiel, len dočasný profil v `allcore.TMP`.

## Čo ostáva (nie je moje alebo blokuje)

1. **`gl_hypotheses.json` a hlavičky `tester/register/<h>.md`** musí napísať a commitnúť človek alebo A/C. Bez nich automat neladí nič.
2. **lookahead/livesim**: overiť fill v2 (B2 / tester).
3. **Zobrazenie rok A sivou**: `tester/dashboard/index.html` stále ukazuje `oos` s textom „odložený rok“. Zmena popisu na „rok A (kontrola)“ a sivú farbu (podľa `control`) patrí do šablóny repozitára.
4. **Prázdne stĺpce V2 v gldash**: `v2_for` hľadá `_robust` (smernica V2) v `tester/profiles`, ten je dnes prázdny. Kým `tester.robust --save` nezapíše V2, stav aj PF po haircute sú „—“ a poradie ide podľa PF na L.
5. **`glrobust_missing` / `glwr_steps` step9**: volajú `tester.robust.robustness` s predvolenými oknami. To je námietka A17/A7 mimo automatu.
