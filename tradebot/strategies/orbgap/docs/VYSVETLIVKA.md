# ORB GAP & GO 1.0 — ako funguje

> V jednej vete: prvých 30 minút New Yorku vytvorí rozpätie a prvá 15-minútová sviečka, ktorá zavrie jasne za ním, otvorí obchod — ale len keď ide v smere ranného gapu a v smere, ktorým rozpätie zavrelo.

Stratégia vznikla 3. 11. 2026 zo zadania „najlepšia ORB na Nasdaq so zameraním na úspešnosť, RR a profit factor“.
Pravidlá vyšli z výskumu na MNQ 2019–2026 (`docs/VYSKUM.md`).

## Opening range (OR)
- **OR** je high a low sviečok **9:30–10:00 NY** (15:30–16:00 u nás) — na 15m grafe dve sviečky.

## Kedy vstúpi
- Ráta sa len **prvý prieraz dňa**: prvá sviečka, ktorá **zavrie nad high OR** (long) alebo **pod low OR** (short)
  o viac než 10 % šírky OR. Keď tento prvý prieraz neprejde filtrami, v ten deň sa neobchoduje.
- **Filter gapu:** long len keď trh ráno otvoril **vyššie** než včera zavrel (gap hore), short len pri gape dole;
  gap musí byť aspoň 0,1 × priemerný denný rozsah (posledných 14 seáns).
- **Filter tela OR:** long len keď OR zavrel nad svojím otvorením, short len keď pod ním.
- Vstup trhom na zavretí sviečky prierazu, najneskôr na sviečke 13:15 NY.

## Stop a cieľ
- **Stop** v **strede OR**.
- **Cieľ** 0,33 × vzdialenosť stopu (RR 0,33): malý cieľ, ktorý cena po silnom prieraze v smere gapu zvyčajne dosiahne.
- O **15:45 NY** sa všetko zavrie — pozícia nejde cez noc.
- Počet kontraktov sa ráta z rizika (`riskDollar`), takže strata na stope je zhruba rovnaká pri každom obchode.

## Čo od nej čakať
- Vysoká úspešnosť (vo výskume okolo 80–85 %), ale jedna strata zmaže asi tri výhry — stratégia stojí na tom,
  že úspešnosť ostane vysoká.
- Asi 55–60 obchodov za rok: veľa dní sa neobchoduje, lebo chýba gap alebo prieraz ide proti nemu.

## Slovníček
- **Gap** — rozdiel medzi otvorením o 9:30 a zavretím predošlého dňa o 16:00.
- **Prieraz zavretím** — rozhoduje cena zavretia sviečky, nie knôt.
- **RR** — pomer cieľa k stopu.
