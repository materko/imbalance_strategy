"""Diagnostika sériovej závislosti výsledkov reálnych hypotéz na vývojových dátach L (schválenie 15. 12. 2026).

Len čítanie: register sa číta, nič sa doň nezapisuje; trezor (B), rok A ani C sa nepoužijú; nič sa neladí. Pre každú
hypotézu registra sa **východisková konfigurácia kroku 3** (profil ZÁKLAD z udalosti `robust` alebo `step1`, TF =
stred mriežky TF z hlavičky hypotézy, inak TF udalosti `robust`, inak profilu) prepočíta v pamäti na celom L trhu tým istým emulátorom ako automat (`make_runner`, fill v2, riziko testu,
skip-roll auto). Obchody idú len do `tester/calibration_work/ldiag/` (gitignored), nie do histórie behov.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/15_l_diag.py run [--jobs 6]
    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/15_l_diag.py report

Kandidát kroku 4 sa z registra spätne nedá spoľahlivo určiť (parametre centra plató v ňom nie sú), preto sa meria
východisko: vlastnosti radu výsledkov (závislosť, chvosty) sú vlastnosťou stratégie, trhu a TF viac než presných
parametrov. Je to obmedzenie a report ho uvádza.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

WORK = Path(os.environ.get("TRADEBOT_CALIBRATION_WORK") or ROOT / "tester" / "calibration_work") / "ldiag"
HERE = Path(__file__).resolve().parent
LAGS = (1, 2, 5, 10, 20)
LB_LAGS = 10
MIN_TRADES = 30          # pod týmto sa závislosť nepočíta (uvedie sa ako nedostatočná vzorka)


# ------------------------------------------------------------------------------------------------ výber hypotéz
def hypotheses() -> list[dict[str, Any]]:
    from tester import register as rg

    inv = {v: k for k, v in rg.MARKET_INSTRUMENT.items()}
    out = []
    for f in sorted((ROOT / "tester" / "register").glob("*.jsonl")):
        h = f.stem
        rob = step1 = status = None
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            ev = r.get("event")
            if ev == "robust":
                rob = r
            elif ev == "step1":
                step1 = r
            elif ev == "status":
                status = r
        prof = (rob or {}).get("profile") or (step1 or {}).get("profile")
        rec: dict[str, Any] = {"hyp": h, "profile": prof, "status": (status or {}).get("status"),
                               "gates": (status or {}).get("gates") or {}}
        if not prof or not (ROOT / prof).exists():
            rec["skip"] = "bez profilu kroku 3"
            out.append(rec)
            continue
        p = json.loads((ROOT / prof).read_text(encoding="utf-8"))
        key = (rob or {}).get("key") or p.get("_strategy")
        tf = center_tf(f.with_suffix(".md")) or (rob or {}).get("tf") or p.get("_timeframe")
        market = (rob or {}).get("market") or inv.get(p.get("_instrument"))
        if not key or not tf or market not in rg.MARKETS:
            rec["skip"] = f"neznámy kľúč / TF / trh ({key}, {tf}, {market})"
            out.append(rec)
            continue
        rec.update(key=key, tf=tf, market=market)
        out.append(rec)
    return out


def center_tf(md: Path) -> str | None:
    """Stred mriežky TF z hlavičky hypotézy (`timeframe` {…, **4h**, …}) = TF východiska kroku 3."""
    import re

    if not md.exists():
        return None
    m = re.search(r"`timeframe`\s*\{([^}]*)\}", md.read_text(encoding="utf-8"))
    if not m:
        return None
    bold = re.search(r"\*\*([0-9]+[mhd])\*\*", m.group(1))
    return bold.group(1) if bold else None


def reached(rec: dict[str, Any]) -> str:
    g = rec.get("gates") or {}
    if rec.get("status") in ("🟡", "✅"):
        return "6 trezor 🟡"
    if g.get("walk_forward"):
        return "5 WF prešiel"
    if g.get("plateau"):
        return "4 plató prešlo"
    if g.get("plateau") is False:
        return "3 plató neprešlo"
    if g.get("candidate") is False:
        return "2 krok 4 neprešiel"
    return "1 len krok 3"


# ------------------------------------------------------------------------------------------------ prepočet na L
def _one(rec: dict[str, Any]) -> dict[str, Any]:
    from tradebot.core import load_profile
    from tradebot.core.candles import timeframe_minutes
    from tradebot.core.entry_sizing import test_risk_config
    from tradebot.core.types import INSTRUMENTS

    from tester import register as rg
    from tester.calibration.pipeline import market_constants
    from tester.native_hyperopt import make_runner

    out = WORK / "rows" / f"{rec['hyp']}.json.gz"
    if out.exists():
        old = json.loads(gzip.open(out, "rt", encoding="utf-8").read())["rec"]
        if all(old.get(k) == rec.get(k) for k in ("key", "tf", "market", "profile")):
            return {"hyp": rec["hyp"], "cached": True}
        out.unlink()                       # iná východisková konfigurácia (TF z hlavičky) — prepočíta sa
    try:
        cfg, _ = load_profile(str(ROOT / rec["profile"]), strategy=rec["key"])
        cfg = test_risk_config(cfg)
        runner = make_runner(rec["key"], INSTRUMENTS[rg.MARKET_INSTRUMENT[rec["market"]]],
                             timeframe_minutes(rec["tf"]), 0.0, 1)
        L = market_constants(rec["market"])["L_range"]
        res = runner.run_many([(json.dumps(cfg.to_dict()), L)])[0]
        if "error" in res or res.get("rows") is None:
            return {"hyp": rec["hyp"], "error": str(res.get("error"))[:300]}
        keep = ("open_date", "close_date", "profit_abs", "gross_abs", "is_short", "trade_duration")
        rows = [{k: r.get(k) for k in keep} for r in res["rows"]]
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump({"rec": rec, "L": L, "rows": rows}, fh)
        tmp.replace(out)
        return {"hyp": rec["hyp"], "trades": len(rows)}
    except Exception as exc:  # noqa: BLE001 — jedna hypotéza nesmie zhodiť dávku
        return {"hyp": rec["hyp"], "error": f"{type(exc).__name__}: {exc}"[:300]}


def cmd_run(jobs: int) -> None:
    from concurrent.futures import ProcessPoolExecutor

    recs = hypotheses()
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "selection.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
    todo = [r for r in recs if "skip" not in r]
    print(f"hypotéz {len(recs)}, na prepočet {len(todo)}, vynechaných {len(recs) - len(todo)}", flush=True)
    log = []
    with ProcessPoolExecutor(max_workers=jobs) as ex:
        for i, res in enumerate(ex.map(_one, todo, chunksize=1), 1):
            log.append(res)
            if i % 50 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)} ({sum('error' in x for x in log)} chýb)", flush=True)
    (WORK / "run_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")


# ------------------------------------------------------------------------------------------------ štatistiky
def acf(x: list[float], lags: tuple[int, ...] | range) -> dict[int, float | None]:
    n = len(x)
    if n < 3:
        return {k: None for k in lags}
    m = sum(x) / n
    d = [v - m for v in x]
    v = sum(t * t for t in d)
    if v <= 0:
        return {k: None for k in lags}
    return {k: (sum(d[i] * d[i + k] for i in range(n - k)) / v if k < n else None) for k in lags}


def ljung_box(x: list[float], h: int = LB_LAGS) -> tuple[float | None, float | None]:
    """Q = n(n+2) Σ ρ_k² / (n − k), k = 1 … h; p z χ²(h). Predpoklady: stacionarita, konečný rozptyl, pod nulou
    nezávislé rovnako rozdelené výsledky; pri ťažkých chvostoch a meniacej sa volatilite je test liberálny."""
    from scipy.stats import chi2

    n = len(x)
    if n <= h + 5:
        return None, None
    r = acf(x, range(1, h + 1))
    if any(v is None for v in r.values()):
        return None, None
    q = n * (n + 2) * sum(r[k] ** 2 / (n - k) for k in range(1, h + 1))
    return q, float(chi2.sf(q, h))


def n_eff(x: list[float], max_lag: int = 20) -> float:
    """Ako `tester.calibration.alternatives.n_eff`: n / (1 + 2 Σ ρ_k) po prvé ρ_k ≤ 0 (najviac 20), ≤ n."""
    from tester.calibration.alternatives import n_eff as ne

    return float(ne(x, max_lag)["n_eff"])


def moments(x: list[float]) -> tuple[float | None, float | None]:
    n = len(x)
    if n < 4:
        return None, None
    m = sum(x) / n
    s2 = sum((v - m) ** 2 for v in x) / n
    if s2 <= 0:
        return None, None
    s3 = sum((v - m) ** 3 for v in x) / n
    s4 = sum((v - m) ** 4 for v in x) / n
    return s3 / s2 ** 1.5, s4 / s2 ** 2 - 3.0


def runs_z(signs: list[int]) -> float | None:
    """Wald–Wolfowitz: z počtu sérií výhier a strát (záporné z = zhlukovanie)."""
    n1 = sum(1 for s in signs if s > 0)
    n2 = len(signs) - n1
    n = n1 + n2
    if n1 == 0 or n2 == 0 or n < 10:
        return None
    runs = 1 + sum(1 for a, b in zip(signs, signs[1:]) if a != b)
    mu = 2 * n1 * n2 / n + 1
    var = 2 * n1 * n2 * (2 * n1 * n2 - n) / (n * n * (n - 1))
    return (runs - mu) / math.sqrt(var) if var > 0 else None


def analyse(path: Path) -> dict[str, Any]:
    from datetime import datetime

    d = json.loads(gzip.open(path, "rt", encoding="utf-8").read())
    rec, rows = d["rec"], d["rows"]
    rows = sorted(rows, key=lambda r: (r["close_date"], r["open_date"]))
    x = [float(r["profit_abs"]) for r in rows]
    n = len(x)
    a, b = d["L"].split("-")
    years = (datetime.strptime(b, "%Y%m%d") - datetime.strptime(a, "%Y%m%d")).days / 365.25
    out: dict[str, Any] = {"hyp": rec["hyp"], "key": rec["key"], "market": rec["market"], "tf": rec["tf"],
                           "reached": reached(rec), "status": rec.get("status"), "n": n, "years": years,
                           "per_year": n / years if years else None}
    days = sorted({r["close_date"][:10] for r in rows})
    out["days"] = len(days)
    out["months"] = len({r["close_date"][:7] for r in rows})
    if n < MIN_TRADES:
        out["small"] = True
        return out
    out["acf"] = acf(x, LAGS)
    out["acf_abs"] = acf([abs(v) for v in x], LAGS)
    out["acf_sq"] = acf([v * v for v in x], LAGS)
    sg = [1 if v > 0 else -1 for v in x]
    out["acf_sign"] = acf([float(s) for s in sg], LAGS)
    # výsledok očistený od volatility: PnL / kĺzavá sd posledných 20 obchodov (len minulosť)
    z = []
    for i in range(20, n):
        w = x[i - 20:i]
        m = sum(w) / 20
        s = math.sqrt(sum((v - m) ** 2 for v in w) / 19)
        if s > 0:
            z.append(x[i] / s)
    out["acf_volstd"] = acf(z, LAGS) if len(z) >= MIN_TRADES else None
    daily: dict[str, float] = defaultdict(float)
    for r in rows:
        daily[r["close_date"][:10]] += float(r["profit_abs"])
    dv = [daily[k] for k in days]
    out["acf_daily"] = acf(dv, (1, 2, 5)) if len(dv) >= MIN_TRADES else None
    q, p = ljung_box(x)
    out["lb_q"], out["lb_p"] = q, p
    out["lb_p_abs"] = ljung_box([abs(v) for v in x])[1]
    out["lb_p_daily"] = ljung_box(dv)[1] if len(dv) >= MIN_TRADES else None
    out["n_eff"] = n_eff(x)
    out["n_eff_ratio"] = out["n_eff"] / n
    out["n_eff_daily"] = n_eff(dv) if len(dv) >= MIN_TRADES else None
    out["skew"], out["kurt"] = moments(x)
    out["runs_z"] = runs_z(sg)
    losses = [s < 0 for s in sg]
    pl = sum(losses) / n
    after = [b for a_, b in zip(losses, losses[1:]) if a_]
    out["p_loss"] = pl
    out["p_loss_after_loss"] = sum(after) / len(after) if after else None
    streak = best = 0
    for s in losses:
        streak = streak + 1 if s else 0
        best = max(best, streak)
    out["max_loss_streak"] = best
    # očakávaná najdlhšia séria strát pri nezávislosti (Schilling): log_{1/p}(n(1−p))
    out["max_loss_streak_iid"] = math.log(n * (1 - pl)) / math.log(1 / pl) if 0 < pl < 1 else None
    # prekrývanie: obchody s otvorenou inou pozíciou, viac obchodov v jeden deň, overnight
    ts = sorted((r["open_date"], r["close_date"]) for r in rows)
    over = 0
    last_close = ""
    for o, c in ts:
        if o < last_close:
            over += 1
        last_close = max(last_close, c)
    out["overlap_share"] = over / n
    per_day = Counter(r["open_date"][:10] for r in rows)
    out["shared_day_share"] = sum(v for v in per_day.values() if v > 1) / n
    out["overnight_share"] = sum(1 for r in rows if r["open_date"][:10] != r["close_date"][:10]) / n
    dur = sorted(float(r.get("trade_duration") or 0) for r in rows)
    out["dur_med_min"] = dur[len(dur) // 2]
    return out


# ------------------------------------------------------------------------------------------------ report
def q(vals: list[float], p: float) -> float | None:
    v = sorted(x for x in vals if x is not None and not math.isnan(x))
    if not v:
        return None
    k = (len(v) - 1) * p
    lo = math.floor(k)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


PCTS = (("p5", 0.05), ("q1", 0.25), ("med", 0.5), ("q3", 0.75), ("p90", 0.90), ("p95", 0.95), ("p99", 0.99))


def dist(vals: list[float]) -> dict[str, Any]:
    v = [x for x in vals if x is not None]
    out: dict[str, Any] = {"n": len(v)}
    for name, p in PCTS:
        # percentily, ktoré veľkosť vzorky neunesie (menej ako 1 / (1 − p) pozorovaní v chvoste), sa nehlásia
        need = 1 / min(p, 1 - p) if p not in (0.25, 0.5, 0.75) else 4
        out[name] = q(v, p) if len(v) >= need else None
    return out


def fmt(v: Any, nd: int = 3) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.{nd}f}".replace(".", ",")
    return str(v)


def freq_bin(py: float | None) -> str:
    if py is None:
        return "?"
    for lim, name in ((25, "< 25 / rok"), (50, "25–50 / rok"), (100, "50–100 / rok"), (250, "100–250 / rok"),
                      (1000, "250–1 000 / rok")):
        if py < lim:
            return name
    return "≥ 1 000 / rok"


def n_bin(n: int) -> str:
    for lim, name in ((100, "< 100"), (300, "100–299"), (1000, "300–999"), (3000, "1 000–2 999")):
        if n < lim:
            return name
    return "≥ 3 000"


def style_of(key: str) -> str:
    try:
        from tradebot.strategies import get_spec

        return getattr(get_spec(key), "style", None) or "?"
    except Exception:  # noqa: BLE001
        return "?"


def cmd_report() -> None:
    from scipy.stats import false_discovery_control

    sel = json.loads((WORK / "selection.json").read_text(encoding="utf-8"))
    log = {x["hyp"]: x for x in json.loads((WORK / "run_log.json").read_text(encoding="utf-8"))}
    res = []
    for p in sorted((WORK / "rows").glob("*.json.gz")):
        res.append(analyse(p))
    for r in res:
        r["style"] = style_of(r["key"])
        r["family"] = r["key"]
        r["freq"] = freq_bin(r.get("per_year"))
        r["nbin"] = n_bin(r["n"])
    ok = [r for r in res if not r.get("small")]
    # viacnásobné testovanie: BH cez všetky Ljung–Box p (FDR 5 %)
    ps = [r["lb_p"] for r in ok if r.get("lb_p") is not None]
    rej = false_discovery_control(ps, method="bh") if ps else []
    n_bh = int(sum(1 for v in rej if v <= 0.05))
    # podobnosť stratégií: jedna hodnota na kľúč stratégie (medián cez trhy a TF)
    by_key: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in ok:
        by_key[r["key"]].append(r)

    def med(rs: list[dict[str, Any]], f: Any) -> float | None:
        return q([f(r) for r in rs if f(r) is not None], 0.5)

    per_key = [{"key": k, "rho1": med(v, lambda r: r["acf"][1]), "ratio": med(v, lambda r: r["n_eff_ratio"]),
                "rho1_abs": med(v, lambda r: r["acf_abs"][1])} for k, v in by_key.items()]
    summary = {
        "hypotheses": len(sel), "skipped": [s for s in sel if "skip" in s],
        "errors": [x for x in log.values() if "error" in x], "computed": len(res), "small": len(res) - len(ok),
        "analysed": len(ok), "lb_reject_raw": sum(1 for p in ps if p < 0.05), "lb_reject_bh": n_bh, "lb_tests": len(ps),
        "keys": len(by_key),
    }
    lines = ["# 15 — Diagnostika sériovej závislosti reálnych hypotéz na L (výstup skriptu 15_l_diag.py)", "",
             "*Generované; čísla bez komentára. Výklad v [15_L_DIAGNOSTIKA.md](15_L_DIAGNOSTIKA.md).*", "",
             "## Pokrytie", "",
             f"- hypotéz v registri: {summary['hypotheses']}; vynechané (bez profilu kroku 3 alebo trhu): "
             f"{len(summary['skipped'])}; chyba prepočtu: {len(summary['errors'])};",
             f"- prepočítané: {summary['computed']}; pod {MIN_TRADES} obchodov (závislosť sa nepočíta): {summary['small']};"
             f" analyzované: {summary['analysed']} hypotéz, {summary['keys']} kľúčov stratégií;",
             f"- Ljung–Box Q({LB_LAGS}) PnL p < 0,05: {summary['lb_reject_raw']} z {summary['lb_tests']} "
             f"(pri nezávislosti čakané ≈ {0.05 * summary['lb_tests']:.0f}); po BH (FDR 5 %): {summary['lb_reject_bh']}.",
             ""]

    def table(title: str, rows_: list[dict[str, Any]], fields: list[tuple[str, Any]]) -> None:
        lines.extend([f"## {title}", "", "| veličina | n | p5 | Q1 | medián | Q3 | p90 | p95 | p99 |",
                      "|---|---|---|---|---|---|---|---|---|"])
        for name, f in fields:
            dd = dist([f(r) for r in rows_])
            lines.append(f"| {name} | {dd['n']} | " + " | ".join(fmt(dd[k]) for k, _ in PCTS) + " |")
        lines.append("")

    fields = [("ρ₁ PnL", lambda r: r["acf"][1]), ("ρ₂ PnL", lambda r: r["acf"][2]), ("ρ₅ PnL", lambda r: r["acf"][5]),
              ("ρ₁₀ PnL", lambda r: r["acf"][10]), ("ρ₂₀ PnL", lambda r: r["acf"][20]),
              ("ρ₁ znamienka (výhra/strata)", lambda r: r["acf_sign"][1]),
              ("ρ₁ PnL / kĺzavá sd (bez volatility)", lambda r: (r.get("acf_volstd") or {}).get(1)),
              ("ρ₁ |PnL|", lambda r: r["acf_abs"][1]), ("ρ₁ PnL²", lambda r: r["acf_sq"][1]),
              ("ρ₅ |PnL|", lambda r: r["acf_abs"][5]),
              ("ρ₁ denného PnL", lambda r: (r.get("acf_daily") or {}).get(1)),
              ("n_eff / n", lambda r: r["n_eff_ratio"]),
              ("n_eff denného radu / dni", lambda r: (r["n_eff_daily"] / r["days"]) if r.get("n_eff_daily") else None),
              ("Ljung–Box p (PnL)", lambda r: r["lb_p"]), ("Ljung–Box p (|PnL|)", lambda r: r["lb_p_abs"]),
              ("šikmosť", lambda r: r["skew"]), ("nadbytočná špicatosť", lambda r: r["kurt"]),
              ("runs z (záporné = zhluky)", lambda r: r["runs_z"]),
              ("P(strata | strata) − P(strata)", lambda r: (r["p_loss_after_loss"] - r["p_loss"])
               if r.get("p_loss_after_loss") is not None else None),
              ("najdlhšia séria strát / čakaná pri nezávislosti", lambda r: (r["max_loss_streak"] / r["max_loss_streak_iid"])
               if r.get("max_loss_streak_iid") else None),
              ("podiel prekrývajúcich sa obchodov", lambda r: r["overlap_share"]),
              ("podiel obchodov v deň s ďalším obchodom", lambda r: r["shared_day_share"]),
              ("podiel overnight", lambda r: r["overnight_share"]),
              ("obchodov", lambda r: float(r["n"])), ("obchodov za rok", lambda r: r["per_year"]),
              ("obchodných dní", lambda r: float(r["days"])), ("mesiacov", lambda r: float(r["months"]))]
    table("Všetky analyzované hypotézy", ok, fields)
    table("Jedna hodnota na kľúč stratégie (medián cez trhy a TF; podobnosť stratégií)", per_key,
          [("ρ₁ PnL", lambda r: r["rho1"]), ("n_eff / n", lambda r: r["ratio"]), ("ρ₁ |PnL|", lambda r: r["rho1_abs"])])
    short = [("ρ₁ PnL", lambda r: r["acf"][1]), ("ρ₁ znamienka", lambda r: r["acf_sign"][1]),
             ("ρ₁ |PnL|", lambda r: r["acf_abs"][1]), ("n_eff / n", lambda r: r["n_eff_ratio"])]
    for title, keyf in (("trhu", lambda r: r["market"]), ("TF", lambda r: r["tf"]), ("frekvencie", lambda r: r["freq"]),
                        ("počtu obchodov na L", lambda r: r["nbin"]), ("typu stratégie", lambda r: r["style"]),
                        ("dosiahnutého kroku", lambda r: r["reached"])):
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in ok:
            groups[keyf(r)].append(r)
        lines.extend([f"## Podľa {title}", "", "| skupina | n | ρ₁ PnL Q1 / med / Q3 / p95 | ρ₁ znam. med / p95 | "
                      "ρ₁ \\|PnL\\| med / p95 | n_eff/n med / p5 | LB p < 0,05 |", "|---|---|---|---|---|---|---|"])
        for g in sorted(groups):
            rs = groups[g]

            def qq(f: Any, p: float) -> str:
                return fmt(q([f(r) for r in rs if f(r) is not None], p))

            lb = sum(1 for r in rs if (r.get("lb_p") or 1) < 0.05)
            lines.append(f"| {g} | {len(rs)} | {qq(short[0][1], .25)} / {qq(short[0][1], .5)} / {qq(short[0][1], .75)} / "
                         f"{qq(short[0][1], .95) if len(rs) >= 20 else '—'} | {qq(short[1][1], .5)} / "
                         f"{qq(short[1][1], .95) if len(rs) >= 20 else '—'} | {qq(short[2][1], .5)} / "
                         f"{qq(short[2][1], .95) if len(rs) >= 20 else '—'} | {qq(short[3][1], .5)} / "
                         f"{qq(short[3][1], .05) if len(rs) >= 20 else '—'} | {lb} / {len(rs)} |")
        lines.append("")
    # porovnanie s E1 (mk10 / mk30: ρ₁ výsledkov 0,1 / 0,3)
    rho = [r["acf"][1] for r in ok]
    lines.extend(["## Porovnanie so syntetickými scenármi E1", "",
                  f"- podiel hypotéz s ρ₁ PnL ≥ 0,05: {fmt(sum(v >= 0.05 for v in rho) / len(rho))}; ≥ 0,10 (mk10): "
                  f"{fmt(sum(v >= 0.10 for v in rho) / len(rho))}; ≥ 0,30 (mk30): {fmt(sum(v >= 0.30 for v in rho) / len(rho))};"
                  f" ≤ −0,05: {fmt(sum(v <= -0.05 for v in rho) / len(rho))}.",
                  "- pri nezávislosti je smerodajná odchýlka ρ₁ ≈ 1/√n; medián 1/√n analyzovaných hypotéz: "
                  f"{fmt(q([1 / math.sqrt(r['n']) for r in ok], 0.5))}.", ""])
    (HERE / "15_L_DIAG_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    slim = [{k: v for k, v in r.items()} for r in res]
    (HERE / "15_l_diag.json").write_text(json.dumps({"summary": summary, "rows": slim}, ensure_ascii=False, indent=0,
                                                    default=str), encoding="utf-8")
    print("\n".join(lines[:16]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run", "report"))
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    cmd_run(a.jobs) if a.cmd == "run" else cmd_report()


if __name__ == "__main__":
    main()
