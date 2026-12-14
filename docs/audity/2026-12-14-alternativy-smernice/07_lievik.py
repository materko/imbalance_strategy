"""Diagnostika 07: lievik krokov, dôvody zamietnutia, kontrafaktuálne stropy z runs.jsonl confirm_alt.
Spustenie z koreňa repozitára: PYTHONPATH=. .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/07_lievik.py"""

import json
import statistics as st
import collections
import sys
from tester.calibration.confirm_alt import GROUPS, BY_NAME, sample
from tester.calibration.report_confirm import clopper_pearson as cp

rows = [
    json.loads(l)
    for l in open(
        sys.argv[1]
        if len(sys.argv) > 1
        else "tester/calibration_work/confirm_alt/runs.jsonl"
    )
]
by = {g.name: sample(rows, g) for g in GROUPS}
V = "K8"


def pct(k, n):
    if not n:
        return "—"
    lo, hi = cp(k, n)
    return f"{k / n * 100:.1f} ({lo * 100:.1f}–{hi * 100:.1f})"


def fails(r):
    """všetky neúspešné podmienky po krokoch (None = krok sa nepočítal)."""
    s = r["steps"]
    out = {}
    k4 = s["k4"]
    if k4.get("reason") == "bez víťaza":
        out["k4"] = ["bez víťaza"]
    else:
        f = []
        if (k4.get("pf") or 0) < 1.25:
            f.append("PF L < 1,25")
        if not k4["passed"] and not f:
            f.append("roky L (PF>1 v ≥ 2/3 alebo ≥ 50 obch./rok)")
        out["k4"] = f
    if r.get("early_exit") or "k5" not in s:
        return out, False
    k5 = s["k5"]["prod"]
    f = []
    if not k5.get("passed"):
        if (k5.get("median_ratio") or 0) < 0.85:
            f.append("medián susedov < 0,85")
        if (k5.get("min_ratio") or 0) < 0.70:
            f.append("minimum suseda < 0,70")
        if not f:
            f.append("plató iné")
    out["k5"] = f
    w = s["k6"][V]
    f = []
    if not w["pf_ok"]:
        f.append("PF OOS < 1,15")
    if not w["wfe_ok"]:
        f.append("WFE < 0,5")
    if not w["positive_ok"]:
        f.append("kladné okná < 75 %")
    out["k6"] = f
    k9 = s["k9"]
    f = [x for x, lab in (("fee2", ""), ("delay", ""), ("atr", "")) if not k9.get(x)]
    out["k9"] = [
        {
            "fee2": "2× náklad PF < 1,05",
            "delay": "oneskorenie PF",
            "atr": "tercil ATR PF < 0,90",
        }[x]
        for x in f
    ]
    v = s["k8"]
    f = []
    if v["trades"] < 150:
        f.append("trezor < 150 obch.")
    if v["t"] < v["t_req"]:
        f.append("t < t_req")
    if v["pf"] < 1.10:
        f.append("PF trezor < 1,10")
    if not v["passed"] and not f:
        f.append("roky v pluse < 60 % / iné")
    out["k8"] = f
    return out, True


STEPS = [
    ("k4", "4 ladenie"),
    ("k5", "5 plató"),
    ("k6", "6 WF (K8, diag)"),
    ("k9", "9 odolnosť"),
    ("k8", "8 trezor"),
]


def ok(fs, k):
    return k in fs and not fs[k]


def funnel(rs, title):
    n = len(rs)
    F = [fails(r) for r in rs]
    print(f"\n#### {title} (n = {n})\n")
    print(
        "| krok | vstup | prešlo | zamietnuté | podmienene % (95 % CI) | kumulatívne % (95 % CI) | strata sily (b. b.) |"
    )
    print("|---|---|---|---|---|---|---|")
    alive = list(range(n))
    prevcum = 100.0
    subs = {k: collections.Counter() for k, _ in STEPS}
    multi = {k: collections.Counter() for k, _ in STEPS}
    for k, lab in STEPS:
        inn = len(alive)
        nxt = [i for i in alive if ok(F[i][0], k)]
        for i in alive:
            if i not in nxt:
                fl = F[i][0].get(k) or ["nepočítané"]
                for x in fl:
                    subs[k][x] += 1
                multi[k][" + ".join(fl)] += 1
        cum = len(nxt) / n * 100
        print(
            f"| {lab} | {inn} | {len(nxt)} | {inn - len(nxt)} | {pct(len(nxt), inn)} | {pct(len(nxt), n)} | {prevcum - cum:.1f} |"
        )
        prevcum = cum
        alive = nxt
    print(f"| **🟡** | | **{len(alive)}** | | | **{pct(len(alive), n)}** | |")
    print(
        "\nDôvody zamietnutia v kroku (každá neúspešná podmienka zvlášť; kombinácie = súčasné zlyhanie):\n"
    )
    print("| krok | podmienka (počet zlyhaní) | kombinácie |")
    print("|---|---|---|")
    for k, lab in STEPS:
        if subs[k]:
            print(
                f"| {lab} | "
                + ", ".join(f"{a} {b}" for a, b in subs[k].most_common())
                + " | "
                + ", ".join(f"{a}: {b}" for a, b in multi[k].most_common())
                + " |"
            )
    return F


def ceilings(rs, title):
    n = len(rs)
    F = [fails(r)[0] for r in rs]
    full = [i for i in range(n) if "k8" in F[i]]
    print(
        f"\n#### Kontrafaktuálne stropy — {title} (n = {n}; kroky 5–8 sú spočítané pre všetky svety, ktoré prešli krokom 4: {len(full)})\n"
    )
    print("| podmienky v platnosti | 🟡 % (95 % CI) |")
    print("|---|---|")
    combos = [
        ("všetky (produkčné poradie)", ["k4", "k5", "k6", "k9", "k8"]),
        ("bez trezoru", ["k4", "k5", "k6", "k9"]),
        ("bez WF", ["k4", "k5", "k9", "k8"]),
        ("bez WF a trezoru", ["k4", "k5", "k9"]),
        ("bez plató", ["k4", "k6", "k9", "k8"]),
        ("bez odolnosti", ["k4", "k5", "k6", "k8"]),
        ("len krok 4 a trezor", ["k4", "k8"]),
        ("len krok 4 a WF", ["k4", "k6"]),
        ("len krok 4", ["k4"]),
    ]
    for lab, ks in combos:
        k = sum(1 for i in range(n) if all(ok(F[i], x) for x in ks))
        print(f"| {lab} | {pct(k, n)} |")
    # vault diagnostics among all k4 passers
    t = [rs[i]["steps"]["k8"]["t"] for i in full]
    treq = rs[full[0]]["steps"]["k8"]["t_req"] if full else None
    q = st.quantiles(t, n=10) if len(t) > 9 else []
    print(
        f"\nTrezor medzi všetkými svetmi po kroku 4 (n = {len(full)}): t medián {st.median(t):.2f}, decily {', '.join(f'{x:.2f}' for x in q)}; t_req {treq:.2f}; "
        f"t ≥ t_req {pct(sum(x >= treq for x in t), len(full))} %; PF trezor ≥ 1,10 {pct(sum(rs[i]['steps']['k8']['pf'] >= 1.10 for i in full), len(full))} %; obchody trezor medián {st.median(rs[i]['steps']['k8']['trades'] for i in full):.0f}, n_eff medián {st.median(rs[i]['steps']['k8'].get('n_eff') or 0 for i in full):.0f}."
    )
    tb = [rs[i]["truth"]["cand_net_B"] for i in full]
    ob = [rs[i]["truth"]["opt_net_B"] for i in full]
    print(
        f"Skutočná čistá stredná hodnota kandidáta v B: medián {st.median(tb):+.3f} R (optimum {st.median(ob):+.3f} R), pomer kandidát/optimum medián {st.median([a / b for a, b in zip(tb, ob) if b > 0]):.2f}."
    )


for name in ("r150", "r130"):
    g = BY_NAME[name]
    funnel(by[name]["fixed"], g.title)
    ceilings(by[name]["fixed"], g.title)
print("\n### Nulové scenáre\n")
for g in GROUPS:
    if g.role in ("uncond", "hard"):
        funnel(by[g.name]["fixed"], g.title + " — pevná vzorka")
        if g.role == "hard":
            funnel(by[g.name]["cond"], g.title + " — podmienene (prvých 80 po kroku 4)")

print(
    "\n### Ochranný prínos krokov na nulách (podmienená vzorka, falošné schválenie pri vypnutí kroku)\n"
)
combos = [
    ("všetky", ["k4", "k5", "k6", "k9", "k8"]),
    ("bez trezoru", ["k4", "k5", "k6", "k9"]),
    ("bez WF", ["k4", "k5", "k9", "k8"]),
    ("bez plató", ["k4", "k6", "k9", "k8"]),
    ("bez odolnosti", ["k4", "k5", "k6", "k8"]),
    ("bez WF a trezoru", ["k4", "k5", "k9"]),
]
print("| nula (n po kroku 4) | " + " | ".join(c for c, _ in combos) + " |")
print("|---|" + "---|" * len(combos))
for g in GROUPS:
    if g.role != "hard":
        continue
    rs = by[g.name]["cond"]
    F = [fails(r)[0] for r in rs]
    cells = []
    for _, ks in combos:
        k = sum(
            1
            for i, r in enumerate(rs)
            if all(ok(F[i], x) for x in ks) and r["truth"]["cand_net_B"] <= 0
        )
        cells.append(pct(k, len(rs)))
    print(f"| {g.title} ({len(rs)}) | " + " | ".join(cells) + " |")
