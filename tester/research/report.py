"""Report Engine (P13): výstupy experimentu.

- `summary.json`: súhrn, varianty, štatistika, kontrolné vzorky, MAE/MFE a rozhodnutie.
- `config.json`: presná konfigurácia na zopakovanie experimentu.
- `quality.json`: kontrola kvality dát po trhoch.
- `events.csv` a `events.parquet`: všetky udalosti s premennými a výsledkami.
- `variants.csv`: jeden riadok na variant pri primárnom horizonte.
- `report.html`: 23 sekcií §16 vrátane bariér, režimov, stability, porovnania trhov, nákladov a oneskorenia vstupu.
- Rozhranie internej databázy je register (udalosť `research`); report ho nenahrádza.
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path
from typing import Any, Sequence

__all__ = ["write", "SECTIONS"]

SECTIONS = ("Identifikácia hypotézy", "Ekonomické vysvetlenie", "Presná definícia udalosti", "Použitý dátový rozsah",
            "Počet experimentov a variantov", "Počet udalostí", "Efektívna veľkosť vzorky", "Forward Return Curve",
            "Alpha Decay", "MAE/MFE distribúcie", "Barrier Analysis", "Baseline Comparison", "Confidence Intervals",
            "Výsledky po korekcii viacnásobného testovania", "Parameter Heatmap", "Regime Heatmap",
            "Yearly Stability", "Cross-Market Stability", "Cost Sensitivity", "Entry Delay Sensitivity",
            "Dátové obmedzenia", "Reprodukovateľná konfigurácia", "Výskumný záver")


def _clean(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return None
    if hasattr(x, "item") and not isinstance(x, (str, bytes)):
        try:
            return _clean(x.item())
        except (ValueError, AttributeError):
            return str(x)
    return x


def _fmt(x: Any, nd: int = 4) -> str:
    if x is None:
        return "—"
    if isinstance(x, float):
        if math.isnan(x):
            return "—"
        return f"{x:.{nd}f}"
    return html.escape(str(x))


def _svg_lines(series: dict[str, list[tuple[float, float]]], *, w: int = 640, h: int = 220, ylabel: str = "") -> str:
    pts = [p for s in series.values() for p in s if p[1] is not None and math.isfinite(p[1])]
    if not pts:
        return "<p>bez dát</p>"
    xs = sorted({p[0] for p in pts})
    y0, y1 = min(min(p[1] for p in pts), 0.0), max(max(p[1] for p in pts), 0.0)
    if y1 == y0:
        y1 = y0 + 1
    pad = 40

    def X(x):
        i = xs.index(x)
        return pad + (w - 2 * pad) * (i / max(len(xs) - 1, 1))

    def Y(y):
        return h - pad - (h - 2 * pad) * (y - y0) / (y1 - y0)
    parts = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">',
             f'<line x1="{pad}" x2="{w - pad}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="#999" stroke-dasharray="3 3"/>']
    for x in xs:
        parts.append(f'<text x="{X(x):.1f}" y="{h - pad + 16}" font-size="10" text-anchor="middle">{x:g}</text>')
    for y in (y0, (y0 + y1) / 2, y1):
        parts.append(f'<text x="{pad - 4}" y="{Y(y):.1f}" font-size="10" text-anchor="end">{y:.3f}</text>')
    colors = ("#2a6fdb", "#d9822b", "#1b9e77", "#7570b3", "#e7298a", "#66a61e")
    for k, (name, s) in enumerate(series.items()):
        s = [p for p in s if p[1] is not None and math.isfinite(p[1])]
        if not s:
            continue
        c = colors[k % len(colors)]
        d = " ".join(f"{'M' if i == 0 else 'L'}{X(x):.1f},{Y(y):.1f}" for i, (x, y) in enumerate(s))
        parts.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="2"/>')
        parts.append(f'<text x="{w - pad + 2}" y="{pad + 12 * k}" font-size="10" fill="{c}">{html.escape(name)}</text>')
    parts.append(f'<text x="4" y="12" font-size="10">{html.escape(ylabel)}</text></svg>')
    return "".join(parts)


def _heat(xs: Sequence[Any], ys: Sequence[Any], cell, *, xl: str = "", yl: str = "") -> str:
    """Tabuľka s farbou bunky podľa znamienka hodnoty (zelená kladná, červená záporná)."""
    vals = [cell(x, y) for y in ys for x in xs]
    top = max([abs(v) for v in vals if isinstance(v, (int, float)) and math.isfinite(v)] or [1.0]) or 1.0
    th = "".join(f"<th>{html.escape(str(x))}</th>" for x in xs)
    out = [f"<table><thead><tr><th>{html.escape(yl)} \\ {html.escape(xl)}</th>{th}</tr></thead><tbody>"]
    for y in ys:
        tds = []
        for x in xs:
            v = cell(x, y)
            col = ""
            if isinstance(v, (int, float)) and math.isfinite(v):
                a = 0.15 + 0.6 * abs(v) / top
                col = f" style='background:rgba({'40,160,70' if v > 0 else '210,60,50'},{a:.2f})'"
            tds.append(f"<td{col}>{_fmt(v)}</td>")
        out.append(f"<tr><th>{html.escape(str(y))}</th>{''.join(tds)}</tr>")
    return "".join(out) + "</tbody></table>"


def _table(head: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    th = "".join(f"<th>{html.escape(str(x))}</th>" for x in head)
    tb = "".join("<tr>" + "".join(f"<td>{_fmt(v)}</td>" for v in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table>"


def _variant_rows(result: dict[str, Any]) -> list[dict[str, Any]]:
    ph = result["primary_horizon"]
    out = []
    for r in result["rows"]:
        st = (r.get("horizons") or {}).get(ph) or {}
        out.append({"market": r["market"], "timeframe": r["timeframe"], "params": json.dumps(r["params"], sort_keys=True),
                    "variant_id": r["variant_id"], "events": r.get("events"), "n": st.get("n"), "n_eff": st.get("n_eff"),
                    "mean": st.get("mean"), "ci_lo": (st.get("ci") or [None, None])[0],
                    "ci_hi": (st.get("ci") or [None, None])[1], "t_hac": st.get("t_hac"), "p": st.get("p"),
                    "p_adj": st.get("p_adj"), "p_adj_family": st.get("p_adj_family"),
                    "state": (r.get("decision") or {}).get("state")})
    return out


def write(out: Path, cfg: dict[str, Any], result: dict[str, Any]) -> dict[str, Path]:
    """Zapíše výstupy experimentu do adresára `out`."""
    import pandas as pd

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files: dict[str, Path] = {}
    (out / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    files["config"] = out / "config.json"
    (out / "quality.json").write_text(json.dumps(_clean(result["quality"]), ensure_ascii=False, indent=2, default=str),
                                      encoding="utf-8")
    files["quality"] = out / "quality.json"
    summ = {k: v for k, v in result.items() if k not in ("events",)}
    (out / "summary.json").write_text(json.dumps(_clean(summ), ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    files["summary"] = out / "summary.json"
    ev = result.get("events")
    if ev is not None and len(ev):
        ev.to_csv(out / "events.csv", index=False)
        files["events_csv"] = out / "events.csv"
        try:
            ev2 = ev.copy()
            for c in ev2.columns:
                if ev2[c].dtype == object:
                    ev2[c] = ev2[c].astype(str)
            ev2.to_parquet(out / "events.parquet", index=False)
            files["events_parquet"] = out / "events.parquet"
        except (ImportError, ValueError):
            pass
    vr = _variant_rows(result)
    pd.DataFrame(vr).to_csv(out / "variants.csv", index=False)
    files["variants"] = out / "variants.csv"
    (out / "report.html").write_text(_html(cfg, result, vr), encoding="utf-8")
    files["html"] = out / "report.html"
    return files


def _html(cfg: dict[str, Any], res: dict[str, Any], vr: list[dict[str, Any]]) -> str:
    ph = res["primary_horizon"]
    metric = res["primary_metric"]
    dec = res["decision"]
    rows = res["rows"]
    best_key = dec.get("variant")
    best = next((r for r in rows if r["variant_key"] == best_key), rows[0] if rows else None)
    sec: dict[str, str] = {}
    sec["Identifikácia hypotézy"] = _table(("pole", "hodnota"), [
        ("hypothesis_id", cfg["hypothesis_id"]), ("family_id", cfg["family_id"]), ("experiment", res["experiment"]),
        ("smer", cfg["direction"]), ("primárna metrika", cfg["primary_metric"]), ("test", cfg["test"]),
        ("min_effect", cfg.get("min_effect"))])
    sec["Ekonomické vysvetlenie"] = f"<p>{html.escape(str(cfg['explanation']))}</p>"
    sec["Presná definícia udalosti"] = "<pre>" + html.escape(json.dumps(
        {k: cfg.get(k) for k in ("event", "event_short", "filters", "repeat", "entry") if k in cfg},
        ensure_ascii=False, indent=2)) + "</pre>"
    sec["Použitý dátový rozsah"] = _table(("trh", "obdobie", "prvá sviečka", "posledná", "riadky", "verzia dát"), [
        (m, d["timerange"], d["first"], d["last"], d["rows"], d["data_version"]) for m, d in res["data"].items()])
    sec["Počet experimentov a variantov"] = _table(("položka", "hodnota"), [
        ("varianty vykonané", res["variants_done"]), ("testy v experimente (BHY)", res["n_tests"]),
        ("skoršie testy rodiny", res["n_family_prior"]), ("efektívny počet testov", res["n_eff_tests"])])
    sec["Počet udalostí"] = _table(("trh", "TF", "parametre", "kandidáti", "udalosti", "nejednoznačné", "zahrievanie"), [
        (r["market"], r["timeframe"], json.dumps(r["params"]), (r.get("scan") or {}).get("candidates"), r.get("events"),
         (r.get("scan") or {}).get("ambiguous"), r.get("warmup")) for r in rows])
    sec["Efektívna veľkosť vzorky"] = _table(("trh", "TF", "parametre", "n", "n_eff", "HAC lag", "neprekrývajúce n",
                                              "neprekrývajúce t"), [
        (r["market"], r["timeframe"], json.dumps(r["params"]), (r["horizons"].get(ph) or {}).get("n"),
         (r["horizons"].get(ph) or {}).get("n_eff"), (r["horizons"].get(ph) or {}).get("hac_lag"),
         ((r["horizons"].get(ph) or {}).get("non_overlapping") or {}).get("n"),
         ((r["horizons"].get(ph) or {}).get("non_overlapping") or {}).get("t")) for r in rows])
    curves = {}
    decay = {}
    # najlepší variant je v krivkách vždy (audit A2.9)
    shown = rows[:6] if best is None or best in rows[:6] else [best] + rows[:5]
    for r in shown:
        hs = sorted(r["horizons"])
        name = f"{r['market']} {r['timeframe']} {r['variant_id']}"
        curves[name] = [(h, (r["horizons"][h] or {}).get("mean")) for h in hs]
        prev, d = 0.0, []
        for h in hs:
            mu = (r["horizons"][h] or {}).get("mean")
            if mu is not None:
                d.append((h, mu - prev))
                prev = mu
        decay[name] = d
    sec["Forward Return Curve"] = _svg_lines(curves, ylabel=f"{metric} podľa horizontu (bary)")
    sec["Alpha Decay"] = _svg_lines(decay, ylabel=f"prírastok {metric} medzi horizontmi") + \
        "<p>Prírastok priemeru medzi susednými horizontmi; pokles k nule znamená vyhasnutie efektu.</p>"
    if best and best.get("excursion"):
        ex = best["excursion"]
        hs = sorted(int(h) for h in ex.get("horizons", {}))
        sec["MAE/MFE distribúcie"] = _svg_lines({
            "MFE priemer": [(h, ex["horizons"][h].get("mfe_mean")) for h in hs],
            "MAE priemer": [(h, ex["horizons"][h].get("mae_mean")) for h in hs]}, ylabel="ATR") + _table(
            ("horizont", "n", "MFE p50", "MFE p90", "MAE p50", "MAE p90"),
            [(h, ex["horizons"][h].get("n"), (ex["horizons"][h].get("mfe_pct") or {}).get(50),
              (ex["horizons"][h].get("mfe_pct") or {}).get(90), (ex["horizons"][h].get("mae_pct") or {}).get(50),
              (ex["horizons"][h].get("mae_pct") or {}).get(90)) for h in hs]) + \
            f"<p>Medián času do MFE {_fmt(ex.get('time_to_mfe_median'), 1)} barov, do MAE " \
            f"{_fmt(ex.get('time_to_mae_median'), 1)}; návrat z MFE {_fmt((ex.get('giveback_atr') or {}).get('mean'))} ATR.</p>"
    else:
        sec["MAE/MFE distribúcie"] = "<p>bez udalostí</p>"
    bl_rows = []
    for r in rows:
        b = r.get("baseline") or {}
        for mth in ("random", "hour_matched", "vol_matched", "regime_matched", "circular_shift", "unconditional"):
            x = b.get(mth)
            if isinstance(x, dict):
                bl_rows.append((r["market"], r["timeframe"], r["variant_id"], mth, b.get("observed"), x.get("null_mean"),
                                x.get("excess"), x.get("p_value")))
    sec["Baseline Comparison"] = _table(("trh", "TF", "variant", "vzorka", "udalosti", "kontrola", "excess", "p"),
                                        bl_rows) + "<p>Kladný výsledok bez výhody oproti kontrolnej vzorke nie je alpha.</p>"
    sec["Confidence Intervals"] = _table(("trh", "TF", "variant", "horizont", "priemer", "CI od", "CI do", "medián",
                                          "hit rate"), [
        (r["market"], r["timeframe"], r["variant_id"], h, s.get("mean"), (s.get("ci") or [None, None])[0],
         (s.get("ci") or [None, None])[1], s.get("median"), s.get("hit_rate"))
        for r in rows for h, s in sorted(r["horizons"].items())])
    sec["Výsledky po korekcii viacnásobného testovania"] = _table(
        ("trh", "TF", "parametre", "udalosti", "n_eff", "priemer", "p", "p_adj (BHY)", "p_adj rodina", "stav"),
        [(v["market"], v["timeframe"], v["params"], v["events"], v["n_eff"], v["mean"], v["p"], v["p_adj"],
          v["p_adj_family"], v["state"]) for v in vr])
    sec.update(_stage2(res, rows, best, ph, metric))
    sec["Dátové obmedzenia"] = "<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in (
        "Dáta sú len z obdobia L trhu (Data Guard); trezor B, rok A a C výskum nevidí.",
        "Rad futures je front-month bez spätnej úpravy; horizont cez rolovanie sa vylúčil.",
        "VWAP je aproximácia z OHLCV; footprint, bid/ask delta ani skutočný POC sa nepočítajú.",
        "D1 je deň v UTC podľa tradebot.core.candles, nie obchodný deň CME.",
        f"Kontrola kvality s chybou: {', '.join(res['quality_errors']) or 'žiadna'}.",
        "Prahy rozhodnutia sú podľa §19.4 smernice; RESEARCH_CANDIDATE stratégiu neschvaľuje.")) + "</ul>" + _table(
        ("trh", "kontrola", "stav", "hodnota"),
        [(m, q["check"], q["status"], json.dumps(_clean(q["value"]), ensure_ascii=False, default=str))
         for m, qs in res["quality"].items() for q in qs])
    sec["Reprodukovateľná konfigurácia"] = "<pre>" + html.escape(json.dumps(cfg, ensure_ascii=False, indent=2)) + \
        "</pre><p>Zopakovanie: " + (
            f"<code>python -m tester.research task run {html.escape(str(cfg['task']))}</code> (nová hypotéza úlohy)"
            if cfg.get("task") else
            "<code>python -m tester.research run tester/research/hypotheses/" + html.escape(cfg["hypothesis_id"])
            + ".json --free</code>") + " s tým istým commitom a verziou dát.</p>"
    sec["Výskumný záver"] = f"<p><b>{html.escape(dec['state'])}</b>" + \
        (" (stabilita sa nedá posúdiť)" if dec.get("pending_stability") else "") + "</p><ul>" + \
        "".join(f"<li>{html.escape(x)}</li>" for x in dec.get("reasons") or []) + \
        "</ul><p>Výskum stratégiu neschvaľuje. Ďalší krok je hlavička hypotézy a automat smernice.</p>"
    body = "".join(f"<section><h2>{i}. {html.escape(t)}</h2>{sec.get(t, '')}</section>" for i, t in enumerate(SECTIONS, 1))
    css = ("body{font-family:system-ui,sans-serif;max-width:1100px;margin:2em auto;padding:0 1em;color:#222}"
           "table{border-collapse:collapse;font-size:12px;margin:.5em 0}td,th{border:1px solid #ccc;padding:2px 6px}"
           "th{background:#f3f3f3}pre{background:#f7f7f7;padding:.5em;overflow:auto;font-size:12px}"
           ".stage2{color:#888}")
    return (f"<!doctype html><html lang='sk'><head><meta charset='utf-8'><title>{html.escape(cfg['hypothesis_id'])} "
            f"{html.escape(res['experiment'])}</title><style>{css}</style></head><body>"
            f"<h1>Výskum {html.escape(cfg['hypothesis_id'])}</h1>{body}</body></html>")


def _name(r: dict[str, Any]) -> str:
    return f"{r['market']} {r['timeframe']} {json.dumps(r['params'], sort_keys=True)}"


def _stage2(res: dict[str, Any], rows: list[dict[str, Any]], best: dict[str, Any] | None, ph: int,
            metric: str) -> dict[str, str]:
    sec: dict[str, str] = {}
    b = (best or {}).get("barrier") or {}
    if b.get("rows"):
        cells = {(r["fav"], r["adv"]): r for r in b["rows"]}
        sec["Barrier Analysis"] = (
            f"<p>{html.escape(_name(best))}, horizont {b['horizon']} barov, čistý výsledok v ATR po náklade. "
            "Bar so zásahom oboch bariér rozhodne 1m; ak ani 1m nerozhodne, konzervatívny výpočet berie stratu.</p>"
            "<h3>Konzervatívna očakávaná hodnota</h3>"
            + _heat(b["fav"], b["adv"], lambda x, y: (cells.get((x, y)) or {}).get("exp_conservative"),
                    xl="cieľ ATR", yl="stop ATR")
            + "<h3>Pravdepodobnosť, že cieľ príde prvý</h3>"
            + _heat(b["fav"], b["adv"], lambda x, y: (cells.get((x, y)) or {}).get("p_fav_first"),
                    xl="cieľ ATR", yl="stop ATR")
            + _table(("cieľ", "stop", "n", "P cieľ", "P stop", "P nič", "P nejasné", "EV konz.", "EV opt.", "medián barov"),
                     [(r["fav"], r["adv"], r["n"], r["p_fav_first"], r["p_adv_first"], r["p_none"], r["p_ambiguous"],
                       r["exp_conservative"], r["exp_optimistic"], r["median_bars_to_hit"]) for r in b["rows"]])
            + f"<p>{html.escape(b.get('note', ''))}</p>")
    else:
        sec["Barrier Analysis"] = f"<p>{html.escape(b.get('note') or 'bez smerových udalostí')}</p>"
    grid = res.get("grid") or {}
    parts = []
    for key, hm in (grid.get("heatmaps") or {}).items():
        cells = hm["cells"]
        parts.append(f"<h3>{html.escape(key)}</h3>" + _heat(
            hm["x_values"], hm["y_values"], lambda x, y, c=cells: c.get(json.dumps([x, y])),
            xl=hm["x"], yl=hm["y"] or ""))
    parts.append(_table(("variant", "susedia", "medián susedov", "min susedov", "plató"), [
        (_name(r), (r.get("plateau") or {}).get("neighbors"), (r.get("plateau") or {}).get("neighbor_median"),
         (r.get("plateau") or {}).get("neighbor_min"), (r.get("plateau") or {}).get("ok")) for r in rows]))
    tfst = grid.get("timeframe_stability") or {}
    if tfst:
        parts.append("<h3>Naprieč TF</h3>" + _table(("trh a parametre", "priemer podľa TF", "podiel kladných"), [
            (k, json.dumps(_clean(v["by_tf"])), v["sign_consistency"]) for k, v in tfst.items()]))
    rule = grid.get("rule") or {}
    parts.append(f"<p>Plató: medián susedov ≥ {_fmt(rule.get('plateau_neighbor_median_ratio'), 2)} × priemer variantu"
                 + (", všetci susedia kladní" if rule.get("plateau_neighbor_min_positive") else "") + ".</p>")
    sec["Parameter Heatmap"] = "".join(parts)
    rg_ = (best or {}).get("regimes") or {}
    if rg_:
        hm = rg_["heatmap_vol_trend"]
        sec["Regime Heatmap"] = (
            f"<p>{html.escape(_name(best))}, {html.escape(metric)}@{ph}. Režim je známy pri signáli (bez pohľadu dopredu).</p>"
            + _heat(["down", "flat", "up"], ["low", "mid", "high"], lambda t, v: (hm[v][t] or {}).get("mean"),
                    xl="trend", yl="volatilita")
            + _table(("rozmer", "hodnota", "n", "priemer", "t HAC", "p", "p_adj", "oproti zvyšku", "p_diff_adj",
                      "podiel súčtu", "malá"), [
                (c["dimension"], c["value"], c["n"], c["mean"], c["t_hac"], c["p"], c.get("p_adj"), c.get("diff"),
                 c.get("p_diff_adj"), c["share_of_sum"], c["small"]) for c in rg_["cells"]])
            + f"<p>{html.escape(rg_.get('note', ''))}</p>")
        tr = best.get("regime_transition")
        if tr:
            sec["Regime Heatmap"] += "<h3>Zmena režimu</h3><pre>" + html.escape(
                json.dumps(_clean(tr), ensure_ascii=False, indent=1, default=str)[:4000]) + "</pre>"
    else:
        sec["Regime Heatmap"] = "<p>bez udalostí</p>"
    stab = {_name(r): r.get("stability") or {} for r in rows}
    years = sorted({y for s in stab.values() for y in (s.get("yearly") or {})})
    names = list(stab)
    sec["Yearly Stability"] = _heat(years, names, lambda y, n: ((stab[n].get("yearly") or {}).get(y) or {}).get("mean"),
                                    xl="rok", yl="variant") + _table(
        ("variant", "podiel kladných rokov", "najhorší rok", "smer long", "smer short", "bez 5 % najlepších", "kontroly"),
        [(n, s.get("years_positive_share"), s.get("worst_year_mean"), (s.get("direction") or {}).get("long"),
          (s.get("direction") or {}).get("short"), (s.get("concentration") or {}).get("mean_without_top5pct"),
          json.dumps(r.get("stability_checks"))) for n, s, r in zip(names, stab.values(), rows)])
    if best and (best.get("stability") or {}).get("rolling_12m"):
        rl = best["stability"]["rolling_12m"]
        ks = list(rl)
        sec["Yearly Stability"] += "<h3>Kĺzavých 12 mesiacov (najlepší variant)</h3>" + _svg_lines(
            {"priemer 12 m": [(i, rl[k]) for i, k in enumerate(ks)]}, ylabel=f"{ks[0]} … {ks[-1]}")
    cm = res.get("cross_market") or {}
    if cm:
        sec["Cross-Market Stability"] = _table(
            ("TF a parametre", "trhy (priemer, p_adj)", "podiel kladných", "nezávislé potvrdenia", "korelované potvrdenia",
             "korelácia mesiacov", "prenosné"),
            [(k, "; ".join(f"{m} {_fmt(v['mean'])} ({_fmt(v['p_adj'])})" for m, v in g["markets"].items()),
              g["sign_consistency"], g["independent_confirmations"], g["correlated_confirmations"],
              json.dumps(_clean(g["result_correlation"])), g["transferable"]) for k, g in cm.items()]) + \
            "<p>Potvrdenie z tej istej triedy aktív (napríklad ES a MNQ) je korelované a nepočíta sa ako nezávislé.</p>"
    else:
        sec["Cross-Market Stability"] = "<p>Experiment má jeden trh.</p>"
    cms = sorted({c for s in stab.values() for c in (s.get("cost") or {})}, key=float)
    sec["Cost Sensitivity"] = (_heat(cms, names, lambda c, n: (stab[n].get("cost") or {}).get(c),
                                     xl="násobok nákladu", yl="variant")
                               + _table(("variant", "break-even násobok nákladu"),
                                        [(n, s.get("break_even_cost_mult")) for n, s in stab.items()])) if cms else \
        "<p>Metrika nie je čistá; citlivosť na náklad sa nepočíta.</p>"
    dls = sorted({d for s in stab.values() for d in (s.get("entry_delay") or {})}, key=int)
    refs = sorted({k for s in stab.values() for k in (s.get("reference_price") or {})})
    sec["Entry Delay Sensitivity"] = _heat(
        dls, names, lambda d, n: ((stab[n].get("entry_delay") or {}).get(d) or {}).get("mean"),
        xl="oneskorenie (bary)", yl="variant") + (_table(["variant"] + refs, [
            [n] + [((s.get("reference_price") or {}).get(k) or {}).get("mean") for k in refs]
            for n, s in stab.items()]) if refs else "") + \
        "<p>Oneskorenie posunie vstup aj výstup o d barov; ATR zostane zo signálu. Iná cena vstupu je v druhej tabuľke.</p>"
    return sec
