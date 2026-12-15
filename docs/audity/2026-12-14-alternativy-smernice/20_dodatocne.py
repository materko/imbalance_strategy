"""Dodatočné analýzy E2 mimo pôvodnej preregistrácie (20_DODATOCNE.md, zadanie 15. 12. 2026).

    python 20_dodatocne.py ltf          # diagnostika L podľa signálneho TF (z 15_l_diag.json, bez prepočtu)
    python 20_dodatocne.py seedy        # prekrytie seedov dymových behov s plánom E2 → 20_dymove_seedy.json
    python 20_dodatocne.py citlivost    # zamrznutý report 17 bez dotknutých svetov → 20_E2_bez_dymu_*.{md,json}

Nič sa neladí ani nespúšťa nanovo; trezor, rok A ani C sa nepoužívajú.
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

SEEDS = HERE / "20_dymove_seedy.json"
SUFFICIENT_N = 300      # dodatočná definícia „dostatočnej vzorky“ pre ρ₁ (SE ≈ 0,058, ρ₁ 0,15 zistiteľné na ≈ 80 %)
TF_ORDER = ["1m", "2m", "3m", "5m", "10m", "15m", "20m", "30m", "45m", "1h", "2h", "3h", "4h", "1d"]


def fmt(x: float | None, d: int = 3) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}".replace(".", ",")


def pct(k: int, n: int) -> str:
    return f"{k} ({100 * k / n:.1f} %)".replace(".", ",") if n else "—"


# ------------------------------------------------------------------------------------------------ diagnostika L podľa TF
def ltf() -> None:
    data = json.loads((HERE / "15_l_diag.json").read_text())
    summ, rows = data["summary"], data["rows"]
    ok = [r for r in rows if r["n"] >= 30 and r.get("acf", {}).get("1") is not None]
    small = [r for r in rows if r not in ok]
    # identifikácia: z = ρ̂₁ · √n, obojstranné p pri nezávislosti, BH (FDR 5 %) cez všetky analyzované hypotézy
    p = np.array([2 * stats.norm.sf(abs(r["acf"]["1"] * math.sqrt(r["n"]))) for r in ok])
    bh = stats.false_discovery_control(p, method="bh") <= 0.05
    bonf = p <= 0.05 / len(ok)
    for r, b, bo in zip(ok, bh, bonf):
        r["_bh"], r["_bonf"] = bool(b), bool(bo)
    by: dict[str, list[dict]] = defaultdict(list)
    for r in ok:
        by[r["tf"]].append(r)
    small_by: dict[str, int] = defaultdict(int)
    for r in small:
        small_by[r["tf"]] += 1
    L: list[str] = []
    w = L.append
    w("# 20 — Diagnostika L podľa signálneho TF (výstup `20_dodatocne.py ltf`)")
    w("")
    w("*Dodatočná analýza mimo preregistrácie, z hotových čísel [15_l_diag.json](15_l_diag.json), bez prepočtu.*")
    w("")
    w("## Pokrytie")
    w("")
    skipped = summ.get("skipped", [])
    w(f"- hypotéz v registri {summ['hypotheses']}; bez profilu kroku 3 {len(skipped)} → **pokus o prepočet "
      f"{summ['hypotheses'] - len(skipped)}**; chyba prepočtu {len(summ['errors'])} → prepočítaných {summ['computed']}; "
      f"pod 30 obchodov na L {summ['small']} → **analyzovaných {len(ok)}**")
    w(f"- chyby prepočtu: {', '.join(e['hyp'] for e in summ['errors'])}")
    w(f"- pod 30 obchodov podľa TF: {', '.join(f'{k} {v}' for k, v in sorted(small_by.items(), key=lambda kv: TF_ORDER.index(kv[0]) if kv[0] in TF_ORDER else 99))}")
    st: dict[str, int] = defaultdict(int)
    for s in skipped:
        st[s.get("status") or "bez stavu"] += 1
    w(f"- bez profilu podľa stavu v registri: {', '.join(f'{k} {v}' for k, v in sorted(st.items()))}")
    w("")
    w("## Identifikácia preukázateľnej autokorelácie")
    w("")
    w(f"- z = ρ̂₁ · √n, obojstranné p pri nezávislosti, **Benjamini–Hochberg (FDR 5 %) cez všetkých {len(ok)} "
      f"analyzovaných hypotéz naraz**; to je postup, ktorým vzniklo 18 hypotéz v [15](15_L_DIAGNOSTIKA.md).")
    w(f"- BH: kladných {sum(r['_bh'] and r['acf']['1'] > 0 for r in ok)}, záporných "
      f"{sum(r['_bh'] and r['acf']['1'] < 0 for r in ok)}; prísnejšie Bonferroni (FWER 5 %, p ≤ 0,05/{len(ok)}): kladných "
      f"{sum(r['_bonf'] and r['acf']['1'] > 0 for r in ok)}, záporných {sum(r['_bonf'] and r['acf']['1'] < 0 for r in ok)}")
    w("- Test z predpokladá nezávislosť pod nulou a konečný rozptyl; pri ťažkých chvostoch je mierne liberálny. Skreslenie "
      "ρ̂₁ ≈ −1/n posúva malé vzorky k zápornej hodnote, takže záporné zamietnutia sú pri malom n mierne pravdepodobnejšie, "
      "kladné menej.")
    w(f"- **Dostatočná vzorka** (dodatočná definícia): n ≥ {SUFFICIENT_N} obchodov na L — SE ρ̂₁ ≈ 0,058, ρ₁ 0,15 "
      "zistiteľné s pravdepodobnosťou ≈ 0,8 pri α 0,05 jednotlivo. BH cez 830 testov je prísnejší, takže pri TF s malým n "
      "„0 preukázaných“ neznamená neprítomnosť závislosti.")
    w("")
    w("## Tabuľka podľa TF")
    w("")
    w("| TF | analyzovaných | n ≥ 300 | ρ₁ > 0 preukázané (BH) | ρ₁ < 0 preukázané (BH) | ρ₁ medián / p90 / p95 / p99 "
      "| ρ₁ \\|PnL\\| medián / p95 | obchodov (medián) | n_eff / n (medián) |")
    w("|---|---|---|---|---|---|---|---|---|")
    order = sorted(by, key=lambda t: TF_ORDER.index(t) if t in TF_ORDER else 99)
    out = {}
    for tf in order + ["spolu"]:
        g = ok if tf == "spolu" else by[tf]
        rho = np.array([r["acf"]["1"] for r in g])
        ab = np.array([r["acf_abs"]["1"] for r in g if r["acf_abs"].get("1") is not None])
        n = np.array([r["n"] for r in g])
        ratio = np.array([r["n_eff_ratio"] for r in g if r.get("n_eff_ratio") is not None])
        pos = sum(r["_bh"] and r["acf"]["1"] > 0 for r in g)
        neg = sum(r["_bh"] and r["acf"]["1"] < 0 for r in g)
        qs = np.percentile(rho, [50, 90, 95, 99])
        out[tf] = {"n_hyp": len(g), "sufficient": int((n >= SUFFICIENT_N).sum()), "pos_bh": int(pos), "neg_bh": int(neg),
                   "rho1_q50_90_95_99": qs.tolist(), "abs_rho1_q50_95": np.percentile(ab, [50, 95]).tolist(),
                   "n_med": float(np.median(n)), "neff_ratio_med": float(np.median(ratio))}
        w(f"| {'**spolu**' if tf == 'spolu' else tf} | {len(g)} | {int((n >= SUFFICIENT_N).sum())} | {pct(pos, len(g))} | "
          f"{pct(neg, len(g))} | {' / '.join(fmt(x) for x in qs)} | {fmt(float(np.median(ab)))} / "
          f"{fmt(float(np.percentile(ab, 95)))} | {int(np.median(n))} | {fmt(float(np.median(ratio)), 2)} |")
    w("")
    w("Pri 30m (3 hypotézy) sú percentily len popisné; všetkých 6 hypotéz na 1d má pod 30 obchodov a v tabuľke nie je. "
      "TF 2m, 10m, 20m, 45m, 2h a 3h v registri nie sú — pre budúci výskum ([14](14_DLHODOBY_PLAN.md)) údaj chýba.")
    w("")
    w("## 18 hypotéz s preukázateľne kladnou autokoreláciou (BH)")
    w("")
    w("| hypotéza | trh | TF | n | ρ₁ | p | Bonferroni |")
    w("|---|---|---|---|---|---|---|")
    w("Kópie s rovnakými obchodmi (`-k17`, `-p16`, `…eur`, `…mgc`, `…es`) majú tú istú hodnotu; rôznych radov je "
      f"{len({(r['market'], r['tf'], r['n'], round(r['acf']['1'], 9)) for r in ok if r['_bh']})}.")
    w("")
    for r, pv in sorted(zip(ok, p), key=lambda t: t[1]):
        if r["_bh"]:
            w(f"| {r['hyp']} | {r['market']} | {r['tf']} | {r['n']} | {fmt(r['acf']['1'])} | {pv:.1e} | "
              f"{'áno' if r['_bonf'] else 'nie'} |")
    w("")
    (HERE / "20_L_TF_report.md").write_text("\n".join(L) + "\n")
    (HERE / "20_l_tf.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print("\n".join(L))


# ------------------------------------------------------------------------------------------------ prekrytie seedov
def seedy() -> None:
    """Svety plánu, ktorých seedy použili dymové behy pred uzamknutím (C-V2). Zdroje sú súbory dymových behov
    z pracovného adresára relácie; zoznam sa uloží raz do 20_dymove_seedy.json a ďalej sa číta len z neho."""
    from tester.calibration import e2

    sp = Path(sys.argv[2])
    plan = {j["seed"]: j for j in e2.plan()}
    src = {"B_dym": sp / "e2b/work/e2/runs.jsonl", "koord_dym": sp / "w/e2/runs.jsonl"}
    touched: dict[int, dict] = {}
    for name, path in src.items():
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            j = plan.get(r["seed"])
            if j is None:
                continue
            k = json.loads(r["key"])
            same = all(k.get(x) == j.get(x) for x in ("regime", "level", "shape", "onset", "ac", "scn"))
            t = touched.setdefault(r["seed"], {"regime": j["regime"], "level": j["level"], "part": j["part"], "src": []})
            t["src"].append(name if same else name + " (iné parametre AC, ten istý seed)")
    for s in range(3_473_000, 3_473_200):     # B: pravda optima (PF_B, PF po B) bez krokov — regime_null.py
        j = plan[s]
        t = touched.setdefault(s, {"regime": j["regime"], "level": j["level"], "part": j["part"], "src": []})
        t["src"].append("B_regime_null (len pravda optima)")
    SEEDS.write_text(json.dumps({str(k): v for k, v in sorted(touched.items())}, indent=0, ensure_ascii=False) + "\n")
    print(len(touched), "svetov z", len(plan))


# ------------------------------------------------------------------------------------------------ citlivosť
def citlivost() -> None:
    """Zamrznutý 17_e2_report.py bez zmeny kódu: plán aj riadky bez dotknutých seedov, výstup do 20_E2_bez_dymu_*."""
    drop = {int(s) for s in json.loads(SEEDS.read_text())}
    spec = importlib.util.spec_from_file_location("rep17", HERE / "17_e2_report.py")
    rep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rep)
    plan0, load0 = rep.e2.plan, rep.load
    rep.e2.plan = lambda: [j for j in plan0() if j["seed"] not in drop]

    def load():
        rows, meta = load0()
        return [r for r in rows if r.get("seed") not in drop], meta

    rep.load = load
    rep.OUT = HERE / "20_E2_bez_dymu_report.md"
    rep.CELLS = HERE / "20_E2_bez_dymu_cells.json"
    rep.main()
    rep.OUT.write_text("> **Dodatočná citlivostná analýza mimo preregistrácie** ([20_DODATOCNE.md](20_DODATOCNE.md) § 1): "
                       f"zamrznutý report 17 bez {len(drop)} svetov dymových behov. Rozhodujúci je [17_E2_report.md]"
                       "(17_E2_report.md).\n\n" + rep.OUT.read_text())
    print("bez", len(drop), "svetov →", rep.OUT.name)


if __name__ == "__main__":
    {"ltf": ltf, "seedy": seedy, "citlivost": citlivost}[sys.argv[1]]()
