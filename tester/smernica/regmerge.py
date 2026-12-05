"""Zápisy registra z úlohy agenta do registra hubu (trojcestne: zadanie, výsledok úlohy, súčasný stav hubu).

- `.jsonl` (pokusy, udalosti, lokálny denník) sa len pridáva: nové riadky úlohy sa pridajú na koniec.
  Riadok, ktorý v súbore hubu už je, sa nepridá druhýkrát, takže opakované zlúčenie nič nezdvojí.
- `.json` (`vaults.json`, série k_eff) sa zlúči po kľúčoch: zmení sa len to, čo úloha zmenila oproti zadaniu.
  Zoznamy (otvorenia trezorov) dostanú nové položky úlohy na koniec.
- Iný súbor (hlavička `.md`) sa prepíše obsahom úlohy, len keď ho úloha zmenila.
- Súbor, ktorý úloha zmazala, ostáva. Register sa nemaže.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

__all__ = ["merge", "MergeError"]

_MISSING = object()


class MergeError(ValueError):
    """Úloha zmenila register tak, že sa to nedá zlúčiť (prepísaný riadok `.jsonl`, pokazený JSON)."""


def _lines(data: bytes) -> list[str]:
    return [x for x in data.decode("utf-8").replace("\r\n", "\n").split("\n") if x.strip()]


def _merge_jsonl(rel: str, base: bytes | None, theirs: bytes, cur: bytes | None) -> bytes | None:
    b, t = _lines(base or b""), _lines(theirs)
    if t[:len(b)] != b:
        raise MergeError(f"{rel}: úloha prepísala riadky registra (register sa len pridáva)")
    new = t[len(b):]
    have = set(_lines(cur or b""))
    add = [x for x in new if x not in have]
    if not add:
        return None
    text = (cur or b"").decode("utf-8")
    if text and not text.endswith("\n"):
        text += "\n"
    return (text + "\n".join(add) + "\n").encode("utf-8")


def _merge_obj(base: Any, theirs: Any, cur: Any) -> Any:
    """`theirs` − `base` aplikované na `cur`."""
    if theirs == base:
        return cur
    if isinstance(theirs, dict) and isinstance(base, dict) and isinstance(cur, dict):
        out = dict(cur)
        for k in set(theirs) | set(base):
            tv, bv = theirs.get(k, _MISSING), base.get(k, _MISSING)
            if tv == bv:
                continue
            if tv is _MISSING:
                out.pop(k, None)
                continue
            cv = cur.get(k, _MISSING)
            out[k] = tv if cv is _MISSING or bv is _MISSING else _merge_obj(bv, tv, cv)
        return out
    if isinstance(theirs, list) and isinstance(base, list) and isinstance(cur, list):
        if theirs[:len(base)] == base:
            return cur + [x for x in theirs[len(base):] if x not in cur]
        return theirs
    return theirs


def _merge_json(rel: str, base: bytes | None, theirs: bytes, cur: bytes | None) -> bytes | None:
    try:
        t = json.loads(theirs.decode("utf-8"))
        b = json.loads(base.decode("utf-8")) if base else {}
        c = json.loads(cur.decode("utf-8")) if cur else {}
    except ValueError as exc:
        raise MergeError(f"{rel}: JSON sa nedá čítať ({exc})") from exc
    out = _merge_obj(b, t, c)
    if out == c and cur is not None:
        return None
    if out == t:
        return theirs                                   # tvar súboru, ako ho zapísal register úlohy
    return (json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def merge(root: Path, base: dict[str, bytes], theirs: dict[str, bytes]) -> list[str]:
    """Zlúči register úlohy (`theirs`) so zadaním (`base`) do registra v `root`. Vráti zmenené súbory (rel)."""
    from tradebot.core.atomic import write_bytes_atomic

    root = Path(root)
    plan: list[tuple[str, bytes]] = []
    for rel in sorted(theirs):
        t = theirs[rel]
        b = base.get(rel)
        if b is not None and b.replace(b"\r\n", b"\n") == t.replace(b"\r\n", b"\n"):
            continue
        if ".." in Path(rel).parts or Path(rel).is_absolute():
            raise MergeError(f"{rel}: cesta mimo registra")
        path = root / rel
        cur = path.read_bytes() if path.is_file() else None
        if rel.endswith(".jsonl"):
            new = _merge_jsonl(rel, b, t, cur)
        elif rel.endswith(".json"):
            new = _merge_json(rel, b, t, cur)
        else:
            new = None if cur == t else t
        if new is not None:
            plan.append((rel, new))
    for rel, new in plan:                       # najprv všetko overiť, potom zapísať
        write_bytes_atomic(root / rel, new)
    return [rel for rel, _ in plan]
