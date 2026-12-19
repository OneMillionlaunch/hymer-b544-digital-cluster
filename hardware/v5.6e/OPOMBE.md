# Glavna plošča – V5.6f (20. 12. 2026)

Datoteke za naročilo: `Hymer_V5.6f_Gerber.zip`, `Hymer_V5.6f_BOM.csv`, `Hymer_V5.6f_CPL.csv`. Načrt: `design_v56e.py` (ime datoteke je ostalo).

## Kaj je novo glede na V5.6e
- **Tipalo nagiba MPU-6050 kot čip na plošči** (U30, QFN-24, LCSC C24112) s kondenzatorji C35–C38. Modula na kablu ni več treba.
  Srednja ploskev čipa po navodilu proizvajalca ni prispajkana (blazinice zanjo ni).
- **Dvižna upora vodila I2C** R91, R92 (4,7 kΩ na 3,3 V). Na V5.6e jih ni bilo: dokler sta bila ADS1115 in MPU6050 modula, sta
  imela svoje; odkar sta čipa, bi vodilo brez priklopljenega modula AS5600 viselo samo na notranjih uporih ESP32.
- Tipalo svetlobe ni več predvideno (dan/noč po soncu iz GPS-a). Priključki SENZOR 1–3 ostanejo (tipalo hitrosti, rezerva).

## Preverjeno
- povezovanje: 0 nepovezanih, 161 omrežij; pravila razmikov: 0 kršitev, najmanjši razmik 0,152 mm
- poročilo »tuje sledi preblizu blazinic« v `preveri.py` je pri okroglih blazinicah sponk lažno (šteje jih kot pravokotnike);
  prava najmanjša razdalja sled–blazinica sponke je 0,21 mm

## Še odprto pred naročilom (v JLCONE)
- zaloga in številka LCSC za MPU-6050 (C24112) in kondenzator 2,2 nF (C36, vpisano C28260 – ni preverjeno)
- zasuk čipa U30 v predogledu postavitve (nožica 1 mora biti levo zgoraj, gledano kot na sliki `Hymer_V5.6f_tipalo_nagiba.png`)
- držalo ploščate varovalke (še ni na plošči)
- smer osi čipa: nastavi se v programu na Pi-ju (`nastavitve.json`, "nagib"), ko bo plošča na mizi
