// Aritmetika presne ako v Pythone - tam, kde sa vstavana funkcia Pythonu lisi od "samozrejmeho" C#.
// C# jadro sa s Python predlohou porovnava na rovnost, takze aj posledny bit musi sediet.
using System;
using System.Collections.Generic;
using System.Globalization;

namespace TradeBot.Core
{
    public static class PyMath
    {
        /// <summary>Python `sum()` nad floatmi. Od Pythonu 3.12 to NIE JE obycajny cyklus zlava doprava,
        /// ale Neumaierova kompenzovana suma (CPython `builtin_sum_impl`) - vysledok sa od cyklu lisi
        /// v poslednych bitoch a porovnanie `>=` na hrane sa potom preklopi. Python engine, ktory
        /// pise `sum(...)`, sa preto v C# prepisuje cez toto; explicitny cyklus v Pythone cez cyklus.</summary>
        public static double Sum(IEnumerable<double> values)
        {
            double f = 0.0, c = 0.0;
            foreach (double x in values)
            {
                double t = f + x;
                if (Math.Abs(f) >= Math.Abs(x)) c += (f - t) + x;
                else c += (x - t) + f;
                f = t;
            }
            // CPython: kompenzaciu nepridavat, ked by nekonecny/preteceny sucet zmenila na NaN
            if (c != 0.0 && !double.IsInfinity(c) && !double.IsNaN(c)) f += c;
            return f;
        }

        /// <summary>Python `f"{x:g}"` - 6 platnych cifier, bez koncovych nul; exponent pri exp &lt; -4 alebo &gt;= 6.
        /// Zaokruhluje sa ako Python: podla presnej binarnej hodnoty double, na parne pri presnej polovici.
        /// Pocita sa v celych cislach bez obmedzenia velkosti (x = m * 2^p proti 10^s), takze vysledok sedi
        /// pre vsetky konecne double vratane subnormalnych; .NET format ani decimal sa nepouziva.</summary>
        public static string FormatG(double x)
        {
            if (double.IsNaN(x)) return "nan";
            if (double.IsInfinity(x)) return x > 0 ? "inf" : "-inf";
            if (x == 0.0) return (1.0 / x) < 0 ? "-0" : "0";
            bool neg = x < 0;
            double ax = Math.Abs(x);
            long bits = BitConverter.DoubleToInt64Bits(ax);
            int be = (int)((bits >> 52) & 0x7FF);
            ulong m = (ulong)(bits & 0xFFFFFFFFFFFFFL);
            int p;
            if (be == 0) p = -1074; else { m |= 1UL << 52; p = be - 1075; }
            // e = rad najvyssej cifry: 10^5 <= x / 10^(e-5) < 10^6, presne; odhad z Log10 sa opravi o +-1
            int e = (int)Math.Floor(Math.Log10(ax));
            uint[] num, den;
            while (true)
            {
                int s = e - 5;                              // x / 10^s = num / den
                num = BigMulPow10(BigShl(BigFrom(m), Math.Max(p, 0)), Math.Max(-s, 0));
                den = BigMulPow10(BigShl(BigFrom(1UL), Math.Max(-p, 0)), Math.Max(s, 0));
                if (BigCmp(num, BigMulSmall(den, 100000u)) < 0) { e--; continue; }
                if (BigCmp(num, BigMulSmall(den, 1000000u)) >= 0) { e++; continue; }
                break;
            }
            // q = floor(num / den), 6 cifier; odhad z double sa overi a dorovna presne
            uint q;
            double qd = ax * Math.Pow(10.0, 5 - e);
            if (qd >= 100000.0 && qd < 1000000.0) q = (uint)qd;
            else
            {
                uint lo = 100000u, hi = 999999u;
                while (lo < hi)
                {
                    uint mid = (lo + hi + 1u) / 2u;
                    if (BigCmp(BigMulSmall(den, mid), num) <= 0) lo = mid; else hi = mid - 1u;
                }
                q = lo;
            }
            while (q > 100000u && BigCmp(BigMulSmall(den, q), num) > 0) q--;
            while (q < 999999u && BigCmp(BigMulSmall(den, q + 1u), num) <= 0) q++;
            // zvysok proti polovici: num - q*den proti den/2  <=>  2*num proti (2q+1)*den
            int c = BigCmp(BigShl(num, 1), BigMulSmall(den, 2u * q + 1u));
            if (c > 0 || (c == 0 && (q & 1u) == 1u)) q++;
            if (q == 1000000u) { q = 100000u; e++; }
            string dig = q.ToString(CultureInfo.InvariantCulture).TrimEnd('0');
            string text;
            if (e >= -4 && e < 6)
            {
                if (e >= 0)
                {
                    string ip = dig.Length > e + 1 ? dig.Substring(0, e + 1) : dig + new string('0', e + 1 - dig.Length);
                    string fp = dig.Length > e + 1 ? dig.Substring(e + 1) : "";
                    text = fp.Length > 0 ? ip + "." + fp : ip;
                }
                else text = "0." + new string('0', -e - 1) + dig;
            }
            else
            {
                string mant = dig.Length > 1 ? dig.Substring(0, 1) + "." + dig.Substring(1) : dig;
                int ae = Math.Abs(e);
                text = mant + "e" + (e < 0 ? "-" : "+") + (ae < 10 ? "0" : "") + ae.ToString(CultureInfo.InvariantCulture);
            }
            return neg ? "-" + text : text;
        }

        // Cele cisla bez znamienka bez obmedzenia velkosti pre FormatG: uint[] po 32 bitoch, najnizsie slovo prve,
        // bez nulovych slov navrchu. System.Numerics sa neodkazuje (NinjaTrader preklada zdrojaky bez neho).
        private static uint[] BigFrom(ulong v)
        {
            return BigTrim(new uint[] { (uint)v, (uint)(v >> 32) });
        }

        private static uint[] BigTrim(uint[] a)
        {
            int n = a.Length;
            while (n > 0 && a[n - 1] == 0) n--;
            if (n == a.Length) return a;
            uint[] r = new uint[n];
            Array.Copy(a, r, n);
            return r;
        }

        private static uint[] BigMulSmall(uint[] a, uint k)
        {
            uint[] r = new uint[a.Length + 1];
            ulong carry = 0;
            for (int i = 0; i < a.Length; i++)
            {
                ulong t = (ulong)a[i] * k + carry;
                r[i] = (uint)t;
                carry = t >> 32;
            }
            r[a.Length] = (uint)carry;
            return BigTrim(r);
        }

        private static uint[] BigShl(uint[] a, int n)
        {
            if (n == 0 || a.Length == 0) return a;
            int w = n >> 5, b = n & 31;
            uint[] r = new uint[a.Length + w + 1];
            for (int i = 0; i < a.Length; i++)
            {
                r[i + w] |= a[i] << b;
                if (b != 0) r[i + w + 1] |= a[i] >> (32 - b);
            }
            return BigTrim(r);
        }

        private static uint[] BigMulPow10(uint[] a, int n)
        {
            while (n >= 9) { a = BigMulSmall(a, 1000000000u); n -= 9; }
            uint k = 1u;
            for (int i = 0; i < n; i++) k *= 10u;
            return k == 1u ? a : BigMulSmall(a, k);
        }

        private static int BigCmp(uint[] a, uint[] b)
        {
            if (a.Length != b.Length) return a.Length < b.Length ? -1 : 1;
            for (int i = a.Length - 1; i >= 0; i--)
                if (a[i] != b[i]) return a[i] < b[i] ? -1 : 1;
            return 0;
        }
    }
}
