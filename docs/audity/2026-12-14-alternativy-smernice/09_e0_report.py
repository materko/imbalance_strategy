"""Report E0 (09_E0_report.md) podľa 08_METODIKA_E0.md; analýza určená textom metodiky.
Spustenie z koreňa repozitára: PYTHONPATH=. .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/09_e0_report.py"""

import collections
import json
import math
import statistics as st
from pathlib import Path

from tester.calibration.confirm_alt import BY_NAME, GROUPS, sample
from tester.calibration.report import wilson
from tester.calibration.report_confirm import clopper_pearson as cp

W = Path("tester/calibration_work/e0")
rows = [json.loads(x) for x in (W / "runs.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
conf = [json.loads(x) for x in (W / "inputs" / "confirm_alt_runs.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()]
by_conf = {(r["group"], r["seed"]): r for r in conf}
sam = {g.name: sample(conf, g) for g in GROUPS}
fixed_keys = {g: {r["seed"] for r in s["fixed"]} for g, s in sam.items()}
cond_keys = {g: {r["seed"] for r in s["cond"]} for g, s in sam.items()}
re = [r for r in rows if r.get("kind") == "vault_re"]
new = [r for r in rows if r.get("group", "").startswith("n_")]
P = []


def out(s=""):
    P.append(s)


def pct(k, n, d=1):
    if not n:
        return "—"
    lo, hi = cp(k, n)
    return f"{k}/{n} = {k / n * 100:.{d}f} % ({lo * 100:.{d}f}–{hi * 100:.{d}f})"


def med(xs, d=2):
    xs = [x for x in xs if x is not None]
    return f"{st.median(xs):.{d}f}" if xs else "—"


def fisher(a, b, c, d):
    n, r1, c1 = a + b + c + d, a + b, a + c

    def pr(x):
        return math.comb(r1, x) * math.comb(n - r1, c1 - x) / math.comb(n, c1)
    p0 = pr(a)
    lo, hi = max(0, c1 - (n - r1)), min(r1, c1)
    return min(1.0, sum(pr(x) for x in range(lo, hi + 1) if pr(x) <= p0 * (1 + 1e-9)))


def newcombe11(k1, n1, k2, n2):
    p1, p2 = k1 / n1, k2 / n2
    _, l1, u1 = wilson(k1, n1)
    _, l2, u2 = wilson(k2, n2)
    d = p1 - p2
    return d, d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def table(name, pairs):
    """pairs = [(wf_ok, vault_ok)]"""
    a = sum(w and v for w, v in pairs)
    b = sum(w and not v for w, v in pairs)
    c = sum(v and not w for w, v in pairs)
    d = sum(not w and not v for w, v in pairs)
    n = a + b + c + d
    if not n:
        return
    h = 0.5 if 0 in (a, b, c, d) else 0.0
    lor = math.log((a + h) * (d + h) / ((b + h) * (c + h)))
    se = math.sqrt(sum(1 / (x + h) for x in (a, b, c, d)))
    orr, olo, ohi = math.exp(lor), math.exp(lor - 1.96 * se), math.exp(lor + 1.96 * se)
    pv_w = a / (a + b) if a + b else math.nan
    pv_nw = c / (c + d) if c + d else math.nan
    if a and c and a + b and c + d:
        lrr = math.log(pv_w / pv_nw)
        serr = math.sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))
        rr = f"{pv_w / pv_nw:.2f} ({math.exp(lrr - 1.96 * serr):.2f}–{math.exp(lrr + 1.96 * serr):.2f})"
    else:
        rr = "—"
    den = (a + b) * (c + d) * (a + c) * (b + d)
    phi = (a * d - b * c) / math.sqrt(den) if den else math.nan
    dd = newcombe11(a, a + b, c, c + d) if a + b and c + d else (math.nan,) * 3
    verdict = "takmer nezávislé" if 0.67 <= olo and ohi <= 1.5 else (
        "preukázaná závislosť" if ohi < 0.67 or olo > 1.5 else "nepreukázané")
    exp = (a + b) / n * (a + c) / n
    out(f"| {name} | {n} | {a} | {b} | {c} | {d} | {pv_w * 100:.1f} / {pv_nw * 100:.1f} | "
        f"{(a / (a + c) * 100 if a + c else math.nan):.1f} / {(b / (b + d) * 100 if b + d else math.nan):.1f} | "
        f"{orr:.2f} ({olo:.2f}–{ohi:.2f}) | {rr} | {phi:.3f} | {fisher(a, b, c, d):.3g} | "
        f"{dd[0] * 100:+.1f} ({dd[1] * 100:+.1f} až {dd[2] * 100:+.1f}) | {a / n * 100:.1f} / {exp * 100:.1f} | **{verdict}** |")


# ---------------------------------------------------------------- hlavička
mism = [r for r in re if not r.get("match")]
errs = [r for r in rows if "error" in r]
ends = sorted(W.glob("meta-*-end.json"))
meta = json.loads(ends[-1].read_text(encoding="utf-8")) if ends else {}
codes = {r.get("code") for r in rows}
out("# E0 — výsledky (report podľa 08_METODIKA_E0.md)")
out()
out(f"Behov {len(rows)} (prepočet {len(re)}, nové {len(new)}), technické chyby {len(errs)}, nezhoda prepočtu s potvrdením "
    f"{len(mism)} ({len(mism) / max(1, len(re)) * 100:.2f} %, limit 0,5 %). Izolácia: {meta.get('isolation_ok')}, "
    f"odtlačok kódu {meta.get('code_before')} → {meta.get('code_after')}, odtlačkov v riadkoch {len(codes)}, "
    f"čas {meta.get('seconds', 0) / 60:.1f} min pri 6 procesoch.")
out()

# ---------------------------------------------------------------- Q2 prah
import os  # noqa: E402

os.environ["CALIBRATION_VAULTS"] = str(W / "inputs" / "vaults.json")
from statistics import NormalDist  # noqa: E402

from tester.register import k_of, vault_t_req  # noqa: E402

vd = json.loads((W / "inputs" / "vaults.json").read_text(encoding="utf-8"))
nd = NormalDist()
out("## Q2 — pôvod t_req (snapshot trezoru potvrdenia)")
out()
out("| trh | k (kľúče) | k_eff = m | iné otvorenia s výsledkom | r* | c(m) | p_max | **t_req BHY** | Bonferroni pri m | "
    "Bonferroni pri k | bez korekcie |")
out("|---|---|---|---|---|---|---|---|---|---|---|")
for mk in ("MNQ", "ES", "6E", "MGC", "BTC"):
    v = vault_t_req(mk, data=vd)
    out(f"| {mk} | {k_of(mk, 'B', vd)} | {v['k_eff']} | {v['others']} | {v['rank']} | {v['c']:.3f} | {v['p_max']:.2e} | "
        f"**{v['t_req_base']:.3f}** | {nd.inv_cdf(1 - 0.025 / v['k_eff']):.3f} | "
        f"{nd.inv_cdf(1 - 0.025 / k_of(mk, 'B', vd)):.3f} | 1.960 |")
out()
out("t_req = Φ⁻¹(1 − α·r*/(m·c(m))), α = 0,025 jednostranne, c(m) = Σ 1/i (BHY, platí pri ľubovoľnej závislosti). "
    "Pri r* = 1 je BHY prísnejšia ako Bonferroni o faktor c(m) v p. t_req nezávisí od N ani n_eff; tie pôsobia "
    "len cez t. Úpravy: v kalibrácii len +0,3 pri šikmosti < −1.")
out()


def prim(g):
    keys = cond_keys[g] if g.startswith("h_") else fixed_keys[g]
    return [r for r in re if r["group"] == g and r["seed"] in keys and r.get("match")]


# ---------------------------------------------------------------- Q1
out("## Q1 — zložky t v trezore (svety po kroku 4; náročné nuly: podmienená vzorka)")
out()
out("Kontrafaktuál: prešlo by t-kritérium, keby rozhodovalo len obchodné t / len mesačné t / len HAC t (ostatné "
    "kritériá trezoru zvlášť). Výsledné t = min(obchodné, mesačné) pri ≥ 24 mesiacoch.")
out()
out("| skupina | n | mesiacov | medián t obchodné / mesačné / HAC / výsledné | viaže mesačné | t_req | t ok: obchodné | "
    "t ok: mesačné | t ok: HAC | **t ok: výsledné** | stratí len min (obch. ok, mes. nie) |")
out("|---|---|---|---|---|---|---|---|---|---|---|")
for g in ("r150", "r130", "m_ES", "m_6E", "m_MGC", "m_BTC", "g_runi", "g_rtrue"):
    rs = [r["vault"] for r in prim(g)]
    n = len(rs)
    if not n:
        continue
    out(f"| {BY_NAME[g].title} | {n} | {med([v['months'] for v in rs], 0)} | "
        f"{med([v['t_trades'] for v in rs])} / {med([v['t_monthly'] for v in rs])} / {med([v['t_hac'] for v in rs])} / "
        f"{med([v['t'] for v in rs])} | {pct(sum(v['binding'] == 'mesačné' for v in rs), n, 0)} | "
        f"{med([v['t_req'] for v in rs])} | {pct(sum(v['flags']['t_trades_ok'] for v in rs), n, 0)} | "
        f"{pct(sum(v['flags']['t_monthly_ok'] for v in rs), n, 0)} | {pct(sum(v['flags']['t_hac_ok'] for v in rs), n, 0)} | "
        f"**{pct(sum(v['flags']['t_ok'] for v in rs), n, 0)}** | "
        f"{pct(sum(v['flags']['t_trades_ok'] and not v['flags']['t_monthly_ok'] for v in rs), n, 1)} |")
out()

# ---------------------------------------------------------------- Q2 N a N_family
out("## Q2 — vplyv N (skrátenie trezoru na prvých n obchodov) a N_family")
out()
out("| skupina | n (pokrytie) | mesiacov (medián) | medián t | prechod t pri t_req | pri plnom trezore |")
out("|---|---|---|---|---|---|")
for g in ("r150", "r130"):
    rs = [r["vault"] for r in prim(g)]
    for k in ("150", "300", "500"):
        sub = [v["trunc"][k] for v in rs if k in v["trunc"]]
        out(f"| {BY_NAME[g].title} | {k} ({len(sub)}/{len(rs)}) | {med([x['months'] for x in sub], 0)} | "
            f"{med([x['t'] for x in sub])} | {pct(sum(x['pass_t'] for x in sub), len(sub), 0)} | |")
    out(f"| {BY_NAME[g].title} | plný ({med([v['trades'] for v in rs], 0)}) | {med([v['months'] for v in rs], 0)} | "
        f"{med([v['t'] for v in rs])} | | {pct(sum(v['flags']['t_ok'] for v in rs), len(rs), 0)} |")
out()
out("N_family (to isté t, iný počet hypotéz m; BHY pri r* = 1 a Bonferroni):")
out()
out("| skupina | " + " | ".join(f"m = {k}: BHY / Bonf." for k in ("1", "10", "64", "167", "500")) + " |")
out("|---|" + "---|" * 5)
for g in ("r150", "r130"):
    rs = [r["vault"] for r in prim(g)]
    cells = []
    for k in ("1", "10", "64", "167", "500"):
        b = sum(v["t"] >= v["t_req_bhy1"][k] + (0.3 if v["skew_bad"] else 0) for v in rs)
        f = sum(v["t"] >= v["t_req_bonf"][k] + (0.3 if v["skew_bad"] else 0) for v in rs)
        cells.append(f"{b / len(rs) * 100:.0f} / {f / len(rs) * 100:.0f} %")
    out(f"| {BY_NAME[g].title} | " + " | ".join(cells) + " |")
out(f"\nPrahy: BHY {json.dumps({k: round(v, 3) for k, v in re[0]['vault']['t_req_bhy1'].items()})}, Bonferroni "
    f"{json.dumps({k: round(v, 3) for k, v in re[0]['vault']['t_req_bonf'].items()})}. Podiel = len kritérium t "
    "(ostatné kritériá trezoru nezmenené, ich podiel je v Q4).")
out()

# ---------------------------------------------------------------- Q3
out("## Q3 — autokorelácia a efektívna veľkosť vzorky (trezor, náročné nuly: podmienená vzorka)")
out()
out("Veľkosť testu: podiel svetov bez výhody v B, pri ktorých by t-kritérium samo prešlo (pred ostatnými krokmi). "
    "n_eff je mierne podhodnotený (~5 % pri i. i. d.).")
out()
out("| skupina | n | ρ₁ medián | n_eff / n medián | t_obch / t_HAC medián | t ok: obchodné | t ok: mesačné | t ok: HAC | t ok: výsledné |")
out("|---|---|---|---|---|---|---|---|---|")
for g in [x.name for x in GROUPS if x.role == "hard"] + ["r150", "r130"]:
    rs = [r["vault"] for r in prim(g)]
    n = len(rs)
    if not n:
        continue
    out(f"| {BY_NAME[g].title} | {n} | {med([v['rho1'] for v in rs], 3)} | "
        f"{med([v['n_eff'] / v['trades'] for v in rs if v['trades']], 3)} | "
        f"{med([v['t_trades'] / v['t_hac'] for v in rs if v['t_hac']], 3)} | "
        f"{pct(sum(v['flags']['t_trades_ok'] for v in rs), n)} | {pct(sum(v['flags']['t_monthly_ok'] for v in rs), n)} | "
        f"{pct(sum(v['flags']['t_hac_ok'] for v in rs), n)} | {pct(sum(v['flags']['t_ok'] for v in rs), n)} |")
out()


# ---------------------------------------------------------------- Q4
def conds(cr, v):
    s = cr["steps"]
    f = []
    k5 = s["k5"]["prod"]
    if (k5.get("median_ratio") or 0) < 0.85:
        f.append("plató medián")
    if (k5.get("min_ratio") or 0) < 0.70:
        f.append("plató minimum")
    w = s["k6"]["K8"]
    f += [lab for k, lab in (("pf_ok", "WF PF OOS"), ("wfe_ok", "WF WFE"), ("positive_ok", "WF kladné okná")) if not w[k]]
    f += [lab for k, lab in (("fee2", "odolnosť 2× náklad"), ("delay", "odolnosť oneskorenie"), ("atr", "odolnosť ATR"))
          if not s["k9"].get(k)]
    fl = v["flags"]
    f += [lab for k, lab in (("n_ok", "trezor obchody"), ("t_ok", "trezor t"), ("pf_ok", "trezor PF"),
                             ("years_ok", "trezor roky")) if not fl[k]]
    return f


out("## Q4 — práve jedna neúspešná podmienka proti viacerým (svety po kroku 4, kroky 5–8)")
out()
out("| skupina | n | 🟡 (žiadna) | práve jedna | viac | práve jedna podľa podmienky | najčastejšie kombinácie |")
out("|---|---|---|---|---|---|---|")
for g in ("r150", "r130", "m_ES", "m_6E", "m_MGC", "m_BTC", "g_runi", "g_rtrue"):
    items = [(by_conf[(g, r["seed"])], r["vault"]) for r in prim(g)]
    n = len(items)
    if not n:
        continue
    F = [conds(c, v) for c, v in items]
    one = collections.Counter(f[0] for f in F if len(f) == 1)
    multi = collections.Counter(" + ".join(f) for f in F if len(f) > 1)
    out(f"| {BY_NAME[g].title} | {n} | {sum(not f for f in F)} | {sum(len(f) == 1 for f in F)} | "
        f"{sum(len(f) > 1 for f in F)} | " + ", ".join(f"{a} {b}" for a, b in one.most_common()) + " | "
        + ", ".join(f"{a}: {b}" for a, b in multi.most_common(4)) + " |")
out()

# ---------------------------------------------------------------- Q5
out("## Q5 — závislosť WF (K8 · diag) a trezoru")
out()
out("Svety po kroku 4. WF hodnotí proces výberu (v každom okne nové parametre), trezor kandidáta kroku 4. "
    "Kritérium: 95 % CI pomeru šancí celý v [0,67; 1,5] = takmer nezávislé; celý mimo = preukázaná závislosť; "
    "inak nepreukázané. Rozdiel P(T|WF) − P(T|¬WF): Newcombe 11.")
out()
out("| skupina | n | WF ∧ T | WF ∧ ¬T | ¬WF ∧ T | ¬WF ∧ ¬T | P(T\\|WF) / P(T\\|¬WF) % | P(WF\\|T) / P(WF\\|¬T) % | "
    "OR (95 % CI) | RR (95 % CI) | φ | Fisher p | rozdiel b. b. | P(WF∧T) / P(WF)·P(T) % | záver |")
out("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
done_k8 = 0
tot_k4 = 0
for g in [x.name for x in GROUPS if x.role in ("ref", "market", "regime", "hard")]:
    keys = cond_keys[g] if g.startswith("h_") else fixed_keys[g]
    rs = [r for r in conf if r.get("group") == g and r["seed"] in keys and r["steps"]["k4"].get("passed")]
    tot_k4 += len(rs)
    done_k8 += sum("k8" in r["steps"] and "K8" in r["steps"].get("k6", {}) for r in rs)
    table(BY_NAME[g].title, [(r["steps"]["k6"]["K8"]["diag"], r["steps"]["k8"]["passed"]) for r in rs])
for g in ("n_r130", "n_h_ncost", "n_h_nmax"):
    rs = [r for r in new if r["group"] == g and "k8" in r.get("steps", {})]
    table(f"nové {g[2:]} (všetky, aj bez kroku 4)", [(r["steps"]["k6"]["K8"]["diag"], r["steps"]["k8"]["passed"]) for r in rs])
    rs4 = [r for r in rs if r["steps"]["k4"]["passed"]]
    table(f"nové {g[2:]} (po kroku 4)", [(r["steps"]["k6"]["K8"]["diag"], r["steps"]["k8"]["passed"]) for r in rs4])
out()
out(f"Overenie výpočtu: trezor aj WF K8 vyplnené pri {done_k8}/{tot_k4} svetoch po kroku 4 v potvrdení.")
out()
for g in ("r150", "r130"):
    rs = [by_conf[(g, s)] for s in fixed_keys[g] if (g, s) in by_conf and by_conf[(g, s)]["steps"]["k4"].get("passed")]
    rat = [st.mean([x for x in r["steps"]["k6"]["K8"]["fold_g"] if x is not None]) / r["truth"]["cand_g"]
           for r in rs if r["truth"].get("cand_g") and any(x is not None for x in r["steps"]["k6"]["K8"]["fold_g"])]
    out(f"- {BY_NAME[g].title}: skutočná výhoda parametrov okien WF / kandidát kroku 4 — medián {med(rat, 3)} "
        f"(decily {', '.join(f'{x:.2f}' for x in st.quantiles(rat, n=10))}).")
out()

# ---------------------------------------------------------------- Q6
out("## Q6 — kontrafaktuál bez kroku 4 (nové svety, bez skorého konca)")
out()


def ok(r, k):
    s = r["steps"]
    return {"k4": s["k4"].get("passed"), "k5": s.get("k5", {}).get("prod", {}).get("passed"),
            "k6": s.get("k6", {}).get("K8", {}).get("diag"), "k9": s.get("k9", {}).get("passed"),
            "k8": s.get("k8", {}).get("passed")}[k]


for g in ("n_r130", "n_h_ncost", "n_h_nmax"):
    rs = [r for r in new if r["group"] == g]
    nowin = [r for r in rs if r["steps"]["k4"].get("reason") == "bez víťaza"]
    f4 = [r for r in rs if not r["steps"]["k4"].get("passed") and r not in nowin]
    null = g != "n_r130"
    lab = "falošné (pravda v B ≤ 0)" if null else "🟡"

    def hit(r):
        return all(ok(r, k) for k in ("k5", "k6", "k9", "k8")) and (not null or r["truth"]["cand_net_B"] <= 0)
    out(f"**{g[2:]}** (n = {len(rs)}, bez víťaza {len(nowin)})")
    out()
    out(f"- krok 4 prejde: {pct(sum(bool(ok(r, 'k4')) for r in rs), len(rs))}")
    out(f"- so všetkými krokmi ({lab}): {pct(sum(bool(ok(r, 'k4')) and hit(r) for r in rs), len(rs))}")
    out(f"- **bez kroku 4** ({lab}, ten istý kandidát v krokoch 5, 9, 8): {pct(sum(hit(r) for r in rs), len(rs))}")
    out(f"- medzi svetmi, ktoré krokom 4 neprešli (n = {len(f4)}, orientačné): WF {pct(sum(bool(ok(r, 'k6')) for r in f4), len(f4))}, "
        f"trezor {pct(sum(bool(ok(r, 'k8')) for r in f4), len(f4))}, WF ∧ trezor "
        f"{pct(sum(bool(ok(r, 'k6')) and bool(ok(r, 'k8')) for r in f4), len(f4))}, všetky 5–8 ({lab}) {pct(sum(hit(r) for r in f4), len(f4))}")
    out()

# ---------------------------------------------------------------- populačná výhoda
out("## Populačná výhoda kandidáta v trezore (klasifikácia podľa 08 § 1)")
out()
out("| skupina | n | PF_pop medián | ≤ 1,00 | (1,00; 1,10) | ≥ 1,10 | ≥ 1,15 | ≥ 1,20 | P(trezor) pri PF_pop ≥ 1,10 | P(trezor) pri (1,00; 1,10) |")
out("|---|---|---|---|---|---|---|---|---|---|")
for g in ("r150", "r130", "m_ES", "m_6E", "m_MGC", "m_BTC", "g_runi", "g_rtrue"):
    its = [(by_conf[(g, r["seed"])], r["vault"]) for r in prim(g) if r["vault"]["pf_true_B"] is not None]
    n = len(its)
    if not n:
        continue
    pf = [v["pf_true_B"] for _, v in its]
    hi = [(c, v) for c, v in its if v["pf_true_B"] >= 1.10]
    wk = [(c, v) for c, v in its if 1.00 < v["pf_true_B"] < 1.10]
    out(f"| {BY_NAME[g].title} | {n} | {st.median(pf):.3f} | {sum(x <= 1 for x in pf)} | {len(wk)} | {len(hi)} | "
        f"{sum(x >= 1.15 for x in pf)} | {sum(x >= 1.20 for x in pf)} | "
        f"{pct(sum(v['flags']['t_ok'] and c['steps']['k8']['passed'] for c, v in hi), len(hi), 0)} | "
        f"{pct(sum(c['steps']['k8']['passed'] for c, _ in wk), len(wk), 0)} |")
out()
print("\n".join(P))
