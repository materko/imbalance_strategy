"""Krok 10 SMERNICE V2 (legacy brána) pre dnešné stratégie z webapp — dávka bez hľadania.

Krok 10.1 (rozhodnutie 4. 12. 2026, `66_A` → `67_B`): povinné sú krok 1 (utnutie dát a C# parita, **len na okne
vnútri L**), krok 3 (fill v2, PF ≥ 1,15 na L, ≥ 50 obchodov v každom roku L) a krok 9 vrátane T2; krok 7 (DSR, PBO,
haircut) je len informácia. Kandidát, plató, Sortino, break-even a test proti náhode sa pri legacy neaplikujú,
walk-forward je len negatívny filter. Najviac 🟡. Trezor (10.2) ani C (10.3) sa tu nepúšťajú.

Pár, TF a trh sú z profilu (CFD na L svojho trhu §1). Profil sa púšťa tak, ako je (zmena = ladenie); čo porušuje
smernicu (RR < 0,5, 1m graf, chýbajúci kalendár, iný trh ako stratégia), sa nespustí a ide do správy. Výsledky
idú do registra `legacy-<rodina>` (udalosti `step1` a `robust`), stav počíta len register
(`python -m tester.overfit status legacy-<rodina> --all-configs`). Profily sa nemenia (žiadne `--save`).

    PY -m tester.legacy_gate verdicts [--apply]                      # 1. ❌ / ⚠ / ⏳ zo smernice §7 do registra
    PY -m tester.legacy_gate plan --profiles zoznam.json            # 2. čo by bežalo, čo nie a prečo
    PY -m tester.legacy_gate headers --profiles zoznam.json --write  # 3. hlavičky legacy-<rodina>.md (commit pred behom)
    PY -m tester.legacy_gate run --profiles zoznam.json --jobs 2     # 4. krok 1 + 3 + 9 (+ 7 ako informácia)
    PY -m tester.legacy_gate run --profiles zoznam.json --remote --plan-total N   # 4. meranie na hube
    PY -m tester.legacy_gate t1|t4b [--apply]                        # T1 / T4b (§7 P8) -> verdikt
    PY -m tester.legacy_gate verdict --hypothesis H --key K --status ❌|⚠|⏳ | --clear --reason … --source …

Zoznam množiny A (41): `docs/audity/2026-11-27-smernica-v2/krok10_profily.json` (zdroj 4929f9510^, sha256).

Zoznam profilov: JSON `{"source": "...", "profiles": [{"key": "noanet", "profile": "cesta.json", "sha256": "…"}]}`
(alebo holý zoznam takých položiek), alebo priamo `--profiles noanet=cesta.json,crt=cesta2.json`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from tradebot.core.paths import REPO

__all__ = ["Job", "SMERNICA_7", "FEW_TRADES_EXCEPTIONS", "T1", "T4B", "t1", "t4b", "scale_sizes", "emulate_windows",
           "write_verdict", "EXCLUDE_PROFILES", "load_list", "plan", "header_text", "write_headers",
           "verdict_rows", "apply_verdicts", "step1_window", "run_step1", "run_job", "run", "main"]

#: RR mimo tohto rozsahu sa označí; pod dolnou hranicou sa beh nespustí (RR nikdy pod 0,5, §9 bod 6)
RR_MIN, RR_MAX = 0.5, 2.0
RR_FIELDS = ("rrRatio", "rr", "riskReward")
#: RR ako podiel cieľa a stopu (oba × ATR): dvojice (cieľ, stop), ktoré majú configy stratégií (ivb*, nqprec*; 94_A A1).
#: Berú sa z načítaného configu (s defaultmi stratégie), nie z holého profilu.
RR_PAIRS = (("tpAtrMult", "slAtrMult"), ("atrTpMult", "atrSlMult"))

#: krok 1 (1b, 1c, parita): týždne na konci L — krátke okno vnútri L, nikdy trezor ani rok A (66_A A5)
STEP1_WEEKS = 8

#: profily, ktoré do kroku 10 nepatria (smernica §0, §7 P3): ladené na živom novembri
EXCLUDE_PROFILES = {
    "SMERNICE_CS_IBS_Entry_Zone_11": "IBS EZ 11 je ladená na živom novembri (§0, §7 P3) — nie krok 10",
    "SMERNICE_CS_EOD_IBS_Entry_Zone_11": "IBS EZ 11 EOD je ladená na živom novembri (§0, §7 P3) — nie krok 10",
}

_SRC7 = "SMERNICA V2 §7, stav stratégií k 27. 11. 2026"

#: Tabuľka triedenia §7 → udalosti `verdict` (kľúč, stav, dôvod). ❌ má prednosť pred krokom 10, ⚠ tiež, ⏳ je strop.
#: „⚠ legacy → krok 10“ (NOA ladená, Volt Break, ON bias ORB, Daily open, ostatné) verdikt nemá.
SMERNICA_7: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("ibsentryes", "ibsentryesnet"), "❌", "IBS EZ ES: staré roky PF < 1 (0,75, 3/12, prahy v ATR)"),
    (("tks", "tksnet", "tksneteod"), "❌", "TKS: staré roky PF < 1 alebo medián OOS kandidátov ~1,0"),
    (("vwaporb", "vwaporbnet", "vwaporbneteod"), "❌", "VWAP ORB: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("nyvaes", "nyvaesnet"), "❌", "NY VA ES: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("ivb", "ivbes", "ivbmgc"), "❌", "IVB: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("noamgc", "noamgcnet"), "❌", "NOA MGC: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("sigmamgc", "sigmamgcnet", "sigmamym", "sigmamymnet"), "❌", "Sigma MGC/MYM: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("nqprecmgc",), "❌", "NQ Precision MGC: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("m2mnq",), "❌", "M2 MNQ: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("crt",), "❌", "CRT: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("sweepengulf",), "❌", "Sweep engulf MNQ: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("wpres",), "❌", "Williams R ES: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("flashorb",), "❌", "Flash ORB MNQ: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("vwapadxneteod",), "❌", "VWAP ADX EOD: staré roky PF < 1 alebo medián OOS ~1,0"),
    (("spravy", "spravynet", "spravyeur", "spravyeurnet"), "⚠",
     "SPRÁVY: legacy s negatívnym signálom, jediné čisté okno 2020/21 v strate (PF 0,66–0,97)"),
    (("ibsentry", "ibsentrynet", "ibsentryneteod", "ibsentrymym", "ibsentrymymnet"), "⚠", "IBS EZ MNQ/MYM: ⚠ do T1 (§7 P8)"),
    (("orb15es",), "⚠", "ORB 15/5 ES: ⚠ do T4b (§7 P8)"),
    (("mtkorb", "mtkorbnet"), "⏳", "MTK ORB MGC: staré roky in-sample (ladenie 2010–24), ostáva C"),
    (("mtkemas", "mtkemasnet", "mtkemases", "mtkemasesnet", "mtkemasmgc", "mtkemasmgcnet", "mtkemasmym",
      "mtkemasmymnet", "mtkemasbtc", "mtkemasbtcnet"), "⏳", "MTK EMAS: staré roky videla štúdia, ostáva C"),
    (("nocpon", "nocponmym"), "⏳", "Noc + pondelok: prieskum videl MNQ 2019–26, dôkaz len z C"),
    (("wpreur",), "⏳", "Williams R 6E: T4 (krok 10.1 na L 6E, PF < 1,05 → ❌), potom C"),
)


def _data_from_spravy() -> str | None:
    from tradebot.strategies.spravy.calendar import load

    return (load().get("coverage") or {}).get("from")


#: rodina -> od kedy existujú vonkajšie dáta, ktoré stratégia číta (kalendár správ); L pred nimi = netestovateľný
DATA_FROM: dict[str, Callable[[], str | None]] = {"spravy": _data_from_spravy}


@dataclass
class Job:
    key: str
    profile: str
    name: str = ""
    sha256: str | None = None
    family: str = ""
    hypothesis: str = ""
    pair: str = ""
    tf: str = ""
    market: str | None = None
    config_id: str | None = None
    params: dict[str, Any] = field(default_factory=dict)
    skip: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    verdict: dict[str, Any] | None = None

    @property
    def runnable(self) -> bool:
        return not self.skip


# -- zoznam profilov ----------------------------------------------------------- #

def load_list(spec: str) -> tuple[list[dict[str, Any]], str | None]:
    """Zoznam profilov z JSON súboru alebo z `kľúč=cesta,kľúč=cesta`. Vráti (položky, zdroj)."""
    p = Path(spec)
    if p.suffix == ".json" and p.is_file():
        data = json.loads(p.read_text(encoding="utf-8"))
        src = data.get("source") if isinstance(data, dict) else None
        items = data.get("profiles") if isinstance(data, dict) else data
        out = []
        for it in items or []:
            if isinstance(it, str):
                k, _, path = it.partition("=")
                out.append({"key": k.strip(), "profile": path.strip()})
            else:
                fx = it.get("fixture")
                kand = [it.get("profile"), *(fx if isinstance(fx, list) else [fx]), it.get("loc")]
                kand = [str(c) for c in kand if c and str(c).endswith(".json")]
                path = next((c for c in kand if _resolve(c).is_file()), kand[0] if kand else it.get("profile"))
                out.append({"key": it["key"], "profile": path, "sha256": it.get("sha256"),
                            **{k: it[k] for k in ("origin", "origin_sha256") if it.get(k)}})
        return out, src
    out = []
    for part in spec.split(","):
        if part.strip():
            k, _, path = part.partition("=")
            if not path:
                raise ValueError(f"položka {part!r}: čakám kľúč=cesta")
            out.append({"key": k.strip(), "profile": path.strip()})
    return out, None


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else REPO / p


# -- plán ------------------------------------------------------------------------ #

def _verdict_of(hypothesis: str, key: str, root: Path | None) -> dict[str, Any] | None:
    from .register import events

    last: dict[Any, dict[str, Any]] = {}
    for r in events(hypothesis, "verdict", root):
        if r.get("key") in (None, key):
            last[(r.get("key"), r.get("config_id"))] = r
    order = {"❌": 0, "⚠": 1, "⏳": 2}
    best = None
    for r in last.values():
        if r.get("status") in order and (best is None or order[r["status"]] < order[best["status"]]):
            best = r
    return best


def plan_one(item: dict[str, Any], *, root: Path | None = None, include_closed: bool = False) -> Job:
    """Jedna položka zoznamu -> Job s dôvodmi, prečo sa nespustí (`skip`), a príznakmi do správy (`flags`)."""
    from tradebot.core.config import load_profile
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import canonical_key, get_spec

    from . import engines
    from .register import MARKETS, REFERENCE_SPAN, config_of, family_root, l_timerange, market_of

    key = canonical_key(item["key"]) or item["key"]
    path = _resolve(str(item.get("profile") or ""))
    job = Job(key=key, profile=str(path), name=path.stem, sha256=item.get("sha256"))
    try:
        spec = get_spec(key)
    except KeyError as e:
        job.skip.append(str(e))
        return job
    job.family = family_root(key)
    job.hypothesis = f"legacy-{job.family}"
    if not path.is_file():
        job.skip.append(f"profil {path} neexistuje")
        return job
    if job.sha256 and _sha256(path) != job.sha256:
        job.skip.append("hash profilu nesedí so zoznamom (súbor sa zmenil)")
        return job
    data = json.loads(path.read_text(encoding="utf-8"))
    declared = data.get("_strategy")
    if declared and family_root(canonical_key(declared) or declared) != job.family:
        job.skip.append(f"profil patrí stratégii {declared}, nie {key}")
        return job
    inst_key = data.get("_instrument")
    if inst_key not in INSTRUMENTS:
        job.skip.append(f"profil nemá známy `_instrument` ({inst_key})")
        return job
    job.pair = INSTRUMENTS[inst_key].symbol
    job.tf = str(data.get("_timeframe") or spec.default_timeframe or "")
    job.market = market_of(job.pair)
    if job.name in EXCLUDE_PROFILES:
        job.skip.append(EXCLUDE_PROFILES[job.name])
    if job.market not in MARKETS:
        job.skip.append(f"pár {job.pair} nie je trh §1 (bez L niet kroku 10)")
        return job
    if spec.market and spec.market != job.market:
        job.skip.append(f"profil je pre {job.market}, stratégia {key} pre {spec.market} (zlý súbor profilu?)")
    if job.tf in ("1m", "1"):
        job.skip.append("1m graf (limity *MaxBars sú v baroch, stratégia sa na 1m nespúšťa)")
    for f in RR_FIELDS:
        v = data.get(f)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if v < RR_MIN:
                job.skip.append(f"{f} {v:g} < {RR_MIN:g} (RR nikdy pod 0,5)")
            elif v > RR_MAX:
                job.flags.append(f"{f} {v:g} mimo {RR_MIN:g}–{RR_MAX:g} (testuje sa tak, ako je)")
    l_od = l_timerange(job.market).split("-")[0]
    l_od_iso = f"{l_od[:4]}-{l_od[4:6]}-{l_od[6:]}"
    if job.family in DATA_FROM:
        od = DATA_FROM[job.family]()
        if od and od > l_od_iso:
            job.skip.append(f"vonkajšie dáta stratégie (kalendár) od {od}, L {job.market} od {l_od_iso} — netestovateľný")
    if l_od_iso >= REFERENCE_SPAN[0]:
        job.flags.append(f"L {job.market} leží celé v oknách ladenia legacy (od {REFERENCE_SPAN[0]}) — len informácia")
    else:
        job.flags.append(f"čisté (mimo ladenia) je len L pred {REFERENCE_SPAN[0]} — PF zvlášť v `pre_reference`")
    if key.endswith("eod"):
        job.flags.append("kópia EOD — s predlohou je to jedna informácia, nie dve nezávislé")
    try:
        cfg, _ = load_profile(str(path), strategy=key, engine=engines.MULTICHARTS)
        job.params = cfg.to_dict()
        job.config_id = config_of(key, job.pair, job.tf, job.params)
        for tp_f, sl_f in RR_PAIRS:
            tp, sl = job.params.get(tp_f), job.params.get(sl_f)
            if isinstance(tp, (int, float)) and isinstance(sl, (int, float)) and sl > 0:
                v = tp / sl
                if v < RR_MIN - 1e-12:
                    job.skip.append(f"{tp_f}/{sl_f} {tp:g}/{sl:g} = RR {v:.3g} < {RR_MIN:g} (RR nikdy pod 0,5)")
                elif v > RR_MAX + 1e-12:
                    job.flags.append(f"{tp_f}/{sl_f} = RR {v:.3g} mimo {RR_MIN:g}–{RR_MAX:g} (testuje sa tak, ako je)")
    except Exception as e:  # noqa: BLE001 — zlý profil nesmie zhodiť plán
        job.skip.append(f"profil sa nedá načítať: {type(e).__name__}: {e}")
        return job
    job.verdict = _verdict_of(job.hypothesis, key, root)
    if job.verdict and job.verdict.get("status") == "❌" and not include_closed:
        job.skip.append(f"smernica ❌: {job.verdict.get('reason')} (krok 10 ho nezdvihne)")
    return job


def plan(items: Iterable[dict[str, Any]], *, root: Path | None = None, include_closed: bool = False) -> list[Job]:
    return [plan_one(it, root=root, include_closed=include_closed) for it in items]


# -- hlavičky -------------------------------------------------------------------- #

#: Výnimka pod 50 obchodov za rok L (§16; pôvodne pod 75), ktorú schválil používateľ (rodina -> text do „## Výnimka“, 68_C C5)
FEW_TRADES_EXCEPTIONS = {
    "spravy": "Menej ako 50 obchodov za rok L (§16; SPRÁVY, rozhodnutie používateľa 4. 12. 2026, ako pri spravyeur 21. 11.).",
}


def header_text(hypothesis: str, jobs: Sequence[Job], source: str | None = None) -> str:
    """Hlavička `legacy-<rodina>.md` pre krok 10: všetky povinné časti a `## Krok 10` s konfiguráciami zo zoznamu."""
    from .register import KROK10_SECTION, l_timerange

    markets = sorted({j.market for j in jobs if j.market})
    lines = "\n".join(f"- `{j.key}` {j.pair} {j.tf}, profil `{j.name}`"
                      + (f" (sha256 `{j.sha256[:16]}`)" if j.sha256 else "") + f": config_id: `{j.config_id}`"
                      for j in jobs)
    return f"""# Hypotéza `{hypothesis}` (legacy, krok 10)

*Generované `python -m tester.legacy_gate headers`. Krok 10 SMERNICE V2 **bez hľadania**: legacy profil sa púšťa tak,
ako je, register pripustí len konfigurácie z „## {KROK10_SECTION}“. Commitni pred prvým behom; zmena po ňom = nová
hypotéza.*

## Dôvod edge
Legacy stratégia z webapp (stav k 27. 11. 2026). Dôvod edge nebol zapísaný pred ladením, preto len krok 10 (najviac 🟡).

## Zdroj
Profily z webapp pred „čistým základom“ ({source or "zoznam profilov kroku 10"}); parametre sa nemenia.

## Štúdie a výskumy
Žiadne nové. Legacy ladenie videlo referenčné okná 10/2021–9/2026; N rodiny je v pokuse `source: legacy`.

## Mriežka
Žiadna — krok 10 bez hľadania (žiadna mriežka, hyperopt, plató ani WF ladenie). Jedna konfigurácia na profil.

## Trhy
{", ".join(markets)}

## Obdobie L
{"; ".join(f"{m}: {l_timerange(m)}" for m in markets)} (bez trezoru, roka A a C; krok 1 na posledných {STEP1_WEEKS} týždňoch L)

## Hranice brán
Krok 10.1: krok 1 (utnutie dát a C# parita), krok 3 (fill v2, PF ≥ 1,15 na L, ≥ 50 obchodov v každom roku L), krok 9
(2× náklad, o sviečku neskôr, tercily ATR) a T2; DSR, PBO a haircut len informácia. Najviac 🟡.

## Typ vstupu a filter IBS + pin bar
Z profilu (legacy, neladí sa).

## Výnimka
{FEW_TRADES_EXCEPTIONS.get(hypothesis.removeprefix("legacy-"), "Žiadna.")}

## Bonus za ekonomický dôvod
Žiadny.

## {KROK10_SECTION}
{lines}
"""


def write_headers(jobs: Sequence[Job], *, root: Path | None = None, source: str | None = None,
                  write: bool = False, log=print) -> dict[str, str]:
    """Hlavičky pre rodiny spustiteľných položiek. Existujúcu hlavičku neprepíše (zmena po prvom behu = nová
    hypotéza); keď jej chýba konfigurácia zo zoznamu, povie to. Vráti {hypotéza: stav}."""
    from .register import header_krok10, header_path, header_problems

    by: dict[str, list[Job]] = {}
    for j in jobs:
        if j.runnable:
            by.setdefault(j.hypothesis, []).append(j)
    out = {}
    for hyp, js in sorted(by.items()):
        p = header_path(hyp, root)
        if p.exists():
            k10 = header_krok10(hyp, root) or set()
            chyba = [j.config_id for j in js if j.config_id not in k10]
            out[hyp] = "existuje" + (f", chýbajú konfigurácie {', '.join(map(str, chyba))} (doplniť ručne pred prvým "
                                     "behom, inak nová hypotéza)" if chyba else "")
            log(f"{hyp}: {out[hyp]}")
            continue
        text = header_text(hyp, js, source)
        problems = header_problems(text)
        if problems:                       # pojistka: generovaná hlavička musí prejsť kontrolou registra
            raise RuntimeError(f"{hyp}: generovaná hlavička nie je hotová — " + "; ".join(problems))
        if write:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
            out[hyp] = "zapísaná"
        else:
            out[hyp] = "nová (bez --write sa nezapíše)"
        log(f"{hyp}: {out[hyp]} — {len(js)} konfigurácií")
    return out


# -- verdikty zo smernice §7 ------------------------------------------------------ #

def verdict_rows(root: Path | None = None) -> list[dict[str, Any]]:
    """Udalosti `verdict` z tabuľky §7 pre kľúče, ktoré **ešte žiadny verdikt nemajú** (68_C C4: neskorší verdikt,
    napr. zrušenie ⚠ po T1, sa opätovným `--apply` nevráti)."""
    from tradebot.strategies import STRATEGIES

    from .register import DELETED_FAMILIES, _jsonl, events, family_root

    out = []
    for keys, st, reason in SMERNICA_7:
        for k in keys:
            if k not in STRATEGIES and k not in DELETED_FAMILIES:
                continue
            hyp = f"legacy-{family_root(k)}"
            if any(r.get("key") == k for r in events(hyp, "verdict", root)):
                continue
            out.append({"hypothesis": hyp, "key": k, "status": st, "reason": reason, "source": _SRC7,
                        "registered": _jsonl(hyp, root).exists()})
    return out


def write_verdict(hypothesis: str, key: str | None, status: str, reason: str, source: str, *,
                  config_id: str | None = None, root: Path | None = None) -> dict[str, Any]:
    """Jeden verdikt (❌ / ⚠ / ⏳, alebo „“ = zrušenie) do registra — výsledok T1, T4b, rozhodnutie používateľa."""
    from .register import RegisterError, _jsonl, append_event

    if not _jsonl(hypothesis, root).exists():
        raise RegisterError(f"hypotéza {hypothesis} v registri nie je")
    data: dict[str, Any] = {"key": key, "status": status, "reason": reason, "source": source}
    if config_id:
        data["config_id"] = config_id
    return append_event(hypothesis, "verdict", data, root)


def apply_verdicts(rows: Sequence[dict[str, Any]], root: Path | None = None) -> int:
    """Zapíše verdikty (len do hypotéz, ktoré v registri už sú — legacy N zapisuje `register legacy-all`)."""
    from .register import append_event

    n = 0
    for r in rows:
        if not r["registered"]:
            continue
        append_event(r["hypothesis"], "verdict", {"key": r["key"], "status": r["status"], "reason": r["reason"],
                                                  "source": r["source"]}, root)
        n += 1
    return n


# -- krok 1 ------------------------------------------------------------------------ #

def step1_window(market: str, weeks: int = STEP1_WEEKS) -> tuple[str, str]:
    """(od, do) YYYYMMDD — posledných `weeks` týždňov L trhu (koniec bez), celé vnútri L."""
    from .register import l_timerange, zones

    a, b = l_timerange(market).split("-")
    end = date(int(b[:4]), int(b[4:6]), int(b[6:]))
    start = max(end - timedelta(weeks=weeks), date(int(a[:4]), int(a[4:6]), int(a[6:])))
    w = (start.strftime("%Y%m%d"), end.strftime("%Y%m%d"))
    if zones(f"{w[0]}-{w[1]}", market) != ["L"]:          # pojistka: krok 1 nikdy na trezore ani v roku A
        raise RuntimeError(f"okno kroku 1 {w} nie je celé v L {market}")
    return w


def _plain_profile(profile: Any) -> Any:
    """Profil kópie (EOD, …) bez `_strategy` — ten istý profil pre predlohu aj C# port, inak ho predloha odmietne."""
    import tempfile
    from pathlib import Path

    if not profile or not str(profile).endswith(".json") or not Path(profile).is_file():
        return profile
    data = json.loads(Path(profile).read_text(encoding="utf-8"))
    if "_strategy" not in data:
        return profile
    data.pop("_strategy")
    out = Path(tempfile.mkdtemp(prefix="parita-")) / Path(profile).name
    out.write_text(json.dumps(data), encoding="utf-8")
    return str(out)


def _parity_keys(key: str) -> tuple[str, str] | None:
    """(Python predloha, C# kľúč) pre paritu, alebo None (stratégia bez C#). Kópia EOD nemá Python predlohu:
    porovná sa jej C# základ bez EOD (obal EOD stráži `test_csharp_eod.py`)."""
    from tradebot.strategies import STRATEGIES

    spec = STRATEGIES.get(key)
    if spec is None or not spec.csharp_dir:
        return None
    cs = key
    if key.endswith("eod") and key[:-3] in STRATEGIES and STRATEGIES[key[:-3]].csharp_dir:
        cs = key[:-3]
    py = STRATEGIES[cs].base_key
    seen = set()
    while py and py in STRATEGIES and STRATEGIES[py].csharp_dir and py not in seen:
        seen.add(py)
        py = STRATEGIES[py].base_key
    return (py, cs) if py else None


def _exchange_of(pair: str) -> str | None:
    from tradebot.core.types import INSTRUMENTS

    from .compare.scan_zones import _PAIRS
    from .webapp.market import instrument_for_pair

    inst = instrument_for_pair(pair)
    return next((ex for ex, k in _PAIRS.items() if k == inst and INSTRUMENTS[k].symbol == pair), None)


def run_step1(job: Job, *, lookahead=None, parity=None, root: Path | None = None) -> dict[str, Any]:
    """Krok 1 na okne vnútri L: utnutie dát (1b, 1c) a pri C# stratégii parita bar po bare s predlohou.
    `passed` True / False, None = nezmerané (chyba behu). Obe idú v režime `--roll-adjust` hypotézy `job.hypothesis`
    z registra `root` (U5.2 bod 6)."""
    from tradebot.core.candles import timeframe_minutes

    from .register import roll_adjust_for

    a, b = step1_window(str(job.market))
    mode = roll_adjust_for(getattr(job, "hypothesis", None), None, root, key=job.key, pair=job.pair)
    out: dict[str, Any] = {"window": f"{a}-{b}", "key": job.key, "roll_adjust": mode}
    if lookahead is None:
        from .lookahead import check_strategy as lookahead
    la = lookahead(job.key, a, b, profile=job.profile, roll_adjust=mode)
    out["roll_adjust"] = la.get("roll_adjust") or mode      # režim, v ktorom beh naozaj išiel (bez príznaku off)
    out["lookahead"] = {k: la.get(k) for k in ("status", "signal_bars", "bars", "error")}
    out["lookahead"]["cuts"] = len(la.get("cuts") or [])
    out["lookahead"]["diffs"] = (la.get("diffs") or [])[:3]
    ok_la = {"OK": True, "LOOKAHEAD": False}.get(str(la.get("status")))
    pk = _parity_keys(job.key)
    ok_par: bool | None = True
    if pk is None:
        out["parity"] = None                   # stratégia bez C#: krok 1 = len utnutie dát
    else:
        try:
            if parity is None:
                from tradebot.adapters.csharp import build as csbuild

                from .compare.csharp_parity import compare as parity

                csbuild.ensure_built()
            ex = _exchange_of(job.pair)
            if ex is None:
                raise RuntimeError(f"pre {job.pair} nie je zdroj sviečok parity")
            # 68_C C1: `compare` berie `date_to` vrátane celého dňa — posiela sa posledný deň okna (b − 1 deň),
            # inak by parita siahla deň do trezoru alebo roku A
            last = date(int(b[:4]), int(b[4:6]), int(b[6:])) - timedelta(days=1)
            res = parity(pk[0], pk[1], _plain_profile(job.profile), ex, timeframe_minutes(job.tf),
                         f"{a[:4]}-{a[4:6]}-{a[6:]}", last.isoformat(), roll_adjust=mode)
            mm = list(res.get("mismatches") or [])
            out["parity"] = {"python": pk[0], "csharp": pk[1], "counts": res.get("counts"),
                             "mismatches": [str(m)[:300] for m in mm[:3]], "ok": not mm}
            ok_par = not mm
        except (Exception, SystemExit) as e:  # noqa: BLE001 — chýbajúce dáta / kompilátor = nezmerané
            out["parity"] = {"python": pk[0], "csharp": pk[1], "error": f"{type(e).__name__}: {e}"[:300]}
            ok_par = None
    if ok_la is False or ok_par is False:
        out["passed"] = False
    elif ok_la is None or ok_par is None:
        out["passed"] = None
    else:
        out["passed"] = True
    return out


# -- beh --------------------------------------------------------------------------- #

#: odolnosť kroku 10: fee behu, 2× náklad, vstup o sviečku neskôr, fill v2 a skip-roll auto, bez testu proti náhode
ROBUST_ARGS: dict[str, Any] = {"fee": 1.755e-05, "fee_mult": 2.0, "delay": 1, "fill": None, "skip_roll": "auto"}


def robust_payload(job: Job) -> dict[str, Any]:
    """Zadanie merania odolnosti jednej konfigurácie pre hub (`tester.hub.robustjob`) — tie isté argumenty ako
    lokálny `run_job`, okná L trhu."""
    from .hub.robustjob import build_payload
    from .register import l_windows, roll_adjust_for

    a = ROBUST_ARGS
    return build_payload(job.profile, job.pair, job.tf, a["fee"], windows=l_windows(str(job.market)),
                         fee_mult=a["fee_mult"], delay=a["delay"], fill=a["fill"], skip_roll=a["skip_roll"],
                         nulltest=None, strategy=job.key, note=f"krok 10 {job.hypothesis} {job.name}",
                         roll_adjust=roll_adjust_for(job.hypothesis, None, key=job.key, pair=job.pair))


def run_job(job: Job, ctx: dict[str, Any], *, robustness_fn=None, step1_fn=None, m1=None,
            measurement: Callable[[], dict[str, Any]] | None = None) -> dict[str, Any]:
    """Krok 1 a odolnosť jednej konfigurácie (bez zápisu; zapisuje hlavný proces). `ctx` = N, N_eff, PBO, pokusy
    a ekonomický bonus z registra. `measurement` = výsledok merania z hubu (`robustjob.Batch.result`): behy
    emulátora sa lokálne nepúšťajú, len sa overí, že agent mal tie isté 1m dáta."""
    import pandas as pd

    from tradebot.core.types import INSTRUMENTS

    from . import engines
    from .register import check_windows, l_windows, roll_adjust_for
    from .webapp.market import instrument_for_pair

    res: dict[str, Any] = {"job": asdict(job)}
    try:
        res["step1"] = (step1_fn or run_step1)(job)
        okna = l_windows(str(job.market))
        check_windows(okna, job.market, "krok 10")      # pojistka: len L
        # výsledok z hubu sa vyzdvihne (a potvrdí) hneď, aj keď ho kontrola dát nižšie nepustí do registra
        got = measurement() if measurement is not None else None
        if m1 is None:
            m1 = pd.read_feather(engines.one_minute_file(INSTRUMENTS[instrument_for_pair(job.pair)]))
        first = str(pd.to_datetime(m1["date"].iloc[0], utc=True).date()).replace("-", "")
        if first > okna[0].split("-")[0]:
            gap = (pd.Timestamp(first) - pd.Timestamp(okna[0].split("-")[0])).days
            if gap > 7:
                res["error"] = f"1m dáta {job.pair} začínajú {first}, L {job.market} od {okna[0][:8]} — netestovateľný"
                return res
        if robustness_fn is None:
            from .robust import robustness as robustness_fn
        a = ROBUST_ARGS
        kw: dict[str, Any] = {}
        if got is not None:
            from .hub.robustjob import check_data

            if (problem := check_data(got, m1, okna)):
                res["error"] = problem
                return res
            from .robust import expected_roll_mode

            try:
                chcem = expected_roll_mode(job.profile, job.pair,
                                           roll_adjust_for(job.hypothesis, None, key=job.key, pair=job.pair), job.key)
            except (OSError, ValueError):   # profil sa nenačíta: odolnosť nižšie spadne s vlastnou chybou
                chcem = got["measurement"].get("roll_adjust") or "off"
            if (got["measurement"].get("roll_adjust") or "off") != chcem:
                res["error"] = (f"meranie z hubu je v režime --roll-adjust {got['measurement'].get('roll_adjust') or 'off'}, "
                                f"čaká sa {chcem}")
                return res
            kw["measurement"] = got["measurement"]
            res["hub"] = got.get("job")
        rep = robustness_fn(job.profile, job.pair, job.tf, a["fee"], ctx["N"], fee_mult=a["fee_mult"], delay=a["delay"],
                            m1=m1, windows=okna, pbo=ctx.get("pbo"), n_eff=ctx["N_eff"],
                            economic=ctx.get("economic", False), fill=a["fill"], skip_roll=a["skip_roll"],
                            register_rows=ctx.get("rows"), nulltest_iterations=None, strategy=job.key,
                            log=lambda *_: None, roll_adjust=roll_adjust_for(job.hypothesis, None, key=job.key, pair=job.pair),
                            **kw)
        res["report"] = rep
        res["windows"] = okna
    except Exception as e:  # noqa: BLE001 — chyba jedného profilu nesmie zhodiť dávku
        import traceback

        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()[-1500:]
    return res


def _ctx_of(hypothesis: str, root: Path | None) -> dict[str, Any]:
    from .overfit import pbo_of_register
    from .register import attempts, header_flags, n_eff, n_trials

    rows = attempts(hypothesis, root)
    pb = pbo_of_register(rows)
    return {"N": max(1, n_trials(rows)), "N_eff": max(1, n_eff(rows)), "pbo": None if pb is None else pb["pbo"],
            "rows": rows, "economic": bool(header_flags(hypothesis, root)["economic"])}


def _record(res: dict[str, Any], job: Job, source: str | None, root: Path | None) -> dict[str, Any]:
    """Zápis výsledku do registra (krok 1, odolnosť) a stav konfigurácie z registra."""
    from .overfit import record_robust, status_of_register
    from .register import append_event

    if res.get("step1") is not None:
        append_event(job.hypothesis, "step1", {**res["step1"], "config_id": job.config_id, "profile": job.name}, root)
    rep = res.get("report")
    if rep is not None:
        x = dict(rep.extra)
        x["krok10"] = {"profile": job.name, "sha256": job.sha256, "source": source, "flags": job.flags}
        record_robust(job.hypothesis, rep, cost=x.get("cost"), extra=x, root=root,
                      config={"key": job.key, "pair": job.pair, "tf": job.tf, "params": job.params},
                      fee_mult=2.0, windows=res.get("windows"), market=job.market)
    return status_of_register(job.hypothesis, root, config=job.config_id)


def run(jobs: Sequence[Job], *, jobs_n: int = 1, root: Path | None = None, source: str | None = None,
        require=None, log=print, worker=None, remote: Any = None) -> list[dict[str, Any]]:
    """Spustí krok 10.1 pre spustiteľné položky. Hlavička rodiny musí byť commitnutá a konfigurácia v jej
    „## Krok 10“. Výpočet ide v `jobs_n` procesoch, zápis do registra len v hlavnom procese.

    `remote` = dávka hubu (`tester.hub.robustjob.Batch`): merania odolnosti všetkých položiek sa zadajú hneď na
    headless agentov, krok 1 beží lokálne a výsledky sa zapisujú do registra v poradí zoznamu."""
    from concurrent.futures import ProcessPoolExecutor

    from .register import RegisterError, header_krok10, require_header

    require = require or require_header
    ready: list[Job] = []
    for j in jobs:
        if not j.runnable:
            continue
        try:
            require(j.hypothesis, root)
        except RegisterError as e:
            j.skip.append(str(e))
            continue
        if j.config_id not in (header_krok10(j.hypothesis, root) or set()):
            j.skip.append(f"konfigurácia {j.config_id} nie je v „## Krok 10“ hlavičky {j.hypothesis}")
            continue
        ready.append(j)
    ctxs = {h: _ctx_of(h, root) for h in sorted({j.hypothesis for j in ready})}
    worker = worker or run_job
    out: list[dict[str, Any]] = []
    step1_fail: list[Job] = []

    def done(j: Job, res: dict[str, Any]) -> None:
        st = _record(res, j, source, root)
        res["status"] = {k: st.get(k) for k in ("status", "reason", "missing", "failed", "na", "config_id")}
        rep = res.get("report")
        pf = getattr(rep, "total", {}).get("pf") if rep is not None else None
        if (res.get("step1") or {}).get("passed") is False:
            step1_fail.append(j)
        log(f"{j.key:16s} {j.name[:40]:40s} {st['status']} {st['reason']}"
            + (f" | PF L {pf:.2f}" if pf is not None else "") + (f" | chyba: {res['error']}" if res.get("error") else ""))
        out.append(res)

    if remote is not None:
        for i, j in enumerate(ready):
            remote.add(i, robust_payload(j))
        for i, j in enumerate(ready):
            done(j, worker(j, ctxs[j.hypothesis], measurement=lambda i=i: remote.result(i)))
    elif jobs_n <= 1:
        for j in ready:
            done(j, worker(j, ctxs[j.hypothesis]))
    else:
        with ProcessPoolExecutor(max_workers=jobs_n) as ex:
            futs = {ex.submit(worker, j, ctxs[j.hypothesis]): j for j in ready}
            from concurrent.futures import as_completed

            for f in as_completed(futs):
                done(futs[f], f.result())
    if step1_fail:      # 68_C C10: krok 1 neprešiel = chyba kódu (⏳), nie dôkaz proti edge — zvlášť v správe
        log("KROK 1 NEPREŠIEL (utnutie dát alebo parita; stav ⏳, opraviť kód a pustiť znova):")
        for j in step1_fail:
            log(f"  {j.key} {j.name} ({j.hypothesis}, {j.config_id})")
    return out


# -- T1 a T4b (§7 P8) ------------------------------------------------------------- #

_FX = "tester/tests/fixtures/profiles/_tester/"
#: T1 IBS EZ MNQ/MYM (68_C): prahy v bodoch a tickoch × pomer mediánu denného ATR(14) okna T1 k oknu ladenia
#: 10/2021–9/2025 (`tester.matrix.median_atr`, zmerané C 4. 12. 2026); pct, atr a *MaxBars sa nemenia
T1 = (
    {"market": "MNQ", "key": "ibsentrynet", "profile": _FX + "SMERNICE_CS_IBS_Entry_Zone_1.json", "pair": "MNQ/USD",
     "ratio": 0.686, "windows": ("20190601-20200601", "20200601-20210601", "20210601-20211001")},
    {"market": "MYM", "key": "ibsentrymymnet", "profile": _FX + "PRESIEL_SMERNICAMI_IBS_EZ_MYM_1.json", "pair": "MYM/USD",
     "ratio": 0.845, "windows": ("20190602-20200601", "20200601-20210601", "20210601-20211001")},
)
T1_KEYS = ("ibsentry", "ibsentrynet", "ibsentryneteod", "ibsentrymym", "ibsentrymymnet")
T1_PF_MIN, T1_YEARS_MIN = 1.10, 2
#: T4b ORB 15/5 ES len na L 2015-01 – 2021-09 (2010–14 je trezor). Fill v2 má pre ES 1 tick sklzu na stop a market,
#: teda „+1 tick“ T4b (myslenej proti v1) — beží v2 bez prepínača (rozhodnutie koordinátora 4. 12. 2026)
T4B = {"market": "ES", "key": "orb15es", "profile": _FX + "PRESIEL_SMERNICAMI_ORB_15_5_ES_1.json", "pair": "ES/USD",
       "windows": ("20150101-20160101", "20160101-20170101", "20170101-20180101", "20180101-20190101",
                   "20190101-20200101", "20200101-20210101", "20210101-20211001")}
_SRC_T = "SMERNICA V2 §7 P8 {t} (python -m tester.legacy_gate {c})"


def scale_sizes(key: str, params: dict[str, Any], ratio: float) -> tuple[dict[str, Any], list[str]]:
    """Polia `SIZE_FIELDS` v jednotke abs a ticks × `ratio` (ticky zaokrúhlené, aspoň 1); ostatné bez zmeny."""
    from tradebot.strategies import get_spec

    from .matrix import _unit_of, _value_of

    cls = get_spec(key).config_cls
    out, zmeny = {}, []
    for name in cls.SIZE_FIELDS:
        unit = _unit_of(params, name, cls)
        v = _value_of(params, name)
        if unit not in ("abs", "ticks") or not v or v <= 0:
            continue
        nova = max(1.0, float(round(v * ratio))) if unit == "ticks" else round(v * ratio, 6)
        out[name] = {"value": nova, "unit": unit} if isinstance(params.get(name), dict) else nova
        zmeny.append(f"{name}: {v:g} → {nova:g} {unit}")
    return out, zmeny


def emulate_windows(profile: str, key: str, pair: str, windows: Sequence[str], overrides: dict[str, Any] | None = None,
                    *, m1=None, roll_adjust: str = "off") -> dict[str, Any]:
    """Profil na oknách (len L, fill v2, skip-roll auto): PF a obchody po oknách a spolu. `roll_adjust` = režim
    hypotézy (T1, T4b ho dosadia z registra); `on` platí len pre stratégiu s `roll_adjusted` na nástroji s rollmi
    (`robust.roll_mode_of`) a vtedy `auto` okná rollu nedá (`rolls.resolve(adjusted=)`)."""
    import pandas as pd

    from tradebot.adapters.multicharts.emulator import emulate, rows_from_trades
    from tradebot.core.candles import timeframe_minutes
    from tradebot.core.config import load_profile
    from tradebot.core.fill import resolve as fill_resolve
    from tradebot.core.rolls import resolve as rolls_resolve
    from tradebot.core.types import INSTRUMENTS

    from . import engines
    from .register import check_windows, market_of
    from .robust import _ms, _pf, roll_mode_of
    from .webapp.market import instrument_for_pair

    check_windows(windows, market_of(pair), "T1/T4b")                 # len L: nikdy trezor ani rok A
    path = str(_resolve(profile))
    cfg, _ = load_profile(path, strategy=key, engine=engines.MULTICHARTS)
    if overrides:
        cfg = type(cfg).from_dict({**cfg.to_dict(), **overrides})
    tf = str(json.loads(Path(path).read_text(encoding="utf-8")).get("_timeframe") or "5m")
    inst_key = instrument_for_pair(pair)
    inst = INSTRUMENTS[inst_key]
    if m1 is None:
        m1 = pd.read_feather(engines.one_minute_file(inst))
    fm, mode = fill_resolve(None, inst_key, log=lambda *_: None)
    roll = roll_mode_of(cfg, inst, roll_adjust)
    blocked = rolls_resolve("auto", key, inst, cfg, adjusted=roll == "on")
    vsetky, okna = [], []
    for w in windows:
        a, b = w.split("-")
        res, _ = emulate(cfg, inst, m1, timeframe_minutes(tf), from_ms=_ms(a), to_ms=_ms(b), fee=1.755e-05,
                         blocked=blocked, fill=fm, roll_adjust=roll)
        rows = rows_from_trades(res.trades, inst, 1.755e-05)
        vsetky += rows
        okna.append({"window": w, "trades": len(rows), "pf": _pf(rows) if rows else None,
                     "pnl": sum(r["profit_abs"] for r in rows)})
    return {"key": key, "pair": pair, "tf": tf, "fill": mode, "roll_adjust": roll, "windows": okna, "trades": len(vsetky),
            "pf": _pf(vsetky) if vsetky else None}


def _t_roll(t: dict[str, Any], root: Path | None) -> str:
    """Režim `--roll-adjust` testu T1/T4b = režim legacy hypotézy rodiny z registra `root` (U5.2 bod 6)."""
    from .register import family_root, roll_adjust_for

    return roll_adjust_for(f"legacy-{family_root(t['key'])}", None, root, key=t["key"], pair=t["pair"])


def t1(run_fn=emulate_windows, root: Path | None = None) -> dict[str, Any]:
    """T1: PF ≥ 1,10 a ≥ 2 z 3 rokov v pluse na **oboch** trhoch, inak ❌ pre celé IBS EZ MNQ/MYM; prešlo = zrušenie
    „⚠ do T1“ (ďalej krok 10)."""
    from tradebot.core.config import load_profile

    from . import engines
    from .register import family_root

    trhy = []
    for t in T1:
        cfg, _ = load_profile(str(_resolve(t["profile"])), strategy=t["key"], engine=engines.MULTICHARTS)
        over, zmeny = scale_sizes(t["key"], cfg.to_dict(), t["ratio"])
        r = run_fn(t["profile"], t["key"], t["pair"], t["windows"], over, roll_adjust=_t_roll(t, root))
        plus = sum(1 for w in r["windows"] if (w.get("pnl") or 0) > 0)
        ok = r.get("pf") is not None and r["pf"] >= T1_PF_MIN and plus >= T1_YEARS_MIN
        trhy.append({**r, "market": t["market"], "ratio": t["ratio"], "scaled": zmeny, "years_plus": plus, "passed": ok})
    pas = all(x["passed"] for x in trhy)
    txt = "; ".join(f"{x['market']} PF {x['pf'] if x['pf'] is None else round(x['pf'], 3)}, {x['years_plus']}/"
                    f"{len(x['windows'])} r. v pluse" for x in trhy)
    st, why = ("", f"T1 prešiel ({txt}) — ďalej krok 10") if pas else ("❌", f"T1 neprešiel ({txt})")
    src = _SRC_T.format(t="T1", c="t1")
    return {"test": "T1", "passed": pas, "markets": trhy,
            "verdicts": [{"hypothesis": f"legacy-{family_root(k)}", "key": k, "status": st, "reason": why,
                          "source": src} for k in T1_KEYS]}


def t4b(run_fn=emulate_windows, root: Path | None = None) -> dict[str, Any]:
    """T4b: PF < 1,00 → ❌, 1,00–1,03 → ⏳, ≥ 1,03 → zrušenie „⚠ do T4b“ (T4b vie len zamietnuť)."""
    from .register import family_root

    t = T4B
    r = run_fn(t["profile"], t["key"], t["pair"], t["windows"], None, roll_adjust=_t_roll(t, root))
    pf = r.get("pf")
    if pf is None or pf < 1.0:
        st = "❌"
    elif pf < 1.03:
        st = "⏳"
    else:
        st = ""
    why = f"T4b ORB 15/5 ES L 2015-01–2021-09 fill v2: PF {pf if pf is None else round(pf, 3)}, {r['trades']} obch"
    if r.get("roll_adjust"):
        why += f", --roll-adjust {r['roll_adjust']}"            # z ktorého radu je PF (U5.2 bod 6)
    return {"test": "T4b", **r, "verdicts": [{"hypothesis": f"legacy-{family_root(t['key'])}", "key": t["key"],
                                              "status": st, "reason": why, "source": _SRC_T.format(t="T4b", c="t4b")}]}


# -- stav kroku 10 na stránku výsledkov a do webapp (73_B) --------------------------- #

SOURCE_REV = "4929f9510^"


def _f(v: float | None, d: int = 2) -> str:
    return "—" if v is None else f"{v:.{d}f}".replace(".", ",")


def report(items: Iterable[dict[str, Any]], *, root: Path | None = None) -> list[dict[str, Any]]:
    """Riadok na profil zoznamu: stav **len z registra** (`status_of_register`, bez zápisu), dôvod, PF na L (fill v2),
    obchody, WR, PF pred 10/2021 a PF po rokoch L z udalosti `robust` tej istej konfigurácie. Nespustené profily majú
    stav z registra (verdikt §7, T1/T4b) a dôvod z plánu. Tie isté čísla idú na stránku aj do webapp."""
    from tradebot.strategies import get_spec

    from .overfit import status_of_register
    from .register import events

    out = []
    for it in items:
        j = plan_one(it, root=root, include_closed=True)
        row: dict[str, Any] = {"key": j.key, "name": j.name, "hypothesis": j.hypothesis, "market": j.market,
                               "tf": j.tf, "pair": j.pair, "config_id": j.config_id, "origin": it.get("origin"),
                               "origin_sha256": it.get("origin_sha256"), "flags": j.flags,
                               "title": get_spec(j.key).title if j.family else j.key}
        if not j.hypothesis or not j.config_id:
            row.update(status="⏳", reason="; ".join(j.skip) or "profil sa nedá načítať", run=False)
            out.append(row)
            continue
        st = status_of_register(j.hypothesis, root, record=False, config=j.config_id, key=j.key)
        rb = [r for r in events(j.hypothesis, "robust", root) if r.get("config_id") == j.config_id]
        s1 = [r for r in events(j.hypothesis, "step1", root) if r.get("config_id") == j.config_id]
        rb_ = rb[-1] if rb else {}
        pre = rb_.get("pre_reference") or {}
        row.update(status=st["status"], reason=st["reason"], run=bool(rb), status_full=st,
                   not_run=[x for x in j.skip if not x.startswith("smernica ❌")] if not rb else [],
                   pf=rb_.get("pf"), trades=rb_.get("trades"), trades_per_year=rb_.get("trades_per_year"),
                   wr=rb_.get("wr"), pf_pre=pre.get("pf"), trades_pre=pre.get("trades"),
                   years={w: y.get("pf") for w, y in (rb_.get("step3_years") or {}).items()},
                   robust=rb_.get("verdict"), step1=(s1[-1].get("passed") if s1 else None))
        out.append(row)
    return out


def title_of(row: dict[str, Any]) -> str:
    """`_title` profilu vo webapp — čísla z registra (PF na L fill v2), nikdy rok A; formát pre `title_metrics`."""
    parts = [f"KROK 10 {row['status']}", row["title"]]
    if row.get("pf") is not None:
        parts += [f"PF {_f(row['pf'])}", f"WR {round(row.get('wr') or 0)} %",
                  f"{round(row.get('trades_per_year') or 0)} obch/rok"]
    parts.append(f"{row.get('market') or '?'} {row.get('tf') or ''}".strip())
    if row.get("pf_pre") is not None:
        parts.append(f"pred 10/2021 PF {_f(row['pf_pre'])}")
    if not row.get("run"):
        parts.append("nespustené")
    return " · ".join(parts)


def _origin_text(row: dict[str, Any]) -> str:
    import subprocess

    blob = subprocess.run(["git", "show", f"{SOURCE_REV}:{row['origin']}"], cwd=REPO, capture_output=True, check=True).stdout
    if row.get("origin_sha256") and hashlib.sha256(blob).hexdigest() != row["origin_sha256"]:
        raise RuntimeError(f"{row['origin']}: blob v gite nesedí so sha256 zoznamu")
    return blob.decode("utf-8")


def _params(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if not k.startswith("_")}


def publish_webapp(rows: Sequence[dict[str, Any]], *, root: Path | None = None, repo: Path | None = None,
                   selection: Path | None = None, origin_text=None, write: bool = False, log=print) -> list[str]:
    """Profily kroku 10 do webapp: súbor na pôvodnom mieste (`origin`, chýbajúci sa obnoví z gitu `SOURCE_REV`),
    mení sa **len** `_title`, `_robust` (kópia stavu z registra, `overfit.profile_view`) a `_krok10`; parametre nie
    (overí sa). Meno profilu sa pridá do `webapp_vyber.json`. Nič sa nemaže. Vráti zapísané cesty."""
    from tester.atomic import write_json_atomic
    from tradebot.core.paths import WEBAPP_SELECTION

    from .overfit import profile_view

    repo = Path(repo or REPO)
    sel_path = Path(selection or WEBAPP_SELECTION)
    origin_text = origin_text or _origin_text
    done = []
    sel = json.loads(sel_path.read_text(encoding="utf-8")) if sel_path.exists() else {"strategies": {}}
    for r in rows:
        if not r.get("origin"):
            log(f"{r['key']} {r['name']}: bez pôvodnej cesty — preskočené")
            continue
        path = repo / r["origin"]
        orig = json.loads(origin_text(r))
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else dict(orig)
        if _params(data) != _params(orig):
            raise RuntimeError(f"{path}: parametre sa líšia od {SOURCE_REV} — nemením (profil niekto upravil)")
        old = data.get("_krok10", {}).get("old_title", data.get("_title"))
        data["_title"] = title_of(r)
        data["_krok10"] = {"status": r["status"], "reason": r["reason"], "hypothesis": r["hypothesis"],
                           "config_id": r["config_id"], "pf_l": r.get("pf"), "trades": r.get("trades"),
                           "pf_pre_2021_10": r.get("pf_pre"), "run": r.get("run"), "not_run": r.get("not_run"),
                           "date": date.today().isoformat(), "source": SOURCE_REV, "old_title": old}
        if r.get("status_full"):
            data["_robust"] = profile_view(r["hypothesis"], r["status_full"], root)
        if _params(data) != _params(orig):                      # poistka: parametre sa nikdy nemenia
            raise RuntimeError(f"{path}: zmena parametrov — nezapísané")
        # výber: pod kľúčom zoznamu aj pod `_strategy` súboru (profil C# portu býva uložený pod predlohou — webapp ho
        # ukazuje podľa `_strategy`; stav pred 27. 11.: strategies[<net>] aj dole[<predloha>])
        for k in dict.fromkeys([r["key"], data.get("_strategy") or r["key"]]):
            sec = "strategies" if k in (sel.get("strategies") or {}) or k == r["key"] else "dole"
            names = sel.setdefault(sec, {}).setdefault(k, [])
            if r["name"] not in names:
                names.append(r["name"])
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            write_json_atomic(path, data, indent=1)
        done.append(str(path))
        log(f"{'zapísané' if write else 'nasucho'} {r['key']:16s} {r['status']} {path.relative_to(repo)}")
    if write:
        write_json_atomic(sel_path, sel, indent=1)
    return done


# -- CLI --------------------------------------------------------------------------- #

def _print_plan(jobs: Sequence[Job], log=print) -> None:
    for j in jobs:
        head = f"{'BEŽÍ ' if j.runnable else 'NIE  '} {j.key:16s} {j.name[:44]:44s} {j.hypothesis:20s} {j.market or '?':4s} {j.tf:4s}"
        log(head + (f" {j.config_id}" if j.config_id else ""))
        for s in j.skip:
            log(f"      nespustí sa: {s}")
        for f in j.flags:
            log(f"      príznak: {f}")
        if j.verdict and j.verdict.get("status") != "❌":
            log(f"      smernica {j.verdict.get('status')}: {j.verdict.get('reason')} (má prednosť pred krokom 10)")
    n = sum(1 for j in jobs if j.runnable)
    log(f"spolu {len(jobs)} profilov, spustiteľných {n}, rodín {len({j.hypothesis for j in jobs if j.runnable})}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tester.legacy_gate", description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", help="adresár registra (default tester/register)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, hlp in (("plan", "čo by bežalo a prečo nie"), ("headers", "hlavičky legacy-<rodina>.md"),
                      ("run", "krok 10.1 do registra")):
        p = sub.add_parser(name, help=hlp)
        p.add_argument("--profiles", required=True, help="JSON zoznam alebo kľúč=cesta,kľúč=cesta")
        p.add_argument("--include-closed", action="store_true",
                       help="pustiť aj profily s ❌ zo smernice (len informácia; stav ostane ❌)")
        if name == "headers":
            p.add_argument("--write", action="store_true", help="zapísať nové hlavičky (inak len vypíše)")
        if name == "run":
            p.add_argument("--jobs", type=int, default=1,
                           help="súbežných procesov (Mac mini najviac 2, kým na ňom pracuje používateľ; MacBooky nie)")
            p.add_argument("--json", help="zapíš súhrn do JSON")
            p.add_argument("--remote", action="store_true",
                           help="merania odolnosti na headless agentoch hubu (krok 1 a zápis do registra lokálne)")
            p.add_argument("--plan-total", type=int, help="s --remote: koľko výpočtov dávka spolu dá (karta Hub)")
            p.add_argument("--plan-done", type=int, help="s --remote: koľko z plánu je už hotových")
            p.add_argument("--max-wait", type=float, metavar="MIN", help="s --remote: najdlhšie čakanie vo fronte")
            p.add_argument("--max-runtime", type=float, metavar="MIN",
                           help="s --remote: strop na čas merania (predvolene 3× odhad, najmenej 60 min)")
    rp = sub.add_parser("report", help="stav kroku 10 každého profilu zoznamu (z registra) -> JSON / webapp")
    rp.add_argument("--profiles", required=True)
    rp.add_argument("--json", help="zapíš riadky do JSON (podklad stránky výsledkov)")
    rp.add_argument("--webapp", action="store_true", help="profily so stavom do webapp (_title, _robust, výber)")
    rp.add_argument("--write", action="store_true", help="s --webapp naozaj zapísať (inak nasucho)")
    v = sub.add_parser("verdicts", help="❌ / ⚠ / ⏳ zo smernice §7 do registra (len kľúče bez verdiktu)")
    v.add_argument("--apply", action="store_true", help="zapísať (inak len vypíše)")
    w = sub.add_parser("verdict", help="jeden verdikt (výsledok T1, T4b, rozhodnutie) alebo jeho zrušenie")
    w.add_argument("--hypothesis", required=True)
    w.add_argument("--key", help="kľúč stratégie (bez neho celá hypotéza)")
    w.add_argument("--config", help="len táto konfigurácia (config_id)")
    g = w.add_mutually_exclusive_group(required=True)
    g.add_argument("--status", choices=("❌", "⚠", "⏳"))
    g.add_argument("--clear", action="store_true", help="zrušiť verdikt kľúča (stav sa počíta len z brán)")
    w.add_argument("--reason", required=True)
    w.add_argument("--source", required=True, help="odkiaľ (napr. „SMERNICA V2 §7 P8 T1, beh …“)")
    for name, hlp in (("t1", "T1 IBS EZ MNQ/MYM (prahy × pomer ATR, 6/2019–9/2021)"),
                      ("t4b", "T4b ORB 15/5 ES (L 2015-01 – 2021-09, fill v2)")):
        t = sub.add_parser(name, help=hlp)
        t.add_argument("--apply", action="store_true", help="zapísať verdikt (inak len vypíše)")
    a = ap.parse_args(argv)
    root = Path(a.root) if a.root else None

    if a.cmd == "verdict":
        from .register import RegisterError

        try:
            r = write_verdict(a.hypothesis, a.key, "" if a.clear else a.status, a.reason, a.source,
                              config_id=a.config, root=root)
        except RegisterError as e:
            print(f"chyba: {e}")
            return 2
        print(f"{a.hypothesis} {a.key or '(celá)'}: verdikt „{r['status']}“ zapísaný")
        return 0
    if a.cmd == "report":
        items, _src = load_list(a.profiles)
        rows = report(items, root=root)
        for r in rows:
            print(f"{r['status']} {r['key']:16s} {r['name'][:44]:44s} PF L {_f(r.get('pf'))} {r.get('trades') or '—'} obch "
                  f"| pred 10/2021 PF {_f(r.get('pf_pre'))} | {r['reason'][:90]}")
        if a.json:
            Path(a.json).write_text(json.dumps([{k: v for k, v in r.items() if k != "status_full"} for r in rows],
                                               ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        if a.webapp:
            publish_webapp(rows, root=root, write=a.write)
        return 0
    if a.cmd in ("t1", "t4b"):
        res = (t1 if a.cmd == "t1" else t4b)(root=root)
        print(json.dumps({k: v for k, v in res.items() if k != "verdicts"}, ensure_ascii=False, indent=1, default=str))
        for vr in res["verdicts"]:
            print(f"verdikt {vr['hypothesis']} {vr['key']}: „{vr['status']}“ {vr['reason']}")
        if a.apply:
            for vr in res["verdicts"]:
                write_verdict(vr["hypothesis"], vr["key"], vr["status"], vr["reason"], vr["source"], root=root)
            print(f"zapísaných {len(res['verdicts'])} verdiktov")
        else:
            print("bez --apply sa nič nezapísalo")
        return 0
    if a.cmd == "verdicts":
        rows = verdict_rows(root)
        for r in rows:
            print(f"{r['hypothesis']:22s} {r['key']:16s} {r['status']} {r['reason']}"
                  + ("" if r["registered"] else "  (hypotéza v registri nie je — nezapíše sa)"))
        if a.apply:
            print(f"zapísaných {apply_verdicts(rows, root)} verdiktov")
        elif rows:
            print("bez --apply sa nič nezapísalo")
        return 0
    items, src = load_list(a.profiles)
    jobs = plan(items, root=root, include_closed=a.include_closed)
    if a.cmd == "plan":
        _print_plan(jobs)
        return 0
    if a.cmd == "headers":
        write_headers(jobs, root=root, source=src, write=a.write)
        return 0
    remote = None
    if a.remote:
        from .hub.robustjob import Batch

        remote = Batch(plan_total=a.plan_total, plan_done=a.plan_done, max_wait_minutes=a.max_wait,
                       max_runtime_minutes=a.max_runtime)
    res = run(jobs, jobs_n=max(1, a.jobs), root=root, source=src, remote=remote)
    for j in jobs:
        for s in j.skip:
            print(f"nespustené {j.key} {j.name}: {s}")
    if a.json:
        rows = []
        for r in res:
            rep = r.get("report")
            rows.append({"job": r["job"], "status": r.get("status"), "step1": r.get("step1"), "error": r.get("error"),
                         "total": getattr(rep, "total", None), "windows": getattr(rep, "windows", None),
                         "verdict": getattr(rep, "verdict", None), "extra": getattr(rep, "extra", None)})
        Path(a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
