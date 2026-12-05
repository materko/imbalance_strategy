"""Série mesačného PnL kľúčov na L pre k_eff trezoru B (§13 bod 1).

- Kľúče trhu sú z počiatočného k (`vaults.json`, `k0.B.keys`); poradie je abecedné, ako pri zhlukovaní.
- Každý kľúč beží raz: predvolené nastavenie stratégie (Pine defaulty), hlavný pár trhu, predvolený TF stratégie,
  celé L trhu, fill v2 a skip-roll auto (predvolené `cli run`). Beh ide do histórie; s `--remote` na hub naraz.
- Beh, ktorý zlyhá alebo nemá obchod, nemá sériu; taký kľúč je v k_eff vlastný zhluk (konzervatívne).
- Stav je v `tester/smernica_work/k_eff/<TRH>.json`; po páde alebo reštarte sa hotové kľúče nespúšťajú znova.
- Výsledok je `tester/register/k_eff/<TRH>.json` ({kľúč: {RRRR-MM: PnL}}). k_eff zapíše až
  `python -m tester.register k-eff <TRH> --write`; zápis treba commitnúť pred otvorením trezoru.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from tradebot.core.atomic import write_json_atomic
from tradebot.core.paths import SMERNICA_WORK

from .pipeline import PAIR_OF

__all__ = ["keys_of", "plan", "build_series", "state_path"]


def keys_of(market: str, data: dict[str, Any] | None = None) -> list[str]:
    from .. import register as rg

    data = data if data is not None else rg.load_vaults()
    k0 = ((((data.get("markets") or {}).get(market) or {}).get("k0") or {}).get("B")) or {}
    if not k0:
        raise rg.RegisterError(f"trezor {market} B: počiatočné k nie je spočítané")
    return sorted(set(k0.get("keys") or []))


def state_path(market: str, work: Path | None = None) -> Path:
    return Path(work or SMERNICA_WORK) / "k_eff" / f"{market}.json"


def _argv(key: str, market: str, remote: bool) -> list[str]:
    from .. import register as rg
    from tradebot.strategies import get_spec

    try:
        tf = get_spec(key).default_timeframe
    except KeyError:              # kľúč už nie je v registry: beh odmietne `_prepare`, kľúč ostane bez série
        tf = "3m"
    return ["run", "--strategy", key, "--pair", PAIR_OF[market], "--timeframe", tf,
            "--timerange", rg.l_timerange(market), "--note", f"k_eff {market}: predvolené nastavenie {key} na L (§13)",
            *(["--remote", "--queue"] if remote else [])]


def plan(market: str, keys: list[str] | None = None) -> list[dict[str, Any]]:
    """Behy dávky (nič nespúšťa): kľúč a príkaz `cli`."""
    return [{"key": k, "argv": _argv(k, market, False)} for k in (keys or keys_of(market))]


def _default_runner(items: list[tuple[str, list[str]]], remote: bool,
                    on_done: Callable[[str, dict[str, Any]], None]) -> None:
    """Spustí behy cez `tester.webapp.cli` (`_prepare`, `_execute`); s `--remote` zadá všetky naraz."""
    from ..webapp.cli.parser import build_parser
    from ..webapp.cli.remote import _remote_prefetch
    from ..webapp.cli.run import _execute, _prepare

    ap = build_parser("k_eff")
    ready: list[tuple[str, Any, dict, dict, str]] = []
    for key, argv in items:
        try:
            args = ap.parse_args(argv)
            params, settings = _prepare(args)
            ready.append((key, args, params, settings, args.note))
        except (SystemExit, Exception) as exc:  # noqa: BLE001 - kľúč bez dát, enginu alebo registry
            on_done(key, {"error": str(exc)[:300] or exc.__class__.__name__})
    if remote and ready:
        _remote_prefetch(ready[0][1], [(p, s, n) for _, _, p, s, n in ready])
    for key, args, params, settings, note in ready:
        try:
            rec = _execute(args, params, settings, note, quiet=True)
        except (SystemExit, Exception) as exc:  # noqa: BLE001
            on_done(key, {"error": str(exc)[:300] or exc.__class__.__name__})
            continue
        on_done(key, {"run": rec.get("id"), "status": rec.get("status"), "error": rec.get("error")})


def _monthly(run_id: str) -> dict[str, float] | None:
    from .. import register as rg
    from ..webapp.store import RunStore

    rows = rg.monthly_pnl(RunStore().trades(run_id))
    return {r["month"]: r["pnl"] for r in rows} or None


def build_series(market: str, *, remote: bool = False, keys: list[str] | None = None, work: Path | None = None,
                 runner: Callable[..., None] = _default_runner,
                 monthly: Callable[[str], dict[str, float] | None] = _monthly,
                 out: Path | None = None, log: Callable[[str], None] = print) -> dict[str, Any]:
    """Behy chýbajúcich kľúčov a zápis sérií. Vráti {"series", "path", "missing"}."""
    from .. import register as rg

    keys = keys or keys_of(market)
    sp = state_path(market, work)
    try:
        st = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    if st.get("timerange") != rg.l_timerange(market):
        st = {"market": market, "timerange": rg.l_timerange(market), "keys": {}}
    done = st["keys"]
    todo = [k for k in keys if k not in done]
    log(f"k_eff {market}: {len(keys)} kľúčov, hotových {len(keys) - len(todo)}, zostáva {len(todo)}")

    def on_done(key: str, res: dict[str, Any]) -> None:
        if res.get("run") and res.get("status") == "done":
            res["monthly"] = monthly(res["run"])
        done[key] = res
        write_json_atomic(sp, st)
        log(f"  {key}: " + (f"{len(res.get('monthly') or {})} mesiacov" if res.get("monthly")
                            else f"bez série ({res.get('error') or res.get('status') or 'bez obchodov'})"))

    if todo:
        runner([(k, _argv(k, market, remote)) for k in todo], remote, on_done)
    series = {k: (done.get(k) or {}).get("monthly") for k in keys}
    path = Path(out) if out else rg.k_eff_series_path(market)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(series, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    missing = sorted(k for k, v in series.items() if not v)
    log(f"série: {path} ({len(keys) - len(missing)} so sériou, {len(missing)} bez série = vlastný zhluk)")
    return {"series": series, "path": path, "missing": missing}
