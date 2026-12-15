"""Rozbor U5.2 bod 5: back-adjust pomerom proti `--skip-roll auto` a proti surovému radu bez okien.

- Vstup: koreň repozitára a súbor riadkov `stratégia trh režim | <id behu> …` (`u52_bod5_behy.txt`).
- Režim `on` je `--roll-adjust on`, `off` je `--roll-adjust off --skip-roll auto`, `raw` je `--roll-adjust off --skip-roll off`.
- Okno rolovania je `blocked_ranges` (seansa dňa rollu + 1 seansa), to isté, čo blokuje `--skip-roll auto`.
- `rolov` sú rolly v období behu (`settings.timerange`).
- `zrušené` je počet vstupov zo starého kontraktu, ktoré emulátor v behu `on` zrušil na prvom bare nového (log behu).
- `presne` je podiel obchodov `on` mimo okna, ktoré majú v `off` obchod s tým istým otvorením, smerom, zatvorením,
  počtom a PnL; `off bez páru` sú obchody `off`, ktorých otvorenie a smer v `on` nie sú.
- t je Welchov test priemerného PnL obchodu `on` v okne proti mimo okna, so stupňami voľnosti a obojstrannou p.
- Spolu za stratégiu je Stouffer zo z = Φ⁻¹(1 − p / 2) so znamienkom t; stĺpec s ≥ 10 obchodmi v okne je filter
  zvolený po prvom výsledku.
"""
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from scipy import stats as S

repo = Path(sys.argv[1]); sys.path.insert(0, str(repo))
from tradebot.core import rolls as R  # noqa: E402
from tradebot.core.config import load_profile  # noqa: E402

rows = {}
for line in Path(sys.argv[2]).read_text(encoding="utf-8").splitlines():
    if "|" not in line or line.startswith("#"):
        continue
    head, res = line.split("|", 1)
    k, m, s = head.split()
    rows[(k, m, s)] = res.split()[0]


def run(rid):
    d = repo / "tester" / "runs" / rid
    return (json.loads((d / "trades.json").read_text(encoding="utf-8")),
            json.loads((d / "run.json").read_text(encoding="utf-8"))["settings"])


def cancelled(rid):
    m = re.search(r"zrusenych vstupov na prvom bare noveho kontraktu (\d+)",
                  (repo / "tester" / "runs" / rid / "log.txt").read_text(encoding="utf-8"))
    return int(m.group(1)) if m else 0


def pf(ts):
    w = sum(t["profit_abs"] for t in ts if t["profit_abs"] > 0)
    lo = -sum(t["profit_abs"] for t in ts if t["profit_abs"] < 0)
    return w / lo if lo else float("inf")


def ms(s):
    return int(datetime.fromisoformat(s).timestamp() * 1000)


def day_ms(text):
    return int(datetime.strptime(text, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def welch(a, b):
    """(t, df, p) alebo NaN, keď vzorka nestačí alebo je rozptyl nulový."""
    nan = (float("nan"),) * 3
    if len(a) < 2 or len(b) < 2:
        return nan
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a) / (len(a) - 1) / len(a)
    vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1) / len(b)
    if va + vb == 0:
        return nan
    t = (ma - mb) / math.sqrt(va + vb)
    df = (va + vb) ** 2 / ((va ** 2 / (len(a) - 1) if va else 0) + (vb ** 2 / (len(b) - 1) if vb else 0))
    return t, df, 2 * S.t.sf(abs(t), df)


def key(t):
    return (t["open_date"], t["is_short"])


def full(t):
    return (t["open_date"], t["is_short"], t["close_date"], t["amount"], round(t["profit_abs"], 2))


def f3(x):
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.3f}"


hdr = ("| stratégia | trh | rolov | obchody off / on / raw | PF off / on / raw | on v okne | PF v okne on / raw | "
       "PF on mimo | t (df), p | zrušené | presne | off bez páru |")
out = [hdr, "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
total = {"pairs": 0, "pf_up": 0, "pf_down": 0}
per_k: dict[str, list[tuple[float, int]]] = {}
zero: list[str] = []
for (k, m, s), rid_off in sorted(rows.items()):
    if s != "off" or (k, m, "on") not in rows:
        continue
    off, st = run(rid_off)
    on = run(rows[(k, m, "on")])[0]
    raw = run(rows[(k, m, "raw")])[0] if (k, m, "raw") in rows else None
    cfg, inst = load_profile(f"ZAKLAD_{m}", strategy=k, engine="multicharts")
    rl = R.load_rolls(inst)
    rng = R.blocked_ranges(rl)
    points = R.roll_points(rl)
    a, _, b = st["timerange"].partition("-")
    nroll = sum(1 for p, _j in points if day_ms(a) <= p < day_ms(b))
    if not off and not on:
        zero.append(f"{k} {m}")
    on_in = [t for t in on if R.in_blocked(rng, ms(t["open_date"]))]
    on_out = [t for t in on if not R.in_blocked(rng, ms(t["open_date"]))]
    raw_in = [t for t in raw if R.in_blocked(rng, ms(t["open_date"]))] if raw is not None else None
    full_off = {full(t) for t in off}
    keys_on = {key(t) for t in on}
    exact = sum(1 for t in on_out if full(t) in full_off)
    lost = sum(1 for t in off if key(t) not in keys_on)
    fb = cancelled(rows[(k, m, "on")])
    tv, df, p = welch([t["profit_abs"] for t in on_in], [t["profit_abs"] for t in on_out])
    if not math.isnan(p):
        per_k.setdefault(k, []).append((math.copysign(S.norm.isf(p / 2), tv), len(on_in)))
    if off and on:
        total["pairs"] += 1
        total["pf_up"] += pf(on) > pf(off)
        total["pf_down"] += pf(on) < pf(off)
    tcol = "—" if math.isnan(tv) else f"{tv:+.2f} ({df:.0f}), {p:.3f}"
    raw_n = "—" if raw is None else str(len(raw))
    out.append(
        f"| {k} | {m} | {nroll} | {len(off)} / {len(on)} / {raw_n} | {f3(pf(off))} / {f3(pf(on))} / "
        f"{f3(pf(raw)) if raw is not None else '—'} | {len(on_in)} ({100 * len(on_in) / max(1, len(on)):.1f} %) | "
        f"{f3(pf(on_in))} / {f3(pf(raw_in)) if raw_in is not None else '—'} | {f3(pf(on_out))} | {tcol} | {fb} | "
        f"{100 * exact / max(1, len(on_out)):.2f} % | {lost} |")
    out.append(f"<!-- {k} {m}: off {rid_off}, on {rows[(k, m, 'on')]}"
               + (f", raw {rows[(k, m, 'raw')]}" if raw is not None else "") + " -->")
out.append("")
out.append(f"Párov s obchodmi {total['pairs']}: PF on > off v {total['pf_up']}, PF on < off v {total['pf_down']}, "
           f"rovnaké v {total['pairs'] - total['pf_up'] - total['pf_down']}.")
out.append("")
out.append("| stratégia | trhov s p | spolu z (Stouffer) | v okne horšie / lepšie | trhov s ≥ 10 v okne | spolu z z nich |")
out.append("|---|---:|---:|---|---:|---:|")
for k, zn in sorted(per_k.items()):
    zs = [z for z, _n in zn]
    big = [z for z, n in zn if n >= 10]
    zb = f"{sum(big) / math.sqrt(len(big)):+.2f}" if big else "—"
    out.append(f"| {k} | {len(zs)} | {sum(zs) / math.sqrt(len(zs)):+.2f} | {sum(z < 0 for z in zs)} / "
               f"{sum(z > 0 for z in zs)} | {len(big)} | {zb} |")
out.append("")
out.append(f"Bez obchodov v oboch behoch: {', '.join(zero) or 'žiadna dvojica'}.")
print("\n".join(out))
