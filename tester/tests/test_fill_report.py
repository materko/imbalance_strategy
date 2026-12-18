"""Test `tester.compare.fill_report`.

- `run_case` drží minúty len v L trhu, riadky trezoru B a roku A do výpočtu nejdú.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest


@pytest.mark.parametrize("inst, od, do, l0, l1", [
    ("mnq_databento", "2022-09-29", "2022-10-03", "2019-05-05", "2022-10-01"),   # koniec L MNQ, za ním trezor B
    ("mgc_databento", "2022-12-29", "2023-01-03", "2023-01-01", "2025-09-04"),   # trezor B MGC je pred L
])
def test_run_case_drzi_len_minuty_l(tmp_path: Path, monkeypatch, inst, od, do, l0, l1):
    import tester.native as native
    from tester import engines
    from tester.compare import csharp_backtest, fill_report

    dates = pd.date_range(od, do, freq="1h", tz="UTC")
    f = tmp_path / "m1.feather"
    pd.DataFrame({"date": dates, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}).to_feather(f)
    seen: list = []
    monkeypatch.setattr(engines, "one_minute_file", lambda inst: f)
    monkeypatch.setattr(csharp_backtest, "run_csharp", lambda *a, **k: {"trades": [], "rejected": 0})
    monkeypatch.setattr(native, "_trades", lambda res: [])
    monkeypatch.setattr(native, "rows_from_trades", lambda *a, **k: [])
    monkeypatch.setattr(fill_report, "_touch_share", lambda trades, m1, fill: seen.append(m1) or (0, 0))

    fill_report.run_case("ibsentrynet", inst, "ZAKLAD_MNQ")
    assert len(seen) == 2
    for m1 in seen:
        d = pd.to_datetime(m1["date"], utc=True)
        assert len(d) and d.min() >= pd.Timestamp(l0, tz="UTC") and d.max() < pd.Timestamp(l1, tz="UTC")
