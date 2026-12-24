# Ohišje (varianta B) za ploščo V7 s CM5 – 24. 12. 2026

Osnova je varianta B (sprednji del, plošča, zadnji pokrov, vratca, okvirja K2+K1 in K4+K3). Za V7 sta spremenjena le dva kosa:

- **Plošča (kos 2)** – `Hymer_ohisje_V7_plosca.stl`
  - odstranjena zgornja visoka stebra pri x 14,4 in 59,4 / y 88,4 (V7 je 10,3 mm višja in bi ju zadela),
  - dodan nosilni steber Ø7,2 z luknjo 2,4 za šesto luknjo plošče V7 (3,2; 77,0 v načrtu plošče).
  - Spodnja dva visoka stebra ostaneta.
- **Zadnji pokrov** – `Hymer_ohisje_V7_zadnji_pokrov.stl`
  - vse spremembe z 23. 12. (zapora nad K1–K4, zavoj pri K1, premaknjeni luknji za pletenico),
  - obstoječa luknja Ø24 nad HDMI podaljšana v režo 48 × 24 mm, ki sega tudi nad dvojni USB-A (GPS, kamera).

Ostali kosi (sprednji del, vratca, okvirja) so enaki kot za V6. Vratca za SD pri V7 niso potrebna (CM5 ima eMMC), lahko ostanejo zaprta.

Preverjeno s programom: nobeden od delov plošče V7 (tudi CM5 in USB-A, 15,6 mm) ne zadene plošče ali pokrova; nad ploščo je do pokrova ~32 mm.

Kabli: od roba plošče do zgornje stene je le ~30 mm, zato ravni vtiči HDMI in USB-A ne gredo. Potrebni so **kotni (90°) kabli,
zaviti nazaj** (proti zadnji steni), da gre kabel skozi režo v pokrovu. HDMI na plošči je navaden (HDMI-A), ne mikro.
USB-C na desnem robu je samo za nalaganje sistema – dostopen, ko je pokrov snet.
