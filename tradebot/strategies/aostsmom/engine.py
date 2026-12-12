"""Engine AOS 062 Time Series Momentum Research 1.0 — signál; vstup, výstup časom a riziko sú v `aosfirsthalf.research.ResearchEngine`."""

from __future__ import annotations

from datetime import datetime, timezone

from tradebot.core.types import Bar, InstrumentSpec

from ..aosfirsthalf.research import ResearchEngine
from .config import AosTsMomConfig

__all__ = ["AosTsMomEngine"]



class AosTsMomEngine(ResearchEngine):
    """AOS 062 Time Series Momentum Research 1.0."""

    PREFIX = "aostsmom"

    def __init__(self, cfg: AosTsMomConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.mkey = None
        self.mclose: float | None = None
        self.mcloses: list[float] = []
        self.prev_reb = False
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add("12 mesiacov", 400 * 24 * 60 // self.chart_tf_minutes)

    def _signal(self, bar: Bar, m: int, day, pos: float) -> tuple[bool, bool, bool, str]:
        t = datetime.fromtimestamp(bar.time / 1000, tz=timezone.utc)
        key = (t.year, t.month)
        reb = self.mkey is not None and key != self.mkey                   # Pine timeframe.change("M")
        if reb and self.mclose is not None:
            self.mcloses.append(self.mclose)
        self.mkey, self.mclose = key, bar.close
        prev_reb, self.prev_reb = self.prev_reb, reb
        n = int(self.cfg.months)
        if len(self.mcloses) < n + 1:
            return False, False, False, ""
        ret = self.mcloses[-1] / self.mcloses[-1 - n] - 1
        window = reb or prev_reb
        exit_time = reb and ((pos > 0 and ret <= 0) or (pos < 0 and ret >= 0))
        return window and ret > 0, window and ret < 0, exit_time, f"výnos {n} mesiacov"
