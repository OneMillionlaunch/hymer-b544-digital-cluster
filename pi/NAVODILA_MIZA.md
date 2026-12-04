# Hymer števec na mizi – Raspberry Pi 5 + ESP32

Cilj: števec teče na Pi-ju, ESP32 pošilja simulirano vožnjo po USB kablu.
V avto še ni treba ničesar priklopiti.

## Kaj potrebuješ
- Raspberry Pi 5 in **uradni napajalnik 5 V / 5 A** (USB-C). Šibkejši povzroča zamrzovanje.
- Kartica microSD (vsaj 32 GB).
- Zaslon s HDMI (TOVIS ali katerikoli drug) in kabel micro-HDMI → HDMI. Uporabi priključek HDMI0, tisti ob napajanju.
- Tipkovnica in miška (samo za namestitev).
- ESP32 in **podatkovni** USB kabel. Kabli samo za polnjenje ne delujejo.

## 1. Sistem na kartico (na računalniku)
1. Namesti **Raspberry Pi Imager** (raspberrypi.com/software).
2. Izberi Raspberry Pi 5 → **Raspberry Pi OS (64-bit)** z namizjem → svojo kartico.
3. V nastavitvah vpiši uporabniško ime in geslo ter Wi-Fi (domači ali dostopna točka telefona). Vklopi SSH.
4. Zapiši kartico, jo vstavi v Pi in ga vklopi. Prvi zagon traja nekaj minut.

## 2. Najprej posodobi strežnik
V **Smer → Števec → Posodobitev števca** naloži `Hymer_Smart_Cockpit_V10_5.html`.
Pi ob vsakem zagonu prevzame različico s strežnika. Če bi tam ostala starejša, bi zamenjala tisto iz kompleta.

## 3. Namestitev na Pi (en ukaz)
1. Mapo `hymer-pi` iz kompleta prenesi na Pi (USB ključ) v domačo mapo.
2. Odpri Terminal in vpiši:
   ```
   cd ~/hymer-pi
   bash namesti.sh
   sudo reboot
   ```
3. Po zagonu se števec odpre sam čez cel zaslon. Ker ESP32 še ni priklopljen, piše **NI PODATKOV SENZORJEV**. To je pravilno.

Skripta sama:
- namesti potrebne programe;
- nastavi most do ESP32 in samodejni zagon števca;
- nastavi samodejno prijavo in izklopi ugašanje zaslona;
- vklopi strojni nadzornik, ki ob zamrznitvi Pi znova zažene.

Nadzor kontakta (GPIO 17) je **izklopljen**, dokler ga ne ožičiš. Sicer bi se Pi na mizi brez signala kontakta po 30 s ugasnil.

## 4. Program na ESP32 (na računalniku)
1. Namesti **Arduino IDE**. Nato v *Boards Manager* namesti »esp32 by Espressif Systems«.
2. Odpri `esp32/hymer_esp32/hymer_esp32.ino`.
3. Izberi Tools → Board → **ESP32 Dev Module** in vrata COM svoje plošče.
4. Klikni Upload. Če se nalaganje ustavi pri »Connecting…«, drži gumb **BOOT** na plošči, dokler se ne začne.
5. Preverjanje: Tools → Serial Monitor, hitrost 115200. Vsako desetinko sekunde mora priti ena vrstica `{"speed":…}`.

## 5. Skupaj
ESP32 vtakni v USB na Pi-ju. V nekaj sekundah:
- se napis spremeni v **ŽIVI PODATKI** in kazalca se premikata;
- krog traja 2 minuti: zagon motorja, speljevanje do 90 km/h, desni smernik, zaviranje z levim smernikom, ustavitev;
- ob smerniku se odpre okno kamere na tisti strani. Brez priklopljene kamere je okno prazno.

Če kaj ne dela, v terminalu poglej sporočila mostu:
```
journalctl -u hymer-bridge -f
```
Pravilno: `ESP32 povezan na /dev/ttyUSB0` (ali `/dev/ttyACM0`).

## 6. Prvi preizkusi (iz kontrolnega seznama)
- [ ] Izvleči USB kabel ESP32. V 2 s se mora pokazati **NI PODATKOV SENZORJEV**. Vtakni nazaj: v nekaj sekundah spet žive vrednosti.
- [ ] Izvleči napajanje Pi-ja in ga vklopi. Števec se mora odpreti sam.
- [ ] Pusti teči 24 ur in preveri, da ni zamrznil.
- [ ] Poveži s Smerjo: števec pokaže **KODA ZA SMER**, vpiši jo v Smer → Števec. Preizkusi menjavo tem.
- [ ] Preizkusi samodejno posodobitev: v Smer naloži novo različico, Pi jo prevzame v 5 minutah.

## Ko bo kontakt ožičen (v avtodomu)
Signal kontakta pripelji na GPIO 17 **prek optospojnika**. Nato v `~/cockpit/nastavitve.json` zapiši `{"kontakt": true}` in poženi `sudo systemctl restart hymer-bridge`.
