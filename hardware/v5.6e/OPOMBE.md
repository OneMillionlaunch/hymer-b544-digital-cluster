# Glavna plošča – V5.6f (20. 12. 2026)

Datoteke za naročilo: `Hymer_V5.6f_Gerber.zip`, `Hymer_V5.6f_BOM.csv`, `Hymer_V5.6f_CPL.csv`. Načrt: `design_v56e.py` (ime datoteke je ostalo).

## Kaj je novo glede na V5.6e
- **Tipalo nagiba LIS3DHTR kot čip na plošči** (U30, LGA-16 3 × 3 mm, LCSC C15134, I2C naslov 0x19) s kondenzatorjema C37, C38.
  Modula na kablu ni več treba. Najprej je bil narisan MPU-6050 (C24112), a je pri JLCPCB 20. 12. 2026 stal 21,5 $ na kos;
  LIS3DHTR stane 2,2 $ (zaloga 341). Načrt z MPU-6050 je shranjen samo lokalno (`design_mpu6050.py`).
- **Dvižna upora vodila I2C** R91, R92 (4,7 kΩ na 3,3 V). Na V5.6e jih ni bilo: dokler sta bila ADS1115 in MPU6050 modula, sta
  imela svoje; odkar sta čipa, bi vodilo brez priklopljenega modula AS5600 viselo samo na notranjih uporih ESP32.
- Tipalo svetlobe ni več predvideno (dan/noč po soncu iz GPS-a). Priključki SENZOR 1–3 ostanejo (tipalo hitrosti, rezerva).

## Preverjeno
- povezovanje: 0 nepovezanih, 161 omrežij; pravila razmikov: 0 kršitev, najmanjši razmik 0,152 mm
- poročilo »tuje sledi preblizu blazinic« v `preveri.py` je pri okroglih blazinicah sponk lažno (šteje jih kot pravokotnike);
  prava najmanjša razdalja sled–blazinica sponke je 0,21 mm

## Popravki 20. 12. (po pregledu postavitve v JLCONE)
- **Priključek JDIN (ploščati kabel 2×7):** vrsti blazinic sta zamenjani (blazinica 1 je zdaj levo spodaj, ob zarezi ohišja).
  Prej je bil odtis zrcalen glede na ploščo 1DIN in bi kabel 1 : 1 zamenjal pare (L1↔L2, L3↔L4, LW↔ENA, ENB↔ENS, WAKE↔GND).
  Plošča je na novo povezana: 0 neuspelih, 0 kršitev, najmanjši razmik 0,152 mm, 159 omrežij povezanih.
- **Sponke KF301:** zasuk v datoteki postavitve obrnjen za 180° (prej je odprtina za žico gledala v notranjost plošče).
  Enako popravljeno na plošči ZADAJ V1. V nagnjenem 3D pogledu JLCONE odprtine zdaj gledajo proti robu.

- **Piskač na plošči (BZ1):** aktiven piskač 5 V TMB12A05 (C781860, premer 12 mm, razmik nožic 7,6 mm) ob U23.
  Plus na +5 V, minus na izhod BUZO (ULN2003, nožica 10), vzporedno s sponko PISK. Plošča na novo povezana:
  0 neuspelih, 0 kršitev, 159 omrežij povezanih. V predogledu JLCONE je oznaka + modela na strani blazinice +5 V.
  Napis PI nad optičnim sklopnikom je delno pod robom piskača.

## Stanje v JLCONE (20. 12.)
- plošča je v košarici s končnimi datotekami: 5 plošč, vseh 5 sestavljenih (količino je v košarici nastavil Daniel), ENIG, Standard PCBA, zgornja stran;
  48 vrst delov, vse na zalogi; vrstice KF301 in letvic je treba označiti ročno
- v predogledu preverjeno: U30 (nožica 1 levo zgoraj), D1, D2, D3, DZ1, C19/C20, Q1, U24, U25, U28, optični sklopniki
- ni preverjeno od blizu: D11–D16, lučke LD71–73, usmeritev priključkov JST XH (pri teh velja napis na plošči);
  mere blazinic U30 niso primerjane z odtisom v knjižnici JLCPCB
- zareza priključka JDIN je v predogledu spodaj na obeh ploščah (glavni in 1DIN); razpored nožic glede na zarezo
  je vzet po običajnem pravilu za te priključke, s podatkovnim listom dela C11215 ni bil primerjan
- držalo ploščate varovalke ni na plošči (ni zanesljivih mer odtisa): varovalka gre v držalo na žici +30
- smer osi čipa nagiba se nastavi v programu na Pi-ju (`nastavitve.json`, "nagib"), ko bo plošča na mizi
