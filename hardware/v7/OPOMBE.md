# Glavna plošča – V7 s Compute Module 5 (24. 12. 2026)

V7 = isto vezje kot V6 (21 kanalov, ESP32, napajanje, senzorji, sponke, jezički K1–K4), le da je namesto
priključka za Raspberry Pi 5 na plošči neposredno **Raspberry Pi Compute Module 5** (CM5).
V6 ostane nespremenjena – naročiti se da eno ali drugo.

## Stanje
- [x] Izvorni opis vezja V5.6f obnovljen iz zgodovine repozitorija (`vezje_v56f_izvor.py`, commit 92926cf); dodani V5.6g (luknje) in V6 (Grove JG1).
- [x] Razpored nožic CM5 preverjen z uradnim podatkovnim listom (RP-008180-DS-9): vseh 200 nožic se ujema; na plošči
      51/51 GND, 6× 5 V, HDMI0, USB, GPIO in ostale nožice preverjene s programom.
- [x] Povezave Pi ↔ plošča ostanejo iste GPIO (UART 14/15, gumb 17/27/22/23, nalaganje ESP32 5/6) – programska oprema ostane enaka.
- [x] Gradnik `gradi_v7.py`: obris (zgornji rob 80,92 mm), CM5 (2× Amphenol 10164227-1001A1RLF, C6782225), HDMI Molex 2086581001 (C916313),
      dvojni USB-A (C456021) z ESD USBLC6-2SC6 in varovalkama 1,1 A, USB-C za nalaganje sistema (C165948), tipka BOOT, lučka ACT,
      priključek za ventilator (JST SH 4P, C160404) in baterijo ure (JST SH 2P, C160402).
- [x] Povezave: 4 plasti (zunanji sloji signali, In1 = GND, In2 = 5 V), vse povezave narejene, **DRC: 0 napak na bakru, 0 nepovezanih**.
      Ostala opozorila so le napisi (napis čez blazinico/rob – JLC jih sam obreže) in manjkajoča knjižnica odtisov (ni pomembno za izdelavo).
- [x] Izvoz za JLCPCB v `jlc/`: `Hymer_V7_Gerber.zip` (4 sloji + vrtine), `Hymer_V7_BOM.csv` (60 vrstic), `Hymer_V7_CPL.csv` (226 delov).
- [ ] Pred naročilom preveriti v predogledu JLC: zasuk delov iz knjižnic KiCad (HDMI J22, JST J32/J33, USBLC6 U201/U202, konektorja CM5 J20/J21).
- [ ] Ohišje za V7 (ni več ločenega Pi-ja, plošča je višja).

## Pravila izdelave (JLC 4-slojna, 1,6 mm)
- Najmanjši vod in razmik 0,1 mm (JLC: 0,09 mm), via 0,52/0,3 mm in 0,6/0,3 mm (brez doplačila za drobne vije), napajalni vodi 0,6 mm, rob ≥ 0,3 mm.
- HDMI: kratki vodi (~15 mm) 0,1 mm nad ploskvijo GND, brez nadzorovane impedance – za 1080p pri tej dolžini dovolj.

## Kaj ni preverjeno / opozorila
- **Ventilator (J32)**: vrstni red 1 = 5 V, 2 = PWM, 3 = GND, 4 = TACH povzet po opisu priključka na Pi 5 (raspberry.tips);
  podatkovni list CM5 IO pravi le »enak kot Raspberry Pi 5«. Uradne sheme nisem dobil.
- **Baterija ure (J33)**: vrstni red 1 = VBAT, 2 = GND **ni preverjen** (uradne sheme ni). Pred uporabo baterije preveri polarnost kabla.
  CM5 baterije privzeto ne polni (polnjenje se vklopi v config.txt).
- 5 V za CM5 gre skozi vije 0,3 mm iz ploskve In2 – za običajno porabo dovolj, pri največji (5 A) na meji.
- Pod modulom ESP32 tečejo vodi (pokriti z masko) – kot že na V6; spodnja blazinica GND modula ni uporabljena.

## Kako je narejeno (orodja v `orodja/`)
1. `gradi_v7.py` → plošča brez povezav; 2. `razvod.py` (vije GND/5 V), `pripravi_povezave.py`, `popravi_dsn.py` → Freerouting 1.9;
3. `uvozi_ses.py` (uvoz poti), `dousmeri.py` (lasten usmerjevalnik za preostale povezave), `ripup.py`/`ripnet.py` (ponovno usmerjanje);
4. `drc.py` (preverjanje), `izvoz_jlc.py` (Gerber, BOM, CPL).

## Licence prevzetih odtisov
Odtisi v `lib/V7.pretty` izvirajo iz https://github.com/Dominik-Workshop/moducard-cm5-module (MIT License, © Dominik Workshop).

## 28. 12. 2026: lučka za rezervo goriva na 1-DIN plošči
- JDIN nožica 14: GND -> DL5. Nova dioda D17 (SS14, C2480) med DL5 in K2/6, enako kot olje (D14); lučka dela brez Pi-ja. Druge povezave so nespremenjene.
- Sodi skupaj s ploščo 1-DIN **V2**. DRC: 0 napak na bakru, 0 nepovezanih.

## 28. 12. 2026: VRNJENI KONTAKTI NA JEZIČKIH K1–K4
- V vseh prejšnjih datotekah V7 (24. 12. in dopoldne 28. 12.) so na jezičkih manjkale kontaktne ploščice – ostale so le luknjice. **Teh datotek ne naročati.**
- Vrnjenih 23 ploščic 3,0 x 11,4 mm na obeh straneh, enako kot V5.6/V6 (primerjano z Gerberji V6). Notranji ploskvi umaknjeni iz jezičkov.
- Na novo speljani K1/5, K3/3 (+15), K3/5, K4/2. DRC: 0 napak na bakru, 0 nepovezanih.
- Primerjava odprtin maske V6 : V7 ne kaže drugih manjkajočih ploščic.
- Predogled pri JLCPCB (28. 12.): v CPL popravljen zasuk J22 (HDMI) na 180 ter U201 in U202 na 270; po popravku sedijo prav. J30–J33, D17, D201 in LD74 so pravilni.
- C15134 (LIS3DHTR, nagib): pri JLC na zalogi 1 kos, za 2 plošči sta potrebna 2. LIS3DSH ni neposredna zamenjava (nožice 13, 15, 16 in program).
