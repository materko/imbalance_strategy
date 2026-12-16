"""Hyperopt a jeho história (`hyperopt`, `hyperopts`)."""

from __future__ import annotations

import argparse
import sys
import time
import urllib.error
import urllib.request
from typing import Any

from tradebot.core.env import getenv

from .common import _progress_text, api, server_alive, warn_parity
from .remote import _remote_execute, _remote_prefetch
from .run import _execute, _prepare


def cmd_hyperopt(args: argparse.Namespace) -> int:
    """Hyperopt na tom istom zadaní ako sweep, plus overenie na ďalších oknách.

    Beh ide tou istou cestou ako vo webapp: keď webapp beží, zaradí sa do jej fronty
    (`POST /api/hyperopts`), inak ho odohrá lokálny runner. Záznam v histórii, epochy,
    víťaz aj overovacie behy na referenčných oknách tak vznikajú **jedným kódom**
    (`runner._run_hyperopt`), nie kópiou v CLI.
    """
    from ... import engines, hyperopt as ho, sweep as sweep_mod
    from ..store import RunStore

    params, settings = _prepare(args)
    # Rovnaká kontrola ako vo webapp: s peňaženkou menšou než jeden kontrakt má každá
    # epocha nula obchodov a hyperopt beží zbytočne.
    from ... import matrix as mx

    natively = settings.get("engine") == engines.MULTICHARTS
    male = {} if natively else mx.wallet_check([settings["pair"]], float(settings.get("wallet") or 0),
                                               timeframe=settings.get("timeframe") or "3m",
                                               timerange=settings["timerange"])
    if male:
        nominal = male[settings["pair"]]
        cislo = lambda v: f"{v:,.0f}".replace(",", " ")  # noqa: E731
        raise SystemExit(
            f"penazenka {cislo(float(settings.get('wallet') or 0))} je na {settings['pair']} "
            f"mala: jeden kontrakt ~{cislo(nominal)}, kazdy vstup by bol odmietnuty a vsetky "
            f"epochy by mali nula obchodov. Pridaj --wallet {nominal * 2:.0f} "
            f"(break-even od penazenky nezavisi).")
    hyp = getattr(args, "hypothesis", None)
    if natively:
        from tradebot.strategies import get_spec

        if getattr(get_spec(args.strategy).engine_factory, "csharp_key", None) is None:
            if args.walk_forward:
                raise SystemExit(f"walk-forward na emulatore MultiCharts vie len strategia s C# jadrom; "
                                 f"{args.strategy} lad cez Freqtrade (--engine freqtrade)")
            print(f"  {args.strategy} nema C# jadro: epochy pocita Python emulator (pomalsie, tie iste obchody "
                  "ako beh do historie)", file=sys.stderr)
    elif settings.get("engine") != engines.FREQTRADE:
        raise SystemExit(f"hyperopt nevie engine {settings.get('engine')!r}")

    space = ho.suggested(args.strategy) if args.suggested else {}
    if getattr(args, "continue_from", None) and not args.param and not args.suggested:
        # pokračovanie: priestor z pôvodného hyperoptu, aby sa epochy dali vložiť do štúdie
        povodny = (RunStore().get(args.continue_from) or {}).get("settings", {}).get("hyperopt") or {}
        space = dict(povodny.get("knobs") or {})
        if not space:
            raise SystemExit(f"hyperopt {args.continue_from} v historii nie je")
    for item in args.param or []:
        if "=" not in item:
            raise SystemExit(f"--param chce NAZOV=HODNOTY, dostal {item!r}")
        name, spec = item.split("=", 1)
        name = name.strip()
        if name not in params:
            raise SystemExit(f"neznámy parameter {name!r} (pozri `python -m tester.webapp.cli params`)")
        space[name] = spec.strip()
    if not space:
        raise SystemExit("hyperopt potrebuje aspoň jeden --param (alebo --suggested pre "
                         "priestor, ktorý stratégia odporúča)")
    warn_parity(space, args.strategy)
    ties, rr = _ties_rr(args, params, space)

    try:
        plan = ho.build_plan(space, strategy=args.strategy, goal=args.goal, max_dd=args.max_dd,
                             min_trades=args.min_trades, note=args.note or "",
                             meta={k: v for k, v in (("ties", ties), ("rr", rr)) if v})
    except ValueError as exc:
        raise SystemExit(str(exc))
    if hyp:
        _check_hypothesis(args, hyp, settings, plan, ties, rr, natively)

    znalosti = ho.knowledge_note(args.strategy)
    if znalosti:
        print(f"POZNAMKA k {args.strategy}: {znalosti}\n", file=sys.stderr)
    for varovanie in ho.warnings_for(space, args.strategy):
        print(f"POZOR: {varovanie}", file=sys.stderr)

    zadanie_txt = sweep_mod.describe(args.goal, args.max_dd, args.min_trades)
    zadanie = {"knobs": dict(space), "goal": args.goal, "max_dd": args.max_dd,
               "min_trades": args.min_trades, "epochs": int(args.epochs), "seed": args.seed,
               "verify": not args.no_verify}
    if ties:
        zadanie["ties"] = ties
    if rr:
        zadanie["rr"] = rr
    if hyp:
        zadanie["hypothesis"] = hyp
    if args.jobs:
        zadanie["jobs"] = int(args.jobs)
    # Rozšírenia vedia oba enginy; na emulatore MultiCharts epochy pocita C# (tester.native_hyperopt)
    from ...native_hyperopt import OBJECTIVES

    okna = ([] if not args.windows else ho.windows_for(settings["pair"]) if args.windows.strip() in ("ref", "L")
            else [w.strip() for w in args.windows.split(",") if w.strip()])
    # SMERNICA V2: hľadanie len na L trhu — trezor sa púšťa `register open` + `run --vault`, rok A je len kontrola
    if (problem := ho.search_problem(settings["timerange"], okna, settings["pair"])):
        raise SystemExit(problem)
    ciele = [o.strip() for o in (args.objectives or "").split(",") if o.strip() and o.strip() != args.goal]
    for o in ciele:
        if o not in OBJECTIVES:
            raise SystemExit(f"neznamy ciel {o!r}; zname: {', '.join(OBJECTIVES)}")
    zadanie.update(native=natively, sampler=args.sampler or ("tpe" if natively else None),
                   windows=okna or None, aggregate=args.aggregate,
                   objectives=ciele or None, select=args.select,
                   mode="walkforward" if args.walk_forward else "search", anchored=bool(args.anchored),
                   continue_from=args.continue_from)
    if args.continue_from:
        # pokračovanie na hube: agent pôvodný záznam nemá, epochy idú so zadaním
        if args.remote:
            zadanie["warm"] = RunStore().extra(args.continue_from, "epochs.json") or []
    print(f"  {'natívne v C# (emulator MultiCharts)' if natively else 'Freqtrade'}, sampler "
          f"{zadanie['sampler'] or 'predvoleny Freqtradu (NSGA-III)'}"
          + (f", {len(okna)} okien ({args.aggregate})" if len(okna) > 1 else "")
          + (f", ciele {', '.join(ciele)}" if ciele else "") + (", vyber podla okolia" if args.select == "plateau" else "")
          + (", walk-forward" + (" anchored" if args.anchored else "") if args.walk_forward else "")
          + (f", pokracovanie {args.continue_from}" if args.continue_from else ""))

    popis = ", ".join(f"{k}={v}" for k, v in space.items())
    note = f"hyperopt {popis}" + (f" — {args.note}" if args.note else "")
    user = args.user or getenv("USER") or ""

    print(f"hyperopt: {args.epochs} epoch, kriterium: {zadanie_txt}")
    print(f"  ladi sa: {', '.join(f'{k} = {v}' for k, v in space.items())}")
    print(f"  okno:    {settings['timerange']}  ({settings['pair']} {settings['timeframe']})",
          flush=True)

    store = RunStore()
    if args.seeds and args.seeds > 1:
        if not args.remote:
            raise SystemExit("--seeds ma zmysel na hube (--remote): seedy bezia naraz na roznych "
                             "agentoch; lokalne pusti hyperopt viackrat s --seed")
        return _hyperopt_seeds(args, params, settings, zadanie, plan, note)
    if args.remote:
        rec = _remote_execute(args, params, {**settings, "hyperopt": zadanie}, note)
        run_id = rec.get("id")
        if rec.get("status") != "done":
            raise SystemExit(f"hyperopt skoncil: {rec.get('error') or rec.get('status')}")
        det = ho.detail(rec, store.extra(run_id, "epochs.json") or [],
                        store.tagged("hyperopt_run", run_id), store.log(run_id) or "")
    elif server_alive(args.url) and not hyp:
        telo = {"params": params, "space": space, "goal": args.goal, "max_dd": args.max_dd,
                "min_trades": args.min_trades, "epochs": int(args.epochs), "seed": args.seed,
                "verify": not args.no_verify, "note": args.note or "", "user": user or None,
                "sampler": args.sampler, "windows": zadanie.get("windows"), "aggregate": zadanie.get("aggregate") or "min",
                "objectives": zadanie.get("objectives"), "select": zadanie.get("select") or "best",
                "mode": zadanie.get("mode") or "search", "anchored": bool(zadanie.get("anchored")),
                "continue_from": zadanie.get("continue_from"),
                **{k: settings.get(k) for k in ("strategy", "pair", "timeframe", "timerange",
                                                "fee", "wallet", "timeframe_detail", "engine",
                                                "exchange", "profile", "ai")},
                # efektívny režim z `_prepare` (aj režim hypotézy); bez kľúča by webapp dosadila on (U5.2 bod 6)
                "roll_adjust": settings.get("roll_adjust") or "off",
                # plnenie a rolovanie z `_prepare`, inak by webapp dosadila predvolené (U5.2 úloha 5)
                "fill": settings.get("fill"), "skip_roll": settings.get("skip_roll")}
        if args.jobs:
            print("  (--jobs sa cez webapp neprenasa, pouzije vsetky jadra)", file=sys.stderr)
        try:
            job = api(args.url, "/api/hyperopts", telo)
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"webapp odmietla hyperopt: {exc.read().decode('utf-8', 'replace')}")
        run_id = job["id"]
        print(f"zaradene do fronty webapp: {run_id}  ({args.url})", flush=True)
        while True:
            time.sleep(5)
            det = api(args.url, f"/api/hyperopts/{run_id}")
            if det.get("status") in ("done", "failed"):
                overenia = det.get("verify") or []
                if (det["status"] == "failed" or args.no_verify or not det.get("overrides")
                        or (overenia and all(v.get("status") in ("done", "failed") for v in overenia))):
                    break
            print(f"  … {_progress_text(det.get('progress'), det.get('status'))}", flush=True)
    else:
        from ..runner import BacktestRunner

        runner = BacktestRunner(store)
        try:
            job = runner.submit(params, {**settings, "hyperopt": zadanie}, note=note, user=user)
        except (ValueError, KeyError) as exc:
            raise SystemExit(str(exc))
        run_id = job.id
        print(f"webapp nebezi, spustam priamo: {run_id}", flush=True)
        naposledy = ""
        # `settled`, nie `status`: `done` prichádza pred zápisom do histórie (pozri `Job.settled`)
        while not job.settled.wait(3):
            # Priebeh a odhad namiesto posledneho riadku logu - Freqtrade do rury pise len
            # nove najlepsie epochy, takze log roztrhane skace a nic o case nepovie.
            text = _progress_text(getattr(job, "progress", None), job.status)
            if text != naposledy:
                print(f"  … {text}", flush=True)
                naposledy = text
        # Overovacie behy si runner zaradil sám - počká sa, kým fronta nedobehne.
        while any(not j.settled.is_set() for j in list(runner.jobs.values())):
            time.sleep(3)
        rec = store.get(run_id) or {}
        det = ho.detail(rec, store.extra(run_id, "epochs.json") or [],
                        store.tagged("hyperopt_run", run_id), store.log(run_id) or "")

    if det.get("status") != "done":
        raise SystemExit(f"hyperopt skoncil: {det.get('error') or det.get('status')}")
    if hyp:
        _record(hyp, store, run_id)
    print()
    _print_hyperopt(det, plan)
    if det.get("zero_trades"):
        # Nula obchodov vo vsetkych epochach je iny problem nez "nesplnilo mantinely" -
        # rady o --min-trades by tu posielali na nespravne miesto.
        print(f"\n{det['zero_trades']}")
        return 1
    if not det.get("overrides"):
        print("\nZIADNA epocha nesplnila mantinely (min. obchodov, strop na drawdown).")
        print("Zniz --min-trades, uvolni --max-dd, alebo daj sirsi rozsah.")
        return 1
    if args.no_verify:
        print("\nOverenie na dalsich oknach preskocene (--no-verify). Vysledok jedneho okna "
              "o strategii nepovie nic - hyperopt nasiel optimum PRAVE toho okna.")
    print(f"\ncele porovnanie: python -m tester.webapp.cli hyperopts {run_id}")
    print(f"okolie vitaza:   python -m tester.webapp.cli plateau {run_id}")
    return 0


def _ties_rr(args: argparse.Namespace, params: dict, space: dict) -> tuple[dict[str, str], list[list[str]]]:
    """`--tie CIEL=ZDROJ` a `--rr TP/SL` -> väzby plánu (`plan.meta`)."""
    ties: dict[str, str] = {}
    for item in getattr(args, "tie", None) or []:
        ciel, _, zdroj = item.partition("=")
        ciel, zdroj = ciel.strip(), zdroj.strip()
        if not ciel or not zdroj or ciel == zdroj:
            raise SystemExit(f"--tie chce CIEL=ZDROJ, dostal {item!r}")
        if ciel not in params or zdroj not in params:
            raise SystemExit(f"--tie {item}: neznámy parameter")
        if ciel in space:
            raise SystemExit(f"--tie {item}: {ciel} je viazané, neladí sa (bez --param {ciel})")
        if zdroj not in space:
            raise SystemExit(f"--tie {item}: zdroj {zdroj} musí byť ladený (--param {zdroj}=…)")
        ties[ciel] = zdroj
    rr: list[list[str]] = []
    for item in getattr(args, "rr", None) or []:
        tp, _, sl = item.partition("/")
        tp, sl = tp.strip(), sl.strip()
        if tp not in params or sl not in params:
            raise SystemExit(f"--rr chce TP/SL (parametre stratégie), dostal {item!r}")
        rr.append([tp, sl])
    return ties, rr


def _check_hypothesis(args: argparse.Namespace, hyp: str, settings: dict, plan: Any, ties: dict, rr: list,
                      natively: bool) -> None:
    """Brány `--hypothesis` pred štartom (83_B, SMERNICA V2 §2): register rozhoduje o hlavičke, trhu, mriežke,
    väzbách a rozpočte; okná len L (`--windows ref`), východisko = profil hlavičky, bez --set, --seeds a WF."""
    from pathlib import Path

    from tradebot.core.config import profile_path

    from ... import register as rg
    from ...native_hyperopt import PLATEAU_TOP

    if not natively:
        raise SystemExit("--hypothesis: hyperopt hypotézy ide na emulátore MultiCharts (fill v2, okná L)")
    if args.seeds:
        raise SystemExit("--seeds s --hypothesis nie: každý seed je ďalších --epochs pokusov z rozpočtu; "
                         "pusti jeden hyperopt s --seed")
    if args.walk_forward:
        raise SystemExit("--hypothesis: walk-forward V2 je `python -m tester.walkforward --hypothesis …` (krok 6)")
    if getattr(args, "continue_from", None):
        raise SystemExit("--hypothesis s --continue nie: vložené epochy by sa do registra zapísali druhý raz")
    if args.suggested or args.set:
        raise SystemExit("--hypothesis: priestor je len z „## Mriežka“ (--param) a východisko z hlavičky (bez --set)")
    if (args.windows or "").strip() not in ("ref", "L"):
        raise SystemExit("--hypothesis: okná len L trhu po rokoch — --windows ref (zoznam okien sa nepripúšťa)")
    if getattr(args, "fill", None) == "v1":
        raise SystemExit("--hypothesis: fill v2 (v1 len pre golden testy)")
    prof = args.profile
    cesta = None
    if prof:
        cesta = Path(prof) if Path(prof).exists() else profile_path(args.strategy, str(prof).split("/")[-1])
    extra = PLATEAU_TOP * 2 * len(plan.knobs) if args.select == "plateau" else 0
    try:
        zvysok = rg.check_hyperopt(hyp, strategy=args.strategy, pair=settings.get("pair"),
                                   timeframe=settings.get("timeframe"), profile=cesta,
                                   knobs=plan.to_dict()["knobs"], ties=ties, rr=rr, epochs=int(args.epochs),
                                   extra=extra)
    except rg.RegisterError as exc:
        raise SystemExit(str(exc))
    print(f"  hypoteza {hyp}: zvysok rozpoctu {zvysok}, toto hladanie najviac {int(args.epochs) + extra}"
          + (f" (vratane {extra} susedov plato)" if extra else ""), flush=True)


def _record(hyp: str, store: Any, run_id: str) -> None:
    """Epochy (a susedia plató) hotového hyperoptu do registra — len u zadávateľa, idempotentne."""
    from ... import register as rg

    rec = store.get(run_id) or {}
    epochs = store.extra(run_id, "epochs.json") or []
    if epochs and all(e.get("monthly") is None for e in epochs if not e.get("skipped")):
        print("POZOR: epochy nemaju mesacne vysledky (stary agent?) — N_eff a PBO z nich nepojdu", file=sys.stderr)
    try:
        n = rg.record_hyperopt(hyp, rec, epochs, store.extra(run_id, "neighbours.json") or [])
    except rg.RegisterError as exc:
        raise SystemExit(f"register {hyp}: {exc}")
    print(f"  register {hyp}: zapisanych {n} pokusov z {run_id}", flush=True)


def _hyperopt_seeds(args: argparse.Namespace, params: dict, settings: dict, zadanie: dict,
                    plan: Any, note: str) -> int:
    """Ten istý hyperopt s N seedmi naraz na hube; na konci porovnanie víťazov.

    Hyperopt sa medzi stroje deliť nedá (Optuna štúdia žije v procese Freqtradu), ale
    viac seedov paralelne povie viac než jedno dlhé hľadanie: či optimum drží, alebo je
    to tvar jedného behu.
    """
    from ... import hyperopt as ho, sweep as sweep_mod
    from ..store import RunStore

    zaklad = int(args.seed) if args.seed is not None else 1
    seeds = [zaklad + i for i in range(int(args.seeds))]
    body = [(params, {**settings, "hyperopt": {**zadanie, "seed": s}}, f"{note} [seed {s}]") for s in seeds]
    print(f"seedy {', '.join(map(str, seeds))}: {len(seeds)} hyperoptov naraz", flush=True)
    _remote_prefetch(args, body)

    store = RunStore()
    dets = []
    for i, (p_, s_, n_) in enumerate(body, 1):
        print(f"[{i}/{len(body)}] seed {seeds[i - 1]}", flush=True)
        rec = _execute(args, p_, s_, n_, quiet=True)
        if rec.get("status") != "done":
            print(f"      {rec.get('status')}: {rec.get('error') or ''}", flush=True)
            continue
        det = ho.detail(rec, store.extra(rec["id"], "epochs.json") or [],
                        store.tagged("hyperopt_run", rec["id"]), store.log(rec["id"]) or "")
        dets.append(det)
        over = det.get("overrides") or {}
        print(f"      {rec['id']}  vitaz: "
              + (", ".join(f"{k}={sweep_mod._fmt(v)}" for k, v in over.items()) or "ziadny")
              + (f"  — {det['verdict'].split(':')[0]}" if det.get("verdict") else ""), flush=True)

    print(f"\n=== porovnanie seedov — {sweep_mod.describe(args.goal, args.max_dd, args.min_trades)} ===")
    print(ho.compare_seeds(dets))
    if dets:
        print("\ndetail: python -m tester.webapp.cli hyperopts <id>;  okolie: cli plateau <id>")
    return 0 if dets else 1


def _print_hyperopt(det: dict, plan: Any) -> None:
    """Výpis detailu hyperoptu (`tester.hyperopt.detail`) — ten istý pre `hyperopt` aj `hyperopts`."""
    from ... import hyperopt as ho, sweep as sweep_mod

    nast, zadanie = det.get("settings") or {}, det.get("hyperopt") or {}
    print(f"=== hyperopt {det['id']} ({det.get('strategy')}) — {det.get('goal_note')} ===")
    print(f"{nast.get('pair')} {nast.get('timeframe')}, ladene okno {nast.get('timerange')}, "
          f"epoch {zadanie.get('epochs_done', '?')} z {zadanie.get('epochs', '?')}"
          + (f", profil {nast.get('profile')}" if nast.get("profile") else ""))
    print("  ladilo sa: " + ", ".join(f"{k} = {v}" for k, v in (zadanie.get("knobs") or {}).items()))
    if det.get("note"):
        print(f"  poznamka: {det['note']}")
    print()
    print(ho.table(ho.epochs_from_dicts(det.get("epochs") or []), plan))
    if det.get("overrides"):
        print("\nvitaz: " + ", ".join(f"{k}={sweep_mod._fmt(v)}" for k, v in det["overrides"].items()))
    overenia = det.get("verify") or []
    if overenia:
        print(f"\n{'okno':<22}{'stav':>8}{'obchodov':>10}{'PnL %':>9}{'break-even':>12}")
        for r in overenia:
            v = r.get("result") or {}
            znacka = "  (ladene)" if r.get("tuned") else ""
            print(f"{str(r.get('timerange') or '?'):<22}{str(r.get('status') or '?'):>8}"
                  f"{str(v.get('trades', '-')):>10}{str(v.get('pnl_pct', '-')):>9}"
                  f"{str(v.get('break_even_pct', '-')):>12}{znacka}")
        if det.get("verdict"):
            print(f"\n{det['verdict']}")
    else:
        print("\nbez overovacich behov (--no-verify, alebo este bezia)")


def cmd_hyperopts(args: argparse.Namespace) -> int:
    """Hyperopty z histórie; s argumentom detail: epochy, víťaz, overenie na oknách."""
    from ... import hyperopt as ho
    from ..store import RunStore, strategy_of

    store = RunStore()
    if args.hyperopt_id:
        rec = store.get(args.hyperopt_id)
        zadanie = ((rec or {}).get("settings") or {}).get("hyperopt") or {}
        if rec is None or not zadanie.get("knobs"):
            raise SystemExit(f"hyperopt {args.hyperopt_id} v historii nie je")
        # Bežiaca webapp vidí aj overovacie behy, ktoré ešte len bežia - detail od nej
        # je úplnejší než zo skladu.
        det = None
        if server_alive(args.url):
            try:
                det = api(args.url, f"/api/hyperopts/{args.hyperopt_id}")
            except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
                det = None
        if det is None:
            det = ho.detail(rec, store.extra(rec["id"], "epochs.json") or [],
                            store.tagged("hyperopt_run", rec["id"]), store.log(rec["id"]) or "")
        try:
            plan = ho.build_plan(zadanie["knobs"], strategy=strategy_of(rec),
                                 goal=zadanie.get("goal") or "break_even",
                                 max_dd=zadanie.get("max_dd"), min_trades=zadanie.get("min_trades"))
        except ValueError as exc:
            raise SystemExit(f"zadanie hyperoptu sa neda precitat: {exc}")
        _print_hyperopt(det, plan)
        return 0

    vsetky = [r for r in store.all() if ((r.get("settings") or {}).get("hyperopt") or {}).get("knobs")]
    if args.strategy:
        vsetky = [r for r in vsetky if strategy_of(r) == args.strategy]
    if not vsetky:
        print("v historii nie je ziadny hyperopt"
              + (f" pre strategiu {args.strategy}" if args.strategy else ""))
        return 0
    print(f"{'hyperopt':<24}{'strategia':<12}{'epoch':>7}  okno / parametre")
    for rec in sorted(vsetky, key=lambda r: r["id"], reverse=True)[:args.limit]:
        z = rec["settings"]["hyperopt"]
        print(f"{rec['id']:<24}{strategy_of(rec):<12}{str(z.get('epochs_done', '?')):>7}  "
              f"{rec['settings'].get('timerange')} | {', '.join(z['knobs'])}")
    print("\ndetail: python -m tester.webapp.cli hyperopts <hyperopt>")
    return 0
