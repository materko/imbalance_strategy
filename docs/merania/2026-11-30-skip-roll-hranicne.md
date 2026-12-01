# Rolovanie a hraničné stratégie: skip-roll on proti off (30. 11. 2026)

*Podklad pre rozhodnutie 2.2 v [POKRACOVANIE.md](../audity/2026-11-27-smernica-v2/POKRACOVANIE.md) a SMERNICU V2 §1
(„Hraničné prípady bez príznaku“). Otázka: kazí umelý skok pri rolovaní kontraktu signály stratégií `liquidity`,
`sdzone` a `mtkzone`, ktoré nemajú príznak `prior_session`?*

## Postup

- Profily `ZAKLAD_<trh>` (predvolené hodnoty kódu, bez ladenia), obdobie **L** každého trhu (`tester.register periods`),
  fill v2, `--timeframe-detail 1m`, emulátor MultiCharts. `mtkzone` ako `mtkzonenet` (C#, tie isté obchody).
- Trhy s rolovaním: MNQ, MYM, MGC, 6E a ES. BTC je perpetual a nemá rolovanie.
- Každá dvojica: `--skip-roll off` (obchoduje aj v okne) a `--skip-roll on` (bez vstupov v deň rolovania + 1 seansa).
- Obchody behu `off` sú rozdelené na tie, ktoré vstúpili v okne rolovania (`tradebot.core.rolls.blocked_ranges`),
  a ostatné. t je Welchov t-test priemerného PnL obchodu v okne proti mimo okna.
- Behy a rozbor: [skiproll_behy.txt](../audity/2026-11-27-smernica-v2/skiproll_behy.txt) a
  [skiproll_analyza.py](../audity/2026-11-27-smernica-v2/skiproll_analyza.py). Nie je to pokus hypotézy, nič sa
  neladilo a trezor ani rok A sa nedotkli.

## Výsledok

| stratégia | trh | rolov | obchody off | v okne | PF off | PF on | PF v okne | Ø PnL v okne | Ø PnL mimo | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| liquidity | MNQ | 14 | 1246 | 41 (3,3 %) | 0,860 | 0,866 | 0,700 | −19,5 | −7,3 | −0,68 |
| liquidity | MYM | 14 | 1285 | 48 (3,7 %) | 0,618 | 0,613 | 0,771 | −14,6 | −27,2 | +0,74 |
| liquidity | MGC | 14 | 902 | 30 (3,3 %) | 0,773 | 0,765 | 1,038 | 2,0 | −14,2 | +0,79 |
| liquidity | 6E | 23 | 1323 | 27 (2,0 %) | 0,464 | 0,458 | 0,861 | −7,3 | −38,6 | +1,55 |
| liquidity | ES | 42 | 899 | 30 (3,3 %) | 0,284 | 0,288 | 0,169 | −86,2 | −65,1 | −1,20 |
| sdzone | MNQ | 14 | 1762 | 46 (2,6 %) | 0,748 | 0,746 | 0,822 | −10,9 | −16,2 | +0,26 |
| sdzone | MYM | 14 | 1864 | 53 (2,8 %) | 0,751 | 0,752 | 0,731 | −20,4 | −18,2 | −0,10 |
| sdzone | MGC | 14 | 1459 | 65 (4,5 %) | 0,721 | 0,712 | 0,937 | −4,0 | −19,9 | +0,87 |
| sdzone | 6E | 23 | 2088 | 43 (2,1 %) | 0,561 | 0,558 | 0,688 | −20,1 | −31,3 | +0,58 |
| sdzone | ES | 42 | 1522 | 41 (2,7 %) | 0,351 | 0,351 | 0,377 | −60,1 | −65,5 | +0,26 |
| mtkzone | MNQ | 14 | 7793 | 226 (2,9 %) | 0,782 | 0,785 | 0,706 | −4,7 | −2,7 | −0,68 |
| mtkzone | MYM | 14 | 7662 | 235 (3,1 %) | 0,608 | 0,603 | 0,749 | −2,3 | −3,0 | +0,41 |
| mtkzone | MGC | 14 | 5508 | 228 (4,1 %) | 0,553 | 0,573 | 0,276 | −14,2 | −5,0 | **−2,56** |
| mtkzone | 6E | 23 | 7798 | 214 (2,7 %) | 0,399 | 0,403 | 0,293 | −44,5 | −24,8 | −1,92 |
| mtkzone | ES | 42 | 17715 | 512 (2,9 %) | 0,506 | 0,504 | 0,541 | −55,5 | −48,6 | −0,45 |

PnL je v USD na obchod. PF on sa zhoduje s PF obchodov mimo okna: okno len odoberie vstupy, ďalšie obchody nemení.

Spolu za stratégiu (Stouffer, súčet t / √5):

| stratégia | spolu t | smer v okne |
|---|---:|---|
| liquidity | +0,54 | 3× lepšie, 2× horšie |
| sdzone | +0,84 | 4× lepšie, 1× horšie |
| mtkzone | **−2,33** | 4× horšie, 1× lepšie |

## Záver (schválil používateľ 30. 11. 2026: príznak dostala `mtkzone` a kópie)

- **Okno rolovania stojí 2–4,5 % obchodov.** Rozdiel PF on/off je do 0,02 na všetkých 15 dvojiciach.
- **`liquidity` a `sdzone`:** v okne nie sú horšie, smer je náhodný až mierne lepší. Argument B (swingy a zóny sú ceny
  z grafu, nie denný súhrn) dáta nevyvracajú. **Bez príznaku.**
- **`mtkzone`:** obchody v okne sú horšie na 4 z 5 trhov, spolu t −2,33, najviac MGC (t −2,56) a 6E (−1,92).
  Pri 15 testoch to nie je dôkaz (Bonferroni ~2,9), ale smer je jednotný a cena príznaku je ~3 % obchodov.
  **Konzervatívne dať príznak `prior_session` `mtkzone` a jej kópiám** (`mtkzoneeur`, `mtkzonenet`).
- `ibs` a `orb` sa nemerali: `ibs` číta naprieč dňami len kresby, `orb` len EMA/ATR na TF grafu.
- Výhrady: profily ZAKLAD sú stratové (PF < 1), meria sa len rozdiel v okne. Skoky pri rolovaní MYM, MGC a 6E
  v `rolls.json` chýbajú (POKRACOVANIE §8), dátumy rollov sú úplné a okná sú správne.

## Vedľajší nález

Trom behom (`20261130-184701-b005c6`, `-184844-469a56`, `-185238-7926b4`) chýba `trades.json` a `log.txt`. CLI pritom
vypísalo úspešný súhrn. V jednom adresári ostal `.trades.json.<pid>.<tid>.tmp`: `os.replace` na Windows zlyhal
(`tradebot/core/atomic.py`, 5 pokusov ≈ 0,75 s, pravdepodobne antivírus na súbore ~1 MB) a chyba sa niekde po ceste
stratila. Behy ES on boli zopakované (`-190056-469a56`, `-190117-7926b4`), pre MNQ on je zhodný beh `-184628-b005c6`.

Príčina (opravené 30. 11. 2026): runner prepol beh na `done` ešte pred zápisom a `RunStore.save` písal `run.json` ako
prvý, takže priame CLI videlo hotový beh, skončilo a zabilo démonové vlákno uprostred zápisu `trades.json` — preto
ostal `.tmp` (pri výnimke by ho `atomic_path` zmazal). Teraz sa `run.json` píše posledný, CLI aj agent hubu čakajú na
`Job.settled` (koniec zápisu), zlyhaný zápis je beh `failed` s chybou a `os.replace` na Windows skúša ~5,5 s
(`tester/tests/test_run_write_failure.py`). Neúplné adresáre troch behov ostávajú v histórii nezmenené.
