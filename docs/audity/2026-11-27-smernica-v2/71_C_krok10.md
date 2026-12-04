# 71_C — Krok 10, kolo 2: kontrola opráv B (70_B) k 68_C

*4. 12. 2026, agent C. Kontroloval som čítaním kódu, behom `ruff` a pytest, príkazmi `plan` a `headers` bez zápisu
a skúškou `emulate_windows` naostro na krátkych oknách vnútri L. Nič som nemenil ani nezapísal: `git status` mal pred
kontrolou aj po nej rovnaký odtlačok (md5 773cf571…).*

## Verdikt: commit **ÁNO**
Do commitu nepatrí `tester/audit.json` (zmenil ho ranný automat o 05:30, nie B). `noa-clanok.jsonl` a beh
`20261204-113718-11bb06` idú do samostatného commitu.

## C1–C10
| # | stav | overenie |
|---|---|---|
| C1 | ✅ | `run_step1` posiela do parity `b − 1` deň. Parita tak končí posledným dňom L, rok A ani trezor sa nečítajú. Overuje to test pre MGC, ES, 6E aj MNQ. |
| C2 | ✅ | `check_krok10` odmieta **pred behom** na všetkých cestách: `check_run_request` (webapp, API, hub), `cli run` (pred vetvou trezoru, roka A aj 8c, s konfiguráciou), plató V2, WF (pri `## Krok 10` len pevný režim, `--param` zakázaný, profil musí byť v hlavičke, a to ešte pred `lock_wf`) a `tester.robust` (pred načítaním dát). Poistka v `append_event`: `robust`, `step1` a `wf_result` sa zapíšu len s `config_id` z hlavičky, `wf_result` len s `fixed`, a legacy-* bez hlavičky nedostane `robust` ani `step1`. Hyperopt automatu ide cez `cli run --source hyperopt`, takže je tiež pokrytý. |
| C3 | ✅ | `gates(krok10=)` prepína brány podľa `context()["krok10"]`. Legacy N v bežnej hypotéze ostáva pri pôvodnej bráne; `test_overfit.py` je zhodný s HEAD. Strop legacy 🟡 a prednosť ❌ a ⚠ platia ďalej. |
| C4 | ✅ | Nový príkaz `legacy_gate verdict … (--status \| --clear)`. `verdicts --apply` preskočí kľúč, ktorý už verdikt má, takže zrušenie ⚠ po T1 sa ďalším `--apply` nevráti. Na poradí T1/T4b voči `--apply` preto nezáleží. |
| C5 | ✅ | Hlavička `legacy-spravy` má text výnimky, prejde `header_problems` a `few_trades` = True. |
| C6 | ✅ | `krok10_profily.json`: zdroj `4929f9510^`. Overené skriptom pre všetkých 41 profilov: sha256 blobu v gite aj fixture sedí, parametre a `_instrument`/`_timeframe` sú zhodné, množina kľúčov = `strategies` z webapp_vyber. `spravyeurnet` ukazuje na 6E profil a plán ho vyradí pre kalendár. |
| C7 | poznámka | N `legacy-spravy` 126 ostáva podhodnotené. Pred trezorom alebo C treba zapísať `register legacy` s odhadom N. Pre krok 10 to neblokuje. |
| C8 | ✅ | `audit.json` B nemenil. |
| C9 | ⚠ | Prenos výsledku medzi procesmi je otestovaný. Naostro nebežal: dymová skúška ide ako prvý krok spustenia. |
| C10 | ✅ | Ak krok 1 neprejde, správa ho vypíše v samostatnom bloku „KROK 1 NEPREŠIEL“ a stav je ⏳. |

## T1 a T4b
- Príkazy `legacy_gate t1` a `legacy_gate t4b` existujú. Bez `--apply` len vypíšu výsledok, s `--apply` zapíšu
  verdikty.
- **Overené naostro na krátkych oknách vnútri L.** Výsledky T sa tým neprezradia.
  - `emulate_windows` beží pri fill v2.
  - Okno mimo L (ES 2025-08/09) odmietne `check_windows`.
  - T1 MNQ prepočíta 9 polí (napr. `minImbSizePoints` 8 → 5,488, `imbMaxDistTicks` 40 → 27).
  - Profil MYM má všetky prahy v ATR, takže sa nemení nič. Je to správne.
- **Neblokujúce:**
  - „≥ 2/3 roky“ B vykladá ako ročné okno s PnL > 0. Smernica to bližšie neurčuje.
  - Tretie okno T1 má len 4 mesiace (6–9/2021).
  - Behy T1 a T4b nie sú v N rodiny, ako 68_C pripustil.

## Testy
- **`ruff check .`**: čistý.
- **pytest, 29 súborov** (register, overfit, robust, legacy_gate, WF, webapp, hub, native hyperopt, checkup, paper,
  live): **649 passed, 155 skipped, 6 failed**.
- **Mimo diffu B zlyhalo 6 testov:**
  - `test_host_pull::test_obnova_po_prerusenom_checkoute`: git autostash, výstup pullu,
  - 5 testov v `test_live_journal`: Telegram grafy, `bot.photos` prázdne.
  - B tieto súbory ani moduly nemenil a s registrom ani krokom 10 nesúvisia. Pred pushom ich treba overiť na čistom HEAD.
    Ak padajú aj tam, sú to staré chyby na samostatnú úlohu.
- **`test_legacy_gate`** (18 testov), **`test_walkforward`**, **`test_run_index`** a **`test_sweep`** (31 testov):
  prešli.

## Poradie spustenia (Mac mini, najviac 2 procesy, MacBooky nie)
```
PY=.venv/bin/python; LIST=docs/audity/2026-11-27-smernica-v2/krok10_profily.json

# 0. commit kódu kroku 10 (bez tester/audit.json), zvlášť commit noa-clanok.jsonl + beh 20261204-113718-11bb06
git add tester/legacy_gate.py tester/tests/test_legacy_gate.py tester/overfit.py tester/register.py tester/robust.py \
  tester/walkforward.py tester/webapp/cli/run.py tester/webapp/cli/sweep.py tester/tests/test_walkforward.py \
  docs/REGISTER.md docs/audity/2026-11-27-smernica-v2/POKRACOVANIE.md docs/audity/2026-11-27-smernica-v2/krok10_profily.json

# 1. verdikty §7 (51 kľúčov bez verdiktu)
$PY -m tester.legacy_gate verdicts && $PY -m tester.legacy_gate verdicts --apply

# 2. T4b a T1: najprv bez zápisu, pozrieť výsledok, potom --apply
$PY -m tester.legacy_gate t4b && $PY -m tester.legacy_gate t4b --apply
$PY -m tester.legacy_gate t1  && $PY -m tester.legacy_gate t1 --apply
git add tester/register/legacy-*.jsonl && git commit    # verdikty §7, T1, T4b

# 3. plán: 21 bez T1/T4b; -2 pri ❌ z T1 (ibsentrynet, eod), -1 pri ❌/⏳ z T4b (orb15es)
$PY -m tester.legacy_gate plan --profiles $LIST

# 4. hlavičky (legacy-spravy s výnimkou), kontrola, commit PRED behom
$PY -m tester.legacy_gate headers --profiles $LIST --write
for h in tester/register/legacy-*.md; do $PY -m tester.register check $(basename $h .md); done
git add tester/register/legacy-*.md && git commit

# 5. dymová skúška jedného profilu, potom dávka (~2–3 h)
$PY -m tester.legacy_gate run --profiles noanet=tester/tests/fixtures/profiles/_tester/SMERNICE_CS_NOA_1.json --jobs 1
$PY -m tester.legacy_gate run --profiles $LIST --jobs 2 --json /tmp/krok10.json

# 6. stav len z registra, commit registra
for h in tester/register/legacy-*.md; do $PY -m tester.overfit status $(basename $h .md) --all-configs; done
git add tester/register && git commit
```
Dymový beh noanet zapíše `step1` a `robust` do `legacy-noa`. Dávka ich zapíše znova (je to tá istá konfigurácia a
platí posledný zápis), to je v poriadku.
