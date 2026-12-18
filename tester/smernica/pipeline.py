"""Automat smernice: jedna hypotéza krokmi SMERNICE V2 so zápisom §13 (5. 12. 2026).

- Automat je deterministický: rovnaká hlavička na rovnakom commite dá rovnaké príkazy, seedy a verdikt.
- Zadanie je hlavička hypotézy (`tester/register/<hypotéza>.md`): kľúč a ZAKLAD z „Východisko“, trh z „Trhy“, mriežka.
- Poradie krokov je pevné: 1 → 3 → 4 → 5 → 6 → 9 → 8a → 8c → 8b → stav (§13 bod 6).
- Každý krok volá existujúci príkaz testera (`tester.smernica step1`, `tester.robust`, `cli hyperopt`, `cli plateau`,
  `tester.walkforward`, `cli run`, `tester.vault`) cez `executor`.
- V hube je `executor` výpočet na agentovi (`tester.smernica.driver.HubExecutor`); lokálne je to podproces.
- Verdikt kroku je vždy z registra; automat stav nemení sám a ✅ nepodpisuje.
- Poznámku „netestovateľná podľa §17“ automat pripojí k textu výsledku, len na zobrazenie (SMERNICA §20 bod 5).
- Pred každým krokom automat overí v registri, či je krok hotový — po reštarte hubu pokračuje tam, kde skončil.
- Odchýlky z „## Odchýlky od ZAKLADu“ (96_A N1) dá automat do profilu východiska `<work>/<hypotéza>/vychodisko.json`
  (ZAKLAD + odchýlky); kroky 3, 4, 6 a kandidát idú z neho, pôvodný ZAKLAD len krok 1 a prepočet 8c.
- Stav kroku a medzivýsledky (víťaz hľadania, profil kandidáta, WF) sú v `<work>/<hypotéza>/state.json`.
- Po každom kroku automat commitne register (`committer`; v hube commit a push z klonu registra hubu).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Sequence

from tradebot.core.paths import REGISTER_DIR, REPO, SMERNICA_WORK

from . import rules

__all__ = ["Spec", "spec_of", "State", "Outcome", "Pipeline", "STEPS", "PAIR_OF", "seed_of", "param_specs",
           "rr_pairs", "scale_profile", "subprocess_executor", "git_committer", "step1", "StepError"]

#: Pár hlavného nástroja trhu §1 (Databento, Binance perp).
PAIR_OF = {"ES": "ES/USD", "6E": "6E/USD", "MNQ": "MNQ/USD", "MYM": "MYM/USD", "MGC": "MGC/USD",
           "BTC": "BTC/USDT:USDT", "ETH": "ETH/USDT:USDT"}
#: Kroky v poradí §13 bod 6.
STEPS = ("krok1", "krok3", "krok4", "krok5", "krok6", "krok9", "krok8a", "krok8c", "krok8b", "stav")
#: Najviac epoch hľadania na hypotézu (§2: rozpočet 300 spolu s plató).
MAX_EPOCHS = 200

Executor = Callable[[Sequence[str], Path], "tuple[int, str]"]
Committer = Callable[[str], None]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def seed_of(hypothesis: str) -> int:
    """Seed hľadania z mena hypotézy (rovnaká hypotéza = rovnaký seed)."""
    return int(hashlib.sha256(hypothesis.encode("utf-8")).hexdigest()[:8], 16) % (2 ** 31 - 1)


# --------------------------------------------------------------------------- #
# zadanie z hlavičky
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Spec:
    hypothesis: str
    key: str
    market: str
    pair: str
    timeframe: str
    base: Path
    grid: dict[str, dict[str, Any]]
    ties: tuple[tuple[str, str], ...]
    rr: tuple[tuple[str, str], ...]
    seed: int
    krok10: bool = False
    #: odchýlky od ZAKLADu `{pole: {value, why, price}}` (prázdne = východisko je ZAKLAD)
    deviations: dict[str, dict[str, Any]] = field(default_factory=dict)

    def start_profile(self) -> dict[str, Any]:
        """Profil východiska: ZAKLAD + odchýlky (deterministický obsah, komentár s hashom ZAKLADu)."""
        raw = self.base.read_bytes()
        prof = json.loads(raw.decode("utf-8"))
        prof.update({k: d["value"] for k, d in self.deviations.items()})
        prof["_comment"] = (f"východisko automatu smernice {self.hypothesis}: {_rel(self.base)} (sha256 "
                            f"{hashlib.sha256(raw).hexdigest()[:16]}) + odchýlky "
                            + ", ".join(f"{k}={d['value']}" for k, d in sorted(self.deviations.items())))
        return prof


def _num_text(v: float) -> str:
    return f"{v:g}"


def param_specs(grid: dict[str, dict[str, Any]], ties: Sequence[tuple[str, str]] = ()) -> dict[str, str]:
    """`--param` pre `cli hyperopt` a `tester.walkforward` z „## Mriežka“ (bez TF a bez viazaných cieľov)."""
    viazane = {c for c, _ in ties}
    out: dict[str, str] = {}
    for name, item in grid.items():
        if name == "timeframe" or name in viazane:
            continue
        if item.get("choices"):
            out[name] = ",".join(item["choices"])
        elif item.get("low") is not None and item.get("high") is not None:
            step = item.get("step")
            if step is None:
                raise ValueError(f"„## Mriežka“: {name} nemá krok")
            out[name] = f"{_num_text(item['low'])}:{_num_text(item['high'])}:{_num_text(step)}" + (
                f"@{item['unit']}" if item.get("unit") else "")
        else:
            raise ValueError(f"„## Mriežka“: {name} nemá rozsah ani zoznam")
    return out


def _ties(hypothesis: str, grid: dict[str, dict[str, Any]], root: Path | None) -> tuple[tuple[str, str], ...]:
    """Väzby hlavičky ako (cieľ, zdroj): cieľ je pole, ktorého text začína „= `zdroj`“ alebo hovorí „spolu so“."""
    from .. import register as rg

    out = []
    for pair in sorted(rg.header_ties(hypothesis, root), key=sorted):
        a, b = sorted(pair)
        ta = grid.get(a, {}).get("text", "")
        ciel, zdroj = (a, b) if re.match(r"^\s*=", ta) or "spolu" in ta else (b, a)
        out.append((ciel, zdroj))
    return tuple(out)


def rr_pairs(grid: dict[str, dict[str, Any]]) -> tuple[tuple[str, str], ...]:
    """Páry TP/SL pre väzbu RR: pole `tp…` a `sl…` s rovnakou príponou (napr. `tpPointsLong` / `slPointsLong`)."""
    out = []
    for name in sorted(grid):
        if name.lower().startswith("tp"):
            sl = "sl" + name[2:]
            if sl in grid:
                out.append((name, sl))
    return tuple(out)


def spec_of(hypothesis: str, root: Path | None = None) -> Spec:
    """Zadanie automatu z hlavičky. Chyba hlavičky = `ValueError` (automat hypotézu nepustí)."""
    from .. import register as rg

    path = rg.header_path(hypothesis, root)
    if not path.exists():
        raise ValueError(f"hypotéza {hypothesis} nemá hlavičku {path}")
    problems = rg.header_problems(path.read_text(encoding="utf-8"))
    if problems:
        raise ValueError(f"hlavička {hypothesis}: " + "; ".join(problems))
    base = rg.header_base(hypothesis, root)
    if base is None or not base.exists():
        raise ValueError(f"hlavička {hypothesis}: „## Východisko“ nemá existujúci profil ZAKLAD")
    markets = rg.header_markets(hypothesis, root)
    if len(markets) != 1:
        raise ValueError(f"hlavička {hypothesis}: automat ladí jeden trh, hlavička má {markets or 'žiadny'}")
    market = markets[0]
    if market not in rg.MARKETS:
        raise ValueError(f"hlavička {hypothesis}: trh {market} nie je v §1")
    prof = json.loads(base.read_text(encoding="utf-8"))
    key = prof.get("_strategy") or base.parent.parent.name
    tf = prof.get("_timeframe")
    if not tf:
        raise ValueError(f"profil {base.name} nemá `_timeframe`")
    grid = rg.header_grid(hypothesis, root)
    if not grid:
        raise ValueError(f"hlavička {hypothesis}: „## Mriežka“ nemá voľné polia")
    ties = _ties(hypothesis, grid, root)
    rr = rr_pairs(grid) if rg.header_requires_rr(hypothesis, root) else ()
    if rg.header_requires_rr(hypothesis, root) and not rr:
        raise ValueError(f"hlavička {hypothesis}: väzba RR bez párov tp…/sl… v „## Mriežka“")
    param_specs(grid, ties)                                  # kontrola rozsahov hneď pri zadaní
    deviations = rg.header_deviations(hypothesis, root)
    if deviations:
        from tradebot.core import load_profile

        try:
            fields = load_profile(base, strategy=key)[0].to_dict()
        except Exception as e:                                         # noqa: BLE001 — chyba profilu = chyba zadania
            raise ValueError(f"hlavička {hypothesis}: ZAKLAD {base.name} sa nenačíta ({e})") from None
        cudzie = sorted(k for k in deviations if k not in fields)
        if cudzie:
            raise ValueError(f"hlavička {hypothesis}: odchýlky {', '.join(cudzie)} nie sú polia configu {key}")
    return Spec(hypothesis=hypothesis, key=key, market=market, pair=PAIR_OF[market], timeframe=str(tf), base=base,
                grid=grid, ties=ties, rr=rr, seed=seed_of(hypothesis),
                krok10=rg.header_krok10(hypothesis, root) is not None, deviations=deviations)


def scale_profile(params: dict[str, Any], home_base: dict[str, Any], other_base: dict[str, Any],
                  keep: Sequence[str] = ()) -> dict[str, Any]:
    """Profil kandidáta pre iný trh (8c): pole, ktoré ZAKLAD prepočítal (číslo sa medzi ZAKLAD_<domov> a
    ZAKLAD_<iný> líši), sa vynásobí tým istým pomerom; ostatné polia ostávajú. Celé číslo ostáva celé (aspoň 1).
    `keep` = odchýlky hlavičky, ktoré nie sú cenové ani voľné pole mriežky (napr. `riskDollar`): ich hodnota ide
    na iný trh bez prepočtu."""
    out = dict(other_base)
    for k, v in params.items():
        if k.startswith("_"):
            continue
        if k in keep:
            out[k] = v
            continue
        h, o = home_base.get(k), other_base.get(k)
        num = (int, float)
        if (isinstance(v, num) and not isinstance(v, bool) and isinstance(h, num) and isinstance(o, num)
                and not isinstance(h, bool) and h not in (0, o)):
            x = v * (o / h)
            out[k] = max(1, round(x)) if isinstance(o, int) and isinstance(v, int) else round(x, 6)
        else:
            out[k] = v
    return out


# --------------------------------------------------------------------------- #
# stav na disku
# --------------------------------------------------------------------------- #


@dataclass
class State:
    hypothesis: str
    steps: dict[str, dict[str, Any]] = field(default_factory=dict)
    data: dict[str, Any] = field(default_factory=dict)
    root: Path = SMERNICA_WORK

    @property
    def dir(self) -> Path:
        return Path(self.root) / self.hypothesis

    @property
    def path(self) -> Path:
        return self.dir / "state.json"

    @classmethod
    def load(cls, hypothesis: str, root: Path | None = None) -> "State":
        st = cls(hypothesis, root=Path(root or SMERNICA_WORK))
        try:
            raw = json.loads(st.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return st
        st.steps = dict(raw.get("steps") or {})
        st.data = dict(raw.get("data") or {})
        return st

    def save(self) -> None:
        from tradebot.core.atomic import write_text_atomic

        self.dir.mkdir(parents=True, exist_ok=True)
        write_text_atomic(self.path, json.dumps({"hypothesis": self.hypothesis, "rules": rules.RULES_VERSION,
                                                 "steps": self.steps, "data": self.data}, ensure_ascii=False,
                                                indent=1, sort_keys=True))

    def mark(self, step: str, status: str, reason: str = "", **extra: Any) -> dict[str, Any]:
        self.steps[step] = {"status": status, "reason": reason, "time": _now(), **extra}
        self.save()
        return self.steps[step]


@dataclass
class Outcome:
    """Výsledok behu automatu: `done` (všetky kroky), `fail` (❌), `stop` (⏳, nič ďalej) alebo `error`."""
    hypothesis: str
    status: str
    step: str
    reason: str
    verdict: str | None = None
    done: int = 0
    total: int = len(STEPS)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


# --------------------------------------------------------------------------- #
# vykonanie príkazov a commit registra
# --------------------------------------------------------------------------- #


def subprocess_executor(argv: Sequence[str], log: Path) -> tuple[int, str]:
    """`python -m <argv>` v koreni repozitára; výstup ide aj do logu kroku."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    p = subprocess.run([sys.executable, "-m", *argv], cwd=REPO, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    out = (p.stdout or "") + (p.stderr or "")
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"\n$ python -m {' '.join(argv)}\n{out}\n[kód {p.returncode}]\n")
    return p.returncode, out


def git_committer(message: str, *, push: bool = True) -> None:
    """Commit len `tester/register/` (zapisuje hub, §13 bod 6); pred pushom rebase na `origin/main`."""
    rel = str(Path(REGISTER_DIR).resolve().relative_to(Path(REPO).resolve())).replace("\\", "/")

    def git(*a: str, check: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, encoding="utf-8", check=check)

    git("add", "--", rel)
    if git("diff", "--cached", "--quiet", "--", rel, check=False).returncode == 0:
        return
    git("commit", "-q", "-m", message, "--", rel)
    if push:
        git("pull", "-q", "--rebase", "origin", "main")
        git("push", "-q", "origin", "HEAD:main")


# --------------------------------------------------------------------------- #
# automat
# --------------------------------------------------------------------------- #


def _rel(path: Path | str) -> str:
    """Cesta profilu v repozitári (`tradebot/strategies/…`) bez ohľadu na stroj; mimo repozitára celá cesta.
    Relatívna cesta je voči koreňu repozitára (hub nemusí bežať z koreňa)."""
    p = Path(str(path))
    if not p.is_absolute():
        p = Path(REPO) / p
    try:
        return p.resolve().relative_to(Path(REPO).resolve()).as_posix()
    except (ValueError, OSError):
        return p.as_posix()


def step1(hypothesis: str, root: Path | None = None) -> dict[str, Any]:
    """Krok 1 hypotézy (`legacy_gate.run_step1` na ZAKLAD z hlavičky) a udalosť `step1` v registri. Počíta agent."""
    from types import SimpleNamespace

    from .. import register as rg
    from ..legacy_gate import run_step1

    s = spec_of(hypothesis, root)
    base = _rel(s.base)
    job = SimpleNamespace(key=s.key, market=s.market, pair=s.pair, profile=str(s.base.resolve()), tf=s.timeframe,
                          hypothesis=hypothesis)
    res = run_step1(job, root=root)
    if res.get("passed") is None:
        raise StepError(f"krok 1 nezmeraný: {json.dumps(res, ensure_ascii=False)[:300]}")
    rg.append_event(hypothesis, "step1", {**res, "profile": base, "smernica": rules.RULES_VERSION}, root)
    return res


_RUN_ID = re.compile(r"cli plateau (\S+)")
#: hyperopt dobehol, ale nemá víťaza (`cli hyperopt` vráti 1): žiadna epocha nesplnila mantinely, alebo nula obchodov
_NO_WINNER = re.compile(r"ZIADNA epocha nesplnila|NULA OBCHODOV v každej epoche")
_VAULT_RUN = re.compile(r"python -m tester\.vault (\S+) --hypothesis")


class StepError(RuntimeError):
    """Príkaz kroku zlyhal (sieť, hub, chýbajúce dáta) — krok sa zopakuje pri ďalšom behu automatu."""


class Pipeline:
    """Jedna hypotéza krokmi smernice. `run()` pokračuje od prvého nehotového kroku a skončí pri ❌, ⏳ alebo na konci.

    - `executor(argv, log)` spustí príkaz testera (predvolene podproces), `committer(správa)` commitne register.
    - `remote` = výpočty idú na hub (`--remote`), inak lokálne.
    - `progress(krok, hotové, spolu)` dostane každý začatý krok (karta Smernica na hube)."""

    def __init__(self, hypothesis: str, *, executor: Executor = subprocess_executor,
                 committer: Committer | None = git_committer, remote: bool = False, root: Path | None = None,
                 work: Path | None = None, progress: Callable[[str, int, int], None] | None = None,
                 store: Any = None) -> None:
        self.hypothesis = hypothesis
        self.root = root
        self.executor = executor
        self.committer = committer
        self.remote = remote
        self.progress = progress
        self._store = store
        self.state = State.load(hypothesis, work)
        self.spec = spec_of(hypothesis, root)
        self.start = self._write_start()
        #: Zámok registra pre čítanie a zápis stavu v tomto procese (v hube zámok registra hubu, inak žiadny).
        import contextlib

        self.register_lock: Any = contextlib.nullcontext()

    # -- pomocné ------------------------------------------------------------- #

    @property
    def store(self) -> Any:
        if self._store is None:
            from ..webapp.store import RunStore

            self._store = RunStore()
        return self._store

    def _events(self, kind: str) -> list[dict[str, Any]]:
        from .. import register as rg

        return rg.events(self.hypothesis, kind, self.root)

    def _exec(self, step: str, argv: Sequence[str], *, ok_codes: Sequence[int] = (0,)) -> str:
        code, out = self.executor(list(argv), self.state.dir / f"{step}.log")
        if code not in ok_codes:
            tail = out.strip().splitlines()[-1:] or [""]
            raise StepError(f"{step}: príkaz skončil s kódom {code}: {tail[0][:300]}")
        return out

    def _write_start(self) -> Path:
        """Profil východiska (96_A N1): bez odchýlok ZAKLAD z hlavičky, inak `<work>/<hypotéza>/vychodisko.json`."""
        s = self.spec
        if not s.deviations:
            return s.base
        path = self.state.dir / "vychodisko.json"
        text = json.dumps(s.start_profile(), ensure_ascii=False, indent=1, sort_keys=True)
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            from tradebot.core.atomic import write_text_atomic

            path.parent.mkdir(parents=True, exist_ok=True)
            write_text_atomic(path, text)
        return path

    def _remote(self, plan_total: int | None = None) -> list[str]:
        if not self.remote:
            return []
        out = ["--remote"]
        if plan_total:
            out += ["--plan-total", str(plan_total)]
        return out

    def _common(self, profile: Path | str, pair: str | None = None) -> list[str]:
        s = self.spec
        return ["--strategy", s.key, "--profile", str(profile), "--pair", pair or s.pair]

    def _note(self, step: str) -> list[str]:
        return ["--note", f"smernica {self.hypothesis} {step} ({rules.RULES_VERSION})"]

    def _commit(self, step: str, reason: str) -> None:
        if self.committer is not None:
            self.committer(f"Zapíš {step} hypotézy {self.hypothesis} z automatu smernice ({rules.RULES_VERSION}): "
                           f"{reason}")

    def _robust_event(self, profile: Path) -> dict[str, Any] | None:
        """Posledná úplná udalosť `robust` profilu (nie čiastočná z plató). Profil sa porovná podľa mena súboru:
        agent ho má pod inou cestou (`{in}/kandidat.json`, relatívna cesta v repozitári) a hypotéza má len východisko
        (ZAKLAD, alebo `vychodisko.json` pri odchýlkach — starý záznam ZAKLADu sa potom nepoužije) a kandidáta."""
        want = Path(profile).name
        for e in reversed(self._events("robust")):
            if e.get("partial") or e.get("pf") is None:
                continue
            got = str(e.get("profile") or "").replace("\\", "/").rsplit("/", 1)[-1]
            if got == want:
                return e
        return None

    def _candidate_config(self) -> str:
        """Odtlačok kandidáta s rizikom testu (§17) — tak ho zapíše `tester.robust` aj pokusy hľadania a plató."""
        from tradebot.core.entry_sizing import with_test_risk
        from tradebot.strategies import get_spec

        from .. import register as rg

        prof = json.loads(self.candidate.read_text(encoding="utf-8"))
        params = {k: v for k, v in prof.items() if not str(k).startswith("_")}
        names = [f.name for f in dataclasses.fields(get_spec(self.spec.key).config_cls)]
        return rg.config_of(self.spec.key, self.spec.pair, self.state.data["winner"]["tf"], with_test_risk(params, names))

    @property
    def candidate(self) -> Path:
        return self.state.dir / "kandidat.json"

    def _status(self, config: str | None) -> dict[str, Any]:
        from ..overfit import status_of_register

        with self.register_lock:
            return status_of_register(self.hypothesis, self.root, record=False, config=config)

    # -- kroky ---------------------------------------------------------------- #

    def krok1(self) -> tuple[str, str]:
        """Krok 1: utnutie dát a pri C# parita na okne vnútri L (`python -m tester.smernica step1`)."""
        base = _rel(self.spec.base)
        hotove = [e for e in self._events("step1") if _rel(e.get("profile") or "") == base]
        if not hotove:
            self._exec("krok1", ["tester.smernica", "step1", self.hypothesis])
            hotove = [e for e in self._events("step1") if _rel(e.get("profile") or "") == base]
            if not hotove:
                raise StepError("krok 1: step1 nezapísal udalosť step1")
        res = hotove[-1]
        if res.get("passed") is False:
            return "stop", "krok 1: naživo ≠ história (oprava kódu, nové východisko)"
        return "done", "krok 1 prešiel"

    def krok3(self) -> tuple[str, str]:
        """Krok 3: ZAKLAD na L pri fill v2 (`tester.robust` zapíše udalosť `robust`). Od §14 (5. 12. 2026) len meranie
        východiska: zapíše PF a obchody, hypotézu nezastaví ani neuzavrie — každá ide do kroku 4."""
        s = self.spec
        ev = self._robust_event(self.start)
        if ev is None:
            self._exec("krok3", ["tester.robust", "--hypothesis", s.hypothesis, *self._common(self.start)[:4],
                                 "--pair", s.pair, "--timeframe", s.timeframe, *self._remote(1)], ok_codes=(0, 1))
            ev = self._robust_event(self.start)
            if ev is None:
                raise StepError("krok 3: tester.robust nezapísal udalosť robust")
        pf, n = ev.get("step3_pf", ev.get("pf")), ev.get("step3_trades", ev.get("trades"))
        self.state.data["base_config"] = ev.get("config_id")
        if pf is None or not n:
            # 99_A A3: bez obchodov alebo bez PF meranie neprebehlo (chyba stratégie / dát) — nie výsledok, nie ❌
            return "stop", f"krok 3: meranie neprebehlo (PF {pf}, {n} obchodov) — chyba stratégie, nie výsledok"
        return "done", f"krok 3 (meranie východiska, §14): PF {pf:.3f}, {n} obchodov"

    def _tfs(self) -> list[str]:
        g = self.spec.grid.get("timeframe") or {}
        return [c for c in (g.get("choices") or [])] or [self.spec.timeframe]

    def _epochs(self) -> int:
        from .. import register as rg
        from ..native_hyperopt import PLATEAU_TOP
        from ..plateau import V2_RANDOM

        k = len(param_specs(self.spec.grid, self.spec.ties))
        n_tf = len(self._tfs())
        zvysok = rg.BUDGET - rg.status(self.hypothesis, self.root)["budget_used"]
        susedia = 2 * k + V2_RANDOM                                   # plató V2 (krok 5)
        extra = PLATEAU_TOP * 2 * k                                   # výber podľa okolia (krok 4)
        return max(0, min(MAX_EPOCHS // n_tf, (zvysok - susedia - n_tf * extra) // n_tf))

    def krok4(self) -> tuple[str, str]:
        """Krok 4: Optuna na L s mriežkou hlavičky (`cli hyperopt --hypothesis`, výber podľa okolia)."""
        from .. import register as rg

        s = self.spec
        runs = dict(self.state.data.get("hyperopt") or {})
        tfs = self._tfs()
        # po strate stavu: hyperopt, ktorý už zapísal epochy, sa nespúšťa znova (rozpočet by sa minul dvakrát)
        for r in rg.attempts(s.hypothesis, self.root):
            if r.get("source") == "hyperopt" and r.get("run") and str(r.get("tf")) in tfs:
                runs.setdefault(str(r["tf"]), r["run"])
        epochs = int(self.state.data.get("epochs") or self._epochs())
        self.state.data["epochs"] = epochs
        if epochs < 1 and len(runs) < len(tfs):
            return "stop", "krok 4: rozpočet hypotézy je vyčerpaný (nič neprejde, ⏳)"
        params = param_specs(s.grid, s.ties)
        if not params:
            # mriežka len s TF: hyperopt nemá čo hľadať a plató (krok 5) nemá susedov — opakovanie nič nezmení
            return "stop", "krok 4: mriežka nemá voľné pole okrem TF — hľadanie ani plató sa nedajú zmerať (⏳)"
        for tf in tfs:
            if tf in runs:
                continue
            from .. import register as rg
            okna = rg.l_windows(s.market)
            # dno ladenia = brána §16 (50 obchodov za rok L); výnimka pod 50 z hlavičky (§13.5) -> dno 20/rok
            vynimka = ["--min-trades", "20" if rg.header_flags(s.hypothesis).get("few_trades") else "50"]
            argv = ["tester.webapp.cli", "hyperopt", "--hypothesis", s.hypothesis, *self._common(self.start), *vynimka,
                    "--timeframe", tf, "--timerange", f"{okna[0].split('-')[0]}-{okna[-1].split('-')[1]}",
                    "--engine", "multicharts", "--windows", "ref", "--select", "plateau",
                    "--goal", "break_even", "--epochs", str(epochs), "--seed", str(s.seed),
                    *self._note("krok4")]
            for name, spec in params.items():
                argv += ["--param", f"{name}={spec}"]
            for ciel, zdroj in s.ties:
                argv += ["--tie", f"{ciel}={zdroj}"]
            for tp, sl in s.rr:
                argv += ["--rr", f"{tp}/{sl}"]
            out = self._exec("krok4", argv + self._remote(epochs * len(tfs)), ok_codes=(0, 1))
            m = _RUN_ID.findall(out)
            if _NO_WINNER.search(out):
                # hľadanie prebehlo a epochy sú v registri, len žiadna nesplnila mantinely — výsledok, nie chyba
                # príkazu; opakovanie by minulo rozpočet znova
                runs[tf] = m[-1] if m else ""
                self.state.data["hyperopt"] = runs
                self.state.save()
                continue
            if not m:
                tail = out.strip().splitlines()[-1:] or [""]
                raise StepError(f"krok 4: hyperopt nevypísal víťaza: {tail[0][:300]}")
            runs[tf] = m[-1]
            self.state.data["hyperopt"] = runs
            self.state.save()
        from .. import hyperopt as ho

        best = None
        for tf in tfs:
            run_id = runs[tf]
            rec = self.store.get(run_id) if run_id else None
            if not rec:
                continue
            # záznam hyperoptu výsledok nenesie — víťaz (PF, parametre) je v detaile z epoch a overovacích behov
            det = (ho.detail(rec, self.store.extra(run_id, "epochs.json") or [],
                             self.store.tagged("hyperopt_run", run_id), self.store.log(run_id) or "")
                   if hasattr(self.store, "extra") else {})
            pf, vitaz = (det.get("best") or {}).get("profit_factor"), det.get("overrides")
            if pf is None or not vitaz:     # beh s výsledkom priamo v zázname (plató, ručný beh)
                pf, vitaz = (rec.get("result") or {}).get("profit_factor"), rec.get("params") or {}
            if pf is not None and (best is None or pf > best[0]):
                best = (float(pf), tf, run_id, vitaz)
        if best is None:
            return "stop", "krok 4: hľadanie nemá víťaza s obchodmi (nič neprejde, ⏳)"
        pf, tf, run_id, vitaz = best
        prof = json.loads(self.start.read_text(encoding="utf-8"))
        prof.update({k: v for k, v in vitaz.items() if not str(k).startswith("_")})
        prof["_timeframe"] = tf
        prof["_comment"] = f"kandidát automatu smernice {s.hypothesis} (víťaz {run_id}, {rules.RULES_VERSION})"
        from tradebot.core.atomic import write_text_atomic

        self.candidate.parent.mkdir(parents=True, exist_ok=True)
        write_text_atomic(self.candidate, json.dumps(prof, ensure_ascii=False, indent=1, sort_keys=True))
        self.state.data["winner"] = {"run": run_id, "tf": tf, "pf": pf}
        return "done", f"krok 4: víťaz {run_id} ({tf}), PF {pf:.3f} na L"

    def krok5(self) -> tuple[str, str]:
        """Krok 5: plató V2 okolo víťaza (`cli plateau --v2 --hypothesis`, zapíše `plateau`)."""
        w = self.state.data["winner"]["run"]
        hotove = [e for e in self._events("robust") if e.get("partial") and w in (e.get("center_run"), e.get("hyperopt_run"))]
        if not hotove:
            out = self._exec("krok5", ["tester.webapp.cli", "plateau", w, "--v2", "--hypothesis", self.hypothesis,
                                       *self._note("krok5"), *self._remote()], ok_codes=(0, 1))
            hotove = [e for e in self._events("robust") if e.get("partial") and w in (e.get("center_run"), e.get("hyperopt_run"))]
            if not hotove and "nema ziadnych susedov" in out:
                # víťaz na hrane mriežky / väzby nedovolia suseda — plató sa nedá zmerať, opakovanie nič nezmení
                return "stop", "krok 5: víťaz nemá susedov v mriežke — plató sa nedá zmerať (⏳)"
            if not hotove:
                raise StepError("krok 5: plató nezapísalo verdikt")
        ev = hotove[-1]
        self.state.data["candidate_config"] = ev.get("config_id")
        if ev.get("plateau") is False:
            return "stop", "krok 5: víťaz nie je plató (nič neprejde, ⏳)"
        if ev.get("plateau") is None:
            raise StepError("krok 5: plató nezmerané")
        return "done", "krok 5: plató prešlo"

    def krok6(self) -> tuple[str, str]:
        """Krok 6: walk-forward so zámkom (`tester.walkforward --hypothesis`); negatívny filter (§13 bod 4)."""
        from ..webapp.market import instrument_for_pair

        s = self.spec
        wf_out = self.state.dir / "wf.json"
        def merane() -> list[dict[str, Any]]:     # WF s testovacími obchodmi (0 obchodov = meranie neprebehlo)
            return [e for e in self._events("wf_result") if (e.get("gates") or {}).get("trades") != 0]

        from .. import register as rg

        hotove = merane()
        if not hotove:
            vynimka = ["--min-trades", "20"] if rg.header_flags(s.hypothesis).get("few_trades") else []
            argv = ["tester.walkforward", "--hypothesis", s.hypothesis, "--strategy", s.key, *vynimka,
                    "--instrument", instrument_for_pair(s.pair), "--profile", str(self.start),
                    "--timeframe", self.state.data["winner"]["tf"], "--goal", "break_even",
                    "--seed", str(s.seed), "--out", str(wf_out)]
            for name, spec in param_specs(s.grid, s.ties).items():
                argv += ["--param", f"{name}={spec}"]
            self._exec("krok6", argv, ok_codes=(0, 1))
            hotove = merane()
            if not hotove:
                if self._events("wf_result"):
                    return "stop", "krok 6: walk-forward bez testovacích obchodov — meranie neprebehlo (⏳)"
                raise StepError("krok 6: walk-forward nezapísal wf_result")
        g = hotove[-1].get("gates") or {}
        if g.get("passed") is False:
            return "fail", "krok 6: walk-forward neprešiel (negatívny filter, ❌)"
        return "done", "krok 6: walk-forward prešiel (bez váhy dôkazu)"

    def krok9(self) -> tuple[str, str]:
        """Krok 9 (s krokmi 3, 4 a 7 na kandidátovi): `tester.robust` kandidáta s WF; verdikt zo stavu registra."""
        s = self.spec
        ev = self._robust_event(self.candidate)
        if ev is not None and ev.get("config_id") != self._candidate_config():
            ev = None             # starý záznam s odtlačkom bez rizika testu (§17) — plató by k nemu nenašlo, meria sa znova
        if ev is None:
            argv = ["tester.robust", "--hypothesis", s.hypothesis, "--profile", str(self.candidate),
                    "--strategy", s.key, "--pair", s.pair, "--timeframe", self.state.data["winner"]["tf"],
                    *self._remote(1)]
            wf_out = self.state.dir / "wf.json"
            if wf_out.exists():
                argv += ["--hyperopt", str(wf_out)]
            self._exec("krok9", argv, ok_codes=(0, 1))
            ev = self._robust_event(self.candidate)
            if ev is None:
                raise StepError("krok 9: tester.robust nezapísal udalosť robust kandidáta")
        cfg = ev.get("config_id")
        self.state.data["candidate_config"] = cfg
        st = self._status(cfg)
        g = st.get("gates") or {}
        if st.get("status") == "❌":
            return "fail", f"krok 9: {st.get('why') or st.get('reason')}"
        if g.get("candidate") is False:
            return "stop", "krok 4: kandidát nespĺňa PF ≥ 1,25 a roky L (§13 bod 5), nič neprejde (⏳)"
        missing = list(st.get("missing") or [])
        if missing:
            return "stop", "krok 9: chýba " + ", ".join(missing)
        return "done", f"krok 9: odolnosť prešla, stav {st.get('status')}"

    def krok8a(self) -> tuple[str, str]:
        """Krok 8a: rok A raz (`cli run --hypothesis --year-a`), PF ≥ 1,0."""
        s = self.spec
        if not self._events("year_a"):
            self._exec("krok8a", ["tester.webapp.cli", "run", "--hypothesis", s.hypothesis, "--year-a",
                                  *self._common(self.candidate), "--timeframe", self.state.data["winner"]["tf"],
                                  *self._note("krok8a")], ok_codes=(0, 1))
            if not self._events("year_a"):
                self._commit("krok 8a", "zámok roka A")
                self._exec("krok8a", ["tester.webapp.cli", "run", "--hypothesis", s.hypothesis, "--year-a",
                                      *self._common(self.candidate), "--timeframe", self.state.data["winner"]["tf"],
                                      *self._note("krok8a")], ok_codes=(0, 1))
            if not self._events("year_a"):
                raise StepError("krok 8a: rok A sa nezapísal")
        pf = self._events("year_a")[-1].get("pf")
        if pf is not None and pf < 1.0:
            return "fail", f"krok 8a: rok A PF {pf:.3f} < 1,0 (❌)"
        return "done", f"krok 8a: rok A PF {pf}"

    def krok8c(self) -> tuple[str, str]:
        """Krok 8c: príbuzné trhy na ich L bez zmeny parametrov (body prepočítané pomerom ZAKLAD), PF ≥ 0,95."""
        from ..vault import RELATED

        s = self.spec
        home = json.loads(s.base.read_text(encoding="utf-8"))
        kand = json.loads(self.candidate.read_text(encoding="utf-8"))
        related = RELATED.get(s.market) or ()
        if not related:
            return "done", f"krok 8c: {s.market} nemá príbuzný trh v archíve — najviac 🟡"
        for other in related:
            if any(e.get("market") == other for e in self._events("other_market")):
                continue
            zaklad = s.base.with_name(f"ZAKLAD_{other}.json")
            other_base = json.loads(zaklad.read_text(encoding="utf-8")) if zaklad.exists() else home
            keep = [k for k, d in s.deviations.items() if not d["price"] and k not in s.grid]
            prof = scale_profile(kand, home, other_base, keep)
            path = self.state.dir / f"kandidat_{other}.json"
            path.write_text(json.dumps(prof, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
            self._exec("krok8c", ["tester.webapp.cli", "run", "--hypothesis", s.hypothesis, "--other-market",
                                  s.market, *self._common(path, PAIR_OF[other]), "--timeframe",
                                  self.state.data["winner"]["tf"], *self._note("krok8c")], ok_codes=(0, 1))
            if not any(e.get("market") == other for e in self._events("other_market")):
                raise StepError(f"krok 8c: {other} sa nezapísal")
        bad = [e for e in self._events("other_market") if e.get("related") and (e.get("pf") or 0) < 0.95]
        if bad:
            return "fail", f"krok 8c: príbuzný trh {bad[0].get('market')} PF {bad[0].get('pf')} < 0,95 (❌)"
        return "done", "krok 8c prešiel"

    def krok8b(self) -> tuple[str, str]:
        """Krok 8b: trezor B raz (`cli run --vault B`, commit zámku, `tester.vault`), prah BHY nad k_eff."""
        from .. import register as rg

        s = self.spec
        o = rg.opening(s.hypothesis, s.market, "B", self.root)
        if o is None or not o.get("result"):
            if o is None:
                out = self._exec("krok8b", ["tester.webapp.cli", "run", "--hypothesis", s.hypothesis, "--vault", "B",
                                            *self._common(self.candidate), "--timeframe",
                                            self.state.data["winner"]["tf"], *self._note("krok8b")], ok_codes=(0, 1))
                m = _VAULT_RUN.findall(out)
                if m:
                    self.state.data["vault_run"] = m[-1]
                    self.state.save()
                self._commit("krok 8b", "otvorenie trezoru B a beh")
            run_id = self.state.data.get("vault_run")
            if not run_id:
                # stav na disku sa stratil: beh otvorenia zapísalo jeho prijatie do registra (`vault_run`)
                runs = [e.get("run") for e in self._events("vault_run")
                        if e.get("run") and e.get("market") == s.market and e.get("vault") == "B"]
                run_id = runs[-1] if runs else None
            if not run_id:
                return "stop", "krok 8b: trezor je otvorený, beh sa nedokončil — rozhoduje používateľ (zámok raz)"
            self._exec("krok8b", ["tester.vault", run_id, "--hypothesis", s.hypothesis], ok_codes=(0,))
            o = rg.opening(s.hypothesis, s.market, "B", self.root)
            if o is None or not o.get("result"):
                raise StepError("krok 8b: trezor sa nevyhodnotil")
        r = o["result"]
        if r.get("status") == "❌":
            return "fail", f"krok 8b: trezor ❌ — {'; '.join(r.get('reasons') or [])}"
        return "done", f"krok 8b: trezor {r.get('status')} (t {r.get('t')}, t_req {r.get('t_req')})"

    def stav(self) -> tuple[str, str]:
        """Stav z registra (`status_of_register`), zapíše udalosť `status`. ✅ len s podpisom používateľa."""
        from ..overfit import status_of_register, untestable_s17

        with self.register_lock:
            st = status_of_register(self.hypothesis, self.root, record=True,
                                    config=self.state.data.get("candidate_config"))
            # SMERNICA §20 bod 5: poznámka §17 z indexu histórie úlohy, len do textu výsledku (stav ani register nie)
            s17 = untestable_s17(self.hypothesis, self.root, getattr(self._store, "root", None),
                                 index=getattr(self._store, "index", None))
        self.state.data["verdict"] = st.get("status")
        self.state.data["untestable_s17"] = s17["note"] if s17 else None
        # dôvod kroku ide do commitu registra, preto bez poznámky; `Outcome` ju pripojí (`_with_s17`)
        return "done", f"stav {st.get('status')}: {st.get('why') or st.get('reason') or ''}".strip()

    def _with_s17(self, reason: str) -> str:
        """Text výsledku s poznámkou §17 z posledného stavu, len na zobrazenie (SMERNICA §20 bod 5)."""
        note = self.state.data.get("untestable_s17")
        return f"{reason}; {note}" if note and note not in reason else reason

    # -- beh ------------------------------------------------------------------ #

    def run(self) -> Outcome:
        """Pokračuje od prvého nehotového kroku. Chyba príkazu (`StepError`) krok nezapíše — ďalší beh ho zopakuje."""
        done = 0
        for i, name in enumerate(STEPS):
            rec = self.state.steps.get(name)
            if rec and rec.get("status") == "done":
                done = i + 1
                continue
            if rec and rec.get("status") in ("fail", "stop") and name == "krok3":
                rec = None                # §14: krok 3 už nezastavuje — stará zastávka sa prepočíta z udalosti robust
            if (rec and rec.get("status") == "fail" and name == "krok6" and self._events("wf_result")
                    and not any((e.get("gates") or {}).get("trades") != 0 for e in self._events("wf_result"))):
                rec = None                # WF bez testovacích obchodov nie je verdikt — zmeria sa znova
            if (rec and rec.get("status") == "stop" and name == "krok4"
                    and str(rec.get("reason", "")).startswith("krok 4: hľadanie nemá víťaza")):
                rec = None                # výber víťaza sa prepočíta z hotových hyperoptov (bez nového hľadania)
            if rec and rec.get("status") in ("fail", "stop"):
                return Outcome(self.hypothesis, rec["status"], name, self._with_s17(rec.get("reason", "")),
                               self.state.data.get("verdict"), done)
            if self.progress:
                self.progress(name, done, len(STEPS))
            try:
                status, reason = getattr(self, name)()
            except StepError as e:
                self.state.save()
                return Outcome(self.hypothesis, "error", name, str(e), None, done)
            self.state.mark(name, status, reason)
            self._commit(name.replace("krok", "krok "), reason)
            if status != "done":
                if status in ("fail", "stop") and name != "stav":
                    self.stav()
                    self.state.save()
                    self._commit("stav", f"stav po {name}")
                return Outcome(self.hypothesis, status, name, self._with_s17(reason), self.state.data.get("verdict"),
                               done)
            done = i + 1
        return Outcome(self.hypothesis, "done", "stav", self._with_s17(self.state.steps["stav"]["reason"]),
                       self.state.data.get("verdict"), done)
