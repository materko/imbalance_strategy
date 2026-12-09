"""Shimy stratégií pre resolver Freqtradu — vygenerované z registry, nie písané ručne a necommitované.

    python -m tradebot.adapters.freqtrade.shims        # vyrobí / obnoví deploy/freqtrade/user_data/strategies/*.py

Resolver Freqtradu hľadá stratégiu v `user_data/strategies/` podľa mena triedy: súbor musí doslova obsahovať
`class <Meno>(` a trieda musí mať `__module__` = meno súboru. Preto je pre každú stratégiu súbor `<Meno>.py`
s prázdnym potomkom triedy z `tradebot/strategies/<kľúč>/freqtrade.py`. Vyrába ich `tester.ftrun` pred každým
behom (webapp, CLI, hub, hyperopt) a setup; nová stratégia tak v `deploy/` nič nepridáva (8. 12. 2026).

Súbory s hlavičkou `MARKER` patria generátoru: prepíše ich, keď nesedia, a zmaže tie, ktorých stratégia už v registry
nie je. Iný `.py` v adresári (vlastná stratégia Freqtradu) nechá tak.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from ...core.paths import FREQTRADE_USER_DIR

__all__ = ["MARKER", "render", "ensure"]

MARKER = "# tradebot: vygenerované z registry (tradebot.adapters.freqtrade.shims) — needitovať, necommitovať"


def render(key: str, cls: str, profile: str) -> str:
    return (
        f"{MARKER}\n"
        f'"""Shim pre resolver Freqtradu: stratégia `{key}` (`tradebot/strategies/{key}/freqtrade.py`).\n\n'
        f"Profil: TRADEBOT_PROFILE (default: {profile} z tradebot/strategies/{key}/configs).\n"
        f'"""\n\n'
        f"from tradebot.strategies.{key}.freqtrade import {cls} as _{cls}\n\n\n"
        f"class {cls}(_{cls}):\n"
        f"    pass\n"
    )


def ensure(strategies_dir: Path | None = None) -> dict[str, list[str]]:
    """Zapíše chýbajúce / zmenené shimy a zmaže generované bez stratégie; `{"written": […], "removed": […]}`."""
    from ...strategies import STRATEGIES

    folder = Path(strategies_dir) if strategies_dir else FREQTRADE_USER_DIR / "strategies"
    folder.mkdir(parents=True, exist_ok=True)
    want = {f"{s.freqtrade_class}.py": render(s.key, s.freqtrade_class, s.default_profile)
            for s in STRATEGIES.values() if s.freqtrade_class}
    written: list[str] = []
    for name, text in want.items():
        path = folder / name
        try:
            if path.read_text(encoding="utf-8") == text:
                continue
        except FileNotFoundError:
            pass
        except (OSError, UnicodeDecodeError):
            pass
        tmp = path.with_name(f".{name}.{os.getpid()}.tmp")   # súbežné behy (hub, webapp) nevidia polovičný súbor
        tmp.write_text(text, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
        written.append(name)
    removed: list[str] = []
    for path in sorted(folder.glob("*.py")):
        if path.name in want:
            continue
        try:
            head = path.read_text(encoding="utf-8").split("\n", 1)[0]
        except (OSError, UnicodeDecodeError):
            continue
        if head == MARKER:
            path.unlink(missing_ok=True)
            removed.append(path.name)
    return {"written": written, "removed": removed}


def main() -> int:
    res = ensure()
    print(f"Freqtrade shimy: {len(res['written'])} zapísaných, {len(res['removed'])} zmazaných "
          f"({FREQTRADE_USER_DIR / 'strategies'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
