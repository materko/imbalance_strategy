# 15 — Sériová závislosť výsledkov reálnych hypotéz na vývojových dátach L (15. 12. 2026)

**Stav:**
- Hotové, schválené 15. 12. 2026 (bod 5), len čítanie.
- Trezor (B), rok A ani C sa nepoužili. Nič sa neladilo, register ani stratégie sa nezmenili.
- Obchody sa prepočítali v pamäti tým istým emulátorom ako automat (fill v2, riziko testu, skip-roll auto) a uložili
  len do `tester/calibration_work/ldiag/` (mimo gitu, mimo histórie behov).

**Súbory:** skript [15_l_diag.py](15_l_diag.py), tabuľky [15_L_DIAG_report.md](15_L_DIAG_report.md), čísla po
hypotézach [15_l_diag.json](15_l_diag.json).

**Cieľ:** zistiť, nakoľko syntetické scenáre E1 (mk10, mk30) a E2-AC zodpovedajú reálnym vývojovým výsledkom.

## 1. Čo sa meralo a pokrytie

- **Konfigurácia:** pre každú hypotézu **východisková konfigurácia kroku 3** (profil ZÁKLAD) so stredom mriežky TF
  z hlavičky, na celom L svojho trhu.
- **Prečo nie kandidát kroku 4:** jeho parametre (centrum plató) sa z registra spätne určiť nedajú. Vlastnosti radu
  výsledkov sú vlastnosťou stratégie, trhu a TF viac než presných parametrov, ale je to **obmedzenie** (§ 4).
- **Pokrytie:**
  - 1 007 hypotéz v registri;
  - 111 bez profilu kroku 3 (legacy záznamy a štúdie);
  - 4 chyby prepočtu: EOD kópie `…eod-k17` a `noa-clanok`;
  - 62 pod 30 obchodov na L (závislosť sa nepočíta);
  - **analyzovaných 830 hypotéz, 159 kľúčov stratégií**, vrátane zamietnutých.
- **Podľa dosiahnutého kroku:**

  | krok | hypotéz |
  |---|---|
  | krok 4 neprešiel | 49 |
  | plató neprešlo | 312 |
  | plató prešlo, WF neprešiel | 469 |
  | WF prešiel alebo trezor | 0 v analyzovanej vzorke |

## 2. Hlavné zistenia

**1. Sériová závislosť podpísaného PnL je pri typickej hypotéze slabá, hlavne šum odhadu.**
- Medián ρ₁ je −0,004; p5 je −0,10, p95 0,08, p99 0,15.
- Smerodajná odchýlka ρ₁ pri nezávislosti je ≈ 1/√n, medián 0,043. Rozptyl pozorovaných ρ₁ je rovnaký ako
  priemerné 1/n, takže skutočný rozptyl ρ₁ medzi hypotézami po odpočítaní šumu je ≈ 0.
- Pri hypotézach s ≥ 1 000 obchodmi je skutočná smerodajná odchýlka ≈ 0,02 a priemer +0,008.
- Záporný stred pri malom n (−0,02 pri n < 300) zodpovedá známemu skresleniu odhadu ρ̂ ≈ −1/n.

**2. Malá skupina má preukázateľnú kladnú závislosť.**
- **Po BH (FDR 5 %) cez 830 testov ρ₁ je 18 hypotéz, všetky kladné:** ρ₁ 0,03–0,28, medián ≈ 0,09.
- Sú to takmer výlučne krátke TF (1m 7, 5m 7, 15m 3, 1h 1). Najčastejšie stratégie `m2`, `aosorb` a `ema821`.
  13 z 18 prešlo plató.
- Ljung–Box Q(10) zamietol 82 z 830 hypotéz (≈ 42 by sa čakalo pri nezávislosti), po BH 44.
  - Ljung–Box pri ťažkých chvostoch (medián nadbytočnej špicatosti 8, p95 115) je liberálny, preto je to horná
    hranica.
  - Pri 1m ho zamietlo 10 z 26 hypotéz.

**3. Závislosť volatility je silnejšia než závislosť znamienka.**
- ρ₁ |PnL|: p95 0,15, p99 0,25.
- 12,5 % hypotéz má z > 1,96 (čakaných 2,5 %). Skutočná smerodajná odchýlka ρ₁ |PnL| po odpočítaní šumu je ≈ 0,04.
- ρ₁ výsledku podeleného kĺzavou smerodajnou odchýlkou (očistené od volatility) má rovnaký stred ako surové ρ₁
  (medián 0,001, p95 0,10). Kladná závislosť podpísaného PnL teda nie je len prejav volatility.
- Znamienka (výhra/strata) majú ρ₁ podobné PnL: medián −0,006, p95 0,08.

**4. Zhlukovanie strát je mierne.**
- P(strata | strata) − P(strata): medián −0,002, p95 +0,03.
- Najdlhšia séria strát je pri p95 1,6× a pri p99 2,1× dlhšia, než by sa čakalo pri nezávislosti.
- Runs test: medián z +0,09, p5 −1,85.

**5. Efektívny počet obchodov sa pri typickej hypotéze neznižuje.**
- n_eff / n: medián 1,00, Q1 0,92, **p5 0,68**.
- V dennom rade: p5 0,62.
- Najnižší n_eff / n majú 1m (p5 0,28), 5m (0,50) a 15m (0,52), pri 1h je p5 0,81 a pri 4h 0,77.

**6. Prekrývanie a spoločné dni.**
- Emulátor drží jednu pozíciu naraz, takže sa obchody neprekrývajú (podiel 0).
- **Spoločný obchodný deň** má medián 18 % obchodov, Q3 59 %.
- **Overnight** je podľa TF:

  | TF | podiel overnight (medián) | dĺžka držania (medián) |
  |---|---|---|
  | 1m | 0 % | 2,5 min |
  | 5m | 0,4 % | 30 min |
  | 15m | 0,1 % | 29 min |
  | 1h | 12 % | 115 min |
  | 4h | 56 % | 8,3 h |

  Denný rad má podobnú závislosť ako rad obchodov (ρ₁ denného PnL: medián −0,008, p95 0,09).

**7. Podľa trhu a typu.**
- ES má najvyšší stred (medián ρ₁ +0,005, 22 z 135 LB) a najnižší p5 n_eff / n (0,33).
- MNQ a MYM sú mierne záporné (medián −0,017 a −0,012).
- Skalpovacie stratégie majú vyššiu závislosť (medián 0,008, p5 n_eff / n 0,33) než trendové (−0,007, 0,73).

## 3. Porovnanie so syntetickými scenármi

| scenár | ρ₁ obchodov | n_eff / n | koľko reálnych hypotéz je takých alebo horších |
|---|---|---|---|
| nezávislý (b15 E1, svet E2) | 0 | ≈ 0,95 | typická hypotéza |
| `ac_weak` (E2-AC) | ≈ 0,05 | ≈ 0,68 | ρ₁ ≥ 0,05: 12,7 % pozorovaných (z toho väčšina šum); n_eff / n ≤ 0,68: ≈ 5 % |
| `ac_cluster` (E2-AC) | ≈ 0,06, pomalý pokles | ≈ 0,45 | perzistentná závislosť na úrovni horného chvosta (ρ₅, ρ₁₀ p95 ≈ 0,08) |
| mk10 E1 / `ac_mid` | ≈ 0,10 | ≈ 0,39 | ρ₁ ≥ 0,10: 3,5 % pozorovaných; skutočne len časť z 18 preukázaných (1m, 5m) |
| mk30 E1 / `ac_strong` | ≈ 0,30 | ≈ 0,16 | žiadna (max 0,28) — **záťažový** scenár |
| `ac_vol` | ≈ 0,10; ρ₁ \|PnL\| ≈ 0,28 | ≈ 0,43 | ρ₁ \|PnL\| ≥ 0,25: ≈ 1 % |

**Záver pre E1 a E2-AC:**
- Prekročenie nominálnej hladiny 2,8–29× z E1 sa týka svetov mk10 a mk30.
- Úroveň mk10 má len malá menšina reálnych hypotéz, prevažne na 1m–15m. Úroveň mk30 nemá žiadna.
- Pre typickú hypotézu je nezávislá rodina realistická.
- **Prakticky relevantné je to pre krátke TF a skalpovacie stratégie.** Budúci výskum ([14](14_DLHODOBY_PLAN.md))
  povoľuje TF od 2m, takže to treba riešiť (E1H, [19](19_NAVRH_E1R_E1H.md)).
- Parametre E2-AC sa podľa týchto výsledkov upravili pred spustením a sú zdokumentované v
  [16](16_METODIKA_E2.md) § 7.

## 4. Obmedzenia a možné skreslenie

- **Východisko namiesto kandidáta.** Kandidát kroku 4 je vybraný na L. Výber môže preferovať konfigurácie
  s priaznivou sériou, takže závislosť kandidátov môže byť mierne iná, smer neznámy.
- **Výber hypotéz.** Register obsahuje len hypotézy, ktoré niekto zadal: AOS katalóg, legacy kópie (`…eod`,
  `…btc`, `…eur`) a rovnaké stratégie na viacerých trhoch a TF. 830 hypotéz zodpovedá len 159 kľúčom stratégií,
  hodnoty nie sú nezávislé. Tabuľka „jedna hodnota na kľúč“ v reporte to koriguje; zhoduje sa so súhrnom (medián
  ρ₁ −0,003, p95 0,07).
- **Chýbajúce dáta.**
  - 111 hypotéz bez profilu, 4 chyby a 62 s < 30 obchodmi. Vypadávajú najmä legacy štúdie a veľmi zriedkavé
    stratégie (< 25 obchodov za rok), pri ktorých sa závislosť z L odhadnúť nedá.
  - Analyzovaná vzorka žiadnu hypotézu, ktorá prešla WF alebo trezorom, nemá. Tie boli legacy alebo bez profilu
    kroku 3.
- **Viacnásobné testovanie.** Vyše 830 testov: hlási sa BH (FDR 5 %) a pomer k čakanému počtu zamietnutí.
  Jednotlivé p-hodnoty sa nevykladajú.
- **Predpoklady testov.**
  - Ljung–Box predpokladá konečný rozptyl a stacionaritu. Pri ťažkých chvostoch a meniacej sa volatilite je
    liberálny.
  - z = ρ̂·√n predpokladá nezávislosť pod nulou a má skreslenie ≈ −1/n.
- **Len L.** Závislosť v trezore a v čase sa môže líšiť.
