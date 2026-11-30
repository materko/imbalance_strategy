"""Ochrana účtu v C# jadre (SMERNICA V2 U1) bez pythonnet: malý C# program nad `TradeBot.dll`, preložený tým istým
kompilátorom ako jadro (`csc` / `mcs`) a spustený cez Mono (na Windows priamo).

Námietka 32 A24: testy fasády `StaticHost` (`test_mt5_static_host.py`) idú cez pythonnet a na stroji bez neho by sa
celá ochrana účtu ticho preskočila. Tento test potrebuje len kompilátor a Mono — tie isté, ktoré potrebuje build
jadra —, takže beží všade, kde sa jadro prekladá. Bez kompilátora / Mono sa preskočí s dôvodom; v CI (`CI` v
prostredí) je to chyba, nie skip.

Overuje: základ dňa pri neskorom štarte zo zostatku k začiatku dňa (32 A4, „štart po polnoci so stratou“),
začiatok dňa cez letný čas, rezervácie rizika čakajúcich vstupov a dva limity vyplnené naraz (32 A2), atomický zámok
duplicity pri súčasnom štarte (32 A20) a tie isté veci cez fasádu `StaticHost` (verzia 8).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PROBE = r'''
using System;
using System.Collections.Generic;
using System.IO;
using System.Threading;
using TradeBot.Core;

public static class Probe
{
    static int _fails;
    static void Check(bool ok, string what)
    {
        if (!ok) { _fails++; Console.WriteLine("FAIL " + what); }
        else Console.WriteLine("ok   " + what);
    }
    static long Ms(int y, int mo, int d, int h, int mi)
    {
        return (long)(new DateTime(y, mo, d, h, mi, 0, DateTimeKind.Utc) - new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalMilliseconds;
    }

    public static int Main(string[] args)
    {
        string dir = args[0];
        DailyStopRule prague = new DailyStopRule(4.0, "Europe/Prague", "00:00");
        DailyStopRule ny = new DailyStopRule(4.0, "America/New_York", "18:00");

        // -- zaciatok dna cez letny cas
        Check(prague.DayStartMs(Ms(2026, 7, 15, 10, 0)) == Ms(2026, 7, 14, 22, 0), "Praha leto: den od 22:00 UTC");
        Check(prague.DayStartMs(Ms(2026, 11, 25, 10, 0)) == Ms(2026, 11, 24, 23, 0), "Praha zima: den od 23:00 UTC");
        Check(prague.DayStartMs(Ms(2026, 3, 29, 12, 0)) == Ms(2026, 3, 28, 23, 0), "Praha den prechodu na letny cas");
        Check(prague.DayStartMs(Ms(2026, 10, 25, 12, 0)) == Ms(2026, 10, 24, 22, 0), "Praha den prechodu na zimny cas");
        Check(ny.DayStartMs(Ms(2026, 11, 25, 15, 0)) == Ms(2026, 11, 24, 23, 0), "CME 18:00 NY zima");
        Check(ny.DayStartMs(Ms(2026, 7, 15, 15, 0)) == Ms(2026, 7, 14, 22, 0), "CME 18:00 NY leto");

        // -- 32 A4: start po polnoci so stratou. Realizovane -3 % pred startom EA, potom equity 93 500 zo 100 000.
        DailyStop.ResetShared();
        DailyStop late = DailyStop.For(dir, "mt5-late", prague);
        long t = Ms(2026, 11, 25, 8, 0);   // 9:00 Praha, EA bezi az od teraz
        Check(late.Check(prague, t, 93500, 97000, 100000), "neskory start so zostatkom k zaciatku dna z historie: zastavi");
        Check(late.Base == 100000 && late.BaseSource == "history", "zaklad = zostatok k zaciatku dna (history)");
        DailyStop.ResetShared();
        DailyStop blind = DailyStop.For(dir, "mt5-blind", prague);
        Check(!blind.Check(prague, t, 93500, 97000, double.NaN), "bez historie zaklad z prveho pozorovania (nezastavi)");
        Check(blind.BaseSource == "late" && blind.Text(prague).Contains("POZOR"), "bez historie = late a varovanie v texte");
        // pozorovanie hned po resete (do 5 min): max(balance, equity, zostatok k zaciatku dna)
        DailyStop.ResetShared();
        DailyStop early = DailyStop.For(dir, "mt5-early", prague);
        early.Check(prague, Ms(2026, 11, 24, 23, 2), 99000, 99500, 100000);
        Check(early.Base == 100000 && early.BaseSource == "reset", "pri resete: max(balance, equity, zostatok k zaciatku dna)");
        // restart: zaklad zo suboru stavu, nie znova
        DailyStop.ResetShared();
        DailyStop again = DailyStop.For(dir, "mt5-late", prague);
        again.Check(prague, t + 60000, 99000, 99000, double.NaN);
        Check(again.Base == 100000 && again.Stopped, "po restarte zaklad a zastavenie zo suboru");

        // -- 32 A2: rezervacie rizika cakajucich vstupov, dva limity vyplnene naraz
        AccountGuard.ResetPending();
        double equity = 100000;   // limit 1,5 % = 1500
        long now = Ms(2026, 11, 25, 15, 0);
        AccountGuard.Reserve(dir, "mt5-r", "eaA|L-1", 1000, now);
        double pend = AccountGuard.PendingRisk(dir, "mt5-r", "eaB|L-2", now);
        Check(pend == 1000, "cakajuci vstup inej instancie sa rata");
        Check(AccountGuard.RiskVerdict(0 + pend, 1000, equity, 1.5) != "", "druhy cakajuci limit nad 1,5 % sa neodosle");
        Check(AccountGuard.RiskVerdict(0 + pend, 400, equity, 1.5) == "", "maly druhy vstup sa zmesti");
        Check(AccountGuard.PendingRisk(dir, "mt5-r", "eaA|L-1", now) == 0, "vlastna rezervacia sa nerata");
        AccountGuard.ResetPending();   // iny proces: rezervacie zo suboru
        Check(AccountGuard.PendingRisk(dir, "mt5-r", "", now + 1000) == 1000, "rezervacia zo suboru (iny proces)");
        Check(AccountGuard.PendingRisk(dir, "mt5-r", "", now + AccountGuard.PendingFreshMs + 1) == 0, "neobnovena rezervacia vyprsi");
        AccountGuard.Reserve(dir, "mt5-r", "eaC|S-1", double.NaN, now);
        Check(double.IsNaN(AccountGuard.PendingRisk(dir, "mt5-r", "", now)), "cakajuci vstup bez SL = nezname riziko");
        AccountGuard.Release(dir, "mt5-r", "eaC|S-1");
        AccountGuard.Release(dir, "mt5-r", "eaA|L-1");
        Check(AccountGuard.PendingRisk(dir, "mt5-r", "", now) == 0, "uvolnene po fille / zruseni");
        // obe instancie presli kontrolou naraz a oba limity sa vyplnili: po fille ostatne 1000 + tento 2 loty x 500
        Check(AccountGuard.AllowedVolume(1000, 500, 2, equity, 1.5, 1, 1) == 1, "po fille: zmensit z 2 na 1 lot");
        Check(AccountGuard.AllowedVolume(1400, 500, 2, equity, 1.5, 1, 1) == 0, "po fille: pod minimum = zavriet");
        Check(AccountGuard.AllowedVolume(500, 500, 2, equity, 1.5, 1, 1) == 2, "v limite nic");
        Check(AccountGuard.AllowedVolume(1000, 500, 2, equity, 0, 1, 1) == 2, "0 % = vypnute");
        Check(Math.Abs(AccountGuard.AllowedVolume(1000, 500, 2, equity, 1.5, 0.01, 0.01) - 1.0) < 1e-9, "lotovy krok 0,01");
        // 39 C3: obchod 1,49 % (2 loty x 745) po sklze 1 tick pri SL 20 tickov = 1,5645 % - v tolerancii, nezatvori
        Check(AccountGuard.AllowedVolume(0, 745 * 21.0 / 20.0, 2, equity, 1.5, 1, 1) == 2, "sklz 1 tick pri riziku 1,49 % nezatvori");
        Check(AccountGuard.AllowedVolume(0, 745 * 21.0 / 20.0, 2, equity, 1.5, 0, 1, 1) == 1, "bez tolerancie by zmensil");
        Check(AccountGuard.AllowedVolume(0, 840, 2, equity, 1.5, 1, 1) == 1, "1,68 % (nad 1,65 %) zmensi na presny limit");
        Check(AccountGuard.DefaultPostFillTolerancePct == 10, "predvolena tolerancia 10 % limitu");
        // 39 C11: tolerancia nad 25 % sa oreze - 2,0 % (dvojity fill) zasiahne aj pri nastavenych 50 %
        Check(AccountGuard.ClampTolerance(50) == 25 && AccountGuard.ClampTolerance(-3) == 0, "tolerancia orezana na 0-25");
        Check(AccountGuard.AllowedVolume(0, 1000, 2, equity, 1.5, 50, 1, 1) == 1, "50 % = 25 %: 2,0 % sa zmensi");
        Check(StaticHost.RiskTolerance(50) == 25 && StaticHost.RiskTolerance(-1) == 10 && StaticHost.RiskTolerance(15) == 15, "RiskTolerance");

        // -- 32 A20: zamok duplicity bez preteku - z 8 sucasnych startov vyhra jeden
        string lockPath = DupLock.PathOf(dir, "grp-111,222", "ibsnet", "p");
        int winners = 0;
        List<Thread> threads = new List<Thread>();
        for (int i = 0; i < 8; i++)
        {
            string owner = "mt5-" + i + "|T";
            Thread th = new Thread(delegate() { string o; if (DupLock.Claim(lockPath, owner, now, out o)) Interlocked.Increment(ref winners); });
            threads.Add(th);
        }
        foreach (Thread th in threads) th.Start();
        foreach (Thread th in threads) th.Join();
        Check(winners == 1, "atomicky zamok: z 8 sucasnych startov vyhra 1 (" + winners + ")");
        string other;
        string holder = File.ReadAllText(lockPath).Split('\n')[0].Trim();
        Check(!DupLock.Refresh(lockPath, "mt5-x|T", now + 1000), "cudzi zivy zamok sa obnovou neprepise");
        // 39 C5: rozpisany (prazdny) zamok - kratko pocka a skusi znova; ked ho medzitym niekto dopise, vidi vlastnika
        string wpath = DupLock.PathOf(dir, "grp-w", "ibsnet", "p");
        File.WriteAllText(wpath, "");
        Thread writer = new Thread(delegate() { Thread.Sleep(60); File.WriteAllText(wpath, "mt5-w|T\n" + now + "\n"); });
        writer.Start();
        string wOther;
        bool wGot = DupLock.Claim(wpath, "mt5-v|T", now + 10, out wOther);
        writer.Join();
        Check(!wGot && wOther == "mt5-w|T", "rozpisany zamok: po retry vidi vlastnika (" + wOther + ")");
        Check(DupLock.Claim(lockPath, "mt5-x|T", now + DupLock.FreshMs + 1, out other), "stary zamok sa prevezme");
        Check(!DupLock.Refresh(lockPath, holder, now + DupLock.FreshMs + 2), "povodny vlastnik po prevzati neprepise");

        // -- fasada StaticHost (MQL5 ju vola rovnako)
        Check(StaticHost.Version() == 8, "fasada verzie 8");
        DailyStop.ResetShared();
        Check(StaticHost.DailyStopCheckDay(dir, "mt5-f", 4.0, "Europe/Prague", "00:00", t, 93500, 97000, 100000) == 1, "DailyStopCheckDay zastavi");
        Check(StaticHost.DailyStopBaseSource(dir, "mt5-f", 4.0, "Europe/Prague", "00:00") == "history", "DailyStopBaseSource");
        Check(StaticHost.DailyStopDayStartMs(4.0, "Europe/Prague", "00:00", t) == Ms(2026, 11, 24, 23, 0), "DailyStopDayStartMs");
        Check(StaticHost.DailyStopCheckDay(dir, "mt5-g", 4.0, "Europe/Prague", "00:00", t, 93500, 97000, -1) == 0, "-1 = bez historie");
        Check(StaticHost.RiskReserve(dir, "mt5-f", "k1", -1, now) == 1 && StaticHost.RiskPending(dir, "mt5-f", "", now) == -1, "RiskPending bez SL = -1");
        Check(StaticHost.RiskRelease(dir, "mt5-f", "k1") == 1 && StaticHost.RiskPending(dir, "mt5-f", "", now) == 0, "RiskRelease");
        Check(StaticHost.RiskAllowedVolume(1000, 500, 2, equity, 1.5, 10, 1, 1) == 1, "RiskAllowedVolume");
        Check(StaticHost.RiskAllowedVolume(0, 760, 2, equity, 1.5, -1, 1, 1) == 2, "RiskAllowedVolume -1 = predvolena tolerancia");
        Check(StaticHost.DupClaim(dir, "grp-a", "ibsnet", "p", "A|1", now) == "", "DupClaim prvy");
        Check(StaticHost.DupClaim(dir, "grp-a", "ibsnet", "p", "B|2", now + 1) == "A|1", "DupClaim druhy vidi vlastnika");
        Check(StaticHost.DupRefresh(dir, "grp-a", "ibsnet", "p", "B|2", now + 2) == 0, "DupRefresh cudzieho = 0");
        Check(StaticHost.DupRelease(dir, "grp-a", "ibsnet", "p", "A|1") == 1
              && StaticHost.DupClaim(dir, "grp-a", "ibsnet", "p", "B|2", now + 3) == "", "DupRelease uvolni");
        Check(StaticHost.AccountGroupOf("222", "222-S", "111,222") == "grp-111,222", "AccountGroupOf");

        Console.WriteLine(_fails == 0 ? "ALL OK" : _fails + " FAILED");
        return _fails == 0 ? 0 : 1;
    }
}
'''


def _unavailable(reason: str) -> None:
    if os.environ.get("CI"):
        pytest.fail(f"C# testy ochrany účtu sa v CI nesmú preskočiť: {reason}")
    pytest.skip(reason)


def test_ochrana_uctu_v_jadre_bez_pythonnet(tmp_path: Path):
    from tradebot.adapters.csharp.build import BuildError, _compile, ensure_built, find_compiler

    try:
        compiler = find_compiler()
        dll = ensure_built()
    except BuildError as exc:
        _unavailable(f"C# kompilátor / jadro nie je k dispozícii: {exc}")
    run: list[str] = []
    if sys.platform != "win32":
        mono = shutil.which("mono")
        if mono is None:
            _unavailable("na spustenie C# testu ochrany účtu treba Mono (`brew install mono`)")
        run = [mono]
    src = tmp_path / "Probe.cs"
    src.write_text(PROBE, encoding="utf-8")
    exe = tmp_path / "Probe.exe"
    _compile(compiler, "exe", exe, [src], [dll])
    shutil.copy2(dll, tmp_path / dll.name)   # Mono hľadá referencie vedľa .exe
    state = tmp_path / "state"
    state.mkdir()
    done = subprocess.run([*run, str(exe), str(state)], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0 and "ALL OK" in done.stdout, done.stdout + done.stderr
