# 02 · Prokurátor A2 · Výskum udalostí: štatistika, rozhodnutie, report, 13. 12. 2026

Prečítal som `tester/research/` (stats, engine, baseline, decision, stability, regimes, crossmarket, barrier, outcome, report, construct, registry, časť hypothesis), zadanie P5 až P17 a §20, `docs/VYSKUM.md`, `tester/vault.newey_west_t`, `tester/overfit.bhy_adjust` a testy výskumu. Všetky výpočty boli len na syntetických dátach (náhodná prechádzka, `_walk`, `_cfg`, `_run` z `tester/tests/test_research.py`) s registrom a výstupom v dočasnom adresári. Skripty simulácií sú v `%TEMP%/a2sim/`.

## Nálezy

### A2.1 HAC a blokový bootstrap podceňujú rozptyl pri zhlukoch prekrývajúcich sa udalostí

- Závažnosť: vysoká.
- Súbor: `tester/research/stats.py:34-40`, `stats.py:103`, `stats.py:112`.
- Čo je zle: lag je 95. percentil počtu nasledujúcich udalostí v horizonte, v jednotkách poradia udalostí. Bartlettove váhy pri lagu rovnom dĺžke prekryvu dajú dlhodobému rozptylu len časť skutočnej hodnoty. Blok bootstrapu má tú istú dĺžku, takže p_bootstrap aj CI majú tú istú chybu. `n_eff` je preto tiež nadhodnotené.
- Scenár zlyhania: udalosť platí niekoľko barov za sebou (napríklad podmienka s `repeat: every`). Pri nulovom efekte test zamietne H0 častejšie ako pri alfa 0,05.
- Dôkaz (`sim_hac.py`, `sim_hac2.py`, náhodná prechádzka bez driftu, jednostranný test pri 0,05):

```
bars=20000 h=20 p_event=1.0  cluster=1  n~20000 lag~19.0 rej_hac=0.060 rej_boot=0.060   (300 opakovaní)
bars=20000 h=20 p_event=0.02 cluster=10 n~3648  lag~16.0 rej_hac=0.110 rej_boot=0.113   (300 opakovaní)
bars=20000 h=50 p_event=0.02 cluster=5  n~1924  lag~14.8 rej_hac=0.090 rej_boot=0.087   (300 opakovaní)
h=20, zhluky po 10, 1000 opakovaní: súčasný lag 0.078; lag × 2 0.068; jadro v čase barov (|Δbar| < h) 0.058
```

- Celý experiment (`sim_engine1.py`, 200 behov, udalosť minúta 0 až 9 každej hodiny, jeden horizont 20) dal p_adj < 0,05 v 5,0 % behov. Pravidelné zhluky odhad lagu zachytí; nepravidelné zhluky nie.
- Test `test_false_discovery_rate_on_null_overlapping` má len rovnomerne náhodné udalosti bez zhlukov a pripustí podiel až 0,09.
- Návrh opravy: rozptyl rátať z párov udalostí so vzdialenosťou v baroch menšou ako horizont (alebo blok bootstrapu v čase barov) a test FDR doplniť o zhlukované udalosti s hranicou okolo 0,07.

### A2.2 Kontrolné vzorky random, hour_matched, vol_matched a regime_matched ignorujú zhlukovanie udalostí

- Závažnosť: stredná (šablóny `library.py:368` majú aj `circular_shift`, ktorý bránu drží; ručná konfigurácia bez neho nie).
- Súbor: `tester/research/baseline.py:83-96` (`_sample_means`, riadky 39-63).
- Čo je zle: každá udalosť dostane nezávisle vylosovaný bar. Nulové rozdelenie je priemer n nezávislých barov. Priemer udalostí so zhlukmi a prekryvom má pri tej istej nulovej hypotéze oveľa väčší rozptyl. p-hodnota kontrolnej vzorky je preto príliš malá.
- Scenár zlyhania: náhodné zhluky po 10 barov bez efektu prejdú bránou „výhoda oproti kontrolnej vzorke" v štvrtine prípadov. Brána v `decision.py:57-60` potom takmer nič nepridá k testu HAC.
- Dôkaz (`sim_base.py`, 200 opakovaní, 60 zhlukov po 10 barov, h = 20, gross_atr, žiadny efekt):

```
events per trial ~ 600 {'random': 0.245, 'hour_matched': 0.245, 'circular_shift': 0.045, 'hac': 0.09}
```

- `circular_shift` drží hladinu, lebo posúva celé poradie udalostí naraz.
- Návrh opravy: losovať pre zhluk jeden posun (bloky udalostí v čase) namiesto nezávislého baru pre každú udalosť, alebo vyžadovať `circular_shift` ako povinnú kontrolnú vzorku.

### A2.3 Variant môže dostať RESEARCH_CANDIDATE bez testu proti kontrolnej vzorke

- Závažnosť: vysoká.
- Súbor: `tester/research/decision.py:57-63`, `tester/research/hypothesis.py:468-472`.
- Čo je zle: brána kontrolných vzoriek testuje len metódy z `_DIST`. Validácia pripustí `baseline.methods` len s `unconditional` alebo `time_shift`. `unconditional` porovná len bodový odhad excess > 0 bez p-hodnoty a `time_shift` sa v rozhodnutí neuplatní vôbec. p-hodnota HAC testuje priemer proti nule, takže drift trhu stačí na významnosť.
- Scenár zlyhania: long udalosť bez obsahu (minúta 0 každej hodiny) na trhu s driftom. Excess proti nepodmienenému priemeru je kladný asi v polovici prípadov a variant prejde všetkými štatistickými bránami. Pri dátach za ≥ 2 roky so stabilným driftom vznikne RESEARCH_CANDIDATE. Zadanie §10 to zakazuje („Kladný výnos bez preukázanej výhody … nesmie byť automaticky označený za alpha").
- Dôkaz (`sim_drift.py`, drift 0,03 bodu za minútu, 10 seedov, iba `unconditional`): 2 z 10 behov skončili s dôvodom `stabilita sa nedá posúdiť: roky`, teda štatistika a kontrolné vzorky prešli. Ten istý beh s `random` dal vo všetkých 10 `bez výhody oproti kontrolnej vzorke: random`. Priamo:

```
decide(..., p_adj=0.01, baselines={'time_shift': {...}}, stability=všetko True) -> RESEARCH_CANDIDATE
```

- Návrh opravy: validácia vyžaduje aspoň jednu metódu z `_DIST` (najlepšie `circular_shift`) a `decide` bez takej metódy vráti INCONCLUSIVE.

### A2.4 Nesmerová primárna metrika abs_atr alebo fvol má triviálne p = 0 a znižuje BHY rodiny

- Závažnosť: stredná (rozhodnutie samotného variantu zastaví kontrolná vzorka; chyba je v p_adj a v rodine).
- Súbor: `tester/research/hypothesis.py:483`, `tester/research/stats.py:132`, `tester/research/engine.py:336`, `tester/research/registry.py:97-105`.
- Čo je zle: `abs_atr` a `fvol` sú vždy ≥ 0. Test HAC testuje priemer > 0, takže p je 0 pri akejkoľvek udalosti. Táto p-hodnota ide do `primary_pvalues` v registri a stáva sa súčasťou rodiny. Krok-up BHY s mnohými triviálnymi p-hodnotami posunie hranicu pre ostatné testy rodiny nahor.
- Scenár zlyhania: rodina má nesmerové experimenty s abs_atr a potom smerový experiment. Jeho `p_adj_family` vyjde menšie, ako keby triviálne testy neexistovali. Report a `variants.csv` ukážu p_adj 0,0 pri náhodných dátach.
- Dôkaz (náhodná prechádzka `_walk(seed=2)`, `direction: nondirectional`, `abs_atr@10`):

```
validate []
mean 1.647 p 0.0 p_adj 0.0 family 0.0
baseline random {'null_mean': 1.595, 'excess': 0.052, 'p_value': 0.104}
decision INCONCLUSIVE ['bez výhody oproti kontrolnej vzorke: random, hour_matched, circular_shift'] primary_pvalues [0.0]
bhy_adjust([0.004]) = 0.004; s 2 skoršími p=1e-12 -> 0.0073; s 2 skoršími p=0.5 -> 0.022
```

- Návrh opravy: pri `abs_atr` a `fvol` testovať excess proti nepodmienenému priemeru (alebo kontrolnej vzorke) a do rodiny dávať len túto p-hodnotu.

### A2.5 COST_SENSITIVE vzniká aj z korekcie rodiny a z falošne pozitívneho testu pred nákladmi

- Závažnosť: stredná.
- Súbor: `tester/research/decision.py:42-44`, `tester/research/engine.py:308-311`, `engine.py:320`.
- Čo je zle: čistá p-hodnota rozhodnutia je max(BHY experimentu, BHY rodiny). Hrubá p-hodnota má len BHY experimentu, bez rodiny a bez brány kontrolných vzoriek. Keď čistý test neprejde len kvôli rodine, stav je COST_SENSITIVE s textom „výhoda neodoláva nákladom", hoci náklad nie je príčina.
- Scenár zlyhania: náklad je zanedbateľný, p_adj experimentu 0,01, p_adj rodiny 0,2, hrubé p_adj 0,005. Stav je COST_SENSITIVE namiesto INCONCLUSIVE. Na náhodných dátach bez efektu (náklad 0,01 bodu) vyšlo COST_SENSITIVE v 3 zo 200 behov s tromi horizontmi a v 7 zo 200 behov s jedným horizontom. Report tak tvrdí hrubú výhodu, ktorú žiadna kontrolná vzorka nepotvrdila.
- Dôkaz:

```
decide(p_adj=max(0.01, 0.2), gross_p_adj=0.005, mean=0.05) ->
{'state': 'COST_SENSITIVE', 'reasons': ['pred nákladmi p_adj 0.0050, po nákladoch priemer 0.0500 a p_adj 0.2000']}
sim_engine.py  reps=200 horizonty [1,5,20]: {'COST_SENSITIVE': 3, 'NO_EDGE_DETECTED': 21, 'INCONCLUSIVE': 175, 'UNSTABLE_EDGE': 1}
sim_engine1.py reps=200 horizont [20]:      {'COST_SENSITIVE': 7, 'NO_EDGE_DETECTED': 22, 'INCONCLUSIVE': 169, 'UNSTABLE_EDGE': 2}
```

- Návrh opravy: hrubú p-hodnotu korigovať tou istou cestou ako čistú (max experiment a rodina) a COST_SENSITIVE dať len pri kladnom hrubom excess proti kontrolnej vzorke.

### A2.6 Filtre v návrhu hlavičky sú bunky významné proti nule, nie proti ostatným udalostiam

- Závažnosť: stredná.
- Súbor: `tester/research/construct.py:70-89`, `tester/research/regimes.py:70-78`.
- Čo je zle: `breakdown` testuje priemer bunky proti nule. Pri kladnom celkovom efekte je významná každá veľká bunka, aj bunka so všetkými udalosťami. `_filters` takú bunku napíše ako „kandidát" filtra.
- Scenár zlyhania: efekt je rovnaký vo všetkých režimoch. Návrh navrhne filter `stress = normal` alebo bunku so 100 % udalostí. Filter nič nezlepší a pridá parameter do mriežky stratégie.
- Dôkaz (3000 udalostí, efekt 0,08 vo všetkých bunkách, značky bez vplyvu):

```
- kandidát: `vol = x` (n 3000, priemer 0.044, p_adj 0.041)
- kandidát: `trend = x` (n 3000, priemer 0.044, p_adj 0.041)
- kandidát: `volume = x` (n 3000, …)   … až 6 riadkov, každý so 100 % udalostí
```

- Návrh opravy: bunku testovať proti zvyšku udalostí (rozdiel priemerov s HAC) a navrhnúť len bunku s menej ako 100 % udalostí a významným rozdielom.

### A2.7 Chýbajúci násobok 1,5 v `cost_multipliers` zablokuje variant ako COST_SENSITIVE

- Závažnosť: stredná.
- Súbor: `tester/research/stability.py:106`.
- Čo je zle: keď `cost_multipliers` neobsahuje `cost_check`, predvolená hodnota je −1 a `cost_ok` je False. Chýbajúce oneskorenie (`delay_check`) naopak dá None.
- Scenár zlyhania: konfigurácia má `stability.cost_multipliers: [0, 1, 2, 3]`. Každý variant s efektom dostane COST_SENSITIVE, aj pri break-even násobku 10.
- Dôkaz:

```
verdict(cost={'0.0':0.2,'1.0':0.1,'2.0':0.05,'3.0':0.01}, cost_multipliers=[0,1,2,3]) -> cost_ok False
```

- Návrh opravy: `cost_check` vždy dopočítať (pridať do mriežky násobkov) alebo pri jeho chýbaní vrátiť None.

### A2.8 Výber variantu experimentu pri zhode stavu je prvý v poradí mriežky

- Závažnosť: nízka.
- Súbor: `tester/research/decision.py:91-95`, `tester/research/construct.py:7` a `construct.py:111`.
- Čo je zle: `best()` vráti prvý riadok s najvyšším stavom. Medzi dvoma kandidátmi nerozhodne p-hodnota, efekt ani plató. Hlavička modulu `construct` tvrdí „parametre zo stredu plató", ale návrh berie parametre tohto prvého variantu.
- Scenár zlyhania: dva RESEARCH_CANDIDATE na ES 5m a MNQ 15m; návrh hlavičky dostane ES 5m len preto, že trh ES je v konfigurácii prvý.
- Dôkaz: `max(rows, key=rank)` vracia prvý maximálny prvok (vlastnosť Pythonu); `_row` v `construct.py:35-42` berie `dec["variant"]`.
- Návrh opravy: pri zhode stavu triediť podľa `p_adj_family`, potom podľa plató, a hlavičku `construct` zosúladiť s kódom.

### A2.9 Report a návrh hlavičky vynechávajú čísla, z ktorých rozhodnutie vychádza

- Závažnosť: nízka.
- Súbor: `tester/research/report.py:228`, `report.py:197`, `tester/research/construct.py:63-66`, `tester/research/engine.py:233`.
- Čo je zle:
  - Tabuľka Baseline Comparison nemá `regime_matched`, hoci `decide` ho používa ako bránu.
  - Forward Return Curve a Alpha Decay kreslia len prvých 6 variantov; najlepší variant tam nemusí byť.
  - Návrh hlavičky píše bariéry bez horizontu. Bariéry sú pri `barrier.horizon` alebo max(horizons), stop a cieľ z MAE/MFE pri primárnom horizonte.
- Scenár zlyhania: variant je INCONCLUSIVE kvôli `regime_matched` a čitateľ reportu dôvod v tabuľke nenájde. Autor hlavičky spojí stop z MAE@10 s bariérou@100.
- Dôkaz: riadok 228 má zoznam `("random", "hour_matched", "vol_matched", "circular_shift", "unconditional")`; riadok 197 `rows[:6]`; riadok 65 bez `horizon`.
- Návrh opravy: doplniť `regime_matched`, vždy kresliť najlepší variant a do riadku bariér napísať horizont.

### A2.10 Potrebné n pri sile testu používa alfa bez korekcie

- Závažnosť: nízka.
- Súbor: `tester/research/engine.py:264`, `tester/research/stats.py:84-88`, `tester/research/decision.py:49-52`.
- Čo je zle: `required_n` ráta s jednostrannou alfa 0,05. Rozhodnutie však porovnáva p po BHY v experimente a v rodine. Skutočná potrebná vzorka je väčšia.
- Scenár zlyhania: experiment s 40 testami a n_eff tesne nad `required_n` dostane INCONCLUSIVE namiesto INSUFFICIENT_SAMPLE. Zápis výsledku sa líši len v stave, nie v smere záveru.
- Dôkaz: neoverené simuláciou; vyplýva z kódu (`stt.required_n(st["sd"], min_effect, alpha, power)`).
- Návrh opravy: dosadiť alfa po BHY (napríklad alfa / (m · c(m)) pre najhorší rad) alebo stav doplniť poznámkou.

### A2.11 Rodina BHY vynechá experimenty so stavom failed a dvakrát zaráta opakovaný experiment

- Závažnosť: nízka.
- Súbor: `tester/research/registry.py:97-105`, `tester/research/engine.py:162-165`.
- Čo je zle: `family_pvalues` berie len `status: done`. Experiment, ktorý dopočítal štatistiku a padol pri zápise reportu, v rodine chýba. Opakovanie tej istej konfigurácie (kontrola reprodukovateľnosti) pridá tie isté p-hodnoty druhýkrát.
- Scenár zlyhania: prvé (stratené) pozretie na výsledok nezvýši rodinu; opakovanie ju zvýši bez nového testu.
- Dôkaz: neoverené behom; vyplýva z podmienky `e.get("status") != "done"` a z toho, že kľúč nie je `config_sha`.
- Návrh opravy: p-hodnoty zapisovať už pred reportom a v rodine zlúčiť experimenty s tým istým `config_sha` a verziou dát.

## Čo som overil a je správne

- Bartlettov HAC sa pri lagu `nw_lag` zhoduje s `tester.vault.newey_west_t` a BHY je `tester.overfit.bhy_adjust` (step-up, c(m)).
- Bootstrap p-hodnota je centrovaná (`boot − mean ≥ mean`) s korekciou +1; CI je percentilový 95 %.
- `circular_shift` drží hladinu pri zhlukoch (0,045 pri alfa 0,05).
- Kontrolné vzorky používajú tú istú funkciu `BarOutcomes.values`, smer skutočnej udalosti, ten istý horizont, náklady a zahrievanie; p-hodnoty majú korekciu +1.
- BHY experimentu ide cez všetky varianty × trhy × TF × horizonty; rozhodnutie berie primárny horizont po tejto korekcii, takže výber horizontu po pohľade sa penalizuje.
- Na náhodných dátach so štyrmi kontrolnými vzorkami (vrátane `circular_shift`) vyšlo p_adj < 0,05 v 1 % behov pri 3 horizontoch a v 5,0 % pri 1 horizonte. Štatistikou aj kontrolnými vzorkami prešlo 0 % a 1 % behov (2 × 200 behov).
- `fvol` je smerodajná odchýlka log výnosov barov i+1 až i+h; MAE a MFE sú od baru vstupu po i+h, ≥ 0, so zámenou pre short (zhoda s ručným testom).
- Bariéry: poradie v jednom bare rozhodne 1m, `ambiguous` je v konzervatívnom odhade strata a v optimistickom zisk, obe po nákladoch v ATR pri signáli.
- Break-even násobok nákladu je hrubý priemer / priemerný náklad; citlivosť na oneskorenie drží ATR signálu.
- Plató bez mriežky sa nehodnotí (`plateau_ok` None), čo `docs/VYSKUM.md` uvádza.
- Porovnanie trhov počíta nezávislé potvrdenia podľa triedy aktív; ES, MNQ a MYM sú jedna trieda.
