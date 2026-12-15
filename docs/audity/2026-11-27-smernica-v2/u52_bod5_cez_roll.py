"""U5.2 bod 5: obchody otvorené cez roll a podiel skoku surového radu na ich PnL.

- Vstup: koreň repozitára je aktuálny adresár, argumenty sú súbory riadkov `stratégia trh on|off | <id behu> …`.
- Obchod je cez roll, keď sa otvorí pred 00:00 UTC dňa rollu (`rolls.roll_points`) a zatvorí po ňom.
- Skok je odhad: cena zatvorenia × (1 − 1 / skok) × počet × hodnota bodu, so znamienkom smeru.
"""
import json
import sys
from datetime import datetime

sys.path.insert(0, ".")
from tradebot.core import rolls as R  # noqa: E402
from tradebot.core.config import load_profile  # noqa: E402


def ms(s):
    return int(datetime.fromisoformat(s).timestamp() * 1000)


rows = {}
for f in sys.argv[1:]:
    for line in open(f, encoding="utf-8"):
        if "|" in line and not line.startswith("#"):
            h, r = line.split("|", 1)
            rows[tuple(h.split())] = r.split()[0]
for (k, m, s), rid in sorted(rows.items()):
    ts = json.load(open(f"tester/runs/{rid}/trades.json", encoding="utf-8"))
    cfg, inst = load_profile(f"ZAKLAD_{m}", strategy=k, engine="multicharts")
    pts = R.roll_points(R.load_rolls(inst))
    n, pnl, art = 0, 0.0, 0.0
    for t in ts:
        a, b = ms(t["open_date"]), ms(t["close_date"])
        for p, j in pts:
            if a < p <= b:
                d = t["close_rate"] * (1 - 1 / j) * (-1 if t["is_short"] else 1)
                n += 1
                pnl += t["profit_abs"]
                art += d * t["amount"] * t.get("point_value", 1.0)
    if n:
        print(f"{k} {m} {s}: cez roll {n}, PnL {pnl:.0f}, z toho skok ~{art:.0f}")
