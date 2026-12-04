# Hypotéza `legacy-spravy` (legacy, krok 10)

*Generované `python -m tester.legacy_gate headers`. Krok 10 SMERNICE V2 **bez hľadania**: legacy profil sa púšťa tak,
ako je, register pripustí len konfigurácie z „## Krok 10“. Commitni pred prvým behom; zmena po ňom = nová
hypotéza.*

## Dôvod edge
Legacy stratégia z webapp (stav k 27. 11. 2026). Dôvod edge nebol zapísaný pred ladením, preto len krok 10 (najviac 🟡).

## Zdroj
Profily z webapp pred „čistým základom“ (4929f9510^:tester/webapp_vyber.json (top 1 na stratégiu, stav webapp pred „čistým základom“ 27. 11. 2026)); parametre sa nemenia.

## Štúdie a výskumy
Žiadne nové. Legacy ladenie videlo referenčné okná 10/2021–9/2026; N rodiny je v pokuse `source: legacy`.

## Mriežka
Žiadna — krok 10 bez hľadania (žiadna mriežka, hyperopt, plató ani WF ladenie). Jedna konfigurácia na profil.

## Trhy
MGC

## Obdobie L
MGC: 20230101-20250904 (bez trezoru, roka A a C; krok 1 na posledných 8 týždňoch L)

## Hranice brán
Krok 10.1: krok 1 (utnutie dát a C# parita), krok 3 (fill v2, PF ≥ 1,15 na L, ≥ 75 obchodov v každom roku L), krok 9
(2× náklad, o sviečku neskôr, tercily ATR) a T2; DSR, PBO a haircut len informácia. Najviac 🟡.

## Typ vstupu a filter IBS + pin bar
Z profilu (legacy, neladí sa).

## Výnimka
Menej ako 75 obchodov za rok L (SPRÁVY, rozhodnutie používateľa 4. 12. 2026, ako pri spravyeur 21. 11.).

## Bonus za ekonomický dôvod
Žiadny.

## Krok 10
- `spravynet` MGC/USD 5m, profil `profil_1` (sha256 `b17bc835d2b7731b`): config_id: `24ad114ef3d02226`
