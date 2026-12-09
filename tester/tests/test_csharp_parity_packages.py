"""Parita C# portu proti Python predlohe pre stratégie, ktoré si ju opisujú samy v `parity.json` svojho balíka.

Nová stratégia s C# jadrom (`tradebot/strategies/<kľúč>net/`) nepíše test do `tester/tests/`: do svojho balíka dá
`parity.json` a tento test ju nájde sám (testeri píšu len do adresára stratégie, 8. 12. 2026)::

    {
      "python": "orb15",                         // kľúč Python predlohy (predvolene StrategySpec.base_key)
      "market": "mnq",                           // sklad sviečok pre csharp_parity.compare (mnq, es, mgc, …)
      "from": "2021-01-01", "to": "2021-04-01",  // okno na L trhu, nie trezor ani rok A
      "profiles": ["ZAKLAD_MNQ"]                 // profily z configs/ portu; TF berie z ich `_timeframe`
    }

Porovnáva sa bar po bare na rovnosť (`tester.compare.csharp_parity`); keď sviečky na stroji nie sú, test sa preskočí.
Staršie porty majú vlastné testy `test_csharp_parity_*.py` (`OWN_TESTS`) — nový port bez `parity.json` neprejde.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tradebot.core.paths import STRATEGIES_DIR  # noqa: E402
from tradebot.strategies import STRATEGIES  # noqa: E402

#: C# porty s paritou vo vlastnom súbore `tester/tests/test_csharp_parity_*.py` (stav 8. 12. 2026). Nový port sem
#: nepribúda — opíše si paritu v `parity.json` balíka.
OWN_TESTS = frozenset({
    "fibomgcnet", "ibsentryesnet", "ibsentrymymnet", "ibsentrynet", "ibsentryneteod", "ibsnet", "mtkemasbtcnet",
    "mtkemasesnet", "mtkemasmgcnet", "mtkemasmymnet", "mtkemasnet", "mtkorbnet", "mtkzonenet", "noabtcnet", "noaesnet",
    "noamgcnet", "noamymnet", "noanet", "noaneteod", "nyvaesnet", "onbiasorbnet", "orbnet", "sdeurnet",
    "sigmamgcnet", "sigmamymnet", "sigmanet", "spravyeurnet", "spravynet", "tksbtcnet", "tksesnet", "tkseurnet",
    "tksmgcnet", "tksmymnet", "tksnet", "tksneteod", "voltbreaknet", "vwapadxnet", "vwapadxneteod", "vwaporbnet",
    "vwaporbneteod", "wprmymnet", "wprnet",
})


def _parity_file(key: str) -> Path:
    return STRATEGIES_DIR / key / "parity.json"


def _cases() -> list[tuple[str, dict, str]]:
    out = []
    for key, spec in STRATEGIES.items():
        f = _parity_file(key)
        if spec.csharp_dir is None or not f.is_file():
            continue
        desc = json.loads(f.read_text(encoding="utf-8"))
        for profile in desc.get("profiles") or [spec.default_profile]:
            out.append((key, desc, profile))
    return out


CASES = _cases()


def test_kazdy_csharp_port_ma_paritu():
    """C# port bez `parity.json` a bez vlastného testu by šiel na platformy bez porovnania s Pythonom."""
    chyba = sorted(k for k, s in STRATEGIES.items()
                   if s.csharp_dir is not None and k not in OWN_TESTS and not _parity_file(k).is_file())
    assert not chyba, f"C# port bez tradebot/strategies/<kľúč>/parity.json: {chyba}"
    zbytocne = sorted(k for k in OWN_TESTS if k not in STRATEGIES)
    assert not zbytocne, f"OWN_TESTS menuje stratégie, ktoré už nie sú v registry: {zbytocne}"


@pytest.mark.parametrize("key,desc,profile", CASES, ids=[f"{k}-{p}" for k, _, p in CASES])
def test_parita_z_balika(key, desc, profile, tmp_path):
    from tester.compare import csharp_parity

    spec = STRATEGIES[key]
    python_key = desc.get("python") or spec.base_key
    assert python_key in STRATEGIES, f"{key}/parity.json: neznáma predloha {python_key!r}"
    for field in ("market", "from", "to"):
        assert desc.get(field), f"{key}/parity.json: chýba {field!r}"
    path = Path(spec.profile_dir) / f"{profile}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("_strategy", None)          # ten istý profil pre predlohu aj C# port
    plain = tmp_path / path.name
    plain.write_text(json.dumps(data), encoding="utf-8")
    tf = int(str(data["_timeframe"]).rstrip("m"))
    try:
        res = csharp_parity.compare(python_key, key, str(plain), desc["market"], tf, desc["from"], desc["to"])
    except (SystemExit, FileNotFoundError, KeyError) as exc:  # chýbajúce dáta
        pytest.skip(f"dáta nie sú k dispozícii: {exc}")
    assert res["mismatches"] == [], res["mismatches"][:3]
