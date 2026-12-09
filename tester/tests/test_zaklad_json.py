"""Podklad stratégie pre základné profily ZAKLAD_<trh> (`tradebot/strategies/<key>/zaklad.json`, SMERNICA V2 krok 3a):
domovský trh, cenové polia a koniec seansy v kóde ležia v balíku stratégie, nie v skripte mimo neho (docs/ZONY.md)."""

from __future__ import annotations

import json
import runpy
import sys

import pytest

from tradebot.core.paths import DOCS_DIR, STRATEGIES_DIR, ZAKLAD_JSON
from tradebot.strategies import STRATEGIES

BUILD = DOCS_DIR / "audity" / "2026-11-27-smernica-v2" / "zaklad_profily" / "build.py"
HOMES = {"bez_bodov", "mnq_databento", "es_databento", "mym_databento", "mgc_databento", "6e_databento",
         "btcusdt_binance"}
FILES = sorted(STRATEGIES_DIR.glob(f"*/{ZAKLAD_JSON}"))


@pytest.mark.parametrize("path", FILES, ids=[p.parent.name for p in FILES])
def test_zaklad_json_je_platny(path):
    key = path.parent.name
    assert key in STRATEGIES, f"{path}: adresár nie je stratégia registra"
    d = json.loads(path.read_text(encoding="utf-8"))
    assert d["home"] in HOMES
    assert d["istota"] in ("vysoká", "stredná", "nízka")
    assert d["dokaz"].strip()
    cfg = STRATEGIES[key].config_cls()
    for field, unit in d.get("price_fields", {}).items():
        assert unit in ("abs", "ticks", "usd"), (field, unit)
        assert hasattr(cfg, field), f"{key}: cenové pole {field} config nepozná"
    assert set(d) <= {"_comment", "home", "istota", "dokaz", "price_fields", "fixed_exit"}


def test_build_zakladov_bez_zaklad_json_stratégiu_preskočí(monkeypatch, capsys):
    """Skript ZAKLAD profilov nepozná stratégiu menom: číta len jej zaklad.json (bez --apply nič nezapíše)."""
    monkeypatch.setattr(sys, "argv", [str(BUILD)])
    runpy.run_path(str(BUILD), run_name="__main__")
    out = capsys.readouterr().out
    assert "stratégií" in out and "neplatné základy: 0" in out
    assert "PRICE_FIELDS = " not in BUILD.read_text(encoding="utf-8")
