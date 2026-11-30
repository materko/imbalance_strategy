"""Audit stratégií na stránke výsledkov — triedy A / B / C podľa stavu SMERNICE V2 (A = ✅, B = 🟡) a najlepší trh.

gldash.compute → data["audit"] (karta Audit na stránke); `python glaudit.py` zapíše aj Markdown z dash/dashboard_data.json."""
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path("/Users/martin/IBS/.nightsearch")
MK = {"NASDAQ": "Nasdaq (MNQ)", "SP 500": "S&P 500 (ES)", "GOLD": "Zlato (MGC)", "EURUSD": "EUR/USD (6E)"}
FAMILY = {"wpr": "Williams %R", "orb15": "ORB 15/5", "ivb": "IVB", "sigma": "Sigma Breakout", "lliq": "London IFVG",
          "nqprec": "NQ Precision", "flashorb": "Flash ORB", "tmr": "T-Mean Reversion", "ibsentry": "IBS Entry Zone",
          "nyva": "NY VA Breakout"}


def fam(key: str) -> str | None:
    for f in sorted(FAMILY, key=len, reverse=True):
        if key.startswith(f) and key[len(f):] in ("", "es", "mgc"):
            return f
    return None


SORTINO_MIN = 2.0          # brána V2 pre Sortino (WF OOS / trezor) — berie sa z `_robust` (v2 pohľad), nepočíta sa tu
#: SMERNICA V2 (B4, 29. 11. 2026, U10.5): trieda A = stav ✅ V2, B = 🟡, C = ostatné. Pravidlá „odložený rok PF ≥ 1,4“,
#: „najhorší rok ladenia ≥ 1,2“ a Sortino z obchodov 10/2021–9/2026 (in-sample) sú zrušené.
CLASS_OF = {"✅": "A", "🟡": "B"}


def csharp_keys() -> set:
    """Kľúče stratégií, ktoré majú C# jadro (vlastné alebo port `<kľúč>net` / `<kľúč>neteod`)."""
    sys.path.insert(0, "/Users/martin/IBS")
    from tradebot.strategies import STRATEGIES
    cs = {k for k, s in STRATEGIES.items() if s.csharp_dir}
    return cs | {k for k in STRATEGIES if k + "net" in cs or k + "neteod" in cs}


def compute(d: dict, DATE: str) -> dict:
    """Audit z dát stránky (dashboard_data.json)."""
    CS = csharp_keys()
    LIVE = {i.get("strategy") for i in (d.get("live") or {}).get("instances", [])} | \
           {i.get("engine") for i in (d.get("live") or {}).get("instances", [])}
    rows = []
    for s in d["strategies"]:
        if s.get("no_audit"):         # nová stratégia mimo smernice (napr. MTK RANGE) — audit ju nehodnotí
            continue
        b = s["settings"][0]           # gldash už zoradil podľa stavu V2 → PF po haircute → PF na L
        v2 = b.get("v2") or {}
        stav = v2.get("stav")
        n = s.get("nas100") or {}
        ys = (b.get("is") or {}).get("years") or {}
        worst = min((x for x in ys.values() if x is not None), default=None)
        cls = CLASS_OF.get(stav or "", "C")
        why = [] if cls == "A" else [f"stav V2 {stav or '—'}" + (f" ({v2.get('stav_reason')})" if v2.get("stav_reason") else "")]
        if s.get("exception"):
            why.append("výnimka z počtu obchodov (schválil používateľ)")
        rows.append(dict(key=s["key"], name=s["name"], market=s["market"], cls=cls, why=why, stav=stav,
                         pf_live=v2.get("pf_live"), passed=sum(1 for x in s["settings"] if (x.get("v2") or {}).get("stav") == "✅"),
                         settings=len(s["settings"]), is_pf=(b.get("is") or {}).get("pf"), worst=worst,
                         year_a=(b.get("oos") or {}).get("pf"),      # rok A — LEN kontrola, do triedy ani poradia nejde
                         tpy=(b.get("is") or {}).get("trades_per_year"),
                         wr=(b.get("is") or {}).get("winrate"), dd=(b.get("is") or {}).get("maxdd"),
                         other=f"{n.get('market', '–')} PF {n.get('pf', '–')} ({n.get('years_pos', '–')}/5)" if n else "–",
                         live=s["key"] in LIVE or (s["key"] + "net") in LIVE, family=fam(s["key"]),
                         sortino=v2.get("sortino"), csharp=s["key"] in CS))
        rows[-1]["sortino_ok"] = cls == "A"

    order = {"A": 0, "B": 1, "C": 2}
    rank = lambda x: (order[x["cls"]], -(x["pf_live"] or 0), -(x["is_pf"] or 0))   # noqa: E731 — nikdy rok A
    rows.sort(key=rank)

    # najlepší trh rodiny: trieda, PF po haircute, PF na L (rok A nie)
    best_market = {}
    by_fam = defaultdict(list)
    for x in rows:
        if x["family"]:
            by_fam[x["family"]].append(x)
    for f, xs in by_fam.items():
        xs = sorted(xs, key=rank)
        best_market[f] = dict(name=FAMILY[f], best=xs[0]["market"], ranking=[(x["market"], x["cls"], x["pf_live"]) for x in xs])

    audit = dict(date=DATE, rows=rows, families=best_market, sortino_min=SORTINO_MIN,
                 rules={"A": "Stav ✅ podľa SMERNICE V2 (všetky brány, trezor, podpis používateľa). Na forward test / live.",
                        "B": "Stav 🟡 podľa SMERNICE V2 — brány L a WF prešli, trezor alebo podpis chýba. Nie na live.",
                        "C": "Ostatné stavy (⏳ ⚠ ❌ alebo nezmerané „—“). Nie na live."})
    return audit


def write_webapp(audit: dict) -> None:
    """tester/audit.json pre webapp (paths.STRATEGY_AUDIT): trieda (= stav V2), stav, Sortino z `_robust` (WF/trezor, nie
    in-sample) a či má C# jadro."""
    sys.path.insert(0, "/Users/martin/IBS")
    from tradebot.core.paths import STRATEGY_AUDIT
    out = {"date": audit["date"], "sortino_min": audit["sortino_min"], "rules": audit["rules"],
           "strategies": {r["key"]: {k: r[k] for k in ("cls", "stav", "pf_live", "sortino", "sortino_ok", "csharp", "why", "name", "market")}
                          for r in audit["rows"]}}
    STRATEGY_AUDIT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_md(audit: dict, repo: bool = False) -> str:
    """Markdown auditu do iCloudu (TYZDEN-2026-11) a do repa (docs/audity)."""
    DATE, rows, best_market = audit["date"], audit["rows"], audit["families"]

    f2 = lambda v: "–" if v is None else f"{v:.2f}".replace(".", ",")  # noqa: E731
    L = [f"# Audit stratégií na stránke výsledkov — {DATE}", "",
         "Bod 5 týždenného zadania (31. 10.–8. 11. 2026): stratégie zo stránky TradeBot výsledky roztriedené podľa toho, "
         "či fungujú (kroky smernice 4–9) a na aký trh sa najlepšie hodia. Čísla sú najlepšie nastavenie stratégie, "
         "1 kontrakt; SMERNICA V2: ladenie na L trhu, fill v2, trieda = stav V2; rok A je len kontrola (do triedy ani poradia nejde).", ""]
    for c, title in (("A", "A — funguje (forward test / live)"), ("B", "B — funguje s výhradou"), ("C", "C — nefunguje (zatiaľ)")):
        L += [f"## {title}", "", audit["rules"][c], "",
              "| stratégia | trh | stav V2 | PF po haircute | PF na L | najhorší rok L | rok A (kontrola) | obch/rok | WR | max DD $ | iný trh (krok 8) | live | prečo nie A |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for x in [r for r in rows if r["cls"] == c]:
            L.append(f"| {x['name']} (`{x['key']}`) | {MK.get(x['market'], x['market'])} | {x['stav'] or '—'} | {f2(x['pf_live'])} | "
                     f"{f2(x['is_pf'])} | {f2(x['worst'])} | {f2(x['year_a'])} | {x['tpy'] or '–'} | {round(x['wr'] or 0)} % | {round(x['dd'] or 0):,} | {x['other']} | "
                     f"{'● beží' if x['live'] else ''} | {'; '.join(x['why']) if c != 'A' else '–'} |".replace(",", " ", 0))
        L.append("")
    L += ["## Podľa trhu", ""]
    for m in ("NASDAQ", "SP 500", "GOLD", "EURUSD"):
        xs = [x for x in rows if x["market"] == m]
        if not xs:
            continue
        L.append(f"- **{MK[m]}:** " + ", ".join(f"{x['name']} ({x['cls']})" for x in xs))
    L += ["", "## Rovnaká logika na viacerých trhoch — kde sa hodí najlepšie", "",
          "| stratégia | najlepší trh | poradie (trh · trieda · PF po haircute) |", "|---|---|---|"]
    for f, v in sorted(best_market.items(), key=lambda kv: kv[1]["name"]):
        L.append(f"| {v['name']} | {MK.get(v['best'], v['best'])} | " +
                 " · ".join(f"{MK.get(m, m)} {c} {f2(p)}" for m, c, p in v["ranking"]) + " |")
    L += ["", "## Poznámky", "",
          "- Trieda = stav SMERNICE V2 (DSR, PBO, haircut, WF, trezor). Nezmerané nastavenie má stav „—“ a je v triede C.",
          "- Pred live: forward test 4–8 týždňov (krok 10) aj pre triedu A.", ""]
    md = "\n".join(L)
    (Path("/Users/martin/Library/Mobile Documents/com~apple~CloudDocs/TYZDEN-2026-11") / f"AUDIT_{DATE}.md").write_text(md, encoding="utf-8")
    if repo:
        (Path("/Users/martin/IBS/docs/audity") / f"AUDIT_strategie_{DATE}.md").write_text(md, encoding="utf-8")
    return md


if __name__ == "__main__":
    a = compute(json.loads((ROOT / "dash/dashboard_data.json").read_text()), sys.argv[1] if len(sys.argv) > 1 else time.strftime("%Y-%m-%d"))
    write_webapp(a)
    print(write_md(a, repo=True))
