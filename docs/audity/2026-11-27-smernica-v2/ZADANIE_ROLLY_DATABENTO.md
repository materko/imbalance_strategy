# Zadanie pre agenta: skoky rollov MYM, MGC, 6E a MNQ zo surového exportu Databento

- Dátum: 13. 12. 2026.
- Úloha uzatvára medzeru z [POKRACOVANIE.md](POKRACOVANIE.md) §8, prvý bod.
- Agent beží na stroji, kde ležia surové exporty Databento.
- Rola v `.ibs-role` je `developer`.

## Prompt pre agenta (skopíruj celý)

```text
Pracuješ v klone repozitára TradeBot (imbalance_strategy) ako developer. Najprv urob
`git pull` na `main` a prečítaj CLAUDE.md, docs/DATA.md §B3 a tento súbor.

CIEĽ
V súboroch rollov chýba skok `jump` (close nového kontraktu / close starého v poslednej
spoločnej minúte pred rollom) a pole `from` (starý kontrakt):
- data/archive/tester/databento/futures/MYM_USD-1m.rolls.json  — 0 z 30 rollov má jump
- data/archive/tester/databento/futures/MGC_USD-1m.rolls.json  — 0 z 83
- data/archive/tester/databento/futures/6E_USD-1m.rolls.json   — 0 z 66
- data/archive/tester/databento/futures/MNQ_USD-1m.rolls.json  — chýba len posledný roll 2026-09-15 (MNQZ6)
ES je hotové (66 z 66), nemeň ho.

VSTUP
Surový export Databento: dataset GLBX.MDP3, schéma ohlcv-1m, rodičovský symbol
MYM.FUT / MGC.FUT / 6E.FUT / MNQ.FUT, každý kontrakt zvlášť. Typicky zip
`GLBX-<dátum>-<id>.zip` so súbormi `*.ohlcv-1m.csv(.zst)` alebo `*.ohlcv-1m.dbn.zst`,
`metadata.json`, `symbology.json`, `condition.json`. Cestu ti povie používateľ; ak nie,
spýtaj sa ho. Nehľadaj v súkromných priečinkoch používateľa.
Export musí pokryť dni všetkých rollov v rolls.json daného symbolu (pozri `date`).
Zip rozbaľ do nového prázdneho adresára mimo repozitára.
DBN export najprv preveď na CSV podľa docs/DATA.md §B3: knižnica `databento` cez
`pip install --target <dočasný adresár> databento` (nie do .venv; pred inštaláciou sa
spýtaj používateľa), `DBNStore.from_file(...).to_df(price_type="float", map_symbols=True)`,
`to_csv` so stĺpcami ts_event,rtype,publisher_id,instrument_id,open,high,low,close,volume,symbol
(ts_event ISO UTC), condition.json vedľa CSV.

POSTUP (pre každý symbol zvlášť; Windows: .\bento-import.ps1, inak ./bento-import.sh)
1. .\bento-import.ps1 <export.csv> --symbol MYM --rolls-only
2. .\bento-import.ps1 <export.csv> --symbol MGC --rolls-only
3. .\bento-import.ps1 <export.csv> --symbol 6E  --rolls-only
4. .\bento-import.ps1 <export.csv> --symbol MNQ --rolls-only
`--rolls-only` mení len rolls.json, archív feather nemení. Výpis povie
„skok doplneny pri N z M rollov". Očakávané: N = M pre každý symbol (pri MNQ aj roll
2026-09-15). Ak N < M, zapíš, ktoré dátumy chýbajú a prečo (export nepokrýva deň,
chýba spoločná minúta), a nepokračuj odhadom.
NESPÚŠŤAJ riadny import bez --rolls-only: prepísal by archív sviečok.

KONTROLA
- `git diff --stat` smie ukázať len štyri súbory *.rolls.json vyššie.
- Pri každom rolle over `from` = kontrakt predošlého riadku a 0,9 < jump < 1,1
  (MGC a 6E majú jump blízko 1, MYM a MNQ ±1–2 %). Odľahlú hodnotu nahlás.
- $env:PYTHONIOENCODING="utf-8"; .venv\Scripts\python.exe -m tester.rolls_check
  (bez PYTHONIOENCODING padne na Windows na kódovaní výpisu).
- .venv\Scripts\python.exe -m pytest -q tester/tests -k "roll or research or bento"
- .venv\Scripts\ruff.exe check . -q

ZÁPIS
- V docs/audity/2026-11-27-smernica-v2/POKRACOVANIE.md §8 označ prvý bod ✅ s dátumom
  a počtom doplnených skokov za každý symbol.
- V docs/DATA.md §B3 nič nemeň, ak sa postup nezmenil.
- Commit (slovenská veta v imperatíve, čo a prečo), napríklad:
  „Doplň skoky rollov MYM, MGC, 6E a posledného rollu MNQ zo surového exportu Databento, aby
  SMERNICA V2 U5 mala skok pri každom rolle"
- Pred pushom sa spýtaj používateľa. Push na main cez rebase (automat smernice pushuje
  priebežne):
  for i in 1 2 3 4 5; do git fetch -q origin main && git rebase -q origin/main && git push -q origin HEAD:main && echo PUSHED && break; done

ZÁKAZY
- Nesťahuj dáta z Databento ani z inej služby.
- Necommituj surový export, CSV ani dočasné adresáre.
- Nemeň feather archív, ES_USD-1m.rolls.json ani kód importéra. Ak importér nestačí,
  zmenu len navrhni.
- Nespúšťaj backtesty, hyperopt ani výskumné úlohy.

VÝSTUP
Krátka správa: počet doplnených skokov za symbol, dátumy bez skoku a dôvod, výsledok
rolls_check, pytest a ruff, hash commitu (a či je pushnutý).
```

## Po návrate na tento stroj

- `git pull` prinesie nové `rolls.json`.
- Výskumné úlohy vylučujú udalosti cez roll (`roll_cross`) podľa dátumu rollu, takže doplnený skok ich výsledky nemení.
