"""Referenčný trh pre intermarket AOS 037–041 — feeder stratégie (`StrategySpec.htf_feeder`).

Pine berie referenčný symbol cez `request.security(sym, timeframe.period, close, gaps=barmerge.gaps_on,
lookahead=barmerge.lookahead_off)`. Feeder ho prečíta z 1m skladu sviečok (ako `mag7.data`) a pre bar grafu vráti
zavretie referenčného trhu za ten istý bar (posledná 1m sviečka v ňom, bary od epochy ako `tradebot.core.candles`);
keď v ňom referenčný trh nemá sviečku, vráti posledné známe zavretie (ako `gaps_off`). Odchýlka od Pine `gaps_on`
zámerne: NVDA máme len v RTH (IBKR), s `gaps_on` by ROC cez 30 sviečok 24 h grafu nemal skoro nikdy obe hodnoty.
Engine ho dostane ako `htf`."""

from __future__ import annotations

from bisect import bisect_right
from functools import lru_cache

from tradebot.core.types import INSTRUMENTS

from ..mag7.data import data_path

__all__ = ["RefFeeder"]

MIN_MS = 60_000


@lru_cache(maxsize=16)
def _closes(path_s: str, mtime: float, step_ms: int) -> dict[int, float]:
    """{začiatok baru grafu v ms: zavretie referenčného trhu v ňom}. Drží sa v pamäti procesu (hyperopt)."""
    import pandas as pd

    df = pd.read_feather(path_s, columns=["date", "close"])
    ms = df["date"].astype("int64") // 10**6 if str(df["date"].dtype).startswith("datetime64[ms") else (
        df["date"].astype("int64") // 10**6 if "ns" in str(df["date"].dtype) else df["date"].astype("int64") // 10**3)
    bucket = (ms // step_ms) * step_ms
    last = pd.Series(df["close"].to_numpy(dtype=float), index=bucket.to_numpy()).groupby(level=0).last()
    return dict(zip(last.index.tolist(), last.tolist()))


class RefFeeder:
    """Feeder s rozhraním `feed` / `window_for` (emulátor MultiCharts aj Freqtrade)."""

    def __init__(self, cfg, chart_tf_minutes: int) -> None:
        self.key = str(cfg.refData)
        self.step_ms = max(1, int(chart_tf_minutes)) * MIN_MS
        self._map: dict[int, float] | None = None
        self._keys: list[int] = []

    def feed(self, bar) -> None:  # noqa: D401 - zhoda s HTFFeeder
        return None

    def window_for(self, ts_ms: int) -> float | None:
        if self._map is None:
            self._map = {}
            if self.key in INSTRUMENTS:
                p = data_path(self.key)
                if p.exists():
                    self._map = _closes(str(p), p.stat().st_mtime, self.step_ms)
            self._keys = sorted(self._map)
        v = self._map.get(int(ts_ms))
        if v is None and self._keys:                         # posledné známe zavretie pred týmto barom
            i = bisect_right(self._keys, int(ts_ms)) - 1
            v = self._map[self._keys[i]] if i >= 0 else None
        return v
