# 05 · Návrh dodatku smernice · Výskum udalostí (§19), 13. 12. 2026

- Stav: **schválený** používateľom 13. 12. 2026 („Approve as drafted“), zapísaný do [SMERNICA_TESTOVANIA.md](../../SMERNICA_TESTOVANIA.md) ako §19.
- Podklady: [VYSKUM.md](../../VYSKUM.md), kontrola A → B → C v tomto adresári (01 až 04).
- Dodatok nemení text 27. 11. 2026 ani §12 až §18. Dopĺňa krok, ktorý ide pred krokom 2 (hlavička a register).
- Body s „Na rozhodnutie“ majú odporúčanú hodnotu; používateľ ju potvrdí alebo zmení.

---

## 19. Výskum udalostí pred hypotézou (návrh 13. 12. 2026)

### 19.1 Miesto výskumu v smernici

1. Výskum udalostí (`tester/research/`) meria reakciu trhu po udalosti. Stratégiu nemeria.
2. Výsledok výskumu je len podklad pre hlavičku hypotézy (krok 2). Žiadnu bránu krokov 3 až 12 nenahradí.
3. Stav RESEARCH_CANDIDATE dáva len právo navrhnúť hlavičku. Stav nie je ✅, 🟡 ani ⏳ a do `overfit status` nejde.
4. Hypotéza z výskumu ide celou cestou automatu smernice: krok 3a (ZAKLAD), 4, 5, 6, 9, 8a, 8c, 8b.

### 19.2 Dáta

1. Výskum číta len obdobie L trhu §1 (ES, 6E, MNQ, MYM, MGC, BTC); rozhodnutie používateľa 13. 12. 2026.
2. Trezor B, rok A, C a roky pred L kód odmietne (`GuardError`). Výnimka `--peek` pre výskum nie je.
3. Druhý trh experimentu prejde tou istou kontrolou so svojím L.
4. Výskum na L a hľadanie kroku 4 na L čítajú to isté obdobie. Ochranu proti preučeniu dáva trezor B, rok A a C,
   ktoré výskum nečíta. Preto varianty výskumu idú do N rodiny (19.3).

### 19.3 Register a počet pokusov

1. Experiment je udalosť `research` v `tester/register/<rs-meno>.jsonl`. Register je len na pridávanie.
2. Zamietnutý, chybný a prerušený experiment ostáva v registri. Nič sa nemaže.
3. Varianty výskumu (`variants_done`) idú do N rodiny (§15, `register.family_n`) cez riadok
   `Príbuzné hypotézy (§15): rs-…` hlavičky. Návrh hlavičky ten riadok píše sám a `task handoff` ho vyžaduje.
4. Varianty výskumu nejdú do rozpočtu 300 ani do N hypotézy pre DSR; rozhodnutie používateľa 13. 12. 2026.
5. **Na rozhodnutie:** N rodiny ostáva informácia podľa §13.3. Odporúčanie: áno, bez zmeny.
6. Hypotéza z výskumu **nedostane bonus za ekonomický dôvod** (§2). Výskum videl dáta L, takže nie je vonkajší zdroj
   publikovaný pred prvým pohľadom na dáta.

### 19.4 Prahy výskumu (dnes pracovné, po súhlase záväzné)

| prah | hodnota | kde v kóde |
|---|---|---|
| hladina testu `alpha` | 0,05, jednostranný test | `criteria.alpha` |
| najmenší efektívny počet udalostí | `n_eff` ≥ 30 | `criteria.min_n_eff` |
| korekcia | BHY v experimente aj v rodine (`family_id`); rozhoduje väčšia p-hodnota | `engine`, `decision` |
| rozptyl | väčší z HAC v poradí udalostí a jadra v čase barov | `stats.describe` |
| kontrolné vzorky | `circular_shift` povinný; každá zmeraná vzorka s p < alpha | `hypothesis.validate`, `decision` |
| nepodmienené správanie | excess > 0 | `baseline.unconditional` |
| bez 1 % najlepších udalostí | priemer > 0 | `decision` |
| roky | najmenej 2 roky; kladných ≥ 2/3 | `stability.years_*` |
| náklad | výhoda prežije 1,5× náklad `fill_v2.json` | `stability.cost_check` |
| oneskorenie | výhoda prežije vstup o 1 bar neskôr | `stability.delay_check` |
| plató | medián susedov ≥ 0,5 × priemer variantu a všetci susedia kladní | `stability.plateau_*` |
| koncentrácia | bez 5 % najlepších udalostí priemer > 0 | `stability` |

1. **Na rozhodnutie:** hodnoty tabuľky. Odporúčanie: potvrdiť ich bez zmeny.
2. Prvý experiment hypotézy pripne rodinu, test, `min_effect`, kritériá, stabilitu, metriku a kontrolné vzorky.
   Zmena po prvom experimente je nová hypotéza s novým ID.
3. Zmena tabuľky je nový dodatok. Experimenty pred zmenou sa neprepočítajú a ich stav sa nezmení.

### 19.5 AI výskumník

1. AI výskumník je relácia Claude Code. Kód repozitára nevolá jazykový model.
2. AI výskumník pracuje len vo výskumnej úlohe (`tester/research/tasks/rt-…json`). Úlohu schváli a commitne
   používateľ pred prvým experimentom.
3. Úloha pripína rozpočet (hypotézy, varianty, experimenty), obdobie, trhy, TF, premenné, prahy, kontrolné vzorky,
   seed a stabilitu. Kód odmietne hypotézu mimo úlohy a experiment nad rozpočet a zapíše ich do registra.
4. Smerová hypotéza úlohy má primárnu metriku po nákladoch (`net_*`). Vstup `signal_close` úloha neberie.
5. AI výskumník nesmie:
   - čítať trezor B, rok A ani C;
   - meniť prahy, úlohu ani hypotézu po prvom experimente;
   - mazať zlyhané výsledky alebo register;
   - schváliť hypotézu, commitnúť hlavičku, zadať ju do automatu ani nasadiť stratégiu naživo.
6. Pri kandidátovi AI výskumník doplní `header_draft.md` a povie to používateľovi. `task handoff` spustí až na jeho pokyn.

### 19.6 Prechod do automatu smernice

1. `task handoff` prenesie návrh do `tester/register/<hypotéza>.md` len pri týchto podmienkach:
   - register má pre experiment udalosť `done` so stavom RESEARCH_CANDIDATE a poľom `task`;
   - návrh nemá `DOPLŇ` a má riadok `Príbuzné hypotézy (§15): rs-…`;
   - meno nezačína `rs-` a register s tým menom ešte nie je;
   - hlavička prejde kontrolou registra a `tester.smernica.pipeline.spec_of`.
2. `handoff` hlavičku necommitne a nezadá. Používateľ ju schváli, commitne a zadá `python -m tester.smernica submit`
   (§13 bod 6).
3. Filter režimu, stop, cieľ a horizont z výskumu sú v hlavičke parametre mriežky kroku 4. Ich hodnota z výskumu
   je len východisko mriežky a ráta sa do 5 voľných parametrov (§2).

### 19.7 Známe obmedzenia

1. Kontrolné vzorky `random`, `hour_matched`, `vol_matched` a `regime_matched` nedržia zhluky udalostí. Ich p-hodnota
   je pri zhlukoch príliš malá; bránu so zhlukmi dáva `circular_shift` (kontrola A2.2).
2. Výpočet rozptylu jadrom a tabuľky režimov trvá pri 500 000 udalostiach niekoľko sekúnd na variant (kontrola C.5).

---

## Body na rozhodnutie používateľa

1. Zapísať §19 do smernice v tomto znení (19.1 až 19.7).
2. Tabuľka prahov 19.4: potvrdiť hodnoty alebo zmeniť jednotlivé riadky.
3. 19.3 bod 5: N rodiny ostáva informácia podľa §13.3.
4. 19.6 bod 3: hodnota z výskumu sa ráta do 5 voľných parametrov hypotézy.
