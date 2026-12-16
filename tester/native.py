"""Natívne behy C# stratégií na emulátore MultiCharts — pracovné procesy, súhrn ako história, behy bez histórie.

Jedno miesto pre všetko, čo počíta emulátor MultiCharts v C# (`tradebot/core/ports/csharp/TradeBot.Backtest`) namiesto
Python emulátora:

* `POOL` — pracovné procesy `TradeBot.Host.exe` (op `backtest`) zdieľané celým procesom (hyperopt,
  body sweepu/matice/okolia vo fronte webapp, `/api/native/backtests`). Každý proces drží 1m dáta
  a pripravené bary medzi behmi; procesy, nie vlákna, lebo .NET v procese Pythonu má len workstation GC
  a ten pri každom zbere zastaví všetky vlákna naraz.
* `NativeRunner` — dávka configov jednej stratégie na jednom trhu a TF, na jednom alebo viacerých oknách.
* `summary_of` / `record_of` — súhrn behu z obchodov C# tými istými funkciami ako Python emulátor
  (`rows_from_trades`, `summary_money`, `summarize`), takže čísla sa nemôžu rozísť s históriou.
* `run_record` — beh vo fronte webapp natívne (bod celku aj obyčajný beh do histórie — ten bez kresieb,
  graf sa dopočíta pri prvom otvorení cez `tester.webapp.replay`); `can_run` povie, kedy smie.

Zhodu obchodov s Python emulátorom stráži `tester/tests/test_csharp_backtest.py`, súhrnov
`tester/tests/test_native_hyperopt.py`.
"""

from __future__ import annotations

import atexit
import json
import os
import threading
import time
from dataclasses import fields
from datetime import datetime, timezone
from typing import Any, Callable, Iterable

from tradebot.adapters.multicharts.emulator import (EmulationResult, EmuTrade, rows_from_trades, skipped_risk_keys,
                                                    summarize)
from tradebot.core.money import summary_money
from tradebot.core.types import Direction, InstrumentSpec
from tradebot.strategies import get_spec

from . import engines

__all__ = ["POOL", "WorkerPool", "NativeRunner", "csharp_key", "window_ms", "window_days",
           "summary_of", "emulation_of", "can_run", "run_record", "instrument_json"]

#: Pracovný proces, ktorý toľko sekúnd nič nepočítal, sa pri ďalšom požičaní zavrie (drží stovky MB dát).
IDLE_SECONDS = 600


def csharp_key(strategy: str) -> str | None:
    """Kľúč C# jadra stratégie (`[TradeBotEngine("…")]`), alebo None, keď jadro v C# nemá."""
    return getattr(get_spec(strategy).engine_factory, "csharp_key", None)


def instrument_json(inst: InstrumentSpec, fill: Any = None, blocked: Any = None, roll_points: Any = None) -> str:
    """Ten istý JSON inštrumentu, aký dostáva C# engine cez most (`CSharpEngine._open`); s `fill`
    (`tradebot.core.fill.FillModel`) aj kľúč `fill` pre fill v2 natívneho emulátora. `roll_points`
    (`tradebot.core.rolls.roll_points`, `--roll-adjust on`, U5.2) ide ako `[od_ms, bity skoku v hex]` — presne na bit."""
    d = {
        "symbol": inst.symbol, "venue": inst.venue, "tick_size": inst.tick_size,
        "point_value": inst.point_value, "qty_step": inst.qty_step, "min_qty": inst.min_qty,
        "has_real_volume": inst.has_real_volume,
    }
    if fill is not None:
        d["fill"] = fill.to_dict()
    if blocked:
        d["blocked"] = [[int(a), int(b)] for a, b in blocked]
    if roll_points:
        import struct

        d["roll_points"] = [[int(a), struct.pack(">d", float(j)).hex()] for a, j in roll_points]
    return json.dumps(d)


def _inst_key(inst: InstrumentSpec) -> str:
    """Kľúč `INSTRUMENTS` pre inštrument (tabuľka fill v2 je podľa kľúča)."""
    from tradebot.core.types import INSTRUMENTS

    for k, v in INSTRUMENTS.items():
        if v is inst:
            return k
    for k, v in INSTRUMENTS.items():
        if v == inst:
            return k
    return ""


def window_ms(timerange: str) -> tuple[int, int]:
    """`YYYYMMDD-YYYYMMDD` -> (od, do) v ms UTC; prázdna strana = -1 (bez hranice, ako v C#)."""
    a, _, b = (timerange or "").partition("-")

    def ms(text: str) -> int:
        if not text:
            return -1
        return int(datetime.strptime(text, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp() * 1000)
    return ms(a), ms(b)


def window_days(timerange: str) -> int:
    a, b = window_ms(timerange)
    return max((b - a) // 86_400_000, 1) if a >= 0 and b >= 0 else 365


# --------------------------------------------------------------------------- #
# pracovné procesy
# --------------------------------------------------------------------------- #


#: Najdlhší jeden príkaz pracovného procesu (celý backtest / dávka bodov), s; `TRADEBOT_NATIVE_TIMEOUT`.
CALL_TIMEOUT = float(os.environ.get("TRADEBOT_NATIVE_TIMEOUT") or 3600)


class _Worker:
    """Jeden pracovný proces `TradeBot.Host.exe` (op `backtest`) — vlastný GC, dáta si drží medzi behmi."""

    def __init__(self) -> None:
        import subprocess

        from tradebot.adapters.csharp.bridge import _host_command
        from tradebot.core.paths import CSHARP_BIN

        from tradebot.adapters.csharp.bridge import LineReader

        self.proc = subprocess.Popen(_host_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     cwd=str(CSHARP_BIN), encoding="utf-8", bufsize=1)
        self._reader = LineReader(self.proc.stdout)
        self.last_used = time.time()

    @property
    def alive(self) -> bool:
        return self.proc.poll() is None

    def call(self, request: dict[str, Any]) -> dict[str, Any]:
        assert self.proc.stdin is not None and self.proc.stdout is not None
        try:
            self.proc.stdin.write(json.dumps(request) + "\n")
            self.proc.stdin.flush()
            line = self._reader.readline(CALL_TIMEOUT)
        except OSError as exc:
            return {"error": f"pracovný proces C# neodpovedá: {exc}"}
        finally:
            self.last_used = time.time()
        if line is None:
            # uviaznutý (nekonečná slučka, OOM): zabiť - pool mŕtvy proces pri vrátení zahodí a beh
            # skončí chybou, nie „running" naveky (audit N-WEB-10)
            self.proc.kill()
            return {"error": f"pracovný proces C# neodpovedal do {CALL_TIMEOUT / 60:.0f} min - zabitý"}
        if not line:
            return {"error": f"pracovný proces C# skončil (kód {self.proc.poll()})"}
        return json.loads(line)

    def close(self) -> None:
        try:
            if self.alive and self.proc.stdin is not None:
                self.proc.stdin.write(json.dumps({"op": "quit"}) + "\n")
                self.proc.stdin.close()
            self.proc.wait(timeout=5)
        except Exception:  # noqa: BLE001 - zatvára sa na konci, nič sa už nezachráni
            self.proc.kill()


class PoolBusy(RuntimeError):
    """Pracovné procesy sa do časového limitu neuvoľnili (`WorkerPool.acquire(timeout=…)`)."""


class WorkerPool:
    """Pracovné procesy zdieľané procesom: kto potrebuje N, požičia si ich a vráti.

    Strop je počet jadier (alebo `TRADEBOT_NATIVE_WORKERS`); keď sú všetky požičané, ďalší čaká.
    Mŕtvy proces sa pri vrátení zahodí, dlho nečinný sa pri požičaní zavrie.
    """

    def __init__(self, limit: int | None = None) -> None:
        self.limit = limit or int(os.environ.get("TRADEBOT_NATIVE_WORKERS") or 0) or (os.cpu_count() or 1)
        self._idle: list[_Worker] = []
        self._busy = 0
        self._cv = threading.Condition()

    def acquire(self, n: int, timeout: float | None = None) -> list[_Worker]:
        """Aspoň jeden, najviac `n` procesov (podľa toho, koľko je voľných pod stropom).

        `timeout` (s) = ako dlho čakať, kým sa nejaký uvoľní; potom `PoolBusy`. Bez neho sa čaká bez konca —
        to chce hyperopt vo fronte, ale nie HTTP request (audit N-WEB-18)."""
        n = max(1, min(int(n), self.limit))
        koniec = None if timeout is None else time.monotonic() + max(0.0, float(timeout))
        with self._cv:
            while self._busy >= self.limit:
                if koniec is None:
                    self._cv.wait()
                    continue
                ostava = koniec - time.monotonic()
                if ostava <= 0:
                    raise PoolBusy(f"všetky pracovné procesy C# ({self.limit}) sú obsadené už {timeout:.0f} s")
                self._cv.wait(ostava)
            teraz = time.time()
            for w in [w for w in self._idle if teraz - w.last_used > IDLE_SECONDS]:
                self._idle.remove(w)
                w.close()
            pocet = min(n, self.limit - self._busy)
            out = [self._idle.pop() for _ in range(min(pocet, len(self._idle)))]
            self._busy += pocet
        try:
            while len(out) < pocet:
                out.append(_Worker())
        except Exception:
            self.release(out, failed=pocet - len(out))
            raise
        return out

    def release(self, workers: Iterable[_Worker], failed: int = 0) -> None:
        with self._cv:
            for w in workers:
                self._busy -= 1
                if w.alive:
                    self._idle.append(w)
            self._busy -= failed
            self._cv.notify_all()

    def stats(self) -> dict[str, int]:
        with self._cv:
            return {"limit": self.limit, "busy": self._busy, "idle": len(self._idle)}

    def close(self) -> None:
        with self._cv:
            idle, self._idle = self._idle, []
        for w in idle:
            w.close()


POOL = WorkerPool()
atexit.register(POOL.close)


# --------------------------------------------------------------------------- #
# dávky
# --------------------------------------------------------------------------- #


class NativeRunner:
    """Dávky backtestov jednej stratégie na jednom inštrumente a TF.

    `mode="processes"` (predvolené): pracovné procesy z `POOL`. `mode="threads"`: `NativeBacktest.RunBatchJson`
    v tomto procese cez pythonnet — bez štartu procesov, na pár behov a do testov (nad ~4 vláknami nezrýchľuje).
    """

    def __init__(self, strategy: str, inst: InstrumentSpec, timeframe: int, fee: float, threads: int = 0,
                 mode: str = "processes", pool: WorkerPool | None = None, fill: Any = "default",
                 skip_roll: str | None = "auto", roll_adjust: str | None = "off") -> None:
        self.spec = get_spec(strategy)
        self.key = csharp_key(strategy)
        if self.key is None:
            raise ValueError(f"{strategy}: stratégia nemá C# jadro — natívny beh nejde, použi Freqtrade alebo Python emulátor")
        if mode not in ("processes", "threads"):
            raise ValueError(f"neznámy režim {mode!r} (processes, threads)")
        self.inst = inst
        self.timeframe = int(timeframe)
        self.fee = float(fee)
        self.threads = int(threads)
        self.pool = pool or POOL
        #: Ako dlho smie `run_many` čakať na voľný pracovný proces (s); `None` = bez limitu. Nastavuje si
        #: ho volajúci, ktorý čakať nemôže (`/api/native/backtests`) — po limite letí `PoolBusy`.
        self.pool_timeout: float | None = None
        self.workers = self.threads if self.threads > 0 else self.pool.limit
        self.mode = mode
        self.m1_path = engines.one_minute_file(inst)
        if not self.m1_path.exists():
            raise FileNotFoundError(f"chýbajú 1m dáta {self.m1_path}")
        if isinstance(fill, str):
            # "default" = predvolený fill v2 (29. 11. 2026; nástroj bez parametrov v2 spadne na v1 s varovaním),
            # "v1" / "v2" výslovne; None alebo FillModel = presne to (None = v1)
            from tradebot.core.fill import resolve as _fill

            fill, _mode = _fill(None if fill == "default" else fill, _inst_key(inst))
        self.fill = fill
        self.fill_mode = "v2" if fill is not None else "v1"
        from tradebot.core.rolls import adjust_active, load_rolls, resolve as _rolls, roll_points

        self.skip_roll = skip_roll or "auto"
        #: back-adjust pomerom (`--roll-adjust on` a `StrategySpec.roll_adjusted`, U5.2): body rollov idú do C#
        self.roll_adjust = roll_adjust or "off"
        adjusted = self.adjusted = adjust_active(self.roll_adjust, self.spec.roll_adjusted)
        points = roll_points(load_rolls(inst)) if adjusted else []
        #: varovanie do logu behu: žiadosť `on` pri stratégii bez `roll_adjusted` beží ako off
        self.roll_warning = (f"POZOR: --roll-adjust on, ale {strategy} nemá roll_adjusted - beh ide bez back-adjustu (off)"
                             if self.roll_adjust == "on" and not adjusted else None)
        self.strategy = strategy
        self.blocked = _rolls(skip_roll, strategy, inst, adjusted=adjusted)
        self._inst_json = instrument_json(inst, fill, self.blocked, points)
        #: `auto` bez príznaku stratégie: okná rolovania podľa configu (filter špičky, denný HTF; 34_A A3)
        self._inst_json_roll: str | None = None
        if self.skip_roll == "auto" and not self.blocked:
            from tradebot.core.rolls import blocked_ranges

            okna = blocked_ranges(load_rolls(inst))
            self._roll_ranges = okna
            if okna:
                self._inst_json_roll = instrument_json(inst, fill, okna, points)
        self._native = None
        if mode == "threads":
            from tradebot.adapters.csharp import bridge

            bridge._load_clr()
            from TradeBot.Backtest import NativeBacktest

            self._native = NativeBacktest

    def _test_risk(self, cfg_json: str) -> str:
        from tradebot.core.entry_sizing import with_test_risk

        names = [f.name for f in fields(self.spec.config_cls)]
        d = json.loads(cfg_json)
        new = with_test_risk(d, names)
        return cfg_json if new == d else json.dumps(new)

    def _inst_for(self, cfg_json: str) -> str:
        """JSON inštrumentu pre config: s oknami rolovania, keď ich `auto` zapne až config."""
        if self._inst_json_roll is None:
            return self._inst_json
        from tradebot.strategies import _cfg_reads_daily_htf, _cfg_reads_prior_session

        try:
            cfg = self.spec.config_cls.from_dict(json.loads(cfg_json))
        except Exception:  # noqa: BLE001 - neplatný config ohlási C# sám
            return self._inst_json
        # pri back-adjuste (U5.2) ostanú okná len configu s HTF ≥ 1 deň (`rolls.resolve`)
        reads = _cfg_reads_daily_htf if self.adjusted else _cfg_reads_prior_session
        return self._inst_json_roll if reads(self.spec, cfg) else self._inst_json

    def run(self, configs: list[str], timerange: str) -> list[dict[str, Any]]:
        """Config JSON-y na jednom okne -> výsledky (`trades`, `bars`, …, alebo `error`) v tom istom poradí."""
        return self.run_many([(c, timerange) for c in configs])

    def run_many(self, tasks: list[tuple[str, str]]) -> list[dict[str, Any]]:
        """(config JSON, okno) -> výsledok; všetky naraz na pracovných procesoch (aj rôzne okná v jednej dávke)."""
        if not tasks:
            return []
        if self.fill is not None:   # test podľa smernice (fill v2): riziko na obchod natvrdo (`TEST_RISK_DOLLAR`)
            tasks = [(self._test_risk(c), t) for c, t in tasks]
        if self._native is not None:
            from System import Array, String

            out: list[dict[str, Any]] = [{}] * len(tasks)
            insts = [self._inst_for(c) for c, _t in tasks]
            for okno, ij in dict.fromkeys((t, insts[i]) for i, (_c, t) in enumerate(tasks)):
                a, b = window_ms(okno)
                idx = [i for i, (_c, t) in enumerate(tasks) if t == okno and insts[i] == ij]
                raw = self._native.RunBatchJson(self.key, Array[String]([tasks[i][0] for i in idx]), ij,
                                                str(self.m1_path), self.timeframe, a, b, self.fee, self.threads)
                for i, r in zip(idx, raw):
                    out[i] = json.loads(r)
            return out

        workers = self.pool.acquire(min(self.workers, len(tasks)), timeout=self.pool_timeout)
        out2: list[dict[str, Any] | None] = [None] * len(tasks)
        fronta = iter(range(len(tasks)))
        zamok = threading.Lock()

        def pracuj(w: _Worker) -> None:
            while True:
                with zamok:
                    i = next(fronta, None)
                if i is None:
                    return
                cfg, okno = tasks[i]
                a, b = window_ms(okno)
                out2[i] = w.call({"op": "backtest", "key": self.key, "config": cfg, "instrument": self._inst_for(cfg),
                                  "m1": str(self.m1_path), "tf": self.timeframe, "from": a, "to": b, "fee": self.fee})

        try:
            vlakna = [threading.Thread(target=pracuj, args=(w,), daemon=True) for w in workers]
            for t in vlakna:
                t.start()
            for t in vlakna:
                t.join()
        finally:
            self.pool.release(workers)
        return [r if r is not None else {"error": "beh sa nevykonal"} for r in out2]

    # spätná kompatibilita: runner mal kedysi vlastné procesy
    def close(self) -> None:
        pass

    def __enter__(self) -> "NativeRunner":
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()


# --------------------------------------------------------------------------- #
# súhrn
# --------------------------------------------------------------------------- #


def _trades(result: dict[str, Any]) -> list[EmuTrade]:
    return [EmuTrade(order_id=t["order_id"], direction=Direction.LONG if t["dir"] == 1 else Direction.SHORT,
                     qty=t["qty"], entry=t["entry"], open_ms=t["open_ms"], stop_initial=t["stop_initial"],
                     take_profit=t["take_profit"], market=t["market"], stop_last=t["stop_last"], exit=t["exit"],
                     close_ms=t["close_ms"], reason=t["reason"], max_price=t["max_price"], min_price=t["min_price"],
                     fee_open=t.get("fee_open"), fee_close=t.get("fee_close"), extra_cost=float(t.get("extra_cost") or 0.0))
            for t in result["trades"]]


def summary_of(result: dict[str, Any], inst: InstrumentSpec, fee: float, wallet: float) -> dict[str, Any] | None:
    """Peňažný súhrn behu z obchodov C# — `rows_from_trades` + `summary_money`, ako história emulátora."""
    if "error" in result:
        return None
    rows = rows_from_trades(_trades(result), inst, fee)
    return {**summary_money(rows, wallet),
            **skipped_risk_keys(int(result.get("skipped_risk") or 0), int(result.get("skipped_risk_orders") or 0),
                                len(rows))}


def emulation_of(result: dict[str, Any]) -> EmulationResult:
    """Výsledok C# v tvare Python emulátora (`emulate`) — pre `summarize` a `rows_from_trades`."""
    return EmulationResult(
        trades=_trades(result), bars=int(result["bars"]),
        first_ms=result["first_ms"] if result["bars"] else None, last_ms=result["last_ms"] if result["bars"] else None,
        first_close=result.get("first_close"), last_close=result.get("last_close"),
        ambiguous=int(result.get("ambiguous") or 0),
        daily_closes=[(int(d), float(c)) for d, c in result.get("daily") or []],
        rejected=int(result.get("rejected") or 0), limit_as_market=int(result.get("limit_as_market") or 0),
        roll_windows=int(result.get("roll_windows") or 0), rejected_windows=int(result.get("rejected_windows") or 0),
        roll_cancelled=int(result.get("roll_cancelled") or 0), skipped_risk=int(result.get("skipped_risk") or 0),
        skipped_risk_orders=int(result.get("skipped_risk_orders") or 0), roll_held=int(result.get("roll_held") or 0),
    )


def can_run(settings: dict[str, Any]) -> bool:
    """Smie beh vo fronte ísť natívne? Emulátor MultiCharts, stratégia s C# jadrom a bez AI vrstvy — bod celku
    aj obyčajný beh do histórie. Natívny emulátor kresby nerobí; obyčajnému behu ich dopočíta prepočet grafu
    (`tester.webapp.replay`), keď ho niekto otvorí. `TRADEBOT_NATIVE_BATCH=0` to vypne (pre porovnanie
    s Python emulátorom alebo keď treba kresby hneď pri behu)."""
    if os.environ.get("TRADEBOT_NATIVE_BATCH", "1") in ("0", "false", "no"):
        return False
    if settings.get("engine") != engines.MULTICHARTS:
        return False
    if (settings.get("ai") or {}).get("enabled"):
        return False
    try:
        return csharp_key(settings.get("strategy") or "ibs") is not None
    except KeyError:
        return False


def run_record(params: dict[str, Any], settings: dict[str, Any], profile: Any, *,
               log: Callable[[str], None] = lambda _s: None):
    """Beh vo fronte webapp natívne — `(súhrn, obchody, séria, None)` ako `results.run_multicharts`."""
    from tradebot.core import load_profile
    from tradebot.core.candles import timeframe_minutes
    from tradebot.core.types import INSTRUMENTS

    from .webapp.market import instrument_for_pair

    inst = INSTRUMENTS[instrument_for_pair(settings["pair"])]
    cfg, _ = load_profile(profile, engine=engines.MULTICHARTS)
    tf = settings.get("timeframe") or "3m"
    fee = float(settings.get("fee") or 0.0)
    from tradebot.core.fill import coverage_warning, resolve as fill_resolve

    fill, fill_mode = fill_resolve(settings.get("fill"), instrument_for_pair(settings["pair"]), log=log)
    runner = NativeRunner(settings.get("strategy") or "ibs", inst, timeframe_minutes(tf), fee, threads=1, fill=fill,
                          skip_roll=settings.get("skip_roll") or "auto", roll_adjust=settings.get("roll_adjust") or "off")
    log(f"$ natívny emulátor MultiCharts (C#) {inst.exchange_symbol} {tf} {settings['timerange']} (fill {fill_mode})")
    if runner.roll_warning:
        log(runner.roll_warning)
    varovanie = coverage_warning(fill, *window_ms(settings["timerange"]))
    if varovanie:
        log(varovanie)
    res = runner.run([json.dumps(cfg.to_dict())], settings["timerange"])[0]
    if "error" in res:
        raise RuntimeError(f"natívny beh zlyhal: {res['error']}")
    if res.get("log"):
        for line in str(res["log"]).splitlines():
            log(line)
    result = emulation_of(res)
    wallet = float(settings.get("wallet") or 10000)
    rows = rows_from_trades(result.trades, inst, fee, float(params.get("leverage") or 1.0))
    summary, series = summarize(rows, wallet, result, currency=inst.quote_currency)
    summary["native"] = True
    summary["fill"] = fill_mode
    summary["skip_roll"] = settings.get("skip_roll") or "auto"
    if runner.adjusted:   # efektívny stav (`adjust_active`), nie žiadosť
        summary["roll_adjust"] = "on"
    return summary, rows, series, None
