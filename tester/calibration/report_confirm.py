"""Report nezávislého potvrdenia `prod · K8 · diag` (stage `confirm_alt`, 05_PLAN_POTVRDENIA.md).

Intervaly sú presné Clopper–Pearsonove (obojstranné 95 %), simultánne Bonferroniho cez rodinu intervalov ochrany
(`FAMILY`). Kritérium má tri stavy: **splnené** (horná hranica < limit), **preukázane prekročené** (dolná hranica >
limit), inak **nepreukázané** (nedostatočný dôkaz, nie dôkaz prekročenia).
"""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path
from typing import Any

from .confirm_alt import BY_NAME, GROUPS, PRIMARY, SECONDARY, TARGET, max_errors, sample, seed_of
from .report import wilson
from .report_alt import approved

__all__ = ["confirm_report", "clopper_pearson", "mcnemar_p", "state"]

STEPS = (("k4", "4 ladenie"), ("k5", "5 plató"), ("k6", "6 WF"), ("k9", "9 odolnosť"), ("k8", "8 trezor"))
HARD = tuple(g for g in GROUPS if g.role == "hard")
UNCOND = tuple(g for g in GROUPS if g.role == "uncond")
#: rodina simultánnych intervalov ochrany: 9 podmienených + agregát + 9 nepodmienených náročných + pôvodné + proces
FAMILY = 2 * len(HARD) + 3
LIMIT_AGG, LIMIT_TYPE, LIMIT_UNC = 0.01, 0.05, 0.01
VARIANTS = (PRIMARY, *SECONDARY)


def _log_pmf(k: int, n: int, p: float) -> float:
    if p <= 0:
        return 0.0 if k == 0 else -math.inf
    if p >= 1:
        return 0.0 if k == n else -math.inf
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p) + (n - k) * math.log1p(-p)


def _cdf(k: int, n: int, p: float) -> float:
    """P(X ≤ k), X ~ Bin(n, p)."""
    return min(1.0, sum(math.exp(_log_pmf(i, n, p)) for i in range(k + 1)))


def _solve(f: Any, target: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(80):          # f je klesajúca v p
        mid = (lo + hi) / 2
        if f(mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Presný obojstranný interval (1 − alpha) pre podiel k / n."""
    if n == 0:
        return (math.nan, math.nan)
    # dolná hranica = 1 − horná hranica pre podiel neúspechov (n − k) / n
    lo = 0.0 if k == 0 else 1 - _solve(lambda q: _cdf(n - k, n, q), alpha / 2)
    hi = 1.0 if k == n else _solve(lambda p: _cdf(k, n, p), alpha / 2)
    return lo, hi


def mcnemar_p(b: int, c: int) -> float:
    """Presný obojstranný McNemarov test (binomický s p = 1/2 na nezhodných pároch)."""
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * _cdf(min(b, c), n, 0.5))


def state(k: int, n: int, limit: float, alpha: float = 0.05) -> str:
    if n == 0:
        return "nerozhodnuté (bez vzorky)"
    lo, hi = clopper_pearson(k, n, alpha)
    if hi < limit:
        return "splnené"
    if lo > limit:
        return "preukázane prekročené"
    return "nepreukázané"


def _short(k: int, n: int, limit: float, full: int = TARGET) -> str:
    """Stav kritéria; pri n < `full` (nedosiahnutá vzorka) len vtedy definitívny, keď už prekročenie preukazuje
    dolná hranica alebo keď už k falošných ani pri plnom n nesplní limit (horná hranica Bin(full) ≥ limit)."""
    if n >= full:
        return state(k, n, limit)
    if n and clopper_pearson(k, n)[0] > limit:
        return "preukázane prekročené"
    if k and state(k, full, limit) != "splnené":     # ani pri plnej vzorke by k falošných limit nesplnilo
        return "nepreukázané"
    return "nerozhodnuté (nedostatočná vzorka)"


def _mcse(k: int, n: int) -> str:
    return f"{math.sqrt(k / n * (1 - k / n) / n) * 100:.1f}" if n else "—"


def _newcombe(a: int, b: int, c: int, d: int) -> tuple[float, float, float]:
    """Párový rozdiel p1 − p2 s 95 % CI (Newcombe 1998, metóda 10; Wilsonove intervaly + korekcia φ).
    a = oba schválili, b = len prvý, c = len druhý, d = žiadny."""
    n = a + b + c + d
    p1, p2 = (a + b) / n, (a + c) / n
    _, l1, u1 = wilson(a + b, n)
    _, l2, u2 = wilson(a + c, n)
    den = (a + b) * (c + d) * (a + c) * (b + d)
    phi = (a * d - b * c) / math.sqrt(den) if den else 0.0
    if a * d - b * c > 0:
        phi = (max(a * d - b * c - n / 2, 0)) / math.sqrt(den) if den else 0.0
    dd = p1 - p2
    lo = dd - math.sqrt(max(0.0, (p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2))
    hi = dd + math.sqrt(max(0.0, (u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2))
    return dd, lo, hi


def _pct(x: float, d: int = 1) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x * 100:.{d}f}"


def _ci(k: int, n: int, alpha: float = 0.05, d: int = 1) -> str:
    if n == 0:
        return "—"
    lo, hi = clopper_pearson(k, n, alpha)
    return f"{k}/{n} = {_pct(k / n, d)} % ({_pct(lo, d)}–{_pct(hi, d)})"


def _false(r: dict[str, Any], v: str) -> bool:
    t = (r.get("truth") or {}).get("cand_net_B")
    return approved(r, v) and (t is None or t <= 0)


def _step_ok(r: dict[str, Any], step: str, v: str) -> bool:
    k5, sch, gate = v.split("|")
    st = r.get("steps") or {}
    if step == "k5":
        return bool(((st.get("k5") or {}).get(k5) or {}).get("passed"))
    if step == "k6":
        return bool(((st.get("k6") or {}).get(sch) or {}).get(gate))
    return bool((st.get(step) or {}).get("passed"))


def _first_fail(r: dict[str, Any], v: str) -> str:
    if (r.get("steps") or {}).get("k4", {}).get("reason") == "bez víťaza":
        return "4 ladenie (bez víťaza)"
    for s, name in STEPS:
        if not _step_ok(r, s, v):
            if s == "k6":
                k = (r["steps"].get("k6") or {}).get(v.split("|")[1]) or {}
                why = [x for x, lab in (("pf_ok", "PF OOS"), ("wfe_ok", "WFE"), ("positive_ok", "kladné okná"))
                       if not k.get(x)]
                return name + " (" + ", ".join(why) + ")" if why else name + " (stabilita)"
            return name
    return "🟡"


def _med(xs: list[float]) -> str:
    xs = [x for x in xs if x is not None]
    return f"{statistics.median(xs):.0f}" if xs else "—"


def _protection(by: dict[str, dict[str, list[dict[str, Any]]]]) -> tuple[list[str], dict[str, str]]:
    a_sim = 0.05 / FAMILY
    out = ["## Ochrana pred falošnými schváleniami (primárny variant `prod · K8 · diag`)", "",
           f"Individuálne intervaly: presné 95 %. Simultánne: Bonferroni cez {FAMILY} intervalov ochrany "
           f"(spoločná hladina 95 %). Rozhoduje individuálne kritérium každej podmienky; všetky musia platiť "
           "naraz (intersection-union).", "",
           "### Náročné nuly po druhoch", "",
           "| druh | svetov (pevná predpona / spolu) | P(krok 4) v predpone | nepodmienené FP, 95 % | simultánne | "
           f"podmienené: prvých {TARGET} po kroku 4 | 95 % | MCSE (b. b.) | simultánne | z toho pravda v B > 0 | "
           "kritérium < 5 % |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    verdict: dict[str, str] = {}
    cond_all: list[dict[str, Any]] = []
    for g in HARD:
        s = by[g.name]
        fx, cond = s["fixed"], s["cond"]
        p4 = sum(r["steps"]["k4"]["passed"] for r in fx)
        kf = sum(_false(r, PRIMARY) for r in fx)
        kc = sum(_false(r, PRIMARY) for r in cond)
        st = _short(kc, len(cond), LIMIT_TYPE)
        verdict[g.name] = st
        pos = sum(((r.get("truth") or {}).get("cand_net_B") or 0) > 0 for r in cond)
        cond_all += cond
        lo_s, hi_s = clopper_pearson(kf, len(fx), a_sim)
        clo_s, chi_s = clopper_pearson(kc, len(cond), a_sim) if cond else (math.nan, math.nan)
        out.append(f"| {g.title} | {len(fx)} / {len(s['all'])} | {_pct(p4 / len(fx) if fx else math.nan, 0)} % | "
                   f"{_ci(kf, len(fx), d=2)} | do {_pct(hi_s, 2)} % | {len(cond)} | {_ci(kc, len(cond))} | "
                   f"{_mcse(kc, len(cond))} | do {_pct(chi_s)} % | {pos} | **{st}** |")
    k_agg, n_agg = sum(_false(r, PRIMARY) for r in cond_all), len(cond_all)
    verdict["agg"] = _short(k_agg, n_agg, LIMIT_AGG, full=TARGET * len(HARD))
    _, agg_sim = clopper_pearson(k_agg, n_agg, a_sim)
    out += ["", f"**Agregované podmienené FP** — rovnomerne vážená zmes deviatich druhov náročných núl po prechode "
            f"krokom 4 ({TARGET} svetov na druh): {_ci(k_agg, n_agg, d=2)}, MCSE {_mcse(k_agg, n_agg)} b. b., "
            f"simultánne do {_pct(agg_sim, 2)} %. "
            f"Kritérium < 1 %: **{verdict['agg']}**.",
            "", f"Interval agregátu je binomický pre n = {n_agg} pri rôznych p druhov (Poissonovo-binomické "
            "rozdelenie). Pri pevnom počte svetov na druh je P(K ≤ c) ≤ P(Bin(n, p̄) ≤ c) pre c ≤ n·p̄ − 1 "
            f"(Hoeffding 1956, veta 4); pri limite 1 % je n·p̄ = {n_agg * 0.01:.1f}, takže pre c ≤ "
            f"{max(0, math.floor(n_agg * 0.01 - 1))} je horná hranica konzervatívna (platná).",
            "", "Stĺpec „pravda v B > 0“: svety po kroku 4, ktorých kandidát má v B skutočnú kladnú čistú hodnotu "
            "(napr. `rfake`, keď náhodný režim B zhodou padne na výhodný). Podľa definície z ALT2 nemôžu byť "
            "falošným schválením a zostávajú v menovateli; uvádzajú sa, aby bolo vidno, koľko z nich nie je nulou.", ""]
    # nepodmienené
    out += ["### Nepodmienené falošné schválenia", "", "| skupina | 95 % | MCSE (b. b.) | simultánne | kritérium |",
            "|---|---|---|---|---|"]
    orig = [r for g in UNCOND for r in by[g.name]["fixed"]]
    k_o = sum(_false(r, PRIMARY) for r in orig)
    st_o = state(k_o, len(orig), LIMIT_UNC)
    verdict["orig"] = st_o if k_o == 0 or st_o == "preukázane prekročené" else \
        "nepreukázané (falošné schválenie v pôvodných nulách)"
    for g in UNCOND:
        rs = by[g.name]["fixed"]
        kk = sum(_false(r, PRIMARY) for r in rs)
        out.append(f"| {g.title} | {_ci(kk, len(rs), d=2)} | {_mcse(kk, len(rs))} | | |")
    out.append(f"| **pôvodné nuly spolu** | {_ci(k_o, len(orig), d=2)} | {_mcse(k_o, len(orig))} | do "
               f"{_pct(clopper_pearson(k_o, len(orig), a_sim)[1], 2)} % | 0 FP a < 1 %: **{verdict['orig']}** |")
    gr = by["h_garch"]["fixed"]
    k_g = sum(_false(r, PRIMARY) for r in gr)
    verdict["garch_unc"] = _short(k_g, len(gr), LIMIT_UNC, full=BY_NAME["h_garch"].fixed)
    out.append(f"| **GARCH nepodmienene (hlavná metrika GARCH, H4)** | {_ci(k_g, len(gr), d=2)} | "
               f"{_mcse(k_g, len(gr))} | do "
               f"{_pct(clopper_pearson(k_g, len(gr), a_sim)[1], 2)} % | < 1 %: **{verdict['garch_unc']}** |")
    proc = orig + [r for g in HARD for r in by[g.name]["fixed"]]
    k_p = sum(_false(r, PRIMARY) for r in proc)
    groups = list(UNCOND) + list(HARD)
    eq = statistics.mean(sum(_false(r, PRIMARY) for r in by[g.name]["fixed"]) / max(1, len(by[g.name]["fixed"]))
                         for g in groups)
    out += [f"| celý proces: všetky nulové svety (pevné vzorky) | {_ci(k_p, len(proc), d=2)} | "
            f"{_mcse(k_p, len(proc))} | do "
            f"{_pct(clopper_pearson(k_p, len(proc), a_sim)[1], 2)} % | len report |",
            f"| celý proces: priemer cez {len(groups)} scenárov s rovnakou váhou | {_pct(eq, 2)} % | | | len report |",
            "", "Nepodmienené FP každého druhu náročnej nuly sa počíta len z **pevnej predpony** seedov (pevné n, "
            "nezávislé od priebehu), nie z adaptívne predĺženej vzorky; preto je bežný binomický interval platný. "
            "Podmienená vzorka = prvých 80 prechodov krokom 4 v poradí seedu: svety sú nezávislé a o zaradení "
            "rozhoduje len krok 4, takže je to i. i. d. vzorka pevnej veľkosti z podmieneného rozdelenia.", ""]
    return out, verdict


def _power(by: dict[str, dict[str, list[dict[str, Any]]]]) -> tuple[list[str], dict[str, str]]:
    out = ["## Štatistická sila", "",
           "| scenár | variant | n | 🟡 | sila, 95 % CI | MCSE (b. b.) | FN | cieľ 80 % |", "|---|---|---|---|---|---|---|---|"]
    ver = {}
    for name in ("r150", "r130", "m_ES", "m_6E", "m_MGC", "m_BTC", "g_runi", "g_rtrue"):
        g, rs = BY_NAME[name], by[name]["fixed"]
        for v in VARIANTS:
            k, n = sum(approved(r, v) for r in rs), len(rs)
            if n == 0:
                continue
            p = k / n
            lo, hi = clopper_pearson(k, n)
            tgt = "splnený" if lo >= 0.80 else ("preukázane nesplnený" if hi < 0.80 else "nepreukázaný")
            if v == PRIMARY and g.role == "ref":
                ver[name] = tgt
            out.append(f"| {g.title} | `{v.replace('|', ' · ')}` | {n} | {k} | {_ci(k, n)} | "
                       f"{math.sqrt(p * (1 - p) / n) * 100:.1f} | {_pct(1 - p)} % | {tgt if v == PRIMARY else ''} |")
    out.append("")
    return out, ver


def _steps(by: dict[str, dict[str, list[dict[str, Any]]]]) -> list[str]:
    out = ["## Kroky — `prod · K8 · diag`", "",
           "Bunka: počet svetov po kroku · kumulatívne % / podmienené %. Základ je **pevná vzorka** skupiny (pri "
           "náročných nulách pevná predpona); pri náročných nulách druhý riadok „podmienene“ = prvých 80 prechodov "
           "krokom 4 (kroky 5–8). Svety z predĺženia sú len v stĺpci „spolu“ (bez intervalu: n je adaptívne).", "",
           "| skupina | vzorka | n | spolu (chyby / zopakované) | " + " | ".join(n for _, n in STEPS)
           + " | 🟡 (95 %) | MCSE (b. b.) | s / svet |",
           "|---|---|---|---|" + "---|" * len(STEPS) + "---|---|---|"]
    for g in GROUPS:
        sm = by[g.name]
        tot = f"{len(sm['all'])} ({len(sm['errors'])} / {sum(1 for r in sm['all'] if r.get('retried'))})"
        sec = _med([r.get("wall") for r in sm["all"]]) if sm["all"] else "—"
        for label, rs in (("pevná", sm["fixed"]),) + ((("podmienene", sm["cond"]),) if g.role == "hard" else ()):
            n, prev, cells = len(rs), len(rs), []
            alive = rs
            for s, _ in STEPS:
                alive = [r for r in alive if _step_ok(r, s, PRIMARY)]
                cells.append(f"{len(alive)} · {_pct(len(alive) / n if n else math.nan, 0)} / "
                             f"{_pct(len(alive) / prev if prev else math.nan, 0)}")
                prev = len(alive)
            out.append(f"| {g.title} | {label} | {n} | {tot if label == 'pevná' else ''} | " + " | ".join(cells)
                       + f" | {_ci(len(alive), n)} | {_mcse(len(alive), n)} | {sec if label == 'pevná' else ''} |")
    return out + [""]


def _reasons(by: dict[str, dict[str, list[dict[str, Any]]]]) -> list[str]:
    out = ["## Dôvody zamietnutia (prvý neúspešný krok, `prod · K8 · diag`)", "",
           "| skupina | dôvody | trezor: medián t / t_req (dosiahli trezor) |", "|---|---|---|"]
    for g in GROUPS:
        for label, rs in ((g.title, by[g.name]["fixed"]),) + (
                ((g.title + " — podmienene", by[g.name]["cond"]),) if g.role == "hard" else ()):
            c: dict[str, int] = {}
            for r in rs:
                f = _first_fail(r, PRIMARY)
                c[f] = c.get(f, 0) + 1
            vt = [r["steps"]["k8"] for r in rs if all(_step_ok(r, s, PRIMARY) for s in ("k4", "k5", "k6", "k9"))]
            tt = f"{statistics.median(x['t'] for x in vt):.2f} / {statistics.median(x['t_req'] for x in vt):.2f}" \
                if vt else "—"
            out.append(f"| {label} | " + ", ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda x: -x[1]))
                       + f" | {tt} |")
    return out + [""]


def _trades(by: dict[str, dict[str, list[dict[str, Any]]]]) -> list[str]:
    out = ["## Obchody a efektívny počet pozorovaní (kandidát kroku 4; mediány cez svety)", "",
           "n_eff = n / (1 + 2 Σ ρ_k), súčet autokorelácií výsledkov obchodov v poradí uzavretia po prvé ρ_k ≤ 0 "
           "(najviac 20 oneskorení); záporná autokorelácia sa nezapočíta, takže n_eff ≤ n "
           "(`alternatives.n_eff`).", "",
           "| skupina | obchody L | n_eff L | ρ₁ L | obchody po rokoch L | WF K8: okno min / medián | okien < 30 "
           "| min. obch. režimu v okne | obchody trezor | n_eff trezor |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for g in GROUPS:
        rs = by[g.name]["cond"] if g.role == "hard" else \
            [r for r in by[g.name]["fixed"] if r["steps"]["k4"].get("passed")]
        if not rs:
            out.append(f"| {g.title} | — | | | | | | | | |")
            continue
        k4 = [r["steps"]["k4"] for r in rs]
        years = "—"
        if k4[0].get("years"):
            ws = list(k4[0]["years"])
            years = " / ".join(_med([k["years"].get(w) for k in k4]) for w in ws)
        k8w = [(r["steps"].get("k6") or {}).get("K8") or {} for r in rs]
        k8w = [w for w in k8w if w.get("fold_trades")]
        vault = [r["steps"].get("k8") or {} for r in rs]
        out.append(
            f"| {g.title} | {_med([k['trades'] for k in k4])} | {_med([k.get('n_eff') for k in k4])} | "
            f"{statistics.median([k['rho1'] for k in k4 if k.get('rho1') is not None] or [math.nan]):.3f} | {years} | "
            f"{_med([w['oos_trades_min'] for w in k8w])} / {_med([w['oos_trades_med'] for w in k8w])} | "
            f"{_med([sum(t < 30 for t in w['fold_trades']) for w in k8w])} | "
            f"{_med([(w.get('coverage') or {}).get('min_regime_trades') for w in k8w])} | "
            f"{_med([v.get('trades') for v in vault])} | {_med([v.get('n_eff') for v in vault])} |")
    return out + [""]


def _paired(by: dict[str, dict[str, list[dict[str, Any]]]]) -> list[str]:
    out = ["## Párové porovnania (exploratívne, bez vplyvu na verdikt)", "",
           "Pevné vzorky (pri náročných nulách aj podmienená vzorka). b = schválil primárny a porovnávaný nie, "
           "c = naopak; p = presný McNemar; rozdiel = primárny − porovnávaný v b. b., 95 % CI Newcombe (metóda 10).", "",
           "| skupina | porovnávaný | n | primárny / porovnávaný 🟡 | b / c | p | rozdiel (95 % CI) |",
           "|---|---|---|---|---|---|---|"]
    for g in GROUPS:
        for label, rs in ((g.title, by[g.name]["fixed"]),) + (
                ((g.title + " — podmienene", by[g.name]["cond"]),) if g.role == "hard" else ()):
            n = len(rs)
            if not n:
                continue
            for v in SECONDARY:
                a = [approved(r, PRIMARY) for r in rs]
                o = [approved(r, v) for r in rs]
                both = sum(x and y for x, y in zip(a, o))
                b = sum(x and not y for x, y in zip(a, o))
                c = sum(y and not x for x, y in zip(a, o))
                if not (sum(a) or sum(o)):
                    continue
                d, lo, hi = _newcombe(both, b, c, n - both - b - c)
                out.append(f"| {label} | `{v.replace('|', ' · ')}` | {n} | {sum(a)} / {sum(o)} | {b} / {c} | "
                           f"{mcnemar_p(b, c):.3g} | {d * 100:+.1f} ({lo * 100:+.1f} až {hi * 100:+.1f}) |")
    return out + ["", "Nevýznamný rozdiel nie je dôkaz rovnocennosti.", ""]


def _isolation(rows: list[dict[str, Any]], d: Path) -> tuple[bool, str]:
    """Izolácia celého experimentu: každé spustenie má koncový záznam s izoláciou OK, všetky spustenia aj všetky
    riadky majú ten istý odtlačok kódu a vstupov."""
    starts = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("meta-*.json")) if "-end" not in p.name]
    ends = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("meta-*-end.json"))]
    prints = {(m.get("code_before"), json.dumps(m.get("inputs"), sort_keys=True)) for m in starts} | \
        {(m.get("code_after"), json.dumps(m.get("inputs"), sort_keys=True)) for m in ends} | \
        {(r.get("code"), json.dumps(r.get("inputs"), sort_keys=True)) for r in rows}
    done = [m for m in ends if not m.get("interrupted")]
    ok = bool(done) and len(starts) == len(ends) and all(m.get("isolation_ok") for m in ends) and len(prints) == 1
    code, inputs = next(iter(prints)) if len(prints) == 1 else ("?", "{}")
    sha = ", ".join(f"{Path(k).name} {v[:12]}" for k, v in (json.loads(inputs) or {}).items())
    return ok, (f"Izolácia {'OK' if ok else 'PORUŠENÁ alebo NEOVERENÁ'}: spustení {len(starts)}, s koncovým "
                f"záznamom {len(ends)} (prerušených {len(ends) - len(done)}), odtlačkov {len(prints)}; kód {code}; "
                f"vstupy {sha}.")


def confirm_report(stage: str, rows: list[dict[str, Any]], meta_dir: Path) -> str:
    by = {g.name: sample(rows, g) for g in GROUPS}
    errs = [r for r in rows if "error" in r]
    retried = [r for r in rows if r.get("retried")]
    iso_ok, iso_txt = _isolation(rows, meta_dir)
    walls = [r.get("wall") or 0 for r in rows]
    prot, pv = _protection(by)
    powr, wv = _power(by)
    invalid = [g for g in GROUPS
               if sum(1 for r in by[g.name]["errors"] if r["seed"] < seed_of(g, g.fixed + max_errors(g)))
               > max_errors(g)]
    inv_prot = [g.title for g in invalid if g.role in ("hard", "uncond")]
    inv_pow = [g.title for g in invalid if g.role == "ref"]
    small = [g.title for g in HARD if len(by[g.name]["cond"]) < TARGET]
    crit = {k: v for k, v in pv.items()}
    garch_only = crit.get("h_garch", "").startswith("nerozhodnuté") and crit.get("garch_unc") == "splnené"
    if any(v == "preukázane prekročené" for v in crit.values()):
        protection = "nesplnená — preukázané prekročenie limitu"
    elif any(v.startswith("nepreukázané") for v in crit.values()):
        protection = "nesplnená — nedostatočný dôkaz splnenia"
    elif inv_prot or not iso_ok:
        protection = "nerozhodnutá — technická neplatnosť"
    elif garch_only and all(v == "splnené" for k, v in crit.items() if k not in ("h_garch", "agg")) \
            and not crit["agg"].startswith(("nepreukázané", "preukázane")):
        protection = "splnená s výhradou — GARCH podmienené nerozhodnuté (nepodmienené GARCH splnené)"
    elif any(v.startswith("nerozhodnuté") for v in crit.values()):
        protection = "nerozhodnutá — nedostatočná vzorka"
    else:
        protection = "splnená"
    target = wv.get("r150") == "splnený" and wv.get("r130") == "splnený"
    if protection.startswith("nesplnená"):
        overall = "nepotvrdené — " + protection.split("— ")[1]
    elif protection.startswith("nerozhodnutá"):
        overall = "nerozhodnuté — " + protection.split("— ")[1]
    elif inv_pow:
        overall = "ochrana potvrdená, sila nerozhodnutá (technická neplatnosť referencií)"
    elif protection == "splnená" and target:
        overall = "potvrdené"
    else:
        tw = f"PF 1,50 {wv.get('r150', '—')}, PF 1,30 {wv.get('r130', '—')}"
        overall = "čiastočne potvrdené" + (f" (cieľ 80 % — {tw})" if not target else "") + (
            " (GARCH podmienené nerozhodnuté)" if protection != "splnená" else "")
    lines = [f"# Nezávislé potvrdenie `prod · K8 · diag` — {stage}", "",
             f"Svetov {len(rows)} (trvalé technické chyby {len(errs)}, zopakované {len(retried)}), "
             f"{sum(walls) / 3600:.2f} h jadra. {iso_txt}", "",
             "## Verdikt (05_PLAN_POTVRDENIA.md, časť E)", "",
             "| otázka | výsledok |", "|---|---|",
             f"| ochrana pred falošnými schváleniami | **{protection}** — H1 agregát {pv['agg']}, H3 pôvodné nuly "
             f"{pv['orig']}, H4 GARCH nepodmienene {pv['garch_unc']}, H2 druhy: "
             + ", ".join(f"{g.name[2:]} {pv[g.name]}" for g in HARD) + " |",
             "| dosiahnutá sila (PF 1,50 / PF 1,30) | pozri sekciu Sila |",
             f"| cieľ 80 % | PF 1,50: {wv.get('r150', '—')}, PF 1,30: {wv.get('r130', '—')} |",
             f"| nedostatočná vzorka | {', '.join(small) if small else 'nie'}; technicky neplatné skupiny "
             f"(chyby > 1 %): {', '.join(g.title for g in invalid) if invalid else 'žiadne'} |",
             f"| **celkovo** | **{overall}** |", ""]
    lines += prot + powr + _steps(by) + _reasons(by) + _trades(by) + _paired(by)
    lines += ["## Technické chyby", ""] + ([f"- {r.get('group')} seed {r.get('seed')}: {r['error']}" for r in errs]
                                          or ["Žiadne trvalé."]) + [""]
    if retried:
        lines += ["Zopakované s tým istým seedom (prvý pokus zlyhal): "
                  + ", ".join(f"{r.get('group')}/{r.get('seed')}" for r in retried), ""]
    return "\n".join(lines) + "\n"
