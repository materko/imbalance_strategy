"""Trezor (krok 8b), iný trh (8c) a Monte Carlo veľkosti podľa SMERNICE V2 (zadanie U9).

Vstup sú obchody behu na trezore (`cli run --hypothesis … --vault B`), výsledok je stav trezoru ✅ 🟡 ⏳ ❌:

* **Počet obchodov** na trh a trezor (trhy sa nesčítavajú): < 150 → ⏳; 🟡 pri ≥ 150, t ≥ t_req, PF ≥ 1,10 a ≥ 60 %
  rokov v pluse; ✅ pri ≥ 200, t ≥ t_req, PF ≥ 1,15, ≥ 60 % rokov v pluse a žiadnom roku pod 0,90. Pri šikmosti
  R < −1 treba ≥ 250 obchodov a t_req + 0,3.
* **t = min(t z obchodov, t z mesačného PnL)**, t = priemer / σ · √n; mesačné t len pri ≥ 24 mesiacoch, inak t
  z obchodov s HAC (Newey–West, lag ⌊4·(n/100)^(2/9)⌋).
* **t_req** z BHY nad k_eff (§13 bod 2, `tester.register.vault_t_req`) − 0,3 za ekonomický dôvod, + 0,5 pri výnimke pod 50 obchodov
  za rok, + 0,3 pri šikmosti < −1.
* **Rok A:** PF ≥ 1,0, inak ❌. **8c, iný trh:** príbuzný PF ≥ 0,95, inak ❌; iný typ trhu PF ≥ 1,05; bez príbuzného
  trhu (MGC, 6E) najviac 🟡.
* **Monte Carlo** (`monte_carlo`): blokový bootstrap mesačných blokov trezoru, PF_MC = 1 + (PF − 1) / 2, kým n < 300
  (zisky sa skrátia), horizont = obchody za rok × 2; riziko na obchod ≤ 5 % / p95 DD v R. Bez MC najviac 🟡.

    PY -m tester.vault <run_id> --hypothesis orb-pondelok      # raz; podmienky z hlavičky, rok A a 8c z registra
"""

from __future__ import annotations

import argparse
import math
import random
from datetime import datetime
from typing import Any, Sequence

__all__ = ["r_multiples", "t_stats", "newey_west_t", "evaluate", "check_run", "run_problems", "months_of", "monte_carlo", "main",
           "RELATED", "VAULT_LIMITS"]

#: Príbuzné trhy (8c) — bez príbuzného najviac 🟡. MGC↔SI a 6E↔6B by boli príbuzné, ale SI ani 6B v archíve nie sú
#: (stiahnutie schvaľuje používateľ) — preto MGC a 6E nemajú príbuzný trh a sú najviac 🟡.
RELATED = {"MNQ": ("ES", "MYM"), "ES": ("MNQ", "MYM"), "MYM": ("MNQ", "ES"), "BTC": ("ETH",), "MGC": (), "6E": ()}


def r_multiples(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """R každého obchodu = zisk / riziko pri vstupe (|vstup − počiatočný SL| × množstvo × hodnota bodu)."""
    out = []
    for r in rows:
        sl = r.get("initial_stop_loss_abs")
        try:
            risk = abs(float(r["open_rate"]) - float(sl)) * float(r.get("amount") or 0) * float(r.get("point_value") or 1)
        except (TypeError, ValueError, KeyError):
            continue
        if risk <= 0:
            continue
        out.append({"r": float(r["profit_abs"]) / risk, "pnl": float(r["profit_abs"]), "close": str(r.get("close_date") or "")})
    return out


def _mean_sd(xs: Sequence[float]) -> tuple[float, float]:
    n = len(xs)
    m = sum(xs) / n
    var = sum((x - m) ** 2 for x in xs) / (n - 1) if n > 1 else 0.0
    return m, math.sqrt(var)


def newey_west_t(xs: Sequence[float]) -> float:
    """t priemeru s HAC rozptylom Newey–West, lag = ⌊4·(n/100)^(2/9)⌋."""
    n = len(xs)
    if n < 3:
        return 0.0
    m = sum(xs) / n
    e = [x - m for x in xs]
    lag = int(math.floor(4 * (n / 100) ** (2 / 9)))
    g0 = sum(v * v for v in e) / n
    s = g0
    for k in range(1, lag + 1):
        gk = sum(e[i] * e[i - k] for i in range(k, n)) / n
        s += 2 * (1 - k / (lag + 1)) * gk
    return m / math.sqrt(s / n) if s > 0 else 0.0


def _skew(xs: Sequence[float]) -> float:
    m, sd = _mean_sd(xs)
    if sd == 0 or len(xs) < 3:
        return 0.0
    return sum((x - m) ** 3 for x in xs) / len(xs) / sd ** 3


def months_of(timerange: str) -> list[str]:
    """Všetky kalendárne mesiace obdobia `YYYYMMDD-YYYYMMDD` (koniec bez)."""
    a, b = timerange.split("-")
    y, m = int(a[:4]), int(a[4:6])
    end = datetime.strptime(b, "%Y%m%d")
    last = (end.year, end.month) if end.day > 1 else ((end.year, end.month - 1) if end.month > 1 else (end.year - 1, 12))
    out = []
    while (y, m) <= last:
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def _monthly(rs: Sequence[dict[str, Any]], months: Sequence[str] | None = None) -> dict[str, float]:
    """Mesačný súčet R; s `months` sú v rade **všetky** kalendárne mesiace obdobia, prázdny = 0 (34_A A6)."""
    out: dict[str, float] = {m: 0.0 for m in months or ()}
    for r in rs:
        m = r["close"][:7]
        if len(m) == 7:
            out[m] = out.get(m, 0.0) + r["r"]
    return dict(sorted(out.items()))


def t_stats(rs: Sequence[dict[str, Any]], months: Sequence[str] | None = None) -> dict[str, Any]:
    """t z obchodov (obyčajné aj HAC), mesačné t a výsledné t podľa pravidla 8b. `months` = všetky mesiace trezoru."""
    xs = [r["r"] for r in rs]
    out: dict[str, Any] = {"n": len(xs)}
    if len(xs) < 3:
        out.update(t=0.0, t_trades=0.0, t_hac=0.0, t_monthly=None, months=0, skew=0.0)
        return out
    m, sd = _mean_sd(xs)
    t_tr = m / sd * math.sqrt(len(xs)) if sd > 0 else 0.0
    t_hac = newey_west_t(xs)
    mon = list(_monthly(rs, months).values())
    t_mon = None
    if len(mon) >= 24:
        mm, msd = _mean_sd(mon)
        t_mon = mm / msd * math.sqrt(len(mon)) if msd > 0 else 0.0
    t = min(t_tr, t_mon) if t_mon is not None else t_hac
    out.update(t=t, t_trades=t_tr, t_hac=t_hac, t_monthly=t_mon, months=len(mon), skew=_skew(xs), mean_r=m)
    return out


def _years(rows: Sequence[dict[str, Any]], months: Sequence[str] | None = None) -> dict[str, dict[str, float]]:
    """PF, PnL a váha každého roka; váha = podiel mesiacov roka v trezore (neúplný rok pomerne, 34_A A15)."""
    out: dict[str, dict[str, float]] = {}
    for m in months or ():
        out.setdefault(m[:4], {"gp": 0.0, "gl": 0.0, "pnl": 0.0, "months": 0})["months"] += 1
    for r in rows:
        y = str(r.get("close_date") or "")[:4]
        if len(y) != 4:
            continue
        d = out.setdefault(y, {"gp": 0.0, "gl": 0.0, "pnl": 0.0, "months": 0 if months else 12})
        p = float(r["profit_abs"])
        d["pnl"] += p
        if p > 0:
            d["gp"] += p
        else:
            d["gl"] -= p
    for d in out.values():
        d["pf"] = d["gp"] / d["gl"] if d["gl"] > 0 else (math.inf if d["gp"] > 0 else 0.0)
        d["weight"] = (d["months"] or 12) / 12
    return out


def monte_carlo(rs: Sequence[dict[str, Any]], *, trades_per_year: float, pf: float, paths: int = 10_000,
                seed: int = 1) -> dict[str, Any]:
    """Blokový bootstrap mesačných blokov R trezoru; horizont = obchody za rok × 2; PF_MC = 1 + (PF − 1)/2 pri n < 300.
    Vráti p95 najväčší pokles v R a riziko na obchod = 5 % / p95 DD."""
    months: dict[str, list[float]] = {}
    for r in rs:
        months.setdefault(r["close"][:7], []).append(r["r"])
    blocks = [v for _k, v in sorted(months.items()) if v]
    if not blocks:
        return {}
    scale = 1.0
    if len(rs) < 300 and pf > 1:
        pf_mc = 1 + (pf - 1) / 2
        scale = pf_mc / pf       # zisky sa skrátia, straty ostanú -> PF = PF_MC
    horizon = max(1, int(round(trades_per_year * 2)))
    rng = random.Random(seed)
    dds = []
    for _ in range(paths):
        eq = peak = dd = 0.0
        n = 0
        while n < horizon:
            for x in rng.choice(blocks):
                eq += x * scale if x > 0 else x
                peak = max(peak, eq)
                dd = max(dd, peak - eq)
                n += 1
                if n >= horizon:
                    break
        dds.append(dd)
    dds.sort()
    p95 = dds[int(0.95 * (len(dds) - 1))]
    return {"paths": paths, "horizon_trades": horizon, "pf_mc": 1 + (pf - 1) / 2 if len(rs) < 300 and pf > 1 else pf,
            "dd95_r": p95, "risk_pct": (5.0 / p95) if p95 > 0 else None}


#: hranice 8b (hlavička ich smie len sprísniť: `tester.register.header_limits`)
VAULT_LIMITS = {"vault_trades_min": 150, "vault_trades_green": 200, "vault_pf_min": 1.10, "vault_pf_green": 1.15}


def evaluate(rows: Sequence[dict[str, Any]], *, k: int, market: str | None = None, economic: bool = False,
             few_trades: bool = False, year_a_pf: float | None = None, related_pf: float | None = None,
             other_pf: float | None = None, mc_paths: int = 10_000, timerange: str | None = None,
             regime_ok: bool | None = True, limits: dict[str, float] | None = None,
             points: bool = False, holes_share: float | None = None,
             t_req_base: float | None = None) -> dict[str, Any]:
    """Stav trezoru 8b (a 8c, rok A, MC) z obchodov behu na trezore.

    `timerange` = obdobie trezoru: mesačné t a „60 % rokov v pluse“ idú cez všetky jeho kalendárne mesiace
    (prázdny = 0, neúplný rok pomerne). `regime_ok` = iný režim zmeraný a splnený (False/None -> najviac ⏳).
    `points` = 8c s bodovými prahmi (-> najviac ⏳). `holes_share` = podiel seáns trezoru C v dierach zdroja
    (`tester.c_source`, 2A): > 10 % -> najviac ⏳. `t_req_base` = prah BHY bez úprav (§13 bod 2,
    `register.vault_t_req`); bez neho Bonferroni z `k`."""
    from .register import t_req

    if not k or int(k) < 1:
        raise ValueError("k trezoru chýba — bez neho sa trezor nevyhodnocuje (nie k = 1)")
    lim = {**VAULT_LIMITS, **{x: v for x, v in (limits or {}).items() if x in VAULT_LIMITS}}
    months = months_of(timerange) if timerange else None
    rs = r_multiples(rows)
    no_sl = len(rows) - len(rs)
    st = t_stats(rs, months)
    gp = sum(float(r["profit_abs"]) for r in rows if float(r["profit_abs"]) > 0)
    gl = -sum(float(r["profit_abs"]) for r in rows if float(r["profit_abs"]) < 0)
    pf = gp / gl if gl > 0 else (math.inf if gp > 0 else 0.0)
    years = _years(rows, months)
    w_all = sum(d["weight"] for d in years.values())
    share = sum(d["weight"] for d in years.values() if d["pnl"] > 0) / w_all if w_all else 0.0
    worst = min((d["pf"] for d in years.values() if d["gp"] or d["gl"]), default=None)
    skew_bad = st.get("skew", 0.0) < -1
    if t_req_base is not None:
        req = float(t_req_base) - (0.3 if economic else 0) + (0.5 if few_trades else 0) + (0.3 if skew_bad else 0)
    else:
        req = t_req(int(k), economic=economic, few_trades=few_trades, skew=skew_bad)
    n = len(rows)
    n_min_y, n_min_g = ((250, 250) if skew_bad else (int(lim["vault_trades_min"]), int(lim["vault_trades_green"])))
    span_years = 0.0
    if rows:
        d0 = min(datetime.fromisoformat(str(r["open_date"]).replace("Z", "+00:00")) for r in rows)
        d1 = max(datetime.fromisoformat(str(r["close_date"]).replace("Z", "+00:00")) for r in rows)
        span_years = max((d1 - d0).days / 365.25, 1 / 12)
    if months:
        span_years = len(months) / 12
    mc = monte_carlo(rs, trades_per_year=n / span_years if span_years else n, pf=pf, paths=mc_paths) if rs and mc_paths else {}
    reasons: list[str] = []
    if no_sl:
        reasons.append(f"{no_sl} obchodov bez počiatočného SL — v t ani MC nie sú (R sa nedá spočítať)")
    if year_a_pf is not None and year_a_pf < 1.0:
        status = "❌"
        reasons.append(f"rok A PF {year_a_pf:.2f} < 1,0")
    elif related_pf is not None and related_pf < 0.95:
        status = "❌"
        reasons.append(f"príbuzný trh PF {related_pf:.2f} < 0,95")
    elif n < n_min_y:
        status = "⏳"
        reasons.append(f"{n} obchodov < {n_min_y}")
    elif st["t"] < req or pf < lim["vault_pf_min"]:
        status = "❌"
        reasons.append(f"t {st['t']:.2f} < t_req {req:.2f}" if st["t"] < req else f"PF {pf:.2f} < {lim['vault_pf_min']:.2f}")
    elif share < 0.6:
        status = "❌"
        reasons.append(f"rokov v pluse {share * 100:.0f} % < 60 %")
    elif n >= n_min_g and pf >= lim["vault_pf_green"] and (worst is None or worst >= 0.90):
        status = "✅"
    else:
        status = "🟡"
        reasons.append(f"na ✅ treba ≥ {n_min_g} obchodov, PF ≥ {lim['vault_pf_green']:.2f} a žiadny rok pod 0,90")
    capped = []
    if status == "✅" and not mc:
        capped.append("bez Monte Carla najviac 🟡")
    if status == "✅" and market in RELATED and not RELATED[market]:
        capped.append(f"{market} bez príbuzného trhu (8c) najviac 🟡")
    if status == "✅" and other_pf is not None and other_pf < 1.05:
        capped.append(f"iný typ trhu PF {other_pf:.2f} < 1,05")
    if status == "✅" and related_pf is None and market in RELATED and RELATED[market]:
        capped.append("8c príbuzný trh nezmeraný")
    if capped:
        status = "🟡"
        reasons += capped
    if status in ("✅", "🟡") and not regime_ok:
        status = "⏳"
        reasons.append("iný režim nezmeraný alebo trezor je ten istý režim ako L — najviac ⏳ (8b)")
    if status in ("✅", "🟡") and points:
        status = "⏳"
        reasons.append("8c s bodovými prahmi — najviac ⏳ (prahy len v ATR alebo %)")
    if status in ("✅", "🟡") and holes_share is not None and holes_share > 0.10:
        status = "⏳"
        reasons.append(f"diery v dátach C {holes_share * 100:.0f} % seáns > 10 % — najviac ⏳ (2A)")
    return {"status": status, "reasons": reasons, "trades": n, "holes_share": holes_share, "trades_r": len(rs), "no_sl": no_sl, "pf": pf,
            "t": st["t"], "t_req": req, "k": int(k),
            "t_detail": st, "years": {y: round(d["pf"], 3) if math.isfinite(d["pf"]) else None for y, d in years.items()},
            "years_positive": share, "worst_year_pf": worst, "skew_r": st.get("skew"), "mc": mc,
            "year_a_pf": year_a_pf, "related_pf": related_pf, "other_pf": other_pf, "regime_ok": regime_ok}


def run_problems(rg: Any, rec: dict[str, Any], hypothesis: str, market: str, vault: str, root: Any = None) -> list[str]:
    """Beh musí byť v udalosti `vault_run` otvorenia (rovnaké id behu aj konfigurácia) — inak by sa po otvorení dalo
    pustiť viac konfigurácií a vyhodnotiť najlepšiu (41_C3 C3-19)."""
    s = rec.get("settings") or {}
    cid = rg.config_of(s.get("strategy"), s.get("pair"), s.get("timeframe"), rec.get("params"))
    runs = [e for e in rg.events(hypothesis, "vault_run", root) if e.get("market") == market and e.get("vault") == vault]
    if not runs:
        return ["trezor nemá zapísaný beh (vault_run) — beh trezoru len `cli run --hypothesis … --vault`"]
    if not any(e.get("run") == rec.get("id") and e.get("config_id") == cid for e in runs):
        return [f"beh {rec.get('id')} nie je beh otvorenia (vault_run {runs[-1].get('run')}) alebo má inú konfiguráciu"]
    return []


def check_run(rec: dict[str, Any], opening: dict[str, Any], hypothesis: str, market: str, vault: str) -> list[str]:
    """Je beh naozaj beh tohto otvorenia? (34_A A5) Obdobie = obdobie otvorenia, poznámka nesie hypotézu a trezor,
    plnenie fill v2 zapísané v behu, rolovanie nevypnuté. Vráti zoznam problémov (prázdny = v poriadku)."""
    s = rec.get("settings") or {}
    out = []
    if opening.get("timerange") and s.get("timerange") != opening["timerange"]:
        out.append(f"obdobie behu {s.get('timerange')} ≠ obdobie otvorenia {opening['timerange']}")
    if f"[{hypothesis}: trezor {market} {vault}" not in str(rec.get("note") or ""):
        out.append("poznámka behu nenesie „[<hypotéza>: trezor <trh> <B|C>“ (beh nebol spustený cez cli run --vault)")
    if s.get("fill") != "v2":
        out.append(f"plnenie behu {s.get('fill') or 'nezapísané'} — trezor chce fill v2 zapísaný v run.json (§3)")
    if s.get("skip_roll") == "off":
        out.append("beh s --skip-roll off — trezor ide s predvoleným rolovaním (auto)")
    from .register import RegisterError, check_roll_regime

    try:   # hypotéza drží režim back-adjustu svojich pokusov (U5.2 bod 6)
        check_roll_regime(hypothesis, s, "trezor", result=rec.get("result"))
    except RegisterError as e:
        out.append(str(e))
    if (rec.get("status") or "done") != "done":
        out.append(f"beh nie je hotový ({rec.get('status')})")
    return out


def main(argv: list[str] | None = None) -> int:
    """Vyhodnotí trezor **raz**. Podmienky (bonus, výnimka, hranice, režim) sú z otvorenia (hlavička commitnutá
    pred otvorením), rok A a 8c z registra; výsledok ide do `vaults.json` aj do registra a neprepisuje sa."""
    from . import register as rg
    from .webapp.store import RunStore

    ap = argparse.ArgumentParser(prog="python -m tester.vault", description=__doc__.split("\n\n")[0])
    ap.add_argument("run_id", help="beh na trezore v histórii (cli run --hypothesis … --vault B)")
    ap.add_argument("--hypothesis", required=True)
    ap.add_argument("--vault", default="B", choices=("B", "C"))
    ap.add_argument("--paths", type=int, default=10_000, help="cesty Monte Carla (0 = bez MC -> najviac 🟡)")
    ap.add_argument("--dry-run", action="store_true", help="len vypísať, nič nezapisovať")
    a = ap.parse_args(argv)
    store = RunStore()
    rec = store.get(a.run_id)
    if rec is None:
        print(f"beh {a.run_id} v histórii nie je")
        return 2
    pair = (rec.get("settings") or {}).get("pair")
    market = rg.market_of(pair)
    if market is None or rg.is_proxy(pair):
        print(f"pár behu {pair} nemá v §1 trezor (náhradný nástroj nie je trezor)")
        return 2
    data = rg.load_vaults()
    o = rg._opened_in(data, a.hypothesis, market, a.vault)
    if o is None:
        print(f"chyba: hypotéza {a.hypothesis} trezor {market} {a.vault} neotvorila — nič sa nezapisuje")
        return 2
    if not a.dry_run and not rg.opening_committed(a.hypothesis, market, a.vault):
        print("chyba: otvorenie trezoru nie je commitnuté vo vaults.json (zámok) — najprv commit, potom vyhodnotenie")
        return 2
    if o.get("result") and not a.dry_run:
        if o["result"].get("run") == a.run_id:
            print(f"trezor už vyhodnotený {o['result'].get('status')} (beh {a.run_id}) — výsledok sa neprepisuje")
            return 0
        print(f"chyba: trezor už vyhodnotený behom {o['result'].get('run')} — druhé vyhodnotenie sa odmieta")
        return 2
    problems = check_run(rec, o, a.hypothesis, market, a.vault)
    # vyhodnotiť smie len beh, ktorý prijatie zapísalo ako `vault_run` tohto otvorenia (token, 41_C3 C3-19)
    problems += run_problems(rg, rec, a.hypothesis, market, a.vault)
    if problems:
        print("chyba: beh nie je beh tohto otvorenia:\n  " + "\n  ".join(problems))
        return 2
    if not rg.k_eff_of(market, a.vault, data):
        print(f"chyba: k trezoru {market} {a.vault} nie je spočítané")
        return 2
    # m z otvorenia (`k_m`); starý zápis otvorenia bez neho: výpočet teraz, s režimom behu trezoru
    tq = rg.vault_t_req(market, a.vault, data, hypothesis=a.hypothesis, opening=o,
                        run_mode=rg.run_roll_mode(rec.get("settings"), rec.get("result")))
    k = tq["k_eff"]                   # k bez zhlukov, keď k_eff je v inom režime --roll-adjust než hypotéza
    if tq["warning"]:
        print(f"varovanie: {tq['warning']}")
    ya = (rg.events(a.hypothesis, "year_a") or [None])[-1]
    others = rg.events(a.hypothesis, "other_market")
    rel = [x["pf"] for x in others if x.get("related") and x.get("pf") is not None]
    oth = [x["pf"] for x in others if not x.get("related") and x.get("pf") is not None]
    res = evaluate(store.trades(a.run_id), k=k, market=market, economic=bool(o.get("economic")),
                   few_trades=bool(o.get("few_trades")), year_a_pf=(ya or {}).get("pf"),
                   related_pf=min(rel) if rel else None, other_pf=min(oth) if oth else None, mc_paths=a.paths,
                   timerange=o.get("timerange"), regime_ok=bool(o.get("regime_measured") and o.get("regime_other")),
                   limits=o.get("limits") or {}, points=any(x.get("points") for x in others),
                   t_req_base=tq["t_req"])
    mc = res["mc"] or {}
    print(f"trezor {market} {a.vault} ({a.hypothesis}): {res['status']} — {res['trades']} obchodov, PF {res['pf']:.2f}, "
          f"t {res['t']:.2f} / t_req {res['t_req']:.2f} (k {k}), rokov v pluse {res['years_positive'] * 100:.0f} %"
          + (f", MC p95 DD {mc['dd95_r']:.1f} R -> riziko ≤ {mc['risk_pct']:.2f} %" if mc.get("risk_pct") else ""))
    for r in res["reasons"]:
        print(f"  {r}")
    if a.dry_run:
        return 0
    result = {"run": a.run_id, "status": res["status"], "t": res["t"], "t_req": res["t_req"], "k": k,
              "t_req_method": "BHY", "trades": res["trades"], "pf": res["pf"] if math.isfinite(res["pf"]) else None, "reasons": res["reasons"],
              "risk_pct": mc.get("risk_pct"), "dd95_r": mc.get("dd95_r"), "no_sl": res["no_sl"],
              "k_fallback": tq["k_fallback"], "k_warning": tq["warning"]}
    s_ = rec.get("settings") or {}
    run_ev = [e for e in rg.events(a.hypothesis, "vault_run") if e.get("run") == a.run_id]
    cfg_id = (run_ev[-1].get("config_id") if run_ev else None) or rg.config_of(
        s_.get("strategy"), s_.get("pair"), s_.get("timeframe"), rec.get("params"))
    rg.append_event(a.hypothesis, "vault_result", {"market": market, "vault": a.vault, **result, "config_id": cfg_id,
                                                   **rg._roll_field(s_, rec.get("result")),
                                                   "mc": {"dd95_r": mc.get("dd95_r"), "risk_pct": mc.get("risk_pct")}})
    o["result"] = result
    rg.save_vaults(data)
    print("  zapísané do registra aj vaults.json (výsledok otvorenia, nemenný) — commitni oboje")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
