# Zadnja enota V1 – opombe

## Nivo vode (odločitev 19. 12. 2026)
- Prva izbira: **brezžični sprejem** radarskih tipal (npr. Simarine STR1), ki nivo oddajajo po Bluetoothu. ESP32-WROOM na ploščici ima
  Bluetooth, zato vezja ni treba spreminjati.
- Rezerva: žični vhod 0–5 V na sponkah RADAR 1 / RADAR 2 (ADS1115) in stari stopenjski sondi na REZ A/B, ST 1–4.
- Program za sprejem še ne obstaja. Preizkusiti ga je mogoče šele s pravim tipalom.
- Projekt Simple Open Camper (cyclemat) tak sprejem že ima, vendar pod licenco PolyForm Noncommercial: njegove kode se v ta projekt ne
  prepisuje brez dovoljenja avtorja. Uporabijo se lahko samo javno objavljeni podatki o oddajanju tipala.

## Popravek 20. 12.
- Sponke KF301: zasuk v datoteki postavitve obrnjen za 180° (odprtina za žico zdaj gleda proti robu plošče); preverjeno v 3D pogledu JLCONE. Baker in seznam delov sta nespremenjena.
- V JLCONE je treba za U3 (CH340C) ročno izbrati C84681; samodejno izbere C7464026, ki ga ni na zalogi.
