# 03 · Inžinier B · Opravy nálezov A1 a A2, 13. 12. 2026

Overil som každý nález prokurátorov A1 ([01_A1_data.md](01_A1_data.md)) a A2 ([02_A2_statistika.md](02_A2_statistika.md)).
Všetkých 26 nálezov sa potvrdilo. Opravil som všetky; pri A1.4 a A2.2 opisujem, čo ostáva otvorené.
Testy opráv sú v `tester/tests/test_research_audit.py` a v `tester/tests/test_research_task.py`.

## A1 · Dáta, register a úloha

| nález | oprava | test |
|---|---|---|
| A1.1 rolovanie bez `from` | `outcome.roll_windows` berie každý záznam; načítač odstráni prvý záznam (začiatok archívu). Futures dlhšie ako 100 dní bez rolovania sú chyba kvality. | `test_a1_1_…` |
| A1.2 signál pred časom informácie | signálny bar je posledný bar, ktorý sa zatvorí do vstupu (`searchsorted` vľavo, kontrola `< tf`). Beh bez `order_type` sa odmietne bez `include_non_market`. | `test_a1_2_…`, stage2 |
| A1.3 `engine.run` obíde úlohu | konfigurácia s `task` ide len s `register_extra["task"]` tej istej úlohy; inak `rejected`. | `test_a1_3_a1_5_a1_6_…` |
| A1.4 úloha nepripína pravidlá | úloha pripína `stability` (celý blok), `baseline.seed` a voliteľne `family_id` a `primary_metric`. Vzor úlohy ich má. | `test_task_pins_decision_rules` |
| A1.5 zmena konfigurácie medzi experimentmi | `started` zapisuje `pinned`; ďalší experiment so zmeneným pripnutým poľom sa odmietne. Skorší zápis bez `pinned` kontroluje len rodinu. | `test_a1_3_a1_5_a1_6_…` |
| A1.6 chyba načítania bez udalosti | načítanie dát je v bloku Data Guard; `OSError`, `ValueError`, `KeyError` a `RegisterError` dajú `rejected`. | `test_a1_3_a1_5_a1_6_…` |
| A1.7 rolovanie v okne zahriatia | `outcome.roll_in_warmup` vylúči udalosť s rolovaním v okne zahriatia; počet je v `scan.roll_warmup_excluded`. | `test_a1_7_…` |
| A1.8 gap cez stop | strata je `−max(stop, nepriaznivý pohyb na open baru)`; open baru vstupu je cena vstupu. Platí aj pre `ambiguous` v konzervatívnej EV. | `test_a1_8_…` |
| A1.9 latencia a ceny pred vstupom | `outcome.path_prices` berie high a low baru vstupu z 1m sviečok od času vstupu; používa ho MFE/MAE aj bariéra. | `test_a1_9_…` |
| A1.10 BTC vždy INVALID_DATA | kontroly seansy CME (`trading_hours`, `dst`, `missing_rth`) dajú `info` mimo CME. | `test_a1_10_…` |
| A1.11 premenná ako reťazec | `task._walk` pridá reťazec, ktorý je v `features.REGISTRY`. | `test_task_pins_decision_rules` |
| A1.12 varianty mimo N rodiny | ID `rs-` má najmenej 2 znaky mena; `handoff` odmietne meno `rs-…` a meno s existujúcim registrom. „Príbuzné hypotézy" vypíše všetky výskumné hypotézy rodiny a úlohy. | `test_a1_12_…`, `test_handoff_rules` |
| A1.13 obdobie behu signálu | obdobie behu musí byť celé v L trhu (`register.zones == ["L"]`). | `test_a1_2_…` |
| A1.14 `handoff` a `summary.json` | stav sa berie z udalosti `done` v registri; `write_draft` neprepíše návrh bez `--overwrite`. | `test_handoff_rules` |
| A1.15 verzia kódu a dát | verzia dát obsahuje `fill_v2.json` a `rolls.json` trhu; kontrola necommitnutého kódu pokrýva `tester/research`, `tradebot/core` a `tester/register.py`. | bez samostatného testu |

## A2 · Štatistika, rozhodnutie a report

| nález | oprava | test |
|---|---|---|
| A2.1 HAC pri zhlukoch | rozptyl = väčší z HAC v poradí udalostí a jadra v čase barov (páry bližšie ako horizont). Blok bootstrapu ≥ p99 počtu udalostí v okne 2h. | `test_a2_1_…` |
| A2.2 vzorky bez zhlukov | `circular_shift` je povinný v hypotéze aj v úlohe. Ostatné vzorky ostávajú bez zhlukov; hlavička `baseline.py` to opisuje. | `test_a2_2_a2_3_…` |
| A2.3 kandidát bez kontrolnej vzorky | bez zmeranej vzorky s rozdelením je stav najviac INCONCLUSIVE. | `test_a2_2_a2_3_…` |
| A2.4 triviálne p pri `abs_atr`, `fvol` | metrika je prebytok nad priemerom všetkých barov `eligible` (`centered_on`). | `test_a2_4_…` |
| A2.5 COST_SENSITIVE z falošného gross | výsledok pred nákladmi má BHY v experimente aj v rodine; rozhodnutie berie väčšiu hodnotu. | stage2 (stav), bez samostatného testu |
| A2.6 filtre proti nule | bunka sa testuje proti ostatným udalostiam (`diff`, `p_diff`, BHY `p_diff_adj`); bunka so všetkými udalosťami p nemá. Návrh filtra berie len bunku lepšiu ako zvyšok. | `test_a2_6_…` |
| A2.7 chýbajúci kontrolný násobok | `stability.rules` vždy pridá `cost_check` a `delay_check`. | `test_a2_7_…` |
| A2.8 výber variantu pri zhode | poradie: stav, plató, menšia p rozhodnutia, väčší priemer. | `test_a2_8_…` |
| A2.9 report a návrh | tabuľka vzoriek má `regime_matched`; krivky vždy kreslia najlepší variant; riadok bariér má horizont. | bez samostatného testu |
| A2.10 sila testu bez korekcie | `required_n` sa počíta po BHY pri `alpha / (m · c(m))` (`required_n_alpha`). | bez samostatného testu |
| A2.11 rodina bez `failed` | rodina berie `done` aj `failed` s p-hodnotami, každú dvojicu (hypotéza, konfigurácia) raz; aktuálna konfigurácia sa vynechá. `failed` zapisuje p-hodnoty, ak boli spočítané. | bez samostatného testu |

## Čo ostáva otvorené

- A1.4: úloha bez `family_id` a `primary_metric` ich nepripína. Hypotéza nového mena s inou rodinou je nová rodina; to je vlastnosť modelu rodín smernice.
- A2.2: p-hodnoty `random`, `hour_matched`, `vol_matched` a `regime_matched` sú pri zhlukoch príliš malé. Bránu so zhlukmi dáva len `circular_shift`.
- A2.9: návrh hlavičky stále berie stop a cieľ z MAE/MFE primárneho horizontu a bariéry z `barrier.horizon`; riadok to teraz píše.

## Kontrola

- Simulácia A2.1 (200 opakovaní, 30 zhlukov po 10 udalostiach, horizont 10, nulový efekt): podiel p < 0,05 je 0,10 so samotným HAC v poradí udalostí a 0,055 s novým rozptylom.
- `ruff check .`: bez chýb.
- `pytest tester/tests/test_research*.py tester/tests/test_register*.py tester/tests/test_zones*.py tester/tests/test_smernica*.py`: 279 testov prešlo pred doplnením posledných dvoch testov; nové testy výskumu prešli.
- Zmenené testy: ID `rs-a` → `rs-a1` (pravidlo A1.12); syntetické ES dáta dlhšie ako 100 dní dostali rolovanie 8. 12. 2016 (A1.1); `test_handoff_rules` číta stav z registra (A1.14); test rozhodnutia má vzorku `circular_shift` (A2.3).

## Odpoveď na kontrolu C ([04_C_kontrola.md](04_C_kontrola.md))

| nález C | oprava | test |
|---|---|---|
| A1.7 nie je opravené | `roll_in_warmup` kontroluje deň rolovania (skok o 00:00 UTC), začiatok okna rolovania nie. | `test_a1_7_…` |
| C.2 zamietnutie uzavrie hypotézu | `pending` počíta len zamietnutia z `task run` (`task_gate`). Priamy beh a chyba dát hypotézu neuzavrú. | `test_direct_reject_keeps_hypothesis_pending` |
| C.3 `handoff` bez úlohy | `handoff` potrebuje pole `task` v udalosti `done`. | `test_handoff_rules` |
| C.4 stĺpce `abs_atr`, `fvol` | `values(..., centered=False)` pre stĺpce udalostí; test používa prebytok. | `test_c4_…` |
| A1.4 čiastočne | hypotéza úlohy bez `primary_metric` v úlohe nesmie mať `gross_*`; vstup `signal_close` úloha neberie. | `test_task_pins_decision_rules` |
| A2.5 čiastočne | COST_SENSITIVE potrebuje `circular_shift` s p < alpha. | `test_c_a2_5_…` |

- C.5 (čas výpočtu `bar_kernel_var` a `regimes.breakdown`) neopravujem. Návrh: jadro cez kumulatívne súčty po baroch a menej bootstrapov v bunkách.
- A2.2 ostáva otvorené, ako je napísané vyššie.
- Kontrola po opravách: `ruff check .` bez chýb; 284 testov (výskum, register, zóny, smernica) prešlo; C# jadro sa preložilo.

## Odpoveď na opakovanú kontrolu C

| nález C | oprava | test |
|---|---|---|
| C.6 opakované `rejected` | `task run` kontroluje pripnuté polia sám a zapíše zamietnutie s `task_gate`. | `test_pinned_change_in_task_is_rejected_once` |
| C.7 metrika bez nákladov | smerová hypotéza úlohy bez `primary_metric` v úlohe má metriku `net_*`, `cont_net_*` alebo `rev_net_*`. | `test_task_pins_decision_rules` |

- Kontrola: `ruff check .` bez chýb; 285 testov (výskum, register, zóny, smernica) prešlo.

## Uzavretie otvorených bodov (po zápise §19)

| bod | oprava | test |
|---|---|---|
| A2.2 vzorky bez zhlukov | `random`, `hour_matched`, `vol_matched` a `regime_matched` losujú celé zhluky (odstup < horizont, najviac 20 horizontov); bunka podľa prvej udalosti zhluku. | `test_a2_2_clusters_…`, `test_a2_2_random_baseline_…` |
| C.5 čas výpočtu | `bar_kernel_var` cez kumulatívne súčty (500 000 udalostí, horizont 1440: 4,2 s → 0,015 s); bunky režimov bez bootstrapu (100 000 udalostí: 9,3 s → 1,9 s). | `test_c5_…` |

- Simulácia: 150 opakovaní, 40 zhlukov po 10 udalostiach, horizont 10, nulový efekt. Podiel p < 0,05 pri `random`
  je 0,25 so starým losovaním a 0,04 s novým; `circular_shift` 0,04.
- Text §19.7 smernice opisuje stav pred touto opravou. Zmena textu smernice čaká na súhlas používateľa.
- Kontrola: `ruff check .` bez chýb; 288 testov (výskum, register, smernica, zóny) prešlo.
