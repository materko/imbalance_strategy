# Hypotéza `legacy-ibs` (legacy, krok 10)

*Generované `python -m tester.legacy_gate headers`. Krok 10 SMERNICE V2 **bez hľadania**: legacy profil sa púšťa tak,
ako je, register pripustí len konfigurácie z „## Krok 10“. Commitni pred prvým behom; zmena po ňom = nová
hypotéza.*

## Dôvod edge
Legacy stratégia z webapp (stav k 27. 11. 2026). Dôvod edge nebol zapísaný pred ladením, preto len krok 10 (najviac 🟡).

## Zdroj
Profily z webapp pred „čistým základom“ (SMERNICA V2 krok 10 – rozšírenie o ibsnet (kópia multicharts_mnq_3m s _instrument mnq_databento, MNQ Databento) a ibsfvg (5× LEN_*, MNQ), súhlas používateľa 5. 12. 2026; profily ibsfvg boli ladené na roku A 20250904-20260904 (rok A je pre ne in-sample, nie negatívna kontrola)); parametre sa nemenia.

## Štúdie a výskumy
Žiadne nové. Legacy ladenie videlo referenčné okná 10/2021–9/2026; N rodiny je v pokuse `source: legacy`.

## Mriežka
Žiadna — krok 10 bez hľadania (žiadna mriežka, hyperopt, plató ani WF ladenie). Jedna konfigurácia na profil.

## Trhy
MNQ

## Obdobie L
MNQ: 20190505-20221001 (bez trezoru, roka A a C; krok 1 na posledných 8 týždňoch L)

## Hranice brán
Krok 10.1: krok 1 (utnutie dát a C# parita), krok 3 (fill v2, PF ≥ 1,15 na L, ≥ 75 obchodov v každom roku L), krok 9
(2× náklad, o sviečku neskôr, tercily ATR) a T2; DSR, PBO a haircut len informácia. Najviac 🟡.

## Typ vstupu a filter IBS + pin bar
Z profilu (legacy, neladí sa).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny.

## Krok 10
- `ibsnet` MNQ/USD 3m, profil `ibs_mnq_databento_3m` (sha256 `b516e36bc018376f`): config_id: `067be231e1c21eba`
