"""Profil Volt Break pre NinjaTrader/MT5 je ten, ktorý prešiel krokom 10 SMERNICE V2 (🟡)."""

import hashlib

from tradebot.core.paths import REPO


def test_voltbreaknet_profil_sedi_s_krokom10():
    """Bajt po bajte kópia profilu z kroku 10 (sha256 z `krok10_profily.json`), aby ho install exportoval nezmenený."""
    path = REPO / "tradebot" / "strategies" / "voltbreaknet" / "configs" / "PRESIEL_SMERNICAMI_Volt_Break_1.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == "3daddc2cc3faedd25b2ed2c50c13cf2148b821e9e3d885361dca492285f56457"
