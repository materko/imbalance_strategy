# NY RANGE 1.0 — ako funguje

> V jednej vete: po otvorení New Yorku stratégia nakreslí kanál cez posledné dva vrcholy a dve dná a obchoduje prvé zavretie sviečky za kanálom, keď ho podporí objem.

Stratégia vznikla 16. 11. 2026 z Pine skriptu „NY Channel Breakout“ (NY-CH). Je určená na 1-minútový graf MNQ.

## Kanál
- Obchoduje sa len v okne **9:30–12:00 New York** (15:30–18:00 u nás).
- **Vrchol (swing high)** je sviečka, ktorej high je vyššie ako 3 sviečky vľavo aj vpravo; **dno** zrkadlovo.
  Vrchol sa potvrdí až 3 sviečky po ňom.
- **Horná čiara** ide cez posledné dva vrcholy, **dolná** cez posledné dve dná (oba od 9:30), predĺžené
  na aktuálnu sviečku. Kanál platí, keď je horná čiara nad dolnou a posledný bod nie je starší než 60 sviečok.

## Kedy vstúpi
- **Long:** prvá sviečka, ktorá **zavrie nad hornou čiarou** (predošlá bola ešte vnútri).
- **Short:** prvá sviečka, ktorá **zavrie pod dolnou čiarou**.
- **Objem** sviečky prierazu musí byť väčší než objem predošlej sviečky (dá sa zmeniť: väčší než každá z X
  predošlých, než ich priemer × násobok, než každá sviečka od 9:30, alebo bez podmienky).
- **Smer** sa dá obmedziť: len proti sklonu kanála (z klesajúceho kanála len long, zo stúpajúceho len short)
  alebo len v smere sklonu.
- Vstup trhom na zavretí sviečky, najviac **3 obchody za deň**, len keď nie je otvorená pozícia.
  Po vstupe sa kanál zmaže a hľadá sa nový.

## Stop a cieľ
- **Stop** pod low sviečky prierazu (long) / nad jej high (short); dá sa vziať extrém viacerých sviečok
  a pridať rezervu v bodoch.
- **Cieľ** 2 × vzdialenosť stopu (R:R 2).
- **Posúvanie stopu cez MA** (voliteľné): stop ide za kĺzavý priemer (EMA 20), len smerom k zisku — hneď
  po vstupe alebo až keď zisk dosiahne 1 R.
- O **12:00 NY** sa otvorená pozícia zavrie.
- Počet kontraktov sa ráta z rizika (`riskDollar`), aby strata na stope bola zhruba rovnaká. Pine obchoduje
  pevne 1 kontrakt — to zodpovedá voľbe „Pevný počet kontraktov“.

## Čo od nej čakať
- Na 1m grafe je stop za jednou sviečkou tesný: veľa malých strát a menej, ale väčších výhier (R:R 2).
- Nová stratégia bez výskumu — čísla ukáže až backtest a smernica.

## Slovníček
- **Pivot / swing** — lokálny vrchol alebo dno potvrdené sviečkami na oboch stranách.
- **Prieraz zavretím** — rozhoduje cena zavretia sviečky, nie knôt.
- **R** — vzdialenosť od vstupu po stop; R:R 2 = cieľ dvakrát ďalej než stop.
