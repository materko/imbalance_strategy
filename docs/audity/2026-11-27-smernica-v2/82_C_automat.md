# 82_C — dá sa glsearch.py použiť na ladenie 4 hypotéz? (agent C, 5. 12. 2026)

**Verdikt: NIE** (nič nemenené, nič nespustené, gl_paused ostáva).

1. **Priestor:** automat hlavičku nečíta — ladí len vlastné `GROUPS[key]` + štart `BASE[key]` (profil z `.nightsearch/base_*.json`).
   `active()` púšťa len kľúče `k in GROUPS`; `structure`, `vwapop`, `fvgpolarity`, `vwapdrift` nemajú v GROUPS ani v BASE
   nič (grep: 0 zhôd) → po zaradení do `gl_hypotheses.json` by ich automat ticho preskočil (bez gl_active.txt by ladil všetky
   staré kľúče, ktoré hypotézu majú). Rozsahy/väzby hlavičky (swingLeft=swingRight, slShort=slLong, RR 0,5–2,0 pre tp/sl)
   by nepoznal; GROUPS majú desiatky parametrov a MAX_PER_GROUP 160 → mimo „5 voľných, Optuna ≤ 200 + plató".
2. **L a register:** áno — `check_period` → `REG.check_search` (len L), `register_point` → `REG.append` (zdroj grid/plateau),
   RegisterError (300 / 5 voľných / mimo L) kľúč zastaví (`stopped`). Strop teda drží register, nie plán hlavičky
   (mriežka by minula rozpočet skôr, než dôjde k Optune/plató).
3. **Výpočty:** glsearch len lokálne, `ProcessPoolExecutor(gl_workers.txt)` = dnes 2. Hub rieši zvlášť `glhub.py` (sloty agentov).
4. **Po zmazaní gl_paused:** procesy, ktoré sa pri štarte samy SIGSTOPli (glsearch, glhyper), sa nerozbehnú bez SIGCONT/reštartu;
   ožije aj `glhub.py` (hub) a `glhyper.py` (fronta `hyper_queue.jsonl` — staré kľúče), launchd úlohy (autostart, morning,
   watchdog…) kontrolujú gl_paused tiež → spustilo by sa viac než 4 hypotézy.
5. Formát by bol `{"structure": "es-structure", "vwapop": "es-vwapop", "fvgpolarity": "mnq-fvgpolarity",
   "vwapdrift": "mnq-vwapdrift"}` + `gl_active.txt` s tými 4 kľúčmi — ale bez GROUPS/BASE to nič neurobí.

## Minimum: `--hypothesis` do `cli hyperopt` (hlavičky ho už citujú, parser ho nemá — len `run` a `plateau`)
- `parser.py` (hyperopt): `p.add_argument("--hypothesis")`.
- `cli/hyperopt.py` `cmd_hyperopt` pred štartom: `REG.require_header(h)`; trh páru ∈ `header_markets`; `space` ⊆ voľné polia
  hlavičky a `len(space) ≤ MAX_FREE_PARAMS`; zostatok = `BUDGET − počet pokusov zdrojov BUDGET_SOURCES` → `args.epochs ≤ zostatok`
  (inak SystemExit); okná vynútiť `ref`/L (už robí `search_problem`); `--remote`/`--seeds` s hypotézou zakázať, kým hub nezapisuje.
- po dobehnutí: každú epochu z `epochs.json` → `REG.append(h, {key, pair, tf, params, timerange=L, source:"hyperopt",
  pf, trades, monthly, fill:"v2", skip_roll:"auto"})`; ak epocha nemá `monthly`, treba ich uložiť v natívnom hyperopte
  (bez nich nejde N_eff/PBO) — to je jediný zásah mimo CLI.
- väzby hlavičiek (swingLeft=swingRight, slPointsShort=slPointsLong, tp/sl v 0,5–2,0) Optuna nevie: buď jeden parameter
  + odvodenie v `--set`, alebo pokus mimo väzby nepúšťať a nerátať (vwapdrift to tak píše).
- test: hyperopt s `--hypothesis` na falošnej hypotéze — zápis N epoch, odmietnutie nad 300, mimo L, 6. parametra.
