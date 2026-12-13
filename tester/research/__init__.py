"""Výskum udalostí (Quant Research Engine, Etapa 1) — predstupeň SMERNICE V2.

- Balík meria, čo trh robí po udalosti, a porovná to s kontrolnou vzorkou.
- Balík nič neschvaľuje a stratégiu neoznačí za schválenú.
- Dáta číta len z obdobia L trhu cez `guard` (trezor B, rok A a C nikdy).
- Každý experiment sa zapíše do registra ako udalosť `research` pred výpočtom aj po ňom.
- Hypotéza je konfigurácia JSON v `tester/research/hypotheses/`, jadro ju nepozná menom.
- Vlastná premenná alebo udalosť ide do `tester/research/plugins/<meno>.py`.
- Príručka je v `docs/VYSKUM.md`.

Moduly:

- `guard` — Data Guard a načítanie 1m sviečok len z L.
- `registry` — udalosti `research` v registri (štart, koniec, zamietnutie).
- `quality` — Data Quality Engine.
- `features` — Feature Engine (premenné s časom dostupnosti).
- `hypothesis` — jazyk pravidiel a kontrola konfigurácie.
- `scanner` — Event Scanner (opakovanie, smer, vstupná cena).
- `outcome` — Outcome Engine a MAE/MFE.
- `baseline` — kontrolné vzorky.
- `stats` — štatistika (HAC, blokový bootstrap, BHY, efektívne N).
- `decision` — stav výskumu z pracovných kritérií.
- `report` — JSON, CSV, Parquet a HTML.
- `engine` — poradie krokov experimentu.

    PY -m tester.research check tester/research/hypotheses/rs-example-sma-cross.json
    PY -m tester.research run tester/research/hypotheses/rs-example-sma-cross.json
    PY -m tester.research quality ES
    PY -m tester.research features
"""
