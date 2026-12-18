"""Doplnok E5 (pokyn 18. 12. 2026): F1_30 osobitne pri N 1 000 a 3 000 z existujúcich riadkov, bez novej simulácie.

    CALIBRATION_WORK=… .venv/bin/python 50_e5_doplnok.py     # → 50_E5_DOPLNOK_report.md, 50_e5_doplnok.json

Prahy, filter a definície sú zo zafixovaného 44_E5_VYBER.json a 43_e5_report.py bez zmeny; verdikt 46 sa nemení.
Intervaly sú individuálne 95 % (Clopper–Pearson; rozdiel vnorených podielov presným CP počtu nesúhlasných párov).
Pri limite strata sily ≤ 5 b. b. sa rozlišuje:
* **preukázané zlyhanie** — dolná hranica > 5 b. b.;
* **preukázané splnenie** — horná hranica ≤ 5 b. b.;
* **nedostatočná presnosť** — interval obsahuje 5 b. b. (dáta nevedia rozhodnúť).
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

_spec = importlib.util.spec_from_file_location("e5rep", HERE / "43_e5_report.py")
e5r = importlib.util.module_from_spec(_spec)
sys.modules["e5rep"] = e5r              # fork pool pickluje funkcie modulu podľa mena
_spec.loader.exec_module(e5r)
rep = e5r.rep

V = "F1_30"
LIMIT = 0.05
NS = (1000, 3000)


def kn(xs: Any) -> list[int]:
    return list(e5r.frac(xs))


def ci(k: int, n: int) -> dict[str, Any]:
    lo, hi = rep.cp(k, n) if n else (math.nan, math.nan)
    return {"k": k, "n": n, "p": k / n if n else None, "lo": lo, "hi": hi}


def verdict(lo: float, hi: float, lim: float = LIMIT) -> str:
    if lo > lim:
        return "preukázané zlyhanie"
    if hi <= lim:
        return "preukázané splnenie"
    return "nedostatočná presnosť"


def nest(ds: list[dict[str, Any]], base: str, al: dict[int, bool]) -> dict[str, Any]:
    a = np.array([bool(d[base]) for d in ds], dtype=bool)
    b = np.array([bool(d[base]) and not al[id(d)] for d in ds], dtype=bool)
    dd, lo, hi = rep.nested(a, b, 0.05)
    return {"n": len(ds), "bez": int(a.sum()), "s": int(b.sum()), "odobrate": int((a & ~b).sum()), "d": dd, "lo": lo,
            "hi": hi}


def auc(pos: list[float], neg: list[float]) -> float | None:
    """P(štatistika zanikajúcej výhody > štatistika stabilnej) — oddeliteľnosť filtra (0,5 = žiadna)."""
    if not pos or not neg:
        return None
    a, b = np.array(pos), np.array(neg)
    gt = (a[:, None] > b[None, :]).mean()
    eq = (a[:, None] == b[None, :]).mean()
    return float(gt + eq / 2)


def thr_rank_ci(n_cal: int, q: float = 0.95) -> tuple[int, int]:
    """Poradia (1-based) order štatistík, medzi ktorými leží skutočný q-kvantil s pravdepodobnosťou ≥ 95 %
    (binomický interval) — prah z n_cal svetov má skutočnú hladinu poplachu v rozsahu 1 − rank / n_cal."""
    from scipy import stats

    lo = int(stats.binom.ppf(0.025, n_cal, q))
    hi = int(stats.binom.ppf(0.975, n_cal, q)) + 1
    return lo, min(hi, n_cal)


def per_set(ds: list[dict[str, Any]], thr: dict[str, Any]) -> dict[str, Any]:
    al = {id(d): e5r.alarm(d, V, thr) for d in ds}
    cand = [d for d in ds if "S" in d]
    out: dict[str, Any] = {}
    for n in NS:
        c = [d for d in cand if d["n"] == n]
        stab = [d for d in c if d["group"] == "stabilna"]
        late_dead = [d for d in c if d["group"] == "neskora" and e5r.dead(d)]
        late_live = [d for d in c if d["group"] == "neskora" and not e5r.dead(d)]
        dip = [d for d in c if d["group"] == "docasna"]
        all_n = [d for d in ds if d["n"] == n]
        x: dict[str, Any] = {
            "worlds": {"vsetky": len(all_n), "s_kandidatom": len(c)},
            "prah": thr[str(n)][V],
            "obchody_B_med": float(np.median([d["nb"] for d in c])) if c else None,
            "obchody_posl30_med": float(np.median([d["nb"] - int(d["nb"] * 0.7) for d in c])) if c else None,
            "fa_stabilna": {f"{pf:.2f}": ci(*kn(al[id(d)] for d in stab if d["pf"] == pf)) for pf in (1.30, 1.50, 1.75)},
            "fa_kalibracna": ci(*kn(al[id(d)] for d in stab if d["pf"] == 1.50)),
            "poplach_zanikajuca_vsetci": ci(*kn(al[id(d)] for d in late_dead)),
            "poplach_neskora_zije": ci(*kn(al[id(d)] for d in late_live)),
            "auc_kandidati": auc([d["S"][V] for d in late_dead], [d["S"][V] for d in stab if d["pf"] == 1.50]),
        }
        for lab, base in (("A", "prod"), ("C", "k8diag")):
            appr_dead = [d for d in late_dead if d[base]]
            appr_stab = [d for d in stab if d["pf"] == 1.50 and d[base]]
            x[lab] = {
                "zachytenie": ci(*kn(al[id(d)] for d in appr_dead)),
                "m3": nest(late_dead, base, al),
                "schvalenia_neskora_vsetky": ci(sum(d[base] for d in late_dead), len(late_dead)),
                "auc_schvalene": auc([d["S"][V] for d in appr_dead], [d["S"][V] for d in appr_stab]),
                "t_posl30_schvalene_zanikajuca_med": float(np.median([-d["S"][V] for d in appr_dead])) if appr_dead else None,
                "t_posl30_schvalene_stabilna_med": float(np.median([-d["S"][V] for d in appr_stab])) if appr_stab else None,
                "dip": nest(dip, base, al),
            }
            for pf in (1.30, 1.50, 1.75):
                s = nest([d for d in stab if d["pf"] == pf], base, al)
                s["vyrok"] = verdict(s["lo"], s["hi"]) if pf != 1.30 else "mimo kritéria"
                x[lab][f"strata_{pf:.2f}"] = s
            dd = nest([d for d in stab if d["dd_top"] and d["pf"] in (1.50, 1.75)], base, al)
            dd["vyrok"] = verdict(dd["lo"], dd["hi"], 0.10)
            x[lab]["strata_dd"] = dd
        out[str(n)] = x
    # spolu N 1 000 + 3 000 (ako 41 § 7) pre kontrolu zhody s 45
    out["spolu"] = {}
    for lab, base in (("A", "prod"), ("C", "k8diag")):
        stab = [d for d in cand if d["group"] == "stabilna" and d["n"] in NS]
        out["spolu"][lab] = {f"strata_{pf:.2f}": nest([d for d in stab if d["pf"] == pf], base, al) for pf in (1.50, 1.75)}
        for pf in ("1.50", "1.75"):
            s = out["spolu"][lab][f"strata_{pf}"]
            s["vyrok"] = verdict(s["lo"], s["hi"])
    return out


def pct(x: float | None, d: int = 1) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.{d}f}".replace(".", ",")


def cis(c: dict[str, Any]) -> str:
    return f"{c['k']}/{c['n']} = {pct(c['p'])} % ({pct(c['lo'])}–{pct(c['hi'])})" if c["n"] else "—"


def nes(s: dict[str, Any]) -> str:
    return (f"{s['bez']} → {s['s']} z {s['n']} (odobraté {s['odobrate']}): {pct(s['d'])} b. b. "
            f"({pct(s['lo'])}–{pct(s['hi'])})")


def main() -> None:
    selj = json.loads((HERE / "44_E5_VYBER.json").read_text(encoding="utf-8"))
    thr = selj["thresholds"]
    res: dict[str, Any] = {"filter": V, "prahy": {n: thr[n][V] for n in thr}, "sady": {}}
    for stage, sets in (("e5", ("vyber",)), ("e5c", ("potvrdenie",))):
        rows, meta = e5r.load(stage)
        gate = e5r.run_gate(meta, rows, ("vyvoj", "vyber") if stage == "e5" else ("potvrdenie",))
        if gate:
            raise SystemExit(f"{stage}: " + "; ".join(gate))
        for st in sets:
            res["sady"][st] = per_set([d for d in rows if d["set"] == st], thr)
        del rows
    ncal = {n: thr[n]["_n_calib"] for n in ("1000", "3000")}
    res["prah_presnost"] = {n: {"n_kalibracia": ncal[n], "poradia_95": thr_rank_ci(ncal[n]),
                                "skutocna_hladina_95": [1 - thr_rank_ci(ncal[n])[1] / ncal[n],
                                                        1 - thr_rank_ci(ncal[n])[0] / ncal[n]]} for n in ncal}
    (HERE / "50_e5_doplnok.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")

    L: list[str] = []
    w = L.append
    w("# 50 — Doplnok E5: F1_30 podľa N (výstup 50_e5_doplnok.py)")
    w("")
    w("*Z existujúcich riadkov `e5` (sada výber) a `e5c` (potvrdenie), bez novej simulácie; prahy z 44_E5_VYBER.json "
      "bez zmeny; individuálne 95 % intervaly. Verdikt 46 (F1_30 nepotvrdený) sa nemení.*")
    w("")
    for st, x in res["sady"].items():
        w(f"## Sada {st}")
        w("")
        w("| | N 1 000 | N 3 000 |")
        w("|---|---|---|")
        a, b = x["1000"], x["3000"]
        w(f"| svety / s kandidátom | {a['worlds']['vsetky']} / {a['worlds']['s_kandidatom']} | "
          f"{b['worlds']['vsetky']} / {b['worlds']['s_kandidatom']} |")
        w(f"| prah F1_30 (poplach, keď t posledných 30 % B < −prah) | {-a['prah']:.2f} | {-b['prah']:.2f} |")
        w(f"| obchody B / posledných 30 % (medián) | {a['obchody_B_med']:.0f} / {a['obchody_posl30_med']:.0f} | "
          f"{b['obchody_B_med']:.0f} / {b['obchody_posl30_med']:.0f} |")
        for pf in ("1.30", "1.50", "1.75"):
            w(f"| poplach na stabilnej PF {pf} | {cis(a['fa_stabilna'][pf])} | {cis(b['fa_stabilna'][pf])} |")
        w(f"| poplach pri zanikajúcej výhode, všetci kandidáti | {cis(a['poplach_zanikajuca_vsetci'])} | "
          f"{cis(b['poplach_zanikajuca_vsetci'])} |")
        w(f"| oddeliteľnosť (AUC) zanikajúca proti stabilnej PF 1,50, kandidáti | {pct(a['auc_kandidati'])} % | "
          f"{pct(b['auc_kandidati'])} % |")
        for lab, name in (("A", "produkcia"), ("C", "K8 · diag")):
            w(f"| **{name}:** schválené pri neskorej strate (zo všetkých kandidátov so zanikajúcou výhodou) | "
              f"{cis(a[lab]['schvalenia_neskora_vsetky'])} | {cis(b[lab]['schvalenia_neskora_vsetky'])} |")
            w(f"| {name}: zachytenie zo schválených so zanikajúcou výhodou | {cis(a[lab]['zachytenie'])} | "
              f"{cis(b[lab]['zachytenie'])} |")
            w(f"| {name}: AUC medzi schválenými | {pct(a[lab]['auc_schvalene'])} % | {pct(b[lab]['auc_schvalene'])} % |")
            ta, tb = a[lab], b[lab]
            fm = lambda v: "—" if v is None else f"{v:.2f}".replace(".", ",")  # noqa: E731
            w(f"| {name}: t posledných 30 % B, medián schválených (zanikajúca / stabilná PF 1,50) | "
              f"{fm(ta['t_posl30_schvalene_zanikajuca_med'])} / {fm(ta['t_posl30_schvalene_stabilna_med'])} | "
              f"{fm(tb['t_posl30_schvalene_zanikajuca_med'])} / {fm(tb['t_posl30_schvalene_stabilna_med'])} |")
            for pf in ("1.50", "1.75"):
                sa, sb = ta[f"strata_{pf}"], tb[f"strata_{pf}"]
                w(f"| {name}: strata sily PF {pf} | {nes(sa)} → {sa['vyrok']} | {nes(sb)} → {sb['vyrok']} |")
            w(f"| {name}: strata pri prirodzenom drawdowne (limit 10) | {nes(ta['strata_dd'])} → {ta['strata_dd']['vyrok']} | "
              f"{nes(tb['strata_dd'])} → {tb['strata_dd']['vyrok']} |")
            w(f"| {name}: dočasné oslabenie | {nes(ta['dip'])} | {nes(tb['dip'])} |")
        w("")
        for lab in ("A", "C"):
            for pf in ("1.50", "1.75"):
                s = x["spolu"][lab][f"strata_{pf}"]
                w(f"- spolu N 1 000 + 3 000, {lab}, strata PF {pf}: {nes(s)} → {s['vyrok']}")
        w("")
    w("## Presnosť prahu")
    w("")
    for n, p in res["prah_presnost"].items():
        lo, hi = p["skutocna_hladina_95"]
        w(f"- N {n}: prah = 95 % kvantil z {p['n_kalibracia']} kalibračných svetov; skutočná hladina poplachu takého "
          f"prahu leží s 95 % pravdepodobnosťou v {pct(lo)}–{pct(hi)} % (poradia {p['poradia_95'][0]}–{p['poradia_95'][1]}).")
    (HERE / "50_E5_DOPLNOK_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(HERE / "50_E5_DOPLNOK_report.md")


if __name__ == "__main__":
    main()
