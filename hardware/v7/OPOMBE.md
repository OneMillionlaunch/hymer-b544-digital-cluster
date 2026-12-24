# Glavna plošča – V7 s Compute Module 5 (v delu, začeto 24. 12. 2026)

V7 = isto vezje kot V6 (21 kanalov, ESP32, napajanje, senzorji, sponke, jezički K1–K4), le da je namesto
priključka za Raspberry Pi 5 na plošči neposredno **Raspberry Pi Compute Module 5** (CM5).
V6 ostane nespremenjena – naročiti se da eno ali drugo.

## Stanje
- [x] Izvorni opis vezja V5.6f najden v zgodovini repozitorija (`hardware/v5.6e/design_v56e.py`, commit 92926cf) in shranjen kot
      `vezje_v56f_izvor.py`: 209 delov, 816 blazinic, 160 povezav. Spremembi V5.6g (luknje za vijake) in V6 (Grove namesto JS3) se dodata.
- [x] Povezave Pi ↔ plošča (letvica JP1): 5 V, GND, UART (GPIO14/15), gumb (GPIO17/27/22/23), nalaganje ESP32 (GPIO5/6).
      Na CM5 gredo iste nožice GPIO, zato programska oprema ostane enaka.
- [x] Orodja: KiCad 7 (pcbnew Python).
- [x] Razpored nožic CM5 (`cm5_nozice.json`, A = nožice 1–100, B = 101–200) in odtisi konektorjev Hirose DF40 (3,0 mm),
      HDMI, baterije za uro in tipke iz odprtega projekta Dominik-Workshop/moducard-cm5-module (licenca MIT).
      Navzkrižno preverjeno s projektom AsadImranRafique/CM5-Carrier-Board-Rev2 (Apache-2.0): vse skupne nožice se ujemajo,
      razlike so le nove nožice CM5 (USB3, ventilator, VBAT, PWR_BUT, CC1/CC2).
- [ ] Preveriti še z uradnim podatkovnim listom CM5 (datasheets.raspberrypi.com) in z uradnimi načrti CM5 IO Board.
- [x] Gradnik `gradi_v7.py` (KiCad 7, pcbnew): obris (zgornji rob 70,62 → 80,92 mm, izrez med ušesoma zapolnjen), vsi deli V6 z enakimi
      blazinicami, kanali v dveh vrstah, ESP32 z anteno na spodnjem robu med K2 in K3, CM5 desno (konektorja, 4 luknje M2.5),
      HDMI Molex 2086581001 (C916313) na zgornjem robu, USB-C HRO TYPE-C-31-M-12 (C165948) desno, tipka BOOT, lučka ACT, zapore pod antenama.
      Slika: `razpored_osnutek.png`.
- [ ] Manjka: dvojni USB-A, priključka za ventilator in baterijo ure (čakam odtise JLC/EasyEDA in načrte CM5 IO Board).
- [ ] Vezje CM5: napajanje 5 V/5 A, HDMI0, USB 2.0 (GPS, kamera, nalaganje sistema na eMMC – rpiboot), baterija za uro, hlajenje.
- [ ] Razpored in povezave (4 plasti, HDMI 100 Ω), DRC, Gerber/BOM/CPL za JLCPCB, pregled zaloge pri JLC.
- [ ] Ohišje za V7 (ni več ločenega Pi-ja).

## Licence prevzetih odtisov
Odtisi v `lib/V7.pretty` izvirajo iz https://github.com/Dominik-Workshop/moducard-cm5-module (MIT License, © Dominik Workshop).
