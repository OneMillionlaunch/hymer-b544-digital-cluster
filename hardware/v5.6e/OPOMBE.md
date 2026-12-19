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

## Še odprto pred naročilom (v JLCONE)
- v JLCONE 20. 12. preverjeno s seznamom delov prejšnje različice (z MPU-6050): vseh 48 vrst delov na zalogi, številke se ujemajo;
  LIS3DHTR (C15134) na zalogi 341 kosov. S končnim seznamom (LIS3DHTR) plošča še ni bila naložena.
- odtis in zasuk čipa U30 v predogledu postavitve JLCONE (nožica 1 levo zgoraj, kot na sliki `Hymer_V5.6f_tipalo_nagiba.png`);
  odtis je narisan po razporedu 5 + 3 + 5 + 3 blazinic, mere blazinic niso primerjane z odtisom v knjižnici JLCPCB
- pri vrsticah sponk KF301 in letvic JLCONE sam ne označi kljukice (opozorilo »multiple types«): treba jih je označiti ročno
- držalo ploščate varovalke (še ni na plošči): LCSC C142933 (178.6764.0001, 30 A), na zalogi 6601 kosov; odtis je treba narisati po podatkovnem listu
- smer osi čipa: nastavi se v programu na Pi-ju (`nastavitve.json`, "nagib"), ko bo plošča na mizi
