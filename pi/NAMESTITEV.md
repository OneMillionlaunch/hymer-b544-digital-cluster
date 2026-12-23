# Hymer Smart Cockpit V10.5 – namestitev na Raspberry Pi 5

## 0. Strežnik Smer (neobvezno)
Za upravljanje s telefona in navigacijo si postavi svoj Cloudflare Worker (glej mapo `smer/`) in njegov naslov vpiši v `~/cockpit/nastavitve.json`:
```
{"kontakt": false, "smer": "https://tvoj-worker.workers.dev"}
```
Brez tega števec deluje normalno, le brez telefona in navigacije.

## 1.–2. Namestitev in samodejni zagon
Vse naredi skripta `namesti.sh` (glej NAVODILA_MIZA.md):
```
cd ~/hymer-pi && bash namesti.sh && sudo reboot
```
Most (`hymer-bridge`) teče kot sistemska storitev, števec se zažene ob prijavi. Oba se ob sesutju znova zaženeta v 2–3 s.

## 3. Strojni nadzornik (watchdog)
`namesti.sh` nastavi `RuntimeWatchdogSec=15`. Če Pi zamrzne, se sam ponovno zažene.

## 4. ESP32 – žična povezava
ESP32 priklopi z USB kablom. Pošilja eno JSON vrstico na paket (115200 baud), npr.
`{"speed":62.5,"rpm":2.3,"temp":0.55,"fuel":0.6,"volt":14.1,"engine":true,"lamps":{"olje":false}}`
Števec sprejme samo znane podatke v dovoljenem območju, vse ostalo zavrne (vidno v Servis → Zavrnjeni podatki).

| Podatek | Tip / območje |
|---|---|
| speed | km/h, 0–250 |
| rpm | ×1000 /min, 0–8 |
| temp, fuel | 0–1 (lega kazalca) |
| volt | V, 0–20 |
| egt | °C, −40–1100 |
| oilPressure | bar, 0–10 |
| oilTemp | °C, −40–180 |
| boost | bar, −1–3 |
| rearDistance | cm, 0–500 |
| tpms | [SL, SD, ZL, ZD] bar, 0–10 |
| engine, handbrake, reverse, left, right, bsL, bsR, motion, door, step, mains | true / false |
| lamps | {olje, bat, temp, zavore, voda, …: true/false} – vsaka lučka ima svojo veljavnost 2 s |
| gps | {lat, lon, hdg} |

Pošiljaj vsaj 5× na sekundo. Kar se 2 s ne osveži, števec šteje za neznano.

## 5. Kontakt in varen izklop
* Signal kontakta pripelji na GPIO 17 **prek optospojnika** (12 V nikoli neposredno na Pi).
* Pi mora imeti napajanje, ki po odvzemu kontakta drži še ~1 min (npr. UPS HAT ali časovni rele na trajnem plusu).
* Po 30 s brez kontakta most varno ugasne Pi – a šele, ko v `~/cockpit/nastavitve.json` nastaviš `{"kontakt": true}` (na mizi je izklopljeno).

## 6. Rezervni instrumenti
Kontrolne lučke za **tlak olja, polnjenje in zavore** pusti tudi ožičene neposredno (majhne LED v armaturi), neodvisno od Pi-ja. Če Pi ali zaslon odpove, kritična opozorila še vedno delujejo.

## 7. Samodejne posodobitve
1. Novo datoteko števca (`Hymer_Smart_Cockpit_…html`) naloži v **Smer → Števec → Posodobitev števca → Naloži novo različico** (s telefona ali računalnika).
2. Pi vsakih 5 minut preveri strežnik, novo različico prenese v ozadju, preveri, da je cela, in jo shrani (prejšnja ostane kot `index.html.prejsnja`).
3. Števec na zaslonu se osveži **šele, ko avtodom stoji vsaj 30 s** – med vožnjo nikoli.
4. Če nova različica ne dela prav: **Vrni prejšnjo** v Smeri, avtodom se vrne na staro v nekaj minutah.

## 8. Kontrolni seznam pred vgradnjo
- [ ] 60-sekundni test prekinitve povezave ESP32 (izvleči USB kabel)
- [ ] Test napačnih in poškodovanih podatkov senzorjev
- [ ] Test odklopa kamere med parkiranjem
- [ ] Test izpada interneta med navigacijo
- [ ] Test ponovnega zagona Raspberry Pi (tudi odvzem napajanja)
- [ ] 24-urni neprekinjeni preizkus delovanja
- [ ] Preizkus vseh opozorilnih lučk
- [ ] Meritev porabe električne energije (tudi v mirovanju)
- [ ] Kalibracija hitrosti in vrtljajev (GPS / merilnik obratov)
- [ ] Kalibracija goriva in temperature
- [ ] Test vseh tem v dnevnem in nočnem načinu
- [ ] Preizkus neodvisnih rezervnih instrumentov

## 9. Testi
Na računalniku: `pip install playwright && playwright install chromium`, nato
`python3 tests/test_reliability.py index.html` – 27 testov za izpad senzorjev, napačne podatke, izgubo kamere, ukaze med vožnjo, varovanje in kazalce.

## Daljinec za telefon (brez strežnika Smer)

Telefon poveži v isto Wi-Fi omrežje kot Pi (npr. Pi je povezan na dostopno točko telefona) in v brskalniku odpri `http://<IP Pi-ja>:8080`.
Naslov in PIN se 3 minute po zagonu pokažeta na vrhu števca. PIN je shranjen v `~/cockpit/nastavitve.json` (ključ `"pin"`), lahko ga spremeniš.
V brskalniku izberi »Dodaj na začetni zaslon«, pa se daljinec odpre kot aplikacija.

### Prek Bluetootha (brez skupnega Wi-Fi)
Odpri https://onemillionlaunch.github.io/hymer-b544-digital-cluster/pi/daljinec.html – na Androidu v Chromu, na iPhonu v brezplačni aplikaciji **Bluefy** (Safari Bluetootha ne podpira). Vpiši PIN, tapni Poveži in v seznamu izberi **Hymer**.
Na Pi-ju za to skrbi storitev `hymer-ble` (`journalctl -u hymer-ble -f`).


## Bluetooth tipala: Victron in plin Mopeka (`ble_senzorji.py`)
Pi sam posluša oglase Bluetooth – brez dodatne strojne opreme. V `nastavitve.json` dodaj:
```json
"ble": {"mopeka": {"mac": "AA:BB:CC:DD:EE:FF", "polnoMm": 300},
        "victron": [{"mac": "AA:BB:CC:DD:EE:01", "kljuc": "32 šestnajstiških znakov iz VictronConnect"}]}
```
- Ključ Victron: aplikacija VictronConnect → naprava → nastavitve (⋮) → Product info → Instant readout → Show encryption data.
- SmartShunt/BMV da napolnjenost, napetost in tok; SmartSolar sončno moč (več regulatorjev se sešteje); Phoenix moč 230 V.
- Mopeka: višina plina v mm; `polnoMm` je višina polne jeklenke (privzeto 300 mm), po želji `prazenMm`.
- Paketi Bluetooth ne pomenijo, da ESP32 deluje (števec jih ne šteje za »žive podatke«). Ni preizkušeno s pravimi napravami.

## Samodejna posodobitev s paketom
Poleg podobe in `stevec_app.py` števec vsakih 5 minut preveri `/cluster/paketver` na strežniku Smer. Paket (zip z `paket.json`)
lahko zamenja: `pi_bridge.py`, `ble_senzorji.py`, `esp_nalaganje.py`, `dodatki.py`, `merilnik.py`, `glas.py`, `zemljevid.py`,
`pi_ble.py`, `pi_loader.py`, `daljinec.html`, `esp32/hymer_esp32_v56e.bin` in slike tem (`teme/<ime>/*.png|json`). Nastavitve in
`stevec_app.py` nikoli. Vsaka datoteka se preveri (sha256, prevod, json), stare gredo v `.paket_prejsnji/`. Most se po spremembi
svojih datotek sam zažene znova, ko avtodom stoji 60 s. Paket sestavi `python3 orodja/naredi_paket.py P2026.12.23`.
