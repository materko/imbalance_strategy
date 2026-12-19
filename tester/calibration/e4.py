"""E4 — strata výhody pri výbere parametrov a korekcia odhadu PF (56_METODIKA_E4.md, verzia 2 z 19. 12. 2026).

Svet je `ProfileWorld` E3-C (profil 1h, frekvencia z kalibrovaných `e3c_params.json`, binárna rodina, MNQ) s dvoma
rozšíreniami bez zmeny generovania udalostí (56 § 2):
* **tvar optima** `siroke` (σ 0,30 ako E3-C), `uzke` (σ 0,15) a `dvojvrchol` (druhý vrchol 0,85, σ 0,18 z E2);
  udalosti, optimum aj druhý vrchol sú pri tom istom seede totožné — tvary sú párové;
* **menej optimalizovaných parametrov**: hľadanie len v prvých `free` parametroch mriežky, ostatné drží svet
  na optime (`fixed`).

Úlohy (56 § 3): `main` (tvar × PF × frekvencia, produkčný rozpočet 200 epoch, 5 parametrov), `var` (rozpočet 50 a 800,
2 a 3 parametre na tých istých svetoch), `boot` (K5: bootstrap celého hľadania po dňoch L), v potvrdzovacej stage
`e4c` ešte `conf` (korekcie) a `sel` (víťazný výber kandidáta celou cestou proti produkcii na tých istých svetoch).
Každá úloha nesie populačnú pravdu kandidáta aj optima a výbery kandidáta z toho istého hľadania (56 § 4).

Seedy: výberová sada 4 700 000 + PF · 20 000 + frekvencia · 2 000 + svet, potvrdzovacia to isté od 4 800 000,
dymové 4 995 000+ (56 § 5). Varianty, tvary a výbery sú na tých istých svetoch (spoločné náhodné čísla).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np

from .e3c import BASE_COST, ProfileWorld, _scn, amp_key
from .world import GRID, SPACE, Scenario, grid_x

SEED_SEL = 4_700_000
SEED_CONF = 4_800_000
SEED_SMOKE = 4_995_000
PF_STRIDE = 20_000
FREQ_STRIDE = 2_000
PROFILE = "hodinovy"
#: tvar optima: (druh, σ); None = σ druhu (stable 0,30; twopeak 0,18 v `world._shape`)
SHAPES = {"siroke": ("stable", None), "uzke": ("stable", 0.15), "dvojvrchol": ("twopeak", None)}
PFS = (1.00, 1.50, 1.75, 2.00)
FREQS = (100, 150, 250, 375)          # N na L ≈ 340 / 510 / 850 / 1 280, trezor ≈ 290 / 440 / 725 / 1 095
WORLDS_MAIN = 200
VAR_PFS = (1.00, 1.50)
VAR_FREQS = (150, 250)
VAR_WORLDS = 150
VARIANTS = {"b50": {"epochs4": 50}, "b800": {"epochs4": 800}, "p2": {"free": 2}, "p3": {"free": 3}}
BOOT_PFS = (1.50, 1.75)
BOOT_FREQ = 250
BOOT_WORLDS = 20
BOOT_REPS = 30
CONF_PFS = (1.50, 1.75, 2.00)
CONF_FREQS = (150, 250, 375)
CONF_WORLDS = 200
SEL_NULL_WORLDS = 400
SEL_FREQS = (100, 150, 250)       # 100/r = trezor ≈ 290 obchodov (Q8 pre Q7, 56 § 2.3)
SEL_PFS = (1.50, 1.75)
EPOCHS = 200
FREE_ORDER = tuple(GRID)              # len, slopeLen, bodyMin, atrMult, beR
SMOOTH_R = 0.15                       # RMS polomer okolia vyhladeného výberu v [0, 1] voľných parametrov
SMOOTH_MIN = 3
TOP_K = 10
SELECTORS = ("prod", "best", "smooth", "top10")
SELECTION_PATH = Path(__file__).resolve().parents[2] / "docs/audity/2026-12-14-alternativy-smernice/57_E4_VYBER.json"


@dataclass
class E4World(ProfileWorld):
    """`ProfileWorld` s tvarom optima `shape_kind` / `shape_width` a parametrami `fixed` drženými na optime."""

    shape_kind: str = "stable"
    shape_width: float | None = None
    fixed: dict[str, float] | None = None

    def __post_init__(self) -> None:
        base = self.scenario
        self.scenario = replace(base, kind="stable", width=None)
        super().__post_init__()
        self.scenario = replace(base, kind=self.shape_kind, width=self.shape_width)

    def _p(self, params: dict[str, Any]) -> dict[str, Any]:
        return {**self.fixed, **params} if self.fixed else params

    def rows(self, params: dict[str, Any], *a: Any, **k: Any) -> list[dict[str, Any]]:
        return super().rows(self._p(params), *a, **k)

    def r_gross(self, params: dict[str, Any], **k: Any) -> Any:
        return super().r_gross(self._p(params), **k)

    def _one_position(self, params: dict[str, Any], idx: np.ndarray) -> np.ndarray:
        return super()._one_position(self._p(params), idx)

    def truth(self, params: dict[str, Any], window: tuple[float, float]) -> dict[str, Any]:
        return super().truth(self._p(params), window)

    def edge_of(self, params: dict[str, Any]) -> float:
        return super().edge_of(self._p(params))

    def true_mean_r(self, params: dict[str, Any], *a: Any, **k: Any) -> float | None:
        return super().true_mean_r(self._p(params), *a, **k)

    def gross_pf(self, params: dict[str, Any], window: tuple[float, float]) -> float | None:
        return super().gross_pf(self._p(params), window)


# ------------------------------------------------------------------------------------------------ výbery kandidáta
def _usable(s: Any) -> list[Any]:
    return [e for e in s.epochs if getattr(e, "usable", True) and e.loss is not None and math.isfinite(e.loss)]


def _x(plan: Any, hp: dict[str, Any], free: tuple[str, ...]) -> np.ndarray:
    from ..native_hyperopt import overrides
    from .runner import params_of_config

    p = params_of_config(overrides(plan, hp))
    return np.array([grid_x({**{k: GRID[k][0] for k in GRID}, **p})[FREE_ORDER.index(k)] for k in free])


def select_smooth(s: Any, plan: Any, free: tuple[str, ...]) -> dict[str, Any] | None:
    """Vyhladený výber (56 § 3.2): epocha s najmenšou priemernou stratou epoch v RMS okolí `SMOOTH_R` voľných
    parametrov (vrátane seba, aspoň `SMOOTH_MIN` epoch); bez takej epochy None (= produkčný kandidát)."""
    ep = _usable(s)
    if not ep:
        return None
    X = np.array([_x(plan, e.params, free) for e in ep])
    L = np.array([e.loss for e in ep], float)
    d = np.sqrt(((X[:, None, :] - X[None, :, :]) ** 2).mean(axis=2))
    near = d <= SMOOTH_R + 1e-12
    cnt = near.sum(axis=1)
    sm = np.where(cnt >= SMOOTH_MIN, (near * L[None, :]).sum(axis=1) / np.maximum(cnt, 1), np.inf)
    if not np.isfinite(sm).any():
        return None
    i = int(np.argmin(sm))
    return dict(ep[i].params)


def select_top(s: Any, plan: Any, free: tuple[str, ...]) -> dict[str, Any] | None:
    """Ťažisko `TOP_K` najlepších epoch vo voľných parametroch, zaokrúhlené na mriežku (56 § 3.2)."""
    ep = sorted(_usable(s), key=lambda e: e.loss)[:TOP_K]
    if not ep:
        return None
    X = np.array([_x(plan, e.params, free) for e in ep]).mean(axis=0)
    attr = {kn.name: kn.attr for kn in plan.knobs}          # epocha nesie `hp_len`…, ťažisko musí ísť pod ne (N1)
    out = dict(ep[0].params)
    for k, xv in zip(free, X):
        lo, hi, st = GRID[k]
        if k not in attr or attr[k] not in out:
            raise KeyError(f"e4 top10: parameter {k} nie je medzi knobmi plánu ({sorted(attr)})")
        out[attr[k]] = round(lo + round(float(xv) * (hi - lo) / st) * st, 10)
    return out


SELECT_FN = {"smooth": select_smooth, "top10": select_top}


def _pf(rows: list[dict[str, Any]]) -> float | None:
    gp = sum(r["profit_abs"] for r in rows if r["profit_abs"] > 0)
    gl = -sum(r["profit_abs"] for r in rows if r["profit_abs"] < 0)
    return gp / gl if gl > 0 else None


def _hook(world: E4World, per: dict[str, tuple[float, float]], free: tuple[str, ...], l_range: str,
          space: dict[str, str]) -> Any:
    """Záznam z hľadania: výbery kandidáta s pravdou a realizáciou, susedia produkčného kandidáta pre K2."""
    from ..native_hyperopt import overrides
    from ..plateau import v2_neighbours
    from .alternatives import _as_knobs
    from .runner import params_of_config

    def info(runner: Any, p: dict[str, float]) -> dict[str, Any]:
        rows = runner.rows(p, l_range)
        return {"params": p, "g": world.edge_of(p), "pf_L": _pf(rows), "n_L": len(rows),
                "true_L": world.truth(p, per["L"]).get("pf"), "true_B": world.truth(p, per["B"]).get("pf")}

    def hook(s: Any, plan: Any, runner: Any, cand: dict[str, float], best: dict[str, float]) -> dict[str, Any]:
        sel = {"prod": info(runner, cand), "best": info(runner, best)}
        for name, fn in SELECT_FN.items():
            hp = fn(s, plan, free)
            sel[name] = info(runner, params_of_config(overrides(plan, hp))) if hp is not None else None
        nb = []
        for n in v2_neighbours(dict(space), _as_knobs(cand)):
            rows = runner.rows(params_of_config({**_as_knobs(cand), **n["params"]}), l_range)
            nb.append([_pf(rows), len(rows)])
        ep = _usable(s)
        distinct = len({tuple(sorted(e.params.items())) for e in ep})
        return {"selectors": sel, "neighbours": nb, "epochs_usable": len(ep), "distinct": distinct}

    return hook


# ------------------------------------------------------------------------------------------------ K5 bootstrap
class BootRunner:
    """Obchody konfigurácie s váhami dní L (bootstrap po dňoch): riadok dňa d sa zopakuje w_d-krát."""

    def __init__(self, base: Any, weights: dict[str, int]) -> None:
        self.base, self.w = base, weights
        self.fill_mode, self.fee, self.inst, self.spec = base.fill_mode, base.fee, base.inst, base.spec
        self.workers, self.calls = base.workers, 0

    def params_of(self, config: str) -> dict[str, float]:
        return self.base.params_of(config)

    def rows(self, params: dict[str, Any], window: str) -> list[dict[str, Any]]:
        out = []
        for r in self.base.rows(params, window):
            out += [r] * self.w.get(r["open_date"][:10], 0)
        return out

    def run_many(self, items: Any) -> list[dict[str, Any]]:
        self.calls += len(items)
        return [{"rows": self.rows(self.params_of(c), w)} for c, w in items]


def _boot(world: E4World, runner: Any, plan: Any, mc: dict[str, Any], cand: dict[str, float], seed: int,
          epochs: int) -> dict[str, Any]:
    """K5 (56 § 3.1): optimizmus = priemer cez B bootstrapov [PF víťaza bootstrapu na bootstrape − jeho PF na L];
    odhad = PF kandidáta na L − optimizmus. Dni L = kalendárne dni s obchodom ktorejkoľvek udalosti sveta v L."""
    from ..native_hyperopt import overrides, run_search
    from .runner import params_of_config

    from datetime import datetime, timezone

    rows_all = runner.rows(cand, mc["L_range"])
    days = sorted({datetime.fromtimestamp(float(t), timezone.utc).date().isoformat()
                   for t in world.t_open[world.in_L]})
    rng = np.random.default_rng([seed, 55])
    opt = []
    for b in range(BOOT_REPS):
        cnt = rng.multinomial(len(days), np.full(len(days), 1.0 / len(days)))
        br = BootRunner(runner, dict(zip(days, (int(c) for c in cnt))))
        s = run_search(br, plan, None, mc["L_range"], epochs=epochs, seed=seed + 1000 + b, windows=mc["L"],
                       aggregate_how="min", select="plateau", log=lambda *a, **k: None)
        if s.best is None:
            opt.append(None)
            continue
        cb = params_of_config(overrides(plan, s.best.params))
        pb, po = _pf(br.rows(cb, mc["L_range"])), _pf(runner.rows(cb, mc["L_range"]))
        opt.append(None if pb is None or po is None else pb - po)
    ok = [o for o in opt if o is not None]
    pf_l = _pf(rows_all)
    return {"optimism": opt, "k5": (pf_l - float(np.mean(ok))) if ok and pf_l is not None else None,
            "pf_L": pf_l, "reps_ok": len(ok)}


# ------------------------------------------------------------------------------------------------ úloha
def run_job(job: dict[str, Any], amps: dict[str, float]) -> dict[str, Any]:
    from ..hyperopt import build_plan
    from .alternatives import alt_job
    from .e2 import _wr, periods
    from .pipeline import market_constants
    from .runner import SyntheticRunner

    pf = job["pf_target"]
    amp = amps[amp_key("binary", pf, BASE_COST)]
    scn = Scenario(**_scn(pf, "binary", "MNQ", BASE_COST))
    kind, width = SHAPES[job["shape"]]
    world = E4World(scn, job["world_seed"], amp=amp, profile=PROFILE, per_year=float(job["per_year"]), rho=0.0,
                    shape_kind=kind, shape_width=width)
    free = FREE_ORDER[: job.get("free", len(FREE_ORDER))]
    if len(free) < len(FREE_ORDER):
        opt = world.opt_params()
        world.fixed = {k: opt[k] for k in FREE_ORDER if k not in free}
    space = {k: SPACE[k] for k in free}
    mc = market_constants(scn.market)
    per = periods(scn.market)
    epochs = int(job.get("epochs4", EPOCHS))
    out: dict[str, Any] = {}
    if job["kind"] == "e4boot":
        from ..native_hyperopt import overrides, run_search
        from .runner import params_of_config

        runner = SyntheticRunner(world, one_position=True)
        plan = build_plan(space, strategy="aosapt", goal="break_even", min_trades=50)
        s = run_search(runner, plan, None, mc["L_range"], epochs=epochs, seed=job["seed"], windows=mc["L"],
                       aggregate_how="min", select="plateau", log=lambda *a, **k: None)
        if s.best is None:
            out["boot"] = None
        else:
            cand = params_of_config(overrides(plan, s.best.params))
            out["cand"] = cand
            out["boot"] = _boot(world, runner, plan, mc, cand, job["seed"], epochs)
            out["truth_B"] = world.truth(cand, per["B"]).get("pf")
    else:
        sel = job.get("select") or "prod"

        def select_fn(s: Any, plan: Any) -> dict[str, Any] | None:
            if sel == "best":
                no = (s.plateau or {}).get("best_epoch", s.best.number)
                return dict(next((e for e in s.epochs if e.number == no), s.best).params)
            return SELECT_FN[sel](s, plan, free)
        out = alt_job(scn, job["seed"], amp, unified=True, epochs4=epochs, schemes=("prod",), early_exit=False,
                      world=world, space=space, search_hook=_hook(world, per, free, mc["L_range"], space),
                      select_fn=None if sel == "prod" else select_fn)
        cand = (out.get("steps") or {}).get("k4", {}).get("params")
        if cand:
            runner = SyntheticRunner(world, one_position=True)
            out["truth_e2"] = {k: world.truth(cand, per[k]) for k in ("L", "WF", "B")}
            out["truth_e2"]["opt_L"] = world.truth(world.opt_params(), per["L"])
            out["truth_e2"]["opt_B"] = world.truth(world.opt_params(), per["B"])
            out["truth_e2"]["gross_B"] = world.gross_pf(cand, per["B"])            # PF pred nákladmi (56 § 4.1)
            out["truth_e2"]["opt_gross_B"] = world.gross_pf(world.opt_params(), per["B"])
            out["realized"] = {k: {"pf": _pf(r := runner.rows(cand, _wr(*per[k]))), "n": len(r)}
                               for k in ("L", "WF", "B")}
    for k in ("part", "shape", "pf_target", "per_year", "variant", "free", "epochs4", "select", "world_seed"):
        out[k] = job.get(k)
    out["profile"] = PROFILE
    return out


# ------------------------------------------------------------------------------------------------ plán
def _seed(base: int, pf: float, freq: int, i: int) -> int:
    return base + PFS.index(pf) * PF_STRIDE + FREQS.index(freq) * FREQ_STRIDE + i


def _job(part: str, base: int, shape: str, pf: float, freq: int, i: int, **kw: Any) -> dict[str, Any]:
    ws = _seed(base, pf, freq, i)
    j = {"kind": "e4", "part": part, "shape": shape, "pf_target": pf, "per_year": freq, "world_seed": ws, "seed": ws,
         "epochs4": EPOCHS, "free": len(FREE_ORDER), "variant": "base", "select": "prod", **kw}
    return j


def _finish(jobs: list[dict[str, Any]], lo: int, hi: int) -> list[dict[str, Any]]:
    for j in jobs:
        if not lo <= j["seed"] <= hi:
            raise ValueError(f"e4: seed {j['seed']} mimo {lo} – {hi}")
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    keys = [j["key"] for j in jobs]
    if len(set(keys)) != len(keys):
        raise ValueError("e4: duplicitné úlohy")
    return jobs


def plan() -> list[dict[str, Any]]:
    """Výberová sada (stage `e4`, 56 § 3)."""
    jobs: list[dict[str, Any]] = []
    for shape in SHAPES:
        for pf in PFS:
            for f in FREQS:
                for i in range(WORLDS_MAIN):
                    jobs.append(_job("main", SEED_SEL, shape, pf, f, i))
        for pf in VAR_PFS:
            for f in VAR_FREQS:
                for v, kw in VARIANTS.items():
                    for i in range(VAR_WORLDS):
                        jobs.append(_job("var", SEED_SEL, shape, pf, f, i, variant=v, **kw))
        for pf in BOOT_PFS:
            for i in range(BOOT_WORLDS):
                jobs.append({**_job("boot", SEED_SEL, shape, pf, BOOT_FREQ, i), "kind": "e4boot"})
    return _finish(jobs, SEED_SEL, SEED_CONF - 1)


def selection() -> dict[str, Any]:
    return json.loads(SELECTION_PATH.read_text(encoding="utf-8"))


def conf_plan(sel: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Potvrdzovacia sada (stage `e4c`, 56 § 2.3): korekcie na nových svetoch a víťazný výber (ak je) celou cestou
    proti produkcii na tých istých svetoch (`conf`, pri 100/r `selprod`). Závisí len od commitnutého
    `57_E4_VYBER.json`."""
    sel = sel if sel is not None else selection()
    jobs: list[dict[str, Any]] = []
    for shape in SHAPES:
        for pf in CONF_PFS:
            for f in CONF_FREQS:
                for i in range(CONF_WORLDS):
                    jobs.append(_job("conf", SEED_CONF, shape, pf, f, i))
        win = sel.get("selector")
        if win:
            for f in SEL_FREQS:
                for i in range(SEL_NULL_WORLDS):
                    jobs.append(_job("selnull", SEED_CONF, shape, 1.00, f, i))
                    jobs.append(_job("selnull", SEED_CONF, shape, 1.00, f, i, select=win, variant=f"sel-{win}"))
                for pf in SEL_PFS:
                    for i in range(CONF_WORLDS):
                        jobs.append(_job("sel", SEED_CONF, shape, pf, f, i, select=win, variant=f"sel-{win}"))
                        if f not in CONF_FREQS:   # produkčný pár mimo `conf` (100/r); do korekcií nevstupuje
                            jobs.append(_job("selprod", SEED_CONF, shape, pf, f, i))
    return _finish(jobs, SEED_CONF, SEED_CONF + 99_999)


def smoke_plan() -> list[dict[str, Any]]:
    """Dymový beh (stage `e4_smoke`, 56 § 5): z každej časti, tvaru, PF, frekvencie a variantu 1 svet na seedoch
    4 995 000+; potvrdzovacia časť s výberom `smooth` (len test kódu, nič sa z neho nevyberá)."""
    seen: set[tuple] = set()
    picked: list[dict[str, Any]] = []
    for j in plan() + conf_plan({"selector": "smooth"}):
        k = (j["kind"], j["part"], j["shape"], j["pf_target"], j["per_year"], j["variant"], j["select"])
        if k not in seen:
            seen.add(k)
            picked.append(j)
    keep = {j["world_seed"] for j in picked if j["part"] in ("selnull", "sel")}
    picked += [j for j in conf_plan({"selector": "smooth"}) if j["world_seed"] in keep and j not in picked]
    remap: dict[int, int] = {}
    out = []
    for j in picked:      # prečíslovanie zachová párovanie (ten istý pôvodný svet = ten istý dymový seed)
        ws = remap.setdefault(j["world_seed"], SEED_SMOKE + len(remap))
        out.append({**{x: v for x, v in j.items() if x != "key"}, "world_seed": ws, "seed": ws})
    return _finish(out, SEED_SMOKE, 4_999_999)
