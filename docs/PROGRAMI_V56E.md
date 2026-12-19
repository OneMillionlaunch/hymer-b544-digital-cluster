# Programi za nove plošče (V5.6e/V5.6f, 1DIN, zadnja enota)

Stanje 20. 12. 2026: vse je napisano po načrtih plošč in preverjeno s simulacijo in samodejnimi preverbami na računalniku.
**Na pravih ploščah še nič od tega ni teklo**, ker plošč še ni.

## Kaj je kje

| Kaj | Datoteka | Preverjeno |
|---|---|---|
| ESP32 na glavni plošči V5.6e | `firmware/esp32/hymer_esp32_v56e/hymer_esp32_v56e.ino` | simulacija, 21 preverb |
| ESP32 na zadnji enoti | `firmware/esp32/hymer_esp32_zadaj/hymer_esp32_zadaj.ino` | simulacija |
| Pretvorbe, nagib, vrtljivi gumb, izklop | `pi/dodatki.py` | `python3 test_dodatki.py`, 32 preverb |
| Most na Pi-ju | `pi/pi_bridge.py` | `python3 test_most.py`, 11 preverb |
| Števec | `pi/stevec_app.py` (A1.12) | `python3 test_stevec_app.py`, 240 preverb |

Stara plošča »Hymer vmesnik V1« še naprej uporablja `hymer_esp32_avto`. Most in števec delata z obema.

## Kaj dela program na V5.6e

- Vse lučke, gorivo, temperatura, napetost, hitrost in hlajenje kot na V1 (iste nožice).
- Nagib: čip MPU-6050 je na plošči V5.6f. ESP32 pošilja pospeške, nagib izračuna Pi; ker plošča stoji pokonci, se osi in
  odčitek na ravnem nastavijo v `nastavitve.json` ("nagib"). Smeri osi so do preizkusa na mizi ugibanje.
- Vzvratna, plovec, varovalki, VHOD 1 in 2 ter kontakt gredo prek MCP23017; izhodi: ventilatorja, IZHOD 1 in 2, piskač,
  lučka temperature in osvetlitev okna na plošči 1DIN.
- Lučka temperature na 1DIN ob vklopu kontakta 2 s sveti (preizkus), potem sveti ob lučki K3/2 ali nad 110 °C.
- Obrati: žica W. Če je ni in alternator polni, po 3 s sam vklopi merjenje iz valovitosti napajanja.
- Dodatni vhodi (tlak in temperatura olja, REZ 1 in 2, do 8 tipal DS18B20) gredo na Pi kot surove vrednosti;
  v bare in °C jih pretvori Pi po nastavitvah.
- Paket zadnje enote (ESP-NOW, kanal 1) posreduje Pi-ju.
- Samodejni izklop: po odvzemu kontakta drži napajanje, dokler se Pi ne ugasne (glej spodaj).

## Vrtljivi gumb (plošča 1DIN)

- vrtenje: svetlost podobe, posebej za dan in posebej za noč (15–100 %, korak 5 %)
- kratek pritisk: naslednji pogled (Vožnja → Navigacija → Kamp → Hlajenje → Servis → Nastavitve); med vožnjo samo Vožnja ↔ Navigacija
- držanje 1 s: dan/noč

## Izklop in kamp

1. Kontakt izklopiš: na zaslonu teče odštevanje 30 s. Pi se nato ugasne, plošča pa 30 s pozneje izklopi napajanje.
2. Če med odštevanjem pritisneš ali zavrtiš gumb (ali pošlješ ukaz z daljinca), števec ostane vklopljen – kamp.
   Ugasne se 20 minut po zadnjem dotiku; zadnjo minuto spet odšteva.
3. Tipka VKLOP na plošči 1DIN zbudi števec brez kontakta (drži jo približno 2 sekundi). To je takoj kamp.
4. Varovali za akumulator: če se Pi brez kontakta 3 minute ne javi, plošča izklopi sama; brez kontakta dela največ 4 ure.

## Nastavitve na Pi-ju (`~/cockpit/nastavitve.json`)

Vse so po želji; brez njih se dodatni podatki preprosto ne pokažejo. Opis je na vrhu `pi/dodatki.py`. Primer:

```json
{
  "wHzNaObrat": 0.25,
  "nagib": {"gor": "+y", "naprej": "+z", "desno": "-x", "roll0": 0, "pitch0": 0},
  "oljeTlak": {"v0": 0.5, "v1": 4.5, "bar": 10},
  "tipalaSpredaj": ["tOut", "tIn"],
  "tipalaZadaj": ["tFr"],
  "voda": {"cista": "a", "odpadna": "b"},
  "kampMin": 20
}
```

## Nalaganje

- **ESP32 na V5.6e:** Arduino IDE, plošča »ESP32 Dev Module«, knjižnica OneWire. Priklop: letvica PROG (5V, GND, RX, TX, DTR, RTS)
  z USB-serijskim vmesnikom, ki ima izpeljana DTR in RTS (npr. modul CP2102 s 6 nožicami). Plošče pridejo iz tovarne prazne.
- **Pi:** `bash namesti.sh` doda v `config.txt` vrstico `dtparam=uart0=on` (serijska vrata `/dev/ttyAMA0` na nožicah 8/10) in prepiše datoteke.

## Česa še ni

- Branje brezžičnih tipal nivoja (Bluetooth): zadnja enota oddaje samo izpisuje, pretvorbe ni, dokler ni tipala.
- Stanje napolnjenosti bivalnega akumulatorja v odstotkih (zdaj samo napetost in tok).
- Nalaganje programa na ESP32 neposredno s Pi-ja (plošča ima za to povezavi EN in IO0, skripta še ni napisana).
- Piskač in izhoda IZHOD 1/2 imajo ukaze, števec jih še ne uporablja.
