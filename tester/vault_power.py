"""Sila a prísnosť trezoru (SMERNICA V2, bod 3 zo 4. 12. 2026, `69_A` §2): potrebný PF podľa počtu obchodov a k,
miera falošných ✅ / 🟡 na náhodných obchodoch bez výhody (aj so zhlukmi, šikmosťou a tučnými chvostami).

Model PF: R z dvoch výsledkov (+RR / −1), t = priemer / σ · √n (`tester.vault.t_stats`, t z obchodov). Skutočné
stratégie (časové výstupy, čiastočné výbery, t = min(t obchodov, t mesačné)) potrebujú PF **vyšší** — tabuľka je dolný
odhad. Falošné ✅ sa merajú priamo cez `tester.vault.evaluate` (nie modelom).

    PY -m tester.vault_power table [--out docs/merania/2026-12-04-trezor-potrebny-pf.md]
    PY -m tester.vault_power null --sims 2000
"""

from __future__ import annotations

import argparse
import math
import random
from datetime import datetime, timedelta
from typing import Any, Sequence

__all__ = ["required_pf", "power", "pf_table", "null_trades", "false_positive_rate", "SCENARIOS", "main"]

TRADES = (150, 200, 300, 500, 1000, 1500)
RRS = (0.5, 1.0, 2.0)


def required_pf(n: int, t: float, rr: float = 1.0) -> float:
    """PF, pri ktorom binárna stratégia (+RR / −1) s n obchodmi dosiahne práve t."""
    lo, hi = 0.0, 1.0
    for _ in range(100):
        p = (lo + hi) / 2
        m = p * rr - (1 - p)
        sd = math.sqrt(p * (1 - p)) * (rr + 1)
        if m / sd * math.sqrt(n) < t:
            lo = p
        else:
            hi = p
    return p * rr / (1 - p)


def power(true_pf: float, n: int, t: float, rr: float = 1.0) -> float:
    """Pravdepodobnosť t ≥ t_req pri skutočnom PF (normálna aproximácia t z obchodov)."""
    from statistics import NormalDist

    p = true_pf / (true_pf + rr)          # PF = p·RR / (1 − p)
    m = p * rr - (1 - p)
    sd = math.sqrt(p * (1 - p)) * (rr + 1)
    return 1 - NormalDist().cdf(t - m / sd * math.sqrt(n))


def pf_table(ks: dict[str, int], *, economic: bool = False) -> list[dict[str, Any]]:
    """Riadok na trh: k, t_req a potrebný PF pre RR 0,5 / 1 / 2 a počty obchodov `TRADES`."""
    from .register import t_req

    out = []
    for name, k in ks.items():
        t = t_req(int(k), economic=economic)
        out.append({"market": name, "k": int(k), "t_req": t,
                    "pf": {n: [required_pf(n, t, rr) for rr in RRS] for n in TRADES},
                    "power": {pf: [power(pf, n, t) for n in (200, 300, 500, 1000)] for pf in (1.15, 1.25, 1.35, 1.5)}})
    return out


# -- falošné ✅ na nulovej výhode ------------------------------------------------- #

SCENARIOS = ("iid", "zhluky", "sikmost", "chvosty")


def null_trades(scenario: str, n: int, rng: random.Random, *, start: str = "2010-06-07", years: float = 4.5) -> list[dict[str, Any]]:
    """n obchodov s nulovou strednou hodnotou R (po nákladoch ≈ 0) rozložených cez `years` rokov.

    * `iid` — RR 1, WR 50 %;
    * `zhluky` — AR(1) ρ 0,3 v R a po 3 obchodoch v jednom dni;
    * `sikmost` — RR 0,3, WR ~77 % a občasný gap −3 R (šikmosť < −1);
    * `chvosty` — R z t-rozdelenia ν = 3 (tučné chvosty)."""
    d0 = datetime.fromisoformat(start)
    span = years * 365.25
    rs: list[float] = []
    if scenario == "iid":
        rs = [1.0 if rng.random() < 0.5 else -1.0 for _ in range(n)]
    elif scenario == "zhluky":
        prev = 0.0
        for _ in range(n):
            e = rng.gauss(0, 1)
            prev = 0.3 * prev + math.sqrt(1 - 0.09) * e
            rs.append(prev)
    elif scenario == "sikmost":
        # E = 0: w·0,3 − (1 − w − g)·1 − g·3 = 0 pri g = 0,02 -> w = 1,06 / 1,3
        g = 0.02
        w = (1 - g + 3 * g) / 1.3
        for _ in range(n):
            u = rng.random()
            rs.append(0.3 if u < w else (-3.0 if u < w + g else -1.0))
    elif scenario == "chvosty":
        for _ in range(n):
            z = rng.gauss(0, 1)
            chi = sum(rng.gauss(0, 1) ** 2 for _ in range(3))
            rs.append(z / math.sqrt(chi / 3) / math.sqrt(3.0))       # var t3 = 3 -> jednotkový rozptyl
    else:
        raise ValueError(f"scenár {scenario!r} nie je z {SCENARIOS}")
    rows = []
    per_day = 3 if scenario == "zhluky" else 1
    days = sorted(rng.uniform(0, span) for _ in range(math.ceil(n / per_day)))
    for i, r in enumerate(rs):
        od = d0 + timedelta(days=days[i // per_day], hours=i % per_day)
        rows.append({"open_date": od.isoformat(), "close_date": (od + timedelta(minutes=30)).isoformat(),
                     "profit_abs": r * 100.0, "open_rate": 100.0, "initial_stop_loss_abs": 99.0, "amount": 100.0,
                     "point_value": 1.0})
    return rows


def false_positive_rate(scenario: str, *, k: int, n: int = 300, sims: int = 1000, seed: int = 0,
                        timerange: str = "20100607-20141207") -> dict[str, Any]:
    """Podiel trezorov s nulovou výhodou, ktoré `tester.vault.evaluate` pustí na ✅ alebo 🟡 (bez MC a 8c by ✅ bolo
    zrezané na 🟡 — rátajú sa oba)."""
    from .vault import evaluate

    rng = random.Random(f"{scenario}-{k}-{seed}")
    ok = 0
    for _ in range(sims):
        e = evaluate(null_trades(scenario, n, rng), k=k, timerange=timerange, mc_paths=0, regime_ok=True)
        ok += e["status"] in ("✅", "🟡")
    return {"scenario": scenario, "k": k, "n": n, "sims": sims, "rate": ok / sims, "alpha": 0.025 / k}


# -- CLI ------------------------------------------------------------------------- #

def _f(v: float, d: int = 2) -> str:
    return f"{v:.{d}f}".replace(".", ",")


def table_md(rows: Sequence[dict[str, Any]], rows_eco: Sequence[dict[str, Any]]) -> str:
    head = "| trh (k, t_req) | " + " | ".join(str(n) for n in TRADES) + " |\n|---|" + "---|" * len(TRADES) + "\n"
    out = []
    for title, rs in (("bez bonusu", rows), ("s ekonomickým dôvodom (t_req − 0,3)", rows_eco)):
        out.append(f"\n### Potrebný PF — {title} (RR 0,5 / RR 1 / RR 2)\n\n" + head + "".join(
            f"| {r['market']} (k {r['k']}, {_f(r['t_req'])}) | "
            + " | ".join("/".join(_f(x) for x in r["pf"][n]) for n in TRADES) + " |\n" for r in rs))
    out.append("\n### Sila pri RR 1 (pravdepodobnosť t ≥ t_req): skutočný PF × obchody 200 / 300 / 500 / 1 000\n\n"
               "| trh | PF 1,15 | PF 1,25 | PF 1,35 | PF 1,50 |\n|---|---|---|---|---|\n" + "".join(
                   f"| {r['market']} | " + " | ".join(" / ".join(_f(x) for x in r["power"][pf]) for pf in (1.15, 1.25, 1.35, 1.5))
                   + " |\n" for r in rows))
    return "".join(out)


def main(argv: Sequence[str] | None = None) -> int:
    from .register import MARKETS, k_of, load_vaults

    ap = argparse.ArgumentParser(prog="python -m tester.vault_power", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("table")
    t.add_argument("--out")
    t.add_argument("--c-k", type=int, default=2, help="k trezoru C (dĺžka zoznamu pre C; zoznam schvaľuje používateľ)")
    nl = sub.add_parser("null")
    nl.add_argument("--sims", type=int, default=2000)
    nl.add_argument("--n", type=int, default=300)
    a = ap.parse_args(argv)
    if a.cmd == "null":
        for sc in SCENARIOS:
            for k in (1, 11, 160):
                r = false_positive_rate(sc, k=k, n=a.n, sims=a.sims)
                print(f"{sc:8s} k {k:3d}: falošné ✅/🟡 {r['rate'] * 100:.2f} % (α {r['alpha'] * 100:.2f} %)")
        return 0
    data = load_vaults()
    ks = {f"{m} B": k_of(m, "B", data) for m in MARKETS if k_of(m, "B", data)}
    ks["C (zoznam)"] = a.c_k
    rows, eco = pf_table(ks), pf_table(ks, economic=True)
    md = table_md(rows, eco)
    print(md)
    if a.out:
        from pathlib import Path

        Path(a.out).write_text(HEADER + md + FOOTER, encoding="utf-8")
    return 0


HEADER = """# Trezor: potrebný PF podľa počtu obchodov a k (4. 12. 2026)

*Bod 3 („je smernica príliš prísna?“), `69_A` §2, vyrobené `python -m tester.vault_power table`. Model: binárne R (+RR / −1),
t = priemer / σ · √n, t_req = Φ⁻¹(1 − 0,025 / k) (`tester.register.t_req`); k trezoru B z `vaults.json` (k0 + otvorenia),
k trezoru C = dĺžka vopred commitnutého zoznamu (rozhodnutie 4. 12. 2026). Skutočné stratégie potrebujú PF **vyšší**
(časové výstupy, t = min(t obchodov, t mesačné), šikmosť → t_req + 0,3) — tabuľka je dolná hranica.*
"""
FOOTER = """
## Záver (číta človek)
Prísnosť nie je v prahu t, ale v **k ≈ 160** trezorov B MNQ/MYM/BTC/6E/MGC a v ~300 obchodoch trezoru: pri skutočnom
PF 1,25 a 300 obchodoch prejde len ~5 % dobrých stratégií. Legitímna páka je krátky vopred commitnutý zoznam pre C
(k ≤ 10), nie zníženie t. Falošné ✅ / 🟡 pri nulovej výhode stráži `tester/tests/test_vault_power.py`
(i.i.d., zhluky, šikmosť, tučné chvosty).
"""


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
