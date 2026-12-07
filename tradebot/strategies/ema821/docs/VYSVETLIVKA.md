# EMA 8 / 21 CROSS 1.0 — ako funguje

> V jednej vete: keď 15-minútová sviečka zavrie cez EMA 8, vstúpi sa jej smerom so stopom na EMA 21 a cieľom 2 R.

Zadanie používateľa 25. 11. 2026, po meraní, ktoré kĺzavé priemery na NASDAQu 15m najlepšie „reagujú“ (EMA 8 vyšla najlepšie, no len ~3 p. b. nad náhodou).

## Kedy vstúpi
- **Long:** predošlá sviečka zavrela na EMA 8 alebo pod ňou a táto zavrie **nad** ňou → kúpa trhom na zavretí.
- **Short:** predošlá zavrela na EMA 8 alebo nad ňou a táto zavrie **pod** ňou → predaj trhom.
- Kým beží obchod, nové signály sa ignorujú.

## Stop a cieľ
- **Stop:** hodnota **EMA 21** v momente vstupu (voliteľne o kúsok ATR ďalej). Potom sa už nehýbe.
- Keď EMA 21 leží na zlej strane (pri longu nad cenou — typicky v klesajúcom trende), obchod sa **vynechá**.
- **Cieľ:** pevne **2 R** (dvojnásobok vzdialenosti stopu).

## Na čo pozor
- EMA 21 môže byť tesne pri cene → veľmi malý stop a veľká pozícia. Na to je `Min. stop (ATR)`.
- Default obchoduje celý deň vrátane noci futures; okno 9:30–16:00 NY sa dá zapnúť.

## Slovníček
- **EMA** — exponenciálny kĺzavý priemer, novšie sviečky majú väčšiu váhu.
- **R** — vzdialenosť od vstupu po stop; 2 R = cieľ dvakrát tak ďaleko.
