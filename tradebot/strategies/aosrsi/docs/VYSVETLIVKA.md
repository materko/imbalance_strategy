# AOS 002 RSI Momentum Pro 1.1

> V jednej vete: keď RSI prekríži 50, vstúpi sa jeho smerom so stopom 1,5 ATR a pozícia sa zavrie, keď RSI po dosiahnutí 70 (30) klesne o 5 od maxima.

Momentum stratégia z katalógu AOS (11. 12. 2026).

## Ako obchoduje

- **Vstup:** RSI(14) prekríži 50 nahor (a je pod 70) → long; nadol (a nad 30) → short.
- **Stop:** 1,5 × ATR(14).
- **Výstup — RSI trailing:** keď RSI dosiahne 70 (short 30), sleduje sa jeho maximum a pozícia sa zavrie, keď RSI
  klesne o 5 pod maximum.
- **Ochrana zisku:** pri zisku 1 R (zo zavretí) ide stop na vstup; od 2 R sa uzamyká zisk po 1 R.
- Výnimka z predvolieb testov „bez trailingu“: trailing a ochrana zisku sú predvolené v Pine.
