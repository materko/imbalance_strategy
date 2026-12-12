# AOS 003 EMA Trend Pro 1.1

> V jednej vete: keď sa cena v stúpajúcom trende vráti k EMA 50 a zavrie nad ňou rastovou sviečkou, kúpi sa so stopom 1,5 ATR a cieľom 2 R (short zrkadlovo).

Trendová stratégia z katalógu AOS (11. 12. 2026). Obchoduje návrat ceny k EMA v smere trendu.

## Ako obchoduje

- **B – Pullback (predvolený):** EMA 50 stúpa oproti stavu pred 3 sviečkami, predošlá sviečka zavrela nad EMA,
  sviečka sa EMA dotkne a zavrie nad ňou ako rastová → long. Short zrkadlovo.
- **A – Cross**, **C – Retest** (dotyk EMA do 10 sviečok po crosse), **D – Cross EMA 50 a 200** sú voliteľné.
- **Stop:** 1,5 × ATR(14) (alebo pevne v bodoch, alebo k poslednému swingu). **Cieľ:** 2 R.
- **Čas:** vstupy 8:00–23:45 slovenského času.

Posun stopu na vstup, uzamykanie zisku a trailing má predloha predvolene vypnuté; port ich nemá.
