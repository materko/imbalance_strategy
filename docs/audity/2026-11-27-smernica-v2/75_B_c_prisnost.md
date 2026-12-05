# 75_B — Trezor C z NinjaTradera (2A), zoznam pre C, zmena smernice, prísnosť (bod 3) — opravy k 69_A

*4. 12. 2026, agent B. Kód, testy a dokumenty. Nič som nesťahoval, nič živé som nemenil a necommitol som. Kontrola
`c_source check` naostro **nebežala**, lebo tolerancie sa majú commitnúť pred prvou kontrolou.*

## Blokéry
- **Po c_from 2026-11-27 nie sú žiadne NT minúty.**
  - Hub mimo gitu neponúka nič (`/api/livedata/files` vrátil 0 súborov).
  - Git: NT MNQ končí 2026-11-19 07:01, MES a MGC končia 2026-10-30.
  - NT teda od 19. 11. nezapisuje a C z NT je dnes prázdne (X3). Treba overiť Tradeify NT.
- **ES (MES) a MGC nemajú prekryv s Databentom** (X1). Sú len označené, nič som nesťahoval. Overiť sa dá zatiaľ len MNQ.
- **A4:** stavy automatu (`archiv_pred_V2/*_state.json`, posledný 27. 11. 09:48) nemajú žiadne obdobie ≥ 2026-11-27 a
  index behov tiež nie (A). `c_from` 2026-11-27 je zapísaný všetkým 6 trhom vo `vaults.json`.

## 2A — kód
- **`tester/c_source.py` (nový):**
  - Tolerancie `TOLERANCES` verzie `v1`, presne podľa 69_A §1.3.
  - `validate` (po seansách CME 18:00–17:00 NY, jadro 9:30–16:00 NY) a `validate_session`.
  - `clean_nt` vyhodí čiastočný prvý a posledný bar úseku a skok s návratom > 0,5 %.
  - `holes` označí seansu ako dieru, keď má jadro < 99 % alebo seansa < 95 %.
  - `blocked_windows` vráti okná bez vstupov pre emulátor (pri `prior_session` aj nasledujúcu seansu).
  - `c_minutes`: Databento, za ním NT, len keď má trh vo `vaults.json` `c_sources.ninjatrader.validated`.
  - CLI `check <TRH> [--write]` zapíše správu do `tester/register/c_source/` a zdroj do `vaults.json`.
  - `NT_SYMBOL` = MNQ, ES←MES, MGC. MT5 nie je povolený.
- **`tester/livedata._merge_candles`:** pri duplicite minúty vyhrá bar s väčším objemom (aj voči súboru). Predtým
  vyhrával prvý zápis.
- **`tester/vault.evaluate(holes_share=)`:** pri > 10 % dier je najviac ⏳.
- **`tradebot/core/paths.py`:** `C_SOURCE_DIR`.
- **Nedorobené:** napojiť `c_minutes` a `blocked_windows` do behu `cli run --vault C` (emulátor dnes číta len archív)
  a pridať `data_source`/`nt_share` do `vault_result`. Zatiaľ to nič neblokuje: C dnes nikto neotvorí (zoznam je
  prázdny a zdroj nie je overený). Kontrakt v NT udalosti (A6) tiež nie je hotový.

## Zoznam pre C (A9) a dátum vyhodnotenia (A3)
- `vaults.json` `markets.<M>.c_list` (≤ 10 kľúčov). CLI `python -m tester.register c-list <TRH> [kľúče]`.
- **k C = dĺžka zoznamu** + pozretia.
- `open_vault(..., "C")` odmietne:
  - zoznam, ktorý nie je v HEAD,
  - kľúč mimo zoznamu,
  - zdroj iný ako databento/ninjatrader alebo zdroj bez `validated`,
  - hlavičku bez `## Trezor C` / `c_eval`,
  - otvorenie pred `c_eval`.
- Okno C končí dátumom `c_eval`. Zoznam sa po prvom otvorení C nemení.
- **Zoznam som nevyplnil** (kandidáti 🟡 voltbreaknet, orb15 čakajú na používateľa).

## Smernica
Do `docs/SMERNICA_TESTOVANIA.md` som pridal nový **§12 (4. 12. 2026)** a pod úvod odkaz naň. Podpísaný text som
neprepisoval. §12 obsahuje:
- 2A s toleranciami, dierami a stavom prekryvu,
- zoznam pre C a `c_eval`,
- `skipRoll` stačí,
- sklz p75 pri ≥ 30 filloch na typ,
- krok 11 aj pre vlastné účty,
- „nič neprejde“ je platný výsledok a prahy sa po otvorení nemenia,
- nezávislosť C (diff, smernica, testy, vlastný dôkaz),
- odkaz na meranie.

README dostal riadok o nových nástrojoch a dátum „Kde sme“ 2026-12-04.

## Bod 3 — prísnosť
- **`tester/vault_power.py`:** `required_pf`, `power`, tabuľka a falošné ✅/🟡 cez skutočný `vault.evaluate` v 4
  scenároch (iid, zhluky AR(1) ρ 0,3 po 3 obchody za deň, šikmosť, tučné chvosty).
  - Tabuľka je v `docs/merania/2026-12-04-trezor-potrebny-pf.md` a sedí s A (MNQ k 164: 300 obchodov → 1,51,
    1 500 → 1,20).
- **Nález:** pri zhlukoch drží `t = min(t obchodov, t mesačné)` α len približne.
  - Pri 5 000 simuláciách: falošné ✅/🟡 pri k 1 = 3,1 % (α 2,5 %), pri k 11 = 0,5 % (α 0,23 %).
  - Ostatné scenáre sú v α (iid 2,1 %, šikmosť 1,9 %; pri k 11 šikmosť 0,32 %).
  - Pridanie HAC do minima pomôže len trochu (2,7 %).
  - **Neopravené.** Rozhodne používateľ (návrh: blokové t z týždňov alebo dlhší lag HAC). Test drží hranicu 1,5 × α
    pri k 1.
- **`tester/synth_pipeline.py`:** syntetický trh ES (15m, L 2015–9/2025, B 2010–14) so zasadenou výhodou po nízkom
  IBS. Cesta vedie cez hlavičku, 15 pokusov mriežky na L, výber víťaza na L, `open_vault B` (k0 11) a
  `vault.evaluate`, všetko v izolovanom tmp registri.
  - Hash `tester/register/` sa overuje pred aj po behu.
  - Výsledok: **s výhodou prešlo 7/10, bez výhody 0/10.**
  - Bez výhody má stratégia malý kladný sklon (PF L ~1,05). Na B jedno semeno dosiahlo t 2,62 pri t_req 2,87, nepreš­lo.
- **50 náhodných stratégií:** plán `.nightsearch/synth_null50.json` (300 konfigurácií na job), **nespustené**.
  - Hub púšťa len backtesty, preto ide cez `python -m tester.synth_pipeline run-batch <plán> --jobs 2` na Mac mini.
  - Bez emulátora je to odhadom ~20 s na job, spolu ~17 min (nie 60–80 h ako v 69_A).

## Testy
- `ruff check .` je čistý.
- `test_c_source.py` (13), `test_vault_power.py` (15, ~36 s so syntetikou), 24 súborov s vault/livedata/register
  (353 passed) a krok 10 (124 passed): všetko zelené.

## Zhrnutie (≤ 12 riadkov)
1. NT po 2026-11-27 nič nezapísal (hub 0 súborov, MNQ končí 11-19), C z NT je dnes prázdne. ES/MGC sú bez prekryvu.
2. `c_from` 2026-11-27 je zapísaný všetkým trhom. Stavy automatu po ňom nič nevideli.
3. `tester.c_source`: tolerancie v1 (commitnúť pred prvou kontrolou), kontrola po seansách, čistenie, diery,
   `c_minutes`.
4. `livedata`: úplný bar s väčším objemom vyhrá. `vault`: > 10 % dier → ⏳.
5. Zoznam pre C (≤ 10, z HEAD, k C = dĺžka) a `c_eval` v hlavičke. Zoznam je prázdny, čaká na používateľa.
6. Smernica §12 (4. 12.): nový zápis, podpísaný text ostal.
7. Tabuľka potrebného PF v `docs/merania`, sedí s MacBookom.
8. Nález: pri zhlukoch falošné ✅/🟡 ~1,2× α (k 1) až ~2× α (k 11). Rozhodne používateľ.
9. Syntetika: s výhodou 7/10, bez nej 0/10, v izolovanom registri.
10. Plán 50 náhodných je pripravený, nespustený (~17 min na Mac mini).
11. Chýba napojenie C dát do behu `--vault C` a kontrakt z NT (A6). Zatiaľ to nič neblokuje.

## Zmenené súbory
- `tester/c_source.py` (nový)
- `tester/vault_power.py` (nový)
- `tester/synth_pipeline.py` (nový)
- `tester/tests/test_c_source.py` (nový)
- `tester/tests/test_vault_power.py` (nový)
- `tester/livedata.py`
- `tester/vault.py`
- `tester/register.py`
- `tester/register/vaults.json`
- `tradebot/core/paths.py`
- `docs/SMERNICA_TESTOVANIA.md`
- `docs/merania/2026-12-04-trezor-potrebny-pf.md` (nový)
- `README.md`
- `.nightsearch/synth_null50.json` (plán, mimo gitu)
