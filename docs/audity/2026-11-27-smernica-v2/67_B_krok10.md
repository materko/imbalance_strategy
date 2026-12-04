# 67_B — Krok 10 (legacy brána): opravy inžiniera k 66_A

*4. 12. 2026, agent B. Kód a testy. Nič nespustené (žiadny backtest, robust ani zápis do registra), necommitnuté.*

## Blokéry (stav po oprave)
- **Používateľ musí ešte rozhodnúť:** množinu profilov (41 / 106 / 170), EOD kópie, výnimku 75 obch/rok pre SPRÁVY a
  T1/T4b pred krokom 10 (A9). Skript berie zoznam ako vstup, takže nič z toho nie je v kóde natvrdo.
- **Pred prvým `run` treba v tomto poradí:**
  1. `python -m tester.legacy_gate verdicts --apply` (zapíše §7, inak by krok 10 pustil aj ❌),
  2. `headers --write`,
  3. commit hlavičiek (`run` vyžaduje commitnutú hlavičku, `require_header`).

## A1–A10
| # | čo je urobené | kde |
|---|---|---|
| A1 | Legacy brána je presne krok 10.1: povinné `step1, step3, step3_fail, step3_years, robust, t2`; info `dsr, pbo, haircut, haircut_zero`; `na` = `candidate, plateau, walk_forward, sortino, breakeven, nulltest`. WF pri legacy je negatívny filter: zmeraný a neprešiel → `failed` → ❌, inak bez vplyvu. Najviac 🟡. | `overfit.LEGACY_*`, `gates()` |
| A2 | `step3_years`: ≥ 75 obch v každom roku L (neúplný rok pomerne). Len pri legacy, bežné hypotézy majú 75/rok v kandidátovi. Výnimka sa číta len z hlavičky (`## Výnimka` → `few_trades`), vtedy ide brána do info. Neprejdenie dá ⏳. | `overfit.years_ok`, `robust` → `extra.step3_years` |
| A3 | Nová udalosť `verdict` {key, [config_id], status ❌/⚠/⏳/„“, reason, source} (bez dôvodu a zdroja sa odmietne). Prednosť: ❌ > vypočítaný ❌ > ⚠ > strop ⏳. Platí posledný zápis pre kľúč, prázdny status ho zruší. Tabuľka §7 je v `legacy_gate.SMERNICA_7`, príkaz `legacy_gate verdicts [--apply]`. **Nezapísané.** | `register.VERDICTS`, `context()["verdict"]`, `overfit.status(verdict=)` |
| A4 | `overfit status <hyp> --config <id>` / `--all-configs` (konfigurácie z udalostí `robust` a `step1`; s `--profile` sa nekombinuje) | `overfit.main` |
| A5 | Krok 1 v dávke: `lookahead.check_strategy` a pri C# kľúči `csharp_parity.compare` (Python predloha ↔ C#; EOD → jej C# základ bez EOD) na **posledných 8 týždňoch L** (`step1_window`, poistka `zones == ["L"]`). Zapíše sa udalosť `step1` {passed, lookahead, parity}. Chyba alebo chýbajúce dáta dajú `passed None` (⏳), nie „prešlo“. Stav bez `step1` je ⏳. | `legacy_gate.run_step1` |
| A6 | `python -m tester.legacy_gate plan/headers/run --profiles <json alebo kľúč=cesta,…> [--jobs N]`. Pár a TF sú z profilu, trh z §1, CFD idú na L svojho trhu. Hypotéza je `legacy-<family_root>`. Nikdy `--save`. Overí sha256 zo zoznamu. **Nespustí sa** (ide do správy): RR < 0,5, 1m graf, profil iného trhu než `spec.market` (pasca `spravyeurnet` → MGC `profil_1`), trh mimo §1, vonkajšie dáta po začiatku L (kalendár SPRÁVY od 2021 → 6E), IBS EZ 11 (+EOD), ❌ zo smernice (len s `--include-closed`). **Príznak**: RR mimo 0,5–2,0, EOD kópia, in-sample L. Výpočet beží v `--jobs` procesoch, zápis do registra len v hlavnom. | `tester/legacy_gate.py` |
| A6b | Hlavičky `legacy-<rodina>.md` sú generované a prejdú `header_problems`. Obsahujú časť `## Krok 10` s `config_id` profilov. Register potom pri takej hypotéze odmietne grid/hyperopt/plató/WF/štúdiu aj ručný pokus s inou konfiguráciou; legacy N ide stále. Existujúcu hlavičku `headers` neprepíše, len ohlási chýbajúce konfigurácie. | `register.header_krok10`, `append()` |
| A7 | `robust` → `extra.pre_reference` = PF a počet obchodov pred 2021-10-01 (`REFERENCE_SPAN`). V pláne je príznak „čisté len pred 10/2021“, pri MGC „L celé v oknách ladenia — len informácia“. PF po rokoch L je v `windows`. | `robust.robustness`, `legacy_gate.plan_one` |
| A8 | POKRACOVANIE §2 b. 3 a §5: krok 3 zapíše až `tester.robust --hypothesis noa-clanok --strategy noanet …`. `config_id` robust = pokus = `b6e65025559477be` (**overené**). REGISTER.md doplnený o `step1`, `verdict`, `--all-configs`, `legacy_gate`. Commit `noa-clanok.jsonl` a behu necháva B na používateľa. | docs |
| A9 | Otvorené pre používateľa (blokér vyššie). Plán na A41 (bez verdiktov): 37 spustiteľných, 25 rodín. Nespustí sa nyvaesnet (RR 0,473), spravyeurnet (zlý súbor profilu), mtkorbnet a wpres (1m). Po `verdicts --apply` odpadne ďalších 18 ❌. | — |
| A10 | Neoverené (patrí C): `legacy-spravy` N 126 a mtkorb → rodina orb15 (`family_root`). | — |

## Nález navyše (opravený)
`tester.robust` načítal profil bez `_strategy` (fixtures, profily webapp) ako **ibs**: `load_profile` bez `strategy`
→ `DEFAULT_STRATEGY`. Odolnosť by tak merala inú stratégiu. Oprava:
- `robustness(strategy=)` a `--strategy`,
- CLI odmietne profil bez `_strategy`, ak `--strategy` chýba.

## Na vedomie C
- `test_csharp_parity_*` (napr. `noa`) bežia na okne 2025-09-04 – 2026-09-04, teda na **roku A**. Sú to testy parity, nie
  hodnotenie, a B ich nemenil. Krok 10 ich nepoužíva.
- Verdikt TKS ❌ je len pre `tks, tksnet, tksneteod` (MNQ). Kópie TKS na iných trhoch nechal B bez verdiktu, rozhodne
  používateľ.
- „⚠ do T1“ (IBS EZ MNQ/MYM) a „⚠ do T4b“ (orb15es) sa tiež zapisujú ako ⚠. Výsledok T1/T4b ich musí zrušiť
  verdiktom s prázdnym stavom, inak ostanú ⚠.

## Overenie
- `ruff check .` je čistý.
- pytest:
  - `test_legacy_gate.py` (10 nových) a `test_overfit.py` (legacy test dostal `step1` a roky): spolu **32 passed**,
  - 24 súborov testov, ktoré sa dotýkajú registra, overfitu, robust, webapp, hubu a WF: **629 passed, 1152 skipped**.
- `legacy_gate plan` na zozname A41 beží. `verdicts` a `headers` bez `--write` / `--apply` nič nezapísali.

## Zmenené súbory
- `tester/overfit.py`
- `tester/register.py`
- `tester/robust.py`
- `tester/legacy_gate.py` (nový)
- `tester/tests/test_legacy_gate.py` (nový)
- `tester/tests/test_overfit.py`
- `docs/audity/2026-11-27-smernica-v2/POKRACOVANIE.md`
- `docs/REGISTER.md`
