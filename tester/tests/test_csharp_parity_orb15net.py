"""ORB 15/5 1.0 s C# jadrom (`orb15net`) proti Python predlohe (`orb15`) — bar po bare, na rovnosť.

Profil kroku 10 SMERNICE V2 (`PRESIEL_SMERNICAMI_ORB_15_5_MNQ_1`, 🟡 `legacy-orb15`, MNQ 15m, filter trendu, objemu
a potvrdenie imbalance) aj základ `ZAKLAD_MNQ` (predvolené hodnoty, 5m), tri mesiace L trhu MNQ.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tester.compare import csharp_parity  # noqa: E402
from tradebot.core.paths import STRATEGIES_DIR  # noqa: E402

PROFILES = [STRATEGIES_DIR / "orb15net" / "configs" / "PRESIEL_SMERNICAMI_ORB_15_5_MNQ_1.json",
            STRATEGIES_DIR / "orb15net" / "configs" / "ZAKLAD_MNQ.json"]


def _plain(path: Path, tmp_path: Path) -> Path:
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("_strategy", None)          # ten istý profil pre predlohu aj C# port
    out = tmp_path / path.name
    out.write_text(json.dumps(data), encoding="utf-8")
    return out


@pytest.mark.parametrize("path", PROFILES, ids=lambda p: p.stem)
def test_orb15net_profily(path, tmp_path):
    tf = int(str(json.loads(path.read_text(encoding="utf-8"))["_timeframe"]).rstrip("m"))
    try:
        res = csharp_parity.compare("orb15", "orb15net", str(_plain(path, tmp_path)), "mnq", tf,
                                    "2021-01-01", "2021-04-01")
    except (SystemExit, FileNotFoundError, KeyError) as exc:  # chýbajúce dáta
        pytest.skip(f"dáta nie sú k dispozícii: {exc}")
    assert res["mismatches"] == [], res["mismatches"][:3]
    assert res["counts"]["entries"] > 10, res["counts"]
