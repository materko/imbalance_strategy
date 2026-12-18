# Register pokusov, trezory a zámky (SMERNICA V2 §1–2, kroky 6 a 8)

*Zavedené 28. 11. 2026 podľa zadania U6 a U7 ([ZADANIE_IT.md](audity/2026-11-27-smernica-v2/ZADANIE_IT.md)).
Kód je v [tester/register.py](../tester/register.py), dáta v `tester/register/` (v gite).*

DSR, haircut aj prah t na trezore závisia od toho, koľko sa toho skúšalo. Register to počíta sám a nedovolí
pustiť hľadanie na obdobie, ktoré má ostať na kontrolu.

## Čo leží v `tester/register/`

| súbor | čo | kedy |
|---|---|---|
| `<hypotéza>.md` | hlavička: dôvod edge, zdroj, štúdie, mriežka, trhy, L, hranice brán, typ vstupu, pevné parametre, výnimka, iný režim | commit **pred prvým behom**; zmena po ňom = nová hypotéza |
| `<hypotéza>.jsonl` | pokusy, len pridávanie: čas, kľúč, trh, TF, parametre, obdobie, zdroj, git hash kódu stratégie, PF, obchody, mesačný PnL; a **udalosti** (`event`): `vault_run`, `vault_result` (nemenný), `year_a` (nemenný), `other_market` (8c), `robust`, `wf_result`, `status`, `signed`, `published_run`, `published_result` (nemenný; publikovaná hypotéza), `step1` (krok 1: utnutie dát a C# parita na okne v L), `verdict` (❌ / ⚠ / ⏳ zo smernice §7, má prednosť pred vypočítaným stavom), `research` (experiment výskumu udalostí `rs-*`: started, done, failed, aborted, rejected; varianty idú do N rodiny, nie do rozpočtu 300 — [VYSKUM.md](VYSKUM.md)) | každý pokus a výsledok |
| `vaults.json` | trezory na trh: L, B, A, `c_from`, počiatočné k s rozpisom, kto trezor otvoril (s obdobím, bonusom, výnimkou, hranicami a režimom z hlavičky), výsledok, pozretia `peeks` (spálenia), zámok walk-forwardu | k0 commit **pred prvým otvorením**, otvorenie commit **pred vyhodnotením** |

## Pravidlá v kóde

| pravidlo | kde sa vynúti |
|---|---|
| hľadanie len na L trhu (nie trezor B, rok A ani C) | `check_search`: `native_hyperopt`, `cli hyperopt`, `cli sweep`, `cli matrix` (iný trh len na jeho L), webapp hyperopt, `cli run --hypothesis` |
| `checkup`, analytika a hyperopt bez prepínača počítajú na **L po rokoch** (`l_windows`); CFD a iné nástroje toho istého podkladu majú L svojho trhu, ETH L BTC | `hyperopt.windows_for`; trh mimo §1 (akcie, iné komodity) má referenčné okná **bez roka A** |
| obyčajný beh (`cli run`, webapp, hub) na trezor B, rok A alebo C sa odmietne; `--hypothesis … --vault`, `--hypothesis … --year-a` alebo výslovné `--peek` (webapp sa opýta), ktoré sa zapíše ako spálenie (+1 do k za kľúč) | `guard_run` / `check_run_request`: `cli run`, `/api/runs`, `/api/hub/runs`, hub `/api/jobs` (overuje sám, `register_info` neberie na slovo); hľadanie `search_problem`: mriežka webapp, natívne `/api/native/backtests`, analytika (`/api/analytics/prepare`, `fill-windows`) |
| hlavička hotová a commitnutá | `require_header` pri každom pokuse a otvorení trezoru |
| `cli hyperopt --hypothesis`: trh z „## Trhy“, profil z „## Východisko“ (bez `--set`), TF a `--param` len z „## Mriežka“ v jej rozsahoch a kroku, väzby hlavičky cez `--tie CIEL=ZDROJ` a `--rr TP/SL` (mimo 0,5–2,0 sa konfigurácia nespustí ani nezapíše), ≤ 5 voľných polí, `--epochs` + susedia `--select plateau` ≤ zvyšok z 300, `--windows ref` (L po rokoch); bez `--seeds`, `--continue` a WF; stratégia bez C# jadra ide Python emulátorom | `register.check_hyperopt` pred štartom (lokálne aj `--remote`); hub overí okná L sám (`_period_check`); epochy (`hyperopt`) a susedia plató (`plateau`) s mesačným PnL zapíše `register.record_hyperopt` len zadávateľ, idempotentne podľa (beh, epocha, zdroj) |
| ≤ 300 konfigurácií na hypotézu (všetky kópie a trhy, aj plató; WF, štúdia a legacy sa nerátajú) | `append` |
| ≤ 5 voľných parametrov vrátane TF (bez `## Pevné parametre` z hlavičky) | `append` |
| ~~≤ 10 nových hypotéz za štvrťrok na jeden trezor~~ — zrušené SMERNICOU §15 (6. 12. 2026); počet je len informácia | `new_in_quarter` (nevymáha sa) |
| trezor raz na hypotézu, len s commitnutým k0 a trhom z hlavičky; dĺžka ≥ 2 roky alebo ≥ 30 % dát (L + B) | `open_vault` |
| walk-forward raz na hypotézu | `lock_wf` |
| publikovaná hypotéza (§7 T6): beh raz na okne z hlavičky, token na konfiguráciu, nie na trezor C, spálenie B +1 za kľúč; potom ani rok A, ani trezor B | `open_published`, `check_run_request` (`published`), `open_year_a`, `open_vault` |
| publikovaná hypotéza: len ručný beh jednej konfigurácie, N = `published_n` (≥ 3) | `append`, `n_trials(…, published_n)` |

Konfigurácia = kľúč, trh, TF a parametre. To isté nastavenie na inom okne nie je nový pokus.

**N** pre DSR = konfigurácie v registri bez WF, plus odhad `n` pri legacy a štúdiách.
**N_eff** = zhluky mesačného PnL pri |ρ| > 0,5, podlaha N/50.
**k trezoru** = počiatočné k + každý kľúč (kópia rodiny) každej hypotézy, ktorá ho otvorila.
**t_req** = Φ⁻¹(1 − 0,025/k): −0,3 za ekonomický dôvod, +0,5 pri výnimke pod 75 obchodov za rok, +0,3 pri šikmosti < −1.

Od §13 smernice (5. 12. 2026):

- **k_eff** trezoru B zhlukuje kľúče podľa mesačného PnL na L pri |ρ| > 0,5 (`register.k_eff_of`). Rady kľúčov sú
  v `tester/register/k_eff/<TRH>.json`. Vyrobí ich `python -m tester.smernica k-eff-series <TRH> [--remote]`:
  jeden beh predvoleného nastavenia každého kľúča z k0 na celom L, po páde pokračuje od nehotového kľúča; kľúč bez
  obchodu je vlastný zhluk. Kľúč bez obchodu so značkou `risk_untestable` §17 vypadne z k aj z k_eff (SMERNICA §20
  bod 8; v rade je pod `_untestable_s17`). Kľúč s chybou behu ide pri ďalšom spustení znova, najviac
  dva pokusy spolu; chyba „neznáma stratégia“ znova nejde. Trh s vyhodnoteným
  trezorom B má k_eff zamrznuté (§12.6): rada ide len do `tester/smernica_work/k_eff/<TRH>.series.json`.
  `python -m tester.register k-eff <TRH> --write` zapíše k_eff do `vaults.json`;
  zápis treba commitnúť pred otvorením trezoru. Bez k_eff platí k. k_eff MNQ, MYM, ES a 6E je vo `vaults.json`
  z radov `on` a BTC z radov `off` (Freqtrade), prepočítané 16. 12. 2026 (U5.2). MGC ostáva z radov `off` (§12 bod 6).
  Rady idú v režime `--roll-adjust` dávky (predvolené `on`); režim dostane len kľúč s `roll_adjusted` na nástroji
  s rollmi. Taký kľúč, hotový v inom režime, sa prepočíta. `k-eff` série v zmiešaných režimoch odmietne, výsledok
  nesie `roll_adjust` a `--write` série `off` pri kľúčoch s rollmi zapíše len s `--allow-off`.
  `--keys a,b` spustí len tieto kľúče. Rada má aj tak všetky kľúče trhu so stavom zo `smernica_work/k_eff/<TRH>.json`
  (rady, `_roll_adjust` aj `_untestable_s17`). Kľúč bez stavu na tomto stroji si ich vezme z doterajšieho súboru
  sérií, inak je bez série. Kľúč mimo k0 sa odmietne. S `--remote` ide každé zadanie s `--plan-total` = počet
  zadaní, ktoré naozaj idú na hub (od 10 zadaní); karta Hub ukáže, kedy dávka dobehne.
- **t_req** počíta BHY (`register.vault_t_req`): m = k_eff, iné hypotézy s výsledkom trezoru dávajú svoje t,
  ostatné p = 1. `python -m tester.register treq 20 --others 4.0,3.2` vypíše BHY aj Bonferroni.
  k_eff z radov v inom režime `--roll-adjust`, než drží hypotéza, sa nepoužije (`register.k_eff_roll_mismatch`).
  Záznam bez `roll_adjust` je `off`; kontrola odpadne len pri `roll_keys` 0. Hypotéza bez režimu berie režim behu
  trezoru. Otvorenie trezoru B potom počíta m = k bez zhlukov a bez odpočtu §17 a vypíše varovanie. Nižšie k_eff
  dá hypotéze až prepočet rád v jej režime; pri zamrznutom k_eff (§12 bod 6) platí m = k.
  Otvorenie zapíše m (`k_m`), prah a varovanie. Vyhodnotenie berie m z otvorenia, plus otvorenia a pozretia po ňom.
  Prepočet k_eff po otvorení m nemení. Výsledok nesie `k_fallback` a `k_warning`.
- Vyhodnotenie trezoru (`python -m tester.vault`) zapíše prah aj metódu (`t_req_method: BHY`).

## Počiatočné k (28. 11. 2026)

`python -m tester.register k0 --write` prejde históriu behov aj archív (len `settings`, ~1 min) a štúdie §1.
Pravidlo je prísne (§1, §9), teda horný odhad:

- ráta sa každý kľúč, ktorý mal beh v období trezoru;
- trezor, ktorý zasahuje do referenčných okien 10/2021–9/2026, dostane všetky kľúče registra (videli ich všetky legacy rodiny);
- triedenie starých rokov dáva najmenej 11 rodín;
- každá štúdia, ktorá obdobie videla, je +1.

| trh | k0 | t_req | z čoho |
|---|---|---|---|
| ES (2010–14) | 11 | 2,84 | triedenie (v histórii 3 kľúče) |
| 6E | 154 | 3,59 | 153 kľúčov registra + EUR-PRIESKUM |
| MNQ | 164 | 3,61 | 161 kľúčov (aj zrušené ibret) + KLZAKY, NASDAQ-STUDIUM, nocpon |
| MYM | 156 | 3,60 | 155 kľúčov + KLZAKY |
| BTC | 157 | 3,60 | 155 kľúčov + BTC-PRIESKUM, KLZAKY |
| MGC | 159 | 3,60 | 157 kľúčov + KLZAKY, ZLATO-PRIESKUM |

Behy automatu z Mac mini, ktoré sa do histórie nevrátili (`gl_state`, `hyper_state`), tu nie sú. Pri trhoch
v referenčných oknách to nevadí, lebo tie už majú všetky kľúče. Pri ES 2010–14 by mohli k zvýšiť.
Hranica C (`c_from`) sa zapíše ručne (P7: do 30. 11. 2026). Kým tam nie je, trezor C sa neotvorí.

## Príkazy

```
python -m tester.register new orb-pondelok          # šablóna hlavičky -> vyplniť a commitnúť
python -m tester.register check orb-pondelok
python -m tester.register periods MNQ               # L, B, A a okná L po rokoch
python -m tester.webapp.cli run --hypothesis orb-pondelok --profile ZAKLAD_MNQ --strategy orb --timerange 20200101-20210101 --note "…"
python -m tester.register status orb-pondelok       # N, N_eff, rozpočet, voľné parametre, trezory
python -m tester.register legacy ibsentry --keys ibsentry,ibsentrynet,ibsentryneteod --n 20710   # odhad N legacy
python -m tester.robust --hypothesis orb-pondelok …  # DSR s N z registra namiesto ručného --trials
python -m tester.webapp.cli hyperopt --hypothesis orb-pondelok --strategy orb --profile tradebot/strategies/orb/configs/ZAKLAD_MNQ.json \
    --pair MNQ/USD --timeframe 5m --timerange 20190505-20221001 --windows ref --select plateau --epochs 150 \
    --param rr=1:2:0.25 [--tie b=a] [--rr tp/sl] --remote --plan-total 3 --note "…"   # epochy do registra (zdroj hyperopt)
python -m tester.webapp.cli plateau <hyperopt_id> --v2 --hypothesis orb-pondelok   # plató V2 do registra
python -m tester.register regime MNQ                # iný režim -> riadok do hlavičky „## Iný režim“ (pred otvorením)
python -m tester.webapp.cli run --hypothesis orb-pondelok --vault B --profile … --strategy orb --keys orb,orbnet --note "trezor"
git commit tester/register/vaults.json             # zámok otvorenia
python -m tester.vault <beh> --hypothesis orb-pondelok   # vyhodnotenie raz; podmienky z otvorenia, rok A a 8c z registra
python -m tester.webapp.cli run --hypothesis orb-pondelok --year-a --profile … --note "rok A"   # 8a, PF do registra
python -m tester.webapp.cli run --hypothesis orb-pondelok --other-market MNQ --pair ES/USD --timerange 20160101-20170101 …   # 8c
python -m tester.overfit status orb-pondelok [--profile cesta.json]   # stav len z registra (+ kópia `_robust` do profilu)
python -m tester.overfit status legacy-noa --all-configs [--dry-run]   # stav každej konfigurácie rodiny (alebo --config <id>)
python -m tester.legacy_gate run --profiles docs/audity/2026-11-27-smernica-v2/krok10_profily.json --jobs 2   # krok 10.1 legacy (plan, headers, verdicts: viď modul)
python -m tester.legacy_gate run --profiles … --remote --plan-total 41   # to isté, meranie na headless agentoch hubu (docs/HUB.md)
python -m tester.legacy_gate t1|t4b [--apply]                           # T1 / T4b (§7 P8) -> verdikt
python -m tester.legacy_gate verdict --hypothesis legacy-orb15 --key orb15es --clear --reason "…" --source "…"   # verdikt ručne / zrušenie
# legacy-* s „## Krok 10“ v hlavičke: register pred behom odmietne hľadanie, 8c a konfiguráciu mimo hlavičky (cli run,
# webapp, hub, plató, WF len pevný, tester.robust); brána 10.1 platí len pre takú hypotézu
python -m tester.register sign orb-pondelok --by Martin   # podpis ✅ (len interaktívne)
python -m tester.webapp.cli run --hypothesis noa-clanok --published --strategy noanet --profile ZAKLAD_MNQ --keys noanet --fill v2 --skip-roll auto --note "T6"   # publikovaný test: 1. zámok -> commit, 2. beh
python -m tester.register published noa-clanok <beh>   # výsledok publikovaného testu ručne (keď sa nezapísal sám)
python -m tester.register legacy-all [--write]       # legacy N všetkých rodín (história + gl/hyper/wr/rr state)
```

**8c pre každú hypotézu (53_C H1, 54_A I1–I4, 56_C J1–J5, `check_other_market`):**
- `--other-market` je trh z „## Trhy“. Každý náhradný symbol z `register._PROXIES` sa ráta ako trh podkladu, aj
  keď je v hlavičke spolu s trhom §1. Platí to s „/USD“ aj bez neho a bez ohľadu na veľké písmená (krátke EUR, GC, NQ, YM, XAU, MES len veľkými) (`NAS100`, `US100`,
  `US100.cash` → MNQ; `US500`, `SPX500` → ES; `DJ30`, `US30` → MYM; `XAU` → MGC; `EUR/USD` → 6E).
- „## Trhy“ sa číta ako zoznam, takže sa ráta každá zmienka aj v zápornej vete („US500.cash nie“ pridá ES). Píš tam
  len trhy hypotézy (58_C K2).
- Beh ide na trh, ktorý **nie je** v „## Trhy“, lebo L trhov hlavičky sa ladilo a negatívny test na ňom nie je mimo
  vzorky. Hypotéza s trhmi MNQ, ES teda robí 8c napríklad na MYM, nie na ES.
- ETH perp je 8c príbuzný trh BTC hypotézy. Pre inú hypotézu beží na L BTC, takže sa odmietne, keď je BTC v
  hlavičke; inak je to 8c iného typu.
- Symbol mimo §1 (akcie) hlavička nepozná, preto ho kontrola nevidí.
- Kontrola beží pred behom (lokálne aj na hube) aj pri zápise `other_market`.

**Jeden beh trezoru / roka A (41_C3 C3-19):** otvorenie (`open_vault`, `open_year_a` — rok A raz na hypotézu) dá
jednorazový token viazaný na konfiguráciu (`config_id`). Beh ho nesie v `register_info.run_token`; prijatie behu
(`BacktestRunner.submit`, jediné miesto zábrany) overí token aj konfiguráciu, spotrebuje ho a zapíše `vault_run` /
`year_a_run` pod id behu. Druhý beh (aj s inými parametrami) → 422. `tester.vault` vyhodnotí len beh z `vault_run`
(id aj konfigurácia), `register.record_year_a` len beh z `year_a_run`. Cez hub sa trezor ani rok A nepúšťajú.
**Lokálny denník registra (47_B D2, 49_A):** otvorenie zámku (trezor, rok A, T6) aj spotrebovaný token s behom sa
zapíšu aj do `.git/tradebot_register_ledger.jsonl` (`REGISTER_LEDGER_FILE`). Je to spoločný `.git` klonu, ktorý zdieľajú
všetky worktree; `git checkout` ani `git clean` ho nezmažú. Pri vlastnom `TRADEBOT_REGISTER` je denník vedľa registra
(`.ledger.jsonl`).

Keď sa `vaults.json` a `.jsonl` vrátia na verziu pred behom alebo pred otvorením:
- druhé otvorenie aj druhý beh sa odmietnu;
- beh z denníka sa vráti do udalostí (`from_ledger`). Výsledok sa dá zapísať po vrátení na stav po otvorení a pri
  roku A. Po vrátení trezoru B alebo T6 na stav pred otvorením chýba zámok, takže treba obnoviť `vaults.json` z gitu
  (51_C G3);
- kým výsledok nie je zapísaný, stav je ⏳ „beh … prebehol, výsledok nie je zapísaný“ (nie „nebežal“ ani 🟡; ⚠ ostáva).
  Rovnaký dôvod sa ukáže aj pri behu z inej, ešte nezlúčenej vetvy alebo worktree, lebo denník je spoločný.

Iný klon denník nemá. Token mu zastaví len zámok s `run_token_used` v tom stave vzdialenej vetvy, ktorý klon pozná
(`@{upstream}`; bez fetch alebo bez upstreamu sa táto kontrola nedá). Preto po behu hneď commit a push. Zmazanie
denníka je zámerné obídenie, nie omyl.

`run --vault` najprv zapíše otvorenie (zámok, k + počet kľúčov, obdobie a podmienky z hlavičky) a až potom spustí
beh na celom trezore s fill v2 a predvoleným rolovaním. Spadnutý beh trezor nevracia, lebo otvorený je už výberom
nastavenia. `tester.vault` overí, že beh je beh otvorenia (obdobie, značka v poznámke, fill v2, skip-roll nie off,
`--roll-adjust` v režime hypotézy),
že otvorenie je commitnuté, a výsledok zapíše raz (druhé vyhodnotenie sa odmietne).

## Publikovaná hypotéza (§7 T6, od 30. 11. 2026)

Vonkajšia hypotéza s parametrami zo zdroja (článok), bez hľadania na našich dátach. Namiesto trezoru B a roka A
rozhoduje **jeden beh na okne po publikácii**. Hlavička má navyše časť:

```
## Publikovaná hypotéza
- `published_timerange` = 20240601-20260904
- `published_n` = 3
- `published_pf_min` = 1,10
- `published_t_min` = 2,0
- `published_trades_min` = 200
```

- **Hranice** sa smú len sprísniť (PF ≥ 1,10 a t ≥ 2,0 zo smernice); `published_n` aspoň 3 (preklad na náš trh človekom).
- **t** ako 8b (`tester.vault.t_stats`): min(t z R obchodov, t z mesačných súčtov R) pri ≥ 24 mesiacoch, inak HAC.
- **`cli run --hypothesis H --published`** ide v dvoch krokoch: prvé spustenie len otvorí zámok (`vaults.json`
  `published[H]`, raz, token na **jedinú konfiguráciu z registra** — najprv krok 3) a zapíše spálenie trezoru, na
  ktorý okno siaha (B: k + 1 za kľúč); potom **commit a push `vaults.json`**; druhé spustenie toho istého príkazu
  pustí beh (len so zámkom v HEAD) a zapíše `published_result`. Len lokálne, s fill v2 a skip-roll nie off. Okno
  nesmie siahať na C, nesmie mať skoršie `--peek` so spoločným kľúčom a nesmie ho mať iná publikovaná hypotéza
  s tým istým kľúčom alebo konfiguráciou (kópia hypotézy nie je nový test).
- **Po kroku 3** sa pred behom odmietne (`check_run_request` lokálne aj na hube, 47_B D8, 49_A F5–F7), nie až
  pri zápise pokusu:
  - ručný beh inej konfigurácie (parametre, TF, trh);
  - zdroj hľadania (`--source grid` …);
  - 8c na domácom trhu (ETH pre BTC je 8c, nie domáci trh);
  - 8c s inými parametrami než domáca konfigurácia.

  Hub počíta odtlačok konfigurácie svojím kódom, takže musí byť pullnutý. Starší klon bez stratégie môže beh
  publikovanej hypotézy odmietnuť falošne (51_C G5).
- **Výsledok** sa zapíše len z dobehnutého behu s fill v2 a skip-roll nie off; T6 beží raz na hypotézu, preto jeho
  neúspech je ❌ bez ohľadu na to, pre ktorú konfiguráciu sa stav počíta.
- **Stav** (`tester.overfit`): neprešiel → ❌, nebežal → ⏳, prešiel → najviac 🟡; ✅ len trezor C ✅ a podpis.
  Kandidát (krok 4), plató (krok 5) a PBO sa neaplikujú (`na`); ostatné brány platia (krok 1, 3, WF, DSR s N z registra,
  haircut, break-even, Sortino z WF OOS, 8c, krok 9). Stav sa počíta pre jedinú konfiguráciu hypotézy.
- **Walk-forward** publikovanej hypotézy: `tester.walkforward` **bez `--param`**, s `--profile` jej konfigurácie —
  pevná konfigurácia na každom kúsku L, bez reoptimalizácie (`fixed_folds`), brány `wf_gates` tie isté.
- Register pripustí len ručný beh jednej konfigurácie a WF (žiadna mriežka, hyperopt, plató, legacy ani štúdia);
  rok A ani trezor B sa pre ňu nepúšťajú.

## Čo ešte nie je

- Automat `.nightsearch` (glsearch, glhyper, glwr, glrr) na Mac mini zapisuje do registra cez `tester.register.append`.
  Napojenie treba spraviť tam (U6). Z repa vidno len snímku jeho kódu v `docs/audity/2026-11-27-smernica-v2/nightsearch_kod/`.
- Stav je viazaný na konfiguráciu (`config_id` = kľúč, trh, TF, parametre): udalosti `robust`, `vault_run`,
  `vault_result`, `year_a` ho nesú, 8c `params_id`; podpis ✅ neplatí po novom výsledku. Webapp ukáže stav len
  z `_robust` so `source: register`.
- Legacy N: `register legacy-all --write` (história + stav automatu z `.nightsearch/archiv_pred_V2/`, `gl_state.json`
  má ~1 GB) treba pustiť raz a commitnúť spolu so zmrazením `GROUPS` a profilov.
- Počiatočné k v `vaults.json` je spočítané pred tým, ako sa CFD zarátali do trezoru svojho trhu; nový
  `k0 --write` ho môže len zvýšiť (prísnejšie) — pustiť pred prvým otvorením.
