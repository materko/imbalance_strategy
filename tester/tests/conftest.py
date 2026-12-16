"""Spoločné nastavenie testov testera."""

import pytest


@pytest.fixture(autouse=True)
def _webapp_bez_vyberu(monkeypatch):
    """Testy webapp počítajú so všetkými stratégiami registry — výber `tester/webapp_vyber.json` (čo webapp
    ukazuje na Mac mini) sa v nich nepoužije; samotný výber má vlastný test (test_webapp_vyber.py)."""
    from tester.webapp import vyber

    monkeypatch.setattr(vyber, "WEBAPP_SELECTION", vyber.WEBAPP_SELECTION.with_name("_neexistuje_vyber.json"))
    monkeypatch.setattr(vyber, "_cache", None)


@pytest.fixture(autouse=True)
def _cwd_koren_repozitara(monkeypatch):
    """Testy berú relatívne cesty (`docs/profily_archiv/…`, `tradebot/strategies/…`) od koreňa repozitára ako
    príkazy testera; `pytest` spustený z `tester/tests/` by ich inak hľadal tam (16. 12. 2026: 17 zlyhaní)."""
    from tradebot.core.paths import REPO

    monkeypatch.chdir(REPO)
