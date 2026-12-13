// Back-adjust futures radu pomerom (SMERNICA V2 U5.2) - zrkadlo `tradebot/core/rolls.py`
// (roll_points, adjust_factors, back_adjust). Vysledok musi sediet do bitu:
//
// * novy kontrakt plati od 00:00 UTC dna rollu (`startMs`);
// * faktor baru = sucin skokov vsetkych rollov so startMs > cas baru;
// * sucin sa sklada od posledneho rollu dozadu (f[i] = skok[i] * f[i + 1]), bar po poslednom rolle ma faktor 1,0;
// * upraveny rad = OHLC * faktor, cas a objem sa nemenia, surovy rad ostava nedotknuty;
// * do behu sa zatial nezapaja (navrh `docs/audity/2026-11-27-smernica-v2/U52_NAVRH.md`).
using System;

namespace TradeBot.Backtest
{
    public static class RollAdjust
    {
        /// <summary>Faktor pre kazdy cas. `startMs` vzostupne, `jumps` rovnako dlhe, skok &gt; 0.</summary>
        public static double[] Factors(long[] startMs, double[] jumps, long[] times)
        {
            if (startMs == null || jumps == null || startMs.Length != jumps.Length)
                throw new ArgumentException("rolly: startMs a jumps musia mat rovnaku dlzku");
            int n = startMs.Length;
            double[] suffix = new double[n + 1];
            suffix[n] = 1.0;
            for (int i = n - 1; i >= 0; i--)
            {
                if (!(jumps[i] > 0)) throw new ArgumentException("rolly: skok musi byt > 0");
                if (i + 1 < n && startMs[i] > startMs[i + 1]) throw new ArgumentException("rolly: startMs nie su vzostupne");
                suffix[i] = jumps[i] * suffix[i + 1];
            }
            double[] f = new double[times.Length];
            for (int k = 0; k < times.Length; k++)
            {
                int lo = 0, hi = n;   // bisect_right: pocet rollov so startMs <= cas
                while (lo < hi) { int mid = (lo + hi) >> 1; if (startMs[mid] <= times[k]) lo = mid + 1; else hi = mid; }
                f[k] = suffix[lo];
            }
            return f;
        }

        /// <summary>Kopia sviecok s OHLC * faktor; cas a objem su tie iste polia hodnot (kopia).</summary>
        public static Candles BackAdjust(Candles c, long[] startMs, double[] jumps)
        {
            double[] f = Factors(startMs, jumps, c.Time);
            int m = c.Count;
            Candles o = new Candles();
            o.Time = (long[])c.Time.Clone();
            o.Volume = (double[])c.Volume.Clone();
            o.Open = new double[m];
            o.High = new double[m];
            o.Low = new double[m];
            o.Close = new double[m];
            for (int i = 0; i < m; i++)
            {
                o.Open[i] = c.Open[i] * f[i];
                o.High[i] = c.High[i] * f[i];
                o.Low[i] = c.Low[i] * f[i];
                o.Close[i] = c.Close[i] * f[i];
            }
            return o;
        }
    }
}
