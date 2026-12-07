"""Overnight Bias ORB s C# jadrom (`onbiasorbnet`) proti Python predlohe (`onbiasorb`) — bar po bare, na rovnosť.

Syntetické bary s viacerými variantmi (ATR zo seansy aj z denných sviečok, bez časového výstupu, pevný počet,
obaly vstupov) a profily stratégie na MNQ v rokoch L (3 mesiace 2022, keď sú sviečky v sklade) — profil, ktorý v SMERNICI V2
prešiel krokom 10 (🟡), aj ZÁKLAD. Bez C# kompilátora (csc / Mono) sa preskočí.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import pandas as pd
import pytest

from tradebot.adapters.csharp import build as csbuild

try:
    csbuild.ensure_built()
except csbuild.BuildError as exc:  # pragma: no cover - stroj bez C# kompilátora
    pytest.skip(f"C# jadro sa nedá preložiť: {exc}", allow_module_level=True)

from tester.compare import csharp_parity  # noqa: E402
from tester.tests.test_csharp_parity import _with_ts  # noqa: E402
from tradebot.core.candles import resample_ohlcv  # noqa: E402
from tradebot.core.paths import TEST_PROFILES_DIR  # noqa: E402
from tradebot.strategies.onbiasorbnet import CONFIG_DIR as NET_CONFIG_DIR  # noqa: E402

CONFIG_DIR = TEST_PROFILES_DIR / "onbiasorbnet" / "configs"
DAILY = "Denné sviečky burzy"
VARIANTS = {
    "seansa": {"atrLen": 3, "avgLen": 3, "adxMin": 0.0},
    "denne_sviecky": {"atrLen": 3, "avgLen": 3, "adxMin": 0.0, "atrSource": DAILY},
    "bez_casoveho_vystupu": {"atrLen": 3, "avgLen": 3, "adxMin": 0.0, "useTimeExit": False, "minEntryHHMM": 845},
    "pevny_pocet": {"atrLen": 3, "avgLen": 3, "adxMin": 0.0, "fixedQty": True, "qty": 2.0},
    "legacy_pine": {"atrLen": 3, "avgLen": 3, "adxMin": 10.0, "adxLen": 7, "legacyPineSizing": True},
    "overnight_cez_polnoc": {"atrLen": 3, "avgLen": 3, "adxMin": 0.0, "onStartHHMM": 1700},
    "obaly_vstupu": {"atrLen": 3, "avgLen": 3, "adxMin": 0.0, "trendFilter": "with", "entryConfirm": "imbalance",
                     "useTimeExit": False},
}


def _walk(days: int, seed: int = 33) -> pd.DataFrame:
    """1m sviečky indexu (tick 0,25) od 20. 10. 2026 — cez zmenu času v Európe aj v USA."""
    rng = random.Random(seed)
    rows, price = [], 20000.0
    t0 = pd.Timestamp("2026-10-20 00:00", tz="UTC")
    for i in range(days * 1440):
        op = round((price + rng.choice((0.0, 0.0, rng.uniform(-3, 3)))) * 4) / 4
        close = round((op + rng.gauss(0.0, 4)) * 4) / 4
        high = max(op, close) + round(abs(rng.gauss(0, 2)) * 4) / 4
        low = min(op, close) - round(abs(rng.gauss(0, 2)) * 4) / 4
        rows.append((t0 + pd.Timedelta(minutes=i), op, high, low, close, round(rng.uniform(5, 400), 1)))
        price = close
    return pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"])


@pytest.fixture(scope="module")
def frames():
    base = _walk(24)
    return {m: _with_ts(base if m == 1 else resample_ohlcv(base, m)) for m in (1, 5, 15, 60)}


def _plain(path: Path, tmp_path: Path) -> Path:
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("_strategy", None)          # ten istý profil pre predlohu aj C# port
    out = tmp_path / path.name
    out.write_text(json.dumps(data), encoding="utf-8")
    return out


@pytest.mark.parametrize("name", sorted(VARIANTS))
@pytest.mark.parametrize("tf", (5, 15))
def test_onbiasorb_synteticke_bary(frames, name, tf, tmp_path):
    prof = tmp_path / "p.json"
    prof.write_text(json.dumps({"_instrument": "mnq_databento"}), encoding="utf-8")
    res = csharp_parity.compare_frames("onbiasorb", "onbiasorbnet", str(prof), frames[tf],
                                       lambda t: frames[int(t.rstrip("m"))], tf, "2026-10-28", None, VARIANTS[name], 10)
    assert res["mismatches"] == [], res["mismatches"][:3]
    assert res["counts"]["entries"] > 0, res["counts"]


def test_presly_profil_sedi_s_krokom10():
    """C# profil je bajt po bajte ten, ktorý prešiel krokom 10 (sha256 z `krok10_profily.json`)."""
    import hashlib
    for path in (CONFIG_DIR / "PRESIEL_SMERNICAMI_Overnight_Bias_ORB_1.json",
                 NET_CONFIG_DIR / "PRESIEL_SMERNICAMI_Overnight_Bias_ORB_1.json"):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == \
            "ba78dec8647c3db2a1fb6f078fd8b943d5de424ee8c4278b1bb9a502f7288bcc", path


@pytest.mark.parametrize("path", [*sorted(CONFIG_DIR.glob("PRESIEL_SMERNICAMI_*.json")), NET_CONFIG_DIR / "ZAKLAD_MNQ.json"],
                         ids=lambda p: p.stem)
def test_onbiasorb_profily_mnq_L(path, tmp_path):
    tfs = json.loads(path.read_text(encoding="utf-8"))["_timeframe"]
    tf = int(tfs[:-1]) * (60 if tfs.endswith("h") else 1)
    try:
        res = csharp_parity.compare("onbiasorb", "onbiasorbnet", str(_plain(path, tmp_path)), "mnq", tf,
                                    "2022-03-01", "2022-06-01")
    except (SystemExit, FileNotFoundError, KeyError) as exc:  # chýbajúce dáta
        pytest.skip(f"dáta nie sú k dispozícii: {exc}")
    assert res["mismatches"] == [], res["mismatches"][:3]
    assert res["counts"]["entries"] > 0, res["counts"]
