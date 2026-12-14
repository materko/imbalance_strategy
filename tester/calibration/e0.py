"""Výskumná fáza E0 (schválenie 14. 12. 2026): doplnková diagnostika trezoru a kontrafaktuál kroku 4.

Metodika: `docs/audity/2026-12-14-alternativy-smernice/08_METODIKA_E0.md`. Dve časti, obe deterministické:

* **prepočet trezoru** (`kind = "vault_re"`) na svetoch `confirm_alt` — ten istý svet (scenár, seed, amplitúda) a ten
  istý kandidát kroku 4 z riadku potvrdenia; zapíšu sa zložky t (obchodné, HAC, mesačné), ktoré viaže, roky v pluse,
  šikmosť, n_eff, citlivosť na počet obchodov (skrátenie trezoru na prvých n obchodov) a pravda; stav sa musí
  zhodovať s pôvodným;
* **nové svety bez skorého konca** (`kind = "e0new"`): 300 svetov PF 1,30 / 1 000 (MNQ) a po 50 náročných núl
  „nulová čistá výhoda“ a „náhodné maximá“ (často neprejdú krokom 4), seedy 3 000 000 + i; celá cesta (`alt_job`,
  schémy prod a K8) aj pri neúspešnom kroku 4, plus zložky trezoru.

Vstup prepočtu je kópia `confirm_alt/runs.jsonl` v `e0/inputs/` (sha256 vo vstupoch behu).
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .world import Scenario

SEED_BASE = 3_000_000          # vývojová fáza E0–E3: 3 000 000 – 3 999 999, E0 = prvý podrozsah po 200 000
#: nové svety: (skupina confirm_alt, ktorej scenár sa použije, počet, podrozsah seedov)
NEW = (("r130", 300, 0), ("h_ncost", 50, 1_000), ("h_nmax", 50, 2_000))
NEW_N = sum(n for _, n, _ in NEW)
#: skupiny confirm_alt, ktoré sa prepočítajú (len svety po kroku 4 — iné trezor nemajú)
RE_GROUPS = ("r150", "r130", "m_ES", "m_6E", "m_MGC", "m_BTC", "g_runi", "g_rtrue",
             "h_nmax", "h_ncorr", "h_nwide", "h_lonly", "h_lpart", "h_nacorr", "h_garch", "h_rfake", "h_ncost",
             "u_n600", "u_n1000", "u_n2000", "u_ES", "u_MGC", "u_rnull")
#: skrátenie trezoru na prvých n obchodov v čase (kratší trezor: menej mesiacov, pod 24 mesiacov HAC)
TRUNC = (150, 300, 500)
K_GRID = (1, 10, 64, 167, 500)


def confirm_rows(path: Path) -> list[dict[str, Any]]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if "error" not in r and r.get("group") in RE_GROUPS and (r.get("steps") or {}).get("k4", {}).get("passed"):
            out.append(r)
    return out


def plan(confirm_path: Path) -> list[dict[str, Any]]:
    """Pevný plán (bez adaptívnej časti). Pred prvým behom (kópia vstupu ešte neexistuje) číta originál."""
    if not confirm_path.exists():
        confirm_path = confirm_path.parent.parent.parent / "confirm_alt" / "runs.jsonl"
    from .confirm_alt import BY_NAME, scenario_of

    jobs: list[dict[str, Any]] = []
    for r in sorted(confirm_rows(confirm_path), key=lambda x: (RE_GROUPS.index(x["group"]), x["seed"])):
        g = BY_NAME[r["group"]]
        jobs.append({"kind": "vault_re", "scn": asdict(scenario_of(g)), "seed": r["seed"], "group": r["group"],
                     "cand": r["steps"]["k4"]["params"], "orig": {"status": r["steps"]["k8"]["status"],
                                                                  "t": r["steps"]["k8"]["t"]}})
    for src, n, off in NEW:
        g = BY_NAME[src]
        jobs += [{"kind": "e0new", "scn": asdict(scenario_of(g)), "seed": SEED_BASE + off + i, "group": "n_" + src,
                  "model": "unified", "schemes": ["prod", "K8"], "epochs4": g.epochs4} for i in range(n)]
    for j in jobs:
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    return jobs


def _tstat(xs: list[float]) -> float:
    n = len(xs)
    if n < 3:
        return 0.0
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m / sd * math.sqrt(n) if sd > 0 else 0.0


def pf_net(world: Any, mu_gross: float | None) -> float | None:
    """Populačný čistý PF binárnej rodiny (+RR / −1 R, náklad c z každého obchodu) z hrubej strednej hodnoty μ_g:
    p̄ = (1 + μ_g) / (1 + RR), PF = p̄·(RR − c) / ((1 − p̄)·(1 + c)) — presné, lebo PF je lineárny v p (orezanie p
    do [0, 1] sa zanedbá). Iné rodiny (garch, regime) → None (treba nezávislý odhad)."""
    s = world.scenario
    if mu_gross is None or s.family != "binary":
        return None
    p = (1.0 + mu_gross) / (1.0 + s.rr)
    loss = (1.0 - p) * (1.0 + s.cost_r)
    return p * (s.rr - s.cost_r) / loss if loss > 0 else None


def vault_parts(world: Any, runner: Any, cand: dict[str, Any], market: str) -> dict[str, Any]:
    """Zložky trezoru pre kandidáta: presne ako `vault.evaluate` v `alternatives.alt_job` + rozklad."""
    from ..register import t_req as t_req_bonf
    from ..smernica.rules import bhy_t_req
    from ..vault import _years, evaluate, months_of, r_multiples, t_stats
    from .alternatives import n_eff
    from .pipeline import market_constants

    mc = market_constants(market)
    rows = runner.rows(cand, mc["B_range"])
    ve = evaluate(rows, k=mc["k"], market=market, timerange=mc["B_range"], regime_ok=True,
                  t_req_base=mc["t_req_base"], mc_paths=0)
    months = months_of(mc["B_range"])
    rs = r_multiples(rows)
    st = t_stats(rs, months)
    yrs = _years(rows, months)
    w_all = sum(d["weight"] for d in yrs.values())
    share = sum(d["weight"] for d in yrs.values() if d["pnl"] > 0) / w_all if w_all else 0.0
    ne = n_eff([r["profit_abs"] for r in rows])
    tm = st.get("t_monthly")
    req = ve["t_req"]
    binding = "mesačné" if tm is not None and tm < st["t_trades"] else ("obchodné" if tm is not None else "HAC")
    # kontrafaktuál zložiek (ostatné kritériá trezoru nezmenené): prejde t samo
    flags = {"t_trades_ok": st["t_trades"] >= req, "t_monthly_ok": tm is None or tm >= req,
             "t_hac_ok": st["t_hac"] >= req, "t_ok": st["t"] >= req, "n_ok": ve["trades"] >= (250 if (st.get("skew") or 0) < -1 else 150),
             "pf_ok": ve["pf"] >= 1.10, "years_ok": share >= 0.6}
    # citlivosť na N: skrátenie trezoru na prvých n obchodov v čase (menej mesiacov; pod 24 mesiacov HAC)
    trunc = {}
    for n in TRUNC:
        if len(rs) > n:
            sub = rs[:n]
            last = str(sub[-1].get("close") or "")[:7]
            ms = [m for m in months if m <= last] if last else months
            s2 = t_stats(sub, ms)
            trunc[str(n)] = {"t": s2["t"], "t_trades": s2["t_trades"], "t_monthly": s2.get("t_monthly"),
                             "months": len(ms), "pass_t": s2["t"] >= req}
    return {
        "status": ve["status"], "reasons": ve["reasons"], "t": ve["t"], "t_req": ve["t_req"],
        "t_trades": st["t_trades"], "t_hac": st["t_hac"], "t_monthly": tm, "months": st["months"],
        "binding": binding, "skew": st.get("skew"), "skew_bad": (st.get("skew") or 0) < -1,
        "pf": ve["pf"], "trades": ve["trades"], "share_years": share, "n_eff": ne["n_eff"], "rho1": ne["rho1"],
        "t_iid_check": _tstat([r["r"] for r in rs]), "trunc": trunc, "flags": flags,
        "t_req_bonf": {str(k): t_req_bonf(k) for k in K_GRID},
        "t_req_bhy1": {str(k): bhy_t_req(k)["t_req"] for k in K_GRID},
        "k_eff": mc["k"], "t_req_base": mc["t_req_base"],
        "truth_B": world.true_mean_r(cand, "B"), "truth_B_gross": (g := world.true_mean_r(cand, "B", net=False)),
        "pf_true_B": pf_net(world, g),
    }


def run_job(job: dict[str, Any], amp: float) -> dict[str, Any]:
    from .alternatives import alt_job
    from .runner import SyntheticRunner
    from .world import World

    scn = Scenario(**job["scn"])
    if job["kind"] == "vault_re":
        world = World(scn, job["seed"], amp=amp)
        runner = SyntheticRunner(world, one_position=True)
        out = {"kind": "vault_re", "seed": job["seed"], "vault": vault_parts(world, runner, job["cand"], scn.market)}
        out["match"] = out["vault"]["status"] == job["orig"]["status"] and \
            abs(out["vault"]["t"] - job["orig"]["t"]) < 1e-9
        return out
    out = alt_job(scn, job["seed"], amp, unified=True, epochs4=job.get("epochs4", 200),
                  schemes=tuple(job["schemes"]), early_exit=False)
    if (out.get("steps") or {}).get("k4", {}).get("params"):
        world = World(scn, job["seed"], amp=amp)
        runner = SyntheticRunner(world, one_position=True)
        out["vault"] = vault_parts(world, runner, out["steps"]["k4"]["params"], scn.market)
    return out
