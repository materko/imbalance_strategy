# 41_C3 — Kontrolór C: finálna kontrola B3 (register, brány, stav, trezor, portfólio, webapp) a B4 (automat)

*30. 11. 2026. Nič v repe ani v `.nightsearch` som neupravoval (len tento zápis). Necommitnutý stav repa (git diff,
111 súborov + 5 nových netrackovaných). Nič sa nespúšťalo na dátach (žiadne ladenie, trezor, hub úloha).*

## Verdikt: **commitnúť — NIE (zatiaľ).** Po oprave C3-1 až C3-3 (rádovo hodina práce) **áno**.

Diff je jasné zlepšenie proti HEAD a väčšina námietok A je naozaj zatvorená. Commit by však zapísal do CLAUDE.md,
REGISTER.md a README tvrdenia, ktoré kód nespĺňa („analytika len na L“, „aj webapp beh na trezor sa odmietne“,
„fill v1 predvolené“). Webapp má navyše dve cesty na trezor B a rok A bez zápisu. Jedna z nich je
`/api/native/backtests`, ktorú AI_TESTING aj pamäť („Backtesty cez API repozitára“) odporúčajú ako hlavný nástroj.
Testovanie je stále zablokované (`gl_paused`, `dash/V2_cakam` sú na mieste), takže riziko je dnes malé. Commit
s nepravdivými dokumentmi však poruší pravidlo CLAUDE.md „README musí sedieť“.

## Čo som spustil

- `ruff check .`: prešlo, bez chýb.
- `python -m py_compile .nightsearch/gl*.py`: všetky prešli. `sh -n glmorning.sh`: OK.
- pytest: test_register, test_overfit, test_vault (vrátane account_risk), test_plateau, test_run_index,
  test_webapp_js, test_webapp_period_guard, test_mirror_v2_columns, test_webapp_catalog, test_webapp_live,
  test_webapp_vyber, test_webapp_audit_1109, test_hub, test_hub_http, test_hub_plugins, test_webapp,
  test_webapp_multicharts, test_robust. Výsledok: **434 prešlo, 0 zlyhalo, 0 preskočených.**
  - Poznámka: prvý beh sa zapisoval do zdieľaného súboru v scratchpade, kam písal aj iný agent, a ukázal falošné
    „5 failed“ z `test_live_journal`. Druhý beh do vlastného súboru bol čistý.
- ESLint: nebežal, na stroji nie je node. C# build (`csharp.build --force`) som nespúšťal, je mimo môjho rozsahu
  (B1). Obe sú podmienkou **pushu** (lint.yml), nie commitu.

## Nálezy

| ID | súbor:riadok | BLOKUJE | nález | čo spraviť |
|---|---|---|---|---|
| **C3-1** | `tester/webapp/api/native.py:62` (`okna = req.windows or list(REFERENCE_WINDOWS)`), bez `guard_run`/`search_problem` | **ÁNO** | `/api/native/backtests` beží bez akejkoľvek zábrany na päť referenčných okien. Pri MNQ, MYM, BTC a 6E sú okná 2022-10 až 2025-09 **celé trezor B** a 20250904-20260904 je rok A. Výsledok sa vráti klientovi bez zápisu do histórie aj do `vaults.json`, takže ide o nezaznamenané pozretie trezoru. AI_TESTING.md:307 a :324 a pamäť „use-repo-api-backtests“ ho odporúčajú ako hlavný nástroj, čiže je to najpravdepodobnejšia cesta úniku. B3 tu doplnil len `fill`/`skip_roll`. | Predvolené okná = `ho.windows_for(req.pair)`. Každé okno cez `ho.search_problem` (je to hľadanie) → 422. Test v `test_webapp_period_guard.py`. |
| **C3-2** | `tester/webapp/api/analytics_prepare.py:79` (`okna = list(req.windows or ho.REFERENCE_WINDOWS)`, `runner.submit` bez guardu); `api/analytics.py:189–399` (`fill-windows`, `missing`) | **ÁNO** (pred zrušením `V2_cakam`; pri commite stačí opraviť dokumenty, C3-3) | B3 to priznal. Závažnosť je však vyššia, než píše: nejde len o rok A, ale aj o **trezor B** štyroch trhov. Tlačidlo Analytika → Spočítať / doplniť okná zaradí do **histórie** behy na B a A bez `peek` a bez zápisu. Test `test_webapp.py:1351` to dokonca zabetónoval: od behu v roku A doplní 4 okná, z toho 3 v trezore B BTC. | Analytika na `ho.windows_for(pair)` + `guard_period` pri každom zaradení; `reference_windows` v odpovedi = okná L. Test 1351/1475 prepísať na L. Kým to nie je, v CLAUDE.md a REGISTER.md nepísať, že analytika je len na L. |
| **C3-3** | `CLAUDE.md` (V2 odrážky), `docs/REGISTER.md:22`, `README.md` „Kde sme“ | **ÁNO** (pravidlo README v tom istom commite) | **CLAUDE.md** tvrdí „checkup, analytika a hyperopt počítajú len na L“ a „aj obyčajný cli run / webapp / hub beh … sa odmietne“. Neplatí to pre C3-1, C3-2 a C3-6. **REGISTER.md:22** tvrdí to isté. **README „Kde sme (2026-11-29)“** má rozpory: (a) „Fill v2 … **Predvolené ostáva v1**, kým v2 neschváliš“ odporuje CLAUDE.md, AI_TESTING aj kódu (`parser.py:77`, `native.py:258`: v2 predvolené). (b) „rok A je sivou“ platí vo webapp katalógu, nie na stránke výsledkov (`tester/dashboard/index.html:868, 994, 1009` stále „ladenie 10/2021–9/2025, odložený rok“). (c) „Plató: `tester.plateau.v2_*`“ je zastarané, teraz `cli plateau --v2`. (d) Chýba celá dodávka B3/B4. | Dátum → 2026-11-30. Doplniť odrážku „Register a stav V2 (B3/B4)“: CFD/proxy = trh §1 (ETH = L BTC); obyčajný beh na B/A/C odmietnutý (`--vault`, `--year-a`, `--peek` = spálenie +k); `--other-market` (8c len na L); stav len z registra (`tester.overfit status`, `register sign` interaktívne); BHY s p-hodnotami registra, DSR s V[SR] skúšok; PBO a N_eff z celého radu konfigurácie; trezor: podmienky z otvorenia, mesačné t zo všetkých mesiacov, režim, neúplné roky; `register regime`, `legacy-all`; `cli plateau --v2`; portfólio všetky pracovné dni, p99, MAE z 1m; **informačná simulácia denného stopu** (mimo brán); zrkadlo pohľady `fills`/`m1`; automat len L, bez OOS, nič neschvaľuje, `--apply` len s `V2_apply_povolene`. Opraviť fill v1 → v2. Uviesť, čo ostáva (C3-1/2, analytika na L, stránka výsledkov, k0 s CFD). |
| C3-4 | `tester/webapp/api/catalog.py:93` `v2_view` | nie (vysoká) | Webapp ukáže a zoradí **✅ z ľubovoľného `_robust`** so `smernica: "V2"`. Nekontroluje `source == "register"` a stav nepreráta z registra. Stav ✅ sa teda na stránke dá dosiahnuť bez registra (ručná úprava profilu, starý skript, glaudit/glwebvyber čítajú ten istý `_robust`). Dnes nemá V2 `_robust` žiadny profil (0 súborov). | `v2_view`: bez `source == "register"` a `hypothesis` stav = None („nezmerané“). Prípadne pri načítaní katalógu zavolať `status_of_register(h, record=False)` a porovnať. |
| C3-5 | `tester/register.py:1107–1131` `context`, `overfit.status_of_register:452` | nie (vysoká, pred prvým trezorom) | Stav hypotézy nie je viazaný na jednu konfiguráciu: (1) `robust` udalosti sa **zlučujú naprieč profilmi** (`robust.update` z každej), takže plató jedného stredu a DSR iného profilu dajú spolu „prešlo“; `robust --profile A --profile B` zapíše dve udalosti a vyhrá posledná. (2) Výsledok trezoru (`vault_run` nesie len `keys`) sa neporovná s parametrami profilu z `robust`. (3) Podpis `signed` sa neviaže na neskoršie udalosti: po podpise nový `robust` s inými parametrami nechá ✅. | Udalosti `robust`/`wf_result`/`vault_run` niesť `config_id` a stav počítať len z udalostí s rovnakým `config_id`. `signed` platí len vtedy, keď `status_time` je posledná `status` udalosť a po nej nie je nový `robust`/`vault_result`/`year_a`. |
| C3-6 | `tester/hub/server.py:352` `/api/jobs` | nie | Hub prijme úlohu na ľubovoľné obdobie. Zábrana je len v klientoch (`cli run --remote`, `/api/hub/runs`, automat `check_period`). Vlastný klient s tokenom sa na trezor dostane bez zápisu. Hub stratégie nepozná, ale `settings.timerange` + `pair` vidí. Spolu s tým: `register_info.guarded` sa dá podvrhnúť (B3 priznal). | V `state.submit` pre `kind == backtest` zavolať `register.guard_run(timerange, pair)` (bez peek → 422). Aspoň zapísať do DIRECTORIES/HUB.md, že hub je zábrana len cez klientov. |
| C3-7 | `tester/robust.py:436` `--economic`, `:437` `--fee-mult`, `--windows`, `--skip-roll off` | nie | Námietka A8 („nič z prepínačov“) nie je dotiahnutá. (a) `--economic` zníži haircut na ½ N_eff prepínačom, nie z hlavičky (`header_flags(h)["economic"]`). (b) `--fee-mult 1` zmierni bránu „2× náklad“ a `record_robust` `fee_mult` neuloží. (c) `--windows` dovolí **podmnožinu** L (napríklad najlepší rok) a `status_of_register` nekontroluje, že `windows == l_windows(trh)`. (d) `skip_roll off` sa uloží, ale stav ho neodmietne. | `economic` z hlavičky. `fee_mult`, `windows` a `skip_roll` zapisovať do udalosti `robust`. `status_of_register`: pri inom ako 2×, okná ≠ celé L alebo skip-roll off → brány nezmerané (ako pri fill v1). |
| C3-8 | `tester/register.py:419` `header_flags` / `overfit.status:416` | nie (pred prvým trezorom) | Smernica §1: hypotéza odvodená zo štúdie má na trhu najviac 🟡 a trezor musí ležať mimo štúdií z hlavičky. Kód berie `from_study` len z pokusov so `source == "study"`. Časť hlavičky „Štúdie a výskumy“ (povinná) nečíta, takže hypotéza s „NASDAQ-STUDIUM“ v hlavičke môže na MNQ dostať ✅. | `header_flags` → zoznam štúdií. Ak štúdia z `STUDIES` prekrýva trezor trhu, stav najviac 🟡 (aj pri otvorení zapísať do `opened`). |
| C3-9 | `CLAUDE.archive.md:9–24` (postupy TESTER) | nie | Príkazy testera `--timerange 20250904-20260904` na BTC a „päť referenčných okien“ nový guard **odmietne**, takže návod pre testera nefunguje. Na ETH je 20240904-20250904 v trezore B BTC (ETH = L BTC). CLAUDE.md:185 („päť rokov“) ponecháva starú predstavu. | Prepísať príklady na L BTC (`tester.register periods BTC`) a päť okien na okná L. |
| C3-10 | `.nightsearch/gldash.py:138–140`, `glsearch.check_period(control=True)` | nie | Automat pri každom generovaní stránky púšťa **rok A** pre každého kandidáta mimo registra. Výsledok nejde do `year_a`, takže negatívna kontrola PF < 1,0 → ❌ sa nikdy neuplatní, len sa ukáže. Do poradia nejde, to je v poriadku. | Rok A len cez `register.record_year_a` (raz). Na stránke ukázať hodnotu z registra, nie nový beh. Inak zapísať do smernice §11, že stránka smie rok A len zobraziť. |
| C3-11 | `.nightsearch/gldash_v1.py`, `glsearch_v1.py` | nie | Staré verzie s `IS = 20211001-20250904`, `OOS = 20250904-20260904` ostali vedľa. Nič ich neimportuje (overené grep), ale ručné spustenie by ladilo na trezoroch. | Presunúť do `.nightsearch/zaloha/` (mimo gitu, bez zmazania). |
| C3-12 | `tester/webapp/static/js/live.js:1563`, `:1308` | nie | Účet so stopom **vypnutým** (`daily_stop = null`) má prázdne pole s placeholderom „predvolený −4 %“ a zoznam neukáže nič, čo navádza, že stop beží. Zadanie U1.1: „0 vypína s varovaním“. Popis predvoleného stopu je inak správny a hub (`deploy.normalize_daily_stop`, migrácia `daily_stop = ''` → predvolený) to dodrží. Docstring `normalize_daily_stop` má v príklade ešte NY 18:00. | V zozname aj formulári pri `daily_stop === null` ukázať varovanie „stop VYPNUTÝ“. |
| C3-13 | `tester/account_risk.py:253` `daily_stop_sim` | nie | **Doplnok používateľa je splnený:** simulácia je v `check()` len ako `daily_stop_info`, mimo `gates` aj `passed`, výpis je označený „informačne“. Nikto ju neimportuje (webapp, register, overfit, gl*: grep prázdny). Drobnosť: pozícia otvorená pri stope, ktorá sa zatvorí **v ďalší deň**, sa neoreže (`d in stopped` podľa dňa zatvorenia) a zisk ostane. To je optimistickejšie, než tvrdí popis „pesimisticky“. | Orezať aj pozície s `open < stop ≤ close` bez ohľadu na deň zatvorenia. |
| C3-14 | `tester/register.py:646` `monthly_by_config` | nie | Pri prekryve okien sa mesiac berie „z prvého riadku“. Pri referenčných oknách (20231001-20241001 a 20240904-20250904) je september 2024 z prvého okna len 3 dni a zvyšok mesiaca sa zahodí. PBO a N_eff sú tak mierne skreslené. V okrajovom prípade sa to týka L po rokoch (`l_windows` sa neprekrývajú, tam OK). | Spájať po dňoch (alebo mesiac = súčet z neprekrývajúcich sa častí). |
| C3-15 | `tester/register.py:260` `guard_run` (peek) | nie | `--peek` z webapp testera sa zapíše do **lokálneho** `vaults.json`. `cli push` ho necommitne, takže spálenie z iného klonu sa do k nedostane. | `cli push` má niesť aj `tester/register/vaults.json`, alebo peek posielať do hubu. |
| C3-16 | `tester/webapp/api/catalog_report.py:94–222`, `tester/paper.py:118–140` | nie | Report profilu („výkon“) a `cli paper` stále stoja na piatich oknách vrátane roka A a B (len zobrazenie starých behov). V CLAUDE.md je pravidlo „merania na rokoch L“. | Spolu s C3-2 (samostatná úloha „analytika a paper na L“). |

## Stav námietok A

**32_A:**
- **Zatvorené:**
  - A3b (CLI, `/api/runs`, `/api/hub/runs`, mriežka),
  - A5 (rad konfigurácie zo všetkých riadkov, plné mesiace; drobnosť C3-14),
  - A6 (brány krok 3/4, break-even, nulltest, robust, T2, plató; HARD/mäkké s testom ±ε; čísla dodáva robust B2,
    overené `robust.py:301–320`),
  - A9, A10 (BHY step-up proti definícii, DSR proti Bailey–López de Prado 0,9004, V[SR] zo skúšok registra),
  - A11 (poradie na serveri),
  - A12 (stĺpce z registra; detail v UI chýba, priznané),
  - A15 (starý WF bránou nie je, `from_hyperopt` ho odmieta),
  - A16, A17, A21, A22 (rozpor nahlásený), A23.
- **Čiastočne:**
  - A3a (CFD/ETH OK, ale k0 bez CFD behov nepreratané, rozhodne používateľ),
  - A8 (stav z registra, podpis interaktívny; prepínače v robust ostali, C3-7; väzba na konfiguráciu, C3-5),
  - A14 (`legacy-all` hotové, nepustené, zmrazenie necommitnuté).
- **Otvorené:** A3b vo webapp natívnom API a analytike (C3-1, C3-2), hub API (C3-6).

**34_A:**
- **Zatvorené:**
  - A4 (režim → najviac ⏳),
  - A5 (prepínače trezoru zrušené, `check_run`: obdobie, poznámka, fill v2, skip-roll, idempotentné jedno
    vyhodnotenie, k chýba → chyba; `open_vault` aj proti HEAD),
  - A6 (mesačné t zo všetkých mesiacov),
  - A11 (✅ len s trezorom ✅ + rokom A z registra + podpisom),
  - A12 (8c len na L iného trhu, bodové prahy → ⏳ podľa mena parametra; heuristika),
  - A13 (`cli plateau --v2`, neplatný sused vypadne),
  - A14 (±ε, Newey–West proti numpy na AR(1)),
  - A15.
- **Čiastočne:**
  - A7 (všetky pracovné dni, p99, MAE z 1m len cez API, CLI nenačíta 1m),
  - A16 (dokumenty: pozri C3-3, C3-9).

**Doplnky používateľa:**
- Simulácia denného stopu: **OK** (C3-13 drobnosť).
- Popis predvoleného stopu v live.js/index.html: **OK** (C3-12 doplniť varovanie pri vypnutom).

**B4 (automat):**
- Ladí len na L z `tester.register`, žiadny dátum v kóde (okrem `_v1` súborov, C3-11).
- `oos_tr` vyhodí výnimku, trezor nikdy.
- Nič neschvaľuje (`glwr.oos_ok`, `glrr passed` = False, `APPROVED = set()`).
- `--apply` len s `dash/V2_apply_povolene` (súbor neexistuje, overené).
- `gl_paused` a `dash/V2_cakam` sú na mieste.
- `gl_hypotheses.json` neexistuje, takže `active()` = [] a automat by nič neladil.
- Výnimka: rok A v gldash mimo registra (C3-10).
- Ranné `glcheckup*`/`glwebcheckup.sh` idú cez `cli checkup` (L, guard).
- `glrobust_missing` volá `robustness()` bez registra (len informácia, priznané).

## Vzorce (overené čítaním)

- **Newey–West:** Bartlett 1 − k/(L+1), lag ⌊4(n/100)^(2/9)⌋, var priemeru S/n. Správne.
- **Mesačné t:** všetky kalendárne mesiace trezoru (prázdny = 0), t = min(t obchodov, t mesačné) pri ≥ 24
  mesiacoch, inak HAC. Správne.
- **BHY:** step-up s c(M) = Σ1/i a kumulatívnym minimom. Správne. Drobnosť: `register_pvalues` obsahuje aj samotnú
  testovanú konfiguráciu, takže p stratégie je v zozname dvakrát (mierne prísnejšie).
- **DSR:** SR0 = √V·((1−γ)Φ⁻¹(1−1/N) + γΦ⁻¹(1−1/(Ne))), menovateľ 1 − γ₃SR + (γ₄−1)/4·SR², γ₄ surová kurtóza
  (robust.py:71). Správne. V[SR] z mesačného Sharpe / √21 je aproximácia (zapísaná).
- **PBO CSCV:** 16 blokov mesačného PnL, C(16,8) delení, λ = logit relatívneho poradia víťaza, PBO = P(λ ≤ 0).
  Správne.

## vaults.json proti §1

- L, B a A všetkých šiestich trhov **presne** podľa tabuľky §1 (ES B 2010-06-06–2014-12-31, MGC B 2020–2022 pred L).
- `c_from` = null, takže C sa neotvorí.
- k0 B: ES 11, ostatné 154–164.
- Žiadne `opened` ani `peeks`.

Konzistentné.

## Zmeny testov

- Posunuté obdobia v test_webapp/test_hub (2026 → 2021 v L BTC) sú len nové platné obdobie pre testy formulára
  a fronty. Žiadny výsledok nezávisí od dát (falošný runner), chybu neskrývajú.
- `fill=None` v test_native_hyperopt drží paritu v1 s Python emulátorom, čo je korektné. Parita v2 je
  v test_fill_v2, ktorý sa bez pythonnet preskočí (A24 ostáva).
- **Problém:** `test_webapp.py:1351/1475` naopak potvrdzuje únik C3-2.

## Čo treba pred commitom (minimum)

1. C3-1: guard v `/api/native/backtests` + predvolené okná L + test.
2. C3-2: buď opraviť analytiku, alebo z CLAUDE.md a REGISTER.md vypustiť „analytika len na L“ a do „Kde sme“ zapísať
   ako otvorený únik (kým sa neopraví, `V2_cakam` neodstraňovať).
3. C3-3: README „Kde sme“ (dátum, fill v2 predvolený, odrážka B3/B4, čo ostáva), CLAUDE.md vety o webapp/hub.
4. `git add` netrackovaných: `docs/merania/2026-11-29-fill-v2.md`, `docs/merania/2026-11-29-v2-register-brany.md`,
   `tester/tests/test_account_guard_mono.py`, `test_mirror_v2_columns.py`, `test_webapp_period_guard.py`.
5. Pred **pushom**: ESLint (node chýba) a `csharp.build --force`.

---

## Kolo 2 — kontrola opráv B3 (37_B3, „Kolo 2“) a dokumentov C2-2, 30. 11. 2026

*Nič v repe som neupravoval. Jediná sonda bola cez TestClient na dočasnom sklade v scratchpade s falošným runnerom
(žiadne dáta, žiadny beh).*

### Spustené

- `ruff check .` prešlo.
- `py_compile .nightsearch/gl*.py` prešlo. `gl*_v1.py` už v `.nightsearch` nie sú (presunuté do `zaloha/`).
- pytest: register, overfit, vault, plateau, robust, walkforward*, webapp*, hub*, paper, native_*, checkup,
  mirror_v2_columns, history_slim. Výsledok: **515 prešlo, 0 zlyhalo, 154 preskočených** (C#/pythonnet).

### C3-1 až C3-16

| ID | stav | poznámka |
|---|---|---|
| C3-1 | **opravené** | `api/native.py:64–68`: okná `windows_for(pair)` + `search_problem`. |
| C3-2 | **opravené** | `analytics_prepare.py:81–82`, `analytics.py:190–408` (okná L, `fill-windows` cez `search_problem`). Test 1351 prepísaný na L. |
| C3-3 | **opravené** | README „Kde sme (2026-11-30)“, fill v2 predvolený, odkaz na `docs/merania/2026-11-30-fill-v2.md` (súbor existuje). Limitka za trhom je v README:225–226, AI_TESTING:299 a SMERNICA §0/§3 a sedí s `tradebot/core/fill.py:37–41, 254`. Nové tvrdenia o zábrane sú však širšie než kód (C3-17). |
| C3-4 | **opravené** | `catalog.py:83, 96`: len `source == "register"`. |
| C3-5 | **opravené** | `config_id` v udalostiach, `context(config=)`, podpis neplatí po novšom výsledku. Má test. |
| C3-6 | **opravené** | `hub/server._period_check` + `register.check_run_request`, `guarded` zrušené. Drobnosť (nie chyba): hub prijme ľubovoľný `peek_id` (`local_peeks=False`) a zapíše ho len do `hub_data/peeks.jsonl`, ktorý nič neráta do k. Je to záznam, nie únik bez zápisu. |
| C3-7 | **opravené** | `robust_problems` (fill, ×2, celé L, skip-roll), `--economic` z hlavičky. Prípad, keď chýba `fee_mult`/`window_names`, prejde (fail-open). Dnes ich robust zapisuje vždy, takže to nie je chyba. |
| C3-8 | **opravené** | Štúdie z hlavičky → najviac 🟡. |
| C3-9 | **opravené** | `CLAUDE.archive.md` na L BTC. |
| C3-10 | **opravené** | gldash rok A len z registra, `control=True` nič nepovolí. |
| C3-11 | **opravené** | — |
| C3-12 | **opravené** | „⚠ stop VYPNUTÝ“ v zozname aj vo formulári. |
| C3-13 | **opravené** | `daily_stop_sim` oreže aj pozíciu cez polnoc. Ostáva v `check()` len ako `daily_stop_info`, mimo `gates` a `passed`, a nikto ju neimportuje. |
| C3-14 | **opravené** | Mesiac z riadku s väčším pokrytím. |
| C3-15 | **opravené** | `cli push` nesie `vaults.json`. |
| C3-16 | **opravené** | `catalog_report`, `paper` na oknách L. |

### Nový nález (skutočná chyba)

**C3-17 — BLOKUJE.** Webapp má štyri ďalšie cesty, ktoré zaradia beh na trezor B, rok A alebo C do histórie bez
zápisu. `runner.submit` (`tester/webapp/runner.py:183+`) žiadnu zábranu nemá. `guard_period` / `search_problem` volajú
len jednotlivé endpointy a tieto štyri ich nevolajú:

1. **`POST /api/matrices`** (`tester/webapp/api/matrix.py:40–83`): `req.timerange` sa neoveruje. Sonda: `/api/runs`
   na BTC `20231001-20241001` (trezor B) vráti **422**, `/api/matrices` s tým istým obdobím vráti **200** a beh
   zaradí. Matica je pritom podľa smernice hľadanie a README:240 aj CLAUDE.md tvrdia „matica len na L“. CLI
   `cli matrix` kontrolu má, API nie.
2. **`POST /api/points/{run_id}/replay`** (`api/sweeps.py:236–252`): prehrá `settings` ľubovoľného behu z histórie.
   Staré behy na piatich oknách (B a A) sa tak dajú znova pustiť so súčasným kódom.
3. **`POST /api/hyperopts/{run_id}/continue`** (`api/hyperopt.py:180–205`): predĺži starý hyperopt s jeho `windows`.
   Legacy hyperopty mali päť referenčných okien, takže by išlo o **hľadanie** na trezore.
4. **`POST /api/hyperopts/{run_id}/plateau`** (`api/hyperopt.py:207–250`): susedov pustí na ladenom okne víťaza
   starého hyperoptu, ktoré môže ležať v B alebo A.

**Oprava** (najmenší zásah): zábranu dať do jedného miesta, `BacktestRunner.submit`. Hľadanie
(`settings.sweep/matrix/plateau/hyperopt`) by išlo cez `ho.search_problem(timerange, hyperopt.windows, pair)`,
obyčajný beh cez `register.check_run_request(timerange, pair, settings.get("register_info"))`. Endpointy potom
nemôžu zábranu zabudnúť. Do `test_webapp_period_guard.py` pridať po jednom teste na matrices, replay, continue
a plateau.

### Verdikt kola 2: **commitnúť — NIE, kým nie je opravené C3-17.**

Všetkých 16 nálezov kola 1 je opravených a otestovaných a dokumenty s kódom sedia (fill v2 predvolený, report
2026-11-30, limitka za trhom CFD market / futures marketable limit). C3-17 je však ten istý druh chyby ako C3-1
(nezapísaná cesta na trezor) a README/CLAUDE.md ju dnes opisujú ako zatvorenú. Po oprave C3-17 a zelenom pytest:
**áno**.

Pri commite pridať netrackované súbory:
- `docs/merania/2026-11-29-v2-register-brany.md`,
- `docs/merania/2026-11-30-fill-v2.md` (podľa git status),
- testy `test_mirror_v2_columns.py`, `test_webapp_period_guard.py`, `test_account_guard_mono.py`, `test_walkforward.py`.

Pred pushom treba ešte ESLint (node chýba) a `csharp.build --force`.

---

## Kolo 3 — kontrola B3 (37_B3, „Kolo 3“), 30. 11. 2026

*Nič v repe som neupravoval. Sondy bežali cez TestClient na dočasnom sklade v scratchpade s falošným runnerom
(`python -c exit`), bez dát a bez zápisu do `tester/register`.*

### Spustené

- `ruff check .` prešlo.
- pytest webapp*, hub*, register, robust, overfit, vault: **414 prešlo, 0 zlyhalo**.

### Čo sedí

- `period_guard` v `BacktestRunner.submit` (`tester/webapp/runner.py:145–169, 226`) pokrýva každý beh webapp:
  - hľadanie (sweep, matrix, plateau, hyperopt, hyperopt_run, checkup) ide cez `search_problem`, ostatné cez
    `check_run_request(consume=True)`,
  - sonda: `/api/matrices` na trezor B BTC → **422** (v kole 2 bolo 200), replay behu z roka A → **422**,
  - `hyperopts/{id}/continue` a `plateau` nesú značku hľadania, takže idú cez `search_problem`,
  - overenie víťaza hyperoptu (`hyperopt_job` → `self.submit`) prechádza tou istou zábranou.
- Ostatné volania výpočtov z API:
  - `/api/native/backtests` aj analytika majú L + `search_problem`,
  - nulltest analytiky počíta z behov, ktoré už prešli zábranou,
  - hub `/api/jobs` → `_period_check`,
  - agent → `runner.submit` (so značkou `hub`, pozri C3-18).
- Mimo zábrany ostávajú tri veci, ktoré nie sú backtest stratégie na trezore:
  - `api/ib.py` je štatistika trhu, nie hypotézy,
  - `diversify` → `livesim` porovnáva živé obchody (dáta livedata sa na trezor podľa §1 nepoužívajú),
  - `catalog_report` zobrazuje len okná L.
- `peek_id` je jednorazový (`consume=True`). `robust_problems` je prísnejší. `docs/HUB.md` „Obdobie výpočtu“ je
  doplnené.

### Nové nálezy (skutočné chyby)

**C3-18 — BLOKUJE.** `period_guard` sa vypne značkou `settings["hub"]` (`runner.py:162–165`, komentár „API ju
neprijme“). Agent (`tester/hub/agent.py:1211`) ju však zapisuje **natrvalo do `run.json`** behu, ktorý sa vráti do
histórie zadávateľa. `POST /api/points/{id}/replay` (`api/sweeps.py:246`, `strip_tag` maže len `KINDS` =
sweep/matrix/hyperopt_run/plateau) potom prehrá taký beh aj so značkou `hub`, a tým **bez zábrany**.

Sonda: záznam so `settings.hub` a `timerange 20231001-20241001` (trezor B BTC) → replay **200**, beh zaradený.
Rovnaký záznam bez `hub` → 422. Všetky staré behy z hubu (checkupy na piatich oknách) túto značku nesú.

Oprava:
- obísť zábranu len parametrom volania z agenta (napr. `runner.submit(..., trusted_hub=True)` alebo samostatná
  metóda), nie značkou v settings,
- `strip_tag` / replay má odstrániť aj `hub` a `register_info`,
- pridať test „replay behu z hubu na trezor → 422“.

**C3-19 — BLOKUJE (integrita trezoru „raz na hypotézu“).** Po otvorení trezoru `check_run_request` / `guard_run`
s `register_info = {"hypothesis": h, "vault": "B"}` (`register.py:311–318`) pustí **ľubovoľný počet behov
s ľubovoľnými parametrami** na obdobie trezoru. Kontroluje len, že otvorenie existuje a obdobie sedí. Cesty sú
`/api/runs` (pole `register_info` v `RunRequest`, `models.py:40`) aj hub `/api/jobs`. Žiadny z týchto behov sa
nezapíše ako `vault_run` (ten zapisuje len `cli run --vault` po dobehnutí).

`tester.vault main` (`vault.py:357`) pritom **nevyžaduje**, aby `run_id` bol `vault_run`. `check_run` overí len
obdobie, text poznámky (voľný text v API), fill v2 a skip-roll. Po otvorení sa teda dá na trezore vyskúšať N
konfigurácií, vybrať najlepšiu a tú vyhodnotiť. To je presne výber po pohľade, ktorý 8b zakazuje. `vault_result`
je nemenný až po prvom vyhodnotení, nie pred ním.

Oprava:
- beh trezoru z API/hubu prijať len s jednorazovým tokenom otvorenia (`opened[].run_token`, spotrebovaný ako
  `peek_id`),
- alebo trezor púšťať len cez `cli run --vault` a API/hub `register_info.vault` odmietnuť,
- `tester.vault` nech prijme iba `run_id`, ktorý je v udalosti `vault_run` toho otvorenia,
- test „druhý beh trezoru s inými parametrami → 422“ a „vyhodnotenie behu mimo `vault_run` → chyba“.

**Poznámka (nie blokuje):** rovnako `register_info.year_a` pustí opakované behy roka A s rôznymi parametrami bez
zápisu, pokiaľ hypotéza má hlavičku. Rok A je spálený a do registra ide len prvý `year_a`, takže je to menej
vážne. Po oprave C3-19 to treba ošetriť tým istým tokenom.

### Verdikt kola 3: **commitnúť — NIE.**

C3-17 je opravené, ale C3-18 (obchádzka značkou `hub` cez replay) a C3-19 (opakované behy trezoru po otvorení
a výber behu na vyhodnotenie) sú stále cesty na trezor bez zápisu. C3-19 navyše podkopáva pravidlo „trezor raz“.
Obe opravy sú malé (parameter namiesto značky; token otvorenia + `vault_run` v `tester.vault`). Po nich a po
zelenom pytest: **áno**. Netrackované súbory, ESLint a C# build platia ako v kole 2.

---

## Kolo 4 — kontrola B3 (37_B3, „Kolo 4“: C3-18, C3-19), 30. 11. 2026

*Nič v repe som neupravoval. Sondy bežali ako pytest súbor v scratchpade nad pomocníkmi `test_webapp_period_guard`
(`_app`, `_otvor`): dočasný register a sklad, falošný runner bez štartu, žiadne dáta.*

### Spustené

- `ruff check .` prešlo.
- pytest webapp*, hub*, register, vault, robust, overfit, history_slim, checkup, native_modes: **478 prešlo,
  0 zlyhalo** (154 preskočených, C#).

### C3-18 — opravené

- Zábranu obchádza len parameter `submit(..., trusted_hub=True)` (`runner.py:222–244`). Volá ho jediné miesto,
  `hub/agent.py:1217`.
- `batches.fresh_settings` odstráni `hub` aj `register_info` pri replay, plató aj continue (`api/sweeps.py:248`,
  `api/hyperopt.py:198, 235`, `cli/sweep.py`).
- `cli/history.py:39` (replay v CLI) nechá `strip_tag`, ale ide cez `runner.submit` bez `trusted_hub`. Značka `hub`
  tam nič neobíde a `register_info` so spotrebovaným tokenom skončí 422. Nie je to chyba.

### C3-19 — opravené

Mechanizmus:
- Token otvorenia (`open_vault` / `open_year_a`) sa spotrebuje v `submit` pod `run_id` a zapíše `vault_run` /
  `year_a_run` (`register.py:269–304`).
- Pri inej konfigurácii, bez tokenu alebo pri použitom tokene → 422.
- `tester.vault` vyhodnotí len beh z `vault_run` (`run_problems`), `record_year_a` len beh z `year_a_run`.
- Hub trezor aj rok A odmietne úplne (`server.py:233–236`). `cli run --vault/--year-a --remote` sa odmietne.

Moje sondy navyše k testom B3:

| scenár | výsledok |
|---|---|
| prehratie uloženého behu trezoru (`register_info` s tokenom) | 422 |
| druhý beh s tým istým tokenom + `peek_id` | 422 |
| rok A s tokenom trezoru | 422 |
| `--peek` na trezore po otvorení | 200, **zapísané** ako spálenie (+k) |
| vyhodnotenie toho `--peek` behu cez `tester.vault` | odmietnuté („nie je beh otvorenia“) |

Trezor aj rok A sa dajú pustiť **presne raz na konfiguráciu** a vyhodnotiť sa dá **len ten beh**. Pozretie mimo
tokenu je zapísané, zvýši k (`k_of` ho ráta aj pri vyhodnotení) a vyhodnotiť sa nedá. To zodpovedá smernici
(„pozretie = spálenie“), nie je to únik.

**Poznámka (nie chyba):** `python -m tester.register open` (`register.py:1638`) otvorí trezor bez `config_id`. Token
potom prijme akúkoľvek konfiguráciu, ale stále len raz. Väzba na konfiguráciu je plná len cez `cli run --vault`.

### Prehľad ciest na trezor B a rok A

Každá cesta skončí jedným z troch výsledkov: odmietnutie, zápis (spálenie / `vault_run` / `year_a_run`) alebo
výpočet, ktorý nie je backtestom stratégie na trezore.

- **Webapp:** každý beh ide cez `runner.submit` → `period_guard`. Sem patria `/api/runs`, sweeps, matrices, replay,
  plato, continue, hyperopt aj overenie víťaza, analytika, `fill-windows` a `/api/hub/runs`.
- **Natívne API:** `/api/native/backtests` beží na L + `search_problem`.
- **Hub:** `/api/jobs` → `_period_check`. Trezor a rok A odmietne, obyčajný beh na B, A alebo C pustí len s
  `peek_id`, ktorý zapíše do `peeks.jsonl`.
- **Agent:** `trusted_hub` len pre úlohy, ktoré prešli hubom.
- **CLI:** `cli run` aj lokálny beh idú cez `BacktestRunner`.
- **Mimo zábrany ostáva len:** IB štatistika trhu, `livesim` (živé dáta) a zobrazenie `catalog_report` (len okná L).

Nových skutočných chýb som nenašiel.

### Verdikt kola 4: **commitnúť — ÁNO.**

Pri commite:
1. Pridať netrackované súbory:
   - `docs/merania/2026-11-29-v2-register-brany.md`,
   - `docs/merania/2026-11-30-fill-v2.md`,
   - `tester/tests/test_account_guard_mono.py`, `test_mirror_v2_columns.py`, `test_walkforward.py`,
     `test_webapp_period_guard.py`.
2. Pred **pushom** spustiť ESLint (na stroji nie je node) a `python -m tradebot.adapters.csharp.build --force`.
3. `gl_paused` a `dash/V2_cakam` ostávajú, kým používateľ nerozhodne inak. Po otvorení trezoru commitnúť
   `tester/register/vaults.json` (zámok, token).
