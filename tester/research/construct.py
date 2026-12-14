"""Strategy Construction Interface (P15): návrh obchodnej hypotézy z výsledku výskumu.

- Vstup je adresár experimentu v `tester/research_runs/<experiment>/` (`summary.json` a `config.json`).
- Výstup je `header_draft.md` v tom istom adresári; do `tester/register/` návrh nikdy nepíše.
- Návrh vznikne len zo stavu RESEARCH_CANDIDATE; iný stav vyžaduje `force` a návrh to napíše do úvodu.
- Stop a cieľ sú z MAE, MFE a bariér, časový stop z krivky výnosu, trailing z návratu z MFE.
- Hodiny a filtre sú z tabuľky režimov, parametre z najlepšieho variantu so stavom plató, trhy z porovnania trhov.
- Každé číslo je kandidát na test v stratégii; výskum ho nedokazuje ani neschvaľuje.
- Riadok `Príbuzné hypotézy (§15): rs-…` uvedie všetky hypotézy výskumu rodiny a úlohy (audit A1.12).
- Existujúci návrh sa neprepíše bez `overwrite`, aby sa nestratili úpravy autora (audit A1.14).
- Polia, ktoré patria autorovi hlavičky (meno, kľúč stratégie, mriežka, rozpočet, hranice brán), majú značku `DOPLŇ`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

__all__ = ["ConstructError", "draft", "write_draft"]


class ConstructError(ValueError):
    pass


def _entry_text(en: dict[str, Any], direction: str | None = None) -> str:
    """Vstup pre hlavičku; príkaz `order` aj s úrovňou, platnosťou a predpokladom plnenia (stratégia ho zadá rovnako)."""
    if en.get("mode") != "order":
        return str(en.get("mode") or "next_open")
    below = (en.get("type") == "limit") == (direction == "long")
    pass_txt = ", plnenie po prechode o pass_ticks z fill v2" if en.get("type") == "limit" else ", plnenie pri dotyku"
    return (f"order {en.get('type')} na close {'−' if below else '+'} {en.get('offset_atr', 0)} × ATR(14) signálneho "
            f"baru, platnosť {en.get('valid_minutes')} min{pass_txt}, nenaplnený príkaz bez vstupu")


def _h(d: dict[Any, Any] | None, h: int) -> Any:
    d = d or {}
    return d.get(h, d.get(str(h)))


def _f(x: Any, nd: int = 2) -> str:
    return "—" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def _row(summary: dict[str, Any], key: str | None) -> dict[str, Any]:
    rows = summary.get("rows") or []
    for r in rows:
        if r.get("variant_key") == key:
            return r
    if not rows:
        raise ConstructError("experiment nemá varianty")
    return rows[0]


def _exits(row: dict[str, Any], ph: int) -> list[str]:
    out = []
    hz = row.get("horizons") or {}
    curve = sorted(((int(h), (s or {}).get("mean")) for h, s in hz.items() if (s or {}).get("mean") is not None))
    if curve:
        peak = max(curve, key=lambda x: x[1])
        out.append(f"- **Časový stop:** {peak[0]} barov (vrchol krivky výnosu, priemer {_f(peak[1], 3)}); "
                   f"primárny horizont výskumu {ph}.")
    ex = row.get("excursion") or {}
    e = _h(ex.get("horizons"), ph) or {}
    if e.get("n"):
        out.append(f"- **Stop (MAE):** MAE p75 {_f(_h(e.get('mae_pct'), 75))} ATR, p90 {_f(_h(e.get('mae_pct'), 90))} ATR "
                   f"pri horizonte {ph}.")
        out.append(f"- **Cieľ (MFE):** MFE p50 {_f(_h(e.get('mfe_pct'), 50))} ATR, p75 {_f(_h(e.get('mfe_pct'), 75))} ATR.")
    gb = ex.get("giveback_atr")
    if gb:
        out.append(f"- **Trailing:** návrat z MFE do konca horizontu priemer {_f(gb.get('mean'))} ATR, medián "
                   f"{_f(gb.get('median'))} ATR; medián času do MFE {_f(ex.get('time_to_mfe_median'), 1)} barov.")
    b = (row.get("barrier") or {}).get("best_conservative")
    if b:
        hb = (row.get("barrier") or {}).get("horizon")
        out.append(f"- **Bariéry (horizont {hb} barov):** najlepšia konzervatívna kombinácia cieľ {_f(b['fav'])} ATR / "
                   f"stop {_f(b['adv'])} ATR, "
                   f"čistá EV {_f(b['exp_conservative'], 3)} ATR, P(cieľ prvý) {_f(b['p_fav_first'])}.")
    return out or ["- bez údajov o výstupe"]


def _filters(row: dict[str, Any], alpha: float) -> list[str]:
    cells = (row.get("regimes") or {}).get("cells") or []
    # kandidát filtra musí byť lepší ako ostatné udalosti (rozdiel priemerov, audit A2.6)
    pos = [c for c in cells if not c.get("small") and (c.get("mean") or 0) > 0 and (c.get("diff") or 0) > 0
           and c.get("p_diff_adj") is not None]
    pos.sort(key=lambda c: c["p_diff_adj"])
    good = [c for c in pos if c["p_diff_adj"] < alpha]
    bad = [c for c in cells if not c.get("small") and (c.get("mean") or 0) < 0]
    out = []
    for c in good[:6]:
        out.append(f"- kandidát: `{c['dimension']} = {c['value']}` (n {c['n']}, priemer {_f(c['mean'], 3)}, "
                   f"oproti zvyšku +{_f(c['diff'], 3)}, p_diff_adj {_f(c['p_diff_adj'], 3)})")
    if not good:
        out.append(f"- žiadna bunka režimu nie je lepšia ako zvyšok s p_diff_adj < {alpha:g}; nasledujúce riadky sú "
                   "len informácia")
        for c in pos[:3]:
            out.append(f"- informácia: `{c['dimension']} = {c['value']}` (n {c['n']}, priemer {_f(c['mean'], 3)}, "
                       f"oproti zvyšku +{_f(c['diff'], 3)}, p_diff_adj {_f(c['p_diff_adj'], 3)})")
    for c in sorted(bad, key=lambda c: c["mean"])[:3]:
        out.append(f"- vylúčiť na skúšku: `{c['dimension']} = {c['value']}` (n {c['n']}, priemer {_f(c['mean'], 3)})")
    if out:
        out.append("- Filter z tejto tabuľky je výber po pohľade na výsledok; v stratégii je to nový parameter mriežky.")
    return out or ["- tabuľka režimov nedala kandidáta"]


def _markets(summary: dict[str, Any], row: dict[str, Any]) -> list[str]:
    key = f"{row['timeframe']}|{json.dumps(row['params'], sort_keys=True)}"
    g = (summary.get("cross_market") or {}).get(key)
    if not g:
        return [f"- {row['market']} (experiment mal jeden trh; prenos na iný trh je nový experiment)"]
    out = [f"- {m}: priemer {_f(v.get('mean'), 3)}, p_adj {_f(v.get('p_adj'), 3)}"
           + (" — významný" if v.get("significant") else "") for m, v in g["markets"].items()]
    out.append(f"- nezávislé potvrdenia {g['independent_confirmations']}, korelované {g['correlated_confirmations']}, "
               f"prenosné: {'áno' if g['transferable'] else 'nie'}")
    return out


def related(cfg: dict[str, Any], root: Path | None = None) -> list[str]:
    """Hypotézy výskumu z registra s tou istou rodinou alebo úlohou ako `cfg` (vrátane nej)."""
    from .. import register as rg
    from . import registry

    out = [cfg["hypothesis_id"]]
    for name in rg._hypotheses(root):
        for e in rg.events(name, registry.KIND, root):
            if (e.get("family") == cfg.get("family_id") or (cfg.get("task") and e.get("task") == cfg.get("task"))) \
                    and e.get("status") in ("started", "done", "failed", "aborted"):
                out.append(name)
                break
    return list(dict.fromkeys(out))


def draft(summary: dict[str, Any], cfg: dict[str, Any], *, force: bool = False,
          related_hypotheses: list[str] | None = None) -> str:
    """Text návrhu hlavičky z výsledku experimentu."""
    dec = summary.get("decision") or {}
    state = dec.get("state")
    if state != "RESEARCH_CANDIDATE" and not force:
        raise ConstructError(f"stav experimentu je {state}; návrh vzniká z RESEARCH_CANDIDATE (alebo s --force)")
    ph = int(summary.get("primary_horizon") or 0)
    row = _row(summary, dec.get("variant"))
    st = _h(row.get("horizons"), ph) or {}
    stab = row.get("stability") or {}
    plat = row.get("plateau") or {}
    hid, exp = cfg["hypothesis_id"], summary.get("experiment")
    en = cfg.get("entry") or {"mode": "next_open"}
    lines = [
        "# Hypotéza `DOPLŇ-meno`",
        "",
        f"*Návrh z výskumu `{hid}`, experiment `{exp}`, stav **{state}**"
        + ("" if state == "RESEARCH_CANDIDATE" else " (návrh vynútený, kandidát to nie je)") + ".*",
        "*Návrh nie je hlavička. Autor ho prepíše podľa SMERNICE V2 §2, používateľ schváli a hlavička sa commitne "
        "pred prvým behom.*",
        "",
        "## Dôvod edge",
        str(cfg.get("explanation") or "DOPLŇ"),
        "",
        "## Zdroj",
        f"Výskum udalostí `{hid}` (rodina `{cfg.get('family_id')}`), experiment `{exp}`, "
        f"kód `{summary.get('code_version', 'DOPLŇ')}`; report `tester/research_runs/{exp}/report.html` (lokálny).",
        "",
        "## Štúdie a výskumy",
        f"Príbuzné hypotézy (§15): {', '.join(related_hypotheses or [hid])}",
        f"Varianty výskumu sa rátajú do N rodiny (register, udalosť `research`); experiment mal "
        f"{summary.get('variants_done', '—')} variantov a {summary.get('n_tests', '—')} testov.",
        "",
        "## Vstup (z definície udalosti)",
        f"Smer `{cfg['direction']}`, vstup `{_entry_text(en, cfg['direction'])}`, trh {row['market']}, TF {row['timeframe']}, "
        f"parametre `{json.dumps(row['params'], sort_keys=True)}`.",
        "```json",
        json.dumps({k: cfg[k] for k in ("event", "event_short", "filters", "repeat") if k in cfg}, ensure_ascii=False,
                   indent=2),
        "```",
        f"Výskum pri horizonte {ph}: n {_f(st.get('n'))}, n_eff {_f(st.get('n_eff'), 1)}, priemer "
        f"{_f(st.get('mean'), 3)} ({summary.get('primary_metric')}), p_adj {_f(st.get('p_adj'), 4)}, "
        f"rodina {_f(st.get('p_adj_family'), 4)}.",
        "",
        "## Výstupy (kandidáti na test)",
        *_exits(row, ph),
        "",
        "## Filtre (kandidáti na test)",
        *_filters(row, float((cfg.get('criteria') or {}).get('alpha', 0.05))),
        "",
        "## Parametre",
        f"Variant `{json.dumps(row['params'], sort_keys=True)}`; plató: susedia {plat.get('neighbors', '—')}, medián "
        f"{_f(plat.get('neighbor_median'), 3)}, minimum {_f(plat.get('neighbor_min'), 3)}, prešlo {plat.get('ok')}.",
        f"Roky s kladným priemerom {_f(stab.get('years_positive_share'))}, break-even násobok nákladu "
        f"{_f(stab.get('break_even_cost_mult'))}.",
        "",
        "## Trhy",
        *_markets(summary, row),
        "",
        "## Východisko (krok 3a.1)",
        "DOPLŇ: profil ZAKLAD stratégie (`tradebot/strategies/<kľúč>/configs/ZAKLAD_<trh>.json`) s `_timeframe`.",
        "",
        "## Typ vstupu a filter IBS + pin bar",
        "DOPLŇ: typ vstupu stratégie (market, limit, stop) a filtre; vstup výskumu je "
        f"`{(cfg.get('entry') or {}).get('mode', 'next_open')}`.",
        "",
        "## Mriežka",
        "DOPLŇ: voľné parametre stratégie, stred = variant výskumu, kandidáti výstupov a filtrov ako parametre.",
        "",
        "## Obdobie L",
        "DOPLŇ podľa §1 (`tester.register`); výskum videl len L, trezor B, rok A ani C.",
        "",
        "## Hranice brán",
        "DOPLŇ podľa smernice; výskum hranice nemení a nič neschvaľuje.",
        "",
        "Každý navrhnutý stop, cieľ, trailing a filter sa testuje ako súčasť skutočnej stratégie.",
        "",
    ]
    return "\n".join(lines)


def write_draft(exp_dir: Path, *, force: bool = False, overwrite: bool = False, root: Path | None = None) -> Path:
    """Zapíše `header_draft.md` do adresára experimentu; existujúci návrh prepíše len s `overwrite`."""
    d = Path(exp_dir)
    try:
        summary = json.loads((d / "summary.json").read_text(encoding="utf-8"))
        cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise ConstructError(f"{d} nie je adresár experimentu ({e.filename})") from None
    out = d / "header_draft.md"
    if out.exists() and not overwrite:
        raise ConstructError(f"{out} už existuje; prepis len s --overwrite (úpravy autora by sa stratili)")
    out.write_text(draft(summary, cfg, force=force, related_hypotheses=related(cfg, root)), encoding="utf-8")
    return out
