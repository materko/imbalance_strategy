# Hypotéza `legacy-tks` (legacy, krok 10)

*Generované `python -m tester.legacy_gate headers`. Krok 10 SMERNICE V2 **bez hľadania**: legacy profil sa púšťa tak,
ako je, register pripustí len konfigurácie z „## Krok 10“. Commitni pred prvým behom; zmena po ňom = nová
hypotéza.*

## Dôvod edge
Legacy stratégia z webapp (stav k 27. 11. 2026). Dôvod edge nebol zapísaný pred ladením, preto len krok 10 (najviac 🟡).

## Zdroj
Profily z webapp pred „čistým základom“ (SMERNICA V2 krok 10 – 10 legacy rodín (crt, flashorb, ibsentry, ivb, m2, nqprec, nyva, sweepengulf, tks, vwaporb), všetky profily vo webapp k 26. 11. 2026 (39bdf1379:tester/webapp_vyber.json, hore aj dole; pôvod 4929f9510^:tester/profiles); profil pri Python aj …net kľúči len raz s kľúčom …net, IBS EZ MYM s ibsentrymymnet ako T1; MTK ORB (mtkorbnet ×3) patrí pod legacy-orb15 a je vylúčené (1m graf, ⏳ C), v zozname len na výpis; RR pod 0,5 aj z tp/sl × ATR sa nespúšťa; rozhodnutie používateľa 5. 12. 2026 (legacy sa neladia, len krok 10); verdikt ❌ zo §7 ostáva, krok 10 len informácia (--include-closed)); parametre sa nemenia.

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
- `tksnet` MNQ/USD 3m, profil `SMERNICE_CS_TKS_1` (sha256 `1b30ae534a9fca2f`): config_id: `ea3f4f1b04b5bb6b`
- `tksnet` MNQ/USD 3m, profil `SMERNICE_CS_TKS_2` (sha256 `1e59ef0de025119e`): config_id: `cfaf82e2351c334d`
- `tksnet` MNQ/USD 5m, profil `SMERNICE_CS_TKS_3` (sha256 `fb613af3cc79e3ea`): config_id: `6342b0e3baaabdce`
- `tksneteod` MNQ/USD 3m, profil `SMERNICE_CS_EOD_TKS_1` (sha256 `ffc15c459b3f20e7`): config_id: `caa668549de8799a`
- `tksneteod` MNQ/USD 3m, profil `SMERNICE_CS_EOD_TKS_2` (sha256 `df58a53bfbd943bd`): config_id: `99f300c914204b9d`
- `tksneteod` MNQ/USD 5m, profil `SMERNICE_CS_EOD_TKS_3` (sha256 `2899b3b3a50fe1dc`): config_id: `eb346cba4571086d`
- `tks` MNQ/USD 3m, profil `PRESIEL_SMERNICAMI_TKS_1_0_NQ_Kompas_1` (sha256 `b67501c0e15a5e34`): config_id: `43f8f04a25a21379`
- `tks` MNQ/USD 3m, profil `PRESIEL_SMERNICAMI_TKS_1_0_NQ_Kompas_2` (sha256 `f522ee74e8bc55b3`): config_id: `cba63028c0c147cd`
- `tks` MNQ/USD 5m, profil `PRESIEL_SMERNICAMI_TKS_1_0_NQ_Kompas_3` (sha256 `add4cad6d848cacf`): config_id: `da109aeec63dfb59`
