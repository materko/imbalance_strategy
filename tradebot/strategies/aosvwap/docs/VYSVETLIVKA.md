# AOS 004 VWAP Trend Pro 1.0

> V jednej vete: keď sa cena pri stúpajúcom dennom VWAP vráti k nemu a zavrie nad ním rastovou sviečkou, kúpi sa so stopom 1,5 ATR a cieľom 2 R (short zrkadlovo).

Trendová stratégia z katalógu AOS (11. 12. 2026), rovnaké modely ako AOS 003, len namiesto EMA je denný VWAP.

## Ako obchoduje

- **B – Pullback (predvolený):** denný VWAP stúpa oproti stavu pred 3 sviečkami (a od začiatku dňa ubehli aspoň 3),
  predošlá sviečka zavrela nad VWAP, sviečka sa ho dotkne a zavrie nad ním ako rastová → long. Short zrkadlovo.
- **A – Cross**, **C – Retest**, **D – Cross denného a týždenného VWAP** sú voliteľné.
- **Stop:** 1,5 × ATR(14). **Cieľ:** 2 R. **Čas:** vstupy 8:00–23:45 slovenského času.
- Deň VWAP začína 18:00 New York (obchodný deň CME futures, ako TradingView).
