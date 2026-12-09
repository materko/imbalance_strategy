"""Tabuľka stratégií v README (trh × typ + LIVE) — vyrobená z registry, nie písaná ručne.

    python -m tradebot.strategies.tables            # prepíše blok v README.md
    python -m tradebot.strategies.tables --check    # len povie, či README sedí (exit 1, keď nie)

Blok je medzi značkami `<!-- strategie:start -->` a `<!-- strategie:end -->`. Zaradenie berie zo `SPEC` stratégie
(`web_market`, `style`); C# port (`csharp_dir`) ide do stĺpca LIVE trhu svojej predlohy — rovnako ako výber stratégie
vo webapp. Nová stratégia README nemení: tabuľku obnoví vývojár alebo zlúčenie vetvy testera (8. 12. 2026).
"""

from __future__ import annotations

import argparse
import sys

from ..core.paths import REPO
from . import STRATEGIES
from .base import STYLES, WEB_MARKETS, StrategySpec

README = REPO / "README.md"
START = "<!-- strategie:start -->"
END = "<!-- strategie:end -->"

#: Popis riadku trhu v README (čím sa obchoduje).
MARKET_LABELS = {
    "NASDAQ": "**NASDAQ** (MNQ, NAS100)",
    "ZLATO": "**ZLATO** (MGC)",
    "S&P 500": "**S&P 500** (ES)",
    "DOW": "**DOW** (MYM)",
    "BTC": "**BTC** (BTCUSDT.P)",
    "EURUSD": "**EURUSD** (6E)",
}


def classify(spec: StrategySpec) -> tuple[str | None, str | None]:
    """(trh, typ) ako vo webapp: C# port → (trh predlohy, "LIVE"), nezaradená → (None, None)."""
    if spec.csharp_dir is not None:
        base = STRATEGIES.get(spec.base_key or spec.key)
        return ((base.web_market if base else None) or "NASDAQ", "LIVE")
    return (spec.web_market, spec.style if spec.web_market else None)


def render() -> str:
    cols = [*STYLES, "LIVE"]
    cells: dict[tuple[str, str], list[str]] = {}
    other: list[str] = []
    for key, spec in STRATEGIES.items():
        market, style = classify(spec)
        if market is None or style is None:
            other.append(key)
            continue
        cells.setdefault((market, style), []).append(key)
    head = ["trh", *(c.lower() for c in STYLES), "**LIVE** (C# jadro → NT8, MT5)"]
    lines = [
        START,
        f"V registry je **{len(STRATEGIES)} stratégií** (vrátane C# prepisov a ich EOD kópií pre prop účty).",
        "",
        "| " + " | ".join(head) + " |",
        "|" + "---|" * len(head),
    ]
    for market in WEB_MARKETS:
        row = [" ".join(f"`{k}`" for k in sorted(cells.get((market, c), []))) or "—" for c in cols]
        lines.append(f"| {MARKET_LABELS.get(market, market)} | " + " | ".join(row) + " |")
    if other:
        lines += ["", "Mimo trhov (OSTATNÉ): " + " ".join(f"`{k}`" for k in sorted(other)) + "."]
    lines.append(END)
    return "\n".join(lines)


def apply(text: str) -> str:
    a, b = text.find(START), text.find(END)
    if a < 0 or b < a:
        raise SystemExit(f"README.md nemá značky {START} … {END}")
    return text[:a] + render() + text[b + len(END):]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="nič nepíš, len povedz, či README sedí s registry")
    args = ap.parse_args(argv)
    text = README.read_bytes().decode("utf-8")
    new = apply(text)
    if args.check:
        if new != text:
            print("README.md: tabuľka stratégií nesedí s registry — spusti python -m tradebot.strategies.tables")
            return 1
        print("README.md: tabuľka stratégií sedí")
        return 0
    if new != text:
        README.write_bytes(new.encode("utf-8"))
        print(f"README.md: tabuľka stratégií obnovená ({len(STRATEGIES)} stratégií)")
    else:
        print("README.md: bez zmeny")
    return 0


if __name__ == "__main__":
    sys.exit(main())
