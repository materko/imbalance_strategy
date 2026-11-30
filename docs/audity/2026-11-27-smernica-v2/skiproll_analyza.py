"""Rozbor skip-roll on/off: obchody v okne rolovania proti ostatným (beh off), rozdiel PF (on vs off)."""
import json
import math
import sys
from datetime import datetime
from pathlib import Path

repo = Path(sys.argv[1]); sys.path.insert(0, str(repo))
from tradebot.core.rolls import blocked_ranges, in_blocked
from tradebot.core.paths import rolls_file

STEM = {"MNQ": "MNQ_USD", "MYM": "MYM_USD", "MGC": "MGC_USD", "6E": "6E_USD", "ES": "ES_USD"}
rows = {}
for line in Path(sys.argv[2]).read_text(encoding="utf-8").splitlines():
    if "|" not in line:
        continue
    head, res = line.split("|", 1)
    k, m, s = head.split()
    rows[(k, m, s)] = res.split()[0]


def trades(rid):
    return json.loads((repo / "tester" / "runs" / rid / "trades.json").read_text(encoding="utf-8"))


def pf(ts):
    w = sum(t["profit_abs"] for t in ts if t["profit_abs"] > 0)
    l = -sum(t["profit_abs"] for t in ts if t["profit_abs"] < 0)
    return w / l if l else float("inf")


def ms(t):
    return int(datetime.fromisoformat(t["open_date"]).timestamp() * 1000)


def stats(xs):
    n = len(xs)
    if n < 2:
        return n, (xs[0] if xs else 0.0), 0.0
    mu = sum(xs) / n
    sd = math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - 1))
    return n, mu, sd


out = []
hdr = ("| stratégia | trh | rolov | obchody off | v okne | PF off | PF on | PF v okne | PF mimo | "
       "Ø PnL v okne | Ø PnL mimo | t (okno − mimo) |")
out.append(hdr)
out.append("|" + "---|" * hdr.count("|")[:-1] if False else "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for (k, m, s), rid in sorted(rows.items()):
    if s != "off" or (k, m, "on") not in rows:
        continue
    rolls = json.loads(rolls_file("databento", STEM[m]).read_text(encoding="utf-8"))
    rng = blocked_ranges(rolls)
    off, on = trades(rid), trades(rows[(k, m, "on")])
    lo, hi = ms(off[0]) if off else 0, ms(off[-1]) if off else 0
    nroll = sum(1 for a, _b in rng if lo <= a <= hi)
    win = [t for t in off if in_blocked(rng, ms(t))]
    rest = [t for t in off if not in_blocked(rng, ms(t))]
    on_in = sum(1 for t in on if in_blocked(rng, ms(t)))
    n1, m1, s1 = stats([t["profit_abs"] for t in win])
    n2, m2, s2 = stats([t["profit_abs"] for t in rest])
    tval = (m1 - m2) / math.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2) if n1 > 1 and n2 > 1 else float("nan")
    out.append(f"| {k} | {m} | {nroll} | {len(off)} | {len(win)} ({100 * len(win) / max(1, len(off)):.1f} %) | "
               f"{pf(off):.3f} | {pf(on):.3f} | {pf(win):.3f} | {pf(rest):.3f} | {m1:.1f} | {m2:.1f} | {tval:+.2f} |"
               + (f" ⚠ on má {on_in} vstupov v okne" if on_in else ""))
    out.append(f"<!-- {k} {m}: off {rid}, on {rows[(k, m, 'on')]} -->")
print("\n".join(out))
