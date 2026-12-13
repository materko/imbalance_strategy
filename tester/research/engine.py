"""Poradie krokov experimentu výskumu (§7 zadania).

- Krok 1: načíta konfiguráciu a overí, že je platná a commitnutá.
- Krok 2: Data Guard overí obdobie každého trhu; odmietnutie sa zapíše do registra ako `rejected`.
- Krok 3: register dostane udalosť `started` pred prvým výpočtom.
- Krok 4: kontrola kvality dát; trh s chybou dá INVALID_DATA a počíta sa ďalej len zvyšok.
- Krok 5: premenné, udalosti, výsledky, MAE/MFE, kontrolné vzorky a štatistika pre každý variant.
- Krok 6: BHY cez všetky testy experimentu (varianty × trhy × TF × horizonty) a cez rodinu hypotéz.
- Krok 7: report a udalosť `done`; chyba dá `failed`, prerušenie `aborted`.
- Seed každého testu sa odvodí z `baseline.seed` a poradia testu, takže výsledok sa dá zopakovať.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Callable

import numpy as np

from tradebot.core.candles import resample_ohlcv, timeframe_minutes
from tradebot.core.paths import RESEARCH_RUNS

from .. import register as rg
from . import baseline as bl
from . import decision as dc
from . import features as ft
from . import guard, quality, registry
from . import hypothesis as hy
from . import outcome as oc
from . import report as rp
from . import scanner as sc
from . import stats as stt

__all__ = ["run", "ResearchError"]


class ResearchError(RuntimeError):
    """Experiment sa nespustil (konfigurácia, commit, Data Guard)."""


_GROSS = {"net_atr": "gross_atr", "net_pts": "gross_pts", "net_usd": "gross_atr", "net_ticks": "gross_atr",
          "net_pct": "gross_atr"}


def _vid(params: dict[str, Any]) -> str:
    return hashlib.sha1(json.dumps(params, sort_keys=True, default=str).encode()).hexdigest()[:8]


def _default_loader(market: str, timerange: str):
    import pandas as pd

    from tradebot.core import rolls as rl
    from tradebot.core.types import INSTRUMENTS

    m1, info = guard.load_1m(market, timerange)
    rolls = rl.load_rolls(INSTRUMENTS[rg.MARKET_INSTRUMENT[market]])
    a, b = guard.bounds(timerange)
    rolls = [r for r in rolls if a - pd.Timedelta(days=2) <= pd.Timestamp(r["date"], tz="UTC") <= b]
    return m1, info, rolls


def run(config: str | Path | dict[str, Any], *, root: Path | None = None, out_dir: Path | None = None,
        committed: Callable[[Path], bool] | None = None,
        loader: Callable[[str, str], tuple[Any, dict[str, Any], list[dict[str, Any]]]] | None = None,
        instrument: Callable[[str], Any] | None = None, code: str | None = None,
        experiment: str | None = None) -> dict[str, Any]:
    """Spustí experiment a vráti súhrn (to isté ide do registra a do reportu)."""
    exp = experiment or registry.new_experiment_id()
    if isinstance(config, dict):
        cfg, path = config, None
    else:
        path = Path(config)
        try:
            cfg = hy.load(path)
        except hy.HypothesisError as e:
            raise ResearchError(str(e)) from None
    problems = hy.validate(cfg)
    if problems:
        registry.reject(cfg, experiment=exp, reason="; ".join(problems), root=root)
        raise ResearchError("konfigurácia hypotézy: " + "; ".join(problems))
    if path is not None and not (committed or rg._committed)(path):
        reason = f"{path.name} nie je commitnutý (commit pred prvým experimentom)"
        registry.reject(cfg, experiment=exp, reason=reason, root=root)
        raise ResearchError(reason)
    markets = [str(m).upper() for m in cfg["markets"]]
    ranges: dict[str, str] = {}
    try:
        for m in markets:
            ranges[m] = guard.check(m, (cfg.get("data") or {}).get("timerange"))
    except guard.GuardError as e:
        registry.reject(cfg, experiment=exp, reason=str(e), root=root)
        raise
    load = loader or _default_loader
    inst_of = instrument or guard.instrument
    data: dict[str, Any] = {}
    frames: dict[str, Any] = {}
    for m in markets:
        m1, info, rolls = load(m, ranges[m])
        m1 = guard.clip(m1, m, ranges[m])          # orezanie platí aj pre vlastný načítač
        frames[m] = (m1, rolls)
        data[m] = {"timerange": ranges[m], "data_version": info.get("data_version"), "files": info.get("files"),
                   "rows": int(len(m1)), "first": str(m1["date"].iloc[0]) if len(m1) else None,
                   "last": str(m1["date"].iloc[-1]) if len(m1) else None}
    vs = hy.variants(cfg)
    tfs = [str(t) for t in cfg["timeframes"]]
    planned = len(vs) * len(markets) * len(tfs)
    seed = int((cfg.get("baseline") or {}).get("seed", 1))
    registry.start(cfg, experiment=exp, data=data, variants_planned=planned, seed=seed, root=root, code=code)
    progress = {"done": 0}
    try:
        result = _compute(cfg, exp, markets, tfs, vs, frames, inst_of, seed, root, data, progress)
        done = result["variants_done"]
        out = Path(out_dir or RESEARCH_RUNS) / exp
        files = rp.write(out, cfg, result)
        summary = {
            "decision": result["decision"]["state"], "best_variant": result["decision"].get("variant"),
            "pending_stability": bool(result["decision"].get("pending_stability")),
            "primary_pvalues": result["primary_pvalues"], "n_tests": result["n_tests"],
            "n_eff_tests": result["n_eff_tests"], "events": result["events_total"],
            "report": str(files.get("html")), "quality_errors": result["quality_errors"],
        }
        registry.finish(cfg, experiment=exp, status="done", variants_done=done, decision=summary["decision"],
                        reason="; ".join(result["decision"].get("reasons") or []), summary=summary, root=root)
        return {"experiment": exp, **summary, "files": {k: str(v) for k, v in files.items()}, "result": result}
    except KeyboardInterrupt:
        registry.finish(cfg, experiment=exp, status="aborted", variants_done=progress["done"], reason="prerušené",
                        root=root)
        raise
    except Exception as e:
        registry.finish(cfg, experiment=exp, status="failed", variants_done=progress["done"],
                        reason=f"{type(e).__name__}: {e}", root=root)
        raise


def _compute(cfg, exp, markets, tfs, vs, frames, inst_of, seed, root, data, progress) -> dict[str, Any]:
    metric, ph = hy.parse_metric(cfg["primary_metric"])
    use_boot = cfg["test"] == "block_bootstrap"
    cr = cfg.get("criteria") or {}
    alpha = float(cr.get("alpha", 0.05))
    power = float(cr.get("power", 0.8))
    boot_n = int(cr.get("bootstrap", 1000))
    bcfg = cfg.get("baseline") or {}
    oparams = cfg.get("outcome_params") or {}
    targets = tuple(float(t) for t in oparams.get("targets_atr") or oc.TARGETS_ATR)
    reference = oparams.get("reference") if "mean_reversion" in cfg["outcome"] else None
    prior_bars = int(oparams.get("prior_move_bars", 1))
    entry_cfg = cfg.get("entry") or {"mode": "next_open"}
    rows: list[dict[str, Any]] = []
    all_events = []
    quality_rows: dict[str, Any] = {}
    q_err: list[str] = []
    test_no = 0
    done = 0
    for m in markets:
        m1, rolls = frames[m]
        inst = inst_of(m)
        q = quality.check(m1, market=m, inst=inst, rolls=rolls, timerange=data[m]["timerange"])
        quality_rows[m] = q
        bad = quality.has_errors(q)
        if bad:
            q_err.append(m)
        m1 = m1.sort_values("date", kind="mergesort").drop_duplicates("date").reset_index(drop=True)
        rw = oc.roll_windows(rolls)
        for tf in tfs:
            tfm = timeframe_minutes(tf)
            bars = resample_ohlcv(m1, tfm) if tfm > 1 else m1
            fr = ft.Frame(bars, tf_minutes=tfm, m1=m1)
            hs = hy.horizons_of(cfg, tfm)
            en = sc.entries(fr, entry_cfg)
            by_h = {h: oc.BarOutcomes(fr, h, en, inst, rw, prior_bars=prior_bars) for h in hs}
            vol_bucket = np.floor(fr.series("atr_percentile", **sc.REGIME_ATR).to_numpy() / 10)
            for params in vs:
                vid = _vid(params)
                key = f"{m}|{tf}|{json.dumps(params, sort_keys=True)}"
                if bad:
                    rows.append({"variant_key": key, "market": m, "timeframe": tf, "params": params, "variant_id": vid,
                                 "events": 0, "quality_error": True, "horizons": {}, "monthly": {}})
                    done += 1
                    progress["done"] = done
                    continue
                warm = max([hy.history(cfg["event"], fr, params, tfm)]
                           + [hy.history(f["expr"], fr, params, tfm) for f in cfg.get("filters") or []]
                           + ([hy.history(cfg["event_short"], fr, params, tfm)] if "event_short" in cfg else [])
                           + [3 * 14]) + 1
                ev, info = sc.scan(fr, cfg, params, market=m, tf=tf, experiment=exp, variant_id=vid, warmup=warm,
                                   max_horizon=max(hs), entry=en)
                ev = oc.event_outcomes(ev, by_h, cfg)
                valid = {h: (ev[f"complete_h{h}"] & ~ev[f"roll_h{h}"]).to_numpy() for h in hs}
                exc, exc_sum = oc.excursions(fr, ev, hs, targets=targets, reference=reference, params=params, valid=valid)
                ev = ev.join(exc) if len(exc.columns) else ev
                idx = ev["signal_index"].to_numpy(dtype=int)
                dirs = ev["direction"].to_numpy(dtype="float64")
                hres: dict[int, Any] = {}
                for h in hs:
                    bo = by_h[h]
                    ok = valid[h]
                    x = bo.values(metric, idx[ok], dirs[ok])
                    test_no += 1
                    st = stt.describe(x, idx[ok], h, seed=seed + test_no, bootstrap=boot_n, alpha=alpha)
                    if st.get("n", 0) >= 3:
                        st["required_n"] = stt.required_n(st["sd"], float(cfg.get("min_effect") or 0), alpha, power)
                        st["p"] = st["p_bootstrap"] if use_boot else st["p_hac"]
                    g = _GROSS.get(metric)
                    if g and st.get("n", 0) >= 3:
                        sg = stt.describe(bo.values(g, idx[ok], dirs[ok]), idx[ok], h, seed=seed + test_no,
                                          bootstrap=boot_n, alpha=alpha)
                        st["gross"] = {"metric": g, "mean": sg.get("mean"), "p": sg["p_bootstrap"] if use_boot else sg["p_hac"]}
                    hres[h] = st
                base = {}
                if ph in by_h and len(idx):
                    ok = valid[ph]
                    base = bl.run(by_h[ph], metric, idx[ok], dirs[ok], methods=bcfg.get("methods") or [],
                                  iterations=int(bcfg.get("iterations", 1000)), seed=seed + 7919 * (done + 1),
                                  vol_bucket=vol_bucket, warmup=warm)
                monthly = stt.monthly_means(by_h[ph].values(metric, idx[valid[ph]], dirs[valid[ph]]),
                                            ev["timestamp"].to_numpy()[valid[ph]]) if ph in by_h and len(idx) else {}
                rows.append({"variant_key": key, "market": m, "timeframe": tf, "params": params, "variant_id": vid,
                             "events": int(len(ev)), "scan": info, "warmup": warm, "horizons": hres, "baseline": base,
                             "excursion": exc_sum, "monthly": monthly, "quality_error": False})
                all_events.append(ev)
                done += 1
                progress["done"] = done
    # viacnásobné testovanie
    tests = [(i, h) for i, r in enumerate(rows) for h, st in r["horizons"].items() if st.get("p") is not None]
    pv = [rows[i]["horizons"][h]["p"] for i, h in tests]
    adj = stt.bhy_adjust(pv)
    for (i, h), a in zip(tests, adj):
        rows[i]["horizons"][h]["p_adj"] = a
    gtests = [(i, h) for i, h in tests if "gross" in rows[i]["horizons"][h]]
    gadj = stt.bhy_adjust([rows[i]["horizons"][h]["gross"]["p"] for i, h in gtests])
    for (i, h), a in zip(gtests, gadj):
        rows[i]["horizons"][h]["gross"]["p_adj"] = a
    prim = [(i, rows[i]["horizons"][ph]) for i in range(len(rows)) if rows[i]["horizons"].get(ph, {}).get("p") is not None]
    prior = registry.family_pvalues(cfg["family_id"], root, skip=exp)
    fam_adj = stt.bhy_adjust(prior + [st["p"] for _, st in prim])[len(prior):]
    for (i, st), a in zip(prim, fam_adj):
        st["p_adj_family"] = a
    for r in rows:
        st = r["horizons"].get(ph) or {}
        p_dec = max(st.get("p_adj", 1.0), st.get("p_adj_family", 1.0)) if st.get("p") is not None else None
        r["decision"] = dc.decide(quality_error=r["quality_error"], st=st, p_adj=p_dec,
                                  gross_p_adj=(st.get("gross") or {}).get("p_adj"), baselines=r.get("baseline") or {},
                                  cfg=cfg, net_metric=metric.startswith("net_"))
    import pandas as pd

    events = pd.concat(all_events, ignore_index=True) if all_events else pd.DataFrame()
    return {
        "experiment": exp, "rows": rows, "decision": dc.best(rows), "quality": quality_rows, "quality_errors": q_err,
        "primary_metric": metric, "primary_horizon": ph, "n_tests": len(tests), "n_family_prior": len(prior),
        "n_eff_tests": stt.n_eff_tests([r["monthly"] for r in rows]), "variants_done": done,
        "events_total": int(len(events)), "events": events, "data": data,
        "primary_pvalues": [float(st["p"]) for _, st in prim if not math.isnan(float(st["p"]))],
    }
