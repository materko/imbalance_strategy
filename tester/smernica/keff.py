"""Série mesačného PnL kľúčov na L pre k_eff trezoru B (§13 bod 1).

- Kľúče trhu sú z počiatočného k (`vaults.json`, `k0.B.keys`); poradie je abecedné, ako pri zhlukovaní.
- Každý kľúč beží raz: predvolené nastavenie stratégie (Pine defaulty), hlavný pár trhu, predvolený TF stratégie,
  celé L trhu, fill v2 a skip-roll auto (predvolené `cli run`). Beh ide do histórie; s `--remote` na hub naraz.
- Beh ide v režime `--roll-adjust` dávky (predvolené `on`, U5.2 bod 6); stav pri každom kľúči nesie režim
  (bez kľúča `off`).
- Kľúč, ktorý režim mení (`register.roll_capable`) a je hotový v inom režime, sa spustí znova.
- Beh, ktorý zlyhá alebo nemá obchod, nemá sériu; taký kľúč je v k_eff vlastný zhluk (konzervatívne).
- Beh bez obchodu so značkou `risk_untestable` §17 nie je test: kľúč ide do `_untestable_s17` a vypadne z k (§20 bod 8).
- Stav je v `SMERNICA_WORK/k_eff/<TRH>.json`; po páde alebo reštarte sa hotové kľúče nespúšťajú znova.
- Kľúč s chybou ide znova najviac `MAX_ATTEMPTS`-krát; chyba „neznáma stratégia“ znova nejde. `--retry-errors`
  dá kľúču s chybou jeden nový pokus (po oprave príčiny).
- Výsledok je `tester/register/k_eff/<TRH>.json` ({kľúč: {RRRR-MM: PnL}}, `_roll_adjust` = {kľúč: režim} kľúčov,
  ktoré režim menia, a `_untestable_s17`). k_eff zapíše až `python -m tester.register k-eff <TRH> --write`;
  zmiešané režimy odmietne. Zápis treba commitnúť pred otvorením trezoru.
- Trh s vyhodnoteným trezorom B (§12 bod 6) dostane rady len do `SMERNICA_WORK/k_eff/<TRH>.series.json`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from tradebot.core.atomic import write_json_atomic
from tradebot.core.paths import SMERNICA_WORK

from .pipeline import PAIR_OF

__all__ = ["keys_of", "plan", "build_series", "state_path"]

MAX_ATTEMPTS = 2          # pokusy kľúča s chybou behu (prvý + jedno opakovanie)


def keys_of(market: str, data: dict[str, Any] | None = None) -> list[str]:
    from .. import register as rg

    data = data if data is not None else rg.load_vaults()
    k0 = ((((data.get("markets") or {}).get(market) or {}).get("k0") or {}).get("B")) or {}
    if not k0:
        raise rg.RegisterError(f"trezor {market} B: počiatočné k nie je spočítané")
    return sorted(set(k0.get("keys") or []))


def state_path(market: str, work: Path | None = None) -> Path:
    return Path(work or SMERNICA_WORK) / "k_eff" / f"{market}.json"


def _argv(key: str, market: str, remote: bool, roll_adjust: str | None = None) -> list[str]:
    from .. import register as rg
    from tradebot.strategies import get_spec

    try:
        tf = get_spec(key).default_timeframe
    except KeyError:              # kľúč už nie je v registry: beh odmietne `_prepare`, kľúč ostane bez série
        tf = "3m"
    return ["run", "--strategy", key, "--pair", PAIR_OF[market], "--timeframe", tf,
            "--timerange", rg.l_timerange(market), "--note", f"k_eff {market}: predvolené nastavenie {key} na L (§13)",
            # režim len pre kľúč, ktorý ho mení: Freqtrade (BTC) `--roll-adjust on` odmietne
            *(["--roll-adjust", roll_adjust] if roll_adjust and rg.roll_capable(key, PAIR_OF[market]) else []),
            *(["--remote", "--queue"] if remote else [])]


def plan(market: str, keys: list[str] | None = None, roll_adjust: str | None = None) -> list[dict[str, Any]]:
    """Behy dávky (nič nespúšťa): kľúč a príkaz `cli`, ako ich pustí `build_series`."""
    from tradebot.core.rolls import DEFAULT_ADJUST

    mode = roll_adjust or DEFAULT_ADJUST
    return [{"key": k, "argv": _argv(k, market, False, mode)} for k in (keys or keys_of(market))]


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
        # režim, v ktorom beh naozaj išiel (nastavenia behu nesú `roll_adjust` len pri on)
        on_done(key, {"run": rec.get("id"), "status": rec.get("status"), "error": rec.get("error"),
                      "roll_adjust": (rec.get("settings") or settings).get("roll_adjust") or "off",
                      **_outcome_of(rec)})


def _outcome_of(rec: dict[str, Any] | None) -> dict[str, Any]:
    """Počet obchodov a značka §17 zo súhrnu behu (SMERNICA §20)."""
    res = (rec or {}).get("result") or {}
    return {"trades": res.get("trades"), "risk_untestable": res.get("risk_untestable")}


def _outcome(run_id: str) -> dict[str, Any] | None:
    """Počet obchodov a značka zo záznamu behu v histórii; None = záznam chýba (archív, iný stroj)."""
    from ..webapp.store import RunStore

    rec = RunStore().get(run_id)
    return _outcome_of(rec) if rec else None


def _retry(entry: dict[str, Any]) -> bool:
    """Kľúč s chybou alebo bez hotového behu ide znova, kým nemá `MAX_ATTEMPTS` pokusov; neznáma stratégia nie."""
    if not entry.get("error") and entry.get("status") == "done":
        return False
    if "neznáma stratégia" in str(entry.get("error") or ""):
        return False
    return int(entry.get("attempts") or 1) < MAX_ATTEMPTS


def _untestable(entry: dict[str, Any]) -> bool:
    """Kľúč netestovateľný podľa §17: beh bez obchodu so značkou `risk_untestable` (SMERNICA §20 bod 8)."""
    return entry.get("status") == "done" and entry.get("trades") == 0 and entry.get("risk_untestable") == "§17"


def _monthly(run_id: str) -> dict[str, float] | None:
    from .. import register as rg
    from ..webapp.store import RunStore

    rows = rg.monthly_pnl(RunStore().trades(run_id))
    return {r["month"]: r["pnl"] for r in rows} or None


def build_series(market: str, *, remote: bool = False, keys: list[str] | None = None, work: Path | None = None,
                 runner: Callable[..., None] = _default_runner,
                 monthly: Callable[[str], dict[str, float] | None] = _monthly,
                 out: Path | None = None, log: Callable[[str], None] = print,
                 roll_adjust: str | None = None,
                 outcome: Callable[[str], dict[str, Any] | None] = _outcome,
                 retry_errors: bool = False) -> dict[str, Any]:
    """Behy chýbajúcich kľúčov a zápis sérií. Vráti {"series", "path", "missing", "roll_adjust", "untestable"}.

    - Kľúč s chybou alebo bez hotového behu sa pustí znova; hotový kľúč v inom režime tiež.
    - Kľúč netestovateľný podľa §17 ide do `K_EFF_UNTESTABLE_META` súboru sérií (SMERNICA §20 bod 8).
    - Pri trezore B s vyhodnoteným otvorením (§12 bod 6) ide súbor sérií do pracovného adresára, register ostane."""
    from tradebot.core.rolls import ADJUST_MODES, DEFAULT_ADJUST

    from .. import register as rg

    mode = roll_adjust or DEFAULT_ADJUST
    if mode not in ADJUST_MODES:
        raise rg.RegisterError(f"roll_adjust {mode!r}: {', '.join(ADJUST_MODES)}")
    keys = keys or keys_of(market)
    capable = {k for k in keys if rg.roll_capable(k, PAIR_OF[market])}
    sp = state_path(market, work)
    try:
        st = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    if st.get("timerange") != rg.l_timerange(market):
        st = {"market": market, "timerange": rg.l_timerange(market), "keys": {}}
    done = st["keys"]
    if retry_errors:                     # po oprave príčiny: kľúč s chybou dostane jeden nový pokus
        for k in keys:
            if k in done and (done[k].get("error") or done[k].get("status") != "done"):
                done[k].pop("attempts", None)
    # kľúč v inom režime sa počíta znova (starý stav bez kľúča = off); kľúč, ktorý režim nemení, nie;
    # kľúč s chybou alebo bez hotového behu tiež znova (REGISTER.md: dávka pokračuje od nehotového kľúča)
    todo = [k for k in keys if k not in done or _retry(done[k])
            or (k in capable and (done[k].get("roll_adjust") or "off") != mode)]
    stopped = [k for k in keys if k in done and k not in todo and done[k].get("status") != "done"]
    log(f"k_eff {market} (--roll-adjust {mode}): {len(keys)} kľúčov, hotových {len(keys) - len(todo) - len(stopped)}, "
        f"zostáva {len(todo)}, zastavených s chybou {len(stopped)} (po {MAX_ATTEMPTS} pokusoch alebo neznáma stratégia)")

    def on_done(key: str, res: dict[str, Any]) -> None:
        if res.get("run") and res.get("status") == "done":
            res["monthly"] = monthly(res["run"])
        # režim behu (runner ho dá z nastavení behu); beh bez výsledku = žiadaný režim kľúča, ktorý ho mení
        prev = done.get(key) or {}
        tries = (int(prev.get("attempts") or 1) + 1) if prev and _retry(prev) else 1
        done[key] = {**res, "roll_adjust": res.get("roll_adjust") or (mode if key in capable else "off"),
                     **({"attempts": tries} if res.get("error") or res.get("status") != "done" else {})}
        if key in capable and done[key]["roll_adjust"] != mode:
            log(f"  POZOR {key}: žiadaný --roll-adjust {mode}, beh išiel {done[key]['roll_adjust']} "
                f"(starý kód webapp alebo agenta?) — k-eff takú sériu odmietne")
        write_json_atomic(sp, st)
        log(f"  {key}: " + (f"{len(res.get('monthly') or {})} mesiacov" if res.get("monthly")
                            else f"bez série ({res.get('error') or res.get('status') or 'bez obchodov'})"))

    if todo:
        runner([(k, _argv(k, market, remote, mode)) for k in todo], remote, on_done)
    filled = False
    for k in keys:                       # hotový beh spred SMERNICE §20 nemá počet obchodov a značku: zo súhrnu behu
        e = done.get(k) or {}
        if e.get("run") and e.get("status") == "done" and "trades" not in e:
            got = outcome(e["run"])
            if got is None:
                log(f"  POZOR {k}: beh {e['run']} nie je v histórii — značku §17 nepoznám, kľúč ostáva v k")
                continue
            e.update(got)
            filled = True
    if filled:
        write_json_atomic(sp, st)
    series = {k: (done.get(k) or {}).get("monthly") for k in keys}
    modes = {k: (done.get(k) or {}).get("roll_adjust") or "off" for k in sorted(capable)}
    untestable = sorted(k for k in keys if _untestable(done.get(k) or {}))
    if out:
        path = Path(out)
    elif rg.vault_b_evaluated(market):
        path = sp.with_name(f"{market}.series.json")
        log(f"POZOR: trezor {market} B má vyhodnotené otvorenie — k_eff sa nemení (§12 bod 6), série idú do {path}")
    else:
        path = rg.k_eff_series_path(market)
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = {**series, rg.K_EFF_ROLL_META: modes, rg.K_EFF_UNTESTABLE_META: untestable}
    path.write_bytes((json.dumps(blob, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    missing = sorted(k for k, v in series.items() if not v and k not in untestable)
    log(f"série: {path} ({len(keys) - len(missing) - len(untestable)} so sériou, {len(missing)} bez série = vlastný "
        f"zhluk, {len(untestable)} netestovateľných podľa §17 mimo k)")
    return {"series": series, "path": path, "missing": missing, "roll_adjust": modes, "untestable": untestable}
