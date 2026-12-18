"""Natívny C# backtest (`tradebot/core/ports/csharp/TradeBot.Backtest`) proti Python emulátoru MultiCharts — obchod po obchode.

    python -m tester.compare.csharp_backtest --strategy orbnet --instrument nas100_dukascopy \
        --timeframe 3m --from 2022-01-01 --to 2022-04-01
    python -m tester.compare.csharp_backtest --strategy ibsnet --profile golden_binance_btcusdt_3m \
        --instrument btcusdt_binance --from 2021-06-01 --to 2021-08-01 --set maxDailyWins=2

Obe strany dostanú ten istý profil a ten istý 1m súbor (`tester.engines.one_minute_file`).
Python ide cestou webapp (`emulate` s C# enginom cez most), C# číta feather sám, skladá TF,
seeduje predhistóriu a emuluje brokera bez Pythonu. Zhoda znamená rovnaké obchody na bit:
order, smer, množstvo, vstup a výstup (cena aj minúta), SL/TP, dôvod, extrémy.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from tradebot.core import load_profile
from tradebot.core.candles import timeframe_minutes
from tradebot.core.types import INSTRUMENTS, Direction, InstrumentSpec
from tradebot.strategies import get_spec

from .. import engines

__all__ = ["instrument_json", "run_python", "run_csharp", "compare_trades", "main"]

#: Polia obchodu, ktoré sa porovnávajú na rovnosť (názvy z JSON C# strany).
FIELDS = ("order_id", "dir", "qty", "entry", "open_ms", "stop_initial", "take_profit", "market",
          "stop_last", "exit", "close_ms", "reason", "max_price", "min_price")


def instrument_json(inst: InstrumentSpec, fill: Any = None, blocked: Any = None) -> str:
    """Ten istý JSON inštrumentu ako `tester.native.instrument_json` (s `fill` aj fill v2, `blocked` = rolovanie)."""
    from ..native import instrument_json as native_json

    return native_json(inst, fill, blocked)


def _cfg(strategy: str, profile: str | None, sets: dict[str, Any]):
    spec = get_spec(strategy)
    cfg, _ = load_profile(profile or spec.default_profile, strategy=spec.key, engine=engines.MULTICHARTS)
    if sets:
        cfg = type(cfg).from_dict({**cfg.to_dict(), **sets})
    return spec, cfg


def _blocked(blocked: Any, spec, cfg, inst: InstrumentSpec) -> list:
    """Okná rolovania pre obe strany rovnako: None = `skip_roll` auto (ako webapp a `NativeRunner`), `[]` = vypnuté."""
    if blocked is not None:
        return list(blocked)
    from tradebot.core.rolls import resolve

    return resolve("auto", spec.key, inst, cfg)


def _market(inst: InstrumentSpec) -> str | None:
    """Trh §1 inštrumentu (aj kópie cez `dataclasses.replace` podľa symbolu); None = trh mimo §1."""
    from tester import register as rg
    from tradebot.core.types import INSTRUMENTS

    key = next((k for k, v in INSTRUMENTS.items() if v is inst or v == inst), None)
    return (rg.market_of_instrument(key) if key else None) or rg.market_of(inst.symbol)


def _check_window(inst: InstrumentSpec, from_ms: int | None, to_ms: int | None) -> str | None:
    """Trh §1: okno [from_ms, to_ms) musí ležať v L, inak `RegisterError` pred čítaním dát (SMERNICA V2 §1).

    - Záporná hodnota je v C# „bez hranice“, preto sa odmietne ako chýbajúce okno; okno musí mať from < to.
    - Predhistóriu chráni `_l_rows`: riadky trezoru B a roku A sa do behu nedostanú. Vráti trh (alebo None)."""
    from tester import register as rg

    market = _market(inst)
    if market is None:
        return None
    if from_ms is None or to_ms is None or from_ms < 0 or to_ms <= from_ms:
        raise rg.RegisterError(f"backtest na {market} potrebuje --from < --to v L ({rg.l_timerange(market)})")

    def day(ms: int, up: bool) -> str:
        d = datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
        if up and (d.hour or d.minute or d.second or d.microsecond):
            d = d + timedelta(days=1)
        return d.strftime("%Y%m%d")

    tr = f"{day(from_ms, False)}-{day(to_ms, True)}"
    bad = [z for z in rg.zones(tr, market) if z not in ("L", "mimo")]
    if bad:
        raise rg.RegisterError(f"backtest {tr} na {market} siaha mimo L ({', '.join(bad)}); "
                               f"L {market} je {rg.l_timerange(market)} (SMERNICA V2 §1)")
    return market


def _l_rows(m1, market: str | None):
    """1m riadky, ktoré beh smie čítať (ako `csharp_parity._allowed_ms`): bez trezoru B, roku A a C, aj v predhistórii."""
    import pandas as pd

    from .csharp_parity import _allowed_ms

    if market is None:
        return m1
    lo, hi = _allowed_ms(market)
    ms = (pd.to_datetime(m1["date"], utc=True) - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1)
    return m1[(ms >= lo) & (ms < hi)].reset_index(drop=True)


def run_python(strategy: str, profile: str | None, inst: InstrumentSpec, tf: int, from_ms: int | None,
               to_ms: int | None, fee: float, sets: dict[str, Any] | None = None, fill: Any = None,
               blocked: Any = None, meta: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Python emulátor (cesta webapp `run_multicharts`) — obchody v tvare C# JSON. `meta` (dict) dostane počty
    `rejected`, `limit_as_market`, `roll_windows`, `ambiguous` ako v JSON C#."""
    import pandas as pd

    from tradebot.adapters.multicharts.emulator import emulate

    market = _check_window(inst, from_ms, to_ms)
    spec, cfg = _cfg(strategy, profile, sets or {})
    m1 = _l_rows(pd.read_feather(engines.one_minute_file(inst)), market)
    result, _runner = emulate(cfg, inst, m1, tf, from_ms=from_ms, to_ms=to_ms, fee=fee, spec=spec, fill=fill,
                              blocked=_blocked(blocked, spec, cfg, inst))
    if meta is not None:
        meta.update(rejected=result.rejected, limit_as_market=result.limit_as_market,
                    roll_windows=result.roll_windows, ambiguous=result.ambiguous,
                    rejected_windows=result.rejected_windows)
    return [{
        "order_id": t.order_id, "dir": 1 if t.direction is Direction.LONG else -1, "qty": t.qty,
        "entry": t.entry, "open_ms": t.open_ms, "stop_initial": t.stop_initial, "take_profit": t.take_profit,
        "market": t.market, "stop_last": t.stop_last, "exit": t.exit, "close_ms": t.close_ms,
        "reason": t.reason, "max_price": t.max_price, "min_price": t.min_price,
        **({"fee_open": t.fee_open} if t.fee_open is not None else {}),
        **({"fee_close": t.fee_close} if t.fee_close is not None else {}),
        **({"extra_cost": t.extra_cost} if t.extra_cost else {}),
    } for t in result.trades]


def run_csharp(strategy: str, profile: str | None, inst: InstrumentSpec, tf: int, from_ms: int | None,
               to_ms: int | None, fee: float, sets: dict[str, Any] | None = None, fill: Any = None,
               blocked: Any = None) -> dict[str, Any]:
    """Natívny C# backtest — `NativeBacktest.RunFileJson`."""
    from tradebot.adapters.csharp import bridge

    market = _check_window(inst, from_ms, to_ms)
    bridge._load_clr()
    from TradeBot.Backtest import NativeBacktest

    spec, cfg = _cfg(strategy, profile, sets or {})
    key = getattr(spec.engine_factory, "csharp_key", None)
    if key is None:
        raise SystemExit(f"{strategy}: stratégia nemá C# jadro")
    if fill is not None:   # ako `emulate` a `NativeRunner`: test s fill v2 má riziko natvrdo (`TEST_RISK_DOLLAR`, §17)
        from tradebot.core.entry_sizing import test_risk_config

        cfg = test_risk_config(cfg)
    path = str(engines.one_minute_file(inst))
    if market is not None:
        from .csharp_parity import _allowed_ms

        if _allowed_ms(market)[0] > 0:   # trezor B pred L (ES, MGC): predhistória by ho čítala, C# dostane len L
            path = str(_l_file(Path(path), market))
    raw = NativeBacktest.RunFileJson(key, json.dumps(cfg.to_dict()),
                                     instrument_json(inst, fill, _blocked(blocked, spec, cfg, inst)), path, int(tf),
                                     -1 if from_ms is None else int(from_ms), -1 if to_ms is None else int(to_ms),
                                     float(fee))
    return json.loads(raw)


#: verzia obsahu súboru `_l_file` (zvýš pri zmene `_l_rows`)
L_FILE_VERSION = 1


def _l_file(src: Path, market: str) -> Path:
    """Súbor 1m len s riadkami L v dočasnom adresári; meno nesie zdroj (cesta, veľkosť, čas zmeny) aj hranice L.

    - Ten istý zdroj a L dajú tú istú cestu, takže cache C# (`NativeBacktest.LoadM1`, kľúč = cesta) sa znova použije.
    - Zmenený zdroj, L alebo `L_FILE_VERSION` dá novú cestu; staré súbory toho zdroja sa zmažú.
    - Súbežný beh, ktorý súbor práve číta, zápis nezastaví: hotový súbor druhého procesu platí."""
    import hashlib
    import os
    import tempfile
    import time as _time

    import pandas as pd

    from .csharp_parity import _allowed_ms

    st = src.stat()
    lo, hi = _allowed_ms(market)
    where = hashlib.sha1(str(src.resolve()).encode("utf-8")).hexdigest()[:8]   # iný klon = iný súbor
    stem = f"tradebot_l{L_FILE_VERSION}_{market}_{src.stem}_{where}"
    out = Path(tempfile.gettempdir()) / f"{stem}_{st.st_size}_{st.st_mtime_ns}_{lo}_{hi}.feather"
    if out.exists():
        return out
    tmp = out.with_name(f"{out.stem}.{os.getpid()}.tmp")
    try:
        _l_rows(pd.read_feather(src), market).to_feather(tmp)
        os.replace(tmp, out)             # atomicky: súbežný beh vidí celý súbor alebo žiadny
    except PermissionError:              # Windows: `out` práve číta iný proces, jeho obsah je ten istý
        if not out.exists():
            raise
    finally:
        tmp.unlink(missing_ok=True)
    for old in out.parent.glob(f"{stem}_*"):
        try:                             # súbor iného procesu môže zmiznúť alebo byť otvorený (Windows)
            stale_tmp = old.suffix == ".tmp" and _time.time() - old.stat().st_mtime > 3600
            if old != out and (old.suffix == ".feather" or stale_tmp):
                old.unlink()
        except OSError:
            pass
    return out


def compare_trades(py: list[dict[str, Any]], cs: list[dict[str, Any]]) -> list[str]:
    """Rozdiely ako vety (prázdny zoznam = zhoda). Po prvom rozchode sa ďalej neporovnáva."""
    out: list[str] = []
    for i, (a, b) in enumerate(zip(py, cs)):
        diff = [f"{k}: python={a.get(k)!r} csharp={b.get(k)!r}" for k in FIELDS if a.get(k) != b.get(k)]
        if diff:
            when = datetime.fromtimestamp(a["open_ms"] / 1000, tz=timezone.utc).isoformat()
            out.append(f"obchod {i} ({a['order_id']} {when}): " + "; ".join(diff))
            return out
    if len(py) != len(cs):
        out.append(f"počet obchodov: python={len(py)} csharp={len(cs)}")
    return out


def _ms(day: str | None) -> int | None:
    if not day:
        return None
    return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strategy", required=True)
    ap.add_argument("--profile")
    ap.add_argument("--instrument", required=True, help="kľúč z tradebot.core.types.INSTRUMENTS")
    ap.add_argument("--timeframe", help="default = TF stratégie")
    ap.add_argument("--from", dest="from_day")
    ap.add_argument("--to", dest="to_day")
    ap.add_argument("--fee", type=float, default=0.0)
    ap.add_argument("--set", action="append", default=[], metavar="POLE=HODNOTA")
    a = ap.parse_args(argv)

    sets = {k: json.loads(v) if v[:1] in "[{0123456789-tfn\"" else v
            for k, v in (s.split("=", 1) for s in a.set)}
    spec = get_spec(a.strategy)
    tf = timeframe_minutes(a.timeframe or spec.default_timeframe)
    inst = INSTRUMENTS[a.instrument]
    args = (a.strategy, a.profile, inst, tf, _ms(a.from_day), _ms(a.to_day), a.fee, sets)

    from tester import register as rg

    t0 = time.perf_counter()
    try:
        py = run_python(*args)
    except rg.RegisterError as e:
        print(f"chyba: {e}", file=sys.stderr)
        return 2
    t1 = time.perf_counter()
    cs = run_csharp(*args)
    t2 = time.perf_counter()
    print(cs["log"])
    print(f"python emulator: {len(py)} obchodov za {t1 - t0:.1f} s; C# natívne: {len(cs['trades'])} obchodov "
          f"za {t2 - t1:.1f} s ({cs['bars']} barov)")
    diff = compare_trades(py, cs["trades"])
    for line in diff:
        print("ROZDIEL", line)
    if not diff:
        print("ZHODA: obchody sú bit po bite rovnaké")
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
