"""Karta Stratégie (`/api/catalog`): profily po skupinách a najlepší beh stratégie."""

from __future__ import annotations

from pathlib import Path

import pytest

from tester.webapp.api.catalog import equity_curve, explainer_lead, payoff_ratio, profile_group, realized_r
from tester.webapp.store import RunStore


def _run(run_id: str, profile: str, **result):
    res = {"trades": 150, "winrate": 55.0, "pnl_pct": 20.0, "profit_factor": 1.5,
           "max_drawdown_pct": 5.0, "break_even_pct": 0.05, **result}
    return {"id": run_id, "status": "done", "note": "",
            "settings": {"strategy": "ibs", "pair": "BTC/USDT:USDT", "timeframe": "3m",
                         "timerange": "20250904-20260904", "profile": profile},
            "params": {}, "result": res,
            "series": {"equity": [[i, 1.0, float(i)] for i in range(200)], "market": []}}


@pytest.fixture
def client(tmp_path: Path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.webapp.app import create_app
    from tester.webapp.runner import BacktestRunner

    store = RunStore(tmp_path)
    runner = BacktestRunner(store, command_builder=lambda *a: ["python", "-c", "raise SystemExit(0)"])
    return TestClient(create_app(store, runner)), store


def test_profile_group_podla_prefixu(monkeypatch):
    # skupina „prešiel smernicou“ (smernica V1) je zrušená (§13): prefix nerozhoduje, rozhoduje len vlastný profil testera
    from tester.webapp.api import catalog

    monkeypatch.setattr(catalog.user_profiles, "is_user", lambda name, strategy: False)
    assert profile_group("PRESIEL_SMERNICAMI_TKS_1", "tks") == "repo"
    assert profile_group("SMERNICE_CS_NOA_1", "noanet") == "repo"
    assert profile_group("golden_binance_btcusdt_3m", "ibs") == "repo"
    monkeypatch.setattr(catalog.user_profiles, "is_user", lambda name, strategy: True)
    assert profile_group("SMERNICE_CS_NOA_1", "noanet") == "user"      # aj s prefixom smernice


def test_payoff_ratio_z_pf_a_poctu_obchodov():
    # 10 ziskov po 3, 20 strát po 1: PF = 30 / 20 = 1,5, RR = 3
    assert payoff_ratio({"profit_factor": 1.5, "wins": 10, "losses": 20}) == 3.0
    assert payoff_ratio({"profit_factor": 1.5, "wins": 0, "losses": 20}) is None
    assert payoff_ratio({"profit_factor": 1.5}) is None


def test_equity_curve_berie_sucet_a_preriedi():
    rec = {"series": {"equity": [[i, 9.0, float(i)] for i in range(100)]}}
    eq = equity_curve(rec, points=10)
    assert len(eq) == 10 and eq[0] == 0.0 and eq[-1] == 99.0
    assert equity_curve(None) == [] and equity_curve({"series": {}}) == []


def test_catalog_vyberie_najlepsi_beh_a_priradi_ho_profilu(client):
    c, store = client
    # PF 3453 pri pár obchodoch nie je edge — sito ho vynechá, aj keď má najvyšší zisk
    store.save(_run("20260905-120000-aaaaaa", "golden_binance_btcusdt_3m", pnl_pct=900.0, profit_factor=3453.0))
    store.save(_run("20260905-120001-bbbbbb", "tradebot/strategies/ibs/configs/golden_binance_btcusdt_3m.json",
                    pnl_pct=30.0, max_drawdown_pct=5.0))
    store.save(_run("20260905-120002-cccccc", "multicharts_mnq_3m", pnl_pct=10.0, max_drawdown_pct=5.0))
    store.save(_run("20260905-120003-dddddd", "multicharts_mnq_3m", pnl_pct=50.0, trades=10))   # málo obchodov

    rows = {r["key"]: r for r in c.get("/api/catalog").json()["strategies"]}
    ibs = rows["ibs"]
    assert ibs["runs"] == 4 and ibs["last_run"] == "20260905-120003-dddddd"
    assert ibs["best"]["id"] == "20260905-120001-bbbbbb"
    assert ibs["best"]["profile"] == "golden_binance_btcusdt_3m"
    assert len(ibs["best"]["equity"]) == 48 and ibs["best"]["equity"][-1] == 199.0

    prof = {p["name"]: p for p in ibs["profiles"]}
    assert prof["golden_binance_btcusdt_3m"]["group"] == "repo"
    assert prof["golden_binance_btcusdt_3m"]["best_run"]["id"] == "20260905-120001-bbbbbb"   # cesta aj meno
    assert prof["multicharts_mnq_3m"]["best_run"]["id"] == "20260905-120002-cccccc"
    assert prof["golden_coinbase_btcusd_3m"]["best_run"] is None
    # stratégia bez behov v histórii je v katalógu tiež, len bez najlepšieho behu
    assert rows["orb"]["best"] is None and rows["orb"]["runs"] == 0


def test_karta_ma_popis_z_vysvetlivky_kazdej_strategie():
    """Popis na karte je veta „V jednej vete“ z VYSVETLIVKA.md — má ju každá stratégia v registri."""
    from tradebot.strategies import STRATEGIES

    assert explainer_lead("# X\n\n> V jednej vete: kúpi dno.\n\nďalej") == "kúpi dno."
    assert explainer_lead("> V jednej vete: obchoduje **veľké medzery** a `FVG`.") == "obchoduje veľké medzery a FVG."
    assert explainer_lead("# bez vety") == ""
    chyba = [k for k, s in STRATEGIES.items() if not explainer_lead(s.explainer())]
    assert not chyba, f"stratégie bez vety „V jednej vete“ vo VYSVETLIVKA.md: {chyba}"


# --------------------------------------------------------------------------- #
# hodnotenie stratégie (`/api/catalog/<key>/report`) — okno po kliknutí na kartu
# --------------------------------------------------------------------------- #

def _win(run_id: str, window: str, trades: list[tuple[str, float]], checkup: str | None = None,
         profile: str = "multicharts_mnq_3m"):
    cum, eq = 0.0, []
    for t, v in trades:
        cum += v
        eq.append([t, v, cum])
    rec = _run(run_id, profile, pnl_pct=round(cum, 2))
    rec["settings"]["timerange"] = window
    if checkup:
        rec["settings"]["checkup"] = {"id": checkup, "strategy": "ibs"}
    rec["series"] = {"equity": eq, "market": []}
    return rec


def test_parse_analytika_rozdeli_sekcie_a_posudok_zvlast():
    from tester.webapp.api.catalog_report import parse_analytika

    text = """# Základná analytika — X (`x`)

Zmerané 2026-10-26 na `MNQ/USD` 5m, engine `multicharts`, profil `tester/profiles/SMERNICE_CS_NOA_1.json`.

## V čom je dobrá

- zisková v 5 z 5 referenčných okien

## Kde má chyby

- 81.9 % obchodov končí na čase

## Charakter

**Prerazenie (breakout)** (istota dobrá)

- medián držania 4.5 barov

## Posudok (AI)

1. **Na čo sa to hodí**
<!-- POSUDOK cisla=889ebe26 -->

Áno, použiteľné.

<!-- POSUDOK KONIEC -->
"""
    a = parse_analytika(text)
    assert a["exists"] and a["profile"] == "smernice_cs_noa_1"
    assert a["good"] == ["zisková v 5 z 5 referenčných okien"] and a["bad"] == ["81.9 % obchodov končí na čase"]
    assert a["character"] == "Prerazenie (breakout) (istota dobrá)"
    assert [s["title"] for s in a["sections"]] == ["Charakter"]          # verdikty a posudok idú zvlášť
    assert a["posudok"] == "Áno, použiteľné."
    assert parse_analytika("") == {"exists": False}


def test_chain_trades_vynecha_obchody_z_prekryvu_okien():
    from tester.webapp.api.catalog_report import chain_trades, trade_stats

    a = {"series": {"equity": [["2024-08-01T10:00", 2.0, 2.0], ["2024-09-10T10:00", -1.0, 1.0]]}}
    b = {"series": {"equity": [["2024-09-10T10:00", -1.0, -1.0], ["2024-10-05T10:00", 3.0, 2.0]]}}
    trades = chain_trades([a, None, b])
    assert trades == [("2024-08-01T10:00", 2.0), ("2024-09-10T10:00", -1.0), ("2024-10-05T10:00", 3.0)]
    s = trade_stats(trades)
    assert s["trades"] == 3 and s["pnl_pct"] == 4.0 and s["profit_factor"] == 5.0
    assert s["max_dd_pct"] == 1.0 and s["rr"] == 2.5 and s["loss_streak"] == 1
    assert trade_stats([]) == {}


def test_report_vyberie_najuplnejsi_checkup_a_posklada_vykon(client):
    c, store = client
    from tester.register import l_windows

    # SMERNICA V2: výkon profilu len z okien L trhu (BTC: tri roky L); behy na trezore / roku A sa nerátajú
    w = tuple(l_windows("BTC"))
    store.save(_win("20261001-110000-ffffff", "20250904-20260904", [("2025-10-10T15:00:00+00:00", 50.0)],
                    checkup="ck-old"))
    # úplný checkup (všetky okná L) vyhrá nad novším neúplným (1 okno)
    for i, win in enumerate(w):
        y = 2022 + i
        store.save(_win(f"20261001-12000{i}-aaaaa{i}", win,
                        [(f"{y}-01-10T15:00:00+00:00", 1.0), (f"{y}-03-10T15:00:00+00:00", -0.5)], checkup="ck-old"))
    store.save(_win("20261002-120000-bbbbbb", w[0], [("2022-01-10T15:00:00+00:00", 9.0)], checkup="ck-new"))

    d = c.get("/api/catalog/ibs/report", params={"profile": "multicharts_mnq_3m"}).json()
    perf = d["performance"]
    assert d["profile"]["name"] == "multicharts_mnq_3m" and d["profile"]["group"] == "repo"
    assert perf["checkup_id"] == "ck-old" and len(perf["windows"]) == 3 and perf["positive_windows"] == 3
    assert perf["expected_windows"] == list(w)
    assert perf["stats"]["trades"] == 6 and perf["stats"]["pnl_pct"] == 1.5          # rok A (+50) sa nezarátal
    assert [y["year"] for y in perf["years"]] == ["2022", "2023", "2024"]
    assert perf["months"]["2022"] == {"01": 1.0, "03": -0.5}
    assert perf["curve"][0][1] == 0.0 and perf["curve"][-1][1] == 1.5
    assert d["runs"]["profile_total"] == 5 and d["runs"]["recent"][0]["id"] == "20261002-120000-bbbbbb"

    # profil bez behov: žiadny výkon, ale okno sa poskladá
    e = c.get("/api/catalog/ibs/report", params={"profile": "golden_coinbase_btcusd_3m"}).json()
    assert e["performance"] is None and e["single"] is None and e["runs"]["profile_total"] == 0
    assert c.get("/api/catalog/neznama/report").status_code == 404


def test_report_dokument_len_zo_zoznamu(client):
    c, _ = client
    d = c.get("/api/catalog/ibs/report").json()
    assert all(x["id"].startswith(("s/", "m/")) for x in d["docs"])
    if d["docs"]:
        first = d["docs"][0]["id"]
        assert c.get("/api/catalog/ibs/doc", params={"id": first}).json()["markdown"]
    assert c.get("/api/catalog/ibs/doc", params={"id": "s/../../../../README.md"}).status_code == 404


def test_realized_r_kde_zatvara_v_nasobkoch_rizika():
    """Long s TP na 0,5 R, short so stopom (−1 R), obchod bez stopu sa nepočíta."""
    t = [
        {"open_rate": 100.0, "close_rate": 105.0, "initial_stop_loss_abs": 90.0, "is_short": False},   # +0,5 R
        {"open_rate": 200.0, "close_rate": 204.0, "initial_stop_loss_abs": 204.0, "is_short": True},   # −1 R
        {"open_rate": 50.0, "close_rate": 51.0, "is_short": False},                                    # bez stopu
        {"open_rate": 10.0, "close_rate": 9.0, "initial_stop_loss_abs": 10.0, "is_short": False},      # nulové riziko
    ]
    r = realized_r(t)
    assert r == {"r_win": 0.5, "r_loss": -1.0, "r_avg": -0.25, "r_n": 2}
    assert realized_r([]) == {}


def test_katalog_sa_sklada_len_ked_sa_zmenia_vstupy(client, monkeypatch):
    """Audit M-WEB-3: karta Stratégie skladala pri každom otvorení celú históriu, stovky profilov a dokumenty
    všetkých stratégií. Druhé volanie bez zmeny ide z cache; nový beh ju zneplatní."""
    from tester.webapp.api import catalog as mod

    c, store = client
    store.save(_run("20260905-120000-aaaaaa", "golden_binance_btcusdt_3m"))
    volania: list[int] = []
    povodny = mod.catalog
    monkeypatch.setattr(mod, "catalog", lambda *a, **k: volania.append(1) or povodny(*a, **k))

    prvy = c.get("/api/catalog").json()
    druhy = c.get("/api/catalog").json()
    assert druhy == prvy and len(volania) == 1
    ibs = next(s for s in prvy["strategies"] if s["key"] == "ibs")
    assert ibs["runs"] == 1

    store.save(_run("20260906-120000-bbbbbb", "golden_binance_btcusdt_3m"))
    treti = c.get("/api/catalog").json()
    assert len(volania) == 2
    assert next(s for s in treti["strategies"] if s["key"] == "ibs")["runs"] == 2
    store.delete("20260906-120000-bbbbbb")
    assert next(s for s in c.get("/api/catalog").json()["strategies"] if s["key"] == "ibs")["runs"] == 1
    assert len(volania) == 3


def test_presli_smernicou_je_stav_registra(tmp_path):
    """„Prešiel smernicou“ = ✅ / 🟡 z kópie stavu registra v profile (§13), nie prefix mena profilu (smernica V1)."""
    import json

    from tester.webapp import profiles as up

    def prof(name, robust):
        p = tmp_path / f"{name}.json"
        p.write_text(json.dumps({"x": 1, **({"_robust": robust} if robust else {})}), encoding="utf-8")
        return p

    reg = {"smernica": "V2", "source": "register", "hypothesis": "h"}
    assert up._register_status(prof("PRESIEL_SMERNICAMI_X_1", None)) is None          # prefix sám nestačí
    assert up._register_status(prof("a", {**reg, "status": "🟡"})) == "🟡"
    assert up._register_status(prof("b", {**reg, "status": "✅", "source": None})) is None  # mimo registra nie
    assert up._register_status(prof("c", {"status": "✅"})) is None                     # starý `_robust` pred V2


# --------------------------------------------------------------------------- #
# cache súborov v sqlite (`filecache`) — katalóg z cache = katalóg zo súborov
# --------------------------------------------------------------------------- #


def test_filecache_cita_subor_len_ked_sa_zmenil(tmp_path):
    import os

    from tester.webapp.filecache import FileCache

    f = tmp_path / "a.txt"
    f.write_text("1", encoding="utf-8")
    db = tmp_path / "files.sqlite3"
    volania: list[str] = []

    def calc():
        volania.append(f.read_text(encoding="utf-8"))
        return {"v": volania[-1]}

    fc = FileCache(db)
    assert fc.get("k", f, calc) == {"v": "1"} and fc.get("k", f, calc) == {"v": "1"}
    assert len(volania) == 1
    fc.flush()
    # nový proces (nová inštancia) berie hodnotu zo sqlite, súbor neotvorí
    assert FileCache(db).get("k", f, calc) == {"v": "1"} and len(volania) == 1
    f.write_text("22", encoding="utf-8")
    st = os.stat(f)
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    assert FileCache(db).get("k", f, calc) == {"v": "22"} and len(volania) == 2
    # chýbajúci súbor sa nezapisuje; riadok zmiznutého súboru zmaže prvý `flush` procesu
    f.unlink()
    fc3 = FileCache(db)
    assert fc3.get("k", f, lambda: None) is None
    fc3.flush()
    import sqlite3

    assert sqlite3.connect(db).execute("SELECT COUNT(*) FROM files").fetchone()[0] == 0


def test_filecache_bez_sqlite_funguje_v_pamati(tmp_path):
    from tester.webapp.filecache import FileCache

    f = tmp_path / "a.txt"
    f.write_text("x", encoding="utf-8")
    (tmp_path / "blok").write_text("", encoding="utf-8")
    fc = FileCache(tmp_path / "blok" / "files.sqlite3")   # rodič je súbor — sqlite sa neotvorí
    volania: list[int] = []
    assert fc.get("k", f, lambda: volania.append(1) or 5) == 5
    assert fc.get("k", f, lambda: volania.append(1) or 5) == 5 and len(volania) == 1
    fc.flush()


def test_last_status_od_konca_ako_cely_subor(tmp_path):
    import json

    from tester.webapp.api.catalog import last_status

    p = tmp_path / "h.jsonl"
    riadky = [json.dumps({"event": "trial", "x": "y" * 50, "i": i}) for i in range(300)]
    riadky.insert(40, json.dumps({"event": "status", "status": "⏳", "reason": "prvý"}, ensure_ascii=False))
    riadky.insert(120, json.dumps({"event": "status", "status": "🟡", "reason": "druhý"}, ensure_ascii=False))
    p.write_text("\n".join(riadky) + "\n", encoding="utf-8")
    for block in (7, 64, 1000, 1 << 16):   # stav ďaleko od konca a bloky menšie aj väčšie ako riadok
        assert last_status(p, block=block) == {"status": "🟡", "reason": "druhý"}
    p.write_text("\n".join(r for r in riadky if '"status"' not in r), encoding="utf-8")
    assert last_status(p, block=64) is None
    assert last_status(tmp_path / "chyba.jsonl") is None


def test_katalog_z_cache_je_ten_isty_ako_zo_suborov(client, tmp_path):
    import json

    from tester.webapp.api import catalog as mod
    from tester.webapp.filecache import FileCache

    _, store = client
    store.save(_run("20260905-120001-bbbbbb", "golden_binance_btcusdt_3m", pnl_pct=30.0),
               trades=[{"open_rate": 100.0, "close_rate": 110.0, "initial_stop_loss_abs": 95.0, "is_short": False,
                        "point_value": 1.0}])
    store.save(_run("20260905-120002-cccccc", "multicharts_mnq_3m", pnl_pct=10.0))
    zo_suborov = mod.catalog(store.all(), store.get, store.trades)

    class Pocitadlo(FileCache):
        vypocty = 0

        def get(self, kind, path, compute):
            def c():
                Pocitadlo.vypocty += 1
                return compute()
            return super().get(kind, path, c)

    db = tmp_path / "cache" / "files.sqlite3"
    prvy = mod.catalog(store.all(), store.get, store.trades, cache=Pocitadlo(db), runs_root=store.root)
    naplnene = Pocitadlo.vypocty
    druhy = mod.catalog(store.all(), store.get, store.trades, cache=Pocitadlo(db), runs_root=store.root)
    dump = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False, default=str)   # noqa: E731
    assert dump(prvy) == dump(zo_suborov) and dump(druhy) == dump(zo_suborov)
    assert naplnene > 0 and Pocitadlo.vypocty == naplnene   # druhé skladanie (nový proces) nič neprepočítalo
    ibs = next(s for s in druhy if s["key"] == "ibs")
    assert ibs["best"]["r_n"] == 1 and len(ibs["best"]["equity"]) == 48


def test_odtlacok_katalogu_vidi_zmenu_registra(client, tmp_path, monkeypatch):
    """Stav hypotézy z registra je vstup katalógu — zmena denníka musí katalóg poskladať znova."""
    from tester.webapp.api import catalog as mod
    from tradebot.core import paths

    _, store = client
    reg = tmp_path / "register"
    reg.mkdir()
    monkeypatch.setattr(paths, "REGISTER_DIR", reg)
    (reg / "mnq-ibs.md").write_text("# h\n", encoding="utf-8")
    (reg / "mnq-ibs.jsonl").write_text('{"event": "status", "status": "⏳"}\n', encoding="utf-8")
    prvy = mod.inputs_key(store)
    with open(reg / "mnq-ibs.jsonl", "a", encoding="utf-8") as fh:
        fh.write('{"event": "status", "status": "❌"}\n')
    assert mod.inputs_key(store) != prvy
    assert mod.hypothesis_states()["ibs"]["stav"] == "❌"


def test_riadok_historie_nesie_znacku_s17():
    """SMERNICA §20 bod 5: riadok histórie nesie `risk_untestable` a `skipped_risk` pre poznámku pri behu."""
    from tester.webapp.store import summarize_for_list

    row = summarize_for_list({"id": "x", "result": {"trades": 0, "skipped_risk": 4, "risk_untestable": "§17"}}, {})
    assert row["result"]["risk_untestable"] == "§17" and row["result"]["skipped_risk"] == 4


def test_katalog_pocita_poznamku_s17_pri_skladani(client, tmp_path, monkeypatch):
    """SMERNICA §20 bod 5: karta hypotézy nesie poznámku §17 z indexu lokálnej histórie; bez indexu nie, stav sa
    nemení a udalosť `status` v registri ju nenesie."""
    import json

    from tester.webapp.api import catalog as mod
    from tradebot.core import paths

    _, store = client
    reg = tmp_path / "register"
    reg.mkdir()
    monkeypatch.setattr(paths, "REGISTER_DIR", reg)
    monkeypatch.setattr("tester.register.REGISTER_DIR", reg)
    rid = "20261218-100000-aaaaaa"
    store.save(_run(rid, "x", trades=0, skipped_risk=5, risk_untestable="§17"))
    (reg / "mnq-ibs.md").write_text("# h\n", encoding="utf-8")
    (reg / "mnq-ibs.jsonl").write_text(json.dumps({"source": "grid", "key": "ibs", "run": rid}) + "\n"
                                       + '{"event": "status", "status": "⏳", "reason": "chýba"}\n', encoding="utf-8")
    hyp = lambda cards: next(c for c in cards if c["key"] == "ibs")["hyp"]   # noqa: E731
    s_indexom, bez = hyp(mod.catalog(store.all(), store.get, index=store.index)), hyp(mod.catalog(store.all(), store.get))
    if s_indexom is None:
        pytest.skip("profil ibs v repozitári má stav, karta hypotézu neukazuje")
    assert s_indexom["s17"].startswith("netestovateľná podľa §17: 1 z 1 behov") and bez["s17"] is None
    assert s_indexom["stav"] == bez["stav"] == "⏳" and s_indexom["reason"] == bez["reason"]
