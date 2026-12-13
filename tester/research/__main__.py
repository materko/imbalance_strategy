"""Príkazy výskumu udalostí.

- `check <config>`: kontrola konfigurácie, commitu a Data Guard bez výpočtu a bez zápisu.
- `run <config>`: experiment so zápisom do registra a reportom v `tester/research_runs/<experiment>/`.
- `quality <trh> [--timerange]`: kontrola kvality 1m dát v L.
- `features`: katalóg premenných (meno, skupina, jednotka, parametre, história, verzia).
- `experiments <hypotéza>`: udalosti `research` z registra.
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
    ap = argparse.ArgumentParser(prog="python -m tester.research", description="Výskum udalostí (Etapa 1)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="kontrola konfigurácie bez výpočtu")
    c.add_argument("config")
    r = sub.add_parser("run", help="experiment so zápisom do registra")
    r.add_argument("config")
    r.add_argument("--out", help="adresár výstupov (predvolene tester/research_runs)")
    q = sub.add_parser("quality", help="kontrola kvality dát trhu v L")
    q.add_argument("market")
    q.add_argument("--timerange")
    sub.add_parser("features", help="katalóg premenných")
    e = sub.add_parser("experiments", help="experimenty hypotézy z registra")
    e.add_argument("hypothesis")
    a = ap.parse_args(argv)

    from . import features as ft
    from . import guard
    from . import hypothesis as hy

    hy.load_plugins()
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
        if probs:
            for p in probs:
                print(f"CHYBA: {p}")
            return 1
        print(f"OK: {len(hy.variants(cfg))} variantov × {len(cfg['markets'])} trhov × {len(cfg['timeframes'])} TF")
        return 0
    from . import engine
    try:
        res = engine.run(a.config, out_dir=Path(a.out) if a.out else None)
    except (engine.ResearchError, guard.GuardError) as x:
        print(f"ODMIETNUTÉ: {x}")
        return 1
    print(f"experiment {res['experiment']}: {res['decision']}"
          + (" (čaká na Stability Engine)" if res.get("pending_stability") else ""))
    print(f"  udalosti {res['events']}, testy {res['n_tests']}, efektívny počet testov {res['n_eff_tests']}")
    print(f"  report {res['files'].get('html')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
