"""E1H (26_METODIKA_E1H.md): štatistiky sedia s produkciou, mriežka prahov a denné rodiny len z mechanizmov sveta."""

from __future__ import annotations

import numpy as np

from tester.calibration import e1h
from tester.vault import newey_west_t


def test_nw_matches_production() -> None:
    rng = np.random.default_rng([4_900_200])
    r = rng.standard_normal((3, 300)) * 0.8 + 0.05
    g = e1h._acov(r - r.mean(axis=1, keepdims=True))
    lag = int(np.floor(4 * (300 / 100) ** (2 / 9)))
    t = e1h._hac_t(r.mean(axis=1), g, 1 - np.arange(1, lag + 1) / (lag + 1), 300)
    for i in range(3):
        assert abs(t[i] - newey_west_t(r[i].tolist())) < 1e-9


def test_grid_reaches_15() -> None:
    assert len(e1h.X_GRID) == 781 and np.all(np.diff(e1h.X_GRID) > 0) and e1h.X_GRID[-1] == 15.0


def test_clus_trades_only_on_high_vol_days() -> None:
    rng = np.random.default_rng([4_900_201])
    base, nd = e1h._day_frame()
    r, t = e1h.generate("clus", 1.0, 300, 4, rng)
    assert r.shape == (4, 300)
    day = np.searchsorted(base, t, side="right") - 1
    assert len(np.unique(day[0])) <= int(np.ceil(nd / 3)) + 1      # najviac tretina dní trezoru
