# 46_C — kontrola C (kolo 2) opráv B2 `noa-clanok`

*Kontrolór C, 1. 12. 2026. Predmet: opravy `45_B_noa_clanok.md` k nálezom `44_C_noa_clanok.md`, necommitnutý diff
v `tester/register.py`, `overfit.py`, `robust.py`, `walkforward.py`, `webapp/cli/run.py`, `parser.py`, v testoch a
v dokumentácii a hlavička `tester/register/noa-clanok.md` (HEAD `d0afe8c83`). Rozhodnutia používateľa z `43_B` sú
dané. Nič som neopravoval ani necommitoval. Sondy bežali skriptom v scratchpade, každá v novom dočasnom registri
(kópia hlavičky a `vaults.json`). `tester/register/` ostal nedotknutý, `git status` je pred sondami aj po nich rovnaký.*

## Nálezy C1–C10

| C | stav | overenie |
|---|---|---|
| C1 | **vyriešená** | Sonda na skutočnej hlavičke: T6 neprešiel → ❌. Po `robust` s 3m ostane ❌, aj s `status_of_register(config=<3m>)` ❌. Keď sa z hlavičky zmaže časť `## Publikovaná hypotéza`, príznak sa vezme zo zámku a stav je stále ❌. Ostáva vedľajší jav: N vtedy klesne na 1, lebo `published_n` sa berie len z hlavičky. Ten istý vzor má každý príznak hlavičky, preto nie je nález. Obídenie cez vrátenie súborov je v D2. |
| C2 | **vyriešená** | `open_published` pred krokom 3 odmietne („najprv krok 3“) a odmietne aj `volMult` 0,8 („jedinou konfiguráciou“). Krok 2 v CLI porovná `konfig` so zámkom. |
| C3 | **čiastočne** | Skoršie pozretie so spoločným kľúčom aj kópiu hypotézy (kľúč alebo `config_id`) zachytí, overuje sa lokálny aj HEAD `vaults.json` (test). Pozretie kľúčom predlohy `noa`, ktorá dáva tie isté obchody, však neodhalí (D5). |
| C4 | **vyriešená** | Sonda: `legacy`, `study` aj `grid` odmietne, `manual` s iným TF tiež. Ďalší ručný pokus s tou istou konfiguráciou na inom okne L prejde a N ostane 3. |
| C5 | **vyriešená** | Pravidlo 8c (iný typ trhu, PF < 1,05 → 🟡) je pred ✅ (test `test_publikovana_8c_iny_typ_trhu_pred_zelenou`). |
| C6 | **vyriešená, s výhradou** | `fixed_folds` existuje a `wf_windows("MNQ")` dá 7 kúskov, z toho učenie 3, takže 4 foldy, presne ako hlavička. IS = súčet `pnl_pct` troch kúskov učenia a ich dní, OOS = nasledujúci kúsok. WFE a podiel kladných foldov (3 zo 4) sa počítajú rovnako ako pri bežnom WF a stabilita prejde sama, lebo `knobs = ()`. Konfigurácia WF sa však neviaže na jedinú konfiguráciu hypotézy (D4) a chyba okna sa ticho počíta ako 0 (D6). |
| C7 | **vyriešená** | Text hovorí: porovnanie s `base_noa.json` ide do `docs/merania/` pred krokom 3, pri rozdiele sa hypotéza zruší. |
| C8 | **vyriešená** | Overené v `tester/archive/runs-0029.jsonl.gz`: `ef62ed` noa 5m, `volMult` 1,25, PF 1,265. `5759e7` bez `trailVwap`, PF 1,096. `da16dc` `volMult` 1,25 na 20250904-20260904, PF 1,135. |
| C9 | **čiastočne** | Cez CLI sa beh bez commitnutého zámku nepustí (`published_lock_committed`) a spálenie je v HEAD pred behom. Spotrebovaný token a výsledok sú však po behu len v pracovnom strome: vrátením dvoch súborov sa ❌ zmení na ⏳ a token sa dá použiť znova (D2). Webapp API a `BacktestRunner.submit` commit neoverujú (D3). |
| C10 | **vyriešená** | `failed`, fill v1 aj skip-roll off sa odmietnu bez zápisu (test). |

## Nové nálezy

| č. | BLOKUJE | kde | popis | návrh |
|---|---|---|---|---|
| D1 | **áno** (text) | hlavička, Postup 4 (`tester.robust --profile ZAKLAD_MNQ`); `tester/robust.py:516` (`load_profile(p)` bez stratégie) | **Krok 7 a 9 z hlavičky pobežia na IBS, nie na NOA.** `tester.robust` nemá `--strategy` a holé meno profilu sa hľadá v predvolenej stratégii `ibs`. Súbor `tradebot/strategies/ibs/configs/ZAKLAD_MNQ.json` existuje. Sonda: `--profile ZAKLAD_MNQ` → kľúč `ibs`, config `63ed1c9d…`. `--profile noanet/ZAKLAD_MNQ` → kľúč `noanet`, config `b6e65025…`, rovnaký ako krok 3. Udalosť `robust` z príkazu v hlavičke sa pre stav nikdy nezapočíta, a teda ani 8c (`params_id` sa berie z `robust`). Stav by ostal ⏳ navždy. Zlyhá to bezpečne, ale hlavička sa po commite meniť nesmie. | V Postupe 4 napísať `--profile noanet/ZAKLAD_MNQ`. V kóde (nemusí byť pred commitom): `tester.robust` má pri publikovanej hypotéze odmietnuť profil, ktorého `config_of` nie je `_sole_config`. Dnes taký beh vypíše a zapíše udalosť `status` pre cudziu konfiguráciu a pri prešlom T6 by mohol ukázať 🟡 z cudzích brán. |
| D2 | nie | `register.check_run_request` / `context`; Postup 5 | **Vrátením súborov po behu sa ❌ skryje.** Sonda: zámok „commitnutý“, beh T6, ❌, potom `vaults.json` a `noa-clanok.jsonl` späť na HEAD. Stav je ⏳ „…“ a `check_run_request` prijme druhý beh s tým istým tokenom. Spálenie ostane, lebo je v HEAD. Konfigurácia je viazaná, takže druhý beh dá ten istý výsledok, ale prvý neúspech zmizne. Viazané nie sú ani engine a poplatok. Trezor B má tú istú slabinu. | Postup: commit behu (`tester/runs/<id>`) a `jsonl` hneď po výsledku. V kóde: stav publikovanej hypotézy bez `published_result` nech sa pozrie do indexu histórie na beh s `register_info.published` tej hypotézy. Ak taký beh existuje, ❌ alebo ⚠ „beh bez výsledku“. Do zámku zapísať engine a poplatok a pri behu ich overiť. |
| D3 | nie | `tester/register.py` `check_run_request` (vetva `published`); `webapp/runner.period_guard`, `api/runs.py` | **Dvojkrokový zámok platí len v CLI.** Beh cez webapp API alebo `BacktestRunner.submit` s tokenom z lokálneho `vaults.json` prejde aj bez commitnutého zámku. Sonda: `check_run_request(consume=True)` prijme beh, hoci `published_lock_committed` = False. Potom sa dá vrátiť celý zámok so spálením a otvoriť znova. Treba na to úmysel (token z `vaults.json`). | Kontrolu `published_lock_committed` presunúť do `check_run_request` (pri `consume=True`, s `head_vaults` ako parametrom pre testy). CLI ju potom dostane tiež. |
| D4 | nie (pred krokom 6 **áno**) | `tester/walkforward.py:252-281` (pevný režim); `register.context` (`wfs` len podľa kľúča) | **Pevný WF nie je viazaný na konfiguráciu hypotézy.** Profil, TF ani nástroj sa neporovnajú s `_sole_config` a `wf_result` sa do stavu vyberá len podľa `strategy`. Sonda: `wf_result` s `tf` 3m sa započíta. WF je raz (`lock_wf`), takže omyl (iný profil alebo `--timeframe`) WF minie alebo dá bránu z inej konfigurácie. Fill v2 sa nevynúti. | V pevnom režime pred `lock_wf` overiť `config_of(strategy, INSTRUMENTS[instrument].symbol, tf, cfg.to_dict()) == _sole_config` a `fill == v2` (sonda: pre `ZAKLAD_MNQ` 5m to dnes sedí, `b6e65025…`). `config_id` zapísať do `wf_result` a pri publikovanej hypotéze filtrovať WF podľa neho. Kód sa smie doplniť po commite hlavičky. |
| D5 | nie | `open_published` (C3, prienik `keys`) | Pozretie okna T6 kľúčom predlohy `noa` (tie isté obchody ako `noanet`, parita) neodhalí. Sonda: pozretie `noa` 20250101-20250601 → `open_published(['noanet'])` prejde (k 166). | Porovnávať rodinu (`base_key` / predloha), nielen presný kľúč. Alebo odmietnuť každé pozretie trhu, ktoré prekrýva okno T6. |
| D6 | nie | `tester/walkforward.py` `fixed_folds` | Okno, ktorého beh skončí chybou (`"error" in r`), sa počíta ako 0 obchodov a 0 % (`summary_of` → {}). Chyba v kúsku učenia zníži IS, a tým zvýši WFE. | Pri chybe ktoréhokoľvek okna WF prerušiť ešte pred zápisom `wf_result`. |
| D7 | nie (text) | `docs/REGISTER.md`; hlavička r. 35-36 a 149; `POKRACOVANIE.md` | (a) Príklad T6 v `REGISTER.md` nemá `--fill v2 --skip-roll auto`, takže CLI ho odmietne (predvolené je v1). (b) „~45 % okna T6“: prekryv 20250925-20260925 s oknom je 343 z 825 dní, čo je ~42 %. (c) `--out wf_noa_clanok.json` zapíše súbor do koreňa repa, ktorý má pevný zoznam položiek (`DIRECTORIES.md`). (d) `POKRACOVANIE` končí pri `44_C`. | (a), (c) a (d) opraviť. (b) zmeniť na „~42 %“, alebo nechať, lebo nič nerozhoduje. |
| D8 | nie | `cli/run.py` (zápis `append` až po behu) | Ručný beh inej konfigurácie na L (`--hypothesis noa-clanok --set …`) sa spustí a register ho odmietne až po behu. Výsledok sa ukáže, ale do N sa nezapočíta. Ten istý vzor má aj kontrola rozpočtu. | Pri publikovanej hypotéze porovnať `konfig` s `_sole_config` ešte pred `_execute`. |

Overené bez námietky:

- `config_of` sa zhoduje na skutočnom profile. `default_params('ZAKLAD_MNQ','noanet')` dá pár `MNQ/USD` a TF 5m. `konfig` z `cli run`, `_sole_config(attempt_of_run(...))` s efektívnymi parametrami, beh `bec4c1` aj `load_profile(..., strategy='noanet')` pre WF dajú `b6e65025559477be`.
- `record_published` porovnáva `config_id` rovnakým spôsobom ako `period_guard`.
- Hub odmietne `published` (`local_peeks=False`). Webapp API aj runner idú cez `check_run_request`.
- `--published` s iným oknom, TF alebo `--set` sa odmietne.
- Vault, rok A, 8c, peek, legacy, štúdie a bežný WF s `--param` majú bez publikovanej časti pôvodnú cestu: `_is_published` je False, `n_trials` bez `published_n` a `na = []`. Potvrdzujú to existujúce testy.
- Skutočný `vaults.json` nemá na MNQ žiadne pozretie ani publikovaný zámok. `open_published` na kópii prejde a k B je 164 → 165.

## Testy a lint

- `pytest -q test_register test_overfit test_walkforward test_webapp_period_guard test_hub test_webapp`: **276 passed**,
  2 varovania (deprecation starlette/anyio). Testy po sebe nenechali artefakty.
- `ruff check .`: **All checks passed**.

## Hlavička

- `header_problems` je `[]`.
- `header_published` = {20240601-20260904, n 3, pf_min 1,10, t_min 2,0, trades_min 200}.
- `header_flags`: economic False, few_trades False, limits {}, trhy [MNQ].
- Fakty z archívu (`runs-0029`) sedia: `22c669` noa 5m 20250925-20260925 PF 1,135 / 206 obchodov, `6494ad` 1m PF 1,132 / 206.
- Behy `bec4c1` (noanet MNQ 5m L, v2, PF 1,204 / 762) a `1a84b9` (noanet ES 5m L ES, v2, PF 1,006 / 2 414) sedia.
- L ES je 20150101-20250904 a sedí s príkazom 8c.
- Blob id všetkých piatich súborov sa zhodujú s `git rev-parse HEAD:<cesta>`. `noa/config.py` aj `noa/engine.py` majú jediný commit `ba5b5c371` (2026-10-16).
- Zóny okna T6 sú [B, A], `c_from` MNQ nie je zapísané.

## Verdikt

**Nie, zatiaľ nie.** B2 vyriešilo C1, C2, C4, C5, C7, C8 a C10. C3, C6 a C9 sú čiastočne, zvyšok je v D2 až D6 a nič
z toho pred commitom hlavičky neblokuje. Blokuje len **D1**: príkaz kroku 7 a 9 v hlavičke pustí IBS a odolnosť
aj 8c by sa pre stav nikdy nezapočítali. Oprava je textová (`--profile noanet/ZAKLAD_MNQ`) a hlavička sa po commite
meniť nesmie. V tom istom kole odporúčam opraviť aj text D7. Po oprave D1 stačí C overiť len diff hlavičky a hypotéza
je pripravená na schválenie a commit. D4 (väzba pevného WF na konfiguráciu) musí byť hotové pred krokom 6. D3 a
poistku v `tester.robust` z D1 odporúčam doplniť ešte pred T6.
