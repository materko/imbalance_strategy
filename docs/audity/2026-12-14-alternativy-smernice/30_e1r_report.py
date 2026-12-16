"""Tabuľky E1R (metodika 29_METODIKA_E1R.md) z `calibration_work/e1r/runs.jsonl` → 30_E1R_report.md
a 30_E1R_cells.json.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/30_e1r_report.py
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tester.calibration import e1r  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)

WORK = Path(CALIBRATION_WORK) / "e1r"
OUT = HERE / "30_E1R_report.md"
CELLS = HERE / "30_E1R_cells.json"
TARGET = e1r.ALPHA                   # primárne: produkčná jednostranná hladina 0,025
TARGET2 = 0.05                       # sekundárne
VAL_MAX = 1.15                       # kopula: FWER priamo ≤ 1,15 × gauss bodovo a dolná CP priamo ≤ horná CP gauss


def fmt(x: float | None, d: int = 2) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.{d}f}".replace(".", ",")


def fdr_ci(s: float, s2: float, n: int) -> tuple[float, float, float]:
    m = s / n
    v = max(s2 / n - m * m, 0.0)
    h = 1.959964 * math.sqrt(v / n)
    return m, max(0.0, m - h), m + h


def mark(k: int, n: int, target: float = TARGET) -> tuple[str, float, float]:
    lo, hi = rep.cp(k, n)
    return ("✓" if hi <= target else "✗" if lo > target else "?"), lo, hi


def paired_ci(c: dict[str, int], n: int) -> tuple[float, float, float]:
    """P(a) − P(b) z počtov nesúhlasných a súhlasných párov (Newcombe, metóda 10)."""
    n10, n01, n11 = c["n10"], c["n01"], c["n11"]
    a = np.array([True] * (n10 + n11) + [False] * (n - n10 - n11))
    b = np.array([False] * n10 + [True] * n11 + [True] * n01 + [False] * (n - n10 - n11 - n01))
    return rep.paired(a, b)


def indep_ci(k1: int, n1: int, k2: int, n2: int) -> tuple[float, float, float]:
    """P1 − P2 z nezávislých výberov (Newcombe, hybridný Wilsonov interval, metóda 10 pre nezávislé)."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = rep.wilson(p1, n1)
    l2, u2 = rep.wilson(p2, n2)
    d = p1 - p2
    return d, d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def seq_tag(r: dict[str, Any]) -> str:
    s = [f"{k}={r[k]}" for k in ("rho_tf", "q", "order") if k in r]
    return ",".join(s) or "primárne"


def main() -> None:
    rep.WORK = WORK
    rows, meta = rep.load()
    plan = e1r.plan()
    keys = {j["key"] for j in plan}
    extra = [r for r in rows if r.get("key") not in keys]
    rows = [r for r in rows if r.get("key") in keys]
    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    missing = len(plan) - len(rows)
    inputs_ok = len({json.dumps(r.get("inputs"), sort_keys=True) for r in rows}) <= 1
    run_ok = bool(meta.get("isolation_ok")) and not meta.get("interrupted_last") and missing + len(errs) == 0 \
        and bool(meta.get("rows_code_ok")) and inputs_ok and not extra

    def acc() -> dict[str, Any]:
        return {"n": 0, "proc": defaultdict(lambda: defaultdict(float)), "pairs": defaultdict(lambda: defaultdict(int)),
                "cp": defaultdict(lambda: defaultdict(lambda: defaultdict(float)))}

    A: dict[tuple, dict[str, Any]] = defaultdict(acc)
    S: dict[tuple, dict[str, Any]] = defaultdict(acc)
    G: dict[float, dict[str, Any]] = defaultdict(
        lambda: {"n": 0, "g": defaultdict(int), "m": defaultdict(lambda: defaultdict(int))})
    V: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    vn: dict[str, int] = defaultdict(int)
    info: dict[tuple, Any] = {}
    for r in ok:
        kd = r["kind"]
        if kd == "e1rval":
            for src in ("direct", "gauss", "tcop"):
                for k2, v in r[src].items():
                    V[r["market"]][src][k2] += v
            vn[r["market"]] += r["size"]
            continue
        if kd == "e1rglob":
            g = G[r["pi1"]]
            g["n"] += r["size"]
            for s, v in r["global_fw"].items():
                g["g"][s] += v
            for mk, d in r["markets"].items():
                for s, v in d.items():
                    g["m"][mk][s] += v
            continue
        key = (r["market"], r["pi1"], r["dep"], r["marg"]) if kd == "e1rbatch" else \
            (r["market"], r["pi1"], r["marg"], r["growth"], seq_tag(r))
        c = (A if kd == "e1rbatch" else S)[key]
        c["n"] += r["size"]
        info[key] = (r["k"], r["k_eff"])
        for s, m in r["proc"].items():
            for x, v in m.items():
                c["proc"][s][x] += v
        for pk, d in r["pairs"].items():
            for x, v in d.items():
                c["pairs"][pk][x] += v
        for cpk, pr in (r.get("checkpoints") or {}).items():
            for s, m in pr.items():
                for x, v in m.items():
                    c["cp"][cpk][s][x] += v
    L: list[str] = []
    w = L.append
    w("# 30 — E1R: FWER a FDR rodiny hypotéz trezoru (výstup skriptu 30_e1r_report.py)")
    w("")
    w("*Generované z `calibration_work/e1r/runs.jsonl`; metodika [29_METODIKA_E1R.md](29_METODIKA_E1R.md). FWER = "
      "P(aspoň jedno falošné schválenie v trezore jedného trhu), CP 95 %; FDR = E[V / max(R, 1)] s normálnym 95 % "
      "intervalom; sila = priemerný podiel schválených výhodných; párové rozdiely FWER Newcombe 95 %. Primárna hladina "
      "2,5 % (produkčná α), sekundárna 5 %. Pri π₁ = 0 je FWER = FDR.*")
    w("")
    w("## 1. Beh")
    w("")
    w(f"- plán {len(plan)} úloh; unikátnych {len(rows)}, trvalých chýb {len(errs)}, chýbajúcich {missing}, mimo plánu "
      f"{len(extra)}; izolácia {meta.get('isolation_ok')}, jeden odtlačok {meta.get('rows_code_ok')}, jedny vstupy "
      f"{inputs_ok}, čas {meta.get('seconds', 0) / 3600:.2f} h → "
      f"{'**úplný a izolovaný**' if run_ok else '**NEÚPLNÝ alebo NEIZOLOVANÝ → nič sa nerozhoduje**'}")
    w("")
    out: dict[str, Any] = {"run_ok": run_ok, "val": {}, "batch": {}, "seq": {}, "glob": {}, "verdict": {}}

    # ---- overenie kopuly
    w("## 2. Overenie tvaru kopuly (vopred, rozhoduje o výklade)")
    w("")
    w("Priamo = mesačné PnL kľúčov ako viacrozmerné t₄ s koreláciou `real` (35 mesiacov), mesačné t každého kľúča; "
      "kopula = gaussovská a t₄ na tých istých koreláciách s marginálom z priamej simulácie. Primeraná, ak pri "
      "Bonferronim (k) aj BHY pri k_eff je FWER priamo ≤ 1,15 × gauss bodovo a dolná CP priamo ≤ horná CP gauss "
      "(nebezpečný smer je len podhodnotenie kopulou).")
    w("")
    w("| trh | n | Bonferroni: priamo / gauss / t | BHY k_eff: priamo / gauss / t | produkcia: priamo / gauss | "
      "≥ 2 nad 2,58: priamo / gauss | primeraná |")
    w("|---|---|---|---|---|---|---|")
    val_ok = bool(V)
    for mk in e1r.MARKETS:
        v, n = V.get(mk), vn.get(mk, 0)
        if not v or not n:
            val_ok = False
            continue
        good = True
        for x in ("fw_bonf", "fw_keff"):
            a, b = v["direct"][x], v["gauss"][x]
            la, ha = rep.cp(a, n)
            lb, hb = rep.cp(b, n)
            good &= (a <= VAL_MAX * b if b > 0 else a == 0) and not la > hb    # jednostranne: kopula nepodhodnocuje
        val_ok &= good
        out["val"][mk] = {"n": n, **{s: dict(v[s]) for s in ("direct", "gauss", "tcop")}, "ok": good}
        w(f"| {mk} | {n} | {fmt(v['direct']['fw_bonf'] / n)} / {fmt(v['gauss']['fw_bonf'] / n)} / "
          f"{fmt(v['tcop']['fw_bonf'] / n)} | {fmt(v['direct']['fw_keff'] / n)} / {fmt(v['gauss']['fw_keff'] / n)} / "
          f"{fmt(v['tcop']['fw_keff'] / n)} | {fmt(v['direct']['fw_prod'] / n)} / {fmt(v['gauss']['fw_prod'] / n)} | "
          f"{fmt(v['direct']['ge2_2.58'] / n)} / {fmt(v['gauss']['ge2_2.58'] / n)} | {'áno' if good else '**nie**'} |")
    w("")
    w(f"**Kopula {'je primeraná na všetkých trhoch' if val_ok else 'NIE JE primeraná — FWER a FDR nižšie sú len citlivosť, nie dôkaz kontroly'}.**")
    w("")

    # ---- jednorazovo
    w("## 3. Jednorazové testovanie celej rodiny (π₁ = 0, FWER)")
    w("")
    w("| trh | závislosť | marginál | k / k_eff | " + " | ".join(e1r.PROCS_BATCH) + " |")
    w("|---|---|---|---|" + "---|" * len(e1r.PROCS_BATCH))
    for mk in e1r.MARKETS:
        for dep in e1r.DEPS:
            for mg in e1r.MARGS:
                key = (mk, 0.0, dep, mg)
                c = A.get(key)
                if not c:
                    continue
                cells = []
                for s in e1r.PROCS_BATCH:
                    k = int(c["proc"][s]["fw"])
                    m_, lo, hi = mark(k, c["n"])
                    out["batch"].setdefault(s, []).append({"market": mk, "dep": dep, "marg": mg, "k": k, "n": c["n"],
                                                           "lo": lo, "hi": hi, "mark": m_})
                    cells.append(f"{fmt(k / c['n'])} ({fmt(hi)}){m_}")
                w(f"| {mk} | {dep} | {mg} | {info[key][0]} / {info[key][1]} | " + " | ".join(cells) + " |")
    w("")
    w("*Hodnota (horná CP 95 %); ✓ horná ≤ 2,5 %, ✗ dolná > 2,5 %, ? nerozhodnuté. `dup` je stresová citlivosť; "
      "`*_keff` pri m < k len diagnostika.*")
    w("")
    w("### Platnosť k_eff: párové rozdiely FWER v tých istých rodinách (π₁ = 0)")
    w("")
    w("| trh | závislosť | marginál | keff_only − by_k | prod − by_k | keff_only − bonf_k |")
    w("|---|---|---|---|---|---|")
    for mk in e1r.MARKETS:
        for dep in e1r.DEPS:
            for mg in ("exact", "b15", "mk10"):
                c = A.get((mk, 0.0, dep, mg))
                if not c:
                    continue
                cells = []
                for a, b in e1r.PAIRS_BATCH:
                    d, lo, hi = paired_ci(c["pairs"][f"{a}|{b}"], c["n"])
                    out.setdefault("pairs_batch", []).append({"market": mk, "dep": dep, "marg": mg, "pair": f"{a}|{b}",
                                                              "d": d, "lo": lo, "hi": hi})
                    cells.append(f"{fmt(d)} ({fmt(lo)} až {fmt(hi)})")
                w(f"| {mk} | {dep} | {mg} | " + " | ".join(cells) + " |")
    w("")
    w("### Duplicity: FWER `dup` − `real` (π₁ = 0, nezávislé úlohy, Newcombov hybridný interval)")
    w("")
    w("| trh | marginál | prod | keff_only | by_k |")
    w("|---|---|---|---|---|")
    for mk in e1r.MARKETS:
        for mg in ("exact", "b15", "mk10"):
            cd, cr = A.get((mk, 0.0, "dup", mg)), A.get((mk, 0.0, "real", mg))
            if not cd or not cr:
                continue
            cells = []
            for s in ("prod", "keff_only", "by_k"):
                d, lo, hi = indep_ci(int(cd["proc"][s]["fw"]), cd["n"], int(cr["proc"][s]["fw"]), cr["n"])
                out.setdefault("dup_vs_real", []).append({"market": mk, "marg": mg, "proc": s, "d": d, "lo": lo,
                                                          "hi": hi})
                cells.append(f"{fmt(d)} ({fmt(lo)} až {fmt(hi)})")
            w(f"| {mk} | {mg} | " + " | ".join(cells) + " |")
    w("")

    # ---- postupne
    w("## 4. Postupné otváranie v čase (π₁ = 0, FWER)")
    w("")
    w("| trh | marginál | rast | variant | hypotéz | " + " | ".join(e1r.PROCS_SEQ) + " | "
      + " | ".join(f"{a} − {b}" for a, b in e1r.PAIRS_SEQ) + " |")
    w("|---|---|---|---|---|" + "---|" * (len(e1r.PROCS_SEQ) + len(e1r.PAIRS_SEQ)))
    for key in sorted(k for k in S if k[1] == 0.0):
        c = S[key]
        mk, _, mg, gr, tag = key
        cells = []
        for s in e1r.PROCS_SEQ:
            k = int(c["proc"][s]["fw"])
            m_, lo, hi = mark(k, c["n"])
            out["seq"].setdefault(s, []).append({"market": mk, "marg": mg, "growth": gr, "tag": tag, "k": k,
                                                 "n": c["n"], "lo": lo, "hi": hi, "mark": m_})
            cells.append(f"{fmt(k / c['n'])} ({fmt(hi)}){m_}")
        for a, b in e1r.PAIRS_SEQ:
            d, lo, hi = paired_ci(c["pairs"][f"{a}|{b}"], c["n"])
            out.setdefault("pairs_seq", []).append({"market": mk, "marg": mg, "growth": gr, "tag": tag,
                                                    "pair": f"{a}|{b}", "d": d, "lo": lo, "hi": hi})
            cells.append(f"{fmt(d)} ({fmt(lo)} až {fmt(hi)})")
        w(f"| {mk} | {mg} | {gr} | {tag} | {info[key][0]} | " + " | ".join(cells) + " |")
    w("")
    w("### FWER v čase (po prvých 100 / 300 / 1 000 hypotézach a na konci; marginál exact, rast 1 000, primárne)")
    w("")
    w("| trh | " + " | ".join(e1r.PROCS_SEQ) + " |")
    w("|---|" + "---|" * len(e1r.PROCS_SEQ))
    for mk in e1r.MARKETS:
        c = S.get((mk, 0.0, "exact", "1000", "primárne"))
        if not c:
            continue
        cpk = sorted(c["cp"], key=int)
        w(f"| {mk} | " + " | ".join(" / ".join(fmt(c["cp"][x][s]["fw"] / c["n"]) for x in cpk)
                                   for s in e1r.PROCS_SEQ) + " |")
    w("")

    # ---- globálne
    w("## 5. Globálne FWER cez 5 trhov (marginál exact, závislosť real, spoločná kopula)")
    w("")
    w("| π₁ | n | prod: globálne | keff_only: globálne | by_k: globálne | prod po trhoch |")
    w("|---|---|---|---|---|---|")
    for pi1, g in sorted(G.items()):
        n = g["n"]
        out["glob"][str(pi1)] = {"n": n, "global": dict(g["g"]), "markets": {k: dict(v) for k, v in g["m"].items()}}
        w(f"| {pi1:.2f} | {n} | {fmt(g['g']['prod'] / n)} | {fmt(g['g']['keff_only'] / n)} | {fmt(g['g']['by_k'] / n)} | "
          + ", ".join(f"{m} {fmt(v['prod'] / n)}" for m, v in g["m"].items()) + " |")
    w("")

    # ---- FDR a sila
    w("## 6. FDR a sila pri π₁ > 0 (závislosť real)")
    w("")
    fdr: list[dict[str, Any]] = []
    for mode, store, procs, flt, mpos in (
            ("batch", A, e1r.PROCS_BATCH, lambda k: k[2] == "real", 3),
            ("seq", S, e1r.PROCS_SEQ, lambda k: k[4] == "primárne", 2)):   # § 8: postupne oba rasty
        w(f"### {'jednorazovo' if mode == 'batch' else 'postupne (primárne, rast now aj 1000)'}")
        w("")
        w("| trh | π₁ | marginál | " + " | ".join(f"{s}: FDR (horná) / sila" for s in procs) + " |")
        w("|---|---|---|" + "---|" * len(procs))
        for key in sorted(k for k in store if k[1] > 0 and flt(k)):
            c = store[key]
            cells = []
            for s in procs:
                pm = c["proc"][s]
                m, lo, hi = fdr_ci(pm["fdp"], pm["fdp2"], c["n"])
                fdr.append({"mode": mode, "key": list(key), "marg": key[mpos], "proc": s, "fdr": m, "hi": hi,
                            "power": pm["pw"] / c["n"]})
                cells.append(f"{fmt(m)} ({fmt(hi)}) / {fmt(pm['pw'] / c['n'], 1)}")
            lab = key[mpos] if mode == "batch" else f"{key[mpos]}, rast {key[3]}"
            w(f"| {key[0]} | {key[1]:.2f} | {lab} | " + " | ".join(cells) + " |")
        w("")
    out["fdr"] = fdr

    # ---- rozhodnutie
    w("## 7. Rozhodovacie pravidlá (vopred) — po skupinách marginálov")
    w("")
    w("Drží FWER = horná CP ≤ 2,5 % pri π₁ = 0 vo všetkých trhoch a štruktúrach závislosti (bez stresovej `dup`; "
      "postupne len primárne riadky oboch rastov, citlivosti zvlášť) "
      "danej skupiny marginálov; drží FDR = horná hranica FDR ≤ 2,5 % pri každom π₁ > 0. Primárna skupina je `exact`; "
      "skupiny E1 ukazujú, čo s rodinou urobí liberálne alebo konzervatívne t.")
    w("")
    w("| postup | režim | skupina | FWER ✓ / ✗ / ? | FWER ≤ 5 % všade | drží FWER | drží FDR |")
    w("|---|---|---|---|---|---|---|")
    for mode, procs in (("batch", e1r.PROCS_BATCH), ("seq", e1r.PROCS_SEQ)):
        for s in procs:
            for gname, margs in e1r.MARG_GROUPS.items():
                fw = [x for x in out[mode].get(s, []) if x["marg"] in margs and x.get("dep") != "dup"
                      and x.get("tag", "primárne") == "primárne"]   # postupne: verdikt len z primárnych riadkov
                fd = [x for x in fdr if x["proc"] == s and x["mode"] == mode and x["marg"] in margs]
                if not fw:
                    continue
                marks = [x["mark"] for x in fw]
                hold = run_ok and val_ok and all(m == "✓" for m in marks)
                hold5 = all(x["hi"] <= TARGET2 for x in fw)
                hold_fd = run_ok and val_ok and bool(fd) and all(x["hi"] <= TARGET for x in fd)
                out["verdict"][f"{mode}|{s}|{gname}"] = {"marks": [marks.count("✓"), marks.count("✗"), marks.count("?")],
                                                         "fwer": hold, "fwer5": hold5, "fdr": hold_fd}
                w(f"| {s} | {mode} | {gname} | {marks.count('✓')} / {marks.count('✗')} / {marks.count('?')} | "
                  f"{'áno' if hold5 else 'nie'} | {'**áno**' if hold else 'nie'} | {'**áno**' if hold_fd else 'nie'} |")
    w("")
    w("### k_eff je platné (pravidlo § 8): `keff_only` drží FWER vo všetkých trhoch danej štruktúry")
    w("")
    w("| skupina | " + " | ".join(d for d in e1r.DEPS if d != "dup") + " |")
    w("|---|" + "---|" * (len(e1r.DEPS) - 1))
    for gname, margs in e1r.MARG_GROUPS.items():
        cells = []
        for dep in (d for d in e1r.DEPS if d != "dup"):
            fw = [x for x in out["batch"].get("keff_only", []) if x["marg"] in margs and x["dep"] == dep]
            ok_ = run_ok and val_ok and bool(fw) and all(x["mark"] == "✓" for x in fw)
            out["verdict"][f"keff_valid|{gname}|{dep}"] = ok_
            cells.append("—" if not fw else "**áno**" if ok_ else "nie")
        w(f"| {gname} | " + " | ".join(cells) + " |")
    w("")
    if not val_ok:
        w("**Kopula nie je primeraná — „drží“ sa nevyhlasuje; tabuľky sú citlivosť.**")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    CELLS.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
