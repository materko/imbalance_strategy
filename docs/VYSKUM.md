# Výskum udalostí (Quant Research Engine)

- Balík `tester/research/` meria, čo trh robí po udalosti, a porovná to s kontrolnou vzorkou.
- Výskum je predstupeň SMERNICE V2 ([SMERNICA_TESTOVANIA.md](SMERNICA_TESTOVANIA.md)).
- Výskum nemení schvaľovacie kritériá, neotvára chránené dáta a stratégiu neschváli.
- Pracovný proces: hypotéza → register → udalosti → reakcia → štatistika → hlavička hypotézy → automat smernice.
- Prahy rozhodnutia sú záväzné podľa §19 smernice (súhlas používateľa 13. 12. 2026).
- Podklad §19 je kontrola A → B → C v [audity/2026-12-13-vyskum/](audity/2026-12-13-vyskum/).
- Prvé úlohy a poučenia z nich: [prieskum/VYSKUM_ULOHY_2026-12-13.md](prieskum/VYSKUM_ULOHY_2026-12-13.md).

## Rozsah

| modul | súbor | etapa |
|---|---|---|
| Data Guard | `guard.py` | 1: len obdobie L (`tester.register.check_search`), aj pre druhý trh |
| Integrácia registra | `registry.py`, `tester/register.py` | 1: udalosť `research` |
| Data Quality Engine | `quality.py` | 1 |
| Feature Engine | `features.py` | 1; 2: režimy (`regime_*`, `stress`) a medzitrhové premenné (`xm_*`) |
| Hypothesis Engine | `hypothesis.py` | 1; 2: uzol s `market`, operátor `signal` |
| Event Scanner | `scanner.py` | 1 |
| Outcome Engine | `outcome.py` | 1; 2: `relative_return` (`rel_pct`) |
| Barrier Analysis | `barrier.py` | 2 |
| Baseline | `baseline.py` | 1; 2: `regime_matched` |
| Štatistika | `stats.py` | 1 |
| Regime Engine | `regimes.py` | 2 |
| Stability Engine | `stability.py` | 2: roky, plató, TF, náklad, oneskorenie vstupu, cena vstupu, koncentrácia |
| Cross-Market Engine | `crossmarket.py` | 2 |
| Import signálu AOS | `signals.py` | 2 |
| Knižnica šablón | `library.py` | 2: 67 šablón §15 |
| Strategy Construction Interface | `construct.py` | 2: návrh hlavičky |
| Report | `report.py` | 1 a 2: 23 sekcií §16 |
| Výskumná úloha s rozpočtom | `task.py` | 3: rozpočet, automatické experimenty, report úlohy, návrhy, prenos do registra |
| Akceptačné testy | `tester/tests/test_research.py`, `test_research_stage2.py`, `test_research_task.py` | 1 až 3 |

- AI výskumník je relácia Claude Code; kód z repozitára LLM nevolá (rozhodnutie používateľa 13. 12. 2026).
- Úloha beží lokálne cez CLI; hub sa nemení.

## Príkazy

```
PY -m tester.research features                                   # katalóg premenných
PY -m tester.research quality ES                                 # kontrola kvality 1m dát v L
PY -m tester.research check tester/research/hypotheses/<id>.json # konfigurácia, commit, Data Guard, upozornenia
PY -m tester.research run tester/research/hypotheses/<id>.json --free  # voľný experiment bez úlohy (len na pokyn používateľa)
PY -m tester.research task run <úloha>                            # experimenty úlohy s rozpočtom
PY -m tester.research experiments <id>                           # udalosti research z registra
PY -m tester.research template list [--group trend]              # šablóny knižnice
PY -m tester.research template new <šablóna> rs-<meno> --markets ES --timeframes 15m [--other MNQ] [--run <beh>]
PY -m tester.research construct <experiment> [--force]           # návrh hlavičky z kandidáta
PY -m tester.research task status <úloha>                        # rozpočet, čakajúce hypotézy, stav
PY -m tester.research task run <úloha> [--max N]                 # čakajúce hypotézy úlohy
PY -m tester.research task report <úloha>                        # report úlohy
PY -m tester.research task handoff <experiment> <hypotéza>       # doplnený návrh do tester/register/
```

- `check` a `task run` vypíšu upozornenia `hypothesis.advice`; upozornenie beh nezastaví.
- Upozornenie 1: udalosť s premennou času dňa (`hypothesis.CLOCK_FEATURES`) a kontrolná vzorka `hour_matched`.
- Upozornenie 2: `min_effect` pri primárnom horizonte chce podľa hrubého odhadu viac ako 10 000 udalostí.
- Obe pravidlá sú poučenia z úloh 13. 12. 2026 ([prieskum/VYSKUM_ULOHY_2026-12-13.md](prieskum/VYSKUM_ULOHY_2026-12-13.md)).


## Dáta (P0)

- Výskum číta len obdobie L trhu §1 (ES, 6E, MNQ, MYM, MGC, BTC).
- Trezor B, rok A, C a roky pred L sa odmietnu s `GuardError`; rozhodnutie používateľa 13. 12. 2026.
- Riadky mimo obdobia sa zahodia hneď po čítaní ročného súboru archívu.
- To isté orezanie platí pre vlastný načítač dát (testy, pluginy).
- Horizont za koncom L je neúplné pozorovanie a do štatistiky nejde.
- Rad futures je front-month bez spätnej úpravy. Horizont cez rolovanie (±1 deň) sa vylúči.
- Pole hypotézy `roll: adjust` vylúčenie zmení na prepočet. Pole chýba alebo je `exclude`: výsledok ostane ako doteraz.
- Pri `adjust` sa cena nového kontraktu v horizonte vydelí skokom `jump` z `rolls.json`.
- Kontrakt sa mení o 00:00 UTC dňa rolovania. Cena pred týmto časom je zo starého kontraktu.
- Úprava platí pre cenu výstupu, cestu (MAE, MFE, bariéry) a budúcu volatilitu.
- Rolovanie bez `jump` ostane vylúčené (`roll_h<h>`). Udalosti s úpravou spočíta `scan.roll_adjusted`.
- Stĺpec `roll_adj_h<h>` udalosti je delitel ceny výstupu. Hodnota 1 znamená horizont bez úpravy.
- Premenné pri signáli sa neupravia. Rolovanie v okne zahriatia vylúči udalosť aj pri `adjust`.
- Udalosť, ktorej okno zahriatia obsahuje deň rolovania, sa vylúči (`scan.roll_warmup_excluded`).
- Premenné predošlého dňa a týždňa (`prev_day_*`, `prev_week_*`, `day_gap`) majú pre toto vylúčenie dlhšie okno (`roll_history`).
- Okno siaha po začiatok predošlého obdobia: 2 900 minút pre deň a 14 000 minút pre týždeň.
- Zahriatie skenera a kontrolných vzoriek ostáva podľa `history`.
- Kontrola ticku berie starší jemnejší tick burzy len v jeho období (`quality.OLD_TICKS`, BTCUSDT 0,01 do 12. 5. 2022).
- Cena mimo mriežky ticku mimo tohto obdobia je chyba kvality.
- Futures dlhšie ako 100 dní bez rolovania v `rolls.json` sú chyba kvality. Kontroly seansy CME platia len pre CME.
- Verzia dát obsahuje aj `fill_v2.json` a `rolls.json` trhu. Chyba načítania dát sa zapíše ako `rejected`.
- Druhý trh (uzol s `market`, premenná `xm_*` s `other`, `outcome_params.relative_to`) prejde Data Guard so svojím L.
- Obdobie trhu s druhým trhom je prienik oboch L. Bez prieniku sa experiment odmietne a zapíše.
- `cross_market.common_calendar: true` dá všetkým trhom experimentu prienik ich období.
- Hodnota druhého trhu je close jeho posledného zatvoreného baru. Starší ako jeden bar TF je NaN.

## Register (§3.2)

- Experiment je udalosť `research` v `tester/register/<id>.jsonl`. Paralelný register nie je.
- Stavy: `started`, `done`, `failed`, `aborted`, `rejected`. Register je len na pridávanie.
- Hypotéza, ktorá sa nedá načítať (zlý JSON, kódovanie iné ako UTF-8, iný typ ako objekt, meno súboru iné ako `hypothesis_id`), sa zapíše ako `rejected` s `load_error` pod menom súboru.
  - Zapíše sa len súbor, ktorého meno má tvar ID hypotézy výskumu (`rs-…`); `config.json`, `legacy-*` ani hlavička smernice sa nezapíšu.
  - Chýbajúci súbor sa nezapíše.
- `started` nesie obdobie, verziu dát (SHA-1 súborov), verziu kódu, parametre, počet variantov a seed.
- Koniec nesie počet vykonaných variantov, rozhodnutie, dôvod a primárne p-hodnoty.
- Varianty výskumu idú do N rodiny (`register.research_variants`, `register.family_n`).
- Varianty výskumu nejdú do rozpočtu 300 ani do N pre DSR; rozhodnutie používateľa 13. 12. 2026.
- Metodické overenie väzby na N, N_family a N_eff patrí do dodatku smernice.
- ID výskumnej hypotézy má tvar `rs-<meno>`, aby sa nemiešalo s hypotézou automatu smernice.
- `<meno>` má 2 až 61 znakov `a-z`, `0-9`, `_` a `-`; začína a končí písmenom alebo číslicou.
- Prvý experiment pripne `family_id`, `test`, `min_effect`, `criteria`, `stability`, `primary_metric`, `task`,
  `entry` a kontrolné vzorky. Experiment so zmeneným pripnutým poľom sa odmietne; zmena = nová hypotéza.
  - `entry` je pripnutý od 14. 12. 2026. Prvý experiment pred týmto dátumom sa porovná s `next_open`, ktorý mali
    všetky skoršie hypotézy.
  - Vstup sa porovná s predvolenými hodnotami (`offset_atr` 0, `latency_minutes` 1); ten istý vstup zapísaný inak nie je zmena.
- Zoznamy stability sú zoznamy konečných čísel. `entry_delays` a `delay_check` sú celé čísla do 10 000 barov.
- `baseline.iterations` a `criteria.bootstrap` sú celé čísla ≥ 100, `baseline.seed` je celé číslo ≥ 0.
- `entry.latency_minutes` je číslo v (0; 1440]. Bloky `entry`, `repeat`, `baseline`, `criteria` a `stability` sú slovníky.
- `research run` a `task run` zachytia verziu kódu hneď pri štarte, pred načítaním pluginov.
- Hypotéza s poľom `task` ide len cez `task run`.

## Konfigurácia hypotézy (P3)

- Súbor `tester/research/hypotheses/<hypothesis_id>.json` sa commitne pred prvým experimentom.
- Vzor je `rs-example-sma-cross.json`. Vzor nie je schválená hypotéza.

| pole | význam |
|---|---|
| `hypothesis_id`, `family_id` | identifikácia; rodina spája experimenty pre BHY |
| `explanation` | ekonomické alebo behaviorálne vysvetlenie |
| `event`, `event_short` | výraz udalosti; `event_short` pri `direction: both` |
| `direction` | `long`, `short`, `both`, `nondirectional` |
| `outcome` | `directional_return`, `absolute_return`, `future_volatility`, `target_hit`, `time_to_target`, `mean_reversion`, `continuation`, `reversal`, `barrier_outcome`, `relative_return`, `regime_transition` |
| `outcome_params` | `targets_atr`, `reference` (pre `mean_reversion`), `prior_move_bars`, `relative_to` (pre `relative_return`) |
| `barrier` | voliteľné: `horizon` (predvolene najväčší horizont), `fav`, `adv` (mriežky v ATR) |
| `stability` | voliteľné prahy stability (predvolené hodnoty v `stability.DEFAULTS`) |
| `cross_market` | voliteľné: `common_calendar` |
| `markets`, `timeframes` | trhy §1; TF od 1m (D1 je deň v UTC podľa `tradebot.core.candles`) |
| `params` | mriežka variantov `meno -> [hodnoty]`; vo výraze `"$meno"` |
| `filters` | zoznam `{"name", "expr"}`, spája sa s udalosťou cez AND |
| `horizons`, `horizons_minutes`, `horizons_sessions` | horizonty v baroch, v minútach (minúty, ktoré TF nedelí, sa vynechajú) a v obchodných seansách: k × medián barov na obchodný deň CME v dátach trhu a TF (`features.session_length`, v `summary.json` ako `rows[].scan.session_bars`), aspoň 1 bar; najdlhší horizont určuje aj odstup pri `repeat: non_overlapping` a predvolený horizont bariér; dlhý horizont pri 1m TF zaberie veľa pamäte (matice udalosti × horizont) |
| `repeat` | `every`, `first`, `cooldown` (`bars`), `session_once`, `non_overlapping`, `reset` (`reset`) |
| `entry` | `next_open` (predvolené), `signal_close` (teoretické), `latency` (`latency_minutes`), `order` (`type` limit alebo stop, `offset_atr`, `valid_minutes`) |
| `baseline` | `methods`, `iterations` (≥ 100, predvolene 1000), `seed` |
| `primary_metric` | `<metrika>@<horizont>`, napríklad `net_atr@10` |
| `test` | `hac_t` alebo `block_bootstrap` |
| `min_effect` | minimálny ekonomicky relevantný efekt v jednotke primárnej metriky |
| `criteria` | `alpha`, `min_n_eff`, `power`, `bootstrap` |
| `data` | `timerange` alebo `null` (celé L) |
| `roll` | voliteľné: `exclude` (predvolené) alebo `adjust` (horizont cez rolovanie futures, pozri Dáta) |

Výrazy:

- Uzol premennej je `{"f": "sma", "length": 50}`; `tf` berie premennú z vyššieho TF po zatvorení jej baru.
- `shift` posunie premennú o kladný počet barov dozadu. Záporný posun sa odmietne.
- Operátory podmienok: `gt`, `lt`, `ge`, `le`, `eq`, `between`, `cross_above`, `cross_below`, `rising`, `falling`, `consecutive`, `within`, `sequence`, `and`, `or`, `not`.
- Operátory hodnôt: `add`, `sub`, `mul`, `div`, `abs`, `neg`, `max`, `min`, `highest`, `lowest`, `percentile`, `zscore`, `change`, `shift`.
- Operátory s oknom majú `n`. `sequence` je „druhá podmienka teraz a prvá v predošlých `n` baroch“.
- Logika je trojhodnotová. Podmienka bez dosť histórie je neznáma a udalosť nedá.
- Vlastný operátor: `{"op": "custom", "name": "<meno>", "params": {}}` z pluginu.
- Premenná iného trhu: `{"f": "close", "market": "MNQ"}`; medzitrhová premenná: `{"f": "xm_corr", "other": "MNQ"}`.
- Signál AOS: `{"op": "signal", "run": "<beh>", "side": "long"}`. Beh musí byť na trhu experimentu.
- Kalendárne premenné berú len kalendár známy vopred.
- `trading_day_of_month`, `trading_days_to_month_end` a `trading_days_to_holiday` počítajú sviatky NYSE z pravidiel.
- Mimoriadne zatvorenia NYSE (5. 12. 2018, 9. 1. 2025) sa ako sviatky nerátajú, lebo neboli známe vopred.
- `minutes_to_fomc` berie plán FOMC: `dates` a zrušené plánované zasadnutie `cancelled` (18. 3. 2020).
- Mimoriadne vyhlásenia FOMC (`unscheduled`, 3. 3. a 15. 3. 2020) premenná neberie.
- Okno správ fill v2 a spread berú len `dates`, teda vyhlásenia, ktoré sa konali.
  - `unscheduled` do okna správ nepatrí, aby sa výsledky behov nezmenili (rozhodnutie používateľa 14. 12. 2026).
- Signál berie len vstupy market príkazom (`include_non_market: true` vezme aj ostatné). Signálny bar je bar pred vstupom.
- Beh bez `order_type` v obchodoch potrebuje `include_non_market: true`. Obdobie behu musí byť celé v L trhu.

## Pluginy

- Súbor `tester/research/plugins/<meno>.py` registruje premennú dekorátorom `@feature` alebo operátor `@custom`.
- Nová hypotéza s pluginom nepotrebuje zmenu jadra výskumu.
- Vzor je `plugins/inside_bar.py`.

## Výsledky a štatistika (P5 až P8)

- Horizont `h` je výstup na close baru `i + h` po signálnom bare `i`.
- Metriky: `gross_*`, `net_*` (body, ATR, USD, ticky, percentá), `abs_atr`, `cont_net_atr`, `rev_net_atr`, `fvol`, `rel_pct`.
- `abs_atr` a `fvol` sú v teste prebytok nad priemerom všetkých barov s úplným horizontom (`centered_on`).
  Stĺpce udalostí majú surovú hodnotu.
- Pri vstupe s latenciou sa high a low baru vstupu berú z 1m sviečok od času vstupu.
- Náklad sú dve strany z `fill_v2.json`: poplatok s polovicou spreadu a sklz market príkazu.
- ATR je ATR(14) pri signáli.
- Kontrolné vzorky používajú tú istú funkciu metriky ako udalosti.
- HAC lag je väčší z lagu Newey–West a prekryvu horizontov. `n_eff` je efektívny počet pozorovaní.
- Rozptyl je väčší z HAC v poradí udalostí a jadra v čase barov (páry udalostí bližšie ako horizont).
- Blok bootstrapu je najmenej 99. percentil počtu udalostí v okne 2 horizontov (`bootstrap_block`).
- `baseline.methods` musí obsahovať `circular_shift`.
- `random`, `hour_matched`, `vol_matched` a `regime_matched` losujú celé zhluky udalostí (odstup < horizont,
  najviac 20 horizontov); bunka sa páruje podľa prvej udalosti zhluku (§19.7 smernice).
- Rozptyl jadrom ide cez kumulatívne súčty a bunky režimov bez bootstrapu.
- Bez zmeranej vzorky s rozdelením je stav najviac INCONCLUSIVE.
- Efektívny počet testov je počet zhlukov mesačných radov variantov pri |ρ| > 0,5.
- BHY ide cez všetky testy experimentu (varianty × trhy × TF × horizonty) a zvlášť cez rodinu z registra.
- Rozhodnutie berie väčšiu z dvoch upravených p-hodnôt. Výsledok pred nákladmi má tú istú dvojitú korekciu.
- COST_SENSITIVE potrebuje aj `circular_shift` s p < alpha.
- `required_n` počíta silu testu pri hladine `alpha / (m · c(m))` po BHY (`required_n_alpha`).
- Rodina z registra berie experimenty `done` aj `failed` s p-hodnotami, každú konfiguráciu raz.
- Pri rovnakom stave variantov rozhodne plató, potom menšia p-hodnota rozhodnutia, potom väčší priemer.
- DSR a PBO ostávajú v procese validácie stratégie.

## Bariéry, režimy, stabilita a trhy (Etapa 2)

- Bariéry: mriežka cieľa a stopu v ATR (predvolene 9 × 9) do horizontu `barrier.horizon`.
- Zásah oboch bariér v jednom bare TF rozhodnú 1m sviečky. Zásah v tej istej minúte je `ambiguous`.
- Konzervatívna EV počíta `ambiguous` ako stop, optimistická ako cieľ. Obe sú po nákladoch.
- Bar, ktorý otvorí za stopom (gap), dá stratu od open baru.
- Režimy: volatilita, trend, objem, seansa, čas od otvorenia, deň, mesiac, rok a stres; všetko známe pri signáli.
- Bunky režimov majú BHY. Filter vybraný z tabuľky je nový variant v novom experimente.
- Bunka sa testuje aj proti ostatným udalostiam (`diff`, `p_diff_adj`). Návrh filtra berie len bunku lepšiu ako zvyšok.
- Stabilita pri primárnom horizonte: priemer po rokoch, kĺzavých 12 mesiacov, long a short zvlášť.
- Náklad × 0 až 3 a break-even násobok nákladu; vstup o 0 až 5 barov neskôr; vstup na close signálu a s latenciou 1 min.
- `cost_check` je vždy v `cost_multipliers` a `delay_check` vždy v `entry_delays`.
- Plató: medián susedných variantov mriežky ≥ 0,5 × priemer variantu a všetci susedia kladní.
- Porovnanie trhov: znamienko, významné trhy a nezávislé potvrdenia podľa triedy aktív.
- ES, MNQ a MYM sú jedna trieda aktív. Ich zhoda je korelované potvrdenie.

## Rozhodnutie (P14, §19.4 smernice)

- `hypothesis.validate` a `task.validate` odmietnu prah slabší ako §19.4 (`hypothesis.THRESHOLDS`).
- Odmietnu `alpha` > 0,05, `min_n_eff` < 30, `years_min` < 2, kladných rokov < 2/3, `cost_check` < 1,5 a `delay_check` < 1.
- Odmietnu aj pomer plató < 0,5, vypnutých kladných susedov a záporný `min_effect`. Prísnejší prah prejde.
- Odmietnu prah NaN alebo nekonečno. Kontrolné vzorky musia obsahovať `circular_shift` aj `unconditional`.
- Hypotéza s jedným variantom nemá susedov, preto sa plató nehodnotí a stav RESEARCH_CANDIDATE ho nepotrebuje.

| stav | podmienka |
|---|---|
| INVALID_DATA | kontrola kvality s chybou |
| INSUFFICIENT_SAMPLE | `n_eff` < `min_n_eff`, alebo CI nevylúči `min_effect` a `n_eff` < potrebné n pri sile testu |
| COST_SENSITIVE | pred nákladmi významné, po nákladoch nie; alebo priemer pri 1,5× náklade ≤ 0 |
| NO_EDGE_DETECTED | horná hranica CI < `min_effect`, alebo významný priemer < `min_effect` |
| UNSTABLE_EDGE | bez 1 % najlepších udalostí je priemer ≤ 0; alebo neprešli roky, plató, oneskorenie o 1 bar či koncentrácia |
| INCONCLUSIVE | ostatné; `pending_stability` = stabilita sa nedá posúdiť (napríklad menej ako 2 roky) |
| RESEARCH_CANDIDATE | štatistika, kontrolné vzorky a stabilita prešli; plató bez mriežky sa nehodnotí; verzia kódu je čistý commit |

- Roky prejdú pri ≥ 2 rokoch a podiele kladných rokov ≥ 2/3.
- Verzia kódu `+dirty` alebo `unknown` zníži kandidáta na INCONCLUSIVE (§17.1, reprodukovateľnosť).
  - `+dirty` znamená necommitnutú zmenu alebo untracked súbor v `registry.CODE_PATHS`: výskum bez hypotéz a úloh, `tradebot/core`, `tester/register.py`, `tester/overfit.py`, `tester/engines.py` a kalendáre FOMC a ECB.
  - Necommitnutá hypotéza alebo úloha `+dirty` nedá.
  - Znížený variant má príznak `not_reproducible` a pri výbere experimentu ostane nad UNSTABLE_EDGE aj nad INCONCLUSIVE s čakajúcou stabilitou.
  - Proces počíta s kódom, ktorý načítal na začiatku. Verzia, ktorá bola v procese raz `+dirty`, ostane `+dirty` do konca procesu.
  - Commit, ktorý počas `task run` zmení `CODE_PATHS`, dá ďalším hypotézam `+dirty`; nový kód platí až v novom procese.
  - Chyba gitu pri čítaní HEAD alebo stavu dá `unknown`; chyba pri porovnaní commitov dá `+dirty`.
- RESEARCH_CANDIDATE stratégiu neschvaľuje. Je to podklad pre hlavičku hypotézy a automat smernice.

## Príkaz vstupu `order` (§8.2)

- Vstup `order` je limitný alebo stop príkaz zadaný po zatvorení signálneho baru.
- Úroveň príkazu je close signálneho baru ∓ `offset_atr` × ATR(14) toho baru. Obe hodnoty sú známe pri zatvorení.
- Long limit je pod close, long stop nad close. Short má úrovne naopak.
- Príkaz platí `valid_minutes` minút kalendárneho času (1 až 1440). Nenaplnený príkaz vstup nemá a udalosť sa nezaráta.
  - Víkend a sviatok sa do platnosti rátajú: piatkový signál D1 sa ani pri 1440 minútach nenaplní.
  - Plnenie neskôr ako bar `i + h` vylúči udalosť len pri horizonte `h`; množina udalostí sa preto môže líšiť podľa horizontu.
- Engine plní príkaz v prvej 1m sviečke, ktorá úroveň dosiahne.
  - Limit sa plní, až keď cena prejde cez úroveň o `pass_ticks` × tick z `fill_v2.json`, za úroveň alebo lepší open.
  - Stop sa plní pri dotyku úrovne, za úroveň alebo za horší open pri medzere.
  - Náklad a sklz sú rovnaké ako pri ostatných vstupoch (aj pri limite).
- Pri `roll: adjust` sa úroveň po prepnutí kontraktu v okne platnosti násobí skokom `jump`.
- Čas vstupu je začiatok sviečky plnenia. Open baru vstupu v ceste je cena plnenia.
- Cesta (MAE, MFE, bariéry) berie v minúte plnenia celý nepriaznivý extrém a priaznivý len close minúty alebo cenu plnenia, potom 1m sviečky po nej.
  - Pri stope je tak v MAE aj extrém pred spustením. Pri 1m TF je MAE prvého baru asi o 1 ATR vyššie a návrh stopu z MAE p75 a p90 je širší.
- Pole `entry` je pripnuté (`registry.pinned`): zmena `type`, `offset_atr` alebo `valid_minutes` je nová hypotéza.
- Vstup `order` potrebuje jeden smer (`long` alebo `short`, bez `event_short`).
- Kontrolné vzorky berú len bary, pri ktorých by sa príkaz naplnil, teda ten istý mechanizmus ako udalosti.
- Vlastný kód vstupu (plugin) výskum nemá, lebo plugin by videl budúce sviečky (kontrola A 14. 12. 2026).

## Výstupy

- Adresár `tester/research_runs/<experiment>/` je gitignored. Pravdou je udalosť v registri.
- Súbory: `summary.json`, `config.json`, `quality.json`, `events.csv`, `events.parquet`, `variants.csv`, `report.html`.
- HTML report má 23 sekcií §16 vrátane bariér, mapy parametrov a režimov, rokov, trhov, nákladov a oneskorenia.
- `summary.json` má pri variante s udalosťami úplnými pri najdlhšom horizonte `excursion.path` (§9).
  - Sú to kumulatívne MFE a MAE (pri nesmerovej udalosti `up` a `down`), priemer a medián po baroch `at`.
  - Pri najdlhšom horizonte nad 500 barov je `at` rovnomerný výber 500 barov a horizonty hypotézy; `n_at` je počet udalostí pri bare (bar pred vstupom sa nezaráta).
  - Pri zmesi smerových a nesmerových udalostí berie krivka len smerové.

## Šablóny (P12)

- `library.py` má 67 šablón v skupinách trend, momentum, mean reversion, breakout, volatilita, objem, sezónnosť,
  intermarket a signál stratégie.
- `template new` zapíše konfiguráciu do `tester/research/hypotheses/` a existujúci súbor neprepíše.
- Pole `explanation` má zástupný text `DOPLŇ:`. Kontrola ho odmietne, kým ho človek neprepíše.
- Šablóna je východisko. Mriežka, filtre a horizonty sa upravia pred commitom.

## Návrh hlavičky (P15)

- `construct` zapíše `header_draft.md` do adresára experimentu, len zo stavu RESEARCH_CANDIDATE.
- `--force` zapíše návrh aj z iného stavu a napíše to do jeho úvodu.
- Návrh obsahuje vstup, kandidátov na stop, cieľ, časový stop a trailing, filtre z režimov, parametre a trhy.
- Riadok `Príbuzné hypotézy (§15): rs-…` započíta varianty výskumu do N rodiny hlavičky.
- Návrh do `tester/register/` nejde. Autor ho prepíše podľa §2, používateľ ho schváli a commitne.
- Každý navrhnutý stop, cieľ, trailing a filter sa testuje v stratégii. MAE a MFE ich optimálnosť nedokazujú.

## Výskumná úloha a AI výskumník (Etapa 3, P16)

- Úloha je `tester/research/tasks/<rt-meno>.json`. Vzor je `rt-example-trend-es.json`; vzor nie je schválená úloha.
- Úloha sa commitne pred prvým experimentom. Zmena po prvom experimente sa odmietne; nová úloha má nové ID.

| pole | význam |
|---|---|
| `task_id`, `goal` | identifikácia a cieľ výskumu |
| `budget` | `max_hypotheses`, `max_variants` (trh × TF × parametre), `max_iterations` (experimenty) |
| `data` | `timerange` alebo `null` (celé L); hypotéza má to isté obdobie |
| `markets`, `timeframes` | povolené trhy (aj druhý trh) a TF |
| `features` | povolené premenné: mená, `group:<skupina>` alebo `*` |
| `allow_custom`, `allow_signal` | povolí operátor `custom` a signál AOS |
| `criteria` | pripnuté prahy: `test`, `min_effect`, `alpha`, `min_n_eff`, `power`, `bootstrap` |
| `baseline` | pripnuté kontrolné vzorky (`methods` s `circular_shift`, najmenej `iterations`, `seed`) |
| `stability` | pripnuté pravidlá stability; bez poľa platia predvolené pravidlá |
| `family_id`, `primary_metric` | voliteľné; keď sú v úlohe, hypotéza má tie isté |
| `stop` | `on_candidate` (predvolene áno), `max_without_progress`, `until` (dátum) |

- Hypotéza patrí do úlohy poľom `task`. `template new … --task <úloha>` ho doplní s obdobím, prahmi a vzorkami úlohy.
- `task run` vezme commitnuté hypotézy úlohy bez udalosti v registri, v poradí mien súborov.
- Hypotéza mimo rozsahu úlohy sa zapíše ako `rejected` s dôvodom. Necommitnutá hypotéza sa preskočí bez zápisu.
- Zamietnutie mimo `task run` (priamy `engine.run`, chyba dát) hypotézu neuzavrie; ďalší `task run` ju spustí.
- Smerová hypotéza úlohy má primárnu metriku po nákladoch (`net_*`), keď úloha `primary_metric` nepripína.
- Hypotéza úlohy nesmie mať vstup `signal_close`. Zmena pripnutého poľa sa v úlohe zapíše ako `rejected` raz.
- Spotreba sa počíta len z registra: každá udalosť nesie `task` a `task_sha`; varianty sa rátajú pri štarte.
- Experiment, ktorý by prekročil rozpočet, sa zapíše ako `rejected` a úloha stojí.
- Úloha stojí aj pri kandidátovi, po `max_without_progress` experimentoch bez pokroku a po termíne `until`.
- Bez pokroku sú stavy INVALID_DATA, INSUFFICIENT_SAMPLE, NO_EDGE_DETECTED, COST_SENSITIVE a UNSTABLE_EDGE.
- Report úlohy je `tester/research_runs/tasks/<úloha>/report.md` a `status.json`; vznikne po každom `task run`.
- Kandidát dostane `header_draft.md` automaticky.
- `task handoff` prenesie doplnený návrh do `tester/register/<hypotéza>.md`. Prenos má tieto podmienky:
  - register má pre experiment udalosť `done` s RESEARCH_CANDIDATE a poľom `task`; návrh nemá `DOPLŇ`;
  - meno nezačína `rs-` a register s tým menom ešte nie je;
  - riadok `Príbuzné hypotézy (§15): rs-…` ostal;
  - hlavička prejde kontrolou registra a `tester.smernica.pipeline.spec_of`;
  - súbor s tým menom v registri ešte nie je.
- `handoff` hlavičku necommitne a nezadá. Používateľ ju schváli, commitne a zadá `python -m tester.smernica submit`.

Pracovný postup AI výskumníka:

1. Prečítaj úlohu (`task status`) a reporty jej skorších experimentov.
2. Navrhni ekonomicky vysvetliteľnú hypotézu. Napíš `explanation` pred výpočtom.
3. Vytvor konfiguráciu (`template new … --task`, alebo ručne) len s povolenými trhmi a premennými.
4. Commitni konfiguráciu a spusti `task run`.
5. Prečítaj report experimentu a report úlohy. Navrhni doplňujúci experiment ako novú hypotézu.
6. Pri kandidátovi doplň `header_draft.md` a povedz používateľovi o prenose. `handoff` spusti až na jeho pokyn.

AI výskumník nesmie:

- čítať trezor B, rok A ani C, ani obísť Data Guard;
- obísť register alebo mazať neúspešné experimenty a reporty;
- meniť prahy úlohy alebo hypotézy po výsledku;
- spúšťať experimenty mimo úlohy bez evidencie;
- schváliť stratégiu, zadať hypotézu do automatu bez používateľa alebo nasadiť stratégiu naživo.

Zábrany v kóde a v klone (audit zadania, nález 4):

- `research run` odmietne hypotézu bez úlohy a zapíše zamietnutie. Voľný beh mimo rozpočtu ide len s `--free`.
  - AI spustí `--free` len na pokyn používateľa. Register zapíše pri `started` pole `free`.
- Hook Claude Code `PreToolUse` (`tester/datahook.py`, `.claude/settings.json`) platí pre každú rolu klonu.
  - Chránené sklady sviečok sú `data/archive`, `data/live`, `data/tester`, `data/quotemanager`, `data/ninjatrader`
    a `tester/live/data_live_hub`. Cestu rozpozná aj v inom klone a vo worktree.
  - Zastaví nástroje Read, Grep a Glob s cestou v chránenom sklade. Read metadát `*.rolls.json` a `*.contracts.json` prejde.
  - Zastaví príkaz PowerShell, ktorý sklad spomenie.
  - Zastaví príkaz Bash, ktorý sklad spomenie, okrem týchto bezpečných príkazov:
    - `git log`, `git diff` a `git show` len s povolenými voľbami (napríklad `--oneline`, `--stat`, `--name-only`);
      `diff` a `show` so skladom len so súhrnnou voľbou, bez cesty `rev:…`, alebo s metadátami rolovania;
    - iný podpríkaz `git` (`status`, `add`, `commit`, `push` …) bez `-p` a `--exec`;
    - `python -m tester.…` a `python -m tradebot.…` bez `-c`;
    - `ls`, `du` a `grep` alebo `rg` so skladom len vo vzore (po `-e` a `-f` je každý ďalší argument cesta);
    - rúra za bezpečným príkazom do `head`, `tail`, `wc`, `sort`, `uniq` alebo `grep`.
  - Zastaví aj iný príkaz, ktorý cestu má len v texte (napríklad úpravu dokumentu cez Python); vtedy treba nástroj Edit.
  - Zastaví `git commit -m "$(cat <<EOF …)"`, keď text spomenie sklad; vtedy treba `git commit -F súbor`.
  - Zastaví `cd`, `pushd` a `git -C` do adresára `data` alebo do skladu a `git -c` s pagerom, aliasom či editorom.
  - Zastaví príkaz so `$(…)` alebo so spätnými úvodzovkami, ktorý sklad spomenie.
  - Vo worktree bez `.venv` hook berie Python hlavného repozitára. Bez Pythonu hook nič nerobí.
  - Hook je pohodlie. Tieto medzery drží zákaz len ako pravidlo:
    - interpret s cestou poskladanou za behu a cesta z premennej prostredia;
    - modul `python -m tester…`, ktorý číta všetky roky (napríklad štúdia pri stratégii); kód výskumu dáta oreže na L;
    - `find … | xargs …` bez mena skladu a zoznam súborov v súbore;
    - `cd tester` a potom relatívna cesta do `live/data_live_hub`.
  - Grep bez cesty alebo s cestou `data` prehľadá aj textové súbory stavov v `data/live`.
  - Používateľ (aj AI) vie hook vypnúť v `.claude/settings.local.json` (`disableAllHooks`); súbor je v `.gitignore`.
  - Každé volanie nástroja trvá s hookom asi o 0,25 s dlhšie.
