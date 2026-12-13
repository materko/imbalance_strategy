# Výskum udalostí (Quant Research Engine, Etapa 1)

- Balík `tester/research/` meria, čo trh robí po udalosti, a porovná to s kontrolnou vzorkou.
- Výskum je predstupeň SMERNICE V2 ([SMERNICA_TESTOVANIA.md](SMERNICA_TESTOVANIA.md)).
- Výskum nemení schvaľovacie kritériá, neotvára chránené dáta a stratégiu neschváli.
- Pracovný proces: hypotéza → register → udalosti → reakcia → štatistika → hlavička hypotézy → automat smernice.
- Prahy rozhodnutia sú pracovné. Pred produkčným použitím treba dodatok smernice a kontrolu A → B → C.

## Rozsah Etapy 1

| modul | súbor | stav |
|---|---|---|
| Data Guard | `guard.py` | hotové: len obdobie L (`tester.register.check_search`) |
| Integrácia registra | `registry.py`, `tester/register.py` | hotové: udalosť `research` |
| Data Quality Engine | `quality.py` | hotové |
| Feature Engine | `features.py` | hotové bez medzitrhových premenných |
| Hypothesis Engine | `hypothesis.py` | hotové bez udalostí na viacerých trhoch, zmeny režimu a signálu AOS |
| Event Scanner | `scanner.py` | hotové |
| Outcome Engine | `outcome.py` | hotové bez `barrier_outcome`, `relative_return`, `regime_transition` |
| MAE/MFE | `outcome.py` | hotové bez bariérovej analýzy |
| Baseline | `baseline.py` | hotové bez vzorky zhodnej s režimom |
| Štatistika | `stats.py` | hotové |
| Report | `report.py` | hotové; sekcie Etapy 2 sú označené |
| Akceptačné testy | `tester/tests/test_research.py` | hotové pre Etapu 1 |

Etapa 2 (bariéry, režimy, stabilita, medzitrhová analýza, náklady, oneskorenie vstupu, knižnica šablón, návrh
hlavičky) a Etapa 3 (AI agent a rozpočet výskumu) nie sú implementované.

## Príkazy

```
PY -m tester.research features                                   # katalóg premenných
PY -m tester.research quality ES                                 # kontrola kvality 1m dát v L
PY -m tester.research check tester/research/hypotheses/<id>.json # konfigurácia, commit, Data Guard
PY -m tester.research run tester/research/hypotheses/<id>.json   # experiment
PY -m tester.research experiments <id>                           # udalosti research z registra
```

## Dáta (P0)

- Výskum číta len obdobie L trhu §1 (ES, 6E, MNQ, MYM, MGC, BTC).
- Trezor B, rok A, C a roky pred L sa odmietnu s `GuardError`; rozhodnutie používateľa 13. 12. 2026.
- Riadky mimo obdobia sa zahodia hneď po čítaní ročného súboru archívu.
- To isté orezanie platí pre vlastný načítač dát (testy, pluginy).
- Horizont za koncom L je neúplné pozorovanie a do štatistiky nejde.
- Rad futures je front-month bez spätnej úpravy. Horizont cez rolovanie (±1 deň) sa vylúči.

## Register (§3.2)

- Experiment je udalosť `research` v `tester/register/<id>.jsonl`. Paralelný register nie je.
- Stavy: `started`, `done`, `failed`, `aborted`, `rejected`. Register je len na pridávanie.
- `started` nesie obdobie, verziu dát (SHA-1 súborov), verziu kódu, parametre, počet variantov a seed.
- Koniec nesie počet vykonaných variantov, rozhodnutie, dôvod a primárne p-hodnoty.
- Varianty výskumu idú do N rodiny (`register.research_variants`, `register.family_n`).
- Varianty výskumu nejdú do rozpočtu 300 ani do N pre DSR; rozhodnutie používateľa 13. 12. 2026.
- Metodické overenie väzby na N, N_family a N_eff patrí do dodatku smernice.
- ID výskumnej hypotézy má tvar `rs-<meno>`, aby sa nemiešalo s hypotézou automatu smernice.

## Konfigurácia hypotézy (P3)

- Súbor `tester/research/hypotheses/<hypothesis_id>.json` sa commitne pred prvým experimentom.
- Vzor je `rs-example-sma-cross.json`. Vzor nie je schválená hypotéza.

| pole | význam |
|---|---|
| `hypothesis_id`, `family_id` | identifikácia; rodina spája experimenty pre BHY |
| `explanation` | ekonomické alebo behaviorálne vysvetlenie |
| `event`, `event_short` | výraz udalosti; `event_short` pri `direction: both` |
| `direction` | `long`, `short`, `both`, `nondirectional` |
| `outcome` | typy výsledkov Etapy 1: `directional_return`, `absolute_return`, `future_volatility`, `target_hit`, `time_to_target`, `mean_reversion`, `continuation`, `reversal` |
| `outcome_params` | `targets_atr`, `reference` (pre `mean_reversion`), `prior_move_bars` |
| `markets`, `timeframes` | trhy §1; TF od 1m (D1 je deň v UTC podľa `tradebot.core.candles`) |
| `params` | mriežka variantov `meno -> [hodnoty]`; vo výraze `"$meno"` |
| `filters` | zoznam `{"name", "expr"}`, spája sa s udalosťou cez AND |
| `horizons`, `horizons_minutes` | horizonty v baroch a v minútach |
| `repeat` | `every`, `first`, `cooldown` (`bars`), `session_once`, `non_overlapping`, `reset` (`reset`) |
| `entry` | `next_open` (predvolené), `signal_close` (teoretické), `latency` (`latency_minutes`) |
| `baseline` | `methods`, `iterations` (≥ 100, predvolene 1000), `seed` |
| `primary_metric` | `<metrika>@<horizont>`, napríklad `net_atr@10` |
| `test` | `hac_t` alebo `block_bootstrap` |
| `min_effect` | minimálny ekonomicky relevantný efekt v jednotke primárnej metriky |
| `criteria` | `alpha`, `min_n_eff`, `power`, `bootstrap` |
| `data` | `timerange` alebo `null` (celé L) |

Výrazy:

- Uzol premennej je `{"f": "sma", "length": 50}`; `tf` berie premennú z vyššieho TF po zatvorení jej baru.
- `shift` posunie premennú o kladný počet barov dozadu. Záporný posun sa odmietne.
- Operátory podmienok: `gt`, `lt`, `ge`, `le`, `eq`, `between`, `cross_above`, `cross_below`, `rising`, `falling`, `consecutive`, `within`, `sequence`, `and`, `or`, `not`.
- Operátory hodnôt: `add`, `sub`, `mul`, `div`, `abs`, `neg`, `max`, `min`, `highest`, `lowest`, `percentile`, `zscore`, `change`, `shift`.
- Operátory s oknom majú `n`. `sequence` je „druhá podmienka teraz a prvá v predošlých `n` baroch“.
- Logika je trojhodnotová. Podmienka bez dosť histórie je neznáma a udalosť nedá.
- Vlastný operátor: `{"op": "custom", "name": "<meno>", "params": {}}` z pluginu.

## Pluginy

- Súbor `tester/research/plugins/<meno>.py` registruje premennú dekorátorom `@feature` alebo operátor `@custom`.
- Nová hypotéza s pluginom nepotrebuje zmenu jadra výskumu.
- Vzor je `plugins/inside_bar.py`.

## Výsledky a štatistika (P5 až P8)

- Horizont `h` je výstup na close baru `i + h` po signálnom bare `i`.
- Metriky: `gross_*`, `net_*` (body, ATR, USD, ticky, percentá), `abs_atr`, `cont_net_atr`, `rev_net_atr`, `fvol`.
- Náklad sú dve strany z `fill_v2.json`: poplatok s polovicou spreadu a sklz market príkazu.
- ATR je ATR(14) pri signáli.
- Kontrolné vzorky používajú tú istú funkciu metriky ako udalosti.
- HAC lag je väčší z lagu Newey–West a prekryvu horizontov. `n_eff` je efektívny počet pozorovaní.
- Efektívny počet testov je počet zhlukov mesačných radov variantov pri |ρ| > 0,5.
- BHY ide cez všetky testy experimentu (varianty × trhy × TF × horizonty) a zvlášť cez rodinu z registra.
- Rozhodnutie berie väčšiu z dvoch upravených p-hodnôt.
- DSR a PBO ostávajú v procese validácie stratégie.

## Rozhodnutie (P14, pracovné)

| stav | podmienka v Etape 1 |
|---|---|
| INVALID_DATA | kontrola kvality s chybou |
| INSUFFICIENT_SAMPLE | `n_eff` < `min_n_eff`, alebo CI nevylúči `min_effect` a `n_eff` < potrebné n pri sile testu |
| COST_SENSITIVE | pred nákladmi významné, po nákladoch nie |
| NO_EDGE_DETECTED | horná hranica CI < `min_effect`, alebo významný priemer < `min_effect` |
| UNSTABLE_EDGE | bez 1 % najlepších udalostí je priemer ≤ 0 |
| INCONCLUSIVE | ostatné; `pending_stability` = kritériá Etapy 1 splnené |
| RESEARCH_CANDIDATE | Etapa 1 ho nevydá, chýba Stability Engine |

## Výstupy

- Adresár `tester/research_runs/<experiment>/` je gitignored. Pravdou je udalosť v registri.
- Súbory: `summary.json`, `config.json`, `quality.json`, `events.csv`, `events.parquet`, `variants.csv`, `report.html`.
- HTML report má 23 sekcií §16; sekcie Etapy 2 sú označené ako nevyhodnotené.
