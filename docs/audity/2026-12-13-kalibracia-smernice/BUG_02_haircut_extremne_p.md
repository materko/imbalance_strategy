# BUG 02: haircut padne pri extrémne silnej výhode (13. 12. 2026)

**Stav:** opravený. Kontrola A → B → C prebehla 13. 12. 2026 s verdiktom C „PREŠLO“. Zápisy sú v `.nightsearch/kritika/2026-12-13_{A,B,C}_bug01_bug02.md`.

## Prejav
Pilot kalibrácie mal 177 behov (5,7 %), ktoré skončili chybou `StatisticsError: p must be in the range 0.0 < p < 1.0`. Všetky boli zo scenárov so silnou výhodou: PF 1,75–2,00 alebo PF 1,50 pri 2 000 obchodoch.

## Príčina
Chyba je v `tester/overfit.py`, vo funkcii `haircut_hl`:

1. Výpočet `p = 2 · (1 − cdf(t))` dá pri t > ~8,3 presne 0.
2. Potom `p_bhy` = 0 a `inv_cdf(1 − 0/2)` = `inv_cdf(1)` spadne.

Funkciu volá `robust.evaluate`, takže v automate by krok 9 spadol práve pri najsilnejších kandidátoch. Rovnako nestabilný bol výpočet p ostatných skúšok v `register_pvalues`.

## Oprava
P-hodnota, BHY aj spätný prevod na Sharpe sa počítajú v logaritmickom priestore. Nič sa neorezáva.

- `log_norm_sf(t)`:
  - do t = 30 sa počíta cez `erfc`;
  - nad t = 30 cez asymptotický rad;
  - zhoda so scipy je ≤ 1e-12 pre t od 0 po 1 000.
- `norm_isf_log(log q)`: inverzia cez `NormalDist.inv_cdf` a Newtonovu metódu v log-priestore. Funguje aj pri q < 1e-300.
- `_bhy_log_first`: dáva to isté ako `bhy_adjust([p] + ostatné)[0]`, vrátane remíz a núl (overené na 30 000 prípadoch).
- `register_pvalues` počíta p cez `log_norm_sf`.

## Kritérium smernice
Kritérium sa nemení. Haircut je informácia (`rules.INFO`, `LEGACY_INFO`) a do stavu ✅ 🟡 ⏳ ⚠ ❌ nevstupuje. Verdikt kroku 9 (fee2, delay, atr) sa počíta pred haircutom.

Pri t > ~6 sa haircut mierne líši od starých behov, napríklad pri t = 8 je ratio 0,8836 namiesto 0,8847. Nepresný bol starý vzorec, `1 − cdf` stráca presnosť. Mimo informácie to môže posunúť len poradie profilov vo webapp podľa `pf_live`, a to najviac o 1,2e-3 · (PF − 1).

## Testy
Testy sú v `tester/tests/test_overfit.py`:
- zhoda so scipy;
- spojitosť a monotónnosť pre t od 0,03 do ~110;
- extrémne t;
- BHY s ostatnými skúškami;
- zhoda so starým vzorcom pri t ≤ 5;
- `register_pvalues`.

Na kóde pred opravou zlyhá 7 nových testov.
