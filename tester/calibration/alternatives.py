"""Experimentálna kalibrácia alternatív SMERNICE V2 (schválenie 14. 12. 2026, R1–R5 a T2). Len meranie: produkčné
funkcie a prahy sa nemenia, alternatívy sa skladajú **až v reporte** z komponentov zmeraných na tom istom svete.

Na jednom svete (`alt_job`) sa raz spočítajú kroky, ktoré všetky varianty zdieľajú, a vedľa seba všetky
alternatívne komponenty:

| komponent | čo | varianty |
|---|---|---|
| krok 4 | `run_search(select="plateau")`, `candidate_ok` — kandidát PLATEAU aj BEST z toho istého hľadania | — |
| krok 5 | `v2_neighbours` + `v2_gate` | `prod` (na kandidátovi), `best` (okolie BEST), `none` (bez brány) |
| krok 6 | vlastná slučka WF (`wf_custom`, pre `prod` zhodná s `native_hyperopt.walk_forward`) + `wf_gates` | delenia `WF_SCHEMES`; brány `hard`, `diag`, `perf` |
| krok 9 | `robust.evaluate` na kandidátovi | — |
| krok 8 | `vault.evaluate` na B (k a prah z registra, len čítanie) | — |

Delenie WF je definované **vopred** a nepoužíva výkonnosť:

* `prod` — produkčné kúsky po 6 mesiacov (`walkforward.wf_windows`, učenie 18/24 mesiacov = 3/4 kúsky);
* `K4`, `K6`, `K8` — OOS časť L (od konca prvého učenia po koniec L) na K rovnako dlhých okien;
* `T30`, `T50`, `T100` — K = ⌊E / m⌋, E = očakávaný počet OOS obchodov z **frekvencie** obchodov kandidáta kroku 4
  v prvom učiacom bloku (len počet, nie výsledky; obdobie pred prvým OOS oknom); K < 2 → WF neprejde;
* `M3T50` — K = min(⌊E / 50⌋, ⌊OOS mesiacov / 3⌋), K < 2 → neprejde.

Učenie každého okna = posledných 18/24 mesiacov pred ním (ako produkcia), rozdelené na 6-mesačné kúsky so
`aggregate="min"`. Rozpočet: produkčné pravidlo `300 / K` epoch na okno; pre kontrolu rozpočtu `…b75` = 75 na okno.

Brány WF (R2): `hard` = PF OOS, WFE, kladné okná a stabilita parametrov (produkcia); `diag` = bez stability
(stabilita sa eviduje); `perf` = stabilita parametrov nahradená **stabilitou OOS výkonnosti**: spojené OOS obchody
prvej aj druhej polovice okien (podľa času) majú PF ≥ 1,0. Skoky parametrov sa zapisujú vo všetkých variantoch.

Pravda: `true_net_B` / `true_net_L` = skutočná čistá stredná hodnota obchodu kandidáta v R (`World.true_mean_r`);
falošné schválenie = schválený kandidát s `true_net_B ≤ 0`.
"""

from __future__ import annotations

import math
import time
from datetime import date, timedelta
from typing import Any

from .runner import SyntheticRunner, params_of_config
from .world import REGF_CHOICES, REGIME_KINDS, SPACE, Scenario, World

__all__ = ["alt_job", "wf_custom", "scheme_tests", "WF_SCHEMES", "space_of", "n_eff"]

#: (meno, druh, hodnota, epoch na okno; None = produkčné 300 / K)
WF_SCHEMES: tuple[tuple[str, str, int, int | None], ...] = (
    ("prod", "prod", 0, None),
    ("K4", "fixed", 4, None), ("K6", "fixed", 6, None), ("K8", "fixed", 8, None),
    ("T30", "trades", 30, None), ("T50", "trades", 50, None), ("T100", "trades", 100, None),
    ("M3T50", "combo", 50, None),
    ("K8b75", "fixed", 8, 75), ("T30b75", "trades", 30, 75),
)
BUDGET = 300
MAX_WINDOWS = 24
COMBO_MONTHS = 3


def space_of(scn: Scenario) -> dict[str, str]:
    """Priestor hľadania: mriežka; pri režimových scenároch aj filter režimu (pole `kind` nosiča)."""
    return {**SPACE, "kind": ",".join(REGF_CHOICES)} if scn.kind in REGIME_KINDS else dict(SPACE)


def _pf(rows: list[dict[str, Any]]) -> float:
    gp = sum(r["profit_abs"] for r in rows if r["profit_abs"] > 0)
    gl = -sum(r["profit_abs"] for r in rows if r["profit_abs"] < 0)
    return gp / gl if gl > 0 else (math.inf if gp > 0 else 0.0)


def _add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, min(d.day, 28))


def _w(a: date, b: date) -> str:
    return f"{a:%Y%m%d}-{b:%Y%m%d}"


def _train_windows(test_start: date, months: int) -> list[str]:
    """Učenie pred testom: `months` mesiacov, 6-mesačné kúsky od začiatku (zvyšok < 3 mesiace k poslednému)."""
    od = _add_months(test_start, -months)
    out: list[tuple[date, date]] = []
    while od < test_start:
        do = min(_add_months(od, 6), test_start)
        if (test_start - do).days < 90:
            do = test_start
        out.append((od, do))
        od = do
    return [_w(a, b) for a, b in out]


def scheme_tests(market: str, kind: str, value: int, expected_oos: float | None) -> tuple[list[str], str | None]:
    """Testovacie okná schémy (bez pohľadu na výkonnosť). Vráti (okná, dôvod nevykonania)."""
    from ..register import MARKETS
    from ..walkforward import train_count, wf_windows

    m = MARKETS[market]
    if kind == "prod":
        return wf_windows(market)[train_count(market):], None
    l0 = date.fromisoformat(m.L[0])
    end = date.fromisoformat(m.L[1]) + timedelta(days=1)
    start = _add_months(l0, m.wf[0])
    days = (end - start).days
    if kind == "fixed":
        k = value
    else:
        if expected_oos is None:
            return [], "bez kandidáta"
        k = int(expected_oos // value)
        if kind == "combo":
            k = min(k, int(days / 30.44 // COMBO_MONTHS))
        if k < 2:
            return [], f"K = {k} < 2 (E = {expected_oos:.0f})"
        k = min(k, MAX_WINDOWS)
    edges = [start + timedelta(days=round(i * days / k)) for i in range(k + 1)]
    return [_w(a, b) for a, b in zip(edges, edges[1:])], None


def wf_custom(runner: Any, plan: Any, tests: list[str], train_months: int, epochs: int, seed: int) -> list[dict[str, Any]]:
    """WF s vlastnými testovacími oknami; fold = ten istý záznam ako `native_hyperopt.walk_forward(keep_trades=True)`."""
    from ..native_hyperopt import overrides, run_search
    from ..robust import window_days

    quiet = lambda *a, **k: None  # noqa: E731
    folds = []
    for i, test in enumerate(tests):
        ts = date(int(test[:4]), int(test[4:6]), int(test[6:8]))
        train = _train_windows(ts, train_months)
        s = run_search(runner, plan, None, train[-1], epochs=epochs, seed=seed + i, windows=train,
                       aggregate_how="min", select="best", fold=i, log=quiet)
        fold: dict[str, Any] = {"fold": i, "train": train, "test": test, "epochs": len(s.epochs)}
        if s.best is None:
            fold.update(params=None, trades=[], is_pnl_pct=0.0, is_days=sum(window_days(w) for w in train),
                        oos_days=window_days(test))
            folds.append(fold)
            continue
        params = overrides(plan, s.best.params)
        rows = runner.rows(params_of_config(params), test)
        per = s.best.windows or {}
        fold.update(params=params, trades=[{"close": r["close_date"], "pnl": r["profit_abs"], "gross": r["gross_abs"]}
                                           for r in rows],
                    is_pnl_pct=sum(float((per.get(w) or {}).get("pnl_pct") or 0.0) for w in train),
                    is_days=sum(window_days(w) for w in train), oos_days=window_days(test))
        folds.append(fold)
    return folds


def _coverage(world: World, cand: dict[str, float], tests: list[str]) -> dict[str, Any]:
    """Pokrytie okien WF kandidátom (len počty, nie výsledky): obchody okna podľa pozorovaného režimu 1/2/3 a dni okna."""
    from .runner import window_ts

    idx, _ = world.r_gross(cand)
    out = []
    for w in tests:
        a, b = window_ts(w)
        k = idx[(world.t_open[idx] >= a) & (world.t_open[idx] < b)]
        out.append([int((world.obs[k] == r).sum()) for r in (1, 2, 3)])
    return {"by_regime": out, "min_regime_trades": min((min(x) for x in out), default=0)}


def _perf_stable(folds: list[dict[str, Any]]) -> bool:
    """Stabilita OOS výkonnosti (R2, variant 3): PF spojených OOS obchodov 1. aj 2. polovice okien ≥ 1,0."""
    h = len(folds) // 2
    if h < 1:
        return False

    def pf(fs: list[dict[str, Any]]) -> float:
        p = [float(t["pnl"]) for f in fs for t in f.get("trades") or []]
        gp, gl = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
        return gp / gl if gl > 0 else (math.inf if gp > 0 else 0.0)

    return pf(folds[:h]) >= 1.0 and pf(folds[h:]) >= 1.0


def _gate(runner: Any, cfg: dict[str, float], space: dict[str, str], l_range: str, *,
          numeric_only: bool = False) -> dict[str, Any]:
    """Brána plató V2. `numeric_only` (ALT2, plató pri režimoch): kategorický filter režimu nie je sused —
    susedia menia len numerické parametre, filter ostáva."""
    from ..plateau import v2_gate, v2_neighbours

    center = _pf(runner.rows(cfg, l_range))
    pfs = []
    for n in v2_neighbours(dict(space), _as_knobs(cfg)):
        if numeric_only and "kind" in n["params"]:
            continue
        rows = runner.rows(params_of_config({**_as_knobs(cfg), **n["params"]}), l_range)
        pfs.append(_pf(rows) if rows else 0.0)
    g = v2_gate(center, pfs)
    return {"passed": bool(g["passed"]), "median_ratio": g.get("median_ratio"), "min_ratio": g.get("min_ratio")}


def _as_knobs(params: dict[str, float]) -> dict[str, Any]:
    """Parametre sveta -> hodnoty polí nosiča (filter režimu späť na `kind`)."""
    out: dict[str, Any] = {k: v for k, v in params.items() if k != "regf"}
    if "regf" in params:
        out["kind"] = REGF_CHOICES[int(params["regf"])]
    return out


def n_eff(xs: list[float], max_lag: int = 20) -> dict[str, Any]:
    """Efektívny počet nezávislých pozorovaní radu výsledkov obchodov (v poradí uzavretia):
    n_eff = n / (1 + 2 Σ ρ_k), k = 1 … K, kde K je posledné oneskorenie pred prvým ρ_k ≤ 0 (najviac `max_lag`);
    záporná autokorelácia sa nezapočíta (n_eff ≤ n, konzervatívne). Vráti aj ρ₁."""
    n = len(xs)
    if n < 3:
        return {"n": n, "n_eff": float(n), "rho1": None}
    m = sum(xs) / n
    d = [x - m for x in xs]
    v = sum(x * x for x in d)
    if v <= 0:
        return {"n": n, "n_eff": float(n), "rho1": None}
    rho = [sum(d[i] * d[i + k] for i in range(n - k)) / v for k in range(1, min(max_lag, n - 1) + 1)]
    acc = 0.0
    for r in rho:
        if r <= 0:
            break
        acc += r
    return {"n": n, "n_eff": n / (1 + 2 * acc), "rho1": rho[0] if rho else None}


def alt_job(scn: Scenario, seed: int, amp: float, *, epochs4: int = 200, runner_cls: type = SyntheticRunner,
            unified: bool = False, schemes: tuple[str, ...] | None = None, early_exit: bool = False,
            world: World | None = None, min_trades: int = 50, few_trades: bool = False,
            space: dict[str, str] | None = None, search_hook: Any = None, select_fn: Any = None) -> dict[str, Any]:
    """Všetky komponenty alternatív na jednom svete (`world` = hotový svet, napr. s degradáciou E2; inak
    `World(scn, seed, amp)`). `unified` = rýchly model zjednotený s emulátorom (jedna pozícia
    naraz; náklad nesie scenár) — pre porovnanie s `runner_cls=EmulatedRunner`. `early_exit` = po neúspešnom
    kroku 4 (spoločnom pre všetky varianty) sa ďalšie kroky nepočítajú; rozhodnutie žiadneho variantu sa nemení.
    `min_trades` a `few_trades` = výnimka § 16 (E3-C): dno hľadania 20 za rok, kandidát s 20/rok, trezor t_req + 0,5.
    E4 (56_METODIKA_E4.md): `space` = vlastný priestor hľadania (menej parametrov; ostatné drží svet), `select_fn(s,
    plan)` = iný výber kandidáta z hotového hľadania (parametre epochy alebo None = produkčný), `search_hook(s, plan,
    runner, cand, best)` = záznam z hľadania do `rec["search"]`. Bez nich je beh totožný s doterajším."""
    from ..hyperopt import build_plan
    from ..native_hyperopt import overrides, run_search
    from ..overfit import candidate_ok
    from ..register import MARKETS
    from ..robust import evaluate as robust_evaluate, window_days
    from ..vault import evaluate as vault_evaluate
    from ..walkforward import wf_gates
    from .pipeline import _terciles, market_constants

    mc = market_constants(scn.market)
    space = dict(space) if space is not None else space_of(scn)
    t0 = time.perf_counter()
    world = world if world is not None else World(scn, seed, amp=amp)
    kw = {"one_position": True} if unified and runner_cls is SyntheticRunner else {}
    runner = runner_cls(world, **kw)
    quiet = lambda *a, **k: None  # noqa: E731
    rec: dict[str, Any] = {"kind": "alt", "scenario": scn.id, "seed": seed, "unified": unified,
                           "runner": runner_cls.__name__, "steps": {}, "times": {}}
    st, tm = rec["steps"], rec["times"]

    def years_of(params: dict[str, float]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
        roky, rows = {}, []
        for w in mc["L"]:
            r = runner.rows(params, w)
            roky[w] = {"pf": _pf(r), "trades": len(r), "months": window_days(w) / 30.44}
            rows += r
        return roky, rows

    # krok 4
    t = time.perf_counter()
    plan4 = build_plan(space, strategy="aosapt", goal="break_even", min_trades=min_trades)
    s = run_search(runner, plan4, None, mc["L_range"], epochs=epochs4, seed=seed, windows=mc["L"],
                   aggregate_how="min", select="plateau", log=quiet)
    tm["k4"] = time.perf_counter() - t
    if s.best is None:
        st["k4"] = {"passed": False, "reason": "bez víťaza"}
        rec["seconds"] = time.perf_counter() - t0
        return rec
    cand = params_of_config(overrides(plan4, s.best.params))
    best_no = (s.plateau or {}).get("best_epoch", s.best.number)
    best_ep = next((e for e in s.epochs if e.number == best_no), s.best)
    best = params_of_config(overrides(plan4, best_ep.params))
    if search_hook is not None:
        rec["search"] = search_hook(s, plan4, runner, cand, best)
    if select_fn is not None:
        hp = select_fn(s, plan4)
        if hp is not None:
            cand = params_of_config(overrides(plan4, hp))
    roky4, rows4 = years_of(cand)
    ne4 = n_eff([r["profit_abs"] for r in rows4])
    st["k4"] = {"passed": bool(candidate_ok(_pf(rows4), roky4, few_trades=few_trades)), "pf": _pf(rows4), "trades": len(rows4),
                "params": cand, "best": best, "same_choice": cand == best, "n_eff": ne4["n_eff"], "rho1": ne4["rho1"],
                "years": {w: y["trades"] for w, y in roky4.items()}}
    rec["truth"] = {"cand_net_B": world.true_mean_r(cand, "B"), "cand_net_L": world.true_mean_r(cand, "L"),
                    "cand_gross_B": world.true_mean_r(cand, "B", net=False), "cand_g": world.edge_of(cand),
                    "opt_net_B": world.true_mean_r(world.opt_params(), "B"),
                    "cand_regf": cand.get("regf")}
    if early_exit and not st["k4"]["passed"]:
        rec["early_exit"] = True
        rec["seconds"] = time.perf_counter() - t0
        return rec

    # krok 5: tri varianty
    t = time.perf_counter()
    st["k5"] = {"prod": _gate(runner, cand, space, mc["L_range"])}
    tm["k5_prod"] = time.perf_counter() - t
    t = time.perf_counter()
    st["k5"]["best"] = st["k5"]["prod"] if cand == best else _gate(runner, best, space, mc["L_range"])
    tm["k5_best"] = time.perf_counter() - t
    st["k5"]["cat"] = _gate(runner, cand, space, mc["L_range"], numeric_only=True) if "kind" in space \
        else st["k5"]["prod"]

    # krok 6: schémy WF × brány
    m = MARKETS[scn.market]
    l0 = date.fromisoformat(m.L[0])
    first = _w(l0, _add_months(l0, m.wf[0]))
    n_first = len(runner.rows(cand, first))
    end = date.fromisoformat(m.L[1]) + timedelta(days=1)
    oos_days = (end - _add_months(l0, m.wf[0])).days
    first_days = (_add_months(l0, m.wf[0]) - l0).days
    expected = n_first / first_days * oos_days if first_days else None
    # výnimka § 16: aj WF učí s dnom 20 za rok (produkcia `--min-trades 20`, smernica/pipeline.py); inak predvolené dno
    plan6 = build_plan(space, strategy="aosapt", goal="break_even", min_trades=min_trades if few_trades else None)
    st["k6"] = {"expected_oos": expected}
    for name, kind, value, ep in WF_SCHEMES:
        if schemes is not None and name not in schemes:
            continue
        t = time.perf_counter()
        tests, why = scheme_tests(scn.market, kind, value, expected)
        if why:
            st["k6"][name] = {"skipped": why, "K": 0, "hard": False, "diag": False, "perf": False}
            tm[f"k6_{name}"] = time.perf_counter() - t
            continue
        epochs = ep or max(1, BUDGET // len(tests))
        folds = wf_custom(runner, plan6, tests, m.wf[0], epochs, seed)
        g = wf_gates(folds, plan6.knobs)
        per = [len(f.get("trades") or []) for f in folds]
        perf = _perf_stable(folds)
        st["k6"][name] = {
            "K": len(tests), "epochs": epochs, "oos_trades": sum(per), "oos_trades_min": min(per) if per else 0,
            "oos_trades_med": sorted(per)[len(per) // 2] if per else 0,
            **{k: bool(g.get(k)) for k in ("pf_ok", "wfe_ok", "positive_ok", "stable_ok")}, "perf_ok": perf,
            "pf_oos": g.get("pf_oos"), "wfe": g.get("wfe"), "positive": g.get("positive"),
            "jumps": len(g.get("param_jumps") or []),
            "hard": bool(g["passed"]), "diag": bool(g["pf_ok"] and g["wfe_ok"] and g["positive_ok"]),
            "perf": bool(g["pf_ok"] and g["wfe_ok"] and g["positive_ok"] and perf),
            "fold_g": [world.edge_of(params_of_config(f["params"])) if f.get("params") else None for f in folds],
            "fold_trades": per, "coverage": _coverage(world, cand, tests),
        }
        tm[f"k6_{name}"] = time.perf_counter() - t

    # krok 9
    t = time.perf_counter()
    fee2 = runner_cls(world, cost_mult=2.0, **kw)
    dly = runner_cls(world, delay=True, **kw)
    base, wins, all_f2, all_d = [], [], [], []
    for w in mc["L"]:
        b, f2, d = runner.rows(cand, w), fee2.rows(cand, w), dly.rows(cand, w)
        base += b
        all_f2 += f2
        all_d += d
        wins.append({"window": w, "trades": len(b), "pf": _pf(b), "pf_fee2": _pf(f2), "trades_delay": len(d),
                     "pf_delay": _pf(d), "be": None})
    meas = {"windows": mc["L"], "fill": "v2", "skip_roll": "auto", "rows": wins, "base": base, "pf_fee2": _pf(all_f2),
            "pf_delay": _pf(all_d), "trades_delay": len(all_d), "terciles": _terciles(base), "t2": None}
    v = robust_evaluate(meas, profile="synthetic", trials=epochs4).verdict
    st["k9"] = {"passed": bool(v["fee2"] and v["delay"] and v["atr"]), **{k: bool(x) for k, x in v.items()}}
    tm["k9"] = time.perf_counter() - t

    # krok 8 (trezor sveta, nie produkčný: k a prah sa len čítajú)
    t = time.perf_counter()
    rows_b = runner.rows(cand, mc["B_range"])
    ve = vault_evaluate(rows_b, k=mc["k"], market=scn.market, timerange=mc["B_range"], regime_ok=True,
                        t_req_base=mc["t_req_base"], mc_paths=0, few_trades=few_trades)
    ne8 = n_eff([r["profit_abs"] for r in rows_b])
    st["k8"] = {"passed": ve["status"] in ("🟡", "✅"), "status": ve["status"], "t": ve["t"], "t_req": ve["t_req"],
                "pf": ve["pf"], "trades": ve["trades"], "n_eff": ne8["n_eff"], "rho1": ne8["rho1"]}
    tm["k8"] = time.perf_counter() - t
    rec["seconds"] = time.perf_counter() - t0
    return rec
