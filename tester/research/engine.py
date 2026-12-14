"""Poradie krokov experimentu výskumu (§7 zadania).

- Krok 1: načíta konfiguráciu a overí, že je platná a commitnutá.
- Krok 2: Data Guard overí obdobie každého trhu; odmietnutie sa zapíše do registra ako `rejected`.
- Krok 3: register dostane udalosť `started` pred prvým výpočtom.
- Krok 4: kontrola kvality dát; trh s chybou dá INVALID_DATA a počíta sa ďalej len zvyšok.
- Krok 5: premenné, udalosti, výsledky, MAE/MFE, kontrolné vzorky a štatistika pre každý variant.
- Krok 6: BHY cez všetky testy experimentu (varianty × trhy × TF × horizonty) a cez rodinu hypotéz.
- Krok 6b: bariéry, režimy, stabilita (plató, roky, náklady, oneskorenie) a porovnanie trhov.
- Druhý trh (uzol s `market`, medzitrhová premenná, `relative_to`) prejde Data Guard so svojím L.
- Obdobie trhu s druhým trhom je prienik oboch L; `cross_market.common_calendar` dá všetkým trhom prienik období.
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
from . import barrier as br
from . import baseline as bl
from . import crossmarket as xm
from . import decision as dc
from . import features as ft
from . import guard, quality, registry
from . import hypothesis as hy
from . import outcome as oc
from . import regimes as rgm
from . import report as rp
from . import scanner as sc
from . import stability as stb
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
    rolls = rl.load_rolls(INSTRUMENTS[rg.MARKET_INSTRUMENT[market]])[1:]      # prvý záznam = začiatok archívu
    a, b = guard.bounds(timerange)
    rolls = [r for r in rolls if a - pd.Timedelta(days=2) <= pd.Timestamp(r["date"], tz="UTC") <= b]
    return m1, info, rolls


def run(config: str | Path | dict[str, Any], *, root: Path | None = None, out_dir: Path | None = None,
        committed: Callable[[Path], bool] | None = None,
        loader: Callable[[str, str], tuple[Any, dict[str, Any], list[dict[str, Any]]]] | None = None,
        instrument: Callable[[str], Any] | None = None, code: str | None = None,
        experiment: str | None = None, register_extra: dict[str, Any] | None = None,
        free: bool = False) -> dict[str, Any]:
    """Spustí experiment a vráti súhrn (to isté ide do registra a do reportu).

    - Hypotéza bez poľa `task` ide len s `free=True` (CLI `research run --free`); register to zapíše ako `free` (§19).
    """
    exp = experiment or registry.new_experiment_id()
    if isinstance(config, dict):
        cfg, path = config, None
    else:
        path = Path(config)
        try:
            cfg = hy.load(path)
        except hy.HypothesisError as e:
            # zlý JSON alebo meno súboru: zamietnutie pod menom súboru, len keď má tvar ID hypotézy (audit zadania, nález 10)
            if path.is_file() and hy.valid_id(path.stem):
                registry.reject({"hypothesis_id": path.stem}, experiment=exp, reason=str(e), root=root,
                                extra={"load_error": True})
            raise ResearchError(str(e)) from None
    problems = hy.validate(cfg)
    if problems:
        registry.reject(cfg, experiment=exp, reason="; ".join(problems), root=root)
        raise ResearchError("konfigurácia hypotézy: " + "; ".join(problems))
    if path is not None and not (committed or rg._committed)(path):
        reason = f"{path.name} nie je commitnutý (commit pred prvým experimentom)"
        registry.reject(cfg, experiment=exp, reason=reason, root=root)
        raise ResearchError(reason)
    if not cfg.get("task") and not free:
        reason = "hypotéza bez úlohy ide len cez `research run --free` (voľný beh mimo rozpočtu, §19) alebo v úlohe"
        registry.reject(cfg, experiment=exp, reason=reason, root=root)
        raise ResearchError(reason)
    if free and not cfg.get("task"):
        register_extra = {**(register_extra or {}), "free": True}
    if cfg.get("task") and (register_extra or {}).get("task") != cfg["task"]:
        reason = f"hypotéza úlohy {cfg['task']} ide len cez `task run` (rozpočet a prahy úlohy, audit A1.3)"
        registry.reject(cfg, experiment=exp, reason=reason, root=root)
        raise ResearchError(reason)
    changed = registry.pinned_change(cfg, root)
    if changed:
        reason = f"hypotéza po prvom experimente zmenila {', '.join(changed)}; zmena = nová hypotéza (audit A1.5)"
        registry.reject(cfg, experiment=exp, reason=reason, root=root)
        raise ResearchError(reason)
    markets = [str(m).upper() for m in cfg["markets"]]
    refs = [r for r in hy.ref_markets(cfg)]
    ranges: dict[str, str] = {}
    try:
        for m in markets:
            ranges[m] = guard.check(m, (cfg.get("data") or {}).get("timerange"))
            for r in refs:
                if r != m:
                    both = xm.common_span({m: ranges[m], r: rg.l_timerange(r)})
                    if both is None:
                        raise guard.GuardError(f"{m} a druhý trh {r} nemajú spoločné obdobie v L")
                    ranges[m] = guard.check(m, both)
        if (cfg.get("cross_market") or {}).get("common_calendar") and len(markets) > 1:
            both = xm.common_span({m: ranges[m] for m in markets})
            if both is None:
                raise guard.GuardError("trhy nemajú spoločné obdobie v L (common_calendar)")
            ranges = {m: guard.check(m, both) for m in markets}
        ref_ranges = {}
        for r in refs:
            mine = [ranges[m] for m in markets if m != r]
            if mine:
                lo = min(x.split("-")[0] for x in mine)
                hi = max(x.split("-")[1] for x in mine)
                ref_ranges[r] = guard.check(r, xm.common_span({"a": f"{lo}-{hi}", "b": rg.l_timerange(r)}))
        load = loader or _default_loader
        inst_of = instrument or guard.instrument
        data: dict[str, Any] = {}
        frames: dict[str, Any] = {}
        for m, tr, role in [(m, ranges[m], "event") for m in markets] + \
                [(r, ref_ranges[r], "reference") for r in refs if r not in markets]:
            m1, info, rolls = load(m, tr)
            m1 = guard.clip(m1, m, tr)          # orezanie platí aj pre vlastný načítač
            frames[m] = (m1, rolls)
            data[m] = {"timerange": tr, "role": role, "data_version": info.get("data_version"),
                       "files": info.get("files"), "rows": int(len(m1)),
                       "first": str(m1["date"].iloc[0]) if len(m1) else None,
                       "last": str(m1["date"].iloc[-1]) if len(m1) else None}
    except guard.GuardError as e:
        registry.reject(cfg, experiment=exp, reason=str(e), root=root)
        raise
    except (OSError, ValueError, KeyError, rg.RegisterError) as e:     # chyba dát pred výpočtom (audit A1.6)
        registry.reject(cfg, experiment=exp, reason=f"dáta: {type(e).__name__}: {e}", root=root)
        raise ResearchError(f"dáta: {type(e).__name__}: {e}") from None
    vs = hy.variants(cfg)
    tfs = [str(t) for t in cfg["timeframes"]]
    planned = len(vs) * len(markets) * len(tfs)
    seed = int((cfg.get("baseline") or {}).get("seed", 1))
    code = code or registry.code_version()
    registry.start(cfg, experiment=exp, data=data, variants_planned=planned, seed=seed, root=root, code=code,
                   extra=register_extra)
    progress = {"done": 0}
    result: dict[str, Any] = {}
    try:
        result = _compute(cfg, exp, markets, tfs, vs, frames, inst_of, seed, root, data, progress, refs)
        result["code_version"] = code
        if dc.require_reproducible(result["rows"], code):
            result["decision"] = dc.best(result["rows"])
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
        # p-hodnoty vypočítaného experimentu idú do rodiny aj pri chybe reportu (audit A2.11)
        summ = {"primary_pvalues": result["primary_pvalues"]} if result.get("primary_pvalues") is not None else None
        registry.finish(cfg, experiment=exp, status="failed", variants_done=progress["done"],
                        reason=f"{type(e).__name__}: {e}", summary=summ, root=root)
        raise


def _ref_frame(cache, frames, r, tfm):
    if (r, tfm) not in cache:
        m1 = frames[r][0].sort_values("date", kind="mergesort").drop_duplicates("date").reset_index(drop=True)
        cache[(r, tfm)] = ft.Frame(resample_ohlcv(m1, tfm) if tfm > 1 else m1, tf_minutes=tfm, m1=m1)
        cache[(r, tfm)].market = r
    return cache[(r, tfm)]


def _compute(cfg, exp, markets, tfs, vs, frames, inst_of, seed, root, data, progress, refs=()) -> dict[str, Any]:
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
    rel_to = str(oparams.get("relative_to") or "").upper() if "relative_return" in cfg["outcome"] else ""
    srules = stb.rules(cfg)
    roll_mode = cfg.get("roll", "exclude")          # predvolená hodnota sa do konfigurácie nezapíše (config_sha)
    bcfg2 = cfg.get("barrier") or {}
    ref_cache: dict[tuple[str, int], Any] = {}
    rows: list[dict[str, Any]] = []
    all_events = []
    quality_rows: dict[str, Any] = {}
    q_err: list[str] = []
    test_no = 0
    done = 0
    for m in markets:
        m1, rolls = frames[m]
        inst = inst_of(m)
        q = quality.check(m1, market=m, inst=inst, rolls=rolls, timerange=data[m]["timerange"], roll_mode=roll_mode)
        quality_rows[m] = q
        bad = quality.has_errors(q)
        if bad:
            q_err.append(m)
        m1 = m1.sort_values("date", kind="mergesort").drop_duplicates("date").reset_index(drop=True)
        rw = oc.roll_windows(rolls)
        sw = oc.roll_switches(rolls) if roll_mode == "adjust" else None
        for tf in tfs:
            tfm = timeframe_minutes(tf)
            bars = resample_ohlcv(m1, tfm) if tfm > 1 else m1
            fr = ft.Frame(bars, tf_minutes=tfm, m1=m1)
            fr.market = m
            for r in refs:
                if r != m:
                    fr.others[r] = _ref_frame(ref_cache, frames, r, tfm)
            sl = ft.session_length(fr) if cfg.get("horizons_sessions") else None
            hs = hy.horizons_of(cfg, tfm, sl)
            en = sc.entries(fr, entry_cfg, cfg.get("direction"), pass_pts=getattr(inst, "pass_pts", 0.0),
                            switches=sw)
            rel = fr.series_other(rel_to, "close").to_numpy() if rel_to and rel_to != m else None
            by_h = {h: oc.BarOutcomes(fr, h, en, inst, rw, prior_bars=prior_bars, relative=rel, switches=sw)
                    for h in hs}
            alt = {}
            if ph in by_h:
                for name, ecfg in (("signal_close", {"mode": "signal_close"}), ("latency_1m", {"mode": "latency", "latency_minutes": 1}),
                                   ("next_open", {"mode": "next_open"})):
                    if ecfg["mode"] == entry_cfg.get("mode", "next_open") and ecfg.get("latency_minutes") == entry_cfg.get("latency_minutes"):
                        continue
                    if ecfg["mode"] == "latency" and tfm <= 1:
                        continue
                    alt[name] = oc.BarOutcomes(fr, ph, sc.entries(fr, ecfg), inst, rw, prior_bars=prior_bars, relative=rel,
                                               switches=sw)
            vol_bucket = np.floor(fr.series("atr_percentile", **sc.REGIME_ATR).to_numpy() / 10)
            lab = rgm.labels(fr)
            reg_bucket = rgm.regime_bucket(fr)
            hb = int(bcfg2.get("horizon") or max(hs))
            bo_b = by_h.get(hb) or oc.BarOutcomes(fr, hb, en, inst, rw, prior_bars=prior_bars, switches=sw)
            for params in vs:
                vid = _vid(params)
                key = f"{m}|{tf}|{json.dumps(params, sort_keys=True)}"
                if bad:
                    rows.append({"variant_key": key, "market": m, "timeframe": tf, "params": params, "variant_id": vid,
                                 "events": 0, "quality_error": True, "horizons": {}, "monthly": {}})
                    done += 1
                    progress["done"] = done
                    continue
                warm, rwarm = (max([hy.history(cfg["event"], fr, params, tfm, roll=r)]
                                   + [hy.history(f["expr"], fr, params, tfm, roll=r) for f in cfg.get("filters") or []]
                                   + ([hy.history(cfg["event_short"], fr, params, tfm, roll=r)]
                                      if "event_short" in cfg else [])
                                   + [3 * 14]) + 1 for r in (False, True))
                ev, info = sc.scan(fr, cfg, params, market=m, tf=tf, experiment=exp, variant_id=vid, warmup=warm,
                                   max_horizon=max(hs), entry=en)
                rwx = oc.roll_in_warmup(fr, ev["signal_index"].to_numpy(dtype=int), rwarm, rw)
                if rwx.any():
                    ev = ev.loc[~rwx].reset_index(drop=True)
                info["roll_warmup_excluded"] = int(rwx.sum())
                if sl:
                    info["session_bars"] = int(sl)
                ev = oc.event_outcomes(ev, by_h, cfg)
                if sw is not None and ph in by_h:
                    info["roll_adjusted"] = int(((ev[f"roll_adj_h{ph}"] != 1) & ev[f"complete_h{ph}"]
                                                 & ~ev[f"roll_h{ph}"]).sum())
                valid = {h: (ev[f"complete_h{h}"] & ~ev[f"roll_h{h}"]).to_numpy() for h in hs}
                exc, exc_sum = oc.excursions(fr, ev, hs, targets=targets, reference=reference, params=params, valid=valid,
                                             adjust=bo_b.adjust)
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
                    if metric.split("@")[0] in ("abs_atr", "fvol"):
                        st["centered_on"] = bo.centered_on(metric.split("@")[0])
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
                                  vol_bucket=vol_bucket, regime_bucket=reg_bucket, warmup=warm)
                monthly = stt.monthly_means(by_h[ph].values(metric, idx[valid[ph]], dirs[valid[ph]]),
                                            ev["timestamp"].to_numpy()[valid[ph]]) if ph in by_h and len(idx) else {}
                extra: dict[str, Any] = {}
                if ph in by_h and len(idx):
                    okp = valid[ph]
                    xp = by_h[ph].values(metric, idx[okp], dirs[okp])
                    extra["regimes"] = rgm.breakdown(lab, idx[okp], xp, ph, seed=seed + done, alpha=alpha)
                    extra["stability"] = stb.variant(by_h[ph], metric, idx, dirs, years=lab["year"][idx],
                                                     monthly=monthly, alt=alt, r=srules)
                    if "regime_transition" in cfg["outcome"]:
                        extra["regime_transition"] = rgm.transitions(fr, idx[okp], hs, by_h[ph].eligible)
                if len(idx) and cfg["direction"] != "nondirectional":
                    vb = bo_b.eligible[idx] & ~bo_b.roll[idx]
                    with np.errstate(invalid="ignore", divide="ignore"):
                        extra["barrier"] = br.analyze(
                            fr, ev, horizon=hb, valid=vb, gross_atr=bo_b.values("gross_atr", idx, dirs),
                            cost_atr=bo_b.cost_pts[idx] / bo_b.atr[idx],
                            fav=tuple(bcfg2.get("fav") or oc.TARGETS_ATR), adv=tuple(bcfg2.get("adv") or oc.TARGETS_ATR),
                            adjust=bo_b.adjust)
                rows.append({"variant_key": key, "market": m, "timeframe": tf, "params": params, "variant_id": vid,
                             "events": int(len(ev)), "scan": info, "warmup": warm, "horizons": hres, "baseline": base,
                             "excursion": exc_sum, "monthly": monthly, "quality_error": False, **extra})
                all_events.append(ev)
                done += 1
                progress["done"] = done
    # viacnásobné testovanie
    tests = [(i, h) for i, r in enumerate(rows) for h, st in r["horizons"].items() if st.get("p") is not None]
    pv = [rows[i]["horizons"][h]["p"] for i, h in tests]
    adj = stt.bhy_adjust(pv)
    for (i, h), a in zip(tests, adj):
        rows[i]["horizons"][h]["p_adj"] = a
    # sila testu pri hladine po BHY: alpha / (m · c(m)) (audit A2.10)
    if tests:
        a_eff = alpha / (len(tests) * sum(1.0 / k for k in range(1, len(tests) + 1)))
        for i, h in tests:
            st = rows[i]["horizons"][h]
            st["required_n"] = stt.required_n(st["sd"], float(cfg.get("min_effect") or 0), a_eff, power)
            st["required_n_alpha"] = a_eff
    gtests = [(i, h) for i, h in tests if "gross" in rows[i]["horizons"][h]]
    gadj = stt.bhy_adjust([rows[i]["horizons"][h]["gross"]["p"] for i, h in gtests])
    for (i, h), a in zip(gtests, gadj):
        rows[i]["horizons"][h]["gross"]["p_adj"] = a
    prim = [(i, rows[i]["horizons"][ph]) for i in range(len(rows)) if rows[i]["horizons"].get(ph, {}).get("p") is not None]
    prior = registry.family_pvalues(cfg["family_id"], root, skip=exp, skip_config=registry.config_hash(cfg))
    fam_adj = stt.bhy_adjust(prior + [st["p"] for _, st in prim])[len(prior):]
    for (i, st), a in zip(prim, fam_adj):
        st["p_adj_family"] = a
    # pred nákladmi: tá istá rodinná korekcia ako po nákladoch (audit A2.5)
    gprim = [st for _, st in prim if "gross" in st and st["gross"].get("p") is not None]
    gfam = stt.bhy_adjust(prior + [st["gross"]["p"] for st in gprim])[len(prior):]
    for st, a in zip(gprim, gfam):
        st["gross"]["p_adj_family"] = a
    grid = stb.grid(rows, cfg, ph, srules)
    for r in rows:
        st = r["horizons"].get(ph) or {}
        p_dec = max(st.get("p_adj", 1.0), st.get("p_adj_family", 1.0)) if st.get("p") is not None else None
        sv = stb.verdict(r.get("stability") or {}, srules, (r.get("plateau") or {}).get("ok")) if "stability" in r else None
        r["stability_checks"] = sv
        g = st.get("gross") or {}
        g_dec = max(g.get("p_adj", 1.0), g.get("p_adj_family", 1.0)) if g.get("p") is not None else None
        r["decision"] = dc.decide(quality_error=r["quality_error"], st=st, p_adj=p_dec,
                                  gross_p_adj=g_dec, baselines=r.get("baseline") or {},
                                  cfg=cfg, net_metric=metric.startswith("net_"), stability=sv)
        r["decision"]["p_decision"] = p_dec
        r["decision"]["mean_primary"] = st.get("mean")
    cross = xm.analyze(rows, ph, alpha)
    import pandas as pd

    events = pd.concat(all_events, ignore_index=True) if all_events else pd.DataFrame()
    return {
        "experiment": exp, "rows": rows, "decision": dc.best(rows), "quality": quality_rows, "quality_errors": q_err,
        "grid": grid, "cross_market": cross, "stability_rules": srules, "reference_markets": list(refs),
        "primary_metric": metric, "primary_horizon": ph, "n_tests": len(tests), "n_family_prior": len(prior),
        "n_eff_tests": stt.n_eff_tests([r["monthly"] for r in rows]), "variants_done": done,
        "events_total": int(len(events)), "events": events, "data": data,
        "primary_pvalues": [float(st["p"]) for _, st in prim if not math.isnan(float(st["p"]))],
    }
