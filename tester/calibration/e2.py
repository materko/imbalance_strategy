"""Výskumná fáza E2 a E2-AC (schválenie 15. 12. 2026): postupná degradácia výhody, ochranný prínos WF a sériová
závislosť výsledkov.

Metodika: `docs/audity/2026-12-14-alternativy-smernice/16_METODIKA_E2.md`. Svet je svet potvrdenia r150 (binárna
rodina RR 1,5, MNQ, 1 000 obchodov na L, náklad fill v2, amplitúda z `confirm_alt/calibration.json`), predĺžený
o **syntetické obdobie po trezore** (`POST_MONTHS`), ktoré žiadny krok smernice nevidí. Na ňom sa meria výhoda
v čase nasadenia.

**Degradácia** (`DegradedWorld`): násobok hrubej výhody m(t) na udalosť, prípadne prirážka nákladu Δc(t):

| tvar | m(t) po nástupe | čo je cieľová úroveň T |
|---|---|---|
| `sudden` | κ(T) | čistý PF optima po nástupe = na konci B = po B |
| `linear` | lineárne 1 → κ(T) od nástupu po koniec B, potom κ(T) | PF optima na konci B (= po B) |
| `regime` | pozorovaný režim `keep` 1, ostatné (3κ − 1) / 2 | priemer v B ≈ po B (podiel režimov ≈ 1/3) |
| `gap` | stredná tretina B κ(min(T, 1,00)), ostatné κ(T) | PF optima mimo medzery v B (= na konci B = po B) |
| `cost` | m = 1, náklad c' − c so stálym hrubým p optima L | čistý PF v B = po B |

κ(T) = μ_g(T) / μ_g(1,50), μ_g(PF) = p(PF)(1 + RR) − 1, p(PF) = PF(1 + c) / ((RR − c) + PF(1 + c)) — binárna rodina
je v p lineárna, takže priemer optima cez svety má cieľový PF presne (overí sa na nezávislej vzorke, `verify`).

**Sériová závislosť (E2-AC):** skrytý stav spoločný všetkým konfiguráciám — dvojstavový Markov po obchodných
dňoch (p ± δ, prepnutie q za deň; q > 0,5 = striedanie dní); `vol` =
veľkosť výsledku × volatilita dňa (log-AR(1) sveta, priemer 1). Marginálne p sa nemení, populačný PF tiež nie.

**Pravda** (`truth`): populačný čistý PF kandidáta = Σ p_i (RR·s_i − c_i) / Σ (1 − p_i)(s_i + c_i) nad jeho
udalosťami (jedna pozícia naraz, ako obchoduje) v období; p_i bez skrytého stavu (marginálne).

Úloha (`run_job`): `alternatives.alt_job` nad týmto svetom (schémy WF prod a K8, bez skorého konca, zjednotený
model) + zložky trezoru (`e0.vault_parts`) + pravda a realizovaný PF po obdobiach. Varianty (produkcia, K8 · diag,
bez WF, bez trezoru, bez kroku 4) sa skladajú až v reporte z tých istých krokov.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

import numpy as np

from .world import RISK, Scenario, World, _seed, _ts

SEED_BASE = 3_400_000            # vývojový podrozsah E2 (3 400 000 – 3 599 999)
AC_SEED_BASE = 3_500_000         # E2-AC
CELL_STRIDE = 1_000
LEVELS = (1.50, 1.40, 1.30, 1.20, 1.15, 1.10, 1.05, 1.00, 0.95, 0.90, 0.80)
PROTECT_LEVELS = (1.00, 0.95, 0.90, 0.80)
#: (meno, tvar, nástup)
REGIMES: tuple[tuple[str, str, str], ...] = (
    ("sudden_wf", "sudden", "wf"), ("sudden_trans", "sudden", "trans"), ("sudden_inside", "sudden", "inside"),
    ("linear_wf", "linear", "wf"), ("linear_trans", "linear", "trans"), ("linear_inside", "linear", "inside"),
    ("regime_trans", "regime", "trans"), ("gap_trans", "gap", "trans"), ("cost_trans", "cost", "trans"),
)
POWER_N = 200
PROTECT_N = 400
POST_MONTHS = 12
SCHEMES = ("prod", "K8")
#: E2-AC (16_METODIKA_E2.md § 7): (meno, tvar, úroveň, závislosť); δ a q z pilotu (seedy 800 000+) a z diagnostiky
#: reálnych hypotéz na L (15_L_DIAGNOSTIKA.md), zapísané pred behom
AC_N = 170
AC_SCENARIOS: tuple[tuple[str, str, float, dict[str, Any]], ...] = (
    ("ac_weak", "sudden", 1.00, {"type": "markov", "delta": 0.12, "flip": 0.05}),
    ("ac_mid", "sudden", 1.00, {"type": "markov", "delta": 0.17, "flip": 0.05}),
    ("ac_strong", "sudden", 1.00, {"type": "markov", "delta": 0.29, "flip": 0.05}),
    ("ac_neg", "sudden", 1.00, {"type": "markov", "delta": 0.28, "flip": 0.95}),
    ("ac_cluster", "sudden", 1.00, {"type": "markov", "delta": 0.12, "flip": 0.02}),
    ("ac_vol", "sudden", 1.00, {"type": "markov", "delta": 0.17, "flip": 0.05, "vol": True, "vol_gamma": 0.2}),
    ("ac_lin", "linear", 1.00, {"type": "markov", "delta": 0.17, "flip": 0.05}),
)


def base_scenario() -> Scenario:
    from .confirm_alt import BY_NAME, scenario_of

    return scenario_of(BY_NAME["r150"])


def p_of(pf: float, rr: float, c: float) -> float:
    return pf * (1 + c) / ((rr - c) + pf * (1 + c))


def mu_of(pf: float, rr: float, c: float) -> float:
    return p_of(pf, rr, c) * (1 + rr) - 1


def kappa(level: float, rr: float, c: float) -> float:
    return mu_of(level, rr, c) / mu_of(1.50, rr, c)


def cost_for(level: float, rr: float, c: float) -> float:
    """Náklad c' (v R), pri ktorom má hrubé p optima L (PF 1,50 pri c) čistý PF `level`."""
    p = p_of(1.50, rr, c)
    return (p * rr - level * (1 - p)) / (p + level * (1 - p))


def _add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, min(d.day, 28))


def periods(market: str = "MNQ") -> dict[str, tuple[float, float]]:
    """Obdobia v čase (od, do) v sekundách UTC: L, WF OOS (od konca prvého učenia), B, polovice B, posledné 3 mesiace
    B a obdobie po B."""
    from ..register import MARKETS

    m = MARKETS[market]
    l0, l1 = date.fromisoformat(m.L[0]), date.fromisoformat(m.L[1]) + timedelta(days=1)
    b0, b1 = date.fromisoformat(m.B[0]), date.fromisoformat(m.B[1]) + timedelta(days=1)
    tb0, tb1 = _ts(b0), _ts(b1)
    bm = _ts(b0 + timedelta(days=(b1 - b0).days // 2))      # stred B na polnoc (okná behov sú po dňoch)
    return {"L": (_ts(l0), _ts(l1)), "WF": (_ts(_add_months(l0, m.wf[0])), _ts(l1)), "B": (tb0, tb1),
            "B1": (tb0, bm), "B2": (bm, tb1), "B_last3": (_ts(_add_months(b1, -3)), tb1),
            "post": (tb1, _ts(_add_months(b1, POST_MONTHS)))}


def onset_ts(onset: str, market: str = "MNQ") -> float:
    p = periods(market)
    if onset == "wf":            # po 2/3 L, na polnoc
        return math.floor((p["L"][0] + 2 / 3 * (p["L"][1] - p["L"][0])) / 86400.0) * 86400.0
    if onset == "trans":
        return p["B"][0]
    return p["B2"][0]


@dataclass
class DegradedWorld(World):
    """Svet r150 s degradáciou výhody v čase a voliteľnou sériovou závislosťou (pozri modul)."""

    shape: str = "sudden"
    onset: str = "trans"
    level: float = 1.50
    ac: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        s = self.scenario
        from ..register import MARKETS

        m = MARKETS[s.market]
        b1 = date.fromisoformat(m.B[1]) + timedelta(days=1)
        if self.span is None:
            self.span = (m.L[0], (_add_months(b1, POST_MONTHS) - timedelta(days=1)).isoformat())
        super().__post_init__()
        rr, c = s.rr, s.cost_r
        per = periods(s.market)
        t = self.t_open
        ton = onset_ts(self.onset, s.market)
        tb0, tb1 = per["B"]
        k = kappa(self.level, rr, c)
        after = t >= ton
        mod = np.ones(self.n)
        dc = np.zeros(self.n)
        geo = np.random.default_rng(_seed("e2", self.seed, self.shape, self.onset, self.level))
        self.keep_regime = None
        if self.shape == "sudden":
            mod[after] = k
        elif self.shape == "linear":
            frac = np.clip((t - ton) / max(1.0, tb1 - ton), 0.0, 1.0)
            mod = np.where(after, 1.0 + (k - 1.0) * frac, 1.0)
        elif self.shape == "regime":
            self.keep_regime = int(geo.integers(1, 4))
            mod = np.where(after & (self.obs != self.keep_regime), (3 * k - 1) / 2, 1.0)
        elif self.shape == "gap":     # stredná tretina B bez výhody (čistý PF min(T, 1,00)), inak úroveň T
            km = kappa(min(self.level, 1.00), rr, c)
            third = (tb1 - tb0) / 3
            mid = (t >= tb0 + third) & (t < tb0 + 2 * third)
            mod = np.where(after, np.where(mid, km, k), 1.0)
        elif self.shape == "cost":
            dc = np.where(after, cost_for(self.level, rr, c) - c, 0.0)
        else:
            raise ValueError(f"neznámy tvar {self.shape}")
        self._m = mod
        self._dc = dc
        # sériová závislosť (E2-AC): dvojstavový Markov po obchodných dňoch
        self._shift = np.zeros(self.n)
        self._mag = np.ones(self.n)
        if self.ac:
            rng = np.random.default_rng(_seed("e2ac", self.ac, self.seed))
            if self.ac["type"] == "markov":
                # skrytý stav po obchodných dňoch (udalosti dňa ho zdieľajú); prepnutie s pravdepodobnosťou `flip`
                # na deň — `flip` > 0,5 = striedanie (záporná autokorelácia susedných dní)
                day = np.floor(self.t_open / 86400.0).astype(np.int64)
                days, inv = np.unique(day, return_inverse=True)
                flips = rng.uniform(0, 1, len(days)) < float(self.ac["flip"])
                st = np.where(np.cumsum(flips) % 2 == 0, 1.0, -1.0) * (1.0 if rng.uniform() < 0.5 else -1.0)
                self._shift = float(self.ac["delta"]) * st[inv]
            else:
                raise ValueError(f"neznáma závislosť {self.ac}")
            if self.ac.get("vol"):        # veľkosť výsledku ∝ volatilita dňa^γ (priemer 1 cez L ∪ B, bez obdobia po B)
                g = self.atr ** float(self.ac.get("vol_gamma", 1.0))
                self._mag = g / float(g[self.t_open < tb1].mean())

    def modifier(self) -> np.ndarray:
        return self._m

    def _outcome(self, idx: np.ndarray, x: np.ndarray, delay: bool) -> np.ndarray:
        s = self.scenario
        g = self._g(idx, x)
        mu = self.amp * g * self._m[idx] * (s.delay_keep if delay else 1.0)
        p = np.clip((1.0 + mu) / (1.0 + s.rr) + self._shift[idx], 0.0, 1.0)
        return np.where(self.u[idx] < p, s.rr, -1.0) * self._mag[idx]

    def rows(self, params: dict[str, Any], t_from: float, t_to: float, *, cost_mult: float = 1.0,
             delay: bool = False, one_position: bool = False) -> list[dict[str, Any]]:
        """Ako `World.rows`, ale náklad obchodu = (c + Δc udalosti) × `cost_mult`."""
        key = ("e2rows", tuple(sorted((k, float(v)) for k, v in params.items())), t_from, t_to, cost_mult, delay,
               one_position)
        if key in self._cache:
            return self._cache[key]
        base = World.rows(self, params, t_from, t_to, cost_mult=cost_mult, delay=delay, one_position=one_position)
        if not self._dc.any():
            self._cache[key] = base
            return base
        idx, _ = self.r_gross(params, delay=delay)
        if one_position:
            idx = idx[self._one_position(params, idx)]
        idx = idx[(self.t_open[idx] >= t_from) & (self.t_open[idx] < t_to)]
        idx = idx[np.argsort(self.t_close[idx], kind="stable")]
        out = []
        for row, e in zip(base, idx):
            fee = (self.scenario.cost_r + float(self._dc[e])) * RISK * cost_mult
            g = row["gross_abs"]
            out.append({**row, "fees_abs": round(fee, 2), "profit_abs": round(g - fee, 2),
                        "profit_ratio": (g - fee) / row["stake_amount"]})
        self._cache[key] = out
        return out

    # -- pravda --------------------------------------------------------------------------------------------------
    def truth(self, params: dict[str, Any], window: tuple[float, float]) -> dict[str, Any]:
        """Populačný čistý PF a stredná hodnota (R) konfigurácie v období — udalosti, ktoré by obchodovala."""
        s = self.scenario
        idx, _ = self.r_gross(params)
        idx = idx[self._one_position(params, idx)]
        idx = idx[(self.t_open[idx] >= window[0]) & (self.t_open[idx] < window[1])]
        if not len(idx):
            return {"pf": None, "mean_r": None, "n": 0}
        from .world import grid_x

        mu = self.amp * self._g(idx, grid_x(params)) * self._m[idx]
        p = np.clip((1.0 + mu) / (1.0 + s.rr), 0.0, 1.0)
        sz = self._mag[idx]
        c = s.cost_r + self._dc[idx]
        win = float((p * (s.rr * sz - c)).sum())
        loss = float(((1 - p) * (sz + c)).sum())
        mean = float((p * s.rr * sz - (1 - p) * sz - c).mean())
        return {"pf": win / loss if loss > 0 else None, "mean_r": mean, "n": int(len(idx)), "win": win, "loss": loss}


def world_of(job: dict[str, Any], amp: float) -> DegradedWorld:
    return DegradedWorld(Scenario(**job["scn"]), job["seed"], amp=amp, shape=job["shape"], onset=job["onset"],
                         level=job["level"], ac=job.get("ac"))


def _pf(rows: list[dict[str, Any]]) -> float | None:
    gp = sum(r["profit_abs"] for r in rows if r["profit_abs"] > 0)
    gl = -sum(r["profit_abs"] for r in rows if r["profit_abs"] < 0)
    return gp / gl if gl > 0 else None


def _wr(a: float, b: float) -> str:
    f = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y%m%d")  # noqa: E731
    return f"{f(a)}-{f(b)}"


def run_job(job: dict[str, Any], amp: float) -> dict[str, Any]:
    from .alternatives import alt_job
    from .e0 import vault_parts
    from .runner import SyntheticRunner

    scn = Scenario(**job["scn"])
    world = world_of(job, amp)
    out = alt_job(scn, job["seed"], amp, unified=True, epochs4=200, schemes=SCHEMES, early_exit=False, world=world)
    out.update(cell=job["cell"], regime=job["regime"], level=job["level"], part=job["part"])
    cand = (out.get("steps") or {}).get("k4", {}).get("params")
    if not cand:
        return out
    per = periods(scn.market)
    out["truth_e2"] = {k: world.truth(cand, w) for k, w in per.items()}
    pre = (per["L"][0], min(per["L"][1], onset_ts(job["onset"], scn.market)))
    out["truth_e2"]["L_pre"] = world.truth(cand, pre)
    out["truth_e2"]["opt_B"] = world.truth(world.opt_params(), per["B"])
    out["truth_e2"]["opt_post"] = world.truth(world.opt_params(), per["post"])
    runner = SyntheticRunner(world, one_position=True)
    out["realized"] = {k: {"pf": _pf(r := runner.rows(cand, _wr(*w))), "n": len(r)} for k, w in per.items()}
    out["vault"] = vault_parts(world, runner, cand, scn.market)
    out["keep_regime"] = world.keep_regime
    return out


def plan() -> list[dict[str, Any]]:
    """Pevný plán: E2 (9 režimov × 11 úrovní, nezávislé seedy na bunku) a E2-AC."""
    base = asdict(base_scenario())
    jobs: list[dict[str, Any]] = []
    for i, (name, shape, onset) in enumerate(REGIMES):
        for j, lvl in enumerate(LEVELS):
            n = PROTECT_N if lvl in PROTECT_LEVELS else POWER_N
            cell = i * len(LEVELS) + j
            jobs += [{"kind": "e2", "part": "e2", "scn": base, "seed": SEED_BASE + cell * CELL_STRIDE + w,
                      "cell": cell, "regime": name, "shape": shape, "onset": onset, "level": lvl}
                     for w in range(n)]
    for i, (name, shape, lvl, ac) in enumerate(AC_SCENARIOS):
        jobs += [{"kind": "e2", "part": "ac", "scn": base, "seed": AC_SEED_BASE + i * CELL_STRIDE + w, "cell": 1000 + i,
                  "regime": name, "shape": shape, "onset": "trans", "level": lvl, "ac": ac} for w in range(AC_N)]
    for j in jobs:
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    return jobs


VERIFY_SEED = 3_590_000          # overenie úrovní: koniec vývojového podrozsahu E2, mimo plánu


def verify(amp: float, *, worlds: int = 40, seed0: int = VERIFY_SEED) -> dict[str, Any]:
    """Overenie cieľovej úrovne na nezávislých svetoch (seedy mimo plánu): populačný PF optima v B a po B pre každý
    režim a úroveň (bez šumu výsledku — pravda je presná)."""
    scn = base_scenario()
    per = periods(scn.market)
    out: dict[str, Any] = {}
    for name, shape, onset in REGIMES:
        for lvl in LEVELS:
            vals = {"B": [], "post": [], "L": []}
            for w in range(worlds):
                world = DegradedWorld(scn, seed0 + w, amp=amp, shape=shape, onset=onset, level=lvl)
                op = world.opt_params()
                for k in vals:
                    vals[k].append(world.truth(op, per[k]))
            agg = {}
            for k, v in vals.items():   # zlúčené cez svety (súčty očakávaných výhier a strát) a medián svetov
                wsum = sum(x.get("win") or 0.0 for x in v)
                lsum = sum(x.get("loss") or 0.0 for x in v)
                agg[k] = {"pf_pooled": wsum / lsum if lsum > 0 else None,
                          "pf_med": float(np.median([x["pf"] for x in v if x["pf"] is not None]))}
            out[f"{name}|{lvl:.2f}"] = agg
    return out


def verify_problems(ver: dict[str, Any], tol: float = 0.02) -> list[str]:
    """Odchýlky overenia úrovní nad toleranciu (16_METODIKA_E2.md § 8): náhly a náklady v B aj po B (náhly vnútri B
    len po B), lineárny a dočasné zmiznutie po B, režimový v B; PF optima na L 1,50 pri nástupe na prechode a vnútri."""
    bad = []
    for name, shape, onset in REGIMES:
        for lvl in LEVELS:
            v = ver[f"{name}|{lvl:.2f}"]
            checks = {"sudden": ("B", "post"), "cost": ("B", "post"), "linear": ("post",), "regime": ("B",),
                      "gap": ("post",)}[shape]
            if shape == "sudden" and onset == "inside":
                checks = ("post",)
            for c in checks:
                if v[c]["pf_pooled"] is None or abs(v[c]["pf_pooled"] - lvl) > tol:
                    bad.append(f"{name} {lvl:.2f} {c} {v[c]['pf_pooled']}")
            if onset != "wf" and abs(v["L"]["pf_pooled"] - 1.50) > tol:
                bad.append(f"{name} {lvl:.2f} L {v['L']['pf_pooled']}")
    return bad
