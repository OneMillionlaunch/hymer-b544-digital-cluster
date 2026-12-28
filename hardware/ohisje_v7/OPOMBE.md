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

## Lega okvirjev vtičev (popravljeno 28. 12.)

Okvirja K2+K1 in K4+K3 **stojita na jezičkih tiskanine**, ne zadaj v pokrovu, kot je bilo narisano v 3D pregledu od 23. 12.:
jeziček gre skozi režo 1,8 mm v osnovni steni okvirja (25 mm za K1, 30 mm za ostale), žep okvirja je odprt navzdol, vtič pride od spodaj.
V merah ohišja: višina 11,4–26,4 mm (vrh okvirja se nasloni na notranjo steno pokrova), globina 14,3–27,9 mm (stran z deli), po dolžini kot jezički.
Okvirja sta nespremenjena. Preverjeno s programom: okvirja se ne prekrivata s tiskanino, deli, ploščo ali pokrovom; do tiskanine 0,1 mm.

Še ni preizkušeno s pravimi vtiči: da okvir pride na stran z deli, je sklep iz oblike okvirja (le tako se reži ujemata z jezičkoma K1 in K2).
