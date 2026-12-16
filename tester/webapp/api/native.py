"""Natívne behy C# stratégií bez histórie (`/api/native/*`) — pre AI a skripty, ktoré potrebujú veľa behov rýchlo.

`POST /api/native/backtests` spočíta body × okná na pracovných procesoch C# (`tester.native`) a vráti súhrn
každého behu tými istými funkciami, akými ho počíta história (`summary_money`). Nič sa neukladá — kto chce
výsledok v histórii, pustí obyčajný beh, sweep alebo hyperopt.
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, HTTPException

from tradebot.core.config import ConfigError
from tradebot.strategies import STRATEGIES, get_spec

from .context import AppContext
from .models import NativeBacktestRequest
from .settings import TIMERANGE_RE, fee_for


#: Ako dlho request čaká na voľný pracovný proces C# (s). Keď ich všetky drží hyperopt, request inak visel,
#: kým hyperopt nedobehol — teraz dostane 503 a môže to skúsiť neskôr (audit N-WEB-18).
POOL_WAIT_SECONDS = 60.0


def build(ctx: AppContext) -> APIRouter:
    router = APIRouter()

    @router.get("/api/native/status")
    def native_status():
        """Pracovné procesy C# (strop, požičané, voľné) a stratégie, ktoré vedia bežať natívne."""
        from ... import native

        return {"pool": native.POOL.stats(),
                "strategies": sorted(k for k in STRATEGIES if native.csharp_key(k) is not None)}

    @router.post("/api/native/backtests")
    def native_backtests(req: NativeBacktestRequest):
        """Body × okná natívne, bez histórie. Odpoveď: `results[i] = {point, values, window, summary[, trades]}`."""
        import json

        from tradebot.core import load_profile
        from tradebot.core.candles import timeframe_minutes
        from tradebot.core.types import INSTRUMENTS

        from ... import engines, native
        from ... import hyperopt as ho
        from ..market import instrument_for_pair

        if req.strategy not in STRATEGIES:
            raise HTTPException(422, f"neznáma stratégia {req.strategy!r}")
        if native.csharp_key(req.strategy) is None:
            raise HTTPException(422, f"{req.strategy} nemá C# jadro — natívne behy vedia len stratégie …net")
        try:
            inst = INSTRUMENTS[instrument_for_pair(req.pair)]
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        spec = get_spec(req.strategy)
        tf = req.timeframe or spec.default_timeframe
        # SMERNICA V2 §1: natívne behy sú hľadanie -> len L trhu (trh mimo §1: referenčné okná bez roka A);
        # trezor sa púšťa len `cli run --hypothesis … --vault`, rok A `--year-a` (32_A A3b, 41_C3 C3-1)
        okna = req.windows or ho.windows_for(req.pair)
        for w in okna:
            if not TIMERANGE_RE.match(w):
                raise HTTPException(422, f"okno {w!r} musí byť YYYYMMDD-YYYYMMDD")
        if (problem := ho.search_problem(None, okna, req.pair)):
            raise HTTPException(422, problem)
        if len(req.points) * len(okna) > 20000:
            raise HTTPException(422, "najviac 20 000 behov (body × okná) v jednej dávke")
        try:
            cfg, _ = load_profile(req.profile or spec.default_profile, strategy=spec.key, engine=engines.MULTICHARTS)
            zaklad = {**cfg.to_dict(), **{k: v for k, v in (req.params or {}).items() if not k.startswith("_")}}
            configs = [json.dumps(spec.config_cls.from_dict({**zaklad, **bod}).to_dict()) for bod in req.points]
        except (ConfigError, ValueError, TypeError, FileNotFoundError) as exc:
            raise HTTPException(422, str(exc))
        fee = fee_for(req.fee, req.pair, tf, okna[0])["fee"]
        try:
            if req.fill not in (None, "", "v1", "v2") or req.skip_roll not in (None, "", "auto", "on", "off"):
                raise ValueError(f"fill {req.fill!r} (v1, v2) / skip_roll {req.skip_roll!r} (auto, on, off)")
            from tradebot.core.rolls import ADJUST_MODES, DEFAULT_ADJUST

            if req.roll_adjust not in (None, "", *ADJUST_MODES):
                raise ValueError(f"roll_adjust {req.roll_adjust!r} ({', '.join(ADJUST_MODES)})")
            runner = native.NativeRunner(req.strategy, inst, timeframe_minutes(tf), fee, fill=req.fill or "default",
                                         skip_roll=req.skip_roll or "auto", roll_adjust=req.roll_adjust or DEFAULT_ADJUST)
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(422, str(exc))
        t0 = time.perf_counter()
        ulohy = [(c, w) for c in configs for w in okna]
        runner.pool_timeout = POOL_WAIT_SECONDS
        try:
            vysledky = runner.run_many(ulohy)
        except native.PoolBusy as exc:
            raise HTTPException(503, f"{exc} — skús to o chvíľu znova")
        out: list[dict[str, Any]] = []
        for i, ((_c, w), res) in enumerate(zip(ulohy, vysledky)):
            bod = i // len(okna)
            row: dict[str, Any] = {"point": bod, "values": req.points[bod], "window": w}
            if "error" in res:
                row["error"] = res["error"]
            else:
                summary = native.summary_of(res, inst, fee, req.wallet)
                row["summary"] = {k: v for k, v in (summary or {}).items() if k not in ("exits", "streaks")}
                if req.trades:
                    from tradebot.adapters.multicharts.emulator import rows_from_trades

                    row["trades"] = rows_from_trades(native.emulation_of(res).trades, inst, fee)
            out.append(row)
        return {"strategy": req.strategy, "pair": req.pair, "timeframe": tf, "fee": fee, "windows": okna,
                "fill": runner.fill_mode, "skip_roll": req.skip_roll or "auto",
                "roll_adjust": "on" if runner.adjusted else "off",
                "runs": len(ulohy), "seconds": round(time.perf_counter() - t0, 3), "results": out}

    return router
