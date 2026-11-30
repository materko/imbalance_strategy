# 2026-11-29 — SMERNICA V2: register, brány, stav, trezor, portfólio (U6–U11, opravy 32_A a 34_A)

*Zápis podľa zadania §0 („na konci každej úlohy krátky zápis“). Vývojár B3. Nič sa nespúšťalo na dátach (žiadne
ladenie, trezor, hub) — len unit testy. Podrobnosti po námietkach: `.nightsearch/kritika/37_B3_register_brany.md`.*

## Čo sa zmenilo

| oblasť | zmena | kde |
|---|---|---|
| trh a trezor | CFD a iné zdroje toho istého podkladu = trh §1 (NAS100 → MNQ, US500 → ES, DJ30 → MYM, XAU → MGC, EURUSD → 6E, BTC CFD/Coinbase → BTC), ETH len L BTC; trh mimo §1 má referenčné okná bez roka A | `tester.register.market_of`, `default_windows` |
| obyčajný beh | `cli run`, `/api/runs`, `/api/hub/runs` na trezor / rok A / C bez hypotézy odmietnuté; `--peek` (webapp sa opýta) = spálenie vo `vaults.json`, +1 do k | `register.guard_run`, `webapp/api/runs.guard_period`, `search.js postRun` |
| rok A, 8c | `cli run --hypothesis … --year-a` / `--other-market TRH` — PF z behu do registra (nemenné, 8c len na L iného trhu, bodové prahy → ⏳) | `register.record_year_a`, `record_other_market` |
| N_eff, PBO | rad konfigurácie zo všetkých jej riadkov (napr. L po rokoch), všetky kalendárne mesiace (prázdny = 0) | `register.monthly_by_config`, `full_months`, `overfit.pbo_of_register` |
| brány | krok 3 (PF < 0,95 pri ≥ 200 → ❌, < 1,15 → ⏳), kandidát krok 4, plató V2, break-even ≥ 2× náklad, test proti náhode, odolnosť krok 9, T2 legacy; SR po haircute = 0 → ❌; starý WF sa neberie | `overfit.gates`, `status`, `candidate_ok` |
| haircut, DSR | BHY s p-hodnotami ostatných skúšok registra (bez nich poradie 1 = horná hranica); DSR s V[SR] skúšok | `overfit.haircut_hl`, `bhy_adjust`, `dsr`, `trials_sr_variance` |
| stav | len z registra (`overfit status <h>`): udalosti robust / wf_result / vault_result / year_a / other_market / signed; ✅ len s trezorom ✅, rokom A a podpisom (`register sign`, interaktívne); zapíše udalosť `status`, kópia do profilu `--profile` | `overfit.status_of_register`, `profile_view` |
| trezor | podmienky (bonus, výnimka, hranice, režim) z hlavičky pri otvorení; zámok aj proti HEAD; vyhodnotenie raz, len beh otvorenia (obdobie, značka, fill v2, skip-roll ≠ off), chýbajúce k = chyba; mesačné t zo všetkých mesiacov; neúplné roky pomerne; obchody bez SL nahlásené; režim nezmeraný alebo rovnaký → ⏳ | `register.open_vault`, `tester.vault` |
| iný režim | meranie ATR(14) % štvrťrokov B proti IQR L a poklesu > 15 % → riadok do hlavičky | `register regime <TRH>` |
| portfólio | všetky obchodné dni s nulami, MAE po dňoch z 1m (ak sú), p99 dennej straty ≤ 4 %, opravený kľúč `days`, členovia z WF OOS / trezoru, obchody bez SL; **len informačne** denný stop −4 % od 00:00 Praha | `tester.account_risk` |
| plató V2 | `cli plateau <id> --v2 [--hypothesis]`: susedia do registra, výsledok do udalosti robust; neplatný sused vypadne, neúspešný PF 0 | `cli/sweep._plateau_v2`, `plateau.v2_gate` |
| webapp | poradie profilov počíta server (stav → PF po haircute), UI ho len preberá; PF z titulu starej smernice a Sortino zo starého auditu sa do poradia ani karty neberú; zoradenie podľa auditu zrušené, značka auditu „V1“; stĺpce `wr`, detail (WFE, k, TP dotyky, spálenia) | `api/catalog.py`, `catalog.js`, `settings.js` |
| zrkadlo | pohľady `fills` (time_msc, order_kind, req_price, bid, ask, spread, send_*) a `m1` (spread) nad udalosťami — migrácia nič neprepisuje | `tradebot/live/store.py` |
| legacy N | `register legacy-all [--write]` z histórie + `gl_state`/`hyper_state`/`wr_state`/`rr_state` | `register.legacy_counts`, `legacy_all` |

## Ako sa to testuje

`pytest tester/tests/test_register.py test_overfit.py test_vault.py test_plateau.py test_webapp_period_guard.py
test_mirror_v2_columns.py test_webapp_catalog.py` — každá hranica ±ε (DSR, PBO, Sortino, haircut, krok 3, kandidát,
break-even, test proti náhode, T2, 8c, rok A, trezor PF/obchody/režim), BHY proti definícii, DSR proti príkladu
Bailey & López de Prado 2014 (0,9004, tolerancia 1 %), Newey–West proti nezávislej implementácii (numpy) na AR(1)
(1 %), migrácia kópie starého zrkadla, odmietnutie behu na trezore/roku A a zápis pozretia.

## Výsledok akceptácie

- Unit testy: zelené (počty v `37_B3`).
- **Neoverené:** ESLint (na stroji nie je node/npm a nič sa nesťahovalo), snímka webapp s novými stĺpcami, beh na
  jednej legacy stratégii s reportom WF (U8), legacy N zapísané do registra (`legacy-all --write` nepustené — číta
  1 GB `gl_state.json`), akceptácia zrkadla na deme (10 fillov, `time_msc` ≤ 1 s).

## Kolo 2 (30. 11., nálezy 41_C3)

Natívne API a analytika webapp len na L (422 na trezor / rok A), hub overuje obdobie sám (`register_info` sa neberie
na slovo, pozretia `peek_id`), stav viazaný na konfiguráciu (`config_id`), podpis neplatí po novom výsledku, robust
berie bonus z hlavičky a nepripustí miernejší náklad / podmnožinu L / skip-roll off, štúdie z hlavičky = najviac 🟡,
webapp ukáže stav len zo `source: register`, Push nesie `vaults.json`, výkon profilu a `cli paper` na L, stránka
výsledkov rok A len z registra („rok A (kontrola)“, PF < 1,0 → ❌). Testy: 547 prešlo, 0 zlyhalo.
