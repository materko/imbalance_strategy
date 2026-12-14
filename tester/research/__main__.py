"""Príkazy výskumu udalostí.

- `check <config>`: kontrola konfigurácie, commitu a Data Guard bez výpočtu a bez zápisu; vypíše aj upozornenia `hypothesis.advice`.
- `run <config>`: experiment so zápisom do registra a reportom v `tester/research_runs/<experiment>/`.
- `quality <trh> [--timerange]`: kontrola kvality 1m dát v L.
- `features`: katalóg premenných (meno, skupina, jednotka, parametre, história, verzia).
- `experiments <hypotéza>`: udalosti `research` z registra.
- `template list`: šablóny knižnice hypotéz (§15).
- `template new <šablóna> <hypotéza>`: konfigurácia zo šablóny do `tester/research/hypotheses/`; vysvetlenie doplní človek.
- `construct <experiment>`: návrh hlavičky `header_draft.md` v adresári experimentu; do registra nepíše.
- `task status|run|report <úloha>`: výskumná úloha s rozpočtom (Etapa 3); `run` spustí čakajúce hypotézy úlohy.
- `task handoff <experiment> <hypotéza>`: upravený návrh kandidáta do `tester/register/` (necommitnutý, nezadaný).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .. import register as rg


def _utf8() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")       # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _utf8()
    ap = argparse.ArgumentParser(prog="python -m tester.research", description="Výskum udalostí")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="kontrola konfigurácie bez výpočtu")
    c.add_argument("config")
    r = sub.add_parser("run", help="experiment so zápisom do registra")
    r.add_argument("config")
    r.add_argument("--out", help="adresár výstupov (predvolene tester/research_runs)")
    r.add_argument("--free", action="store_true",
                   help="hypotéza bez úlohy (mimo rozpočtu); len na pokyn používateľa, register zapíše `free`")
    q = sub.add_parser("quality", help="kontrola kvality dát trhu v L")
    q.add_argument("market")
    q.add_argument("--timerange")
    sub.add_parser("features", help="katalóg premenných")
    e = sub.add_parser("experiments", help="experimenty hypotézy z registra")
    e.add_argument("hypothesis")
    t = sub.add_parser("template", help="knižnica šablón hypotéz")
    tsub = t.add_subparsers(dest="tcmd", required=True)
    tl = tsub.add_parser("list", help="zoznam šablón")
    tl.add_argument("--group")
    tn = tsub.add_parser("new", help="konfigurácia zo šablóny")
    tn.add_argument("template")
    tn.add_argument("hypothesis", help="rs-<meno>")
    tn.add_argument("--markets", default="ES", help="trhy oddelené čiarkou")
    tn.add_argument("--timeframes", default="15m", help="TF oddelené čiarkou")
    tn.add_argument("--family")
    tn.add_argument("--other", help="druhý trh medzitrhovej šablóny")
    tn.add_argument("--run", help="id behu pre šablónu strategy_signal")
    tn.add_argument("--task", help="výskumná úloha rt-…: pripne jej obdobie, test, kritériá a kontrolné vzorky")
    w = sub.add_parser("task", help="výskumná úloha s rozpočtom")
    wsub = w.add_subparsers(dest="wcmd", required=True)
    for name, hlp in (("status", "spotreba rozpočtu a čakajúce hypotézy"), ("report", "zapíše report úlohy"),
                      ("run", "spustí čakajúce hypotézy úlohy")):
        x = wsub.add_parser(name, help=hlp)
        x.add_argument("task")
        if name == "run":
            x.add_argument("--max", type=int, help="najviac toľko experimentov v tomto spustení")
    wh = wsub.add_parser("handoff", help="návrh hlavičky kandidáta do tester/register/")
    wh.add_argument("experiment")
    wh.add_argument("hypothesis", help="meno hypotézy smernice (napríklad es-sma-cross)")
    k = sub.add_parser("construct", help="návrh hlavičky z experimentu")
    k.add_argument("experiment", help="id experimentu (rx-…) alebo adresár")
    k.add_argument("--force", action="store_true", help="návrh aj zo stavu, ktorý nie je RESEARCH_CANDIDATE")
    k.add_argument("--overwrite", action="store_true", help="prepíše existujúci návrh (úpravy sa stratia)")
    a = ap.parse_args(argv)
    if a.cmd == "run" or a.cmd == "task" and a.wcmd == "run":
        from . import registry
        registry.code_version()         # verzia kódu pred načítaním modulov a pluginov (§17.1)

    from . import features as ft
    from . import guard
    from . import hypothesis as hy

    hy.load_plugins()
    if a.cmd == "template":
        from . import library as lb
        if a.tcmd == "list":
            for x in lb.catalog():
                if a.group and x["group"] != a.group:
                    continue
                print(f"{x['name']:<30} {x['group']:<15} {x['direction']:<15} {x['title']}"
                      + (f"  [{x['note']}]" if x["note"] else ""))
            return 0
        try:
            cfg = lb.make(a.template, hypothesis_id=a.hypothesis, family_id=a.family,
                          markets=[m.strip() for m in a.markets.split(",") if m.strip()],
                          timeframes=[x.strip() for x in a.timeframes.split(",") if x.strip()], other=a.other, run=a.run)
            if a.task:
                from . import task as tk
                tdef, _ = tk.load(a.task)
                cfg = tk.apply(cfg, tdef)
                for p in tk.check_hypothesis(tdef, cfg):
                    print(f"POZOR: {p}")
            path = lb.write(cfg)
        except (KeyError, ValueError, FileExistsError) as x:
            print(f"CHYBA: {x}")
            return 1
        print(f"{path}: doplň `explanation`, skontroluj mriežku a commitni súbor pred prvým experimentom")
        return 0
    if a.cmd == "task":
        from . import task as tk
        try:
            if a.wcmd == "handoff":
                p = tk.handoff(a.experiment, a.hypothesis)
                print(f"{p}: hlavička je zapísaná a necommitnutá. Používateľ ju skontroluje a schváli, commitne ju a "
                      f"zadá: python -m tester.smernica submit {a.hypothesis} --header tester/register/{p.name}")
                return 0
            if a.wcmd == "run":
                r = tk.run(a.task, max_runs=a.max)
                for x in r["runs"]:
                    print(f"  {x['hypothesis']} {x.get('experiment', '')} {x['status']} {x.get('decision') or ''} "
                          f"{'; '.join(x.get('reason') or [])} {x.get('draft') or ''}".rstrip())
                    for w in x.get("advice") or []:
                        print(f"    UPOZORNENIE: {w}")
                st = r["status"]
                print(f"report {r['report']}")
            else:
                st = tk.status(a.task)
                if a.wcmd == "report":
                    print(f"report {tk.write_report(st)}")
        except tk.TaskError as x:
            print(f"CHYBA: {x}")
            return 1
        u, b = st["usage"], st["task"]["budget"]
        print(f"{a.task}: hypotézy {u['hypotheses']}/{b['max_hypotheses']}, varianty {u['variants']}/{b['max_variants']}, "
              f"iterácie {u['iterations']}/{b['max_iterations']}; čaká {len(st['pending'])}; "
              + (f"STOJÍ: {st['stop']}" if st["stop"] else "beží"))
        return 0
    if a.cmd == "construct":
        from tradebot.core.paths import RESEARCH_RUNS

        from . import construct as cs
        d = Path(a.experiment)
        if not d.is_dir():
            d = RESEARCH_RUNS / a.experiment
        try:
            out = cs.write_draft(d, force=a.force, overwrite=a.overwrite)
        except cs.ConstructError as x:
            print(f"CHYBA: {x}")
            return 1
        print(f"{out}: návrh hlavičky; do tester/register/ ho prenesie autor po úprave a schválení")
        return 0
    if a.cmd == "features":
        for f in ft.catalog():
            print(f"{f['name']:<18} {f['group']:<10} {f['unit']:<8} h={f['history_default']:<5} v{f['version']} "
                  f"{json.dumps(f['params'])}  {f['description']}")
        return 0
    if a.cmd == "experiments":
        from . import registry
        for x in registry.experiments(a.hypothesis):
            print(json.dumps(x, ensure_ascii=False, default=str))
        return 0
    if a.cmd == "quality":
        from tradebot.core import rolls as rl
        from tradebot.core.types import INSTRUMENTS

        from . import quality
        m = a.market.upper()
        m1, info = guard.load_1m(m, a.timerange)
        rows = quality.check(m1, market=m, inst=guard.instrument(m),
                             rolls=rl.load_rolls(INSTRUMENTS[rg.MARKET_INSTRUMENT[m]]), timerange=info["timerange"])
        print(f"{m} {info['timerange']} verzia dát {info['data_version']}")
        for x in rows:
            print(f"  {x['status']:<8} {x['check']:<15} {json.dumps(x['value'], ensure_ascii=False, default=str)}  {x['detail']}")
        return 1 if quality.has_errors(rows) else 0
    if a.cmd == "check":
        try:
            cfg = hy.load(a.config)
        except hy.HypothesisError as x:
            print(f"CHYBA: {x}")
            return 1
        probs = hy.validate(cfg)
        if not rg._committed(Path(a.config)):
            probs.append(f"{Path(a.config).name} nie je commitnutý (commit pred prvým experimentom)")
        for m in cfg.get("markets") or []:
            try:
                tr = guard.check(m, (cfg.get("data") or {}).get("timerange"))
                print(f"{m}: obdobie {tr} (L)")
            except guard.GuardError as x:
                probs.append(str(x))
        for w in hy.advice(cfg):
            print(f"UPOZORNENIE: {w}")
        if probs:
            for p in probs:
                print(f"CHYBA: {p}")
            return 1
        print(f"OK: {len(hy.variants(cfg))} variantov × {len(cfg['markets'])} trhov × {len(cfg['timeframes'])} TF")
        return 0
    from . import engine
    try:
        res = engine.run(a.config, out_dir=Path(a.out) if a.out else None, free=a.free)
    except (engine.ResearchError, guard.GuardError) as x:
        print(f"ODMIETNUTÉ: {x}")
        return 1
    print(f"experiment {res['experiment']}: {res['decision']}"
          + (" (stabilita sa nedá posúdiť)" if res.get("pending_stability") else ""))
    print(f"  udalosti {res['events']}, testy {res['n_tests']}, efektívny počet testov {res['n_eff_tests']}")
    print(f"  report {res['files'].get('html')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
