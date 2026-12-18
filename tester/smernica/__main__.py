"""Príkazy automatu smernice.

- `python -m tester.smernica plan <hypotéza>` vypíše zadanie z hlavičky (kľúč, trh, TF, mriežka, seed) a nič nespustí.
- `python -m tester.smernica run <hypotéza> [--remote] [--no-push]` posunie hypotézu krokmi od prvého nehotového.
- `python -m tester.smernica state <hypotéza>` vypíše hotové kroky zo stavu na disku.
- `python -m tester.smernica step1 <hypotéza>` spočíta krok 1 a zapíše udalosť `step1` (príkaz kroku 1, počíta agent).
- `python -m tester.smernica submit <hypotéza> --header <súbor.md> [--wait]` zadá hypotézu na hub. Kroky potom riadi
  automat v procese hubu (`tester.smernica.driver`) a každý výpočet dá headless agentovi.
- `python -m tester.smernica tasks` vypíše úlohy automatu na hube (krok, postup, odhad, výsledok).
- `python -m tester.smernica k-eff-series <TRH> [--remote] [--roll-adjust on|off]` spustí behy pre série k_eff
  a zapíše ich (`tester.smernica.keff`); k_eff potom zapíše `python -m tester.register k-eff <TRH> --write`.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .pipeline import STEPS, Pipeline, State, git_committer, param_specs, spec_of


def main(argv: Sequence[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")         # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(prog="python -m tester.smernica", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="zadanie z hlavičky, nič nespúšťa")
    p.add_argument("hypothesis")
    p = sub.add_parser("run", help="posunúť hypotézu krokmi smernice")
    p.add_argument("hypothesis")
    p.add_argument("--remote", action="store_true", help="výpočty na hub (headless agenti)")
    p.add_argument("--no-push", action="store_true", help="commit registra bez pushu (skúška na vlastnom stroji)")
    p.add_argument("--no-commit", action="store_true", help="register bez commitu (len skúška)")
    p = sub.add_parser("state", help="hotové kroky zo stavu na disku")
    p.add_argument("hypothesis")
    p = sub.add_parser("step1", help="krok 1 hypotézy (utnutie dát, C# parita) a udalosť step1 v registri")
    p.add_argument("hypothesis")
    p = sub.add_parser("submit", help="zadať hypotézu automatu na hube")
    p.add_argument("hypothesis")
    p.add_argument("--header", required=True, help="hlavička hypotézy (.md), schválená používateľom")
    p.add_argument("--note", default="")
    p.add_argument("--wait", action="store_true", help="počkať na výsledok")
    sub.add_parser("tasks", help="úlohy automatu na hube")
    p = sub.add_parser("k-eff-series", help="behy predvolených nastavení kľúčov na L pre k_eff trezoru B (§13 bod 1)")
    p.add_argument("market", help="trh §1 (MNQ, ES, MYM, MGC, 6E, BTC)")
    p.add_argument("--remote", action="store_true", help="behy na hub naraz (headless agenti)")
    p.add_argument("--keys", default="", help="spustiť len tieto kľúče (čiarkou), inak všetky z k0; súbor sérií ostane úplný")
    p.add_argument("--plan", action="store_true", help="len vypísať behy, nič nespúšťať")
    p.add_argument("--roll-adjust", choices=("on", "off"), default=None,
                   help="režim back-adjustu futures (predvolené on, U5.2 bod 6); kľúč v inom režime sa prepočíta")
    p.add_argument("--retry-errors", action="store_true",
                   help="kľúče zastavené s chybou pustiť ešte raz (po oprave príčiny); neznáma stratégia nie")
    a = ap.parse_args(argv)
    if a.cmd in ("submit", "tasks"):
        return _hub_cmd(a)
    if a.cmd == "k-eff-series":
        from . import keff

        keys = [k.strip() for k in a.keys.split(",") if k.strip()] or None
        if a.plan:
            for x in keff.plan(a.market, keys, a.roll_adjust):
                print(x["key"], " ".join(x["argv"]))
            return 0
        out = keff.build_series(a.market, remote=a.remote, keys=keys, roll_adjust=a.roll_adjust,
                                retry_errors=a.retry_errors)
        if out["path"].parent == keff.state_path(a.market).parent:
            print(f"k_eff {a.market} je zamrznuté (§12 bod 6): register sa nemení, rada je len na porovnanie")
        else:
            print(f"ďalej: python -m tester.register k-eff {a.market} --write  (a commit vaults.json a {out['path'].name})")
        return 0
    if a.cmd == "plan":
        s = spec_of(a.hypothesis)
        print(json.dumps({"key": s.key, "market": s.market, "pair": s.pair, "timeframe": s.timeframe,
                          "base": str(s.base),
                          "deviations": {k: d["value"] for k, d in s.deviations.items()},
                          "start": ({k: v for k, v in s.start_profile().items() if k != "_comment"}
                                    if s.deviations else "ZAKLAD (bez odchýlok)"),
                          "params": param_specs(s.grid, s.ties), "ties": s.ties, "rr": s.rr,
                          "seed": s.seed, "steps": STEPS}, ensure_ascii=False, indent=1, default=str))
        return 0
    if a.cmd == "state":
        st = State.load(a.hypothesis)
        for name in STEPS:
            r = st.steps.get(name)
            print(f"{name:7} {r['status'] if r else '-':5} {r.get('reason', '') if r else ''}")
        return 0
    if a.cmd == "step1":
        from .pipeline import step1

        res = step1(a.hypothesis)
        print(json.dumps(res, ensure_ascii=False, default=str))
        return 0
    committer = None if a.no_commit else (lambda m: git_committer(m, push=not a.no_push))
    out = Pipeline(a.hypothesis, remote=a.remote, committer=committer,
                   progress=lambda step, done, total: print(f"[{done}/{total}] {step}", flush=True)).run()
    print(f"{out.hypothesis}: {out.status} pri {out.step} — {out.reason}" + (f" (stav {out.verdict})" if out.verdict
                                                                              else ""))
    return {"done": 0, "stop": 0, "fail": 0}.get(out.status, 1)


def _line(t: dict) -> str:
    eta = t.get("eta_seconds")
    eta_txt = f", zostáva ~{eta / 60:.0f} min" if eta else ""
    krok = f"{t.get('step') or '-'} {t.get('done') or 0}/{t.get('total') or '?'}"
    return (f"{t['id']} {t['hypothesis']:22} {t['status']:9} {krok}{eta_txt} ({t.get('submitter')})"
            + (f" — {t['reason']}" if t.get("reason") else "") + (f" [chyba: {t['error']}]" if t.get("error") else "")
            + (f" stav {t['verdict']}" if t.get("verdict") else ""))


def _hub_cmd(a: argparse.Namespace) -> int:
    import time
    from pathlib import Path

    from ..hub.robustjob import hub_client

    client = hub_client()
    if a.cmd == "tasks":
        for t in client.http.get("/api/smernica"):
            print(_line(t))
        return 0
    text = Path(a.header).read_text(encoding="utf-8")
    t = client.http.post("/api/smernica", {"hypothesis": a.hypothesis, "header": text, "submitter": client.name,
                                           "note": a.note})
    print("zadané: " + _line(t))
    if not a.wait:
        return 0
    last = ""
    while t.get("status") not in ("done", "fail", "stop", "cancelled"):
        time.sleep(30)
        t = client.http.get(f"/api/smernica/{t['id']}")
        if _line(t) != last:
            last = _line(t)
            print(last, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
