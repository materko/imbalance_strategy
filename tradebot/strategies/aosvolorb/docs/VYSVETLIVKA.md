# AOS 061 Volatility ORB Research 1.0

> V jednej vete: keď cena po otvorení 9:30 New York zavrie nad prahom open × e^(σ) (σ = denná odchýlka výnosov 20 dní), kúpi sa a o 16:00 predá; pod dolným prahom short.

Výskumný prototyp z katalógu AOS 057–062 (12. 12. 2026, druh Volatility), spoločný rámec v `aosfirsthalf/research.py`.
Zdroj: Lundström (2017), Day trading returns across volatility states; Holmberg, Lönnbark, Lundström, ORB.

## Ako obchoduje

- **Vstup:** prah = open sviečky 9:30 NY × exp(±k·σ), σ = odchýlka denných log výnosov 20 dní (do včera); prvé zavretie za prahom 9:30–16:00 → vstup, jeden obchod za deň, výstup 16:00. Bez stopu (Pine).
- **Stop:** predvolene žiadny (Pine); port dá technický stop 50 R, veľkosť pri teste z R = 1,5 × ATR(14).
- **Výstup:** časom (pozri vstup); cieľ, BE a trailing predvolene vypnuté.
- Čas = čas zatvorenia sviečky v New Yorku.
