# B2 — opravy po kontrole C `noa-clanok` (30. 11. – 1. 12. 2026)

*Odpoveď na `44_C_noa_clanok.md`. Rozhodnutia používateľa z `43_B` platia bez zmeny.*

| C | oprava | kde |
|---|---|---|
| C1 | Pri publikovanej hypotéze sa stav počíta pre jej **jedinú konfiguráciu z registra** (`_sole_config`, normalizovaný odtlačok `config_of`), nie pre poslednú udalosť `robust`; `published_result` sa berie bez ohľadu na konfiguráciu (T6 je raz na hypotézu), takže neúspech ostane ❌. Príznak publikovanej hypotézy z hlavičky **alebo** zo zámku vo `vaults.json`. Test: `robust` iného TF po neúspechu T6 → stále ❌. | `tester/register.py` `context`, `_is_published`, `_sole_config` |
| C2 | `open_published` vyžaduje krok 3 (aspoň jeden ručný pokus) a `config_id` = jediná konfigurácia z registra; iná (napr. `volMult` 0,8) sa odmietne. | `open_published` |
| C3 | `open_published` odmietne okno, ktoré už niekto pozrel `--peek` so spoločným kľúčom (lokálny `vaults.json` aj HEAD), a okno, ktoré má iná publikovaná hypotéza na tom istom trhu so spoločným kľúčom alebo tou istou konfiguráciou. | `open_published` |
| C4 | Publikovaná hypotéza pripustí len zdroje `manual` (jedna konfigurácia) a `wf`; `legacy`, `study`, mriežka, hyperopt aj plató sa odmietnu. | `append` |
| C5 | Vetva publikovanej hypotézy má pred ✅ to isté pravidlo 8c (iný typ trhu PF < 1,05 → 🟡) ako bežná cesta. | `tester/overfit.py` `status` |
| C6 | `tester.walkforward` bez `--param` pri publikovanej hypotéze: pevná konfigurácia profilu na kúskoch L (`fixed_folds`, bez reoptimalizácie), brány `wf_gates`; s `--param` sa odmietne, bez `--profile` tiež. Overené naostro na `orbnet` `ZAKLAD_MNQ` (4 foldy, 238 obchodov) — nie na NOA, aby sa WF NOA pred zámkom nevidel. | `tester/walkforward.py` |
| C7 | Veta o `base_noa.json`: porovnanie ide do `docs/merania/` pred krokom 3, nie do hlavičky; pri rozdiele sa `noa-clanok` pred prvým behom zruší. | hlavička |
| C8 | Doplnené susedné varianty 16./17. 10. (`ef62ed` PF 1,265, `5759e7` PF 1,096, `da16dc` PF 1,135). | hlavička |
| C9 | T6 v dvoch krokoch: prvé `--published` len otvorí zámok a spálenie a skončí; beh pustí až druhé spustenie a len so zámkom v HEAD (`published_lock_committed`, ten istý token). | `tester/webapp/cli/run.py`, `register.published_lock*` |
| C10 | `record_published` odmietne nedobehnutý beh, iné plnenie ako v2 a skip-roll off (nič nezapíše). | `record_published` |

Hlavička: WF opísaný presne (7 kúskov, učenie 3, 4 foldy, ≥ 75 % = 3 zo 4), úplné príkazy krokov 6, 7, 9 a T6.
Dokumentácia: `docs/REGISTER.md` („Publikovaná hypotéza“) a smernica §11 doplnené o dva kroky, „raz“ naprieč
hypotézami, pevný WF a zdroje.

**Testy:** `test_register` (C2, C3, C4, C10, C1 cez `status_of_register`), `test_overfit` (C5), `test_walkforward`
(pevné foldy; starý test doplnený o `published_n_of`). `test_register`, `test_overfit`, `test_walkforward`,
`test_webapp_period_guard`, `test_hub`, `test_webapp`: 276 prešlo; `ruff check .` čistý.
