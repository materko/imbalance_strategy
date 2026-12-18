"""Doplnenie vyhodnotenia E3 (pokyn zo 17. 12. 2026, bod 1; dodatočná analýza mimo preregistrácie) z hotových
`calibration_work/e3/runs.jsonl` → 42_E3_DOPLNOK_report.md a 42_e3_doplnok.json.

* ochrana: nezávislé nulové svety (PF 1,00), falošné schválenia, presné CP 95 % individuálne a simultánne cez 11 N,
  produkcia a K8 · diag zvlášť;
* hranice 80 % sily: prvé N s bodovým odhadom ≥ 80 % (surová bunka, bez vyhladenia), prvé N s dolnou CP hranicou
  ≥ 80 % (individuálne aj simultánne), skutočné mediány obchodov kandidáta (L, WF OOS, trezor) pri tomto N;
* úplná porovnávacia tabuľka produkcie a K8 · diag (11 N × 10 PF) s párovým rozdielom na tých istých svetoch.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/42_e3_doplnok.py
"""

from __future__ import annotations

import importlib.util
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tester.calibration import e3  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)

OUT = HERE / "42_E3_DOPLNOK_report.md"
JS = HERE / "42_e3_doplnok.json"
NN = len(e3.N_GRID)
A_SIM = 0.05 / NN


def med(v: list[Any]) -> float | None:
    v = [x for x in v if x is not None]
    return float(statistics.median(v)) if v else None


def main() -> None:
    rep.WORK = Path(CALIBRATION_WORK) / "e3"
    rows, meta = rep.load()
    C: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if "error" in r or r.get("part") != "A":
            continue
        d = rep.decisions(r)
        d["ex"] = r.get("e3") or {}
        C[(r["n_target"], r["pf_target"])].append(d)
    out: dict[str, Any] = {"protect": {}, "p80": {}, "table": {}}
    L: list[str] = []
    w = L.append
    w("# 42 — Doplnenie vyhodnotenia E3 (výstup 42_e3_doplnok.py)")
    w("")
    w("*Dodatočná analýza mimo preregistrácie (pokyn zo 17. 12. 2026), len z hotových riadkov E3-A (MNQ). Intervaly "
      f"Clopper–Pearson 95 % obojstranne; simultánne cez {NN} hodnôt N na hladine 0,05/{NN}.*")
    w("")
    w("## 1. Ochrana pri PF 1,00 (hraničná nula)")
    w("")
    w("Nulový svet = svet s PF optima 1,00 (každý svet je nezávislý, vlastný seed). Tvrdenie „limit 1 % preukázaný“ = "
      "horná CP hranica < 1 %. Pri 0 FP to vyžaduje ≥ 368 svetov (individuálne) alebo ≥ 591 (simultánne cez 11 N). "
      "Svet bez kandidáta FP mať nemôže — testované sú len N, kde má kandidáta aspoň polovica svetov.")
    w("")
    w("| N | nulových svetov | s kandidátom | produkcia: FP, 95 % CP | individuálne | simultánne (0,05/11) | "
      "K8 · diag: FP, 95 % CP | individuálne | simultánne |")
    w("|---|---|---|---|---|---|---|---|---|")
    for n in e3.N_GRID:
        ds = C.get((n, 1.00), [])
        m = len(ds)
        hv = sum(d["has"] for d in ds)
        row: dict[str, Any] = {"n": m, "has": hv}
        cells = []
        for v in ("prod", "k8diag"):
            k = int(sum(d[v] for d in ds))
            lo, hi = rep.cp(k, m)
            slo, shi = rep.cp(k, m, A_SIM)
            tested = hv >= 0.5 * m
            ind = "netestované" if not tested else ("**preukázané**" if hi < 0.01 else
                                                     ("preukázane prekročené" if lo > 0.01 else "nerozhodnuté"))
            sim = "netestované" if not tested else ("**preukázané**" if shi < 0.01 else
                                                     ("preukázane prekročené" if slo > 0.01 else "nerozhodnuté"))
            row[v] = {"k": k, "lo": lo, "hi": hi, "sim_hi": shi, "ind": ind, "sim": sim}
            cells += [f"{k} ({rep.pct(lo, 2)}–{rep.pct(hi, 2)} %)", ind, f"{sim} (horná {rep.pct(shi, 2)} %)"]
        out["protect"][str(n)] = row
        w(f"| {n} | {m} | {hv} ({rep.pct(hv / m if m else None, 0)} %) | " + " | ".join(cells) + " |")
    w("")

    w("## 2. Hranice 80 % sily")
    w("")
    w("Pre každý PF: prvé N s **bodovým odhadom** ≥ 80 % (surová bunka), prvé N s **dolnou CP hranicou** ≥ 80 % "
      "(individuálne 95 % a simultánne cez 11 N). Pri tomto N skutočné mediány obchodov kandidáta (svety s kandidátom): "
      "L, WF OOS (súčet a najmenší kúsok), trezor. „—“ = v rozsahu 50–3 000 nedosiahnuté.")
    w("")
    w("| proces | PF | prvé N bod ≥ 80 % | sila (CP) | obchody L / WF OOS (min) / trezor | prvé N dolná CP ≥ 80 % (indiv.) | "
      "obchody L / WF OOS / trezor | prvé N dolná CP ≥ 80 % (simult.) |")
    w("|---|---|---|---|---|---|---|---|")

    def counts_at(n: int, pf: float) -> str:
        hv = [d for d in C.get((n, pf), []) if d["has"]]
        nl = med([(d["ex"].get("L") or {}).get("n") for d in hv])
        oo = med([d["ex"].get("wf_oos") for d in hv])
        om = med([d["ex"].get("wf_oos_min") for d in hv])
        nb = med([(d["ex"].get("B") or {}).get("n") for d in hv])
        return f"{nl:.0f} / {oo:.0f} ({om:.0f}) / {nb:.0f}" if nl else "—"

    for v in ("prod", "k8diag"):
        for pf in e3.PF_GRID[1:]:
            pt = lo_i = lo_s = None
            pstr = "—"
            for n in e3.N_GRID:
                ds = C.get((n, pf), [])
                k, m = int(sum(d[v] for d in ds)), len(ds)
                if not m:
                    continue
                lo, hi = rep.cp(k, m)
                slo, _ = rep.cp(k, m, A_SIM)
                if pt is None and k / m >= 0.8:
                    pt, pstr = n, f"{rep.pct(k / m, 0)} % ({rep.pct(lo, 0)}–{rep.pct(hi, 0)})"
                if lo_i is None and lo >= 0.8:
                    lo_i = n
                if lo_s is None and slo >= 0.8:
                    lo_s = n
            out["p80"][f"{v}|{pf:.2f}"] = {"point": pt, "lo_ind": lo_i, "lo_sim": lo_s}
            w(f"| {'produkcia' if v == 'prod' else 'K8 · diag'} | {pf:.2f} | {pt or '—'} | {pstr} | "
              f"{counts_at(pt, pf) if pt else '—'} | {lo_i or '—'} | {counts_at(lo_i, pf) if lo_i else '—'} | {lo_s or '—'} |"
              .replace(".", ",", 1))
    w("")

    w("## 3. Porovnávacia tabuľka produkcia / K8 · diag (sila v %; párový rozdiel K8 − produkcia v b. b., Newcombe 95 %)")
    w("")
    w("| PF \\ N | " + " | ".join(str(n) for n in e3.N_GRID) + " |")
    w("|---|" + "---|" * NN)
    for pf in e3.PF_GRID:
        cells = []
        for n in e3.N_GRID:
            ds = C.get((n, pf), [])
            if not ds:
                cells.append("—")
                continue
            a = np.array([bool(d["k8diag"]) for d in ds])
            b = np.array([bool(d["prod"]) for d in ds])
            dd, lo, hi = rep.paired(a, b)
            out["table"][f"{n}|{pf:.2f}"] = {"prod": float(b.mean()), "k8": float(a.mean()), "d": dd, "lo": lo, "hi": hi,
                                            "n": len(ds)}
            cells.append(f"{rep.pct(b.mean(), 0)} / {rep.pct(a.mean(), 0)} ({'+' if dd >= 0 else ''}{rep.pct(dd, 0)}; "
                         f"{rep.pct(lo, 0)} až {rep.pct(hi, 0)})")
        w(f"| {pf:.2f} | ".replace(".", ",") + " | ".join(cells) + " |")
    w("")
    w("*Bunka: produkcia / K8 · diag (K8 − produkcia; 95 % interval). Pri PF 1,00 je to podiel falošných schválení.*")
    JS.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
