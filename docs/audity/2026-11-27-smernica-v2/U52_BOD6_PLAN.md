# U5.2 bod 6: predvolene `--roll-adjust on`, skip-roll pri back-adjuste preč (plán a stav, 16. 12. 2026)

- Rozhodnutie používateľa 16. 12. 2026: predvolený režim je `--roll-adjust on`. Pri back-adjuste `--skip-roll auto`
  nedá okná, okrem configu s HTF ≥ 1 deň (`rolls.resolve`, tak už funguje).
- Podklad: [2026-12-15-roll-adjust-proti-skip-roll.md](../../merania/2026-12-15-roll-adjust-proti-skip-roll.md).

## Čo dnes `on` odmietne alebo ignoruje

| cesta | dnes | súbor |
|---|---|---|
| `cli run` | predvolene `off` | `tester/webapp/cli/parser.py:77` |
| webapp beh | predvolene `off` (`None`) | `tester/webapp/api/models.py:24`, `api/settings.py:105` |
| hyperopt (CLI, webapp, automat krok 4) | odmietne `on` | `tester/webapp/hyperopt_job.py:398`, `api/hyperopt.py:67`, `tester/native_hyperopt.py` bez parametra |
| `/api/native/backtests` | odmietne `on` | `tester/webapp/api/native.py:82` |
| odolnosť (krok 6, hub) | odmietne `on`; `tester.robust` volá emulátor bez parametra | `tester/hub/robustjob.py:104`, `tester/robust.py` |
| walk-forward | bez parametra | `tester/walkforward.py` |
| plató (krok 5) | cez hyperopt runner | `tester/native_hyperopt.py` |
| trezor B, rok A, publikovaný test | odmietne `on` | `tester/webapp/cli/run.py:262`, `tester/vault.py:308`, `tester/register.py:2281`, `:2357` |
| k_eff (smernica) | `cli run` s predvolenými | `tester/smernica/keff.py` |
| simulácia živých behov | `skip_roll` off, bez back-adjustu | `tester/livesim.py:224` |
| NinjaTrader, MT5 naživo | `roll_jump` neposielajú | `tradebot/adapters/ninjatrader`, `tradebot/adapters/mt5` |

## Kroky

1. Predvolený `on` v `cli run` a webapp. Nový beh zapíše `roll_adjust` len pri efektívnom `on` (stratégia
   s `roll_adjusted` na nástroji s rollmi, emulátor); beh bez kľúča je beh v `off`. CLI preto posiela bežiacej
   webapp `off` výslovne (`/api/runs`, `/api/hyperopts`).
2. Parameter `roll_adjust` v `native_hyperopt` (Python aj C# runner), `hyperopt_job`, `/api/hyperopts`,
   `/api/native/backtests`, `tester.robust`, `robustjob`, `walkforward`. `require_off` zmizne.
3. Trezor B, rok A a publikovaný test pustia `on`. Register zapíše režim pokusu.
4. Register: pravidlo pre hypotézy s pokusmi v `off` (rozhodnutie 1 nižšie).
5. Živé behy: rozhodnutie 2 nižšie.
6. SMERNICA V2 (U5), U52_NAVRH, DATA, HUB, README, POKRACOVANIE.
7. Testy: predvolený `on`, každá cesta s `on` a s `off`, starý beh bez kľúča = `off`. Golden testy ostávajú na BTC
   (bez rollov) a s fill v1.
8. Kontrola A → B → C. Commit; push až po súhlase.

## Rozhodnutia používateľa (16. 12. 2026)

1. **Hypotézy, ktoré už majú pokusy v `off`:** hypotéza drží svoj režim (rozhodnutie používateľa). Spresnenie
   z kontroly A (výsledky registra a podmienka rollov) je návrh na potvrdenie používateľom:
   - Režim hypotézy = `roll_adjust` jej prvého pokusu alebo výsledku (`robust`, `wf_result`, `year_a`, `other_market`,
     `published_result`) stratégie s `roll_adjusted` na nástroji s rollmi (bez kľúča = `off`); bez takého dostane beh
     predvolený `on` (`tester.register.roll_regime`, `roll_adjust_for`). Kľúč legacy rodiny `a,b` sa delí čiarkou.
   - Beh, ktorý režim nemení (stratégia bez príznaku, BTC, CFD), režim hypotézy nekontroluje.
   - Vstupné body (`cli run`, `cli hyperopt`, `tester.robust`, `tester.walkforward`, `tester.legacy_gate`) režim dosadia;
     iný výslovný režim odmietnu.
   - `register.append` pokus v inom režime odmietne; trezor, rok A a publikovaný test overia režim behu.
2. **Živé behy:** používateľ zvolil zapojiť aj živé adaptéry. Overenie kódu ukázalo, že zapojenie netreba:
   - NT inštancia beží na jednom kontrakte nasadenia (`MergePolicy.DoNotMerge`, `TradeBotLiveInstance.cs`);
   - rolovanie je nové nasadenie: nový engine prehrá predhistóriu z barov nového kontraktu, v rade engine skok nie je;
   - `RollJump = 1.0` je preto správne a skok navyše by stav prenásobil dvakrát;
   - MT5 obchoduje CFD bez rollov;
   - `livesim` ostáva bez back-adjustu (`skip_roll` off, živé dáta hubu).
