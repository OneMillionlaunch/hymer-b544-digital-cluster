# Ohišje (varianta B) za ploščo V7 s CM5 – 24. 12. 2026

Osnova je varianta B (sprednji del, plošča, zadnji pokrov, vratca, okvirja K2+K1 in K4+K3). Za V7 sta spremenjena le dva kosa:

- **Plošča (kos 2)** – `Hymer_ohisje_V7_plosca.stl`
  - odstranjena zgornja visoka stebra pri x 14,4 in 59,4 / y 88,4 (V7 je 10,3 mm višja in bi ju zadela),
  - dodan nosilni steber Ø7,2 z luknjo 2,4 za šesto luknjo plošče V7 (3,2; 77,0 v načrtu plošče).
  - Spodnja dva visoka stebra ostaneta.
- **Zadnji pokrov** – `Hymer_ohisje_V7_zadnji_pokrov.stl`
  - premaknjeni luknji za pletenico (23. 12.),
  - **28. 12.: zapora nad K1–K4 in zavoj pri K1 sta odstranjena** – stala sta točno tam, kjer pridejo vtiči od spodaj na jezičke,
  - obstoječa luknja Ø24 nad HDMI podaljšana v režo 48 × 24 mm, ki sega tudi nad dvojni USB-A (GPS, kamera).

Ostali kosi (sprednji del, vratca, okvirja) so enaki kot za V6. Vratca za SD pri V7 niso potrebna (CM5 ima eMMC), lahko ostanejo zaprta.

Preverjeno s programom: nobeden od delov plošče V7 (tudi CM5 in USB-A, 15,6 mm) ne zadene plošče ali pokrova; nad ploščo je do pokrova ~32 mm.

Kabli: od roba plošče do zgornje stene je le ~30 mm, zato ravni vtiči HDMI in USB-A ne gredo. Potrebni so **kotni (90°) kabli,
zaviti nazaj** (proti zadnji steni), da gre kabel skozi režo v pokrovu. HDMI na plošči je navaden (HDMI-A), ne mikro.
USB-C na desnem robu je samo za nalaganje sistema – dostopen, ko je pokrov snet.

## Okvirja vtičev in pritrditev na pokrov (28. 12., zadnje stanje)

Okvirja sta natanko preverjena v12 (glej `hardware/okvirja_vticev/`); različica z 22. 12. je bila zrcalna.
Lega v ohišju: reža okvirja na jezičku (globina 14,1–16,3 mm), prečka proti motorju (do 27,7 mm), ustje dol;
višina 13,47–27,47 mm, da jeziček sega 10 mm v žep.

Pritrditev (brez vijakov in lepila):
- okvirja imata zunaj žepov po dva krajna bloka in tri T-utore (na ravni strani),
- zadnji pokrov ima nad njima strop (y 27,6–29,2), naslon za hrbet pod 45° in šest T-vodil (po tri na par), ki tečejo po globini,
- okvir se s sprednje strani potisne na vodila do naslona; zadnji 3 mm vodil so tesnejši, da ostane na mestu,
- pokrov z okvirjema gre nato na ploščo s tiskanino: jezički sedejo v reže, tiskanina okvirja zapre spredaj.

Sile: potisk vtiča gor prevzame strop, izvlek dol T-vodila (rob 1 mm na stran), vzdolžno vodila in bloki.
Preverjeno s programom: brez prekrivanja; okvir–jeziček 0,29 mm, strop–deli na tiskanini 0,77 mm, strop–tiskanina 0,6 mm.
Ni še natisnjeno: zračnost vodil 0,2 mm na stran je prva ocena za PETG.

## 28. 12. (2) – čelni steni ob okvirjih
- Levo od K1: stena x 102,4–103,2, y 12,9–29,2, od hrbta pokrova do 0,6 mm pred tiskanino; zapre pogled na tiskanino in priveže strop na hrbet. Spodaj se konča nad stebričkom plošče; 0,43 mm od dela na tiskanini.
- Desno od K4: stena x 300,9–301,7 od dna do stropa, strop podaljšan do stranske stene.
- Ni še natisnjeno.

## 28. 12. (3) – pregled pred tiskom
- Sprednji del: nov `Hymer_ohisje_V7_sprednji_del.stl`. Spodnje krilo ob K1–K4 skrajšano z 18,2 na 10 mm; levo rebro pri ušesu (y 56–75) izrezano v debelini ušesa plošče (z 0–2,7), ker je segalo 1,1 mm v ploščo.
- Ostane: stebrički plošče (vrh 48,15) so 0,25 mm višji od notranje ploskve pokrova (47,9).
- Komplet za tisk: `Hymer_V7_ohisje_za_tisk.zip`.
