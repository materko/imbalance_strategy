# 76_C — 2A (trezor C zo sviečok NT), zoznam C, prísnosť: nezávislá kontrola (§12.7)

*4. 12. 2026, agent C. Posudzoval som `git diff`, nové súbory a vlastné spustiteľné dôkazy. Texty 69_A a 75_B som
použil len na orientáciu. Nič som nemenil: `git status`, `vaults.json` a hash celého `tester/register/` sú pred testami
aj po nich zhodné.*

## Verdikt: commit **ÁNO**
Do commitu nepatrí `tester/audit.json` (ranný automat). Žiadny nález nie je blokujúci. Pred prvým otvorením C treba
dorobiť N2 a N3. O N6 rozhoduje používateľ.

## Overené vlastným dôkazom
- **Podpísaný text smernice sa nezmenil.**
  - Diff `SMERNICA_TESTOVANIA.md` nemá ani jeden odobratý riadok.
  - Pribudla len poznámka pod podpisom („Zmeny po podpise … §12“) a nový §12 na konci.
- **`c_from` 2026-11-27 nezmenil k ani obdobia trezorov B.**
  - `k_of` aj `vault_timerange` B pre všetkých 6 trhov sú na HEAD a v pracovnej kópii zhodné: ES 11, 6E 154, BTC 157,
    MGC 159, MNQ 164, MYM 156.
  - k C bez zoznamu = 0.
  - Obdobie medzi rokom A a `c_from` padá do zóny C (zakázané), čo je prísnejšie, nie miernejšie.
- **Zoznam C je prázdny a platí len commitnutý.**
  - `vaults.json` nemá ani `c_list`, ani `c_sources`.
  - `register c-list MNQ` vypíše None (aj HEAD None).
  - `open_vault` C číta zoznam z HEAD a odmietne:
    - kľúč mimo zoznamu,
    - neoverený zdroj,
    - zdroj MT5,
    - chýbajúci `c_eval`,
    - dátum pred `c_eval`.
- **Tolerancie NT sú v kóde** (`TOLERANCES` v1 v `tester/c_source.py`). Kontrola ešte nebežala: nie je
  `tester/register/c_source/` ani `c_sources`. Treba ich commitnúť **pred** prvou kontrolou.
- **Syntetika je izolovaná.** Pri `test_vault_power` (aj pri synth) ostal hash `tester/register/` rovnaký a
  `.git/tradebot_register_ledger.jsonl` nevznikol.
- **Zlučovanie sviečok v `livedata`** (vlastný skript na dočasnom súbore):
  - čiastočný bar (objem 10) prebije úplný (50),
  - menší alebo rovnaký objem nič neprepíše,
  - nové minúty pribudnú.
  - Testy `test_livedata`, `test_hub*` a live prešli.
- **ruff a pytest:**
  - `ruff check .` je čistý.
  - 18 súborov (c_source, vault_power, synthetic, livedata, hub ×3, register, vault, overfit, legacy_gate, walkforward,
    robust, webapp, period_guard, run_index, live): **494 passed, 1 failed**.
  - Zlyhal `test_hub::test_runner_exclusive_and_results_dir`. Samostatne prešiel 3× z 3, takže je to časovanie,
    nie táto zmena.

## Nález o zhlukoch (N6): príčina a konkrétna oprava
Vlastné meranie: `false_positive_rate`, 2000 simulácií, seed 7.

| scenár | k = 1 (α 2,5 %) | k = 11 (α 0,227 %) |
|---|---|---|
| iid | 2,20 % | 0,15 % |
| zhluky | **3,35 %** | **0,55 % (2,4 × α)** |
| šikmosť | 2,25 % | 0,25 % |
| tučné chvosty | 2,25 % | 0,20 % |

**Test to neodhalí:** meria len k = 1 a pripúšťa 1,5 × α.

**Príčina** (`tester/vault.py` r. 115–121):
- `t_hac` (Newey–West) sa počíta, ale do `t = min(t_trades, t_monthly)` **nevstupuje**,
- mesačné t (55 mesiacov) sa porovnáva s normálnym kvantilom namiesto Studentovho.
- Priamo pozorované: prechádzajú trezory s `t_hac` 2,79–2,83 < t_req 2,84.

**Návrh pre rozhodnutie používateľa:**
1. `t = min(t_trades, t_hac, t_monthly)`.
2. `t_monthly` porovnávať so Studentovým kvantilom `t.ppf(1 − 0,025/k, mesiace − 1)` (+ tá istá úprava za šikmosť).
3. Test: všetky 4 scenáre pri k = 1 **aj** k = 11, hranica `α + 2·√(α(1−α)/sims)`, sims ≥ 3000 (pomalý marker).

**Overené:** body 1 a 2 znížia zhluky na 2,7 % (k 1) a 0,33 % (k 11) pri 3000 simuláciách. To je v rámci ~1 σ od α.
iid a ostatné scenáre sa nezhoršia.

**Pozor:** oprava sprísni existujúce trezory iba tam, kde dnes rozhoduje mesačné t alebo zhluky. Je to zmena brány,
čiže nový datovaný zápis v §12 a platí len pre trezory otvorené po ňom (§12.6).

## Neblokujúce
- **N1** `c_source check --write` nevynucuje, že `c_source.py` je commitnutý (tolerancie pred kontrolou), ani „nová
  kontrola len na novom prekryve“. Opakovaný beh prepíše `c_sources`.
  - Návrh: odmietnuť `--write`, ak sa súbor líši od HEAD alebo ak `c_sources.ninjatrader` už má ten istý prekryv.
- **N2** `open_vault` C vyžaduje overený zdroj z `c_sources`, ale Databento sa tam nikdy nezapíše. Trhy len
  s Databentom (MYM, 6E, BTC, aj ES/MGC z `bento_import`) by C neotvorili.
  - Overenie zdroja sa navyše číta z pracovnej kópie, nie z HEAD.
- **N3** `c_minutes`, `holes` a `blocked_windows` nikto nevolá a `vault.evaluate(holes_share=)` sa nikde neodovzdáva.
  Beh C dnes NT sviečky ani diery nepoužije. Pred prvým C (najskôr c_eval) treba zapojiť `cli run --vault C` a
  `tester.vault`.
- **N4** `livedata`: väčší objem môže prepísať minútu aj v už pushnutom uzavretom mesiaci `data/live/`. Je to
  zriedkavé, ale zmení to commitnutý súbor.
- **N5** Tabuľka v `docs/merania/2026-12-04-trezor-potrebny-pf.md` počíta C s **k 2** (`--c-k` predvolené), hoci
  zoznam C ešte neexistuje. V nadpise to treba označiť ako predpoklad.

## Čo spustiť
```
# 1. commit (bez tester/audit.json) — TOLERANCIE MUSIA BYŤ V GITE PRED KONTROLOU
git add README.md docs/SMERNICA_TESTOVANIA.md docs/merania/2026-12-04-trezor-potrebny-pf.md tester/c_source.py \
  tester/vault_power.py tester/synth_pipeline.py tester/tests/test_c_source.py tester/tests/test_vault_power.py \
  tester/livedata.py tester/register.py tester/register/vaults.json tester/vault.py tradebot/core/paths.py && git commit
# 2. kontrola zdroja C MNQ (prekryv 2026-10-22 – 11-09, ~13 seáns), raz, rovno so zápisom; výsledok sa neladí
.venv/bin/python -m tester.c_source check MNQ --write && git add tester/register && git commit
#    MES/MGC: bez prekryvu sa nespúšťa
# 3. synth null50 (Mac mini, --jobs 2, nie MacBook): až PO rozhodnutí o N6, inak meria starú bránu
.venv/bin/python -m tester.synth_pipeline batch --n 50 --out /tmp/null50.json
.venv/bin/python -m tester.synth_pipeline run-batch /tmp/null50.json --jobs 2
```
