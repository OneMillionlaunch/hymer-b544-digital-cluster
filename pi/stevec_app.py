#!/usr/bin/env python3
"""Hymer števec – SAMOSTOJNA APLIKACIJA (brez brskalnika), različica 0.2.

Samo števec v retro podobi: hitrost, obrati, gorivo, temperatura, kilometri, lučke.
Brez navigacije, radia, kamere in desnega pasu – za to ostane števec v brskalniku (index.html).

* Podatke bere z istega mostu kot brskalnik:  ws://127.0.0.1:8765  (pi_bridge.py).
* Slike (ozadje, številčnici, kazalci) vzame iz index.html, da je podoba ista; ob prvem zagonu
  jih shrani v mapo app_slike/ in jih naslednjič samo prebere.
* Lega na zaslonu: enaka kot v brskalniku (nastavitve.json: "tovis", "tovR", "tovA");
  po želji "app_okno": [x, y, širina, višina] za točno lego polja 1240×400.

Zagon:      python3 stevec_app.py                (celozaslonsko, tipka Esc ali Q = izhod)
Preizkus:   python3 stevec_app.py --png slika.png --demo "speed=62,rpm=2.4,fuel=.7,temp=.5"
            python3 stevec_app.py --hitrost      (izmeri čas izrisa ene slike)
Potrebuje:  python3-pil, python3-pygame, python3-websockets (vse je v Raspberry Pi OS z namizjem)
"""
import base64, io, json, math, os, queue, re, shutil, socket, subprocess, sys, tempfile, threading, time

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

try:
    import zemljevid                      # zemljevid na strani NAVIGACIJA (zemljevid.py v isti mapi)
except Exception as _e:                   # brez njega ostane samo črta poti
    zemljevid = None

T_ZAGON = time.time()
# Cloudflare zavrne (403) zahteve s privzeto oznako Pythona, zato se aplikacija predstavi z lastno.
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux aarch64) HymerStevec/1.1"}
HERE = os.path.dirname(os.path.abspath(__file__))
SKW, SKH = 1864.0, 508.0                  # mere retro podobe (enote risbe)
STW, STH, SKTOP, SKHH = 1240.0, 400.0, 20.0, 360.0   # polje števca v brskalniku in lega podobe v njem
WS_URL = "ws://127.0.0.1:8765"
SPDA = [150.8, 174.7, 199.7, 228.3, 256.5, 287.5, 315.3, 341.7, 365.7, 390.3]
RPMA = [150.3, 194.2, 244.2, 299.2, 345.3, 390.5]
ODO_X = [(402.5, 22.5, 413.75), (430.8, 24.2, 442.9), (460.8, 24.7, 473.15),
         (491.5, 24.0, 503.5), (521.0, 24.5, 533.25), (551.0, 24.0, 563.0)]
LUCKE = {  # id: (x, y, š, v, barva zakritja) – kot pravokotniki SL_* v index.html
    "poz": (87, 53, 80, 48, "#090c0e"), "dolge": (87, 107, 80, 48, "#090c0e"), "megle": (87, 161, 80, 48, "#090c0e"),
    "smer": (87, 212, 80, 48, "#090c0e"), "utrip": (87, 261, 80, 48, "#090c0e"), "svecke": (87, 306, 80, 48, "#090c0e"),
    "voda": (87, 357, 80, 48, "#090c0e"), "zstek": (87, 409, 80, 48, "#090c0e"),
    "bat": (1351, 269, 114, 52, "#110e0f"), "olje": (1502, 269, 114, 52, "#110e0f"), "temp": (1655, 269, 114, 52, "#110e0f"),
    "gorivo": (1351, 347, 114, 52, "#110e0f"), "zavore": (1502, 347, 114, 52, "#110e0f"), "filter": (1655, 347, 114, 52, "#110e0f")}
UTRIPA = ("smer", "utrip")
NUMR = {"speed": (0, 250), "rpm": (0, 8), "fuel": (0, 1), "temp": (0, 1.2), "volt": (0, 20), "odo": (0, 9999999),
        "trip": (0, 99999), "cons": (0, 60), "piTemp": (0, 120), "tank": (0, 300)}
BOOLK = ("engine", "ign", "spdEst", "rpmEst", "odoUnset", "handbrake", "reverse", "motion", "door", "step", "mains", "left", "right")
NUMR.update({"egt": (-40, 1100), "alt": (-500, 9000), "incline": (-45, 45), "oilKm": (0, 99999), "tIn": (-40, 80),
             "tOut": (-50, 70), "tFr": (-40, 40), "gas": (0, 1), "roll": (-45, 45), "pitch": (-45, 45),
             "oilPressure": (0, 10), "oilTemp": (-40, 180), "boost": (-1, 3), "rearDistance": (0, 500)})
OBJR = {"vib": {"hz": (0, 300), "q": (0, 1), "a": (0, 4)}, "gps": {"lat": (-90, 90), "lon": (-180, 180), "spd": (0, 400), "hdg": (0, 360), "t": (0, 1e14)}, "house": {"soc": (0, 1), "v": (0, 20), "a": (-300, 300), "solar": (0, 2000), "ac": (0, 5000)}, "water": {"fresh": (0, 1), "grey": (0, 1)},
        "cool": {"c": (-100, 200), "h": (-100, 250), "lvl": (-1, 1), "f1": (0, 1), "f2": (0, 1), "m1": (0, 2), "m2": (0, 2),
                 "fu1": (-1, 1), "fu2": (-1, 1), "r1": (0, 1e7), "r2": (0, 1e7), "ok": (0, 1)}}
APPV = "A1.21"
REZERVOAR = 70.0         # litri, če prostornina ni vpisana v daljincu (Ducato 280/290: 70 l)
SERV = [("olje", "Olje in filter", 10000), ("zrak", "Zračni filter", 20000), ("gorivo", "Filter goriva", 20000), ("jermen", "Zobati jermen", 60000)]
MEJE = {"headMax": 115, "egtMax": 650, "oilIdle": .5, "oilHi": 1.2, "voltMin": 13.2, "riseMax": .4}   # kot LIMDEF v index.html
OPOZ = {"olje": "Tlak olja", "bat": "Polnjenje", "temp": "Temperatura motorja", "zavore": "Zavore", "filter": "Zračni filter",
        "voda": "Voda v filtru goriva", "gorivo": "Rezerva goriva"}
MOVING_OK = {"page": ("drive", "nav"), "night": 1, "zemauto": 1, "voice": 1, "sentry": 1, "side": 1, "radio": 1, "knob": 1, "volume": 1}
STRANI_GUMB = ("drive", "nav", "park", "cool", "service", "settings")     # vrstni red pogledov za tipko vrtljivega gumba
SV_MIN, SV_KORAK = .15, .05                                               # najmanjša svetlost in korak na en zaskok gumba
EN = {"dnevni": "trip", "NI PODATKOV SENZORJEV": "NO SENSOR DATA", "ČAKAM NA PODATKE …": "WAITING FOR DATA…",
      "NI SIGNALA GPS – HITROST JE OCENA": "NO GPS SIGNAL – SPEED IS AN ESTIMATE",
      "KILOMETRI NISO VNESENI – vpiši jih v daljincu": "ODOMETER NOT SET – enter it in Hymer Remote",
      "akumulator": "battery", "Zagonski": "Starter", "bivalni": "leisure", "Motor": "Engine", "izpuh": "exhaust",
      "Pnevmatike": "Tyres", "Poraba": "Consumption", "doseg": "range", "Višina": "Altitude", "naklon": "incline",
      "Vožnja": "Trip", "Od tankanja": "Since refuel", "DALJINEC": "HYMER REMOTE", "Olje in filter": "Oil and filter",
      "Zračni filter": "Air filter", "Filter goriva": "Fuel filter", "Zobati jermen": "Timing belt", "čez": "in",
      "ZAMUJEN": "OVERDUE", "Servis zabeležen": "Service logged", "Med vožnjo ni dovoljeno": "Not allowed while driving",
      "Nočni način": "Night mode", "Ta stran v aplikaciji še ni narejena": "This page is not built in the app yet",
      "Svetlost": "Brightness", "Dnevni način": "Day mode", "Izklop čez": "Power off in", "pritisni gumb, če ostaneš": "press the knob to stay",
      "Retro podoba": "Retro skin",
      "NIZEK TLAK OLJA – varno ustavite in ugasnite motor": "LOW OIL PRESSURE – stop safely and switch off the engine",
      "PREGREVANJE – varno ustavite": "OVERHEATING – stop safely", "Odprta bivalna vrata": "Habitation door open",
      "Izvlečena stopnica": "Step extended", "Priklopljen kabel 230 V": "230 V cable connected",
      "NIZEK NIVO HLADILNE TEKOČINE – takoj ustavite": "LOW COOLANT LEVEL – stop immediately",
      "VODA V FILTRU GORIVA – izpustite vodo iz filtra": "WATER IN FUEL FILTER – drain the filter",
      "GLAVA MOTORJA": "CYLINDER HEAD", "zmanjšajte obremenitev": "reduce the load",
      "VAROVALKA VENTILATORJA": "FAN FUSE", "ventilator nima napajanja": "the fan has no power",
      "Krmilnik ventilatorjev ne odgovarja – deluje samo originalno termostikalo": "Fan controller not responding – only the original thermoswitch works",
      "TLAK OLJA": "OIL PRESSURE", "pod mejo": "below the limit", "TEMPERATURA HITRO NARAŠČA": "TEMPERATURE RISING FAST",
      "ALTERNATOR NE POLNI": "ALTERNATOR NOT CHARGING", "HITRO PADA TLAK – pnevmatika": "PRESSURE DROPPING FAST – tyre",
      "Raspberry Pi se pregreva": "Raspberry Pi is overheating", "NI PODATKA": "NO DATA", "preveri tipalo": "check the sender",
      "temperatura": "temperature", "gorivo": "fuel", "Opozorilo": "Warning",
      "SERVIS": "SERVICE", "HLAJENJE": "COOLING", "KAMP": "CAMP", "NASTAVITVE": "SETTINGS",
      "Motor · živi vhodi": "Engine · live inputs", "Hitrost": "Speed", "Obrati": "Revs", "ocena": "estimate", "Tresljaji motorja": "Engine vibration", "Hladilna tekočina": "Coolant",
      "Napetost / polnjenje": "Voltage / charging", "Tlak olja": "Oil pressure", "Temperatura olja": "Oil temperature",
      "Turbo – največ ta vožnja": "Turbo – max this drive", "Bivalni del in servis": "Living area and service",
      "Razsmernik 230 V": "Inverter 230 V", "Posodabljam program plošče – ne ugašaj kontakta": "Updating the board firmware – keep the ignition on",
      "Baterija": "Battery", "Voda": "Water", "Plin": "Gas", "Bočni naklon": "Side tilt", "Vzdolžni naklon": "Lengthwise tilt",
      "Hladilnik": "Fridge", "Sistem in dogodki": "System and events", "Podatki": "Data", "ŽIVI": "LIVE", "NI PODATKOV": "NO DATA",
      "Starost podatkov": "Data age", "Pi temperatura": "Pi temperature", "Različica": "Version", "Brez dogodkov": "No events",
      "ZGODOVINA OPOZORIL": "WARNING HISTORY", "Temperatura in nivo": "Temperature and level",
      "Glava motorja": "Cylinder head", "Nivo v posodi": "Level in tank", "V redu": "OK", "NIZEK!": "LOW!",
      "Ventilatorja": "Fans", "Ventilator": "Fan", "VRTI SE": "RUNNING", "miruje": "stopped", "VKLOP": "ON", "IZKLOP": "OFF",
      "Stanje in varnost": "State and safety", "Varovalka ventilator": "Fuse fan", "PREGORELA / ni napetosti": "BLOWN / no voltage",
      "Čas delovanja V1 / V2": "Running time F1 / F2", "Krmilnik": "Controller", "Odziva se": "Responding",
      "NE ODGOVARJA": "NOT RESPONDING", "Krmilnik hlajenja ni priklopljen": "Cooling controller not connected",
      "Originalni termostikali ostaneta priklopljeni.": "The original thermoswitches stay connected.",
      "Bivalna baterija": "Leisure battery", "Napolnjenost": "Charge", "Napetost": "Voltage", "Tok": "Current",
      "360° · ptičja perspektiva": "360° · bird's-eye view", "Izbrana kamera": "Selected camera", "Manevriranje": "Manoeuvring",
      "360° sestavljeno sliko priključi prek AVM video izhoda": "Connect the stitched 360° image via the AVM video output",
      "risba – razdalja s tipala zadaj": "drawing – distance from the rear sensor",
      "Libela – ravnanje vozila": "Level – levelling the van", "Bivalni akumulator": "Leisure battery", "Temperature": "Temperatures",
      "Plin (LPG)": "Gas (LPG)", "Nevarnost zmrzali": "Frost risk", "Menjava olja čez": "Oil change in", "Menjava olja": "Oil change",
      "levo–desno": "left–right", "spredaj–zadaj": "front–rear", "Vozilo je ravno": "The van is level", "Podloži označena kolesa": "Raise the marked wheels",
      "Ni podatka o bateriji": "No battery data",
      "Sončne celice": "Solar", "Polni se": "Charging", "Zdrži še": "Lasts about", "dni": "days",
      "Voda, plin, temperature": "Water, gas, temperatures", "Čista voda": "Fresh water", "Odpadna voda": "Grey water",
      "Zunaj": "Outside", "Znotraj": "Inside", "Libela": "Level", "Bočno": "Sideways", "Vzdolžno": "Lengthwise",
      "razlika": "difference", "Ni tipala nagiba": "No tilt sensor", "RAVNO": "LEVEL", "Prikaz": "Display",
      "Jezik": "Language", "JEZIK": "LANGUAGE", "Enote": "Units", "Nočni način": "Night mode", "Glasovna opozorila": "Voice alerts",
      "Varovanje ob parkiranju": "Parking guard", "Samodejni prikaz kamer": "Automatic camera view", "Samodejni zemljevid med vožnjo": "Automatic map while driving", "DA": "YES", "NE": "NO",
      "Zaščita motorja – meje": "Engine protection – limits", "EGT opozorilo": "EGT warning",
      "Tlak olja v prostem teku": "Oil pressure at idle", "Tlak olja nad 1200 /min": "Oil pressure above 1200 rpm",
      "Najmanjša napetost polnjenja": "Minimum charging voltage", "Najhitrejši dvig temperature": "Fastest temperature rise",
      "Aplikacija": "Application", "Zaslon": "Screen", "Daljinec": "Remote", "povezan": "connected", "ni povezan": "not connected",
      "Spremembe nastavitev: v daljincu na telefonu.": "Change settings in the remote on the phone.",
      "Nazaj na števec: v daljincu izberi Vožnja.": "Back to the cluster: choose Drive in the remote.", "slovenščina": "Slovenian",
      "angleščina": "English", "italijanščina": "Italian", "nemščina": "German", "francoščina": "French", "španščina": "Spanish", "Servis": "Service", "čez": "in", "ni zabeležen": "not recorded",
      "Radio ustavljen": "Radio stopped", "predvaja": "playing", "ni predvajalnika (namesti mpv)": "no player (install mpv)",
      "ni povezave s postajo": "no connection to the station",
      "Varovanje": "Guard", "zaznano gibanje ob avtodomu": "movement detected near the motorhome",
      "preizkus – zaznano gibanje": "test – movement detected", "telefon ni povezan (Smer)": "phone not linked (Smer)",
      "Varovanje vklopljeno": "Guard armed",
      "Nova različica števca": "New cluster version", "namestila se bo, ko bo avtodom parkiran": "it will install when the motorhome is parked",
      "Nameščam različico": "Installing version",
      "Poslušam …": "Listening…", "Glasovni ukaz": "Voice command", "Te teme v aplikaciji ni": "This theme is not in the app",
      "Retro (glavna)": "Retro (main)", "Osrednji merilnik": "Centre gauge", "Odprti loki": "Open arcs", "Vodoravni lok": "Horizontal sweep", "Trak obratov": "Rev ribbon", "Avtodom": "Motorhome", "Globina 3D": "Deep 3D",
      "NAVIGACIJA": "NAVIGATION", "Ni poti": "No route", "Pot pošlji iz aplikacije Smer na telefonu.": "Send a route from the Smer app on the phone.",
      "Prihod": "Arrival", "Radar": "Speed camera", "IZVEN POTI": "OFF ROUTE", "Cilj": "Destination", "Naprej": "Straight on",
      "Pot iz Smeri": "Route from Smer", "Navigacija končana": "Navigation finished", "KODA ZA SMER": "CODE FOR SMER",
      "Telefon povezan s števcem": "Phone linked to the cluster", "ni zemljevida (ni povezave)": "no map (no connection)", "nalagam zemljevid": "loading map",
      "ni signala GPS – lega je ocena": "no GPS signal – position is estimated", "omejitev": "limit", "čez ": "in ",
      "KAMERA": "CAMERA", "ZADAJ": "REAR", "LEVO": "LEFT", "DESNO": "RIGHT", "NI VIDEA": "NO VIDEO",
      "NI SIGNALA – kamera izklopljena": "NO SIGNAL – camera off", "ZAMRZNJENA SLIKA – ni novih sličic": "FROZEN IMAGE – no new frames",
      "Zadnja ovira": "Rear obstacle", "Prestava": "Gear", "Video": "Video", "slika sveža": "image live",
      "USB zajemnik ni priklopljen ali manjka python3-opencv": "USB capture not connected or python3-opencv missing",
      "Izguba video signala": "Video signal lost", "Vodila so približna – niso umerjena na kamero.": "Guide lines are approximate – not calibrated to the camera.",
      # meni z vrtljivim gumbom
      "vklopljeno": "on", "izklopljeno": "off", "Glasnost": "Volume", "GLASNOST": "VOLUME", "Zapri": "Close", "Nazaj": "Back", "Tema": "Theme", "Kamera": "Camera", "Radio": "Radio", "Dnevni kilometri na 0": "Reset trip meter", "Dnevni kilometri so na 0": "Trip meter reset", "Servis opravljen": "Service done", "Samodejna kamera": "Automatic camera", "Samodejni zemljevid": "Automatic map", "Umerjanje": "Calibration", "Ustavi": "Stop", "Predvajaj": "Play", "Naslednja postaja": "Next station", "Vse postaje": "All stations", "Ni podatka o kilometrih": "No odometer data", "Ni povezave z mostom": "No link to the bridge", "Kilometri": "Odometer", "Gorivo": "Fuel", "Temperatura motorja": "Engine temperature", "Prava temperatura": "Actual temperature", "Rezervoar": "Tank", "Hitrost samo iz GPS": "Speed from GPS only", "Izbriši umeritev": "Clear calibration", "Rezervoar je poln": "Tank is full", "Rezervoar je na pol": "Tank is half full", "Lučka rezerve se je prižgala": "Reserve lamp just came on", "Umeritev izbrisana": "Calibration cleared", "Izbriši: gorivo": "Clear: fuel", "Izbriši: temperatura": "Clear: temperature", "Izbriši: hitrost": "Clear: speed", "Ne": "No", "Da": "Yes", "Res?": "Sure?", "Shranjeno": "Saved", "Ni uspelo": "Failed", "Ni odgovora": "No reply", "Ni meritve s tipala": "No sensor reading", "Kilometri so že vneseni": "Odometer already set", "Kilometri so se vmes spremenili": "Odometer changed meanwhile", "Napačna vrednost": "Invalid value", "MENI": "MENU", "RADIO": "RADIO", "TEMA": "THEME", "SERVIS OPRAVLJEN": "SERVICE DONE", "UMERJANJE": "CALIBRATION", "GORIVO": "FUEL", "IZBRIŠI UMERITEV": "CLEAR CALIBRATION", "KILOMETRI": "ODOMETER", "vrti: izbira  ·  pritisni: potrdi  ·  drži: nazaj": "turn: select  ·  press: OK  ·  hold: back", "Spremembe: drži vrtljivi gumb ali v daljincu.": "To change: hold the knob or use the remote."}


# drugi jeziki (pred prodajo naj jih pregleda domačin); česar v njih ni, se pokaže v angleščini
IT = {"dnevni": "parziale", "NI PODATKOV SENZORJEV": "NESSUN DATO DAI SENSORI", "ČAKAM NA PODATKE …": "IN ATTESA DEI DATI…",
      "NI SIGNALA GPS – HITROST JE OCENA": "NESSUN SEGNALE GPS – VELOCITÀ STIMATA",
      "KILOMETRI NISO VNESENI – vpiši jih v daljincu": "CONTACHILOMETRI NON IMPOSTATO – inseriscilo dal telecomando", "akumulator": "batteria", "Zagonski": "Motore",
      "bivalni": "servizi", "Motor": "Motore", "izpuh": "scarico", "Pnevmatike": "Pneumatici", "Poraba": "Consumo", "doseg": "autonomia", "Višina": "Altitudine",
      "naklon": "pendenza", "Vožnja": "Viaggio", "Od tankanja": "Dal pieno", "DALJINEC": "TELECOMANDO", "Olje in filter": "Olio e filtro",
      "Zračni filter": "Filtro aria", "Filter goriva": "Filtro gasolio", "Zobati jermen": "Cinghia di distribuzione", "čez": "tra", "ZAMUJEN": "SCADUTO",
      "Servis zabeležen": "Tagliando registrato", "Med vožnjo ni dovoljeno": "Non consentito durante la guida", "Nočni način": "Modalità notte",
      "Ta stran v aplikaciji še ni narejena": "Questa pagina non è ancora disponibile", "Svetlost": "Luminosità", "Dnevni način": "Modalità giorno",
      "Izklop čez": "Spegnimento tra", "pritisni gumb, če ostaneš": "premi la manopola per restare", "Retro podoba": "Aspetto retrò",
      "NIZEK TLAK OLJA – varno ustavite in ugasnite motor": "PRESSIONE OLIO BASSA – fermati in sicurezza e spegni il motore",
      "PREGREVANJE – varno ustavite": "SURRISCALDAMENTO – fermati in sicurezza", "Odprta bivalna vrata": "Porta cellula aperta",
      "Izvlečena stopnica": "Gradino estratto", "Priklopljen kabel 230 V": "Cavo 230 V collegato",
      "NIZEK NIVO HLADILNE TEKOČINE – takoj ustavite": "LIVELLO LIQUIDO REFRIGERANTE BASSO – fermati subito",
      "VODA V FILTRU GORIVA – izpustite vodo iz filtra": "ACQUA NEL FILTRO GASOLIO – scarica l'acqua dal filtro", "GLAVA MOTORJA": "TESTATA MOTORE",
      "zmanjšajte obremenitev": "riduci il carico", "VAROVALKA VENTILATORJA": "FUSIBILE VENTOLA", "ventilator nima napajanja": "la ventola non è alimentata",
      "Krmilnik ventilatorjev ne odgovarja – deluje samo originalno termostikalo": "La centralina ventole non risponde – funziona solo il termocontatto originale",
      "TLAK OLJA": "PRESSIONE OLIO", "pod mejo": "sotto il limite", "TEMPERATURA HITRO NARAŠČA": "TEMPERATURA IN RAPIDO AUMENTO",
      "ALTERNATOR NE POLNI": "L'ALTERNATORE NON CARICA", "HITRO PADA TLAK – pnevmatika": "PERDITA RAPIDA DI PRESSIONE – pneumatico",
      "Raspberry Pi se pregreva": "Raspberry Pi surriscaldato", "NI PODATKA": "NESSUN DATO", "preveri tipalo": "controlla il sensore", "temperatura": "temperatura",
      "gorivo": "gasolio", "Opozorilo": "Avviso", "SERVIS": "MANUTENZIONE", "HLAJENJE": "RAFFREDDAMENTO", "KAMP": "SOSTA", "NASTAVITVE": "IMPOSTAZIONI",
      "Motor · živi vhodi": "Motore · valori attuali", "Hitrost": "Velocità", "Obrati": "Giri", "ocena": "stima", "Tresljaji motorja": "Vibrazioni motore",
      "Hladilna tekočina": "Liquido refrigerante", "Napetost / polnjenje": "Tensione / carica", "Tlak olja": "Pressione olio", "Temperatura olja": "Temperatura olio",
      "Turbo – največ ta vožnja": "Turbo – max in questo viaggio", "Bivalni del in servis": "Cellula e manutenzione", "Razsmernik 230 V": "Inverter 230 V",
      "Posodabljam program plošče – ne ugašaj kontakta": "Aggiornamento della scheda – non spegnere il quadro", "Baterija": "Batteria", "Voda": "Acqua", "Plin": "Gas",
      "Bočni naklon": "Inclinazione laterale", "Vzdolžni naklon": "Inclinazione longitudinale", "Hladilnik": "Frigorifero", "Sistem in dogodki": "Sistema ed eventi",
      "Podatki": "Dati", "ŽIVI": "ATTIVI", "NI PODATKOV": "NESSUN DATO", "Starost podatkov": "Età dei dati", "Pi temperatura": "Temperatura Pi", "Različica": "Versione",
      "Brez dogodkov": "Nessun evento", "ZGODOVINA OPOZORIL": "CRONOLOGIA AVVISI", "Temperatura in nivo": "Temperatura e livello", "Glava motorja": "Testata motore",
      "Nivo v posodi": "Livello nella vaschetta", "V redu": "OK", "NIZEK!": "BASSO!", "Ventilatorja": "Ventole", "Ventilator": "Ventola", "VRTI SE": "IN FUNZIONE",
      "miruje": "ferma", "VKLOP": "ON", "IZKLOP": "OFF", "Stanje in varnost": "Stato e sicurezza", "Varovalka ventilator": "Fusibile ventola",
      "PREGORELA / ni napetosti": "BRUCIATO / senza tensione", "Čas delovanja V1 / V2": "Ore di lavoro V1 / V2", "Krmilnik": "Centralina", "Odziva se": "Risponde",
      "NE ODGOVARJA": "NON RISPONDE", "Krmilnik hlajenja ni priklopljen": "Centralina di raffreddamento non collegata",
      "Originalni termostikali ostaneta priklopljeni.": "I termocontatti originali restano collegati.", "Bivalna baterija": "Batteria servizi", "Napolnjenost": "Carica",
      "Napetost": "Tensione", "Tok": "Corrente", "360° · ptičja perspektiva": "360° · vista dall'alto", "Izbrana kamera": "Telecamera selezionata",
      "Manevriranje": "Manovra", "360° sestavljeno sliko priključi prek AVM video izhoda": "Collega l'immagine 360° tramite l'uscita video AVM",
      "risba – razdalja s tipala zadaj": "disegno – distanza dal sensore posteriore", "Libela – ravnanje vozila": "Livella – messa in piano",
      "Bivalni akumulator": "Batteria servizi", "Temperature": "Temperature", "Plin (LPG)": "Gas (GPL)", "Nevarnost zmrzali": "Rischio di gelo",
      "Menjava olja čez": "Cambio olio tra", "Menjava olja": "Cambio olio", "levo–desno": "sinistra–destra", "spredaj–zadaj": "avanti–dietro",
      "Vozilo je ravno": "Il camper è in piano", "Podloži označena kolesa": "Alza le ruote indicate", "Ni podatka o bateriji": "Nessun dato batteria",
      "Sončne celice": "Solare", "Polni se": "In carica", "Zdrži še": "Dura ancora", "dni": "gg", "Voda, plin, temperature": "Acqua, gas, temperature",
      "Čista voda": "Acque chiare", "Odpadna voda": "Acque grigie", "Zunaj": "Esterna", "Znotraj": "Interna", "Libela": "Livella", "Bočno": "Laterale",
      "Vzdolžno": "Longitudinale", "razlika": "differenza", "Ni tipala nagiba": "Nessun sensore di inclinazione", "RAVNO": "IN PIANO", "Prikaz": "Schermo",
      "Jezik": "Lingua", "JEZIK": "LINGUA", "Enote": "Unità", "Glasovna opozorila": "Avvisi vocali", "Varovanje ob parkiranju": "Sorveglianza in sosta",
      "Samodejni prikaz kamer": "Telecamere automatiche", "Samodejni zemljevid med vožnjo": "Mappa automatica in viaggio", "DA": "SÌ", "NE": "NO",
      "Zaščita motorja – meje": "Protezione motore – limiti", "EGT opozorilo": "Avviso EGT", "Tlak olja v prostem teku": "Pressione olio al minimo",
      "Tlak olja nad 1200 /min": "Pressione olio oltre 1200 giri", "Najmanjša napetost polnjenja": "Tensione minima di carica",
      "Najhitrejši dvig temperature": "Aumento max temperatura", "Aplikacija": "Applicazione", "Zaslon": "Schermo", "Daljinec": "Telecomando", "povezan": "collegato",
      "ni povezan": "non collegato", "Spremembe nastavitev: v daljincu na telefonu.": "Modifica le impostazioni dal telecomando sul telefono.",
      "Nazaj na števec: v daljincu izberi Vožnja.": "Per tornare al quadro: scegli Guida nel telecomando.", "slovenščina": "Sloveno", "angleščina": "Inglese",
      "italijanščina": "Italiano", "nemščina": "Tedesco", "francoščina": "Francese", "španščina": "Spagnolo", "Servis": "Manutenzione", "ni zabeležen": "non registrato", "Radio ustavljen": "Radio spenta", "predvaja": "in riproduzione",
      "ni predvajalnika (namesti mpv)": "nessun lettore (installa mpv)", "ni povezave s postajo": "nessun collegamento alla stazione", "Varovanje": "Sorveglianza",
      "zaznano gibanje ob avtodomu": "movimento rilevato vicino al camper", "preizkus – zaznano gibanje": "prova – movimento rilevato",
      "telefon ni povezan (Smer)": "telefono non collegato (Smer)", "Varovanje vklopljeno": "Sorveglianza attiva", "Nova različica števca": "Nuova versione del quadro",
      "namestila se bo, ko bo avtodom parkiran": "verrà installata a camper parcheggiato", "Nameščam različico": "Installazione versione", "Poslušam …": "In ascolto…",
      "Glasovni ukaz": "Comando vocale", "Te teme v aplikaciji ni": "Tema non disponibile", "Retro (glavna)": "Retrò (principale)",
      "Osrednji merilnik": "Strumento centrale", "Odprti loki": "Archi aperti", "Vodoravni lok": "Arco orizzontale", "Trak obratov": "Nastro dei giri",
      "Avtodom": "Camper", "Globina 3D": "Profondità 3D", "NAVIGACIJA": "NAVIGAZIONE", "Ni poti": "Nessun percorso",
      "Pot pošlji iz aplikacije Smer na telefonu.": "Invia un percorso dall'app Smer sul telefono.", "Prihod": "Arrivo", "Radar": "Autovelox",
      "IZVEN POTI": "FUORI PERCORSO", "Cilj": "Destinazione", "Naprej": "Dritto", "Pot iz Smeri": "Percorso da Smer", "Navigacija končana": "Navigazione terminata",
      "KODA ZA SMER": "CODICE PER SMER", "Telefon povezan s števcem": "Telefono collegato al quadro",
      "ni zemljevida (ni povezave)": "mappa assente (nessuna connessione)", "nalagam zemljevid": "caricamento mappa",
      "ni signala GPS – lega je ocena": "nessun segnale GPS – posizione stimata", "omejitev": "limite", "čez ": "tra ", "KAMERA": "TELECAMERA", "ZADAJ": "POSTERIORE",
      "LEVO": "SINISTRA", "DESNO": "DESTRA", "NI VIDEA": "NESSUN VIDEO", "NI SIGNALA – kamera izklopljena": "NESSUN SEGNALE – telecamera spenta",
      "ZAMRZNJENA SLIKA – ni novih sličic": "IMMAGINE BLOCCATA – nessun nuovo fotogramma", "Zadnja ovira": "Ostacolo posteriore", "Prestava": "Marcia", "Video": "Video",
      "slika sveža": "immagine attiva", "USB zajemnik ni priklopljen ali manjka python3-opencv": "Acquisizione USB non collegata o python3-opencv mancante",
      "Izguba video signala": "Segnale video perso", "Vodila so približna – niso umerjena na kamero.": "Linee guida approssimative – non calibrate sulla telecamera.",
      "vklopljeno": "ON", "izklopljeno": "OFF", "Glasnost": "Volume", "GLASNOST": "VOLUME", "Zapri": "Chiudi", "Nazaj": "Indietro", "Tema": "Tema",
      "Kamera": "Telecamera", "Radio": "Radio", "Dnevni kilometri na 0": "Azzera parziale", "Dnevni kilometri so na 0": "Parziale azzerato",
      "Servis opravljen": "Tagliando fatto", "Samodejna kamera": "Telecamera automatica", "Samodejni zemljevid": "Mappa automatica", "Umerjanje": "Calibrazione",
      "Ustavi": "Ferma", "Predvajaj": "Riproduci", "Naslednja postaja": "Stazione successiva", "Vse postaje": "Tutte le stazioni",
      "Ni podatka o kilometrih": "Nessun dato del contachilometri", "Ni povezave z mostom": "Nessun collegamento interno", "Kilometri": "Contachilometri",
      "Gorivo": "Gasolio", "Temperatura motorja": "Temperatura motore", "Prava temperatura": "Temperatura reale", "Rezervoar": "Serbatoio",
      "Hitrost samo iz GPS": "Velocità solo da GPS", "Izbriši umeritev": "Cancella calibrazione", "Rezervoar je poln": "Il serbatoio è pieno",
      "Rezervoar je na pol": "Il serbatoio è a metà", "Lučka rezerve se je prižgala": "Spia riserva appena accesa", "Umeritev izbrisana": "Calibrazione cancellata",
      "Izbriši: gorivo": "Cancella: gasolio", "Izbriši: temperatura": "Cancella: temperatura", "Izbriši: hitrost": "Cancella: velocità", "Ne": "No", "Da": "Sì",
      "Res?": "Sicuro?", "Shranjeno": "Salvato", "Ni uspelo": "Non riuscito", "Ni odgovora": "Nessuna risposta", "Ni meritve s tipala": "Nessuna lettura dal sensore",
      "Kilometri so že vneseni": "Contachilometri già impostato", "Kilometri so se vmes spremenili": "Il contachilometri è cambiato nel frattempo",
      "Napačna vrednost": "Valore non valido", "MENI": "MENU", "RADIO": "RADIO", "TEMA": "TEMA", "SERVIS OPRAVLJEN": "TAGLIANDO FATTO", "UMERJANJE": "CALIBRAZIONE",
      "GORIVO": "GASOLIO", "IZBRIŠI UMERITEV": "CANCELLA CALIBRAZIONE", "KILOMETRI": "CONTACHILOMETRI",
      "vrti: izbira  ·  pritisni: potrdi  ·  drži: nazaj": "gira: scegli  ·  premi: OK  ·  tieni: indietro",
      "Spremembe: drži vrtljivi gumb ali v daljincu.": "Per modificare: tieni premuta la manopola o usa il telecomando."}
DE = {"dnevni": "Tag", "NI PODATKOV SENZORJEV": "KEINE SENSORDATEN", "ČAKAM NA PODATKE …": "WARTE AUF DATEN …",
      "NI SIGNALA GPS – HITROST JE OCENA": "KEIN GPS-SIGNAL – GESCHWINDIGKEIT GESCHÄTZT",
      "KILOMETRI NISO VNESENI – vpiši jih v daljincu": "KILOMETERSTAND FEHLT – bitte in der Fernbedienung eingeben", "akumulator": "Batterie", "Zagonski": "Starter",
      "bivalni": "Aufbau", "Motor": "Motor", "izpuh": "Abgas", "Pnevmatike": "Reifen", "Poraba": "Verbrauch", "doseg": "Reichweite", "Višina": "Höhe",
      "naklon": "Steigung", "Vožnja": "Fahrt", "Od tankanja": "Seit Tanken", "DALJINEC": "FERNBEDIENUNG", "Olje in filter": "Öl und Filter",
      "Zračni filter": "Luftfilter", "Filter goriva": "Kraftstofffilter", "Zobati jermen": "Zahnriemen", "čez": "in", "ZAMUJEN": "ÜBERFÄLLIG",
      "Servis zabeležen": "Service gespeichert", "Med vožnjo ni dovoljeno": "Während der Fahrt nicht erlaubt", "Nočni način": "Nachtmodus",
      "Ta stran v aplikaciji še ni narejena": "Diese Seite gibt es noch nicht", "Svetlost": "Helligkeit", "Dnevni način": "Tagmodus", "Izklop čez": "Abschaltung in",
      "pritisni gumb, če ostaneš": "Knopf drücken, um anzulassen", "Retro podoba": "Retro-Look",
      "NIZEK TLAK OLJA – varno ustavite in ugasnite motor": "ÖLDRUCK ZU NIEDRIG – sicher anhalten und Motor abstellen",
      "PREGREVANJE – varno ustavite": "ÜBERHITZUNG – sicher anhalten", "Odprta bivalna vrata": "Aufbautür offen", "Izvlečena stopnica": "Trittstufe ausgefahren",
      "Priklopljen kabel 230 V": "230-V-Kabel angeschlossen", "NIZEK NIVO HLADILNE TEKOČINE – takoj ustavite": "KÜHLMITTELSTAND ZU NIEDRIG – sofort anhalten",
      "VODA V FILTRU GORIVA – izpustite vodo iz filtra": "WASSER IM KRAFTSTOFFFILTER – Filter entwässern", "GLAVA MOTORJA": "ZYLINDERKOPF",
      "zmanjšajte obremenitev": "Last verringern", "VAROVALKA VENTILATORJA": "LÜFTERSICHERUNG", "ventilator nima napajanja": "Lüfter hat keinen Strom",
      "Krmilnik ventilatorjev ne odgovarja – deluje samo originalno termostikalo": "Lüftersteuerung antwortet nicht – nur der originale Thermoschalter arbeitet",
      "TLAK OLJA": "ÖLDRUCK", "pod mejo": "unter dem Grenzwert", "TEMPERATURA HITRO NARAŠČA": "TEMPERATUR STEIGT SCHNELL",
      "ALTERNATOR NE POLNI": "LICHTMASCHINE LÄDT NICHT", "HITRO PADA TLAK – pnevmatika": "SCHNELLER DRUCKVERLUST – Reifen",
      "Raspberry Pi se pregreva": "Raspberry Pi überhitzt", "NI PODATKA": "KEIN WERT", "preveri tipalo": "Sensor prüfen", "temperatura": "Temperatur",
      "gorivo": "Kraftstoff", "Opozorilo": "Warnung", "SERVIS": "SERVICE", "HLAJENJE": "KÜHLUNG", "KAMP": "CAMP", "NASTAVITVE": "EINSTELLUNGEN",
      "Motor · živi vhodi": "Motor · Live-Werte", "Hitrost": "Geschwindigkeit", "Obrati": "Drehzahl", "ocena": "geschätzt", "Tresljaji motorja": "Motorvibration",
      "Hladilna tekočina": "Kühlmittel", "Napetost / polnjenje": "Spannung / Ladung", "Tlak olja": "Öldruck", "Temperatura olja": "Öltemperatur",
      "Turbo – največ ta vožnja": "Turbo – max. diese Fahrt", "Bivalni del in servis": "Aufbau und Service", "Razsmernik 230 V": "Wechselrichter 230 V",
      "Posodabljam program plošče – ne ugašaj kontakta": "Platine wird aktualisiert – Zündung nicht ausschalten", "Baterija": "Batterie", "Voda": "Wasser",
      "Plin": "Gas", "Bočni naklon": "Neigung seitlich", "Vzdolžni naklon": "Neigung längs", "Hladilnik": "Kühlschrank", "Sistem in dogodki": "System und Ereignisse",
      "Podatki": "Daten", "ŽIVI": "LIVE", "NI PODATKOV": "KEINE DATEN", "Starost podatkov": "Alter der Daten", "Pi temperatura": "Pi-Temperatur", "Različica": "Version",
      "Brez dogodkov": "Keine Ereignisse", "ZGODOVINA OPOZORIL": "WARNUNGSVERLAUF", "Temperatura in nivo": "Temperatur und Stand", "Glava motorja": "Zylinderkopf",
      "Nivo v posodi": "Stand im Behälter", "V redu": "OK", "NIZEK!": "NIEDRIG!", "Ventilatorja": "Lüfter", "Ventilator": "Lüfter", "VRTI SE": "LÄUFT",
      "miruje": "steht", "VKLOP": "EIN", "IZKLOP": "AUS", "Stanje in varnost": "Status und Sicherheit", "Varovalka ventilator": "Sicherung Lüfter",
      "PREGORELA / ni napetosti": "DEFEKT / keine Spannung", "Čas delovanja V1 / V2": "Laufzeit V1 / V2", "Krmilnik": "Steuerung", "Odziva se": "Antwortet",
      "NE ODGOVARJA": "ANTWORTET NICHT", "Krmilnik hlajenja ni priklopljen": "Kühlungssteuerung nicht angeschlossen",
      "Originalni termostikali ostaneta priklopljeni.": "Die originalen Thermoschalter bleiben angeschlossen.", "Bivalna baterija": "Aufbaubatterie",
      "Napolnjenost": "Ladestand", "Napetost": "Spannung", "Tok": "Strom", "360° · ptičja perspektiva": "360° · Vogelperspektive", "Izbrana kamera": "Gewählte Kamera",
      "Manevriranje": "Rangieren", "360° sestavljeno sliko priključi prek AVM video izhoda": "360°-Bild über den AVM-Videoausgang anschließen",
      "risba – razdalja s tipala zadaj": "Zeichnung – Abstand vom Sensor hinten", "Libela – ravnanje vozila": "Fahrzeug ausrichten",
      "Bivalni akumulator": "Aufbaubatterie", "Temperature": "Temperaturen", "Plin (LPG)": "Gas (LPG)", "Nevarnost zmrzali": "Frostgefahr",
      "Menjava olja čez": "Ölwechsel in", "Menjava olja": "Ölwechsel", "levo–desno": "links–rechts", "spredaj–zadaj": "vorne–hinten",
      "Vozilo je ravno": "Das Fahrzeug steht gerade", "Podloži označena kolesa": "Markierte Räder unterlegen", "Ni podatka o bateriji": "Keine Batteriedaten",
      "Sončne celice": "Solar", "Polni se": "Wird geladen", "Zdrži še": "Reicht noch", "dni": "Tage", "Voda, plin, temperature": "Wasser, Gas, Temperaturen",
      "Čista voda": "Frischwasser", "Odpadna voda": "Abwasser", "Zunaj": "Außen", "Znotraj": "Innen", "Libela": "Wasserwaage", "Bočno": "Seitlich", "Vzdolžno": "Längs",
      "razlika": "Unterschied", "Ni tipala nagiba": "Kein Neigungssensor", "RAVNO": "GERADE", "Prikaz": "Anzeige", "Jezik": "Sprache", "Enote": "Einheiten",
      "Glasovna opozorila": "Sprachwarnungen", "Varovanje ob parkiranju": "Parküberwachung", "Samodejni prikaz kamer": "Automatische Kameras",
      "Samodejni zemljevid med vožnjo": "Karte automatisch bei Fahrt", "DA": "JA", "NE": "NEIN", "Zaščita motorja – meje": "Motorschutz – Grenzwerte",
      "EGT opozorilo": "EGT-Warnung", "Tlak olja v prostem teku": "Öldruck im Leerlauf", "Tlak olja nad 1200 /min": "Öldruck über 1200 /min",
      "Najmanjša napetost polnjenja": "Min. Ladespannung", "Najhitrejši dvig temperature": "Max. Temperaturanstieg", "Aplikacija": "Anwendung", "Zaslon": "Bildschirm",
      "Daljinec": "Fernbedienung", "povezan": "verbunden", "ni povezan": "nicht verbunden",
      "Spremembe nastavitev: v daljincu na telefonu.": "Einstellungen ändern: in der Fernbedienung am Telefon.",
      "Nazaj na števec: v daljincu izberi Vožnja.": "Zurück zum Tacho: in der Fernbedienung Fahrt wählen.", "slovenščina": "Slowenisch", "angleščina": "Englisch",
      "italijanščina": "Italienisch", "Servis": "Service", "ni zabeležen": "nicht gespeichert", "Radio ustavljen": "Radio gestoppt", "predvaja": "spielt",
      "ni predvajalnika (namesti mpv)": "kein Player (mpv installieren)", "ni povezave s postajo": "keine Verbindung zum Sender", "Varovanje": "Überwachung",
      "zaznano gibanje ob avtodomu": "Bewegung am Wohnmobil erkannt", "preizkus – zaznano gibanje": "Test – Bewegung erkannt",
      "telefon ni povezan (Smer)": "Telefon nicht verbunden (Smer)", "Varovanje vklopljeno": "Überwachung aktiv", "Nova različica števca": "Neue Version",
      "namestila se bo, ko bo avtodom parkiran": "wird installiert, sobald das Wohnmobil geparkt ist", "Nameščam različico": "Installiere Version",
      "Poslušam …": "Ich höre …", "Glasovni ukaz": "Sprachbefehl", "Te teme v aplikaciji ni": "Dieses Design gibt es nicht", "Retro (glavna)": "Retro (Standard)",
      "Osrednji merilnik": "Zentralinstrument", "Odprti loki": "Offene Bögen", "Vodoravni lok": "Horizontaler Bogen", "Trak obratov": "Drehzahlband",
      "Avtodom": "Wohnmobil", "Globina 3D": "3D-Tiefe", "NAVIGACIJA": "NAVIGATION", "Ni poti": "Keine Route",
      "Pot pošlji iz aplikacije Smer na telefonu.": "Sende eine Route aus der App Smer am Telefon.", "Prihod": "Ankunft", "Radar": "Blitzer",
      "IZVEN POTI": "ABSEITS DER ROUTE", "Cilj": "Ziel", "Naprej": "Geradeaus", "Pot iz Smeri": "Route von Smer", "Navigacija končana": "Navigation beendet",
      "KODA ZA SMER": "CODE FÜR SMER", "Telefon povezan s števcem": "Telefon mit dem Tacho verbunden", "ni zemljevida (ni povezave)": "keine Karte (keine Verbindung)",
      "nalagam zemljevid": "Karte wird geladen", "ni signala GPS – lega je ocena": "kein GPS-Signal – Position geschätzt", "omejitev": "Tempolimit", "čez ": "in ",
      "KAMERA": "KAMERA", "ZADAJ": "HINTEN", "LEVO": "LINKS", "DESNO": "RECHTS", "NI VIDEA": "KEIN VIDEO", "NI SIGNALA – kamera izklopljena": "KEIN SIGNAL – Kamera aus",
      "ZAMRZNJENA SLIKA – ni novih sličic": "BILD EINGEFROREN – keine neuen Bilder", "Zadnja ovira": "Hindernis hinten", "Prestava": "Gang", "Video": "Video",
      "slika sveža": "Bild aktuell", "USB zajemnik ni priklopljen ali manjka python3-opencv": "USB-Grabber nicht angeschlossen oder python3-opencv fehlt",
      "Izguba video signala": "Videosignal verloren", "Vodila so približna – niso umerjena na kamero.": "Hilfslinien sind ungefähr – nicht auf die Kamera kalibriert.",
      "vklopljeno": "ein", "izklopljeno": "aus", "Glasnost": "Lautstärke", "GLASNOST": "LAUTSTÄRKE", "Zapri": "Schließen", "Nazaj": "Zurück", "Tema": "Design",
      "Kamera": "Kamera", "Radio": "Radio", "Dnevni kilometri na 0": "Tageskilometer auf 0", "Dnevni kilometri so na 0": "Tageskilometer stehen auf 0",
      "Servis opravljen": "Service erledigt", "Samodejna kamera": "Automatische Kamera", "Samodejni zemljevid": "Automatische Karte", "Umerjanje": "Kalibrierung",
      "Ustavi": "Stopp", "Predvajaj": "Abspielen", "Naslednja postaja": "Nächster Sender", "Vse postaje": "Alle Sender",
      "Ni podatka o kilometrih": "Kein Kilometerstand", "Ni povezave z mostom": "Keine interne Verbindung", "Kilometri": "Kilometerstand", "Gorivo": "Kraftstoff",
      "Temperatura motorja": "Motortemperatur", "Prava temperatura": "Tatsächliche Temperatur", "Rezervoar": "Tank",
      "Hitrost samo iz GPS": "Geschwindigkeit nur per GPS", "Izbriši umeritev": "Kalibrierung löschen", "Rezervoar je poln": "Tank ist voll",
      "Rezervoar je na pol": "Tank ist halb voll", "Lučka rezerve se je prižgala": "Reserveleuchte ging gerade an", "Umeritev izbrisana": "Kalibrierung gelöscht",
      "Izbriši: gorivo": "Löschen: Kraftstoff", "Izbriši: temperatura": "Löschen: Temperatur", "Izbriši: hitrost": "Löschen: Geschwindigkeit", "Ne": "Nein", "Da": "Ja",
      "Res?": "Sicher?", "Shranjeno": "Gespeichert", "Ni uspelo": "Fehlgeschlagen", "Ni odgovora": "Keine Antwort", "Ni meritve s tipala": "Kein Messwert vom Sensor",
      "Kilometri so že vneseni": "Kilometerstand ist schon eingegeben", "Kilometri so se vmes spremenili": "Kilometerstand hat sich inzwischen geändert",
      "Napačna vrednost": "Ungültiger Wert", "MENI": "MENÜ", "RADIO": "RADIO", "TEMA": "DESIGN", "SERVIS OPRAVLJEN": "SERVICE ERLEDIGT", "UMERJANJE": "KALIBRIERUNG",
      "GORIVO": "KRAFTSTOFF", "IZBRIŠI UMERITEV": "KALIBRIERUNG LÖSCHEN", "KILOMETRI": "KILOMETERSTAND",
      "vrti: izbira  ·  pritisni: potrdi  ·  drži: nazaj": "drehen: wählen  ·  drücken: OK  ·  halten: zurück",
      "Spremembe: drži vrtljivi gumb ali v daljincu.": "Ändern: Drehknopf gedrückt halten oder Fernbedienung nutzen.", "JEZIK": "SPRACHE", "nemščina": "Deutsch",
      "francoščina": "Französisch", "španščina": "Spanisch"}
FR = {"dnevni": "partiel", "NI PODATKOV SENZORJEV": "PAS DE DONNÉES CAPTEURS", "ČAKAM NA PODATKE …": "EN ATTENTE DE DONNÉES…",
      "NI SIGNALA GPS – HITROST JE OCENA": "PAS DE SIGNAL GPS – VITESSE ESTIMÉE",
      "KILOMETRI NISO VNESENI – vpiši jih v daljincu": "KILOMÉTRAGE NON SAISI – saisis-le dans la télécommande", "akumulator": "batterie", "Zagonski": "Moteur",
      "bivalni": "cellule", "Motor": "Moteur", "izpuh": "échapp.", "Pnevmatike": "Pneus", "Poraba": "Consommation", "doseg": "autonomie", "Višina": "Altitude",
      "naklon": "pente", "Vožnja": "Trajet", "Od tankanja": "Depuis le plein", "DALJINEC": "TÉLÉCOMMANDE", "Olje in filter": "Huile et filtre",
      "Zračni filter": "Filtre à air", "Filter goriva": "Filtre à gazole", "Zobati jermen": "Courroie de distribution", "čez": "dans", "ZAMUJEN": "DÉPASSÉ",
      "Servis zabeležen": "Entretien enregistré", "Med vožnjo ni dovoljeno": "Interdit en roulant", "Nočni način": "Mode nuit",
      "Ta stran v aplikaciji še ni narejena": "Cette page n'existe pas encore", "Svetlost": "Luminosité", "Dnevni način": "Mode jour", "Izklop čez": "Arrêt dans",
      "pritisni gumb, če ostaneš": "appuie sur le bouton pour rester", "Retro podoba": "Aspect rétro",
      "NIZEK TLAK OLJA – varno ustavite in ugasnite motor": "PRESSION D'HUILE BASSE – arrête-toi en sécurité et coupe le moteur",
      "PREGREVANJE – varno ustavite": "SURCHAUFFE – arrête-toi en sécurité", "Odprta bivalna vrata": "Porte cellule ouverte", "Izvlečena stopnica": "Marchepied sorti",
      "Priklopljen kabel 230 V": "Câble 230 V branché",
      "NIZEK NIVO HLADILNE TEKOČINE – takoj ustavite": "NIVEAU DE LIQUIDE DE REFROIDISSEMENT BAS – arrête-toi tout de suite",
      "VODA V FILTRU GORIVA – izpustite vodo iz filtra": "EAU DANS LE FILTRE À GAZOLE – purge le filtre", "GLAVA MOTORJA": "CULASSE",
      "zmanjšajte obremenitev": "réduis la charge", "VAROVALKA VENTILATORJA": "FUSIBLE VENTILATEUR", "ventilator nima napajanja": "le ventilateur n'est pas alimenté",
      "Krmilnik ventilatorjev ne odgovarja – deluje samo originalno termostikalo": "Le module des ventilateurs ne répond pas – seul le thermocontact d'origine fonctionne",
      "TLAK OLJA": "PRESSION D'HUILE", "pod mejo": "sous la limite", "TEMPERATURA HITRO NARAŠČA": "LA TEMPÉRATURE MONTE VITE",
      "ALTERNATOR NE POLNI": "L'ALTERNATEUR NE CHARGE PAS", "HITRO PADA TLAK – pnevmatika": "PERTE RAPIDE DE PRESSION – pneu",
      "Raspberry Pi se pregreva": "Raspberry Pi en surchauffe", "NI PODATKA": "PAS DE DONNÉE", "preveri tipalo": "vérifie le capteur", "temperatura": "température",
      "gorivo": "gazole", "Opozorilo": "Alerte", "SERVIS": "ENTRETIEN", "HLAJENJE": "REFROIDISSEMENT", "KAMP": "ÉTAPE", "NASTAVITVE": "RÉGLAGES",
      "Motor · živi vhodi": "Moteur · valeurs en direct", "Hitrost": "Vitesse", "Obrati": "Régime", "ocena": "estimé", "Tresljaji motorja": "Vibrations moteur",
      "Hladilna tekočina": "Liquide de refroid.", "Napetost / polnjenje": "Tension / charge", "Tlak olja": "Pression d'huile", "Temperatura olja": "Température d'huile",
      "Turbo – največ ta vožnja": "Turbo – max. ce trajet", "Bivalni del in servis": "Cellule et entretien", "Razsmernik 230 V": "Convertisseur 230 V",
      "Posodabljam program plošče – ne ugašaj kontakta": "Mise à jour de la carte – ne coupe pas le contact", "Baterija": "Batterie", "Voda": "Eau", "Plin": "Gaz",
      "Bočni naklon": "Inclinaison latérale", "Vzdolžni naklon": "Inclinaison longitudinale", "Hladilnik": "Réfrigérateur", "Sistem in dogodki": "Système et événements",
      "Podatki": "Données", "ŽIVI": "EN DIRECT", "NI PODATKOV": "PAS DE DONNÉES", "Starost podatkov": "Âge des données", "Pi temperatura": "Température Pi",
      "Različica": "Version", "Brez dogodkov": "Aucun événement", "ZGODOVINA OPOZORIL": "HISTORIQUE DES ALERTES", "Temperatura in nivo": "Température et niveau",
      "Glava motorja": "Culasse", "Nivo v posodi": "Niveau du vase", "V redu": "OK", "NIZEK!": "BAS !", "Ventilatorja": "Ventilateurs", "Ventilator": "Ventilateur",
      "VRTI SE": "EN MARCHE", "miruje": "à l'arrêt", "VKLOP": "ON", "IZKLOP": "OFF", "Stanje in varnost": "État et sécurité",
      "Varovalka ventilator": "Fusible ventilateur", "PREGORELA / ni napetosti": "GRILLÉ / pas de tension", "Čas delovanja V1 / V2": "Marche V1 / V2",
      "Krmilnik": "Module", "Odziva se": "Répond", "NE ODGOVARJA": "NE RÉPOND PAS", "Krmilnik hlajenja ni priklopljen": "Module de refroidissement non branché",
      "Originalni termostikali ostaneta priklopljeni.": "Les thermocontacts d'origine restent branchés.", "Bivalna baterija": "Batterie cellule",
      "Napolnjenost": "Charge", "Napetost": "Tension", "Tok": "Courant", "360° · ptičja perspektiva": "360° · vue de dessus", "Izbrana kamera": "Caméra choisie",
      "Manevriranje": "Manœuvre", "360° sestavljeno sliko priključi prek AVM video izhoda": "Branche l'image 360° par la sortie vidéo AVM",
      "risba – razdalja s tipala zadaj": "dessin – distance du capteur arrière", "Libela – ravnanje vozila": "Niveau – mise à plat",
      "Bivalni akumulator": "Batterie cellule", "Temperature": "Températures", "Plin (LPG)": "Gaz (GPL)", "Nevarnost zmrzali": "Risque de gel",
      "Menjava olja čez": "Vidange dans", "Menjava olja": "Vidange", "levo–desno": "gauche–droite", "spredaj–zadaj": "avant–arrière",
      "Vozilo je ravno": "Le véhicule est à plat", "Podloži označena kolesa": "Cale les roues indiquées", "Ni podatka o bateriji": "Pas de données batterie",
      "Sončne celice": "Solaire", "Polni se": "En charge", "Zdrži še": "Tient encore", "dni": "j", "Voda, plin, temperature": "Eau, gaz, températures",
      "Čista voda": "Eau propre", "Odpadna voda": "Eaux grises", "Zunaj": "Extérieur", "Znotraj": "Intérieur", "Libela": "Niveau", "Bočno": "Latéral",
      "Vzdolžno": "Longitudinal", "razlika": "écart", "Ni tipala nagiba": "Pas de capteur d'inclinaison", "RAVNO": "À PLAT", "Prikaz": "Affichage", "Jezik": "Langue",
      "Enote": "Unités", "Glasovna opozorila": "Alertes vocales", "Varovanje ob parkiranju": "Surveillance à l'arrêt", "Samodejni prikaz kamer": "Caméras automatiques",
      "Samodejni zemljevid med vožnjo": "Carte auto en roulant", "DA": "OUI", "NE": "NON", "Zaščita motorja – meje": "Protection moteur – limites",
      "EGT opozorilo": "Alerte EGT", "Tlak olja v prostem teku": "Pression d'huile au ralenti", "Tlak olja nad 1200 /min": "Pression d'huile > 1200 tr",
      "Najmanjša napetost polnjenja": "Tension de charge min.", "Najhitrejši dvig temperature": "Hausse max. de température", "Aplikacija": "Application",
      "Zaslon": "Écran", "Daljinec": "Télécommande", "povezan": "connectée", "ni povezan": "non connectée",
      "Spremembe nastavitev: v daljincu na telefonu.": "Pour modifier les réglages : télécommande sur le téléphone.",
      "Nazaj na števec: v daljincu izberi Vožnja.": "Retour au compteur : choisis Conduite dans la télécommande.", "slovenščina": "Slovène", "angleščina": "Anglais",
      "italijanščina": "Italien", "Servis": "Entretien", "ni zabeležen": "non enregistré", "Radio ustavljen": "Radio arrêtée", "predvaja": "en lecture",
      "ni predvajalnika (namesti mpv)": "pas de lecteur (installe mpv)", "ni povezave s postajo": "pas de connexion à la station", "Varovanje": "Surveillance",
      "zaznano gibanje ob avtodomu": "mouvement détecté près du camping-car", "preizkus – zaznano gibanje": "test – mouvement détecté",
      "telefon ni povezan (Smer)": "téléphone non connecté (Smer)", "Varovanje vklopljeno": "Surveillance activée", "Nova različica števca": "Nouvelle version",
      "namestila se bo, ko bo avtodom parkiran": "sera installée une fois le camping-car garé", "Nameščam različico": "Installation de la version",
      "Poslušam …": "J'écoute…", "Glasovni ukaz": "Commande vocale", "Te teme v aplikaciji ni": "Ce thème n'existe pas", "Retro (glavna)": "Rétro (principal)",
      "Osrednji merilnik": "Cadran central", "Odprti loki": "Arcs ouverts", "Vodoravni lok": "Arc horizontal", "Trak obratov": "Ruban de régime",
      "Avtodom": "Camping-car", "Globina 3D": "Relief 3D", "NAVIGACIJA": "NAVIGATION", "Ni poti": "Pas d'itinéraire",
      "Pot pošlji iz aplikacije Smer na telefonu.": "Envoie un itinéraire depuis l'app Smer du téléphone.", "Prihod": "Arrivée", "Radar": "Radar",
      "IZVEN POTI": "HORS ITINÉRAIRE", "Cilj": "Destination", "Naprej": "Tout droit", "Pot iz Smeri": "Itinéraire de Smer", "Navigacija končana": "Navigation terminée",
      "KODA ZA SMER": "CODE POUR SMER", "Telefon povezan s števcem": "Téléphone connecté au compteur", "ni zemljevida (ni povezave)": "pas de carte (pas de connexion)",
      "nalagam zemljevid": "chargement de la carte", "ni signala GPS – lega je ocena": "pas de signal GPS – position estimée", "omejitev": "limite", "čez ": "dans ",
      "KAMERA": "CAMÉRA", "ZADAJ": "ARRIÈRE", "LEVO": "GAUCHE", "DESNO": "DROITE", "NI VIDEA": "PAS DE VIDÉO",
      "NI SIGNALA – kamera izklopljena": "PAS DE SIGNAL – caméra éteinte", "ZAMRZNJENA SLIKA – ni novih sličic": "IMAGE FIGÉE – aucune nouvelle image",
      "Zadnja ovira": "Obstacle arrière", "Prestava": "Rapport", "Video": "Vidéo", "slika sveža": "image en direct",
      "USB zajemnik ni priklopljen ali manjka python3-opencv": "Capture USB non branchée ou python3-opencv manquant", "Izguba video signala": "Signal vidéo perdu",
      "Vodila so približna – niso umerjena na kamero.": "Lignes de guidage approximatives – non étalonnées.", "vklopljeno": "ON", "izklopljeno": "OFF",
      "Glasnost": "Volume", "GLASNOST": "VOLUME", "Zapri": "Fermer", "Nazaj": "Retour", "Tema": "Thème", "Kamera": "Caméra", "Radio": "Radio",
      "Dnevni kilometri na 0": "Remettre le partiel à 0", "Dnevni kilometri so na 0": "Partiel remis à 0", "Servis opravljen": "Entretien fait",
      "Samodejna kamera": "Caméra automatique", "Samodejni zemljevid": "Carte automatique", "Umerjanje": "Étalonnage", "Ustavi": "Arrêter", "Predvajaj": "Lecture",
      "Naslednja postaja": "Station suivante", "Vse postaje": "Toutes les stations", "Ni podatka o kilometrih": "Pas de kilométrage",
      "Ni povezave z mostom": "Pas de liaison interne", "Kilometri": "Kilométrage", "Gorivo": "Gazole", "Temperatura motorja": "Température moteur",
      "Prava temperatura": "Température réelle", "Rezervoar": "Réservoir", "Hitrost samo iz GPS": "Vitesse par GPS seul", "Izbriši umeritev": "Effacer l'étalonnage",
      "Rezervoar je poln": "Le réservoir est plein", "Rezervoar je na pol": "Le réservoir est à moitié",
      "Lučka rezerve se je prižgala": "Le témoin de réserve vient de s'allumer", "Umeritev izbrisana": "Étalonnage effacé", "Izbriši: gorivo": "Effacer : gazole",
      "Izbriši: temperatura": "Effacer : température", "Izbriši: hitrost": "Effacer : vitesse", "Ne": "Non", "Da": "Oui", "Res?": "Sûr ?", "Shranjeno": "Enregistré",
      "Ni uspelo": "Échec", "Ni odgovora": "Pas de réponse", "Ni meritve s tipala": "Pas de mesure du capteur", "Kilometri so že vneseni": "Kilométrage déjà saisi",
      "Kilometri so se vmes spremenili": "Le kilométrage a changé entre-temps", "Napačna vrednost": "Valeur non valide", "MENI": "MENU", "RADIO": "RADIO",
      "TEMA": "THÈME", "SERVIS OPRAVLJEN": "ENTRETIEN FAIT", "UMERJANJE": "ÉTALONNAGE", "GORIVO": "GAZOLE", "IZBRIŠI UMERITEV": "EFFACER L'ÉTALONNAGE",
      "KILOMETRI": "KILOMÉTRAGE", "vrti: izbira  ·  pritisni: potrdi  ·  drži: nazaj": "tourner : choix  ·  appui : OK  ·  maintenir : retour",
      "Spremembe: drži vrtljivi gumb ali v daljincu.": "Pour modifier : maintiens le bouton ou utilise la télécommande.", "JEZIK": "LANGUE", "nemščina": "Allemand",
      "francoščina": "Français", "španščina": "Espagnol"}
ES = {"dnevni": "parcial", "NI PODATKOV SENZORJEV": "SIN DATOS DE SENSORES", "ČAKAM NA PODATKE …": "ESPERANDO DATOS…",
      "NI SIGNALA GPS – HITROST JE OCENA": "SIN SEÑAL GPS – VELOCIDAD ESTIMADA",
      "KILOMETRI NISO VNESENI – vpiši jih v daljincu": "KILOMETRAJE SIN INTRODUCIR – ponlo desde el mando", "akumulator": "batería", "Zagonski": "Motor",
      "bivalni": "vivienda", "Motor": "Motor", "izpuh": "escape", "Pnevmatike": "Neumáticos", "Poraba": "Consumo", "doseg": "autonomía", "Višina": "Altitud",
      "naklon": "pendiente", "Vožnja": "Viaje", "Od tankanja": "Desde el lleno", "DALJINEC": "MANDO", "Olje in filter": "Aceite y filtro",
      "Zračni filter": "Filtro de aire", "Filter goriva": "Filtro de gasóleo", "Zobati jermen": "Correa de distribución", "čez": "en", "ZAMUJEN": "VENCIDO",
      "Servis zabeležen": "Revisión registrada", "Med vožnjo ni dovoljeno": "No permitido en marcha", "Nočni način": "Modo noche",
      "Ta stran v aplikaciji še ni narejena": "Esta página aún no existe", "Svetlost": "Brillo", "Dnevni način": "Modo día", "Izklop čez": "Apagado en",
      "pritisni gumb, če ostaneš": "pulsa el mando para seguir", "Retro podoba": "Aspecto retro",
      "NIZEK TLAK OLJA – varno ustavite in ugasnite motor": "PRESIÓN DE ACEITE BAJA – para en lugar seguro y apaga el motor",
      "PREGREVANJE – varno ustavite": "SOBRECALENTAMIENTO – para en lugar seguro", "Odprta bivalna vrata": "Puerta de la vivienda abierta",
      "Izvlečena stopnica": "Escalón desplegado", "Priklopljen kabel 230 V": "Cable de 230 V conectado",
      "NIZEK NIVO HLADILNE TEKOČINE – takoj ustavite": "NIVEL DE REFRIGERANTE BAJO – para enseguida",
      "VODA V FILTRU GORIVA – izpustite vodo iz filtra": "AGUA EN EL FILTRO DE GASÓLEO – purga el filtro", "GLAVA MOTORJA": "CULATA",
      "zmanjšajte obremenitev": "reduce la carga", "VAROVALKA VENTILATORJA": "FUSIBLE DEL VENTILADOR", "ventilator nima napajanja": "el ventilador no tiene corriente",
      "Krmilnik ventilatorjev ne odgovarja – deluje samo originalno termostikalo": "El módulo de ventiladores no responde – solo funciona el termocontacto original",
      "TLAK OLJA": "PRESIÓN DE ACEITE", "pod mejo": "bajo el límite", "TEMPERATURA HITRO NARAŠČA": "LA TEMPERATURA SUBE RÁPIDO",
      "ALTERNATOR NE POLNI": "EL ALTERNADOR NO CARGA", "HITRO PADA TLAK – pnevmatika": "PÉRDIDA RÁPIDA DE PRESIÓN – neumático",
      "Raspberry Pi se pregreva": "Raspberry Pi sobrecalentado", "NI PODATKA": "SIN DATO", "preveri tipalo": "revisa el sensor", "temperatura": "temperatura",
      "gorivo": "gasóleo", "Opozorilo": "Aviso", "SERVIS": "MANTENIMIENTO", "HLAJENJE": "REFRIGERACIÓN", "KAMP": "ACAMPADA", "NASTAVITVE": "AJUSTES",
      "Motor · živi vhodi": "Motor · valores actuales", "Hitrost": "Velocidad", "Obrati": "Revoluciones", "ocena": "estimado",
      "Tresljaji motorja": "Vibraciones del motor", "Hladilna tekočina": "Refrigerante", "Napetost / polnjenje": "Tensión / carga", "Tlak olja": "Presión de aceite",
      "Temperatura olja": "Temperatura de aceite", "Turbo – največ ta vožnja": "Turbo – máx. este viaje", "Bivalni del in servis": "Vivienda y mantenimiento",
      "Razsmernik 230 V": "Inversor 230 V", "Posodabljam program plošče – ne ugašaj kontakta": "Actualizando la placa – no quites el contacto", "Baterija": "Batería",
      "Voda": "Agua", "Plin": "Gas", "Bočni naklon": "Inclinación lateral", "Vzdolžni naklon": "Inclinación longitudinal", "Hladilnik": "Nevera",
      "Sistem in dogodki": "Sistema y eventos", "Podatki": "Datos", "ŽIVI": "ACTIVOS", "NI PODATKOV": "SIN DATOS", "Starost podatkov": "Antigüedad de datos",
      "Pi temperatura": "Temperatura Pi", "Različica": "Versión", "Brez dogodkov": "Sin eventos", "ZGODOVINA OPOZORIL": "HISTORIAL DE AVISOS",
      "Temperatura in nivo": "Temperatura y nivel", "Glava motorja": "Culata", "Nivo v posodi": "Nivel en el vaso", "V redu": "OK", "NIZEK!": "¡BAJO!",
      "Ventilatorja": "Ventiladores", "Ventilator": "Ventilador", "VRTI SE": "EN MARCHA", "miruje": "parado", "VKLOP": "ON", "IZKLOP": "OFF",
      "Stanje in varnost": "Estado y seguridad", "Varovalka ventilator": "Fusible ventilador", "PREGORELA / ni napetosti": "FUNDIDO / sin tensión",
      "Čas delovanja V1 / V2": "Marcha V1 / V2", "Krmilnik": "Módulo", "Odziva se": "Responde", "NE ODGOVARJA": "NO RESPONDE",
      "Krmilnik hlajenja ni priklopljen": "Módulo de refrigeración no conectado",
      "Originalni termostikali ostaneta priklopljeni.": "Los termocontactos originales siguen conectados.", "Bivalna baterija": "Batería auxiliar",
      "Napolnjenost": "Carga", "Napetost": "Tensión", "Tok": "Corriente", "360° · ptičja perspektiva": "360° · vista aérea", "Izbrana kamera": "Cámara elegida",
      "Manevriranje": "Maniobra", "360° sestavljeno sliko priključi prek AVM video izhoda": "Conecta la imagen 360° por la salida de vídeo AVM",
      "risba – razdalja s tipala zadaj": "dibujo – distancia del sensor trasero", "Libela – ravnanje vozila": "Nivel – nivelar el vehículo",
      "Bivalni akumulator": "Batería auxiliar", "Temperature": "Temperaturas", "Plin (LPG)": "Gas (GLP)", "Nevarnost zmrzali": "Riesgo de heladas",
      "Menjava olja čez": "Cambio de aceite en", "Menjava olja": "Cambio de aceite", "levo–desno": "izquierda–derecha", "spredaj–zadaj": "delante–detrás",
      "Vozilo je ravno": "El vehículo está nivelado", "Podloži označena kolesa": "Calza las ruedas marcadas", "Ni podatka o bateriji": "Sin datos de batería",
      "Sončne celice": "Solar", "Polni se": "Cargando", "Zdrži še": "Dura aún", "dni": "días", "Voda, plin, temperature": "Agua, gas, temperaturas",
      "Čista voda": "Agua limpia", "Odpadna voda": "Aguas grises", "Zunaj": "Exterior", "Znotraj": "Interior", "Libela": "Nivel", "Bočno": "Lateral",
      "Vzdolžno": "Longitudinal", "razlika": "diferencia", "Ni tipala nagiba": "Sin sensor de inclinación", "RAVNO": "NIVELADO", "Prikaz": "Pantalla", "Jezik": "Idioma",
      "Enote": "Unidades", "Glasovna opozorila": "Avisos por voz", "Varovanje ob parkiranju": "Vigilancia aparcado", "Samodejni prikaz kamer": "Cámaras automáticas",
      "Samodejni zemljevid med vožnjo": "Mapa automático en marcha", "DA": "SÍ", "NE": "NO", "Zaščita motorja – meje": "Protección del motor – límites",
      "EGT opozorilo": "Aviso EGT", "Tlak olja v prostem teku": "Presión de aceite al ralentí", "Tlak olja nad 1200 /min": "Presión de aceite > 1200 rpm",
      "Najmanjša napetost polnjenja": "Tensión mínima de carga", "Najhitrejši dvig temperature": "Subida máx. de temperatura", "Aplikacija": "Aplicación",
      "Zaslon": "Pantalla", "Daljinec": "Mando", "povezan": "conectado", "ni povezan": "no conectado",
      "Spremembe nastavitev: v daljincu na telefonu.": "Para cambiar ajustes: usa el mando del teléfono.",
      "Nazaj na števec: v daljincu izberi Vožnja.": "Volver al cuadro: elige Conducción en el mando.", "slovenščina": "Esloveno", "angleščina": "Inglés",
      "italijanščina": "Italiano", "Servis": "Mantenimiento", "ni zabeležen": "sin registrar", "Radio ustavljen": "Radio parada", "predvaja": "sonando",
      "ni predvajalnika (namesti mpv)": "sin reproductor (instala mpv)", "ni povezave s postajo": "sin conexión con la emisora", "Varovanje": "Vigilancia",
      "zaznano gibanje ob avtodomu": "movimiento detectado junto a la autocaravana", "preizkus – zaznano gibanje": "prueba – movimiento detectado",
      "telefon ni povezan (Smer)": "teléfono no conectado (Smer)", "Varovanje vklopljeno": "Vigilancia activada", "Nova različica števca": "Nueva versión",
      "namestila se bo, ko bo avtodom parkiran": "se instalará con la autocaravana aparcada", "Nameščam različico": "Instalando versión", "Poslušam …": "Escuchando…",
      "Glasovni ukaz": "Comando de voz", "Te teme v aplikaciji ni": "Este tema no existe", "Retro (glavna)": "Retro (principal)", "Osrednji merilnik": "Reloj central",
      "Odprti loki": "Arcos abiertos", "Vodoravni lok": "Arco horizontal", "Trak obratov": "Cinta de revoluciones", "Avtodom": "Autocaravana",
      "Globina 3D": "Profundidad 3D", "NAVIGACIJA": "NAVEGACIÓN", "Ni poti": "Sin ruta",
      "Pot pošlji iz aplikacije Smer na telefonu.": "Envía una ruta desde la app Smer del teléfono.", "Prihod": "Llegada", "Radar": "Radar",
      "IZVEN POTI": "FUERA DE RUTA", "Cilj": "Destino", "Naprej": "Recto", "Pot iz Smeri": "Ruta de Smer", "Navigacija končana": "Navegación terminada",
      "KODA ZA SMER": "CÓDIGO PARA SMER", "Telefon povezan s števcem": "Teléfono conectado al cuadro", "ni zemljevida (ni povezave)": "sin mapa (sin conexión)",
      "nalagam zemljevid": "cargando mapa", "ni signala GPS – lega je ocena": "sin señal GPS – posición estimada", "omejitev": "límite", "čez ": "en ",
      "KAMERA": "CÁMARA", "ZADAJ": "DETRÁS", "LEVO": "IZQUIERDA", "DESNO": "DERECHA", "NI VIDEA": "SIN VÍDEO",
      "NI SIGNALA – kamera izklopljena": "SIN SEÑAL – cámara apagada", "ZAMRZNJENA SLIKA – ni novih sličic": "IMAGEN CONGELADA – sin imágenes nuevas",
      "Zadnja ovira": "Obstáculo trasero", "Prestava": "Marcha", "Video": "Vídeo", "slika sveža": "imagen actual",
      "USB zajemnik ni priklopljen ali manjka python3-opencv": "Capturadora USB sin conectar o falta python3-opencv", "Izguba video signala": "Señal de vídeo perdida",
      "Vodila so približna – niso umerjena na kamero.": "Líneas de guía aproximadas – sin calibrar con la cámara.", "vklopljeno": "ON", "izklopljeno": "OFF",
      "Glasnost": "Volumen", "GLASNOST": "VOLUMEN", "Zapri": "Cerrar", "Nazaj": "Atrás", "Tema": "Tema", "Kamera": "Cámara", "Radio": "Radio",
      "Dnevni kilometri na 0": "Poner el parcial a 0", "Dnevni kilometri so na 0": "Parcial puesto a 0", "Servis opravljen": "Revisión hecha",
      "Samodejna kamera": "Cámara automática", "Samodejni zemljevid": "Mapa automático", "Umerjanje": "Calibración", "Ustavi": "Parar", "Predvajaj": "Reproducir",
      "Naslednja postaja": "Emisora siguiente", "Vse postaje": "Todas las emisoras", "Ni podatka o kilometrih": "Sin dato de kilometraje",
      "Ni povezave z mostom": "Sin conexión interna", "Kilometri": "Kilometraje", "Gorivo": "Gasóleo", "Temperatura motorja": "Temperatura del motor",
      "Prava temperatura": "Temperatura real", "Rezervoar": "Depósito", "Hitrost samo iz GPS": "Velocidad solo por GPS", "Izbriši umeritev": "Borrar calibración",
      "Rezervoar je poln": "El depósito está lleno", "Rezervoar je na pol": "El depósito está a la mitad",
      "Lučka rezerve se je prižgala": "Se acaba de encender la reserva", "Umeritev izbrisana": "Calibración borrada", "Izbriši: gorivo": "Borrar: gasóleo",
      "Izbriši: temperatura": "Borrar: temperatura", "Izbriši: hitrost": "Borrar: velocidad", "Ne": "No", "Da": "Sí", "Res?": "¿Seguro?", "Shranjeno": "Guardado",
      "Ni uspelo": "Error", "Ni odgovora": "Sin respuesta", "Ni meritve s tipala": "Sin lectura del sensor", "Kilometri so že vneseni": "El kilometraje ya está puesto",
      "Kilometri so se vmes spremenili": "El kilometraje ha cambiado mientras tanto", "Napačna vrednost": "Valor no válido", "MENI": "MENÚ", "RADIO": "RADIO",
      "TEMA": "TEMA", "SERVIS OPRAVLJEN": "REVISIÓN HECHA", "UMERJANJE": "CALIBRACIÓN", "GORIVO": "GASÓLEO", "IZBRIŠI UMERITEV": "BORRAR CALIBRACIÓN",
      "KILOMETRI": "KILOMETRAJE", "vrti: izbira  ·  pritisni: potrdi  ·  drži: nazaj": "girar: elegir  ·  pulsar: OK  ·  mantener: atrás",
      "Spremembe: drži vrtljivi gumb ali v daljincu.": "Para cambiar: mantén pulsado el mando o usa el teléfono.", "JEZIK": "IDIOMA", "nemščina": "Alemán",
      "francoščina": "Francés", "španščina": "Español"}
PREVODI = {"it": IT, "de": DE, "fr": FR, "es": ES}          # angleščina je rezerva
JEZIKI = (("sl", "slovenščina", "Slovenščina"), ("en", "angleščina", "English"), ("it", "italijanščina", "Italiano"), ("de", "nemščina", "Deutsch"),
          ("fr", "francoščina", "Français"), ("es", "španščina", "Español"))     # oznaka, ključ, lastno ime


def tr(jezik, b):
    return b if jezik == "sl" else PREVODI.get(jezik, EN).get(b, EN.get(b, b))


class AppNast:
    """Nastavitve aplikacije, ki morajo preživeti ponovni zagon (app_stanje.json)."""
    PRIVZETO = {"night": False, "lang": "sl", "enota": "km", "servis": {}, "sentry": False, "voice": False, "auto": True, "zemauto": True, "radioI": 0, "ckey": "", "cmdN": 0, "tema": "retroskin", "zaslon": [], "daljinec_ok": False, "hlajenje": False, "svD": 1.0, "svN": .55, "glasn": 70}

    def __init__(self, mapa=None):
        self.pot = os.path.join(mapa or HERE, "app_stanje.json")
        self.d = dict(self.PRIVZETO)
        try:
            with open(self.pot) as f:
                o = json.load(f)
            if isinstance(o, dict):
                self.d.update({k: v for k, v in o.items() if k in self.PRIVZETO and type(v) is type(self.PRIVZETO[k])})
        except (OSError, ValueError):
            pass

    def __getitem__(self, k):
        return self.d[k]

    def nastavi(self, k, v):
        self.d[k] = v
        try:
            tmp = self.pot + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.d, f, ensure_ascii=False)
            os.replace(tmp, self.pot)
        except OSError as e:
            log("Nastavitev ni bilo mogoče shraniti:", e)

VEL_STRANI = 16.5                            # višina strani / velikost besedila na straneh (manjše število = večje besedilo)
# krepka ozka pisava: na zaslonu v vozilu se tanka slabo vidi
PISAVE = {False: ["liberation/LiberationSansNarrow-Bold.ttf", "liberation2/LiberationSansNarrow-Bold.ttf",
                  "dejavu/DejaVuSansCondensed-Bold.ttf", "liberation/LiberationSans-Bold.ttf", "dejavu/DejaVuSans-Bold.ttf"],
          True: ["liberation/LiberationSansNarrow-BoldItalic.ttf", "liberation2/LiberationSansNarrow-BoldItalic.ttf",
                 "dejavu/DejaVuSansCondensed-BoldOblique.ttf", "liberation/LiberationSans-BoldItalic.ttf", "dejavu/DejaVuSans-BoldOblique.ttf"]}


def log(*a):
    print("[%.2f s]" % (time.time() - T_ZAGON), *a, flush=True)


def pw(arr, f):
    f = max(0.0, min(1.0, f)) * (len(arr) - 1)
    i = min(len(arr) - 2, int(f))
    return arr[i] + (arr[i + 1] - arr[i]) * (f - i)


DEC = ","                                    # decimalni znak: vejica v slovenščini, pika v angleščini


def visina_sonca(lat, lon, ura):
    """Višina sonca nad obzorjem v stopinjah (ura: sekunde od 1. 1. 1970, UTC). Točnost okoli pol stopinje – dovolj za dan/noč."""
    d = ura / 86400.0 - 10957.5                                   # dni od 1. 1. 2000 opoldne
    g = math.radians((357.529 + 0.98560028 * d) % 360)
    lam = math.radians((280.459 + 0.98564736 * d) % 360 + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    eps = math.radians(23.439 - 0.00000036 * d)
    dek = math.asin(math.sin(eps) * math.sin(lam))
    rekt = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    kot = math.radians((280.46061837 + 360.98564736629 * d + lon) % 360) - rekt
    f = math.radians(lat)
    return math.degrees(math.asin(math.sin(f) * math.sin(dek) + math.cos(f) * math.cos(dek) * math.cos(kot)))


def nastavi_jezik(jezik):
    global DEC
    DEC = "." if jezik == "en" else ","


KM_MI = 0.621371192
MILJE = False                                # enote prikaza; meritve in shranjene vrednosti so vedno v kilometrih


def nastavi_enote(enota):
    global MILJE
    MILJE = enota == "mi"


def enot(km):
    """Kilometri (ali km/h) v prikazani enoti."""
    return km * KM_MI if MILJE else km


def celi(km):
    """Stanje števca kot celo število v prikazani enoti (majhen dodatek: vpisane milje se po pretvorbi pokažejo enake)."""
    return int(km * KM_MI + 1e-4) if MILJE else int(km)


def ed():
    return "mi" if MILJE else "km"


def eh():
    return "mph" if MILJE else "km/h"


def kratka(m, korak=10):
    """Kratka razdalja v metrih ali jardih, zaokrožena."""
    return "%d yd" % (round(m * 1.0936 / korak) * korak) if MILJE else "%d m" % (round(m / korak) * korak)


def omejitev(kmh):
    """Omejitev hitrosti v prikazani enoti: britanske omejitve (30, 40 … mph) pridejo iz zemljevida v km/h, zato na najbližjih 5, če je blizu."""
    if not MILJE:
        return int(kmh)
    v = kmh * KM_MI
    return int(round(v / 5) * 5) if abs(v - round(v / 5) * 5) < .7 else int(round(v))


def poraba_b(l100):
    """Poraba: l/100 km ali britanske milje na galono."""
    return "%s mpg" % fmt(282.481 / l100, 0) if MILJE and l100 > 0 else "%s l/100 km" % fmt(l100)


def fmt(v, d=1):
    return ("%.*f" % (d, v)).replace(".", DEC)


def nastavitve():
    try:
        with open(os.path.join(HERE, "nastavitve.json")) as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


class Zgodovina:
    """Zgodovina opozoril (zadnjih 50), shranjena v app_zgodovina.json."""

    def __init__(self, mapa=None):
        self.pot = os.path.join(mapa or HERE, "app_zgodovina.json")
        try:
            with open(self.pot) as f:
                o = json.load(f)
            self.v = [str(x) for x in o][:50] if isinstance(o, list) else []
        except (OSError, ValueError):
            self.v = []

    def dodaj(self, besedilo, km, t):
        self.v.insert(0, "%s · %d %s · %s" % (time.strftime("%d. %m. %Y %H:%M", time.localtime(t)), celi(km), ed(), besedilo))
        del self.v[50:]
        try:
            tmp = self.pot + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.v, f, ensure_ascii=False)
            os.replace(tmp, self.pot)
        except OSError:
            pass


RADIO_PRIVZETO = [{"n": "Val 202", "u": "https://mp3.rtvslo.si/val202"}, {"n": "Radio Koper", "u": "https://mp3.rtvslo.si/rakp"},
                  {"n": "Prvi", "u": "https://mp3.rtvslo.si/ra1"}]


class Radio:
    """Spletni radio prek mpv (ali cvlc / ffplay). Postaje: privzete kot v brskalniku ali radio.json ob aplikaciji
    ([{"n": ime, "u": naslov}, …]). Predvajalnik teče kot ločen program, zato števca ne more ustaviti."""
    UKAZI = (("mpv", ["--no-video", "--really-quiet", "--no-terminal", "--force-media-title=hymer-radio"]), ("cvlc", ["--no-video", "--quiet"]),
             ("ffplay", ["-nodisp", "-loglevel", "quiet"]))

    def __init__(self, mapa=None, i=0):
        self.postaje = list(RADIO_PRIVZETO)
        try:
            with open(os.path.join(mapa or HERE, "radio.json")) as f:
                o = json.load(f)
            p = [{"n": str(x["n"])[:40], "u": x["u"]} for x in o if isinstance(x, dict) and x.get("n") and re.match(r"https?://", str(x.get("u", "")))]
            if p:
                self.postaje = p[:100]
        except (OSError, ValueError, TypeError, KeyError):
            pass
        self.i = i % len(self.postaje) if isinstance(i, int) else 0
        self.on, self.p, self.od, self.napaka = False, None, 0.0, ""
        self.glasnost, self.vtic = 70, os.path.join(tempfile.gettempdir(), "hymer-radio-%d.sock" % os.getpid())
        self.zazeni = self._zazeni

    def _zazeni(self, naslov):
        for prog, arg in self.UKAZI:
            pot = shutil.which(prog)
            if pot:
                g = {"mpv": ["--volume=%d" % self.glasnost, "--input-ipc-server=" + self.vtic], "cvlc": ["--gain", "%.2f" % (self.glasnost / 100.0)],
                     "ffplay": ["-volume", str(self.glasnost)]}[prog]
                return subprocess.Popen([pot] + arg + g + [naslov], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return None

    def glasno(self, v):
        """Glasnost 0..100. Pri mpv se spremeni takoj med predvajanjem, pri drugih predvajalnikih ob naslednjem zagonu postaje."""
        self.glasnost = min(100, max(0, int(v)))
        if self.p is None:
            return False
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as z:
                z.settimeout(.1)
                z.connect(self.vtic)
                z.sendall((json.dumps({"command": ["set_property", "volume", self.glasnost]}) + "\n").encode())
            return True
        except (OSError, AttributeError):
            return False

    def ustavi(self):
        p, self.p = self.p, None
        if p is not None and p.poll() is None:
            try:
                p.terminate()
                p.wait(timeout=1.5)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass

    def predvajaj(self, on, t=None):
        self.ustavi()
        self.on, self.napaka, self.od = bool(on), "", time.time() if t is None else t
        if on:
            try:
                self.p = self.zazeni(self.postaje[self.i]["u"])
            except OSError:
                self.p = None
            if self.p is None:
                self.on, self.napaka = False, "ni predvajalnika (namesti mpv)"
        return self.on

    def izberi(self, i, t=None):
        self.i = i % len(self.postaje)
        return self.predvajaj(True, t)

    def naslednja(self, t=None):
        self.i = (self.i + 1) % len(self.postaje)
        if self.on:
            self.predvajaj(True, t)

    def preveri(self, t):
        """Če se je predvajalnik sam končal (ni povezave), poskusi znova čez 15 s."""
        if self.on and self.p is not None and self.p.poll() is not None:
            self.p, self.napaka, self.od = None, "ni povezave s postajo", t
        elif self.on and self.p is None and t - self.od > 15:
            self.predvajaj(True, t)
            self.napaka = self.napaka or ""

    def ime(self):
        return self.postaje[self.i]["n"]


def _rad(x):
    return x * math.pi / 180


def razdalja_m(a, b):
    q = math.sin(_rad(b[0] - a[0]) / 2) ** 2 + math.cos(_rad(a[0])) * math.cos(_rad(b[0])) * math.sin(_rad(b[1] - a[1]) / 2) ** 2
    return 12742000 * math.asin(math.sqrt(min(1.0, q)))


def smer_stopinje(a, b):
    y = math.sin(_rad(b[1] - a[1])) * math.cos(_rad(b[0]))
    x = math.cos(_rad(a[0])) * math.sin(_rad(b[0])) - math.sin(_rad(a[0])) * math.cos(_rad(b[0])) * math.cos(_rad(b[1] - a[1]))
    return (math.degrees(math.atan2(y, x)) + 360) % 360


class Navigacija:
    """Vodenje po poti iz aplikacije Smer (enaka računica kot rnLoad / rnLocate / rnStep v index.html).
    Aplikacija NE riše zemljevida – pokaže pot kot črto, naslednji zavoj, razdaljo, prihod, omejitev in radarje."""

    def __init__(self):
        self.pot, self.t, self.v = None, 0, 0
        self.rs, self.hdg, self.lega, self.odmik = 0.0, 0.0, None, 0.0
        self.lim, self.cams = [], []
        self.z = threading.Lock()
        self.fiks, self.fiks_star, self.rs_fiks = None, 0.0, 0.0   # zadnja prava lega z GPS-a in njena starost
        self.lega_p, self.hdg_p, self.rs_p = None, None, 0.0       # lega za prikaz: med dvema legama GPS-a teče naprej s hitrostjo
        self._plo = (None, ())

    @staticmethod
    def _veljavna(j):
        c = j.get("coords")
        if not isinstance(c, list) or not 2 <= len(c) <= 8000:
            return False
        st = lambda v: not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)
        return all(isinstance(p, list) and len(p) >= 2 and st(p[0]) and st(p[1]) and -90 <= p[0] <= 90 and -180 <= p[1] <= 180 for p in c)

    def nalozi(self, j):
        if not isinstance(j, dict) or not self._veljavna(j):
            return False
        c = [(float(p[0]), float(p[1])) for p in j["coords"]]
        cum = j.get("cum")
        if not (isinstance(cum, list) and len(cum) == len(c) and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in cum)
                and all(cum[i] <= cum[i + 1] for i in range(len(cum) - 1))):
            cum = [0.0]
            for i in range(1, len(c)):
                cum.append(cum[-1] + razdalja_m(c[i - 1], c[i]))
        koraki = []
        for k in j.get("steps") or []:
            if isinstance(k, dict) and isinstance(k.get("at"), (int, float)) and not isinstance(k.get("at"), bool):
                koraki.append({"at": float(k["at"]), "t": str(k.get("t", "")), "m": str(k.get("m", "")), "txt": str(k.get("txt", ""))[:90]})
        with self.z:
            self.pot = {"coords": c, "cum": [float(x) for x in cum], "steps": sorted(koraki, key=lambda k: k["at"]),
                        "name": str(j.get("name", ""))[:120], "duration": float(j["duration"]) if isinstance(j.get("duration"), (int, float)) else 0.0}
            self.t, self.rs, self.lega, self.odmik = j.get("t", 0), 0.0, c[0], 0.0
            self.hdg = smer_stopinje(c[0], self._na(30.0))
            self.lega_p, self.hdg_p, self.rs_p, self.fiks, self._plo = c[0], self.hdg, 0.0, None, (None, ())
            self.lim, self.cams = [], []
        self.dodatki(j)
        return True

    def dodatki(self, j):
        st = lambda v: not isinstance(v, bool) and isinstance(v, (int, float))
        with self.z:
            if isinstance(j.get("lim"), list):
                self.lim = [x for x in j["lim"] if isinstance(x, list) and len(x) >= 3 and all(st(v) for v in x[:3])][:4000]
            if isinstance(j.get("cams"), list):
                self.cams = [x for x in j["cams"] if isinstance(x, list) and x and st(x[0])][:800]

    def ustavi(self):
        with self.z:
            imel, self.pot = self.pot is not None, None
        return imel

    def _na(self, d):
        c, cu = self.pot["coords"], self.pot["cum"]
        lo, hi = 0, len(cu) - 1
        d = max(0.0, min(cu[hi], d))
        while hi - lo > 1:
            m = (lo + hi) >> 1
            if cu[m] <= d:
                lo = m
            else:
                hi = m
        f = (d - cu[lo]) / (cu[hi] - cu[lo]) if cu[hi] > cu[lo] else 0.0
        return (c[lo][0] + (c[hi][0] - c[lo][0]) * f, c[lo][1] + (c[hi][1] - c[lo][1]) * f)

    def _poisci(self, p):
        c, cu = self.pot["coords"], self.pot["cum"]
        k = math.cos(_rad(p[0]))
        naj, bd = 1e12, self.rs
        i0 = 0
        while i0 < len(cu) - 1 and cu[i0 + 1] < self.rs - 300:
            i0 += 1
        i = i0
        while i < len(c) - 1 and cu[i] < self.rs + 1500:
            ax, ay, bx, by, px, py = c[i][1] * k, c[i][0], c[i + 1][1] * k, c[i + 1][0], p[1] * k, p[0]
            dx, dy = bx - ax, by - ay
            L2 = dx * dx + dy * dy
            f = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2)) if L2 else 0.0
            q = (ay + dy * f, (ax + dx * f) / k if k else p[1])
            dd = razdalja_m(p, q)
            if dd < naj:
                naj, bd = dd, cu[i] + (cu[i + 1] - cu[i]) * f
            i += 1
        return bd, naj

    def korak(self, dt, gps, hitrost):
        """gps: {"lat","lon"[,"hdg"]} ali None (ni svežega signala – lega se oceni iz hitrosti)."""
        self._korak(dt, gps, hitrost)
        with self.z:
            self._prikaz(dt, gps, hitrost)

    def _prikaz(self, dt, gps, hitrost):
        """Lega za risanje. GPS da lego enkrat na sekundo, slika pa se riše 5-krat: vmes vozilo teče naprej s svojo hitrostjo
        (na poti po poti, sicer v smeri vožnje), smer pa se obrača mehko."""
        if self.lega is None:
            return
        f = (gps["lat"], gps["lon"], gps.get("t")) if gps else None
        if f != self.fiks:
            self.fiks, self.fiks_star, self.rs_fiks = f, 0.0, self.rs
        else:
            self.fiks_star = min(2.0, self.fiks_star + dt)
        naprej = max(0.0, hitrost) / 3.6 * self.fiks_star if gps else 0.0
        cilj = self.hdg
        if self.pot and self.odmik <= 60:
            self.rs_p = min(self.pot["cum"][-1], (self.rs_fiks if gps else self.rs) + naprej)
            self.lega_p = self._na(self.rs_p)
            if hitrost > 3 or self.hdg_p is None:
                cilj = smer_stopinje(self.lega_p, self._na(self.rs_p + 20)) if self.rs_p + 1 < self.pot["cum"][-1] else self.hdg
            else:
                cilj = self.hdg_p
        else:
            self.rs_p = self.rs
            h = _rad(self.hdg)
            k = math.cos(_rad(self.lega[0])) or 1.0
            self.lega_p = (self.lega[0] + naprej * math.cos(h) / 110540.0, self.lega[1] + naprej * math.sin(h) / (111320.0 * k))
            if not (hitrost > 3 or self.hdg_p is None):
                cilj = self.hdg_p                           # med stanjem smer z GPS-a pleše: ostane zadnja
        if self.hdg_p is None:
            self.hdg_p = cilj
        else:
            d = (cilj - self.hdg_p + 540) % 360 - 180
            self.hdg_p = (self.hdg_p + d * min(1.0, dt * 4.0) + 360) % 360

    def _korak(self, dt, gps, hitrost):
        with self.z:
            if not self.pot:
                if gps:
                    self.lega = (gps["lat"], gps["lon"])
                    if "hdg" in gps:
                        self.hdg = gps["hdg"]
                return
            dolz = self.pot["cum"][-1]
            if gps:
                self.rs, self.odmik = self._poisci((gps["lat"], gps["lon"]))
                self.lega = (gps["lat"], gps["lon"])
                if "hdg" in gps:
                    self.hdg = gps["hdg"]
            else:
                self.rs = min(dolz, self.rs + max(0.0, hitrost) / 3.6 * dt)
                self.lega, self.odmik = self._na(self.rs), 0.0
                d = (smer_stopinje(self.lega, self._na(self.rs + 25)) - self.hdg + 540) % 360 - 180
                self.hdg = (self.hdg + d * min(1.0, dt * 2.5) + 360) % 360

    def podatki(self, t, hitrost, ima_gps, T=lambda b: b):
        """Vse za stran NAVIGACIJA. Razdalje so zaokrožene, da se slika ne riše po nepotrebnem."""
        with self.z:
            if not self.pot:
                return {"pot": False, "hdg": round(self.hdg if self.hdg_p is None else self.hdg_p), "lega": self.lega_p or self.lega}
            P, rs = self.pot, self.rs
            dolz = P["cum"][-1]
            nasl = next((k for k in P["steps"] if k["at"] > rs + 8 and k["t"] != "depart"), None)
            out = {"pot": True, "ime": P["name"], "izven": self.odmik > 80, "ocena": not ima_gps}
            dm = lambda m: (fmt(enot(m / 1000)) + " " + ed()) if m >= (400 if MILJE else 1000) else kratka(m)
            if nasl:
                m = nasl["m"]
                out["puscica"] = "cilj" if nasl["t"] == "arrive" else "levo" if "left" in m else "desno" if "right" in m else "naprej"
                out["do"], out["ulica"] = dm(nasl["at"] - rs), nasl["txt"]
            else:
                out["puscica"], out["do"], out["ulica"] = "cilj", dm(max(0.0, dolz - rs)), T("Cilj")
            ost = max(0.0, dolz - rs)
            sek = ost / dolz * P["duration"] if P["duration"] and dolz else ost / 13
            out["prihod"] = time.strftime("%H:%M", time.localtime(int((t + sek) / 60) * 60))
            out["ostanek"] = fmt(enot(ost / 1000)) + " " + ed()
            naj = None
            for x in self.lim:
                if x[0] <= rs <= x[1] and (naj is None or (x[3] if len(x) > 3 else 0) > (naj[3] if len(naj) > 3 else 0)):
                    naj = x
            out["omejitev"] = omejitev(naj[2]) if naj else None
            rad = min((x for x in self.cams if -30 < x[0] - rs < 700), key=lambda x: x[0] - rs, default=None)
            out["radar"] = (max(0, int((rad[0] - rs) / 50) * 50), omejitev(rad[1]) if len(rad) > 1 and isinstance(rad[1], (int, float)) and rad[1] else None) if rad else None
            # pot kot črta: točke v metrih glede na vozilo (lega za prikaz), smer vožnje je gor
            pogled = 300.0 if hitrost < 35 else 500.0 if hitrost < 70 else 800.0
            c, cu = P["coords"], P["cum"]
            lega = self.lega_p or self.lega
            rsp = self.rs_p if self.lega_p else rs
            h = _rad(self.hdg if self.hdg_p is None else self.hdg_p)
            k = math.cos(_rad(lega[0]))
            ch, sh = math.cos(h), math.sin(h)
            a, b = rsp - 150.0, rsp + 1300.0
            i0 = 0
            while i0 < len(cu) - 2 and cu[i0 + 1] <= a:
                i0 += 1
            tocke = []
            for i in range(i0, len(c)):
                x, y = (c[i][1] - lega[1]) * k * 111320.0, (c[i][0] - lega[0]) * 110540.0
                tocke.append((round(x * ch - y * sh, 1), round(x * sh + y * ch, 1)))
                if cu[i] >= b:
                    break
            out["crta"], out["pogled"] = tocke, pogled
            out["lega"], out["hdg"] = (round(lega[0], 6), round(lega[1], 6)), round(math.degrees(h) % 360, 1)
            if self._plo[0] != int(rs / 2000):              # ploščice zemljevida za naslednjih 25 km: prenesejo se vnaprej
                self._plo = (int(rs / 2000), zemljevid.ploscice_ob_poti([self._na(rs + m) for m in range(0, 25001, 400)]) if zemljevid else ())
            out["plo"] = self._plo[1]
            return out


class Smer:
    """Povezava s strežnikom Smer: seznanitev telefona s kodo, pot za navigacijo, ukazi s telefona, stanje števca.
    Teče v svoji niti; če interneta ni, števec dela naprej brez nje."""

    def __init__(self, naslov, stanje):
        self.naslov, self.s = str(naslov or "").rstrip("/"), stanje
        self.koda = "%06d" % (int.from_bytes(os.urandom(4), "big") % 900000 + 100000)
        self.t_pot = self.t_ukazi = self.t_par = self.t_stanje = 0.0

    def http(self, pot, telo=None, cas=8):
        import urllib.request
        z = urllib.request.Request(self.naslov + pot, data=None if telo is None else json.dumps(telo).encode(),
                                   headers=dict(UA, **{"Content-Type": "application/json"}), method="GET" if telo is None else "POST")
        try:
            with urllib.request.urlopen(z, timeout=cas) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            koda = getattr(e, "code", None)
            if koda == 403:
                return {"_403": True}
            raise

    def _pot(self, t):
        N = self.s.nav
        j = self.http("/cluster?t=%d" % (N.v or 0))
        if not isinstance(j, dict) or j.get("same") or not j.get("t"):
            return
        if j.get("stop"):
            N.v = N.t = j["t"]
            if N.ustavi():
                self.s.dogodek_nav(False, "", t)
            return
        if not j.get("coords") or time.time() * 1000 - j["t"] > 6 * 3600e3:
            N.v = j.get("u") or j["t"]
            return
        if N.pot and j["t"] == N.t:
            N.dodatki(j)
        elif N.nalozi(j):
            self.s.dogodek_nav(True, N.pot["name"], t)
        N.v = j.get("u") or j["t"]

    def _seznani(self, t):
        j = self.http("/cluster/pair/wait", {"code": self.koda})
        if isinstance(j, dict) and j.get("_403"):
            raise OSError("strežnik je zahtevo zavrnil (403)")
        if isinstance(j, dict) and isinstance(j.get("key"), str) and 10 <= len(j["key"]) <= 200:
            self.s.nast.nastavi("ckey", j["key"])
            self.s.dogodek_seznanitve(t)

    def _ukazi(self, t):
        n = self.s.nast
        j = self.http("/cluster/cmd/poll", {"k": n["ckey"], "after": n["cmdN"]})
        if not isinstance(j, dict):
            return
        if j.get("_403"):
            n.nastavi("ckey", "")                     # ključ ne velja več: znova pokaži kodo
            return
        zadnji = n["cmdN"]
        if isinstance(j.get("last"), int) and j["last"] < zadnji:
            zadnji = j["last"]
        nekaj = False
        for c in j.get("list") or []:
            if not isinstance(c, dict) or not isinstance(c.get("n"), int) or c["n"] <= zadnji:
                continue
            zadnji = c["n"]
            if time.time() * 1000 - (c.get("t") or 0) < 120000 and isinstance(c.get("cmd"), str):
                with self.s.z:
                    self.s.ukazi.append((c["cmd"], c.get("arg")))
                nekaj = True
        if zadnji != n["cmdN"]:
            n.nastavi("cmdN", zadnji)
        if nekaj:
            self.t_stanje = 0.0

    def _stanje(self, t):
        d = self.s.za_daljinec(t)
        dal = self.s.daljinec or {}
        if dal.get("url") and dal.get("pin"):                  # Smer s tem ponudi gumb »Odpri daljinec« (strežnik shrani polje side)
            d["side"] = dict(d.get("side") or {}, remote={"url": dal["url"][:60], "pin": dal["pin"][:8]})
        self.http("/cluster/state", dict({k: d[k] for k in ("theme", "page", "sentry", "voice", "auto", "night", "ver", "speed", "demo", "moving", "lang", "side")},
                                         radio={"on": d["radio"]["on"], "i": d["radio"]["i"], "list": d["radio"]["list"][:20]}, k=self.s.nast["ckey"]))

    def tik(self, t):
        if not self.naslov:
            return
        kljuc = self.s.nast["ckey"]
        self.s.koda_smer = "" if kljuc else self.koda
        if not getattr(self, "_javljeno", False):
            self._javljeno = True
            log("Smer: seznanjen" if kljuc else "Smer: čakam na seznanitev, koda je na zaslonu (ko vozilo stoji)")
        for ime, razmik, delo, pogoj in (("t_pot", 5, self._pot, True), ("t_par", 5, self._seznani, not kljuc),
                                         ("t_ukazi", 2, self._ukazi, bool(kljuc)), ("t_stanje", 15, self._stanje, bool(kljuc))):
            if pogoj and t - getattr(self, ime) >= razmik:
                setattr(self, ime, t)
                try:
                    delo(t)
                    if ime == "t_par" and not getattr(self, "_par_ok", False):
                        self._par_ok = True
                        log("Smer: strežnik je kodo sprejel, čaka na vpis v telefonu")
                except Exception as e:                  # ni interneta – poskusi naslednjič
                    if getattr(self, "_napaka", None) != repr(e)[:80]:
                        self._napaka = repr(e)[:80]
                        log("Smer: %s ni uspelo: %s" % (delo.__name__.strip("_"), self._napaka))


class Kamera:
    """Slika z USB zajemnika (izhod kamere ali enote 360°) prek OpenCV. Bere v svoji niti in samo, ko je stran kamere odprta.
    Zdravje kot v brskalniku: brez naprave NI VIDEA, brez novih sličic 2 s ZAMRZNJENA SLIKA, ponovni poskus vsakih 5 s."""

    def __init__(self, naprava=0):
        self.naprava = naprava
        self.z = threading.Lock()
        self.slika, self.n, self.t_slike, self.napaka = None, 0, 0.0, "NI VIDEA"
        self.zeli, self.t_poskus, self.vir, self._nit = False, -1e9, None, None
        self.odpri, self.nit = self._odpri, True          # nit=False: brez lastne niti (preizkusi)

    def _odpri(self):
        import cv2
        v = cv2.VideoCapture(self.naprava)
        if not v.isOpened():
            v.release()
            return None
        return v

    def vklopi(self, on):
        self.zeli = bool(on)
        if on and self.nit and (self._nit is None or not self._nit.is_alive()):
            self._nit = threading.Thread(target=self._tek, daemon=True)
            self._nit.start()

    def _tek(self):
        while self.zeli:
            self.korak(time.time())
        self.zapri()

    def zapri(self):
        v, self.vir = self.vir, None
        if v is not None:
            try:
                v.release()
            except Exception:
                pass

    def korak(self, t):
        """En korak branja (v niti ali iz preizkusa)."""
        if self.vir is None:
            if t - self.t_poskus < 5:
                time.sleep(.05)
                return
            self.t_poskus = t
            try:
                self.vir = self.odpri()
            except Exception:
                self.vir = None
            if self.vir is None:
                with self.z:
                    self.napaka = "NI VIDEA"
                return
        try:
            ok, sl = self.vir.read()
        except Exception:
            ok, sl = False, None
        if ok and sl is not None:
            with self.z:
                self.slika, self.n, self.t_slike, self.napaka = sl, self.n + 1, t, ""
        else:
            self.zapri()
            self.t_poskus = t
            with self.z:
                self.napaka = "NI SIGNALA – kamera izklopljena"

    def stanje(self, t):
        """(sličica BGR ali None, zaporedna številka, napaka)."""
        with self.z:
            nap = self.napaka
            if not nap and t - self.t_slike > 2:
                nap = "ZAMRZNJENA SLIKA – ni novih sličic"
            return (self.slika if nap != "NI VIDEA" else None), self.n, nap


class Posodobitev:
    """Samodejna posodobitev prek strežnika Smer, po zgledu pi_loader.py.
    * index.html (podoba): /cluster/ver + /cluster/app – enako kot nalagalnik za brskalnik.
    * stevec_app.py: /cluster/appver + /cluster/apppy. Če strežnik teh naslovov še nima, se nič ne zgodi.
    Nova datoteka se pred zamenjavo preveri (prevod + poskusni izris v sliko), stara ostane kot *.prejsnja.
    Aplikacija se z novo različico zažene šele, ko avtodom stoji vsaj 30 s."""
    VSAKIH = 300.0

    def __init__(self, smer, mapa=None, index=None):
        self.smer = str(smer or "").rstrip("/")
        self.mapa = mapa or HERE
        self.index = index
        self.py = os.path.join(self.mapa, "stevec_app.py")
        self.nova, self.pripravljena, self.zadnjic = "", "", 0.0
        self.preizkus = self._preizkus

    def prenesi(self, pot, cas=120):
        import urllib.request
        with urllib.request.urlopen(urllib.request.Request(self.smer + pot, headers=UA), timeout=cas) as r:
            return r.read()

    @staticmethod
    def _zamenjaj(cilj, vsebina):
        tmp = cilj + ".new"
        with open(tmp, "wb") as f:
            f.write(vsebina)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(cilj):
            os.replace(cilj, cilj + ".prejsnja")
        os.replace(tmp, cilj)

    def _preizkus(self, pot):
        """Novo aplikacijo zažene v poskusnem načinu; mora narisati sliko brez napake."""
        slika = pot + ".png"
        try:
            r = subprocess.run([sys.executable, pot, "--png", slika], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
            return r.returncode == 0 and os.path.getsize(slika) > 1000
        except (OSError, subprocess.SubprocessError):
            return False
        finally:
            try:
                os.remove(slika)
            except OSError:
                pass

    def _podoba(self):
        if not self.index:
            return
        try:
            with open(self.index, "rb") as f:
                m = re.search(rb"const APPV='([0-9.]+)'", f.read())
            imam = m.group(1).decode() if m else ""
        except OSError:
            imam = ""
        ver = json.loads(self.prenesi("/cluster/ver", 8)).get("ver", "")
        if not ver or ver == imam:
            return
        html = self.prenesi("/cluster/app")
        m = re.search(rb"const APPV='([0-9.]+)'", html)
        if b"<html" not in html[:3000].lower() or len(html) < 50000 or not m or m.group(1).decode() != ver or b'<svg id="skinBack"' not in html:
            raise ValueError("prenesena podoba ni veljavna ali ni celotna")
        self._zamenjaj(self.index, html)
        log("Prenesena podoba", ver)
        self.pripravljena = self.pripravljena or "podoba " + ver

    def _aplikacija(self):
        try:
            ver = json.loads(self.prenesi("/cluster/appver", 8)).get("ver", "")
        except Exception:
            return                                         # strežnik aplikacije še ne ponuja
        if not re.fullmatch(r"A[0-9.]+", str(ver)) or ver == APPV or ver == self.pripravljena:
            return
        self.nova = ver
        koda = self.prenesi("/cluster/apppy")
        m = re.search(rb'^APPV = "(A[0-9.]+)"', koda, re.M)
        if len(koda) < 20000 or not m or m.group(1).decode() != ver:
            raise ValueError("prenesena aplikacija ni veljavna ali ni celotna")
        poskus = os.path.join(self.mapa, "stevec_app_nova.py")
        with open(poskus, "wb") as f:
            f.write(koda)
        try:
            compile(koda, poskus, "exec")
            if not self.preizkus(poskus):
                raise ValueError("nova aplikacija ne prestane poskusnega izrisa")
        finally:
            try:
                os.remove(poskus)
            except OSError:
                pass
        self._zamenjaj(self.py, koda)
        log("Pripravljena aplikacija", ver)
        self.pripravljena = ver

    # ----- paket: ostale datoteke (most, tipala, program ESP32, teme) -----
    PAKET_PY = {"pi_bridge.py", "ble_senzorji.py", "esp_nalaganje.py", "dodatki.py", "merilnik.py", "glas.py", "strazar.py",
                "zemljevid.py", "pi_ble.py", "pi_loader.py"}
    PAKET_DRUGO = {"daljinec.html", "esp32/hymer_esp32_v56e.bin"}
    PAKET_NAJVEC = 40 * 1024 * 1024

    @classmethod
    def dovoljeno(cls, ime):
        """Katere datoteke sme paket zamenjati (stevec_app.py in nastavitve nikoli)."""
        if not isinstance(ime, str) or ".." in ime or ime.startswith("/") or "\\" in ime:
            return False
        if ime in cls.PAKET_PY or ime in cls.PAKET_DRUGO:
            return True
        return re.fullmatch(r"teme/[a-z0-9_]+/(cel/)?[A-Za-z0-9_.-]+\.(png|json)", ime) is not None

    def _paket_imam(self):
        try:
            with open(os.path.join(self.mapa, "paket_ver.txt")) as f:
                return f.read().strip()
        except OSError:
            return ""

    def _paket(self):
        import hashlib, io, zipfile
        try:
            info = json.loads(self.prenesi("/cluster/paketver", 8))
        except Exception:
            return                                         # strežnik paketa še ne ponuja
        ver, sha = str(info.get("ver", "")), str(info.get("sha256", "")).lower()
        if not re.fullmatch(r"P[0-9.]+", ver) or ver in (self._paket_imam(), getattr(self, "paket_zavrnjen", "")):
            return
        try:
            data = self.prenesi("/cluster/paket")
            if len(data) > self.PAKET_NAJVEC or hashlib.sha256(data).hexdigest() != sha:
                raise ValueError("paket ni celoten (sha256)")
            z = zipfile.ZipFile(io.BytesIO(data))
            man = json.loads(z.read("paket.json"))
            if man.get("ver") != ver or not isinstance(man.get("datoteke"), dict) or not man["datoteke"]:
                raise ValueError("napačen opis paketa")
            nove = {}
            for ime, h in man["datoteke"].items():
                if not self.dovoljeno(ime):
                    raise ValueError("nedovoljena datoteka v paketu: %s" % ime)
                b = z.read(ime)
                if hashlib.sha256(b).hexdigest() != str(h).lower():
                    raise ValueError("napačen sha256: %s" % ime)
                if ime.endswith(".py"):
                    compile(b, ime, "exec")
                elif ime.endswith(".json"):
                    json.loads(b)
                nove[ime] = b
        except Exception:
            self.paket_zavrnjen = ver
            raise
        rez = os.path.join(self.mapa, ".paket_prejsnji")
        spremenjene = []
        for ime, b in nove.items():                       # najprej vse zapiše kot .new, nato zamenja
            cilj = os.path.join(self.mapa, ime)
            try:
                with open(cilj, "rb") as f:
                    if f.read() == b:
                        continue
            except OSError:
                pass
            os.makedirs(os.path.dirname(cilj), exist_ok=True)
            with open(cilj + ".new", "wb") as f:
                f.write(b)
                f.flush()
                os.fsync(f.fileno())
            spremenjene.append(ime)
        for ime in spremenjene:
            cilj = os.path.join(self.mapa, ime)
            if os.path.exists(cilj):
                os.makedirs(os.path.dirname(os.path.join(rez, ime)), exist_ok=True)
                shutil.copy2(cilj, os.path.join(rez, ime))
            os.replace(cilj + ".new", cilj)
        with open(os.path.join(self.mapa, "paket_ver.txt"), "w") as f:
            f.write(ver)
        log("Nameščen paket", ver, "–", ", ".join(spremenjene) or "brez sprememb")
        if any(i.startswith("teme/") for i in spremenjene):
            self.pripravljena = self.pripravljena or "paket " + ver   # teme prebere aplikacija ob zagonu

    def preveri(self, t):
        """Kliče se iz ozadja. Vrne True, ko je nova različica pripravljena za ponovni zagon."""
        if not self.smer or t - self.zadnjic < self.VSAKIH:
            return bool(self.pripravljena)
        self.zadnjic = t
        for delo in (self._podoba, self._aplikacija, self._paket):
            try:
                delo()
            except Exception as e:
                log("Posodobitev ni uspela, ostanem na stari:", e)
        return bool(self.pripravljena)


def poslji_obvestilo(naslov, kljuc, besedilo):
    """Obvestilo na telefon prek storitve Smer (enak klic kot v brskalniku: POST /sentry). Teče v ozadju."""
    if not (naslov and kljuc):
        return False

    def delo():
        try:
            import urllib.request
            zahteva = urllib.request.Request(naslov.rstrip("/") + "/sentry", data=json.dumps({"msg": besedilo, "k": kljuc}).encode(),
                                             headers=dict(UA, **{"Content-Type": "application/json"}), method="POST")
            urllib.request.urlopen(zahteva, timeout=8).read()
        except Exception as e:
            log("Obvestila ni bilo mogoče poslati:", e)
    threading.Thread(target=delo, daemon=True).start()
    return True


_GOVOR = None


GLASNOST = [70]          # zadnja nastavljena glasnost (za govor)


def povej_glasno(besedilo, jezik="sl"):
    """Glasovno opozorilo prek espeak-ng (če je nameščen). Ne čaka na konec in nikoli ne ustavi števca."""
    global _GOVOR
    prog = shutil.which("espeak-ng") or shutil.which("espeak")
    if not prog or not besedilo:
        return False
    try:
        if _GOVOR is not None and _GOVOR.poll() is None:
            _GOVOR.terminate()
        _GOVOR = subprocess.Popen([prog, "-v", jezik if jezik == "sl" or jezik in PREVODI else "en-gb", "-s", "150", "-a", str(max(40, GLASNOST[0])), besedilo[:300]],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


# ---------------- slike iz index.html ----------------
def najdi_index():
    for p in (os.path.join(HERE, "index.html"), os.path.join(HERE, "..", "dashboard", "index.html")):
        if os.path.exists(p):
            return p
    raise SystemExit("Ne najdem index.html (mora biti v isti mapi kot stevec_app.py)")


_ZEM = []


def ZEM():
    """Zemljevid (en sam za ves program); None, če modula ni ali je izklopljen z "zemljevid": false."""
    if not _ZEM:
        z = None
        if zemljevid and nastavitve().get("zemljevid", True):
            try:
                z = zemljevid.Zemljevid(os.path.join(HERE, "zemljevid_cache"), UA["User-Agent"])
            except Exception as e:
                log("Zemljevid ni na voljo:", e)
        _ZEM.append(z)
    return _ZEM[0]


def slike():
    """Vrne slovar slik podobe. Iz index.html jih izlušči samo, če se je datoteka spremenila."""
    src = najdi_index()
    st = os.stat(src)
    znak = "%d-%d" % (st.st_size, int(st.st_mtime))
    mapa = os.path.join(HERE, "app_slike")
    imena = ("ozadje", "hitrost", "kazalec", "pokrov", "obrati", "kazalec_mali", "okvir_nav")
    try:
        if open(os.path.join(mapa, "znak.txt")).read() == znak:
            return {n: Image.open(os.path.join(mapa, n + ".png")).copy() for n in imena}
    except (OSError, ValueError):
        pass
    log("Berem slike iz", src)
    s = open(src, encoding="utf-8").read()
    a = s.index('<svg id="skinBack"')
    b = s.index('<div id="digi">', a)
    najdene = [Image.open(io.BytesIO(base64.b64decode(m.group(1)))) for m in
               re.finditer(r'data:image/\w+;base64,([A-Za-z0-9+/=]+)', s[a:b])]
    if len(najdene) < 11:
        raise SystemExit("V index.html ni pričakovanih slik retro podobe")
    out = {"ozadje": najdene[0].convert("RGB"), "hitrost": najdene[2].convert("RGBA"), "kazalec": najdene[3].convert("RGBA"),
           "pokrov": najdene[4].convert("RGBA"), "obrati": najdene[5].convert("RGBA"), "kazalec_mali": najdene[8].convert("RGBA"),
           "okvir_nav": najdene[1].convert("RGBA")}
    try:
        os.makedirs(mapa, exist_ok=True)
        for n, im in out.items():
            im.save(os.path.join(mapa, n + ".png"))
        open(os.path.join(mapa, "znak.txt"), "w").write(znak)
    except OSError as e:
        log("Slik ni bilo mogoče shraniti (naslednji zagon bo počasnejši):", e)
    return out


PISAVE_S = {False: ["liberation/LiberationSans-Regular.ttf", "liberation2/LiberationSans-Regular.ttf", "dejavu/DejaVuSans.ttf"],
            True: ["liberation/LiberationSans-Bold.ttf", "liberation2/LiberationSans-Bold.ttf", "dejavu/DejaVuSans-Bold.ttf"]}


def pisava_s(vel, krepka=False, lezeca=False):
    """Običajna (ne ozka) pisava – takšna, kot jo za napise tem uporabi brskalnik."""
    for koren in ("/usr/share/fonts/truetype/", "/usr/share/fonts/"):
        for p in ([x.replace("-Regular", "-Italic").replace("DejaVuSans.ttf", "DejaVuSans-Oblique.ttf") for x in PISAVE_S[False]] if lezeca and not krepka else PISAVE_S[bool(krepka)]):
            try:
                return ImageFont.truetype(koren + p, max(6, int(round(vel))))
            except OSError:
                continue
    return pisava(vel)


def pisava(vel, lezeca=False):
    for koren in ("/usr/share/fonts/truetype/", "/usr/share/fonts/"):
        for p in PISAVE[lezeca]:
            try:
                return ImageFont.truetype(koren + p, max(6, int(round(vel))))
            except OSError:
                continue
    return ImageFont.load_default()


# Ikone in tloris avtodoma strani KAMP, izrisani iz risb v index.html (tam so SVG; Pi jih ne zna risati, zato so tu kot PNG).
# Ikone so samo prosojnost (L), obarvajo se ob risanju.
KAMP_PNG = {
    "fresh-water": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAAC/ElEQVR42tWWS0xTQRSG/9aSFkltoQpFCAgbExPDQ4hYiwsSFySKJoQFlUVloYku8IUbY2AhhkgiS3BjujANGxbErZKYQEzQGCBgoqHFmEArqLwKfdH+Lvq6vV7a6ZKzmvPP+WbOzJx7Z4BDYyq5cKwlTyEsPLmdbaB5Ktq8KgtYyAOsUBaokflqAHP78qCaWEcmM5E0iYiSGY0qAEYAxqgsKClyUz6m+sZkkAIWeN+ZlrNpksL2rijF6T4yB5vWJtd4vwmYGPoe28yjewp7Fhc1p3vbYOl5kVigl3ytEqw0B7maWGYtGT4hWqPFYbImfuDlgHtdISZPqWrXloHyOKgFggohDR5Pg4IcAHTIVEnqUZNpJEP3gT03zgENttxB4yAADBpzBodPIhRC2ctcwTY7MDAA3GzLcDTt5LxMKl8nZ/M0n8m/lbKuebL9wBk1zuPwd4X37X4UvtHkkGp/M9CzACzcA6x94qleipBjseYYGWlWSlUJ1LtJlyHWNrhIl15wjU+rELVvxdpbXRFUPxFLtcJPDqbcQdJfITTjbR3WBlLuMw90t0R2VWUDhnZSvm8YsKkEwPJToFMqOIGqMgGwElhflQorv4FKAdAAbKUrm4BBAPQC5jRVXQp4BUB3BPpGqXC+APtuAXBjGrgjFe4CU5siRe4AulpS7uVOwJG5cjQ1ra21GhxZJP9cTHRaN8gf2kxFbnFuk+SO09K4RwaeFwGAxRmKiweB5vHUrTL+KEgy/MHhmJKI1QDQ3m+WgRMkGVpaCpGk/5PkckqIweESXCUn/gdnOgqAgo6ZtDvtV58+Ke67wuRbear9tvgGq7s9SczTnRDtP2PK7plMf4CeuSjJ6FyP5NPPf7xC8tsF6eZcJxfll5n1irVY/r2dba1XA1/Ja3HFQvq0ovejbpdsSmThIx+Igr3kji7hvCJDD3VC8/WGyZHk69H8pRTYXQ5m5bRVBcBK/VpSqFsVf62s1EmHKhn1iWG+kWLZQze/1qzJmmrYOxvAobN/C8CVVP/K3uYAAAAASUVORK5CYII=",
    "grey-water": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAAClklEQVR42u1WXUiTYRR+Pl3t8yeZraaC0OzGm2zOUYjhKKHoIrKaEdFFlxEEZuJV15L9QJdWF6XdlkZdheUiKLpKa5JQgqJzY6iF5Daniz1d+O3726d786aEnqu9zznP+573nPOdvcCWgWQmylq2Wbilgz/zbRSiJUJSHmE510G5ydFmWhcA+PzL7ORZM2wEJ0mnCKk70SEBcABwZExOKslF854FF4IrFEBq+LwhZmeQwni9U9PJH/gHeG9X79jRCDy//W0tmcVJi5wppK226ySa2m9lLxgjH0qCndZHRrPXrCfTu0V71JUmPUrBq4HJeVHh3BRQrQjtwIr4Z5EC5JyWK63blZyZMHlakgCAABkCUHgumCbJ6J0azZZLhsiAQXhgVOuPnh2Kya8nS33dvlyh7TtJLn0NkySjnVWA7cgA9WT4Bxe2WwkzT5oLAdfVWZJkZCJJ0kTyaG6ovu5D2WzcSKkBjjRnyZ4VkrySK9Rjz80wSa6+atN9C7XPUpx2bywEsPfwiYPF5sK0lKnJsa1X58nJXC4eNM6YTWHTQn2okv+415kKvx1YyEcakxMYV0qw/KBCsxnIEquWe6ybDoudMgDAM6wn2/v5SBVKAAJPMbZfXgb4ZmimuKHNBWB+8GPCfcwvGUgA7ulQHdoG9Cf2cWgfAMDesagfakbykkUDlGjjoTepyMZOq2Rlf4Zkq0UDJLTxcPn6Gb9bnh99+U4zxy7ePds8+MIiq4JQTvy7nfN/WP0Tw+oU+UV8WI2Trcq6iYzbRQsvJ8hG5XdRnLwmKuwil+Ts4j652ikLndeVJnvV12PlSBWQmMr/72qvKQEiDXMq4Y2Kv1YiXv1WFffiYrJ4r8v00C2qr7TlDTUd+5TClsNvr9RTPNJFOhkAAAAASUVORK5CYII=",
    "lpg": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAADDElEQVR42tWWTWhUVxTHf5lknJloolGTqTF+N4uKukhG0wQk1S5bFaNIQVpEcFEsRPEjqKholiG4aAuCRYVAIUbFIHUjrUSIGHE1aBY20RRtRsW0TkbMzLwk/y6m0Td5901ewI1ndc//3v+55513Pi58NJLnhJasc0D3/vJganFCDkksdhzzOZDqWU5js6odUIHJ1AghHv8LQMlyRggZ7DtlmxSNSttMWk5XPcoHJlqQzqzSYE2DeNaKdmVWXVHrrPGIMarhSNtoy//q3fuRsJcvKj4dl0Hip4py8+pfyEVi63Pl6o62GTD29N7rLHROTUU+pHdedr2vZkQaaS5xbpQ0J6W3ETdeQa80VGveqxuSHuS7EHdLoxvcrH45Ju1y2euSLtpU/759fpvaJt0y8+aOSvYaPiAdtKmfS9YcIzEiDduD3C712hMjIVUZU+4TiMl28lP4zFbA4zFYYCQGIEU2keM2PQlBL2UVLga2bJh+PVYC8Eux2093wSNbZ8JQiW/5T99Ni1h/oxD4vf8I3/b8PA1X114vBPjzZA+cWe+dWH4tU3191vbn+DsqvBIDV8sziz6ebU8TvlTgkXiiBpreAI+gez/UHpq6EwMsS0vnaZfiAPwqJRcBZPdlw42H/TxrpB0eAvBDjECjlxsLXknfQ/6Pt+syeKP02u+40UlcI6Vm2/GiVKYspnK1Ap7G7UBiAMo9RPUthCb1Whj2QByE8Dw7UFoGgx6IfTHyG+xAg4/Bfg/E8U44anN25jG4Ji+Z02qx9Pw73HdhEenWnGWVgCLYs8dn+fmmKjERmUqwLo2fO2eOEcBqKRkMpM0zJx0IpaRVRmIwIX2dFzUTo3mbpUTAPK2uNNBTW7TRD1QenBg9/7T0A9Yfw911dOxw6ReSDkzMp703X0ovb+6dMNAkaaNbmv8mjdq6fuC9Z3mHx6RO1/ooG5DUvSk4GQ9tviPpSan7RF55YwmQev4qC52/YAYw8FVvjposu+72BugsneLZ8UWH6dnZUe/hoRtcsTCrkIn/3Z/kI5b/AHlXs2lpW3nTAAAAAElFTkSuQmCC",
    "outside-temperature": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAAD10lEQVR42rWUf0zUdRjHX3fcxY8MDdaEDAtvtTEQCFizWrLWXJkb1SgyGlvOUbSkUeOPQ7ciV0ROTUCvMWVzmbWKNin7x42dq2VgZzuIZjM2pmaGgcWvAw+5d398byfHAd8vbr3/+T7f59nr83w+z/P5PDbm6MEX8hIunzgyxtKU3C5J0mBJTMjpXIS79YzCmtk8J1Q4NFS4MHhAUte28qZxaSIjOrRH2rMglx6UPDYgZ1hqio41S82z/+2zf550cqlGQF89PG34SuvToldIqy+NydggHTasNVIoHqBA6s+YnTGjXyqYm3EZjBrWCNiWhb0ubzowAANAutc1zxlvnCNVUioAdZJ2As7aWiewU1KdJRB3KFTK6pYL0vnmDEpDIbe1jFBURHnA6O7EZoqKDK/D/Db5eOZIuBRJRwNfYwrunSJ48isgudXO8Nvf2ja9k2I/6B0zLY4ko/KvSePZADkT0qtY2+ongYB7Axz6FaCvrZoNPY1JEHDPA9oSAwB8PFWSRhY0JsJpI9RdzV2NjwA02mNflv/fSgDefOVLAPwTkBI+AUz4DWdsxuJcqg4a5hvHl8NI595iKjwhwF4B/lrDGVucUqk3qo+sk/RRPCS0SnoAy32kq/1Zqko6bY+lw+enlwCyNbOQOysAfJXzvsdodfp8vpY4VnV0JK5vmQYINq1P6uhYZZYxDyg8ds7rouet19/bdC+/H79CXQnZj1403+r4Za8LemGwZxePX4FecHkLRhfd6taysrKc1S7Y0Q6Up6aWA+07wPXQ4hk7hoF/erO27wZwghOgIdhw9pSFqo7mhy9gRLs9k7LSDgXmegJm7YhWeFhF5LAK7hcHbgqc3hf9b+cmNRtMzo0KPWwVTPuxODLJA9NwbJu13Mt/k9S90niPVE1JoUpL4BeSdjkIg+RdkCbzLHAbJb0PEZDMQemUBbBb+i4OyPVJk9sd4aWeMOWyJK0DXrwmSepOAk5In5mCbskP3DManuBNxqZH4szAT40TNkhXpb+kYCLcFpJcZn3MhHNAIby7//vnhnHmw9glWLMQ6LixwJRhhapx2AwzCDazjAFjzJ+Buo2u1hSu+4EVkdUWlkc6BNw9Ei7Oh0CGpDvMwC3SoAMoN9rRlQTUSOdN25FyTdoCsPabv6f9bgdwS7/0gfnNOSr9udIw441PvTR9nzmYOSn9kDzL8fyM5LHyOmok/ZwVaVPdjNR/u6V31SZpypNvA1a89Iukq2stTpF9kqSh7pNnr0vSxWzLA+ipPxRR6HDqEkZX4ss/zRhp28y2GXMXU+5PSxga6Avxf+k/+ij1dLUd0+0AAAAASUVORK5CYII=",
    "inside-temperature": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAACt0lEQVR42u2WTUhUURTHf29G8SsxkUGosElBgtKgNCT8CCIrCAnMTUFQoZUubOemoE2BK1sUWLqKIiqkEKkMJrKIIsGFhh8tNHQzWGlOJOPHzL/FOM6MzYxXoSDorO459/we5573P+8++AOWmLg+rnpysnodmL3ZL/mb7WvlHC5JklyOtXHF45KGhiSNF6+FOzUrqTNjw0NJ3kZjLOm2pMUrNrAa5yXdSTHjtryX9PVgwKlwS+rbZsIFUp2Rj6lcFbMaF1YUl3QrWHg8S38UpR2BVm2Mx+V/lDRRsjK8e0zSyM7YXNV3Sa+yf9/IeiHpR42ZyJzXuruvOg0E6HBJ8izL+qRHkjwnliXviSHAwDl2BN1dcwGtzhWucv5ar6SO9GW/S3I3XnRLnaGOd0jy1kZgye2SFpusUOSLdBiOSJNh77hpUVJ7ciiS0ytJDWFPypTkAIekzLBwgyT15gDYgIoPRQDusAwb4Af/0jJoboCivspAuMGVDT7T0fFB1tMGsJHUYmeubtAUHKybw96ShI35YSbK2syHvK1sguF5ElBp+ZuZqClFjEUL9xaUvRYJ4OmK8Xls5XzUjZkuICF2TeUW5bF348ynBda6wPj2H/yLoBV1uTqYeg8QCLibag5aDyphYBqmB+DQfcsYPHsUHlcItP8JVJ02BW2X4FnNNMDU8W64bDMES7eyWL/0LfHV+3CWGILF8PZz0Bl9B3sNwU0wAozBGDAMm6MkRRvkBUgBboibQAosGIIjsM8SC9cBrBL4ZFiqy09eVdA5lof/pSE43g238pfuqFZ4Ph5Hs/1S6I+vwCt9O5cMKRemJG/oDq+W+uOBnPFLmu3rm5XkDxNOGBjUYX8Bo9OhjO1py8ufw2GXWC4DhZFdFeRGP0TanghXK5rTYzrAPStKtR/IMOJmXD7+NfsFBrpSiVwRrAEAAAAASUVORK5CYII=",
    "fridge": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAACHklEQVR42tWWwWsTQRTGvyS7YFZJQtNLIlQKksJqhBIv7cVbe+mpxaM9JOYP8KZtr+m1KApCaA+JJw9ePOlNCNoWUtKlLRhKAwVzqiURMcJO+npY0mzWndnpkkJ9p3k785t575vlzQN8WsDh3whzFnb+CnZRlw2TOGYaSwqPu7lNQtvSOOBr8rCX7jlqbQXF1TZn19jSU5jRjtvUFNGJwhdAOSGa6rvB/jAJNBny3/LuIGsCSds+junwGzXzriNxj0GHr6lQNfgApe0/BtunOG3LgM7rYDPzH5gfENWqXKiDYPSxYGmUB44CY+/Fx4y6ipPwji/heuI+0DkQUHoY+67gGXD4UAAaaZxdq18uMhe5GIdm7kiDgcrHykUdWvu0NyYLxtJIx3rOI9zKyIJB+7eAQINhq6oF+J4IzLfqWbXnpEqtWkQSzKp3179baKp08ER9MC2KeoHIQJyI4sgzIqKjn0Q7jIhoLwLAIFrwOrGol7vA+AgwGQIauclfsuLUF/Vy1xo2chMb5hCLlTNHZAoZAKkS6z+LR5ZMgzn+A1rX4VecbAho5CZ+AAW93AXuTUuKs2Ee9iSpL+pl0/jqnaP9J+sFN+hxCrJlfwTeVdYcgr2uXQL8gt9VX+Cz2fvH0q+V3bqfr+lT3gSSopbsNtB0zXGXKfG3hRavCVwZAau5z73yajvXOJtqW2Juk9urKS92+a117bky/Gb+MnYO5pNx9Kkxl24AAAAASUVORK5CYII=",
    "frost": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAACz0lEQVR42s1WMUgbYRT+LskRi4JDkNAlQlXQYJE2oVRwE5Iti0JEqFCla1uyROkmFhE01HMVCkoXwUEz6BZwUCnYgrWmDhViXAoGAkEzJLmvw38575IYwzVC33T3//f99/73vfe9BzyAybI1nO/qynf3ru3urXGXa9wSUAZkS8D61kSgfWUvYF4J7K3YGzhqmCxGJQAKqQCQokVyuAGgJ0dyo7UMbN0gmfPch7IHOuFLkTzuEsCuY5IpHzoD9b1VmPOgI0EyE1RIJZghmeiAJ0elLvCQnAQcyySL5+R5keSyA5gkD+sC18kYAEzkqVl+AgBi5HotOtxbcT8A4BTwAsDa0IXYvxhaAwAvcAoA8Me33Ab4LFladQMIkWmx1JGguB4AIE2GALhXS+SsATiiksxGZHSTartYc+yQOw7x3K6S3ZAjWZLqiNHjYJIkk0HbDTmoR1iP5CB5Yyt/U1EKkSxJbqfJqWrgFJnepuZVpbmWiyKOS9XAmNhR19w1kjzz7uUBAOC5VHmm9AwAcPBi4k9tFlsWVZLc95v/6N8nSXWxpVa1D4zNbZ4VNNIFNRrQvVrSlgtnm3NjA7JZl2i2bEQWQC1oBtMUTBA16hIHFM9Pkj/yC71oX3rzHgCCn3oB/Io+etrX/0R86xo9Mv5RuOE0UpMls0YKnOI6Zs2UnaYr395Lu++tOe9RaRFJPcJNVLl/dNVycOYNFIdDWhUopKJVRChsSI/5ZiTA0WNvX79OMdTPH8rZXIh9+fjadpseJ8nTQlOS3MhdQqqsRylRzanNUMiHQjS+sfJEfhcC8rVGIcuR32/tQPyyrIMm+wlcxgHp1VmldFgVK8vyaFmQ9RYwQ+6KlEgJulOC7l1yplYLsNB0mtXmLDdWy6288eGhWjp62lCaDl+XX6/D0yW09TSgIvqApGdOgwOSIVD1AvI/DIG6FYDCA4zWDzHM17e/j4/GsMbxSJ8AAAAASUVORK5CYII=",
    "oil-service": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAACaklEQVR42u2WTUhUURTH/zNaOBVFFprFDGmFUTCLlDYWkVCbMBcRERbUQoMiCQozixatKhCMFlFCUBOCkEVJhIlJJIREREbZYqAiosQotBhJx/drMfNm3ryZ53wQLcKzuvfc+ztf997znjQrs/JPxZUwK9nhNoc/uowszLwkLsdn3upOmOU7jNOG6tudr8Imfbwijd4MZ5l1KQxksM2da1Xdf++AVmGT/oLYabV97XQ5cZ5HdpDNJhYCShyK7rm3TcaYRTF/ruZIUsnJBo9E+xcHf70QrrNqAlAtFZ0PAUZ3hTLlFIDqdJg8vTC1R3awZwIwuvz2S1ZTZU42VSm8rzPJ3naJO+eG7OqyaUsB7f6kAGDc9qeIrzgU5yaTOAXgQQyr/XTdHQt1pLFduvxUkvT2TarUW80ofTcWHRxqiy/cgs9FTgWLHEfkJfUBobXxtQXvoMedHmwEYNByZ/whOJ0WLP0FZ79Bk2W1HsJb0oE98NC1F0KrlUmaMbAWxn3SfbirTNKMgU/gmKQVP5m2unRM0wT9MFIgSZegVRmkaYKNcEGStB5eWFtHe4fyOoqcG4NPehW5JL/lS3jIhyrKl/cNJwEb480p2toN5SVu8YdILVsl6ShcizwheG4zfsBIyY0ulaTSMFM1kopfwxl7Jy9bHB0s2RV8HNO+/y5JutogugeX1RVqpHzMoRDeIGywK+cNRCMYr9IMXDKogosTAP3rbAZdCdypVBYX7jyyf41NVz855LVwLRk3/mcQ9ObA6TARMltOOgF8WOkNEjmmLKQFCGbtzyRz4aJkDpzUbBjNuX2NKyv/x5/AP6ikrk/kWzUnAAAAAElFTkSuQmCC",
    "mot": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAACXElEQVR42t2Wy2sTURTGvzRpSBMRK4K4sEnBuvJRiYjdRCESRGotjSAqtK4U3YgrX/+AXYhUCoJuXCgIUbBMsSAUNAWprXGRXWmRurE+ArbUTGIS+rmYOJN53hsfC/1WZ+7c3z3nnnPmzgV+UT7n4VCbbpbK0ou1Xs9XqauavxaQ4yIztOh1WAocpU0jMly4St6NtevqvEdW2iTAHrJg2lSgQPbYphlTIuf3xwCgHQhPm2MAHnwFgMXpO0XbCnsWKKGFblsq5ymld+ssoV7YhsqttwQQv4yli6ZFR7ZgOAfAF7/U2nnuptnjY/KGZsXI2q7GV7trZFQzh8mMxWMX8EazFue7/FOKkYTwMT/m3mv2LLDdAvoA1s0zWf/606Zw1s7WDRrN3WIv5Kvjn8wDHwey8KijoacvD+7dpD8VZl8sI1J065c8mXZtpuAj3gcApMm8e6h27skJDIUsgy0yXC+QKTcNBjO9wMQgmgWDmT5gYqDcLOjGiUBXTgC6c1bQn4qa8tkHjPd7no/1BrjNb0mDU0gqwYZZ7g3QjYiSbKzfeLrinYW6xwMqqSZd/Jk8Wns1sUqqhwAEx0g+szSaB/iTdOQ8QSRVUj3iEKcIRGJVO9Bs/kSfVba/BAjr59Q5k0dL4jo4ttzk4alRUf2c/5nZhPAzlTk6/nXQlpz4YMhhWvFhTgAGnm90dDC0ufaXQq2lXEKtifaYy/13dfxtcAnYKp7dAXywZDWXwtW5mTVvJ/uu6HcTXdEVuZvVSod1uVPfZbjySXsgO5UvIuzz2A7ny/wGn+ceuYw/oB+BG9RNc8XGpAAAAABJRU5ErkJggg==",
    "campsite": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAACvUlEQVR42u2WT0gUYRjG33V3UELMiNYkSFCTBDskJnTpooiCePaQkl0tlhTyuh02rUOH6pYmdOsSpJcuXVbYg6CHAgWhQ6jZH6k1DadtZ38dvpnv2z+uO3MMei/77Xw8O+/3Pr99ZkT+8Qr3NXnLpr5wAOFjDjrUquOAxwGESVixwrFY2FqBZADhIBBPQCIODAY55DxkbLAzMB9oOic/4tbWqWBz7ckpXa4/oCHWphJuWgGFk16rE8F0DWlPmG4IJJxF12wQXadjhE63f10oBUAmA0Aq5Fs4qu4Vj6vPEb+62m0AVq3IMgCf63wKZwCwL4m0HwIw7U/XYgNwV0RkCoDfbb6Ei2okYRGRqiQAC350vQD8cm/SvA/AgA9I1wEY977fAmCj2iekb7V3oTf+kI2mAfbOmyvnvgP8bKwgnANgLP/STT/IdjkAiyojY7GwGbPTVRnSXdVWAhIiItK4WxHZEQCGRUSk1Qa7VUREhishqyB9lceB6/zLCsjOAHyN5nHgOn9651hkW22AIc1BKgXrKqyGQDdeBtLnmgOnu9PRzs8fg2xvXv5G0/BMZFY7rxJ6oCykXv7Owd5ZkegP7XxPrhyykwBPTFjdERGZMGH1tAyy0TTwoVZxsARrlohI5L12/sTG0cjOAc41E1b95uCu81ezRyHb6QAPDAevvY0F4/zDI1I2tASs1WgOTMq0HGrnq9+VIjsK/Lliwuq+2Zo2P3M5U4xs7TYQNxzs1BXuec7Hi5GdAVYtM47rxX8Z1/nIciGyLbbKXw1pwTlCSeN8+2FByi56+etBWjpxz/mpfGR7df5qSEuelp7zVUnTuLVu8teDtIgqg6w076vGIyK3L4psTbqnvyGyc68Eqy/1MhbKqvWnNrkw/khCEvlWH/glMX0mWyWSC/52mROJSLZvtCagzn6Rlf91TP0FD/teYvgcZvwAAAAASUVORK5CYII=",
    "habitation-battery": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAACZ0lEQVR42u2WT0hUURTGf29mNLUc7WURQS0Mo8yinE1ErYQ2IUmTFLQpIQadWrRJauEm2qVQMBhMQS5qoRDVrn2YSFmaGBLZIuifM434byZs3mnhzHvX4b3xPVcRfpt37nfvd9857557zoN1/A/QVLs6b80vKXTJprw1I7Z7BEclj0TIokMJkx4N2gqbxUK3RXcrdLNF+yyzVHXP1lSX+Fa8dELXdV2PF/oS13Vd1ydWcIEVo2wKIFMozKQAsnZf9XjroYrNtaQnAHZu4+cXc4U5qi9nKrX4rv+lou7Jimtke6wjbBdPiORdDSSDvO6dY+uO9wYAu/mkRJMf+Q58naayI8RMTS7cBpEF3W2qbVkUacgdRx18/uVWmJyCupzQB4b77DZMUTFEXl1ymCkURr7dVy7M6d4jsQ3O24ZFxvL2D5F6c2L/rMi4VrB6TCRs88ZyKDfv2UAl8+fEnavq1ON9SNu4w6ya5OEmP2VwI2FMxpbg5km4NQBsv1KTW7Hw6I1NjI1KVl2FFkPkhR/gmcUnA04xmtjbp/HxbNYxEMXVkTNNfi6W8CRhTMaqnwfJtGmaAJFxy9U/TscxKxICeOpYnoq7WnZq+XnwKC4zJw1pINO3PJwedCvs+v7gA8CFKv08cH22WCarMSqlcFJk2CaS1Y6Dzj0Yl52vm6NwVyfcG8a78M5Gkl14F55ogWtJ70LtLgw9xLuwtJZs1FiD8Hd0qGOkaDUKOPDx+CrFzmcVPJdQiumaKrkG+JNVjMTmXOkqo41W7yDirVtZNVrr9tIfb2tKRz7WerjClasLb/sH1/8O/z38Be0HtZZniO1CAAAAAElFTkSuQmCC",
    "solar-panel": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAACnUlEQVR42u2WP0xTURTGv74/4Z+xyGuChVAHrMXNBOLkgpODY2VgBhNidDKQMBlGlYGIgnE3btpojAMJbCQmGhOWog3BkoAmRQhRsS3lc+C29953Lbw2mDh4pnfOvb93z7nneycP+AvmuvVxvblcb/VVq/rSoOcN1gW6gFsXeLgdAzi8OHLU5pHFYTPYUCDHtcgUOaUFxslCgwGGlqiS3q25HXJn7mabynEpZB7ZlZGkPbZFYd9u25LLdP2pgq4MySQAhF9TsVcnASBZlTsgJwC48yS37/XHYpfvb5OccwBMVOeAzlSqHcAkyeeeqPUFybsA2lOpziMuPV4gn1baZD0j892BWjtLrjRKt3mVfBRIEhvkkBq4Tq4HEViC3PPUQKRExgNotQP4sqkGcl+BzgCgBazqkRXANraZkWxbfmxNi6TPvZzlsQ0kIVr3RGDie1GbSwxsYoIdXM6QFzxHb0gBz9dSXY/yvE4mT1VsgRyV3ii5IL0kuQ4AcAAgHAXebVVe0wpkpbcGhKX3Hoi2bpdTTQD5rFIFkFOEAyg3sPoLiEMBP5Y0UNHcJhCR3n5GFFkGl+VaS5P/xKZm6S4DiQrYo4ER+EH1yLQKJvzg7q50f+5qYPlEB4B9Fhi4VFmKAnist+7OhvrVxW1xIX2s0fpEqh21fhkdItVuIPtGhi9ewKd5ZVt/HB/eSvdKDN1yrM0oGx+SD9T3T5PT+hCcEanq3fD13y8dLB8owDK6gYjWRr90yv2wgPBpIH0ImNPBNBBtBSxD4j6NG6kKmVuGxI0afakKmVtGiT6NGyoXRVrGpfo0bqhcyNwBEoB3TcbPAHtXNaHsORj4rJXSA4Rg/WiseRrnW0oWbLuOvyMLDoo3hmv9vdp/UsR/+6fsN2rfYeyUwsNRAAAAAElFTkSuQmCC",
    "levelling": "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAAAAACN7WTCAAAEKklEQVR42tWWS0xUVxjH/8yMoAIRrY1aK5ZHfSy09iFVoIqPRbUJKK40JkZqE2OIQhOTJrbRxNh0qYNKrEqUtglRi1VBqE3bhY5RNHWU1GhBEJB2U1lUSBk6nF8X87j3zgygS8/qfo/fPed+93/Od6SXZiSNFEjPmrpQ9/7ufPYiYO7aFXmvhZ97W369/Oi51pDyyXWcw/i2pYyJjavoDacPPoP+wbDxZOe40bllvwPw4GBJtssLXnf2ukMPAWgtHAVz7x8GAscXS5K84JUkvX8iAAzvc49YyCuAOTEzbEZBaVaNAZrTEnNTbwHt+VHbBkqFHUDL1ITz3QLqJykxqIwLQEuCOd1XgKMujQTKXQ00xX/nfqDa4YkBpUPA3rj/MAz1LoerEirl3vCtz/fNBpckuS9CsMDJee5C+6RYLVSMm38vJAD/PEnK6IBWpxIqwOTHf/j8vojs+uZK0jID5Q599sKJeG7BH2DObN161oDfJUmnoMeu220wONPBrD7funE3YA5I0iYD6yUpMwBltrTrcNyOTW8GehoA2C5J5+C0JOkkXLPy3jSw2MaldgDUFQwA1ElSGfgkSUvAZEuSS5I+TNLDW/aNnCX5ijf77kr3/Y/+uT3NCt1oU9KaKLhSarJxqwrOPdlVeCmodun+23np757UR1JbKNgsFUUze6HE4lYavg49bQCzqRz4MlIcqRR6ovI2kGWBP8CZsDz9YM61A/BbWFa5YCJSXwSDlngnDEBx+HmeJYA5Ea0HYKEkj6TJUvCoJMk8PPLfnIka+imc9SC/7i1J0p2NnZ/ODfmCycqw9BYdlcqHDmvdrtLTvqfwniptSbsiVXWM2z8PfmVZpn5LQb8Uv/U9kvzSwHeRpWpo+55JSdhSJs6Q/tThpPBSN0/UnYTFUSOstb+7GPrHWzOFi+OS9AilZFqJ/0p7HHtL+nEwar2RLKsGvbDOJhxgt2XmrG9tf8cyS6E7atTDQdsUlyGQHmlKnwUd+0hVcDZqlMMDW2xaF39tOVIyQdKqG8BRe3drgx3Wagzk2aIzPl5lYKjrcJEBHufaQkvA2OTpiz05ZoTaVBVw6VV7oAauOo+OwCwHmf99P/S9fqC2yOGePQRb7YfVE6iJkcb4Baunx+mlFrqT7Y6dYArH7tbLjb00kuTxQ9eU+APZ6ZncAfdifIXDcMEd3wIcfakBgktjV7EPODZ606kCPo9vc81AtXuUNncMaIzfhkprAS5mjAROaQBupiZs5S1A5weJweWPgZuvJC52WhNgTmXGg7NrDdCYOuJ1ZW8QCJxc4gSX1gwBwS9co/zhglAjbfOW5ri94PXkllaFzlX/0tG14SnvCR9lgX7oD4SN7h2eMWWVXHbNxFwCr5YlP9+1M3vNirzIZulp+aWp80Uuuqk5UxbJ/7RjQC/9+B8km8GVOHfKdgAAAABJRU5ErkJggg==",
    "_kamper": "iVBORw0KGgoAAAANSUhEUgAAARgAAAHgCAMAAABJkYLKAAAAYFBMVEWjrLPQ2+NQVVm6xcscHiGyvMI9QUXf/P85PUIFBwoAAAAbHR7p9v5+hovp9/9vdnt2foTw+//q9v/q9v8xNTjq9//Z5u3p9v9PVVnq9/8kKCtjaW6ZoqiMlJmEjJLI09oON0yBAAAAIHRSTlP/////////CP//AP/+/4L//w1yT//P/zD/sv///////3/KViQAAAzWSURBVHja7d3pdqJKFAXgA6gJYRJEZPb937IRlEkQCoqEqt7nR691e3UUvhS7Bigu/aAGi0AAGMAABjCAAUy/3NvF8y43FzAtEDu6mnVdI3sPQPS3Ii2QfhVAf+nzJzC3S6eNfKqS53+AcQsTk7muv994aC8mgUJZRkow/i+KtvMlHUyBMnLtBBrlTugb+rMMP3TyUaCi6bjSwIy1lEBLnTDWR8r4TnIK/g5naxjXG0AJjnlyMvQZZZyS/DjAE3muyDA37/36UVLH1xnLV3NNeW84NyFh3NtbqtwzldmkrZPd321cwWDcflsJ0iTWV9chzPotZ6t2swXM16WbKwolicOtkoS6ONEmvTh/mJvdOWzt7Ptkci3yfUvZutnwhrl1GovmFNdPYnIvR9fjpMN95d2FE98RSztZSC17ZMfcoJKyL1dpOxriGS0tFsV6Zq1vblLP7u3gtHqqK8/BDTeYL6+dtqe6I6l+qffc4lR5JUH1F5zaWcyPhvhfRIraGtQeyr/KdI6VlR95aA2Pkzv/C4oPzK1h0dTOWYRle9G5VskQdr9Ga2huu4Fxmw6avnsnUUZvzhcmf3ZMnTo1QWy7+4C5NCzvg9vz4+/PfGFGPtNP6wO57ADGjZpx1/yT2AKmoKlbTeT+NUzdXLQT20lsAVNcUBqvRrMO5uuVLkHCfhJbwBTj7Nfqjf31dzDuqzNKDX0vMLrxipqr+1cwt1dzCZeexBYwRd/9ajS3v4F5xQt9WqT8te6602hofdAsh/Ha87nx397vDPAGfx+PKcLvwzxdlInFyt+YEgzVd7BShta5aIep03hNInkt4L1NIsd+I9o6GVrlQtP3QLZddpgRNN5vwjxzl+a0/O0WquY11oUJTCv66ZnJsc3S5vw0WtZrL4FxTbZE5b8YPvebn1/s/g7MVzXeTRk6EiN0eK3gOaHB8MW0eAy8AKaaH2m6CGVUfZP9GzBV8CqGLoaMsjCAaWHAfOuClL/wYqJlF1KiC1POsouJFvXUR12gOi7qs1lhyoXMIBYJJi5jJtoW5sIyvtpLnZc0GUaY6warCNvXfUGToQUJE4oGoy5oMsSeMIqu/wdNhtjHMKF4MCr7lImYV2EEbDC6HjCvzBBz9J5FhLHK4e9WMFX08hrDGEbs+2oYhmqSVA8vns/Vw4dJUv6178cGrxlZzBy/xHolLZ9VH/xTqBb7BOio3INg7uJLENyVIxX7DdTw5B8Wf7nGei0R65XEOriLv4tNE+nxrvBZpFLux7TYlPEdL5kxRdvAuCxX0mMTyeddNmvrsY+nvW1lzrXkbgJzmdUnxWpipdqGIAObWKxEnfx9KYzLMsQYMR9uDMShk2rzrxglUMr0oPRRWVF5/viz/E8qk6j4J/M/7uMmH11PGUOGGIe9yfD+B4umTyG4a5RmlpM8O5x5VXZdiWNlKWn36YaopFbo8wgZYsze7zk7ZrocxzRzVNU/GDwq9sPEymiiZRZ7f7574XNiHMkQY/Y2X2eoTnofP7b7kYpLnxPHQB38Iszo+OkIUqf1YK3BmL7ENrwLnu0kSRXz4x7HzUDegR57KEfT/p4mfmtWsAXMpRreHcLzSJ48ugf190T611g5PBjW0fKi19LYxr6MMMrgVwfHIkViYwcVq052HGw9CmN/TcwPCvW+j4pWYuysih5hpPF4vwGjpOcwNnZbcXh+D8ItYNo7tAKy9mzS1rE6m7cj/jBuK+dPB0OkKvbf1s9Fu9xhXs+u+oaQ5bM+4UqMERMYghbrw4rEds/aPIoKczTZ7mET00ypeIxKVJjnY2dX3jCv7HVEhXEY05cYn49XRYVRGZ+iJ7aIMWNRYWKTLWSILWLuhrB1ZwsZYosYEheG2EKGeu8u7FU/YixxYfJ+yLydbOfNadTsER56u1Z/BqmKC6P255FDr79qdvrT+5byIZhI7AlBe1IQfYBpbWen7kxoBOYVMcFBXJhD0AuZkVO+tWFc8zPMy00zBC6tN48cO2e3BWM/V+Pe3tnRixgSGYZ6IfP2npHnqp/dwFQNRhu4j9eLGEdkGKcXMgP3UrWmyVDdIIKhZyx6rS4UGSbs5cPQkyrNk1dUNwhLH4WpIygWGSbureKNPnkVvWDc8V2G3eGdYghdSneIN74lw33CtO8xDsLYMmRvk772OEx1v/L2hLmM75vozCDNXGyY16Tg+gHm+GpS9PnBl27EJGLDJN2QGd8r6LVh8nGY+h0xJ7FhTt13y4y/N6IDY43D2FJ0Sq1uyR6Hsdow9vhzzZ2IEbxTarqlaBzm/IKbAVNHTCo6TNoJmdUw9cz7LDrMuTODXg3jSTEh6EwKPC4w9WMOvugwfuehh7UwdcQEhvAVtENmLUwdMUfxYY7tkFkLU0dMJj5M1g6ZtTD18M4RH8ZpD/HWwtS3D1TxYVSzNY9cCdOsk8fiw8TtFe+VMPUM8m5IUPfWPHIlTB0xJAMMtUJmJUwdMZYMMHkrZNbBNBGjygCjtkJmHUzz3mtfBhi/9fbsdTD18E7k29bG+w3sYoi3DqaeQWqGFKU188hVME3EkBwwzbsK3ZkwNPgu1ObxEEcOmObNn7fBE6Y3mOGq3v8hxSpVa60qqE9tuGbARDJNCLqTgmgaxpuz39uQpOZscfc6N/Un3ogqC8ycN8W69YNDnj1cUX1F5rLA5PUpRSMn7bnTD0DbdfYmssAk9SnZK54Mv9a8J1lgTvUpXZfDtMLHkqb6j2cugbnUzU62mt6dTpMRo8kIo02GDE1GTCojTDq5CZsmI8aX8FpS/MmQoekXoxiJJVklRvMQ4hIYb/b/rUK8oqlN2DSVvZacMNZU+k7CnOWEOQNmSxhHsuIGI1tvDRjAAGZfMLKNfNFdYxwDGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAAYwgAEMYAADGMAABjCAAQxgAAMYwAAGMIABDGAAAxjAAOZ/gTmEDpcKD1LB+GRyK/LlgUlMruXIAuOYnCuRA8Y3uZcvBUyVL/fc4lD5vcoZGWAO5alkvPrZrPy4gwQwYdle+I1AyjYTSgBTRm/ODybn0jHtAObMefx85ndUgAEMYAADGMBICLNoBYW2gKFFh7IZzPJZH2+YZQUYwABmVzDe44et1qctWkI5bgFzXHQo7VN5fIq3BiaXs7vO/x5mn8sO2WqYTM6FqlUwl8cPp3IubaaPT7msgSFui+E8bkRyWwynNTC3xw9rct4+UR4fc1sI4z5+OJDzhlvw+Bx3IcxXf1Sky3OL1lwD81P+dKxLeFM/Lj/qZynM9fHTKpfOxAgdHncindDgcjjlGOK6GMbm1XB3V87UVOkzjMena9xhpVPju88wF86D1v3UfWoY8xnG5TPK3F8dJjulzzBV+obywUxn7wSMzXWas5/KJrN3AubCaey7twomI2YCpgqZk2wu6nTETMD8RFJeS+WVFP2sgamuJUMuF2PGlTQF4/Kaze6pkhlX0hRM1S/dJRzd2T/rYMrFKk4TyV1F720lTBW/ikQpYygzoncGzM2UbIp9ntVgpmGeTSaWxSWe12BmwFRNRpMFRpvXYGbAVB1T5x62wFXes57skubBuFd5eqaqR7q6XGCeF5MMU6bKZcaFNA+mWuI0A+HbjFoG7+clTSYYN6qkQylcIpcbzM/X1RR/OPO8ITrPZSbMK4BNEnYIbDzv+V3nucyFqduMIujlFCpsLrNh6pwxScBBcPy6RRzNdZkP8+Par7vHqWA0cfY6cnu2CwPMczmvohGo51bT+rAvDCfLAtNcTkXWnH0RVPyzUh/y/MuIGabdaAqbLNz1TcpDmCmtw72wnSkjzI/rdR5WUdKzs8s6p0rnQD33Z1uYNxohipllCUxBc4lEUoku7oKTXAJTNhtBbCLPXXaGC2HKdmNf941ytS/u4tNbDlPi3Dx7p+Xd3FWntg5G4gIMYAADGMAABjCAAQxg/o/6B7kvP9ee+hO7AAAAAElFTkSuQmCC",
}
_KAMP_SL = {}


def kamp_slika_vir(ime):
    if ime not in _KAMP_SL:
        _KAMP_SL[ime] = Image.open(io.BytesIO(base64.b64decode(KAMP_PNG[ime])))
        _KAMP_SL[ime].load()
    return _KAMP_SL[ime]


# ---------------- lega na zaslonu ----------------
def cel_zaslon(zw, zh):
    """Zaslon v razmerju okoli 2,67 : 1 (1920×720). Teme z okroglimi merilniki imajo zanj svoje slike (teme/<ime>/cel)."""
    return 2.4 <= zw / float(zh or 1) <= 3.05


def polje(zw, zh, n):
    """Lega polja števca 1240×400 na zaslonu (x, y, š, v) – enako pravilo kot fit() v index.html."""
    o = n.get("app_okno")
    if isinstance(o, list) and len(o) == 4 and all(isinstance(v, (int, float)) for v in o):
        return tuple(float(v) for v in o)
    if n.get("tovis"):
        k = zw / 377.0
        R = float(n.get("tovR") or 368) * zw / 1920.0
        A = float(n.get("tovA") or 1)
        w = 290 * k * A
        h = min(R, 85 * R / 103)
        return 0.0, (R - h) / 2, w, h
    if cel_zaslon(zw, zh):                                   # 12,3" 1920×720: podoba zapolni cel zaslon
        return 0.0, 0.0, float(zw), float(zh)
    w = float(zw)
    h = min(float(zh), w * STH / STW)
    return 0.0, (zh - h) / 2, w, h


class Risar:
    """Sestavi sliko števca s PIL. Nespremenljivi del nariše enkrat, vsako sliko doda kazalce, lučke in napise."""

    def __init__(self, zw, zh, n=None, svetlost=1.0):
        n = n or {}
        self.svetlost = svetlost
        px, py, pw_, ph = polje(zw, zh, n)
        if n.get("tovis") and not n.get("app_okno"):            # TOVIS: podoba sama (ne polje okoli nje) zapolni 85 mm visoko odprtino
            visje = min(float(zh), ph * STH / SKHH)
            py, ph = py - (visje - ph) / 2, visje
        self.zw, self.zh = int(zw), int(zh)
        self.x0, self.y0 = int(round(px)), int(round(py + SKTOP * ph / STH))
        self.w, self.h = max(64, int(round(pw_))), max(32, int(round(ph * SKHH / STH)))
        self.sx, self.sy = self.w / SKW, self.h / SKH
        self.razteg = self.sy / self.sx
        S = slike()
        sx, sy = self.sx, self.sy
        R = lambda x, y, w, h: (int(round(x * sx)), int(round(y * sy)), int(round((x + w) * sx)), int(round((y + h) * sy)))
        # --- ozadje z zaobljenim izrezom ---
        oz = S["ozadje"].resize((self.w, self.h), Image.LANCZOS)
        maska = Image.new("L", (self.w, self.h), 0)
        ImageDraw.Draw(maska).rounded_rectangle(R(3, 3, 1848, 502), radius=int(38 * sx), fill=255)
        bg = Image.new("RGB", (self.w, self.h), (0, 0, 0))
        bg.paste(oz, (0, 0), maska)
        # --- številčnici ---
        for ime, x in (("hitrost", 251), ("obrati", 791)):
            b = R(x, 30, 476, 476)
            f = S[ime].resize((b[2] - b[0], b[3] - b[1]), Image.LANCZOS)
            bg.paste(f, (b[0], b[1]), f)
        d = ImageDraw.Draw(bg)
        # --- okenca kilometrov (preliv kot v index.html) ---
        for x, w, _ in ODO_X:
            b = R(x, 361, w, 30)
            hh = max(1, b[3] - b[1])
            gr = Image.new("RGB", (1, hh))
            for j in range(hh):
                t = j / max(1, hh - 1)
                c0, c1 = ((0x2a, 0x2a, 0x2c), (0x15, 0x15, 0x17)) if t < .5 else ((0x15, 0x15, 0x17), (0x0b, 0x0b, 0x0c))
                u = t * 2 if t < .5 else t * 2 - 1
                gr.putpixel((0, j), tuple(int(c0[i] + (c1[i] - c0[i]) * u) for i in range(3)))
            gr = gr.resize((max(1, b[2] - b[0]), hh))
            m = Image.new("L", gr.size, 0)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, gr.size[0] - 1, gr.size[1] - 1), radius=max(1, int(3 * sx)), fill=255)
            bg.paste(gr, (b[0], b[1]), m)
        self._zamegljen(bg, (408, 403, 166, 28), "#0e171e", 1.0)
        for (x, y, w, h), c in (((1381, 189, 124, 27), "#071519"), ((1625, 189, 134, 27), "#081318"), ((1343, 429, 448, 28), "#0a1317")):
            d.rectangle(R(x, y, w, h), fill=c)
        self.bg_on = bg
        self.bg_off = bg.copy()
        for x, y, w, h, c in LUCKE.values():
            self._zamegljen(self.bg_off, (x, y, w, h), c, 0.88)
        # Kos prižgane lučke: okno sega malo čez rob (mehak prehod), zato so v njem sosednje lučke zakrite enako kot
        # na ugasnjenem ozadju – sicer bi se ob prižgani lučki videl še rob sosednjih nad in pod njo.
        self.lucka_okno = {k: R(v[0] - 9, v[1] - 9, v[2] + 18, v[3] + 18) for k, v in LUCKE.items()}
        self.lucka_kos = {}
        for k, o in self.lucka_okno.items():
            ena = self.bg_on.copy()
            for j, (x, y, w, h, c) in LUCKE.items():
                if j != k and abs(x - LUCKE[k][0]) < 200 and abs(y - LUCKE[k][1]) < 120:
                    self._zamegljen(ena, (x, y, w, h), c, 0.88)
            self.lucka_kos[k] = ena.crop(o)
        if svetlost != 1.0:                                   # nočni način: vse temnejše (kot brightness(.55) v brskalniku)
            self.bg_on = ImageEnhance.Brightness(self.bg_on).enhance(svetlost)
            self.bg_off = ImageEnhance.Brightness(self.bg_off).enhance(svetlost)
            self.lucka_kos = {k: ImageEnhance.Brightness(v).enhance(svetlost) for k, v in self.lucka_kos.items()}
        # --- kazalci (s sijem) in pokrovčki ---
        self.k_velik = self._kazalec(S["kazalec"], -18, -34, 1.17, 4)
        self.k_mali = self._kazalec(S["kazalec_mali"], -13, -32.5, .58, 3)
        self.pokrov = S["pokrov"].resize((max(2, int(72 * sx)), max(2, int(72 * sy))), Image.LANCZOS)
        self.pokrov_m = S["pokrov"].resize((max(2, int(24 * sx)), max(2, int(24 * sy))), Image.LANCZOS)
        if svetlost != 1.0:
            def temni(im):
                a = im.getchannel("A")
                im = ImageEnhance.Brightness(im.convert("RGB")).enhance(svetlost).convert("RGBA")
                im.putalpha(a)
                return im
            self.k_velik, self.k_mali, self.pokrov, self.pokrov_m = (temni(x) for x in (self.k_velik, self.k_mali, self.pokrov, self.pokrov_m))
        self._S = S
        self.f_odo = pisava(31 * sy)
        self.f_trip = pisava(23 * sy, True)
        self.f_mali = pisava(25 * sy, True)
        self.f_opomba = pisava(max(15, 30 * sy))
        self._napisi = {}
        self.R = R
        self.uvod = None
        try:
            u = Image.open(os.path.join(HERE, "splash.png")).convert("RGB")
            k = min(self.zw / u.size[0], self.zh / u.size[1], 9.0 if cel_zaslon(self.zw, self.zh) else 1.0) if n.get("tovis") is None else min(self.w / u.size[0], 1.0)
            self.uvod = u.resize((max(1, int(u.size[0] * k)), max(1, int(u.size[1] * k))), Image.LANCZOS)
        except OSError:
            pass

    def _zamegljen(self, slika, r, barva, prekrivnost):
        """Zamegljen temen pravokotnik (kot filter sblur v index.html)."""
        b = self._okno(r, 10)
        sloj = Image.new("L", (b[2] - b[0], b[3] - b[1]), 0)
        x, y, w, h = r
        ImageDraw.Draw(sloj).rounded_rectangle(((x * self.sx) - b[0], (y * self.sy) - b[1], ((x + w) * self.sx) - b[0], ((y + h) * self.sy) - b[1]),
                                               radius=max(1, int(6 * self.sx)), fill=int(255 * prekrivnost))
        sloj = sloj.filter(ImageFilter.GaussianBlur(2.5 * self.sx))
        slika.paste(Image.new("RGB", sloj.size, barva), (b[0], b[1]), sloj)

    def _okno(self, r, rob=0):
        x, y, w, h = r
        return (max(0, int((x - rob) * self.sx)), max(0, int((y - rob) * self.sy)),
                min(self.w, int(math.ceil((x + w + rob) * self.sx))), min(self.h, int(math.ceil((y + h + rob) * self.sy))))

    def _kazalec(self, im, ox, oy, merilo, sij):
        """Kvadratna slika kazalca s središčem vrtenja na sredini, pri enakomernem merilu sx."""
        m = merilo * self.sx
        w, h = max(2, int(round(im.size[0] * m))), max(2, int(round(im.size[1] * m)))
        k = im.resize((w, h), Image.LANCZOS)
        r = int(math.ceil(math.hypot(max(abs(ox), abs(ox + im.size[0])), max(abs(oy), abs(oy + im.size[1]))) * m)) + int(4 * sij * self.sx) + 4
        pl = Image.new("RGBA", (2 * r, 2 * r), (0, 0, 0, 0))
        pl.paste(k, (int(round(r + ox * m)), int(round(r + oy * m))), k)
        a = pl.getchannel("A").filter(ImageFilter.GaussianBlur(max(.6, sij * self.sx * .5))).point(lambda v: int(v * .7))
        s = Image.new("RGBA", pl.size, (255, 138, 30, 0))
        s.putalpha(a)
        return Image.alpha_composite(s, pl)

    def _napis(self, besedilo, f, barva):
        kl = (besedilo, id(f), barva)
        im = self._napisi.get(kl)
        if im is None:
            if self.svetlost != 1.0 and isinstance(barva, str) and len(barva) == 7:
                barva = "#%02x%02x%02x" % tuple(int(int(barva[i:i + 2], 16) * self.svetlost) for i in (1, 3, 5))
            if len(self._napisi) > 300:
                self._napisi.clear()
            b = f.getbbox(besedilo)
            vis = f.getbbox("0Hg")
            im = Image.new("RGBA", (max(1, b[2] - min(0, b[0]) + 2), max(1, vis[3] + 2)), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((-min(0, b[0]), 0), besedilo, font=f, fill=barva)
            if abs(1 / self.razteg - 1) > .004:
                im = im.resize((max(1, int(round(im.size[0] / self.razteg))), im.size[1]), Image.BILINEAR)
            im.baseline = f.getbbox("0")[3]          # črta, na kateri stoji besedilo
            self._napisi[kl] = im
        return im

    def _pisi(self, slika, besedilo, cx, by, f, barva):
        """Besedilo, vodoravno usredinjeno na cx, z osnovno črto na by (enote risbe)."""
        im = self._napis(besedilo, f, barva)
        slika.paste(im, (int(round(cx * self.sx - im.size[0] / 2)), int(round(by * self.sy - im.baseline))), im)

    def _osnova(self, st, zdaj_ms):
        """Ozadje z lučkami in napisi. Na novo jo sestavi samo, ko se kaj od tega spremeni."""
        utrip = int(zdaj_ms / 357) % 2 == 0
        luci = tuple(sorted(k for k, v in st.get("lamps", {}).items()
                            if v and k in self.lucka_kos and (k not in UTRIPA or utrip or st.get("test"))))
        odo = ("%06d" % celi(st.get("odo", 0)))[-6:]
        poraba = st.get("cons") or 9.6
        kl = (luci, odo, (st.get("dnevni") or "dnevni") + " " + fmt(enot(st.get("trip", 0))) + " " + ed(), "—" if st.get("temp_ni") else "%d °C" % round(40 + st.get("temp", 0) * 100),
              "—" if st.get("fuel_ni") else "%d %s" % (round(enot(st.get("fuel", 0) * (st.get("tank") or REZERVOAR) / poraba * 100)), ed()), st.get("info") or "", st.get("opomba") or "",
              st.get("vrh") or "", st.get("dnevni") or "dnevni", st.get("alarm") or "")
        if kl == getattr(self, "_osn_kl", None):
            return self._osn, False
        im = self.bg_off.copy()
        for k in luci:                                        # svetlejša točka zmaga: sosednji prižgani lučki si ne zakrijeta robov
            o = self.lucka_okno[k]
            im.paste(ImageChops.lighter(im.crop(o), self.lucka_kos[k]), o[:2])
        for (x, w, cx), c in zip(ODO_X, odo):
            self._pisi(im, c, cx, 387, self.f_odo, "#f4f4f4")
        self._pisi(im, kl[2], 491, 425, self.f_trip, "#dcecf2")
        self._pisi(im, kl[3], 1443, 212, self.f_mali, "#eaf7ff")
        self._pisi(im, kl[4], 1692, 212, self.f_mali, "#eaf7ff")
        if kl[5]:
            self._pisi(im, kl[5], 1567, 451, self.f_trip, "#eaf7ff")
        self._trakovi(im, kl[6], kl[9], kl[7])
        self._osn, self._osn_kl = im, kl
        return im, True

    def _trakovi(self, im, opomba, alarm, vrh):
        """Opomba spodaj, rdeča vrstica opozoril ali vrstica na vrhu – enako v vseh podobah."""
        if opomba:
            t = self._napis(opomba, self.f_opomba, "#ffb020")
            x, y = (self.w - t.size[0]) // 2, self.h - t.size[1] - max(4, int(10 * self.sy))
            ImageDraw.Draw(im).rounded_rectangle((x - 12, y - 5, x + t.size[0] + 12, y + t.size[1] + 5), radius=8, fill=(20, 20, 20), outline="#ffb020")
            im.paste(t, (x, y), t)
        if alarm:                                             # rdeča vrstica z opozorili čez vrh
            f = self.f_opomba
            t = self._napis(alarm, f, "#ffffff")
            if t.size[0] > self.w - 40:                       # predolgo: manjša pisava
                f = self.f_trip
                t = self._napis(alarm, f, "#ffffff")
            v = t.size[1] + max(8, int(14 * self.sy))
            rd = tuple(int(c * self.svetlost) for c in (168, 28, 20))
            ImageDraw.Draw(im).rectangle((0, 0, self.w, v), fill=rd)
            im.paste(t, (max(4, (self.w - t.size[0]) // 2), (v - t.size[1]) // 2), t)
        elif vrh:                                           # vrstica na vrhu (PIN daljinca, manjkajoč podatek)
            t = self._napis(vrh, self.f_trip, "#ffd27a")
            x, y = (self.w - t.size[0]) // 2, max(2, int(8 * self.sy))
            ImageDraw.Draw(im).rounded_rectangle((x - 10, y - 3, x + t.size[0] + 10, y + t.size[1] + 3), radius=6, fill=(60, 40, 0))
            im.paste(t, (x, y), t)

    def _koti(self, st):
        return (("v", self.k_velik, self.pokrov, 489, 268, pw(SPDA, st.get("speed", 0) / 180.0) + 7.36),
                ("o", self.k_velik, self.pokrov, 1029, 268, pw(RPMA, st.get("rpm", 0) / 5.0) + 7.36),
                ("t", self.k_mali, self.pokrov_m, 1439, 164, 204 + st.get("temp", 0) * 132 + 12.9),
                ("g", self.k_mali, self.pokrov_m, 1692, 164, 204 + st.get("fuel", 0) * 132 + 12.9))

    def _merilnik(self, osnova, kazalec, pokrov, cx, cy, kot):
        """Izrez osnove okoli osi kazalca z narisanim kazalcem in pokrovčkom. Vrne (x, y, slika)."""
        k = kazalec.rotate(-kot, resample=Image.BILINEAR)
        if abs(self.razteg - 1) > .004:
            k = k.resize((k.size[0], max(2, int(round(k.size[1] * self.razteg)))), Image.BILINEAR)
        x, y = int(round(cx * self.sx - k.size[0] / 2)), int(round(cy * self.sy - k.size[1] / 2))
        x0, y0, x1, y1 = max(0, x), max(0, y), min(self.w, x + k.size[0]), min(self.h, y + k.size[1])
        kos = osnova.crop((x0, y0, x1, y1))
        kos.paste(k, (x - x0, y - y0), k)
        kos.paste(pokrov, (int(round(cx * self.sx - pokrov.size[0] / 2)) - x0, int(round(cy * self.sy - pokrov.size[1] / 2)) - y0), pokrov)
        return x0, y0, kos

    def zaplate(self, st, zdaj_ms=None):
        """Samo deli slike, ki so se spremenili: [(x, y, slika)]. Ko kazalci mirujejo, je seznam prazen."""
        zdaj_ms = time.time() * 1000 if zdaj_ms is None else zdaj_ms
        osnova, nova = self._osnova(st, zdaj_ms)
        if nova:
            self._kot = {}
            return [(0, 0, self.narisi(st, zdaj_ms))]
        out = []
        for ime, kaz, pok, cx, cy, kot in self._koti(st):
            if abs(self._kot.get(ime, 1e9) - kot) < .04:
                continue
            self._kot[ime] = kot
            out.append(self._merilnik(osnova, kaz, pok, cx, cy, kot))
        return out

    def narisi(self, st, zdaj_ms=None):
        """Cela slika podobe. st: speed, rpm, fuel, temp, odo, trip, lamps{…}, info, opomba."""
        zdaj_ms = time.time() * 1000 if zdaj_ms is None else zdaj_ms
        osnova, _ = self._osnova(st, zdaj_ms)
        im = osnova.copy()
        self._kot = getattr(self, "_kot", {})
        for ime, kaz, pok, cx, cy, kot in self._koti(st):
            x, y, kos = self._merilnik(osnova, kaz, pok, cx, cy, kot)
            im.paste(kos, (x, y))
            self._kot[ime] = kot
        return im

    def vse_znova(self):
        """Naslednji klic kosi() vrne celo sliko (obnovitev zaslona, če je kdo drug pisal nanj)."""
        self._stran_k = "znova"

    def kosi(self, st, zdaj_ms=None):
        """Kar je treba narisati: zaplate števca ali cela stran (SERVIS, HLAJENJE, KAMP, NASTAVITVE)."""
        p = st.get("stran")
        prej = getattr(self, "_stran_k", None)
        if p:
            k = (repr({a: b for a, b in p.items() if a != "_slika"}), st.get("alarm") or "", st.get("opomba") or "")
            if "nav" in p and self.nav_z_merilniki:              # merilniki ostanejo vidni: slika se obnovi tudi, ko se premakne kazalec
                zdaj_ms = time.time() * 1000 if zdaj_ms is None else zdaj_ms
                k += (self._nav_kljuc(st, zdaj_ms),)
            if k == prej:
                return []
            self._stran_k = k
            return [(0, 0, self.stran_slika(p, st.get("alarm") or "", st.get("opomba") or "", st))]
        if prej is not None:
            self._stran_k, self._kot = None, {}
            return [(0, 0, self.narisi(st, zdaj_ms))]
        return self.zaplate(st, zdaj_ms)

    nav_z_merilniki = True          # retro podoba: v navigaciji se merilnika pomanjšata v spodnja kota, zemljevid je med njima (kot v brskalniku)
    NAV_K = .52                      # merilo pomanjšanih merilnikov (index.html: #stage.nav #fS … scale(.52))
    NAV_OS = ((489, 268, 346, 363), (1029, 268, 1153, 363))     # (os prej x, y, os v navigaciji x, y)

    def _mehka_maska(self, w, h, f, zamik=0.0, strani=(1, 1, 1, 1)):
        """Maska z mehkim robom (kot zemljevid v avtih Audi/BMW): 0 na robu polja, 255 po zamik + f slikovnih točk navznoter.
        strani (levo, zgoraj, desno, spodaj): 0 = ta rob ostane poln (polje sega do roba zaslona)."""
        kl = (w, h, int(f), int(zamik), tuple(strani))
        pom = self.__dict__.setdefault("_mehke", {})
        if kl not in pom:
            p = int(f * 2) + 2
            dl, dt, dr, db = [0 if s_ else p for s_ in strani]
            W, H = w + dl + dr, h + dt + db
            m = Image.new("L", (W, H), 0)
            r = zamik + f / 2.0
            x1, y1 = (r if strani[0] else 0), (r if strani[1] else 0)
            x2, y2 = W - 1 - (r if strani[2] else 0), H - 1 - (r if strani[3] else 0)
            if x2 - x1 > 1 and y2 - y1 > 1:
                ImageDraw.Draw(m).rectangle((x1, y1, x2, y2), fill=255)
            pom[kl] = m.filter(ImageFilter.GaussianBlur(max(1.0, f / 4.0))).crop((dl, dt, dl + w, dt + h))
        return pom[kl]

    def _nav_strani(self, z):
        """Robovi polja, ki se iztečejo mehko: tisti, ki ne ležijo na robu zaslona."""
        g = max(3, int(10 * self.h / 400.0))
        return (int(z[0] > g), int(z[1] > g), int(z[2] < self.w - g), int(z[3] < self.h - g))

    def _nav_mehko(self, im, z, f=None):
        """Pripravi polje zemljevida: ozadje teme se proti sredini polja mehko zatemni, vrne masko, s katero se zemljevid
        pretopi v to temo. Tako zemljevid nima ostrega roba in se zlije z vsako temo."""
        w, h = z[2] - z[0], z[3] - z[1]
        f = f or max(10, int(min(w, h) * .13))
        sv, st_ = self.svetlost, self._nav_strani(z)
        im.paste(Image.new("RGB", (w, h), (int(5 * sv), int(6 * sv), int(8 * sv))), z[:2], self._mehka_maska(w, h, f * .6, 0, st_))
        return self._mehka_maska(w, h, f * .9, f * .3, st_), f

    def _nav_temno(self, im, b, f=None):
        """Temno polje z mehkim robom (podlaga za prestavljene napise, ki bi sicer ležali čez ozadje teme)."""
        w, h = b[2] - b[0], b[3] - b[1]
        f = f or max(6, int(min(w, h) * .25))
        sv = self.svetlost
        im.paste(Image.new("RGB", (w, h), (int(5 * sv), int(6 * sv), int(8 * sv))), b[:2], self._mehka_maska(w, h, f, 0, self._nav_strani(b)))

    def _nav_priprava(self):
        S, sx, sy, k, sv = self._S, self.sx, self.sy, self.NAV_K, self.svetlost
        def temni(im):
            if sv == 1.0:
                return im
            a = im.getchannel("A")
            im = ImageEnhance.Brightness(im.convert("RGB")).enhance(sv).convert("RGBA")
            im.putalpha(a)
            return im
        vel = (max(2, int(round(476 * k * sx))), max(2, int(round(476 * k * sy))))
        self.nv_lice = [temni(S[i].resize(vel, Image.LANCZOS)) for i in ("hitrost", "obrati")]
        self.nv_kaz = temni(self._kazalec(S["kazalec"], -18, -34, 1.17 * k, 4 * k))
        self.nv_pok = temni(S["pokrov"].resize((max(2, int(72 * k * sx)), max(2, int(72 * k * sy))), Image.LANCZOS))
        ok = self.R(206, 30, 1087, 448)
        self.nv_okv_xy = ok[:2]
        self.nv_okvir = temni(S["okvir_nav"].resize((ok[2] - ok[0], ok[3] - ok[1]), Image.LANCZOS))
        self.nv_zem = self.R(211, 35, 1077, 438)                 # notranjost okvirja
        zw, zh = self.nv_zem[2] - self.nv_zem[0], self.nv_zem[3] - self.nv_zem[1]
        self.nv_maska = Image.new("L", (zw, zh), 0)
        ImageDraw.Draw(self.nv_maska).rounded_rectangle((0, 0, zw - 1, zh - 1), radius=max(2, int(13 * sx)), fill=255)
        self.nv_f = (pisava(max(9, 31 * sy * k)), pisava(max(8, 23 * sy * k), True))

    @staticmethod
    def _puscica(d, cx, cy, r, ps, barva):
        """Znak naslednjega zavoja (naprej, levo, desno, cilj) v krogu polmera r."""
        g = max(4, int(r / 3.2))
        if ps == "cilj":
            d.ellipse((cx - r * .6, cy - r * .6, cx + r * .6, cy + r * .6), outline=barva, width=g)
            d.ellipse((cx - g, cy - g, cx + g, cy + g), fill=barva)
        elif ps == "naprej":
            d.line((cx, cy + r, cx, cy - r * .4), fill=barva, width=g)
            d.polygon(((cx, cy - r), (cx - g * 1.8, cy - r * .3), (cx + g * 1.8, cy - r * .3)), fill=barva)
        else:
            z = -1 if ps == "levo" else 1
            d.line((cx - z * r * .55, cy + r, cx - z * r * .55, cy - r * .25, cx + z * r * .4, cy - r * .25), fill=barva, width=g, joint="curve")
            d.polygon(((cx + z * r, cy - r * .25), (cx + z * r * .35, cy - r * .25 - g * 1.8), (cx + z * r * .35, cy - r * .25 + g * 1.8)), fill=barva)

    def _nav_kljuc(self, st, zdaj_ms):
        """Kdaj je treba sliko navigacije narisati znova (poleg sprememb na zemljevidu): premik kazalca, lučka, kilometri, napis."""
        self._osnova(st, zdaj_ms)
        return (tuple(round(x[5] * 2) for x in self._koti(st)), self._osn_kl)

    def _nav_pisave(self):
        if not hasattr(self, "nv_fu"):
            sy = self.sy
            self.nv_fu = (pisava(max(16, 44 * sy)), pisava(max(11, 25 * sy)), pisava(max(12, 28 * sy)), pisava(max(10, 21 * sy)))
        return self.nv_fu

    def _nav_zemljevid(self, im, p, polje_zem, maska, vozilo=(.5, .70)):
        """Nariše zemljevid (ali samo pot, če zemljevida ni) v dano polje in vozilo nanj. Vrne stanje zemljevida."""
        sv = self.svetlost
        B = lambda r, g, b: (int(r * sv), int(g * sv), int(b * sv))
        n = p["nav"]
        x1, y1, x2, y2 = polje_zem
        zw, zh = x2 - x1, y2 - y1
        vx, vy = int(zw * vozilo[0]), int(zh * vozilo[1])
        zem = "brez"
        crta = n.get("crta") if n.get("pot") and len(n.get("crta") or []) >= 2 else None
        if ZEM() is not None and (crta or n.get("lega")):
            ZEM().vnaprej(n.get("plo"))
            kl = (n.get("lega"), n.get("hdg"), repr(crta[:3] if crta else None), len(crta or ()), p.get("zem"), (p["hitrost"] or 0) // 35, sv, zw, zh)
            if kl != getattr(self, "_nv_zem_kl", None) or getattr(self, "_nv_zem_st", "") != "ok":
                self._nv_sloj, self._nv_zem_st = ZEM().narisi(zw, zh, n.get("lega"), n.get("hdg") or 0.0, crta, p["hitrost"] or 0, (vx, vy), sv)
                self._nv_zem_kl = kl
            sloj, zem = self._nv_sloj, self._nv_zem_st
        else:
            sloj = Image.new("RGB", (zw, zh), B(14, 18, 24))
            if crta:
                m = vy / n["pogled"]
                pk = [(vx + x * m, vy - y * m) for x, y in crta]
                ds = ImageDraw.Draw(sloj)
                ds.line(pk, fill=B(120, 70, 20), width=max(9, int(zh * .04)), joint="curve")
                ds.line(pk, fill=B(255, 138, 30), width=max(5, int(zh * .02)), joint="curve")
        im.paste(sloj, (x1, y1), maska)
        a = max(9, int(zh * .04))
        cx, cy = x1 + vx, y1 + vy
        ImageDraw.Draw(im).polygon(((cx, cy - a * 1.5), (cx - a, cy + a), (cx, cy + a * .5), (cx + a, cy + a)), fill=B(255, 255, 255), outline=B(20, 20, 20))
        return zem

    def _nav_napisi(self, im, p, polje_zem, zem, kratko=False):
        """Napisi navigacije čez zemljevid: naslednji zavoj zgoraj, omejitev levo zgoraj, prihod spodaj, radar, stanje."""
        sv, sy = self.svetlost, self.sy
        B = lambda r, g, b: (int(r * sv), int(g * sv), int(b * sv))
        d = ImageDraw.Draw(im)
        n, bes = p["nav"], p["bes"]
        x1, y1, x2, y2 = polje_zem
        zw = x2 - x1
        f_do, f_ul, f_eta, f_m = self._nav_pisave()
        oran, bela, siva = B(255, 138, 30), B(255, 255, 255), B(170, 182, 190)
        vis = lambda f: f.getbbox("Ág")[3]
        rob = max(5, int(9 * sy))
        mx = (x1 + x2) // 2
        okv, tem = B(255, 138, 30), B(10, 10, 10)
        yt = y1 + rob
        if n.get("pot"):
            r = int(vis(f_do) * .62)
            ul = "" if kratko else n.get("ulica") or ""           # ozko polje: samo razdalja do zavoja, brez imena ulice
            maxs = int(zw * .46)
            while ul and d.textlength(ul, font=f_ul) > maxs:
                ul = ul[:-2].rstrip() + "…" if len(ul) > 3 else ""
            sir = 2 * r + rob + max(d.textlength(n["do"], font=f_do), d.textlength(ul, font=f_ul)) + 3 * rob
            vv = vis(f_do) + (vis(f_ul) + 2 if ul else 0) + 2 * rob
            bx = mx - sir / 2
            d.rounded_rectangle((bx, yt, bx + sir, yt + vv), radius=rob, fill=tem, outline=okv, width=2)
            self._puscica(d, bx + rob + r, yt + vv / 2, r, n.get("puscica"), oran)
            d.text((bx + 2 * rob + 2 * r, yt + rob - 2), n["do"], font=f_do, fill=bela)
            if ul:
                d.text((bx + 2 * rob + 2 * r, yt + rob + vis(f_do)), ul, font=f_ul, fill=siva)
            yn = yt + vv + rob
            b_ = "%s %s  ·  %s" % (bes["prihod"], n["prihod"], n["ostanek"])
            sir = d.textlength(b_, font=f_eta) + 3 * rob
            yb = y2 - rob - vis(f_eta) - rob
            d.rounded_rectangle((mx - sir / 2, yb, mx + sir / 2, y2 - rob), radius=rob, fill=tem, outline=okv, width=2)
            d.text((mx - sir / 2 + 1.5 * rob, yb + rob / 2 - 2), b_, font=f_eta, fill=bela)
        else:
            b_ = bes["nipoti"]
            sir = d.textlength(b_, font=f_eta) + 3 * rob
            d.rounded_rectangle((mx - sir / 2, yt, mx + sir / 2, yt + vis(f_eta) + rob), radius=rob, fill=tem, outline=okv, width=2)
            d.text((mx - sir / 2 + 1.5 * rob, yt + rob / 2 - 2), b_, font=f_eta, fill=oran)
            yn = yt + vis(f_eta) + 2 * rob
        if n.get("omejitev"):
            r = max(16, int(34 * sy))
            lx, ly = x1 + rob + r, y1 + rob + r
            hit = p["hitrost"]
            d.ellipse((lx - r, ly - r, lx + r, ly + r), fill=B(255, 255, 255), outline=B(216, 30, 30), width=max(4, r // 4))
            o = str(n["omejitev"])
            d.text((lx - d.textlength(o, font=f_eta) / 2, ly - vis(f_eta) / 2 - 1), o, font=f_eta, fill=B(10, 10, 10))
            if hit is not None and hit > n["omejitev"] + 3:
                d.ellipse((lx - r - 4, ly - r - 4, lx + r + 4, ly + r + 4), outline=B(255, 60, 40), width=3)
        if n.get("radar"):
            raz_, lim = n["radar"]
            b_ = "%s%s %s%s" % (bes["radar"], " %d" % lim if lim else "", bes["cez"], kratka(raz_, 50))
            sir = d.textlength(b_, font=f_ul) + 3 * rob
            d.rounded_rectangle((mx - sir / 2, yn, mx + sir / 2, yn + vis(f_ul) + rob), radius=rob, fill=B(168, 28, 20))
            d.text((mx - sir / 2 + 1.5 * rob, yn + rob / 2 - 2), b_, font=f_ul, fill=bela)
            yn += vis(f_ul) + 2 * rob
        opis = bes["izven"] if n.get("izven") else bes["ocena"] if n.get("pot") and n.get("ocena") else ""
        if opis:
            d.text((mx - d.textlength(opis, font=f_ul) / 2, yn), opis, font=f_ul, fill=B(255, 90, 74) if n.get("izven") else B(255, 214, 120),
                   stroke_width=2, stroke_fill=B(8, 11, 15))
        if zem != "ok" and ZEM() is not None and (n.get("pot") or n.get("lega")):
            b_ = bes["nalagam"] if zem == "nalagam" else bes["brez"]
            d.text((x2 - 2 * rob - d.textlength(b_, font=f_m), y1 + rob), b_, font=f_m, fill=B(130, 140, 146), stroke_width=2, stroke_fill=B(8, 11, 15))

    def nav_merilniki(self, p, st, alarm="", opomba=""):
        """NAVIGACIJA v retro podobi kot v brskalniku: zemljevid v okvirju na sredini, merilnika hitrosti in obratov pomanjšana
        v spodnjih kotih (s kilometri), desni del (temperatura, gorivo, lučke) ostane tak, kot je."""
        if not hasattr(self, "nv_lice"):
            self._nav_priprava()
        sx, sy, k, sv = self.sx, self.sy, self.NAV_K, self.svetlost
        B = lambda r, g, b: (int(r * sv), int(g * sv), int(b * sv))
        osnova, _ = self._osnova(st, time.time() * 1000)
        im = osnova.copy()
        d = ImageDraw.Draw(im)
        maska, _f = self._nav_mehko(im, self.nv_zem)          # mehak rob namesto okvirja: zemljevid se zlije z ozadjem
        zem = self._nav_zemljevid(im, p, self.nv_zem, maska)
        f_odo, f_trip = self.nv_f[0], self.nv_f[1]
        koti = self._koti(st)
        odo = ("%06d" % celi(st.get("odo", 0)))[-6:]
        for i, (ox, oy, nx, ny) in enumerate(self.NAV_OS):
            T = lambda x, y: (nx + (x - ox) * k, ny + (y - oy) * k)
            lice = self.nv_lice[i]
            im.paste(lice, (int(round(nx * sx - lice.size[0] / 2)), int(round(ny * sy - lice.size[1] / 2))), lice)
            if i == 0:
                for (x, w, c0), c in zip(ODO_X, odo):
                    ax, ay = T(x, 361)
                    bx, by = T(x + w, 391)
                    d.rounded_rectangle((ax * sx, ay * sy, bx * sx, by * sy), radius=max(1, int(2 * sx)), fill=B(0x15, 0x15, 0x17))
                    tx, ty = T(c0, 387)
                    self._pisi(im, c, tx, ty, f_odo, "#f4f4f4")
                ax, ay = T(408, 403)
                self._zamegljen(im, (ax, ay, 166 * k, 28 * k), "#0e171e", 1.0)
                tx, ty = T(491, 425)
                self._pisi(im, (st.get("dnevni") or "dnevni") + " " + fmt(enot(st.get("trip", 0))) + " " + ed(), tx, ty, f_trip, "#dcecf2")
            kz = self.nv_kaz.rotate(-koti[i][5], resample=Image.BILINEAR)
            if abs(self.razteg - 1) > .004:
                kz = kz.resize((kz.size[0], max(2, int(round(kz.size[1] * self.razteg)))), Image.BILINEAR)
            im.paste(kz, (int(round(nx * sx - kz.size[0] / 2)), int(round(ny * sy - kz.size[1] / 2))), kz)
            im.paste(self.nv_pok, (int(round(nx * sx - self.nv_pok.size[0] / 2)), int(round(ny * sy - self.nv_pok.size[1] / 2))), self.nv_pok)
        for ime, kaz, pok, gx, gy, kot in koti[2:]:              # mala kazalca temperature in goriva (desni del ostane kot pri vožnji)
            x, y, kos = self._merilnik(im, kaz, pok, gx, gy, kot)
            im.paste(kos, (x, y))
        self._nav_napisi(im, p, self.nv_zem, zem)
        self._trakovi(im, st.get("opomba") or opomba, st.get("alarm") or alarm, st.get("vrh") or "")
        return im

    def nav_slika(self, p, alarm="", opomba=""):
        """Stran NAVIGACIJA: levo naslednji zavoj, v sredini pot kot črta (smer vožnje gor), desno hitrost, omejitev, prihod."""
        sv = self.svetlost
        B = lambda r, g, b: (int(r * sv), int(g * sv), int(b * sv))
        w, h = self.w, self.h
        im = Image.new("RGB", (w, h), B(8, 11, 15))
        d = ImageDraw.Draw(im)
        if not hasattr(self, "_fn"):
            e = max(11.0, h / 20.0)
            self._fn = (pisava(e * 4.6), pisava(e * 2.3), pisava(e * 1.35), pisava(e), pisava(e * .8))
        f_h, f_v, f_s, f_n, f_m = self._fn
        vis = lambda f: f.getbbox("Ág")[3]
        rob = max(8, int(w * .012))
        y0 = rob
        if alarm:
            t = self._napis(alarm, f_n, "#ffffff")
            av = t.size[1] + rob
            d.rectangle((0, 0, w, av), fill=B(168, 28, 20))
            im.paste(t, (max(4, (w - t.size[0]) // 2), (av - t.size[1]) // 2), t)
            y0 = av + rob // 2
        n, bes = p["nav"], p["bes"]
        lw, dw = int(w * .27), int(w * .25)
        okv = B(70, 92, 104)
        polja = ((rob, y0, lw, h - rob), (lw + rob, y0, w - dw - rob, h - rob), (w - dw, y0, w - rob, h - rob))
        for x1, y1, x2, y2 in polja:
            d.rounded_rectangle((x1, y1, x2, y2), radius=rob, fill=B(16, 21, 26), outline=okv)
        oran, bela, siva = B(255, 160, 50), B(255, 255, 255), B(165, 176, 184)
        # --- levo: naslednji zavoj ---
        x1, y1, x2, y2 = polja[0]
        cx = (x1 + x2) // 2
        if n.get("pot"):
            r = min((x2 - x1) // 3, (y2 - y1) // 5)
            cy = y1 + rob + r
            g = max(6, r // 4)
            ps = n.get("puscica")
            if ps == "cilj":
                d.ellipse((cx - r * .55, cy - r * .55, cx + r * .55, cy + r * .55), outline=oran, width=g)
                d.ellipse((cx - g, cy - g, cx + g, cy + g), fill=oran)
            else:
                z = -1 if ps == "levo" else 1
                if ps == "naprej":
                    d.line((cx, cy + r, cx, cy - r * .5), fill=oran, width=g)
                    d.polygon(((cx, cy - r), (cx - g * 1.7, cy - r * .4), (cx + g * 1.7, cy - r * .4)), fill=oran)
                else:
                    d.line((cx - z * r * .5, cy + r, cx - z * r * .5, cy - r * .3, cx + z * r * .45, cy - r * .3), fill=oran, width=g, joint="curve")
                    d.polygon(((cx + z * r, cy - r * .3), (cx + z * r * .4, cy - r * .3 - g * 1.7), (cx + z * r * .4, cy - r * .3 + g * 1.7)), fill=oran)
            y = cy + r + rob
            d.text((cx - d.textlength(n["do"], font=f_v) / 2, y), n["do"], font=f_v, fill=bela)
            y += vis(f_v) + rob // 2
            for vr in self._prelomi(d, n.get("ulica") or "", f_n, x2 - x1 - 2 * rob)[:3]:
                d.text((cx - d.textlength(vr, font=f_n) / 2, y), vr, font=f_n, fill=siva)
                y += vis(f_n) + 2
        else:
            d.text((cx - d.textlength(bes["nipoti"], font=f_s) / 2, y1 + (y2 - y1) // 3), bes["nipoti"], font=f_s, fill=oran)
            y = y1 + (y2 - y1) // 3 + vis(f_s) + rob
            for vr in self._prelomi(d, bes["poslji"], f_m, x2 - x1 - 2 * rob):
                d.text((cx - d.textlength(vr, font=f_m) / 2, y), vr, font=f_m, fill=siva)
                y += vis(f_m) + 2
        # --- sredina: zemljevid s potjo (pogled poševno naprej) ---
        x1, y1, x2, y2 = polja[1]
        cx, cy = (x1 + x2) // 2, y1 + int((y2 - y1) * .78)
        zem = "brez"
        crta = n.get("crta") if n.get("pot") and len(n.get("crta") or []) >= 2 else None
        if ZEM() is not None and (crta or n.get("lega")):
            ZEM().vnaprej(n.get("plo"))
            sloj, zem = ZEM().narisi(x2 - x1 - 4, y2 - y1 - 4, n.get("lega"), n.get("hdg") or 0.0, crta, p["hitrost"] or 0,
                                     (cx - x1 - 2, cy - y1 - 2), sv)
            if getattr(self, "_zem_maska", None) is None or self._zem_maska.size != sloj.size:
                self._zem_maska = Image.new("L", sloj.size, 0)
                ImageDraw.Draw(self._zem_maska).rounded_rectangle((0, 0, sloj.size[0] - 1, sloj.size[1] - 1), radius=max(2, rob - 2), fill=255)
            im.paste(sloj, (x1 + 2, y1 + 2), self._zem_maska)
            d.rounded_rectangle((x1, y1, x2, y2), radius=rob, outline=okv)
        elif crta:
            m = (cy - y1 - rob) / n["pogled"]                     # slikovnih pik na meter
            pik = [(cx + x * m, cy - y * m) for x, y in crta]
            sloj = Image.new("RGB", (x2 - x1 - 4, y2 - y1 - 4), B(16, 21, 26))
            ds = ImageDraw.Draw(sloj)
            pk = [(x - x1 - 2, y - y1 - 2) for x, y in pik]
            ds.line(pk, fill=B(120, 70, 20), width=max(9, int(h * .035)), joint="curve")
            ds.line(pk, fill=oran, width=max(5, int(h * .018)), joint="curve")
            im.paste(sloj, (x1 + 2, y1 + 2))
            d.rounded_rectangle((x1, y1, x2, y2), radius=rob, outline=okv)
        a = max(9, int(h * .035))
        d.polygon(((cx, cy - a * 1.5), (cx - a, cy + a), (cx, cy + a * .5), (cx + a, cy + a)), fill=bela, outline=B(20, 20, 20))
        d.text((x1 + rob, y1 + rob // 2), p["naslov"] + ("  ·  " + n["ime"][:40] if n.get("ime") else ""), font=f_m, fill=siva, stroke_width=2, stroke_fill=B(8, 11, 15))
        opis = bes["izven"] if n.get("izven") else bes["ocena"] if n.get("pot") and n.get("ocena") else ""
        if opis:
            d.text((cx - d.textlength(opis, font=f_n) / 2, y1 + rob + vis(f_m)), opis, font=f_n, fill=B(255, 90, 74) if n.get("izven") else B(255, 214, 120),
                   stroke_width=2, stroke_fill=B(8, 11, 15))
        if opomba:
            sir = d.textlength(opomba, font=f_n)
            d.rounded_rectangle((cx - sir / 2 - rob, y2 - vis(f_n) - 2 * rob, cx + sir / 2 + rob, y2 - rob // 2), radius=rob // 2, fill=B(30, 30, 20))
            d.text((cx - sir / 2, y2 - vis(f_n) - rob - rob // 2), opomba, font=f_n, fill=B(255, 214, 120))
        elif zem != "ok" and (n.get("pot") or n.get("lega")):
            b_ = bes["nalagam"] if zem == "nalagam" else bes["brez"]
            d.text((x2 - rob - d.textlength(b_, font=f_m), y1 + rob // 2), b_, font=f_m, fill=B(110, 120, 126))
        # --- desno: hitrost, omejitev, prihod ---
        x1, y1, x2, y2 = polja[2]
        cx = (x1 + x2) // 2
        hit = "—" if p["hitrost"] is None else str(p["hitrost"])
        prek = n.get("omejitev") and p["hitrost"] is not None and p["hitrost"] > n["omejitev"] + 3
        d.text((cx - d.textlength(hit, font=f_h) / 2, y1), hit, font=f_h, fill=B(255, 90, 74) if prek else bela)
        y = y1 + vis(f_h) + 2
        d.text((cx - d.textlength(eh(), font=f_m) / 2, y), eh(), font=f_m, fill=siva)
        y += vis(f_m) + rob
        if n.get("omejitev"):
            r = max(18, int(h * .075))
            d.ellipse((x1 + rob, y, x1 + rob + 2 * r, y + 2 * r), fill=B(255, 255, 255), outline=B(215, 30, 30), width=max(4, r // 4))
            o = str(n["omejitev"])
            d.text((x1 + rob + r - d.textlength(o, font=f_s) / 2, y + r - vis(f_s) / 2 - 2), o, font=f_s, fill=B(10, 10, 10))
            xt = x1 + 2 * rob + 2 * r
        else:
            r, xt = max(18, int(h * .075)), x1 + rob
        if n.get("pot"):
            d.text((xt, y), bes["prihod"] + " " + n["prihod"], font=f_s, fill=bela)
            d.text((xt, y + vis(f_s) + 2), n["ostanek"], font=f_n, fill=siva)
        y += 2 * r + rob
        if n.get("radar"):
            raz_, lim = n["radar"]
            b = "%s%s %s%s" % (bes["radar"], " %d" % lim if lim else "", bes["cez"], kratka(raz_, 50))
            d.rounded_rectangle((x1 + rob, y, x2 - rob, y + vis(f_n) + rob), radius=rob // 2, fill=B(168, 28, 20))
            d.text((cx - d.textlength(b, font=f_n) / 2, y + rob // 2 - 2), b, font=f_n, fill=bela)
            y += vis(f_n) + 2 * rob
        d.text((x1 + rob, y2 - vis(f_n) - rob), p["gorivo"] + "  ·  " + p["temp"], font=f_n, fill=siva)
        yy = y2 - 2 * vis(f_n) - rob - 4
        for ime in p["lucke"][:3][::-1]:
            if yy < y:
                break
            d.text((x1 + rob, yy), "● " + ime, font=f_n, fill=B(255, 90, 74))
            yy -= vis(f_n) + 2
        return im

    def _kartice(self, alarm, razmerja=(400, 400, 318)):
        """Ozadje strani s karticami kot v brskalniku. Vrne (slika, risalo, enota, [funkcija kartica(i, naslov) -> notranje polje], pisava)."""
        sv = self.svetlost
        B = lambda r, g, b: (int(r * sv), int(g * sv), int(b * sv))
        w, h = self.w, self.h
        okv = B(255, 138, 30)
        im = Image.new("RGB", (w, h), B(5, 7, 10))
        d = ImageDraw.Draw(im)
        y0 = max(4, int(h * .025))
        if alarm:
            t = self._napis(alarm, pisava(max(12, h / 20)), "#ffffff")
            av = t.size[1] + y0
            d.rectangle((0, 0, w, av), fill=B(168, 28, 20))
            im.paste(t, (max(4, (w - t.size[0]) // 2), (av - t.size[1]) // 2), t)
            y0 = av + y0 // 2
        dno = h - max(4, int(h * .025))
        u = (dno - y0) / 372.0
        rob = max(4, int(8 * u))
        vsota = float(sum(razmerja))
        x, polja = rob, []
        for i, r_ in enumerate(razmerja):
            ww = int((w - 2 * rob - (len(razmerja) - 1) * rob) * r_ / vsota)
            polja.append((x, y0, x + ww if i < len(razmerja) - 1 else w - rob, dno))
            x += ww + rob
        if not hasattr(self, "_fkamp"):
            self._fkamp = {}
        def F(vel, krepka=False):
            kl = (round(vel * u), krepka)
            if kl not in self._fkamp:
                self._fkamp[kl] = pisava_s(max(8, vel * u), True) if krepka else pisava(max(8, vel * u))
            return self._fkamp[kl]
        def kartica(i, naslov):
            x1, y1, x2, y2 = polja[i]
            gr = Image.new("RGB", (1, y2 - y1))
            for j in range(y2 - y1):
                t_ = j / max(1, y2 - y1 - 1)
                gr.putpixel((0, j), B(int(16 - 11 * t_), int(21 - 14 * t_), int(27 - 17 * t_)))
            gr = gr.resize((x2 - x1, y2 - y1))
            m = Image.new("L", gr.size, 0)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, gr.size[0] - 1, gr.size[1] - 1), radius=int(8 * u), fill=255)
            im.paste(gr, (x1, y1), m)
            d.rounded_rectangle((x1, y1, x2, y2), radius=int(8 * u), outline=okv, width=max(1, int(1.5 * u)))
            f = F(19, True)
            d.text((x1 + int(18 * u), y1 + int(12 * u)), naslov.upper(), font=f, fill=okv)
            yy = y1 + int(12 * u) + f.getbbox("Ág")[3] + int(5 * u)
            d.line((x1 + int(18 * u), yy, x2 - int(18 * u), yy), fill=okv, width=max(1, int(1.5 * u)))
            return x1 + int(18 * u), yy + int(8 * u), x2 - int(18 * u), y2 - int(12 * u)
        return im, d, u, kartica, F

    def kam_slika(self, p, alarm="", opomba=""):
        """Stran KAMERA kot v brskalniku: ptičja perspektiva (risba z razdaljo zadaj), izbrana kamera (slika z zajemnika, pri vzvratni z vodili),
        manevriranje (hitrost, prestava, razdalja do ovire, stanje videa)."""
        sv = self.svetlost
        B = lambda r, g, b: (int(r * sv), int(g * sv), int(b * sv))
        im, d, u, kartica, F = self._kartice(alarm)
        c, bes = p["cam"], p["cam"]["bes"]
        label, okv, siva = B(234, 247, 255), B(255, 138, 30), B(150, 160, 166)
        vis = lambda f: f.getbbox("Ág")[3]
        # ---------- 1. ptičja perspektiva ----------
        x1, y1, x2, y2 = kartica(0, bes["ptica"])
        fm_ = F(13)
        g = min((x2 - x1) / 370.0, (y2 - y1 - vis(fm_) - 6 * u) / 300.0)
        ss = 2
        G = g * ss
        sl = Image.new("RGB", (int(370 * G), int(300 * G)), B(0x34, 0x3b, 0x3d))
        ds = ImageDraw.Draw(sl)
        crt = B(0x7c, 0x82, 0x80)
        for xa, ya, xb, yb in ((0, 40, 370, 40), (0, 260, 370, 260), (65, 0, 65, 300), (305, 0, 305, 300)):     # črtkane črte parkirnega polja
            dol = math.hypot(xb - xa, yb - ya)
            q = 0.0
            while q < dol:
                e = min(dol, q + 12)
                ds.line(((xa + (xb - xa) * q / dol) * G, (ya + (yb - ya) * q / dol) * G, (xa + (xb - xa) * e / dol) * G, (ya + (yb - ya) * e / dol) * G), fill=crt, width=max(1, int(2 * G)))
                q += 21
        lok = lambda xa, ya, xk, yk, xb, yb, barva, deb: ds.line([((1 - t_) ** 2 * xa + 2 * (1 - t_) * t_ * xk + t_ * t_ * xb) * G for t_ in [i / 16 for i in range(17)] for _ in (0,)][0:0] or
                                                                 [(((1 - i / 16) ** 2 * xa + 2 * (1 - i / 16) * (i / 16) * xk + (i / 16) ** 2 * xb) * G,
                                                                   ((1 - i / 16) ** 2 * ya + 2 * (1 - i / 16) * (i / 16) * yk + (i / 16) ** 2 * yb) * G) for i in range(17)],
                                                                 fill=barva, width=max(2, int(deb * G)), joint="curve")
        lok(138, 48, 185, 10, 232, 48, B(0xff, 0xad, 0x45), 4)
        lok(138, 250, 185, 287, 232, 250, B(0xff, 0xad, 0x45), 4)
        kam = kamp_slika_vir("_kamper").convert("RGBA").resize((int(140 * G), int(240 * G)), Image.LANCZOS)
        if sv != 1.0:
            al = kam.getchannel("A")
            kam = ImageEnhance.Brightness(kam.convert("RGB")).enhance(sv).convert("RGBA")
            kam.putalpha(al)
        sl.paste(kam, (int(115 * G), int(32 * G)), kam)
        raz = c.get("raz_cm")
        bz = B(0x9a, 0xa0, 0xa0) if raz is None else B(0xef, 0x50, 0x48) if raz < 50 else B(0xff, 0xd4, 0x3b) if raz < 100 else B(0x3d, 0xdc, 0x5a)
        lok(125, 258, 185, 295, 245, 258, bz, 5)
        fr = pisava(15 * G)
        ds.text((185 * G - ds.textlength(c["razdalja"], font=fr) / 2, 292 * G - fr.getbbox("0")[3]), c["razdalja"], font=fr, fill=B(255, 255, 255),
                stroke_width=max(1, int(G)), stroke_fill=B(0x34, 0x3b, 0x3d))
        sl = sl.resize((int(370 * g), int(300 * g)), Image.LANCZOS)
        m = Image.new("L", sl.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, sl.size[0] - 1, sl.size[1] - 1), radius=int(6 * u), fill=255)
        im.paste(sl, (int((x1 + x2) / 2 - sl.size[0] / 2), y1), m)
        d.text((x1, y1 + sl.size[1] + int(4 * u)), bes["risba"], font=fm_, fill=siva)
        # ---------- 2. izbrana kamera ----------
        x1, y1, x2, y2 = kartica(1, bes["izbrana"])
        fn_ = F(17)
        vy2 = y2 - vis(fn_) - int(8 * u)
        vx1, vy1, vx2 = x1, y1, x2
        d.rounded_rectangle((vx1, vy1, vx2, vy2), radius=int(6 * u), fill=B(0, 0, 0), outline=B(70, 92, 104))
        slk = p.get("_slika")
        bx1, by1, bx2, by2 = vx1, vy1, vx2, vy2
        if slk is not None:
            try:
                import cv2
                sh, sw = slk.shape[:2]
                k = min((vx2 - vx1 - 2) / sw, (vy2 - vy1 - 2) / sh)
                nw, nh = max(2, int(sw * k)), max(2, int(sh * k))
                mm = cv2.cvtColor(cv2.resize(slk, (nw, nh), interpolation=cv2.INTER_LINEAR), cv2.COLOR_BGR2RGB)
                if sv < .99:
                    mm = cv2.convertScaleAbs(mm, alpha=sv, beta=0)
                bx1, by1 = vx1 + (vx2 - vx1 - nw) // 2, vy1 + (vy2 - vy1 - nh) // 2
                bx2, by2 = bx1 + nw, by1 + nh
                im.paste(Image.frombuffer("RGB", (nw, nh), mm.tobytes(), "raw", "RGB", 0, 1), (bx1, by1))
            except Exception:
                slk = None
        if slk is not None and c["zadaj"] and not c["napaka"]:        # vodila kot v brskalniku (viewBox 370 × 250)
            sw_, sh_ = bx2 - bx1, by2 - by1
            P = lambda fx, fy: (bx1 + sw_ * fx / 370.0, by1 + sh_ * fy / 250.0)
            deb = max(3, int(4 * u))
            d.line((P(145, 100), P(55, 235)), fill=(0x57, 0xd9, 0x82), width=deb)
            d.line((P(225, 100), P(315, 235)), fill=(0x57, 0xd9, 0x82), width=deb)
            d.line((P(115, 145), P(255, 145)), fill=(0xf7, 0xc6, 0x3c), width=deb)
            d.line((P(77, 204), P(293, 204)), fill=(0xed, 0x48, 0x48), width=deb)
        cxv, cyv = (vx1 + vx2) // 2, (vy1 + vy2) // 2
        if c["napaka"]:
            fs_ = F(19, True)
            vrs = self._prelomi(d, c["napaka"], fs_, vx2 - vx1 - int(30 * u))[:3]
            vv = len(vrs) * (vis(fs_) + 2) + int(12 * u)
            sirn = max(d.textlength(v_, font=fs_) for v_ in vrs) + int(24 * u)
            d.rounded_rectangle((cxv - sirn / 2, cyv - vv / 2, cxv + sirn / 2, cyv + vv / 2), radius=int(6 * u), fill=B(120, 20, 16))
            yy = cyv - vv / 2 + int(6 * u)
            for v_ in vrs:
                d.text((cxv - d.textlength(v_, font=fs_) / 2, yy), v_, font=fs_, fill=B(255, 255, 255))
                yy += vis(fs_) + 2
        nap = c["pogled"] + (" · " + c["video"] if not c["napaka"] else "")
        d.text((cxv - d.textlength(nap, font=fn_) / 2, vy2 + int(5 * u)), nap, font=fn_, fill=label)
        # ---------- 3. manevriranje ----------
        x1, y1, x2, y2 = kartica(2, bes["manever"])
        fb = F(58, True)
        d.text((x1, y1 - fb.getbbox(c["hitrost"])[1] + int(2 * u)), c["hitrost"], font=fb, fill=label)
        y = y1 + (fb.getbbox("0")[3] - fb.getbbox("0")[1]) + int(16 * u)
        fv = F(17, True)
        for oz, vr, slabo in ((bes["prestava"], c["prestava"], False), (bes["ovira"], c["razdalja"], c["blizu"])):
            d.text((x1, y), oz, font=fn_, fill=label)
            d.text((x2 - d.textlength(vr, font=fv), y), vr, font=fv, fill=B(255, 59, 42) if slabo else label)
            y += vis(fn_) + int(7 * u)
        d.text((x1, y), bes["video"], font=fn_, fill=label)
        y += vis(fn_) + int(2 * u)
        for v_ in self._prelomi(d, c["video"], fn_, x2 - x1)[:3]:
            d.text((x1, y), v_, font=fn_, fill=siva if not c["napaka"] else B(255, 120, 100))
            y += vis(fn_) + 2
        yy = y2
        for v_ in self._prelomi(d, opomba or c["pomoc"], fm_, x2 - x1)[::-1]:
            yy -= vis(fm_) + 2
            if yy > y + int(6 * u):
                d.text((x1, yy), v_, font=fm_, fill=B(255, 214, 120) if opomba else siva)
        for v_ in self._prelomi(d, bes["avm"], fm_, x2 - x1)[::-1]:
            yy -= vis(fm_) + 2
            if yy > y + int(6 * u):
                d.text((x1, yy), v_, font=fm_, fill=siva)
        return im

    def _ikona(self, ime, vel, barva):
        """Ikona iz spletne različice v dani barvi in velikosti."""
        kl = ("ik", ime, int(vel), barva)
        im = self._napisi.get(kl)
        if im is None:
            a = kamp_slika_vir(ime).resize((max(4, int(vel)), max(4, int(vel))), Image.LANCZOS)
            im = Image.new("RGBA", a.size, barva + (0,))
            im.putalpha(a)
            self._napisi[kl] = im
        return im

    def kamp_slika(self, p, alarm="", opomba=""):
        """Stran KAMP, kot je v brskalniku: tri kartice – libela z risbo avtodoma, bivalni akumulator z vodo in plinom, temperature s servisom."""
        sv = self.svetlost
        B = lambda r, g, b: (int(r * sv), int(g * sv), int(b * sv))
        w, h = self.w, self.h
        K, bes = p["kamp"], p["bes"]
        okv, label, rdeca, zelena, rum = B(255, 138, 30), B(234, 247, 255), B(255, 59, 42), B(61, 220, 90), B(255, 212, 59)
        im = Image.new("RGB", (w, h), B(5, 7, 10))
        d = ImageDraw.Draw(im)
        y0 = max(4, int(h * .025))
        if alarm:
            fa = pisava(max(12, h / 20))
            t = self._napis(alarm, fa, "#ffffff")
            av = t.size[1] + y0
            d.rectangle((0, 0, w, av), fill=B(168, 28, 20))
            im.paste(t, (max(4, (w - t.size[0]) // 2), (av - t.size[1]) // 2), t)
            y0 = av + y0 // 2
        u = (h - y0 - max(4, int(h * .025))) / 372.0            # enota: v brskalniku so kartice visoke 372 pik
        rob = max(4, int(8 * u))
        sir = w - 2 * rob
        raz = (400, 400, 318)
        x = rob
        polja = []
        for i, r_ in enumerate(raz):
            ww = int((sir - 2 * rob) * r_ / 1118.0)
            polja.append((x, y0, x + ww if i < 2 else w - rob, h - max(4, int(h * .025))))
            x += ww + rob
        if not hasattr(self, "_fkamp"):
            self._fkamp = {}
        def F(vel, krepka=False):
            kl = (round(vel * u), krepka)
            if kl not in self._fkamp:
                self._fkamp[kl] = pisava_s(max(8, vel * u), True) if krepka else pisava(max(8, vel * u))
            return self._fkamp[kl]
        vis = lambda f: f.getbbox("Ág")[3]
        pad_x, pad_y = int(18 * u), int(12 * u)
        def kartica(b, naslov):
            x1, y1, x2, y2 = b
            gr = Image.new("RGB", (1, y2 - y1))
            for j in range(y2 - y1):
                t_ = j / max(1, y2 - y1 - 1)
                gr.putpixel((0, j), B(int(16 - 11 * t_), int(21 - 14 * t_), int(27 - 17 * t_)))
            gr = gr.resize((x2 - x1, y2 - y1))
            m = Image.new("L", gr.size, 0)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, gr.size[0] - 1, gr.size[1] - 1), radius=int(8 * u), fill=255)
            im.paste(gr, (x1, y1), m)
            d.rounded_rectangle(b, radius=int(8 * u), outline=okv, width=max(1, int(1.5 * u)))
            f = F(19, True)
            d.text((x1 + pad_x, y1 + pad_y), naslov.upper(), font=f, fill=okv)
            yy = y1 + pad_y + vis(f) + int(5 * u)
            d.line((x1 + pad_x, yy, x2 - pad_x, yy), fill=okv, width=max(1, int(1.5 * u)))
            return x1 + pad_x, yy + int(8 * u), x2 - pad_x, y2 - pad_y
        def podnaslov(x1, y, x2, besedilo):
            f = F(17, True)
            y += int(9 * u)
            d.text((x1, y), besedilo.upper(), font=f, fill=okv)
            y += vis(f) + int(4 * u)
            d.line((x1, y, x2, y), fill=okv, width=max(1, int(1.5 * u)))
            return y + int(5 * u)
        def merilo(x1, y, x2, vis_, delez, slabo):
            d.rounded_rectangle((x1, y, x2, y + vis_), radius=vis_ // 2, fill=B(21, 22, 23))
            if delez is not None and delez > 0:
                d.rounded_rectangle((x1, y, x1 + max(vis_, int((x2 - x1) * min(1.0, delez))), y + vis_), radius=vis_ // 2, fill=rdeca if slabo else okv)
        def vrstica(x1, y, x2, ikona, oznaka, vrednost, f, barva_v=None, krepka_v=True):
            iv = int(22 * u)
            xo = x1
            if ikona:
                ik = self._ikona(ikona, iv, label)
                im.paste(ik, (x1, y + (vis(f) - iv) // 2 + 2), ik)
                xo = x1 + iv + int(10 * u)
            d.text((xo, y), oznaka, font=f, fill=label)
            fv = F(17, True) if krepka_v else f
            d.text((x2 - d.textlength(vrednost, font=fv), y), vrednost, font=fv, fill=barva_v or label)
            return y + vis(f) + int(7 * u)

        # ---------- 1. libela ----------
        x1, y1, x2, y2 = kartica(polja[0], bes["libela"])
        L = K.get("libela")
        if L is None:
            f = F(19)
            d.text(((x1 + x2) / 2 - d.textlength(bes["ni"], font=f) / 2, (y1 + y2) / 2 - vis(f)), bes["ni"], font=f, fill=okv)
        else:
            g = min((x2 - x1) / 364.0, (y2 - y1) / 306.0)        # risba v brskalniku je 364 × 306
            ss = 2
            G = g * ss
            sl = Image.new("RGBA", (int(364 * G), int(306 * G)), (0, 0, 0, 0))
            ds = ImageDraw.Draw(sl)
            sc, ox, oy = .92, 182 - 70 * .92, 8
            X, Y = (lambda v: (ox + v * sc) * G), (lambda v: (oy + v * sc) * G)
            kam = kamp_slika_vir("_kamper").convert("RGBA").resize((int(140 * sc * G), int(240 * sc * G)), Image.LANCZOS)
            if sv != 1.0:
                al = kam.getchannel("A")
                kam = ImageEnhance.Brightness(kam.convert("RGB")).enhance(sv).convert("RGBA")
                kam.putalpha(al)
            sl.paste(kam, (int(ox * G), int(oy * G)), kam)
            fl_ = pisava_s(22 * G, True)
            for kk, stran, wy in (("fl", -1, 70), ("fr", 1, 70), ("rl", -1, 172), ("rr", 1, 172)):
                stanje, nap = L["kolesa"][kk]
                col = zelena if stanje == "ok" else okv if stanje == "gor" else B(85, 85, 85)
                bc = okv if stanje == "gor" else zelena if stanje == "ok" else label
                wx = X(8) if stran < 0 else X(118)
                ww, wh = 14 * sc * G, 36 * sc * G
                my = Y(wy) + wh / 2
                bxx, bw = (6 if stran < 0 else 276) * G, 82 * G
                ds.rounded_rectangle((wx, Y(wy), wx + ww, Y(wy) + wh), radius=5 * G, fill=col, outline=label, width=max(1, int(1.5 * G)))
                ds.line(((bxx + bw if stran < 0 else bxx), my, (wx - 6 * G if stran < 0 else wx + ww + 6 * G), my), fill=bc, width=max(1, int(1.5 * G)))
                cxp = wx - 2 * G if stran < 0 else wx + ww + 2 * G
                ds.ellipse((cxp - 2.5 * G, my - 2.5 * G, cxp + 2.5 * G, my + 2.5 * G), fill=bc)
                ds.rounded_rectangle((bxx, my - 17 * G, bxx + bw, my + 17 * G), radius=6 * G, fill=(0, 0, 0, 140), outline=bc, width=max(2, int(2 * G)))
                if stanje == "ok":                                # kljukica (pisava na Pi-ju znaka ✓ nima)
                    mxk = bxx + bw / 2
                    ds.line((mxk - 9 * G, my, mxk - 2 * G, my + 7 * G, mxk + 10 * G, my - 8 * G), fill=bc, width=max(2, int(3.2 * G)), joint="curve")
                else:
                    ds.text((bxx + bw / 2 - ds.textlength(nap, font=fl_) / 2, my - fl_.getbbox("0")[3] / 2 - fl_.getbbox("0")[1] / 2), nap, font=fl_, fill=bc)
            cx, cy = 182 * G, Y(128)
            R_ = 44 * G
            for q in range(int(R_), 0, -1):                       # krožni preliv libele (temno zelena proti robu)
                t_ = q / R_
                ds.ellipse((cx - q, cy - q, cx + q, cy + q), fill=B(int(79 - 67 * t_), int(122 - 102 * t_), int(16 - 12 * t_)) + (235,))
            ds.ellipse((cx - R_, cy - R_, cx + R_, cy + R_), outline=label, width=max(1, int(1.5 * G)))
            kriz = B(207, 216, 176) + (140,)
            ds.line((cx - R_, cy, cx + R_, cy), fill=kriz, width=max(1, int(1.2 * G)))
            ds.line((cx, cy - R_, cx, cy + R_), fill=kriz, width=max(1, int(1.2 * G)))
            for kot in range(0, 360, 30):                         # črtkan krog na sredini
                ds.arc((cx - 14 * G, cy - 14 * G, cx + 14 * G, cy + 14 * G), kot, kot + 16, fill=kriz, width=max(1, int(1.2 * G)))
            bx = cx - max(-1.0, min(1.0, L["roll"] / 3.0)) * 30 * G      # mehurček gre na višjo stran
            by = cy - max(-1.0, min(1.0, L["pitch"] / 3.0)) * 30 * G
            c1, c2 = (zelena, B(22, 122, 42)) if L["ravno"] else (okv, B(168, 68, 10))
            rb = 12 * G
            for q in range(int(rb), 0, -1):
                t_ = q / rb
                ds.ellipse((bx - q, by - q, bx + q, by + q), fill=tuple(int(c1[i] + (c2[i] - c1[i]) * t_ * t_) for i in range(3)) + (255,))
            ds.ellipse((bx - rb * .55, by - rb * .6, bx - rb * .1, by - rb * .15), fill=B(255, 208, 138) + (200,))
            f1, f2 = pisava(18 * G), pisava_s(19 * G, True)
            ds.text((182 * G - ds.textlength(L["vrstica"], font=f1) / 2, Y(240) + 26 * G - f1.getbbox("0")[3]), L["vrstica"], font=f1, fill=label)
            ds.text((182 * G - ds.textlength(L["nasvet"], font=f2) / 2, Y(240) + 50 * G - f2.getbbox("0")[3]), L["nasvet"], font=f2, fill=zelena if L["ravno"] else okv)
            sl = sl.resize((int(364 * g), int(306 * g)), Image.LANCZOS)
            im.paste(sl, (int((x1 + x2) / 2 - sl.size[0] / 2), y1 + max(0, (y2 - y1 - sl.size[1]) // 2)), sl)

        # ---------- 2. bivalni akumulator, voda, plin ----------
        x1, y1, x2, y2 = kartica(polja[1], bes["aku"])
        fb = F(72, True)
        y = y1 + int(2 * u)
        d.text((x1, y - fb.getbbox(K["soc_b"])[1] + int(2 * u)), K["soc_b"], font=fb, fill=label)
        vb = fb.getbbox("0")[3] - fb.getbbox("0")[1]
        xs = x1 + d.textlength(K["soc_b"], font=fb) + int(16 * u)
        if K["v"] or K["a"] or K["solar"]:
            d.line((xs, y, xs, y + vb + int(4 * u)), fill=okv, width=max(2, int(2 * u)))
        yy = y - int(2 * u)
        for bz, vel in ((K["v"], 20), (K["a"], 18), (K["solar"], 16)):
            if bz:
                f = F(vel)
                d.text((xs + int(14 * u), yy), bz, font=f, fill=label)
                yy += vis(f) + int(2 * u)
        y += vb + int(14 * u)
        merilo(x1, y, x2, int(16 * u), K["soc"], K["soc"] is not None and K["soc"] < .2)
        y += int(16 * u) + int(6 * u)
        if K["dni"]:
            f = F(17)
            d.text((x1, y), K["dni"], font=f, fill=label)
            y += vis(f) + int(7 * u)
        d.line((x1, y, x2, y), fill=okv, width=max(1, int(1.5 * u)))
        y += int(8 * u)
        f = F(17)
        for ikona, ime, vred, delez, slabo in K["voda"]:
            iv = int(26 * u)
            ik = self._ikona(ikona, iv, label)
            im.paste(ik, (x1, y + int(4 * u)), ik)
            xo = x1 + int(40 * u)
            d.text((xo, y), ime, font=f, fill=label)
            d.text((x2 - d.textlength(vred, font=f), y), vred, font=f, fill=rdeca if slabo else label)
            y += vis(f) + int(4 * u)
            merilo(xo, y, x2, int(12 * u), delez, slabo)
            y += int(12 * u) + int(8 * u)

        # ---------- 3. temperature, servis ----------
        x1, y1, x2, y2 = kartica(polja[2], bes["temp"])
        y = y1
        for ikona, ime, vred in K["temp"]:
            y = vrstica(x1, y, x2, ikona, ime, vred, f)
        if K["zmrzal"]:
            fz = F(16, True)
            vv = vis(fz) + int(8 * u)
            d.rounded_rectangle((x1, y + int(3 * u), x2, y + int(3 * u) + vv), radius=int(6 * u), fill=B(52, 38, 10), outline=B(140, 100, 24))
            ik = self._ikona("frost", int(22 * u), rum)
            im.paste(ik, (x1 + int(10 * u), y + int(3 * u) + (vv - ik.size[1]) // 2), ik)
            d.text((x1 + int(42 * u), y + int(3 * u) + int(4 * u) - 1), K["zmrzal"], font=fz, fill=rum)
            y += vv + int(8 * u)
        if K["servis"]:
            y = podnaslov(x1, y, x2, bes["servis"])
            fm_ = F(15)
            for ikona, ime, vred, slabo in K["servis"]:
                y = vrstica(x1, y, x2, ikona, ime, vred, fm_, rdeca if slabo else None)
        if opomba:
            fo = F(17)
            sr = d.textlength(opomba, font=fo)
            d.rounded_rectangle(((w - sr) / 2 - rob, h - vis(fo) - 3 * rob, (w + sr) / 2 + rob, h - rob), radius=rob, fill=B(30, 30, 20), outline=rum)
            d.text(((w - sr) / 2, h - vis(fo) - 2 * rob), opomba, font=fo, fill=rum)
        return im

    def stran_slika(self, p, alarm="", opomba="", st=None):
        """Cela stran s tremi karticami v velikosti podobe."""
        if "nav" in p:
            if st is not None and self.nav_z_merilniki:
                return self.nav_merilniki(p, st, alarm, opomba)
            return self.nav_slika(p, alarm, opomba)
        if "cam" in p:
            return self.kam_slika(p, alarm, opomba)
        if "kamp" in p:
            return self.kamp_slika(p, alarm, opomba)
        sv = self.svetlost
        B = lambda r, g, b: (int(r * sv), int(g * sv), int(b * sv))
        hx = lambda c: "#%02x%02x%02x" % c
        w, h = self.w, self.h
        im = Image.new("RGB", (w, h), B(10, 13, 16))
        d = ImageDraw.Draw(im)
        if not hasattr(self, "_fs"):
            e = max(11.0, h / VEL_STRANI)                       # večje besedilo: bere se z vozniškega sedeža
            self._fs = (pisava(e * 1.35), pisava(e * 1.1), pisava(e), pisava(e * .86))
        fn, fk, fv, fm_ = self._fs
        vis = lambda f: f.getbbox("Ág")[3]
        rob = max(8, int(w * .012))
        y0 = rob
        if alarm:
            t = self._napis(alarm, fv, "#ffffff")
            av = t.size[1] + rob
            d.rectangle((0, 0, w, av), fill=B(168, 28, 20))
            im.paste(t, (max(4, (w - t.size[0]) // 2), (av - t.size[1]) // 2), t)
            y0 = av + rob // 2
        d.text((rob * 2, y0), p["naslov"], font=fn, fill=B(255, 173, 69))
        if opomba:
            d.text((w - rob * 2 - d.textlength(opomba, font=fv), y0 + vis(fn) - vis(fv)), opomba, font=fv, fill=B(255, 214, 120))
        y0 += vis(fn) + rob
        noga = vis(fm_) + rob
        kart = p["kartice"]
        kw = (w - rob * (len(kart) + 1)) // max(1, len(kart))
        barve = {"zelena": B(63, 191, 106), "rumena": B(255, 176, 58), "rdeca": B(255, 90, 74), "modra": B(80, 170, 230)}
        for i, (naslov, vrstice) in enumerate(kart):
            x = rob + i * (kw + rob)
            d.rounded_rectangle((x, y0, x + kw, h - noga - rob // 2), radius=rob, fill=B(20, 25, 30), outline=B(70, 92, 104))
            px, y = x + rob, y0 + rob // 2
            d.text((px, y), naslov, font=fk, fill=B(120, 214, 232))
            y += vis(fk) + rob // 2
            dno = h - noga - rob
            sir = kw - 2 * rob
            # več vrstic, kot jih gre na kartico pri velikem besedilu: listanje vsakih 5 s (oznaka 1/2 ob naslovu)
            vr_h = vis(fv) + max(2, rob // 4)
            na = max(1, (dno - y) // vr_h)
            if len(vrstice) > na and all(not str(v[0]).startswith("_") for v in vrstice):
                listov = -(-len(vrstice) // na)
                li = int(p.get("_list", 0)) % listov
                vrstice = vrstice[li * na:(li + 1) * na]
                ozn = "%d/%d" % (li + 1, listov)
                d.text((px + sir - d.textlength(ozn, font=fm_), y0 + rob // 2 + vis(fk) - vis(fm_)), ozn, font=fm_, fill=B(120, 214, 232))
            for v in vrstice:
                if v[0] == "_crta":
                    if y + rob * 2 > dno:
                        break
                    dv = max(6, int(vis(fv) * .45))
                    d.rounded_rectangle((px, y, px + sir, y + dv), radius=dv // 2, fill=B(42, 50, 56))
                    f = min(1.0, max(0.0, v[2]))
                    if f > .01:
                        d.rounded_rectangle((px, y, px + int(sir * f), y + dv), radius=dv // 2, fill=barve.get(v[3], barve["zelena"]))
                    y += dv + 3
                    if v[1]:
                        d.text((px, y), v[1], font=fm_, fill=B(150, 160, 166))
                        y += vis(fm_)
                    y += rob // 2
                elif v[0] == "_libela":
                    r = min(sir // 2, max(20, (dno - y) // 2 - vis(fv) * 2))
                    if r < 20:
                        continue
                    cx, cy = px + sir // 2, y + r
                    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=B(18, 34, 28), outline=B(90, 200, 130), width=2)
                    d.ellipse((cx - r // 4, cy - r // 4, cx + r // 4, cy + r // 4), outline=B(90, 200, 130))
                    d.line((cx - r, cy, cx + r, cy), fill=B(50, 90, 70))
                    d.line((cx, cy - r, cx, cy + r), fill=B(50, 90, 70))
                    bx, by = max(-1, min(1, v[1] / 5.0)), max(-1, min(1, v[2] / 5.0))
                    n_ = math.hypot(bx, by)
                    if n_ > 1:
                        bx, by = bx / n_, by / n_
                    br = max(5, r // 6)
                    mx, my = cx + int(bx * (r - br)), cy - int(by * (r - br))
                    ravno = abs(v[1]) < .3 and abs(v[2]) < .3
                    d.ellipse((mx - br, my - br, mx + br, my + br), fill=barve["zelena"] if ravno else barve["rumena"])
                    y = cy + r + rob // 2
                elif v[0] == "_besedilo":
                    for vr in self._prelomi(d, v[1], fm_, sir):
                        if y + vis(fm_) > dno:
                            break
                        d.text((px, y), vr, font=fm_, fill=B(170, 180, 186))
                        y += vis(fm_) + 2
                    y += 2
                else:
                    if y + vis(fv) > dno:
                        break
                    slabo = len(v) > 2 and v[2] == "slabo"
                    f2 = fv
                    if d.textlength(v[0], font=fv) + d.textlength(v[1], font=fv) + rob > sir:
                        f2 = fm_
                    d.text((px, y), v[0], font=f2, fill=B(190, 198, 204))
                    d.text((px + sir - d.textlength(v[1], font=f2), y), v[1], font=f2, fill=B(255, 90, 74) if slabo else B(255, 255, 255))
                    y += vis(fv) + max(2, rob // 4)
                    d.line((px, y - 1, px + sir, y - 1), fill=B(34, 42, 48))
        if p.get("noga"):
            d.text(((w - d.textlength(p["noga"], font=fm_)) // 2, h - noga), p["noga"], font=fm_, fill=B(120, 130, 136))
        return im

    @staticmethod
    def _prelomi(d, besedilo, f, sir):
        out, vr = [], ""
        for b in str(besedilo).split():
            if vr and d.textlength(vr + " " + b, font=f) > sir:
                out.append(vr)
                vr = b
            else:
                vr = (vr + " " + b).strip()
        return out + ([vr] if vr else [])

    def uvodna(self):
        """Napis HYMERMOBIL (splash.png) na črni podlagi v velikosti podobe."""
        im = Image.new("RGB", (self.w, self.h), (0, 0, 0))
        if self.uvod is not None:
            u = self.uvod
            if u.size[0] > self.w or u.size[1] > self.h:
                k = min(self.w / u.size[0], self.h / u.size[1])
                u = u.resize((max(1, int(u.size[0] * k)), max(1, int(u.size[1] * k))), Image.LANCZOS)
            im.paste(u, ((self.w - u.size[0]) // 2, (self.h - u.size[1]) // 2))
        return im


# ---------------- stanje in glajenje (enako kot v index.html) ----------------
def _m3(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _inv3(m):
    (a, b, c), (d, e, f), (g, h, i) = m
    A, B, C = e * i - f * h, -(d * i - f * g), d * h - e * g
    det = a * A + b * B + c * C
    return [[A / det, (c * h - b * i) / det, (b * f - c * e) / det],
            [B / det, (a * i - c * g) / det, (c * d - a * f) / det],
            [C / det, (b * g - a * h) / det, (a * e - b * d) / det]]


TEME = (("retroskin", "Retro (glavna)"), ("original", "Original 1991"), ("vfd", "Retro VFD"), ("minimal", "Minimal Digital"),
        ("center", "Osrednji merilnik"), ("arcs", "Odprti loki"), ("lok", "Vodoravni lok"), ("trak", "Trak obratov"), ("kamper", "Avtodom"),
        ("globina", "Globina 3D"))


def mapa_teme(ime):
    """Mapa s paketom slik teme (pi/teme/<ime>/tema.json) ali None."""
    if not isinstance(ime, str) or not re.fullmatch(r"[a-z0-9]{1,20}", ime):
        return None
    m = os.path.join(HERE, "teme", ime)
    return m if os.path.isfile(os.path.join(m, "tema.json")) else None


class RisarTema(Risar):
    """Podoba iz paketa slik, zajetih iz števca v brskalniku (orodja/tema_*.py): ozadje, lučke, kazalci, številke.
    Strani (servis, kamp, navigacija …) in trakove z opozorili podeduje od Risar."""

    # Navigacija v temah: zemljevid dobi svoje polje, merilniki ostanejo vidni (pomanjšani izrezi žive slike ali pa ostanejo na mestu).
    # Mere so v mreži 1240 × 400 (kot oder v brskalniku). kos: (izrez x1, y1, x2, y2), (kam x, y), merilo, oblika "krog" | "polje".
    NAV_TEME = {
        "original": {"zem": (104, 20, 900, 380), "plosca": ("nav_plosca.png", 140),    # plošča z oknom za zemljevid: brez ostankov velikih merilnikov
                     "kosi": [((125, 32, 472, 378), (104, 206), .5, "krog"), ((533, 32, 880, 378), (727, 206), .5, "krog")]},
    }
    # ista postavitev za cel zaslon 1920×720 (merilnika sta okrogla in drugje kot na nižji podobi)
    NAV_CEL = {"original": dict(NAV_TEME["original"], kosi=[((93.6, 35.5, 476, 364.5), (106, 210), .5, "krog"), ((528.9, 35.5, 911.4, 364.5), (704, 210), .5, "krog")])}

    @property
    def nav_z_merilniki(self):
        return self.T.get("tema") in self.NAV_TEME

    def _nav_kljuc(self, st, zdaj_ms):
        self._osnova(st, zdaj_ms)
        return (tuple(round(x[5] * 2) if isinstance(x[5], (int, float)) else repr(x[5]) for x in self._koti(st)), self._osn_kl)

    def nav_merilniki(self, p, st, alarm="", opomba=""):
        """Navigacija v temi: zemljevid v svojem polju, merilniki teme ostanejo vidni (glej NAV_TEME)."""
        N = (self.NAV_CEL if os.path.basename(self.mapa) == "cel" else self.NAV_TEME)[self.T["tema"]]
        fx, fy = self.w / 1240.0, self.h / 400.0
        R = lambda b: (int(round(b[0] * fx)), int(round(b[1] * fy)), int(round(b[2] * fx)), int(round(b[3] * fy)))
        sv = self.svetlost
        ziva = self.narisi(st, time.time() * 1000)
        im = ziva.copy()
        z = R(N["zem"])
        if N.get("plosca"):
            if getattr(self, "_nav_plosca", None) is None:
                q = Image.open(os.path.join(self.mapa, N["plosca"][0])).convert("RGB")
                q = q.resize((int(round(q.size[0] * self.kx)), self.h), Image.LANCZOS)
                self._nav_plosca = q if sv == 1.0 else ImageEnhance.Brightness(q).enhance(sv)
            im.paste(self._nav_plosca, (int(round(N["plosca"][1] * self.kx)), 0))
        for b in N.get("temno", ()):                             # temna podlaga (pred zemljevidom, da se zemljevid zlije vanjo)
            self._nav_temno(im, R(b[:4]), int(b[4] * fy) if len(b) > 4 else None)
        maska, f = self._nav_mehko(im, z)                      # mehak rob: zemljevid se zlije z ozadjem teme
        if N.get("napisi"):
            nap = R(N["napisi"])
        else:                                                    # napisi navigacije ostanejo v polnem delu zemljevida
            u = int(f * .5)
            nap = (z[0] + u, z[1] + u, z[2] - u, z[3] - u)
        zem = self._nav_zemljevid(im, p, z, maska, (.5, N.get("vozilo", .70)))
        d = ImageDraw.Draw(im)
        rob_b = (int(90 * sv), int(100 * sv), int(108 * sv))
        for src, (dx, dy), mer, oblika in N["kosi"]:
            b = R(src)
            kos = ziva.crop(b)
            if mer != 1.0:
                kos = kos.resize((max(2, int((b[2] - b[0]) * mer)), max(2, int((b[3] - b[1]) * mer))), Image.LANCZOS)
            m = Image.new("L", kos.size, 0)
            dm = ImageDraw.Draw(m)
            x, y = int(round(dx * fx)), int(round(dy * fy))
            if oblika == "gol":                                  # prestavljen kos brez okvirja: prenese se samo napis, ne temno ozadje pod njim
                tla = Image.new("RGB", kos.size, tuple(sorted(kos.resize((8, 8)).getdata())[10]))   # temna podlaga kosa (ne mediana: velike številke bi jo posvetlile)
                cilj = (x, y, x + kos.size[0], y + kos.size[1])
                im.paste(ImageChops.add(im.crop(cilj), ImageChops.subtract(kos, tla)), (x, y))
                continue
            if oblika == "krog":
                dm.ellipse((0, 0, kos.size[0] - 1, kos.size[1] - 1), fill=255)
            else:
                dm.rounded_rectangle((0, 0, kos.size[0] - 1, kos.size[1] - 1), radius=max(2, int(8 * fy)), fill=255)
            im.paste(kos, (x, y), m)
            if oblika == "krog":
                d.ellipse((x, y, x + kos.size[0] - 1, y + kos.size[1] - 1), outline=rob_b)
            else:
                d.rounded_rectangle((x, y, x + kos.size[0] - 1, y + kos.size[1] - 1), radius=max(2, int(8 * fy)), outline=rob_b)
        for b, (ox, oy) in N.get("cisti", ()):
            b = R(b)
            im.paste(im.crop((int(round(ox * fx)), int(round(oy * fy)), int(round(ox * fx)) + b[2] - b[0], int(round(oy * fy)) + b[3] - b[1])), b[:2])
        L = N.get("lucke")
        if L:
            prizgane = set(self._osn_kl[0])                      # iste lučke (in isti utrip) kot na živi sliki
            if getattr(self, "_nav_ugasnjene", None) is None:
                self._nav_ugasnjene = {}
        if L:                                                    # lučke iz vrstic na sredini prestavi v stolpca ob robu
            for s_, imena in enumerate(L["red"]):
                for i, k in enumerate(imena):
                    if k in self.lucka_kos:
                        lk = self.lucka_kos[k][2]
                        if k not in prizgane:                    # ugasnjena: temen obris istega znaka
                            lk = self._nav_ugasnjene.get(k)
                            if lk is None:
                                a = self.lucka_kos[k][2].getchannel("A").point(lambda v: 0 if v < 90 else min(255, int((v - 90) * 1.1)))
                                lk = self._nav_ugasnjene[k] = Image.merge("RGBA", (*Image.new("RGB", a.size, (int(52 * sv), int(60 * sv), int(72 * sv))).split(), a))
                        im.paste(lk, (int(round(L["x"][s_] * fx - lk.size[0] / 2.0)), int(round((L["y0"] + i * L["korak"]) * fy - lk.size[1] / 2.0))), lk)
        self._nav_napisi(im, p, nap, zem, bool(N.get("kratko")))
        self._trakovi(im, st.get("opomba") or opomba, st.get("alarm") or alarm, st.get("vrh") or "")
        return im

    def __init__(self, zw, zh, n=None, svetlost=1.0, mapa=None, jezik="sl"):
        n = n or {}
        self.svetlost = svetlost
        px, py, pw_, ph = polje(zw, zh, n)
        if cel_zaslon(pw_, ph) and os.path.isfile(os.path.join(mapa, "cel", "tema.json")):
            mapa = os.path.join(mapa, "cel")
        self.mapa = mapa
        with open(os.path.join(mapa, "tema.json"), encoding="utf-8") as f:
            T = self.T = json.load(f)
        # skala v miljah: krpa čez ozadje (številke 0–90 mph) in druga delitev kazalca, loka ali stolpca hitrosti
        mi = None
        if MILJE:
            with open(os.path.join(mapa, "mi.json"), encoding="utf-8") as f:
                mi = json.load(f)
            for z in (T.get("kazalci") or []) + (T.get("loki") or []) + (T.get("stolpci") or []):
                if z["kljuc"] == "speed":
                    z["deli"] = mi["deli"] / KM_MI
                    if mi.get("tabela"):
                        z["kot"]["tabela"] = mi["tabela"]
            for z in T.get("stevilke") or []:
                if z.get("enota") and z["enota"]["b"].strip() in ("km/h", "km"):
                    z["enota"] = dict(z["enota"], b=z["enota"]["b"].replace("km/h", "mph").replace("km", "mi"))
            if mi.get("pokrov"):
                T["pokrovi"][0]["slika"] = mi["pokrov"]
        px, py, pw_, ph = polje(zw, zh, n)
        self.zw, self.zh = int(zw), int(zh)
        self.x0, self.y0 = int(round(px)), int(round(py))
        self.w, self.h = max(64, int(round(pw_))), max(32, int(round(ph)))
        W, H = T["velikost"]
        self.kx, self.ky = self.w / W, self.h / H
        self.sx, self.sy, self.razteg = self.w / SKW, self.h / SKH, 1.0
        k = self.kx
        temni = (lambda im: im) if svetlost == 1.0 else self._temni
        odpri = lambda ime, nacin: Image.open(os.path.join(mapa, ime)).convert(nacin)
        mer = lambda im: im.resize((max(1, int(round(im.size[0] * self.kx))), max(1, int(round(im.size[1] * self.ky)))), Image.LANCZOS)
        ozadje = next((o for o in (["ozadje_%s.png" % jezik, "ozadje_en.png"] if jezik != "sl" else []) if os.path.isfile(os.path.join(mapa, o))), "ozadje.png")   # napisi v sliki
        bg = odpri(ozadje, "RGB")
        if mi:
            k_ = odpri("mi.png", "RGBA")
            bg.paste(k_, (mi["x"], mi["y"]), k_)
        self.bg = temni(bg.resize((self.w, self.h), Image.LANCZOS))
        self.lucka_kos = {}
        for ime, (x, y) in T.get("lucke", {}).items():
            self.lucka_kos[ime] = (int(round(x * self.kx)), int(round(y * self.ky)), temni(mer(odpri("l_%s.png" % ime, "RGBA"))))
        self.odo = None
        if T.get("odo"):
            cw, ch = T["odo"]["celica"]
            at = odpri("odo.png", "RGB")
            self.odo = [[temni(mer(at.crop((d * cw, i * ch, d * cw + o[2], i * ch + o[3])))) for d in range(10)] for i, o in enumerate(T["odo"]["okna"])]
            self.odo_xy = [(int(round(o[0] * self.kx)), int(round(o[1] * self.ky))) for o in T["odo"]["okna"]]
        sl = {}
        self.kaz = []
        # Kazalec je v enakomernem merilu; če je slika raztegnjena (zaslon Tovis), se po višini raztegne šele po zasuku,
        # sicer bi bil napačno dolg in bi kazal mimo črtic.
        self.raz_k = self.ky / self.kx
        enako = lambda im: im.resize((max(1, int(round(im.size[0] * k))), max(1, int(round(im.size[1] * k)))), Image.LANCZOS)
        for z in T.get("kazalci", []):
            if z["slika"] not in sl:
                sl[z["slika"]] = temni(enako(odpri(z["slika"], "RGBA")))
            im = sl[z["slika"]]
            px_, py_ = z["os_slike"][0] * k, z["os_slike"][1] * k
            cx, cy = z["os"][0] * self.kx, z["os"][1] * self.ky
            raz = self.raz_k * z.get("raz", 1.0)
            r = max(math.hypot(a - px_, b - py_) for a in (0, im.size[0]) for b in (0, im.size[1])) * 1.08 * max(1.0, raz) + 3
            obm = [max(0, int(cx - r)), max(0, int(cy - r)), min(self.w, int(cx + r) + 1), min(self.h, int(cy + r) + 1)]
            izrez = z.get("izrez")
            if izrez:
                izrez = [int(round(izrez[0] * self.kx)), int(round(izrez[1] * self.ky)), int(round(izrez[2] * self.kx)), int(round(izrez[3] * self.ky))]
                obm = [max(obm[0], izrez[0]), max(obm[1], izrez[1]), min(obm[2], izrez[2]), min(obm[3], izrez[3])]
            nag = z.get("nagib")
            if nag:
                th = math.radians(nag["kot"])
                O = (nag["izvor"][0] * self.kx, nag["izvor"][1] * self.ky)
                Pm = [[math.cos(th), 0, 0], [0, 1, 0], [math.sin(th) / (nag["persp"] * k), 0, 1]]
            else:
                O, Pm = (cx, cy), [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
            self.kaz.append({"kljuc": z["kljuc"], "deli": z["deli"], "im": im, "p": (px_, py_), "C": (cx, cy), "O": O, "Pm": Pm, "ref": z["ref"],
                             "kot": z["kot"], "obm": obm, "pokrovi": [], "napisi": [], "vrsta": "kazalec", "raz": raz})
            if z.get("senca"):                                 # senca kazalca: zasuka se enako, odmik ostane vedno v isto smer (luč od zgoraj)
                q = z["senca"]
                self.kaz[-1]["senca"] = (enako(odpri(q["slika"], "RGBA")), (q["os_slike"][0] * k, q["os_slike"][1] * k), (q["dx"] * self.kx, q["dy"] * self.ky))
        self.pokrovi = []
        for z in T.get("pokrovi", []):
            im = temni(mer(odpri(z["slika"], "RGBA")))
            x, y = int(round(z["x"] * self.kx)), int(round(z["y"] * self.ky))
            for kz in [q for q in self.kaz if q["vrsta"] == "kazalec"]:   # pokrov nariši čez tiste kazalce, ki jih prekriva
                o = kz["obm"]
                if x < o[2] and x + im.size[0] > o[0] and y < o[3] and y + im.size[1] > o[1]:
                    kz["pokrovi"].append((x, y, im))
            self.pokrovi.append((x, y, im))
        if self.ky > self.kx * 1.02 and cel_zaslon(self.w, self.h):          # raztegnjena podlaga: črke ne smejo čez svoj prostor po širini
            s = self.kx / self.ky
            for z in T.get("napisi", []) + (T.get("stevilke") or []):
                z["by"] -= z["px"] * .35 * (1 - s)
                z["px"] *= s
                if z.get("enota"):
                    z["enota"] = dict(z["enota"], px=z["enota"]["px"] * s)
        self.napisi_t = [dict(z, f=pisava(z["px"] * self.ky, True) if z.get("ozka") else pisava_s(z["px"] * self.ky, bool(z.get("krepko")), bool(z.get("lezece")))) for z in T.get("napisi", [])]
        # --- digitalni deli: 7-segmentne celice, stolpci, velike številke ---
        R4 = lambda o: [int(round(o[0] * self.kx)), int(round(o[1] * self.ky)), int(round((o[0] + o[2]) * self.kx)), int(round((o[1] + o[3]) * self.ky))]
        for z in T.get("celice", []):
            at = odpri(z["atlas"], "RGBA")
            cw, ch = z["celica"]
            okna = [R4(o) for o in z["okna"]]
            kosi = [{c: temni(at.crop((j * cw, i * ch, j * cw + o[2], i * ch + o[3])).resize((okna[i][2] - okna[i][0], okna[i][3] - okna[i][1]), Image.LANCZOS))
                     for j, c in enumerate(z["znaki"])} for i, o in enumerate(z["okna"])]
            obm = [min(o[0] for o in okna), min(o[1] for o in okna), max(o[2] for o in okna), max(o[3] for o in okna)]
            self.kaz.append({"vrsta": "celice", "kljuc": z["kljuc"], "okna": okna, "kosi": kosi, "obm": obm})
        for z in T.get("stolpci", []):
            im = odpri(z["slika"], "RGBA")
            o = R4([z["x"], z["y"], im.size[0], im.size[1]])
            im = temni(im.resize((o[2] - o[0], o[3] - o[1]), Image.LANCZOS))
            self.kaz.append({"vrsta": "stolpci", "kljuc": z["kljuc"], "deli": z["deli"], "im": im, "meje": [int(round(m * self.kx)) for m in z["meje"]], "obm": o})
        for z in T.get("stevilke", []):
            f = pisava_s(z["px"] * self.ky, bool(z.get("krepko")))
            fe = pisava_s(z["enota"]["px"] * self.ky, bool(z.get("krepko"))) if z.get("enota") else None
            rob = int((z.get("sij") or [0])[0] * self.ky * 1.6) + 4
            sir = int(z["px"] * self.ky * .62 * z.get("mest", 3) + (z["enota"]["px"] * self.ky * 2 if fe else 0)) + 2 * rob
            cx, by = z["cx"] * self.kx, z["by"] * self.ky
            lx = {"l": cx - rob, "d": cx - sir + rob}.get(z.get("por"), cx - sir / 2)
            obm = [max(0, int(lx)), max(0, int(by - z["px"] * self.ky * .82) - rob), min(self.w, int(lx + sir) + 1), min(self.h, int(by + z["px"] * self.ky * .08) + rob)]
            self.kaz.append(dict(z, vrsta="stevilka", f=f, fe=fe, obm=obm, cxp=cx, byp=by))
        # --- loki: cela slika loka, odkrije se je toliko, kolikor kaže vrednost ---
        def lok(z):
            im = odpri(z["slika"], "RGBA")
            o = R4([z["x"], z["y"], im.size[0], im.size[1]])
            return dict(z, vrsta="lok", im=temni(im.resize((o[2] - o[0], o[3] - o[1]), Image.LANCZOS)), obm=o, S=(z["sredisce"][0] * self.kx, z["sredisce"][1] * self.ky))
        for z in T.get("loki", []):
            self.kaz.append(lok(z))
        for q in self.kaz:
            if q["vrsta"] == "kazalec":
                q["lok"] = None
        for z, q in zip(T.get("kazalci", []), [q for q in self.kaz if q["vrsta"] == "kazalec"]):
            if z.get("lok"):
                q["lok"] = lok(z["lok"])
        # --- plasti: deli, ki se prekrivajo, se rišejo skupaj, po vrsti ---
        if T.get("plasti"):
            deli, self.kaz = self.kaz, []
            sk = []
            for z in sorted(deli, key=lambda q: q.get("red", {"lok": 0, "stolpci": 0, "celice": 1, "kazalec": 2, "stevilka": 3}[q["vrsta"]])):
                zadete = [g for g in sk if any(z["obm"][0] < m["obm"][2] and z["obm"][2] > m["obm"][0] and z["obm"][1] < m["obm"][3] and z["obm"][3] > m["obm"][1] for m in g)]
                nova = [m for g in zadete for m in g] + [z]
                sk = [g for g in sk if g not in zadete] + [nova]
            for g in sk:
                if len(g) == 1:
                    self.kaz.append(g[0])
                else:
                    self.kaz.append({"vrsta": "skupina", "clani": g, "prej": None, "st": 0.0,
                                     "obm": [min(m["obm"][0] for m in g), min(m["obm"][1] for m in g), max(m["obm"][2] for m in g), max(m["obm"][3] for m in g)]})
        self._velike = {}
        # deli, ki so v brskalniku narisani NAD kazalcem (okenca z vrednostjo pri malih merilnikih)
        for z in T.get("nad", []):
            im = temni(mer(odpri(z["slika"], "RGBA")))
            x, y = int(round(z["x"] * self.kx)), int(round(z["y"] * self.ky))
            for kz in [q for q in self.kaz if q["vrsta"] == "kazalec"]:
                o = kz["obm"]
                if x < o[2] and x + im.size[0] > o[0] and y < o[3] and y + im.size[1] > o[1]:
                    kz["pokrovi"].append((x, y, im))
                    kz["napisi"] = [t for t in self.napisi_t if x <= t["cx"] * self.kx <= x + im.size[0] and y - im.size[1] <= t["by"] * self.ky <= y + 2 * im.size[1]]
        self._bes = {}
        self.f_trip = pisava(23 * self.sy, True)
        self.f_opomba = pisava(max(15, 30 * self.sy))
        self._napisi = {}
        self.uvod = None
        try:
            u = Image.open(os.path.join(HERE, "splash.png")).convert("RGB")
            kk = min(self.zw / u.size[0], self.zh / u.size[1], 9.0 if cel_zaslon(self.zw, self.zh) else 1.0)
            self.uvod = u.resize((max(1, int(u.size[0] * kk)), max(1, int(u.size[1] * kk))), Image.LANCZOS)
        except OSError:
            pass

    def _temni(self, im):
        if im.mode == "RGBA":
            a = im.getchannel("A")
            im = ImageEnhance.Brightness(im.convert("RGB")).enhance(self.svetlost).convert("RGBA")
            im.putalpha(a)
            return im
        return ImageEnhance.Brightness(im).enhance(self.svetlost)

    def _besedila(self, st):
        poraba = st.get("cons") or 9.6
        tis = "{:,}".format(celi(st.get("odo", 0))).replace(",", "." if DEC == "," else ",")
        sek = int(st.get("pot_sek") or 0)
        info = st.get("info") or ""
        zun = "—" if st.get("tOut") is None else fmt(st["tOut"]) + " °C"
        dos = "—" if st.get("fuel_ni") else "%d %s" % (round(enot(st.get("fuel", 0) * (st.get("tank") or REZERVOAR) / poraba * 100)), ed())
        return {"trip_km": fmt(enot(st.get("trip", 0))) + " " + ed(), "max": "%d %s" % (round(enot(st["pot_max"])), eh()) if (st.get("pot_max") or 0) > 2 else "—",
                "cas": "%d:%02d h" % (sek // 3600, sek // 60 % 60), "info34": info[:33] + "…" if len(info) > 34 else info,
                "odo_t": tis + " " + ed(), "odo_s": tis, "zunaj": (st.get("zunaj") or "Zunaj") + " " + zun, "zunaj_v": zun,
                "egt": "EGT " + ("—" if st.get("egt") is None else "%d °C" % round(st["egt"])),
                "temp_v": "—" if st.get("temp_ni") else "%d" % round(40 + st.get("temp", 0) * 100),
                "gorivo_v": "—" if st.get("fuel_ni") else "%d" % round(max(0.0, min(1.0, st.get("fuel", 0))) * 100),
                "gorivo_p": "—" if st.get("fuel_ni") else "%d %%" % round(max(0.0, min(1.0, st.get("fuel", 0))) * 100),
                "doseg_d": (st.get("doseg_b") or "doseg") + " " + dos,
                "trip": (st.get("dnevni") or "dnevni") + " " + fmt(enot(st.get("trip", 0))) + " " + ed(),
                "tempC": "—" if st.get("temp_ni") else "%d °C" % round(40 + st.get("temp", 0) * 100),
                "doseg": "—" if st.get("fuel_ni") else "%d %s" % (round(enot(st.get("fuel", 0) * (st.get("tank") or REZERVOAR) / poraba * 100)), ed()),
                "info": st.get("info") or "",
                "volt_v": "—" if not st.get("volt") else fmt(st["volt"]) + " V",
                "zunaj_c": "—" if st.get("tOut") is None else "%d °C" % round(st["tOut"]),
                "odo_trip": ("%06d" % celi(st.get("odo", 0)))[-6:] + " " + ed() + " · " + (st.get("dnevni") or "dnevni") + " " + fmt(enot(st.get("trip", 0))) + " " + ed()}

    @staticmethod
    def vrednost(kljuc, st):
        """Celo število, ki ga pokaže digitalni del (None = ni podatka)."""
        if kljuc == "speed":
            return int(round(enot(st.get("speed", 0))))
        if kljuc == "rpm":
            return int(round(max(0.0, min(9.9, st.get("rpm", 0))) * 10) * 100)
        if kljuc == "tempC":
            return None if st.get("temp_ni") else int(round(40 + st.get("temp", 0) * 100))
        if kljuc == "doseg":
            return None if st.get("fuel_ni") else min(999, int(round(enot(st.get("fuel", 0) * (st.get("tank") or REZERVOAR) / (st.get("cons") or 9.6) * 100))))
        return 0

    def _napis_razmik(self, besedilo, f, barva, razmik=0.0, sij=None):
        """Besedilo z razmikom med znaki in sijem (text-shadow). Vrne (slika, odmik x do začetka besedila, osnovna črta)."""
        kl = (besedilo, id(f), barva, razmik, tuple(sij or ()))
        v = self._velike.get(kl)
        if v is None:
            if len(self._velike) > 60:
                self._velike.clear()
            rob = int(sij[0] * self.ky * 1.6) + 3 if sij else 2
            sir = [f.getlength(c) for c in besedilo]
            dol = sum(sir) + razmik * len(besedilo)
            vis = f.getbbox("0Hg")
            osn = f.getbbox("0")[3]
            m = Image.new("L", (int(dol) + 2 * rob + 2, vis[3] + 2 * rob), 0)
            d = ImageDraw.Draw(m)
            x = float(rob)
            if not razmik:                                      # brez razmika: cel niz naenkrat (pravilni presledki med pari črk)
                d.text((x, rob), besedilo, font=f, fill=255)
                dol = f.getlength(besedilo)
            for c, w_ in zip(besedilo if razmik else "", sir):
                d.text((x, rob), c, font=f, fill=255)
                x += w_ + razmik
            rgb = tuple(int(int(barva[i:i + 2], 16) * self.svetlost) for i in (1, 3, 5))
            im = Image.new("RGBA", m.size, rgb + (0,))
            if sij:
                a = m.filter(ImageFilter.GaussianBlur(sij[0] * self.ky / 2.0)).point(lambda p: int(p * sij[1]))
                im.putalpha(ImageChops.lighter(a, m))
            else:
                im.putalpha(m)
            v = self._velike[kl] = (im, rob, rob + osn, dol)
        return v

    def _osnova(self, st, zdaj_ms):
        utrip = int(zdaj_ms / 357) % 2 == 0
        luci = tuple(sorted(k for k, v in st.get("lamps", {}).items()
                            if v and k in self.lucka_kos and (k not in UTRIPA or utrip or st.get("test"))))
        odo = ("%06d" % celi(st.get("odo", 0)))[-6:]
        bes = self._bes = self._besedila(st)
        kl = (luci, odo, tuple(sorted(bes.items())), st.get("opomba") or "", st.get("alarm") or "", st.get("vrh") or "")
        if kl == getattr(self, "_osn_kl", None):
            return self._osn, False
        im = self.bg.copy()
        for k in luci:
            x, y, kos = self.lucka_kos[k]
            im.paste(kos, (x, y), kos)
        if self.odo:
            for i, c in enumerate(odo):
                im.paste(self.odo[i][int(c)], self.odo_xy[i])
        for z in self.napisi_t:
            b = bes.get(z["kljuc"])
            if b:
                t, ox, osn, dol = self._napis_razmik(b, z["f"], z["barva"], z.get("razmik", 0) * self.kx)
                lx = z["cx"] * self.kx - {"l": 0, "d": dol}.get(z.get("por"), dol / 2)
                im.paste(t, (int(round(lx)) - ox, int(round(z["by"] * self.ky)) - osn), t)
        self._trakovi(im, kl[3], kl[4], kl[5])
        self._osn, self._osn_kl = im, kl
        return im, True

    def _koti(self, st):
        out = []
        for i, z in enumerate(self.kaz):
            if z["vrsta"] == "skupina":
                zdaj = [self._stanje_dela(m, st) for m in z["clani"]]
                if z["prej"] is None or any(abs(a - b) >= .04 for a, b in zip(zdaj, z["prej"])):
                    z["prej"], z["st"] = zdaj, z["st"] + 1.0
                out.append((i, z, None, 0, 0, z["st"]))
            else:
                out.append((i, z, None, 0, 0, self._stanje_dela(z, st)))
        return out

    def _stanje_dela(self, z, st):
        if z["vrsta"] == "kazalec":
            tab = z["kot"].get("tabela")
            if tab:                                            # neenakomerna skala: kot po točkah (vrednost, kot), vmes linearno
                x = max(tab[0][0], min(tab[-1][0], st.get(z["kljuc"], 0) / z["deli"]))
                for (x0, k0), (x1, k1) in zip(tab, tab[1:]):
                    if x <= x1:
                        return k0 + (k1 - k0) * (x - x0) / ((x1 - x0) or 1)
                return tab[-1][1]
            v = max(0.0, min(z["kot"]["omeji"], st.get(z["kljuc"], 0) / z["deli"]))
            return z["kot"]["a0"] + v * z["kot"]["razpon"]
        if z["vrsta"] == "stolpci":
            return float(max(0, min(len(z["meje"]) - 1, int(round(st.get(z["kljuc"], 0) / z["deli"] * (len(z["meje"]) - 1))))))
        if z["vrsta"] == "lok":                                # delež 0..1 v korakih po 1/720; -1 = nič
            if st.get(z["kljuc"] + "_ni") or st.get(z["kljuc"], 0) < z.get("prag", 0):
                return -1.0
            return round(max(z.get("najmanj", 0.0), min(1.0, st.get(z["kljuc"], 0) / z["deli"])) * 720) / 7.2
        v = self.vrednost(z["kljuc"], st)
        return -1.0 if v is None else float(v)

    def _lok(self, kos, o, L, delez):
        """Odkrije del loka od začetnega kota do deleža (0..1)."""
        if delez <= 0:
            return
        a, b = L["a0"], L["a0"] + (L["a1"] - L["a0"]) * delez
        w, h = L["im"].size
        R = L.get("risan")
        if R:                                                   # lok z zaobljenima koncema, prelivom po višini in sijem (kot v brskalniku)
            sx, sy = (L["S"][0] - L["obm"][0]) * 2, (L["S"][1] - L["obm"][1]) * 2
            # Slika je lahko raztegnjena različno po širini in višini (zaslon Tovis): lok je takrat del elipse, ne kroga,
            # zato ga narišemo po točkah – drugače modra črta ne leži na loku iz ozadja in kaže napačno vrednost.
            rx, ry, pol = R["r"] * self.kx * 2, R["r"] * self.ky * 2, R["sirina"] * (self.kx + self.ky) / 2.0
            m = Image.new("L", (w * 2, h * 2), 0)
            d = ImageDraw.Draw(m)
            n = max(2, int(abs(b - a) * 2) + 1)
            tocke = [(sx + rx * math.cos(math.radians(a + (b - a) * i / n)), sy + ry * math.sin(math.radians(a + (b - a) * i / n))) for i in range(n + 1)]
            d.line(tocke, fill=255, width=max(1, int(round(pol * 2))), joint="curve")
            konca = [tocke[0], tocke[-1]]
            for x, y in konca:
                d.ellipse((x - pol, y - pol, x + pol, y + pol), fill=255)
            m = m.resize((w, h), Image.BILINEAR)
            ys, yz = konca[0][1] / 2, konca[1][1] / 2          # preliv teče od začetka loka (0) do konca (1)
            P = [(q[0], tuple(int(int(q[1][i:i + 2], 16) * self.svetlost) for i in (1, 3, 5))) for q in R["preliv"]]

            def barva(u):
                if u <= P[0][0]:
                    return P[0][1]
                for (u0, c0), (u1, c1) in zip(P, P[1:]):
                    if u <= u1:
                        f = (u - u0) / ((u1 - u0) or 1)
                        return tuple(int(c0[i] + (c1[i] - c0[i]) * f) for i in range(3))
                return P[-1][1]
            stolp = Image.new("RGB", (1, h))
            stolp.putdata([barva((y + .5 - ys) / ((yz - ys) or 1)) for y in range(h)])
            sij = tuple(int(int(R["sij"][1][i:i + 2], 16) * self.svetlost) for i in (1, 3, 5))
            kos.paste(sij, (L["obm"][0] - o[0], L["obm"][1] - o[1]), m.filter(ImageFilter.GaussianBlur(R["sij"][0] * self.kx / 2.0)))
            kos.paste(stolp.resize((w, h)), (L["obm"][0] - o[0], L["obm"][1] - o[1]), m)
            return
        m = Image.new("L", (w * 2, h * 2), 0)
        sx, sy, r = (L["S"][0] - L["obm"][0]) * 2, (L["S"][1] - L["obm"][1]) * 2, 4.0 * (self.w + self.h)
        if abs(self.kx - self.ky) > 1e-6:                        # raztegnjena slika: kot na sliki ni več enak kotu na krogu
            def razt(k):
                t = math.degrees(math.atan2(self.ky * math.sin(math.radians(k)), self.kx * math.cos(math.radians(k))))
                return t + 360.0 * round((k - t) / 360.0)
            a, b = razt(a), razt(b)
        ImageDraw.Draw(m).pieslice((sx - r, sy - r, sx + r, sy + r), min(a, b), max(a, b), fill=255)
        m = ImageChops.multiply(m.resize((w, h), Image.BILINEAR), L["im"].getchannel("A"))
        kos.paste(L["im"], (L["obm"][0] - o[0], L["obm"][1] - o[1]), m)

    def _merilnik(self, osnova, z, _pokrov, _cx, _cy, kot):
        if z["vrsta"] != "skupina":
            return self._del(osnova, z, kot, (0, 0))
        o = z["obm"]
        platno = osnova.crop(tuple(o))
        for m, v in zip(z["clani"], z["prej"]):
            x, y, k = self._del(platno, m, v, (o[0], o[1]))
            platno.paste(k, (x - o[0], y - o[1]))
        return o[0], o[1], platno

    def _del(self, osnova, z, kot, odm):
        """Izrez osnove v območju kazalca z narisanim kazalcem (zasuk + nagib v eni preslikavi) in pokrovčki."""
        o = z["obm"]
        kos = osnova.crop((o[0] - odm[0], o[1] - odm[1], o[2] - odm[0], o[3] - odm[1]))
        if z["vrsta"] == "lok":
            self._lok(kos, o, z, kot / 100.0)
            return o[0], o[1], kos
        if z["vrsta"] == "kazalec" and z.get("lok"):
            L = z["lok"]
            v = (kot - z["kot"]["a0"]) / z["kot"]["razpon"]
            if v * z["deli"] >= L.get("prag", 0):
                self._lok(kos, o, L, min(1.0, v))
        if z["vrsta"] == "stolpci":
            n = z["meje"][int(kot)]
            if n > 0:
                k = z["im"].crop((0, 0, n, z["im"].size[1]))
                kos.paste(k, (0, 0), k)
            return o[0], o[1], kos
        if z["vrsta"] == "celice":
            niz = ("-" if kot < 0 else str(int(kot))).rjust(len(z["okna"]))[-len(z["okna"]):]
            for i, c in enumerate(niz):
                k = z["kosi"][i].get(c)
                if k is not None:
                    kos.paste(k, (z["okna"][i][0] - o[0], z["okna"][i][1] - o[1]), k)
            return o[0], o[1], kos
        if z["vrsta"] == "stevilka":
            niz = "—" if kot < 0 else str(int(kot))
            t, ox, osn, dol = self._napis_razmik(niz, z["f"], z["barva"], z.get("razmik", 0) * self.kx, z.get("sij"))
            e = z.get("enota")
            if e:
                te, oxe, osne, dole = self._napis_razmik(e["b"], z["fe"], z["barva"], 0)
                x = z["cxp"] - (dol + e["dx"] * self.kx + dole) / 2
                kos.paste(te, (int(round(x + dol + e["dx"] * self.kx)) - oxe - o[0], int(round(z["byp"])) - osne - o[1]), te)
            else:
                x = z["cxp"] - {"l": 0, "d": dol}.get(z.get("por"), dol / 2)
            kos.paste(t, (int(round(x)) - ox - o[0], int(round(z["byp"])) - osn - o[1]), t)
            return o[0], o[1], kos
        fi = math.radians(kot - z["ref"])
        c, s_ = math.cos(fi), math.sin(fi)
        (cx, cy), (ox, oy) = z["C"], z["O"]
        Tr = lambda x, y: [[1, 0, x], [0, 1, y], [0, 0, 1]]
        plasti = [(z["im"], z["p"], (0, 0))]
        if z.get("senca"):
            plasti.insert(0, z["senca"])
        for im, (px_, py_), (dx, dy) in plasti:
            F = _m3(Tr(ox + dx, oy + dy), _m3(z["Pm"], _m3(Tr(cx - ox, cy - oy), _m3([[c, -s_, 0], [s_ * z["raz"], c * z["raz"], 0], [0, 0, 1]], Tr(-px_, -py_)))))
            w, h = im.size
            xs, ys = [], []
            for a, b in ((0, 0), (w, 0), (w, h), (0, h)):
                ww = F[2][0] * a + F[2][1] * b + F[2][2]
                xs.append((F[0][0] * a + F[0][1] * b + F[0][2]) / ww)
                ys.append((F[1][0] * a + F[1][1] * b + F[1][2]) / ww)
            bx0, by0 = max(o[0], int(math.floor(min(xs))) - 1), max(o[1], int(math.floor(min(ys))) - 1)
            bx1, by1 = min(o[2], int(math.ceil(max(xs))) + 1), min(o[3], int(math.ceil(max(ys))) + 1)
            if bx1 > bx0 and by1 > by0:
                Mi = _m3(_inv3(F), Tr(bx0, by0))
                n = Mi[2][2]
                k = im.transform((bx1 - bx0, by1 - by0), Image.PERSPECTIVE,
                                 (Mi[0][0] / n, Mi[0][1] / n, Mi[0][2] / n, Mi[1][0] / n, Mi[1][1] / n, Mi[1][2] / n, Mi[2][0] / n, Mi[2][1] / n), Image.BICUBIC)
                kos.paste(k, (bx0 - o[0], by0 - o[1]), k)
        for x, y, im in z["pokrovi"]:
            kos.paste(im, (x - o[0], y - o[1]), im)
        for t in z["napisi"]:                                  # napis v okencu nad kazalcem
            b = self._bes.get(t["kljuc"])
            if b:
                n_ = self._napis(b, t["f"], t["barva"])
                kos.paste(n_, (int(round(t["cx"] * self.kx - n_.size[0] / 2)) - o[0], int(round(t["by"] * self.ky - n_.baseline)) - o[1]), n_)
        return o[0], o[1], kos


NAV_TEMA = "original"      # navigacija je samo na temi Original 1991: med navigacijo števec začasno pokaže to temo, potem se vrne na izbrano


def tema_za(stanje):
    """Tema, ki naj bo na zaslonu: med navigacijo Original 1991, sicer izbrana tema."""
    return NAV_TEMA if stanje.stran == "nav" else stanje.nast["tema"]


def naredi_risarja(zw, zh, n, svetlost, tema, jezik="sl"):
    """Risar za izbrano temo; če paketa ni ali je pokvarjen, glavna retro podoba."""
    m = mapa_teme(tema) if tema else None                      # tudi glavna podoba ima paket (z globino); brez njega jo nariše Risar
    if m:
        try:
            return RisarTema(zw, zh, n, svetlost, m, jezik)
        except Exception as e:
            log("Teme", tema, "ni mogoče naložiti, uporabljam glavno podobo:", e)
    return Risar(zw, zh, n, svetlost)


MENI_S, MENI_DOLGO_S = 10.0, 30.0          # po toliko sekundah brez dotika se meni zapre (daljše pri vnosu števil in potrditvah)
MENI_VOZNJA = ("koren", "radio", "postaje", "glasnost")  # kar je v meniju dovoljeno med vožnjo


class Meni:
    """Meni na zaslonu, ki se upravlja samo z vrtljivim gumbom: držanje odpre / nazaj, vrtenje izbira, pritisk potrdi.
    Ukazi gredo po isti poti kot z daljinca (Stanje.ukaz), kilometri in umeritve pa mostu (pi_bridge.py -> merilnik.py)."""
    NAPAKE = {"vozi": "Med vožnjo ni dovoljeno", "ni meritve": "Ni meritve s tipala", "zaklenjeno": "Kilometri so že vneseni",
              "potrditev": "Kilometri so se vmes spremenili", "vrednost": "Napačna vrednost"}

    def __init__(self, s):
        self.s, self.pot, self.do, self.obv, self.obv_do = s, [], 0.0, "", 0.0
        self.meril, self.meril_t, self.caka, self.opoz = None, -1e9, None, set()

    def T(self, b):
        return tr(self.s.nast["lang"], b)

    @staticmethod
    def _odo(M):
        """Stanje števca, ki ga javlja most, v prikazani enoti."""
        return int(M.get("odoMi", int(M.get("odo", 0) * KM_MI))) if MILJE else int(M.get("odo", 0))

    # ----- odpiranje, zapiranje -----
    @property
    def odprt(self):
        return bool(self.pot)

    def zapri(self):
        self.pot, self.caka, self.obv_do = [], None, 0.0

    def odpri(self, t):
        self.pot, self.opoz, self.obv_do = [{"k": "koren", "i": 0}], self._opozorila(t), 0.0
        self._dotik(t)
        self._most(None)

    def _dotik(self, t):
        self.do = t + (MENI_DOLGO_S if self.pot and self.pot[-1]["k"] in ("res", "stevilo", "km") else MENI_S)

    def _opozorila(self, t):
        """Prižgane opozorilne lučke in opozorila brez številk: spremenjena vrednost (npr. temperatura) ni novo opozorilo."""
        return {re.sub(r"[\d.,−-]+", "", a) for a in self.s.alarmi_zdaj} | {k for k in OPOZ if self.s._luc(k, t)}

    def _nazaj(self):
        self.pot.pop()

    def _pod(self, k, **x):
        self.pot.append(dict({"k": k, "i": 0}, **x))

    def tik(self, t):
        """Vsak korak prikaza: samodejno zapiranje, speljevanje, novo opozorilo."""
        if not self.pot:
            return
        a = self._opozorila(t)
        if t >= self.do or a - self.opoz:          # novo opozorilo ima prednost pred menijem
            self.zapri()
            return
        self.opoz = a
        if self.s.vozi(t) and any(p["k"] not in MENI_VOZNJA for p in self.pot):
            self.pot = [{"k": "koren", "i": 0}]
            self._povej("Med vožnjo ni dovoljeno", t)
        if self.caka and t - self.caka[1] > 3.0:
            self.caka = None
            self._povej("Ni odgovora", t)

    def _povej(self, b, t):
        self.obv, self.obv_do = self.T(b), t + 3.0

    # ----- zveza z mostom (kilometri, umeritve) -----
    def _most(self, ukaz, arg=None, uspeh="Shranjeno", t=None):
        self.s.za_most.append({"meril": None if ukaz is None else {"cmd": ukaz, "arg": arg}})
        if ukaz is not None:
            self.caka = (ukaz, t, uspeh)

    def odgovor(self, v, t):
        if isinstance(v.get("stanje"), dict):
            self.meril, self.meril_t = v["stanje"], t
        if self.caka and v.get("cmd") == self.caka[0]:
            uspeh, self.caka = self.caka[2], None
            self._povej(uspeh if v.get("ok") is True else self.NAPAKE.get(v.get("kaj"), "Ni uspelo"), t)

    def _ukaz(self, cmd, arg, t):
        """Ukaz števcu; njegovo sporočilo pokaže tudi v meniju. Vrne True, če je treba podobo sestaviti znova."""
        s = self.s
        prej, s.sporocilo = s.sporocilo, None
        r = s.ukaz(cmd, arg, t)
        if s.sporocilo is None:
            s.sporocilo = prej
        else:
            self.obv, self.obv_do = s.sporocilo, t + 3.0
        return r

    # ----- vsebina: (besedilo, vrednost, dejanje(t)) -----
    def vrstice(self, t):
        s, T, N, p = self.s, self.T, self.s.nast, self.pot[-1]
        k, M = p["k"], self.meril or {}
        dane = lambda v: T("vklopljeno") if v else T("izklopljeno")
        pod = lambda kl, **x: (lambda t: self._pod(kl, **x))
        nazaj = (T("Zapri") if len(self.pot) == 1 else T("Nazaj"), "", lambda t: self._nazaj())
        pre = lambda i: (lambda t: self._ukaz(i, not N[i], t))
        most = lambda vpr, *a: pod("res", naslov=vpr, fn=lambda t: self._most(*a, t=t))
        glasnost = (T("Glasnost"), "%d %%" % s.radio.glasnost, pod("glasnost"))
        if k == "koren":
            r = [glasnost, (T("Radio"), s.radio.ime() if s.radio.on else T("izklopljeno"), pod("radio")), (T("Nočni način"), dane(N["night"]), pre("night"))]
            if s.vozi(t):
                return r + [nazaj]

            def kamera(t):
                self.zapri()
                return s.ukaz("page", "drive" if s.stran == "cam" else "cam", t)
            ime = next((i for x, i in TEME if x == N["tema"]), "")
            return r + [(T("Tema"), T(ime), pod("tema")), (T("Kamera"), "", kamera),
                        (T("Dnevni kilometri na 0"), fmt(enot(M["trip"])) + " " + ed() if "trip" in M else "", most("Dnevni kilometri na 0", "trip0", None, "Dnevni kilometri so na 0")),
                        (T("Servis opravljen"), "", pod("servis")), (T("Varovanje"), dane(N["sentry"]), pre("sentry")),
                        (T("Glasovna opozorila"), dane(N["voice"]), pre("voice")), (T("Samodejna kamera"), dane(N["auto"]), pre("auto")),
                        (T("Samodejni zemljevid"), dane(N["zemauto"]), pre("zemauto")),
                        (T("Jezik"), next(x[2] for x in JEZIKI if x[0] == N["lang"]), pod("jezik")),
                        (T("Enote"), "mi · mph" if N["enota"] == "mi" else "km · km/h", lambda t: self._ukaz("unit", "km" if N["enota"] == "mi" else "mi", t)),
                        (T("Umerjanje"), "", pod("umeri")), nazaj]
        if k == "radio":
            R = s.radio
            return [(T("Ustavi") if R.on else T("Predvajaj"), R.ime(), lambda t: self._ukaz("radio", "stop" if R.on else "play", t)),
                    glasnost, (T("Naslednja postaja"), "", lambda t: self._ukaz("radio", "next", t)),
                    (T("Vse postaje"), "%d" % len(R.postaje), pod("postaje", i=R.i)), nazaj]
        if k == "postaje":
            R = s.radio
            return [(x["n"], "●" if R.on and i == R.i else "", (lambda i: lambda t: self._ukaz("radio", i, t))(i)) for i, x in enumerate(R.postaje)] + [nazaj]
        if k == "tema":
            return [(T(ime), "●" if x == N["tema"] else "", (lambda x: lambda t: self._ukaz("theme", x, t))(x)) for x, ime in TEME if x == "retroskin" or mapa_teme(x)] + [nazaj]
        if k == "jezik":
            return [(ime, "●" if x == N["lang"] else "", lambda t, x=x: self._ukaz("lang", x, t)) for x, _, ime in JEZIKI] + [nazaj]
        if k == "servis":
            def zabelezi(i):
                def f(t):
                    if not s.svez("odo", t, 5.0):
                        return self._povej("Ni podatka o kilometrih", t)
                    return self._ukaz("service", i, t)
                return f
            r = []
            for i, ime, razmik in SERV:
                se = N["servis"][i] + razmik - s.S["odo"] if i in N["servis"] and s.svez("odo", t, 5.0) else None
                r.append((T(ime), "" if se is None else T("ZAMUJEN") if se < 0 else "%s %d %s" % (T("čez"), enot(se), ed()), pod("res", naslov=ime, fn=zabelezi(i))))
            return r + [nazaj]
        if k == "umeri":
            if not self.meril:
                return [(T("Ni povezave z mostom"), "", lambda t: self._most(None)), nazaj]
            stanje = self._odo(M)
            km = [int(c) for c in "%07d" % min(9999999, stanje)]
            shrani_t = lambda v, t: self._most("tempcal", v, t=t)
            shrani_r = lambda v, t: self._most("tank", v, t=t)
            return [(T("Kilometri"), "%d %s" % (stanje, ed()), pod("km", st=km)),
                    (T("Gorivo"), "" if M.get("gorivo") is None else "%d %%" % round(M["gorivo"] * 100), pod("gorivo")),
                    (T("Temperatura motorja"), "—" if M.get("temp") is None else "%d °C" % M["temp"],
                     pod("stevilo", naslov="Prava temperatura", v=min(130, max(40, M.get("temp") or 80)), mn=40, mx=130, enota="°C", fn=shrani_t)),
                    (T("Rezervoar"), "%d l" % M["rezervoar"] if M.get("rezervoar") else "—",
                     pod("stevilo", naslov="Rezervoar", v=int(min(300, max(20, M.get("rezervoar") or REZERVOAR))), mn=20, mx=300, enota="l", fn=shrani_r)),
                    (T("Hitrost samo iz GPS"), dane(M.get("samoGps")), lambda t: self._most("gpsonly", not M.get("samoGps"), t=t)),
                    (T("Izbriši umeritev"), "", pod("brisi")), nazaj]
        if k == "gorivo":
            return [(T("Rezervoar je poln"), "", most("Rezervoar je poln", "fuelcal", "full")), (T("Rezervoar je na pol"), "", most("Rezervoar je na pol", "fuelcal", "half")),
                    (T("Lučka rezerve se je prižgala"), "", most("Lučka rezerve se je prižgala", "fuelcal", "res")), nazaj]
        if k == "brisi":
            return [(T(b), "", most(v, "calreset", a, "Umeritev izbrisana")) for b, v, a in
                    (("Gorivo", "Izbriši: gorivo", "fuel"), ("Temperatura motorja", "Izbriši: temperatura", "temp"), ("Hitrost", "Izbriši: hitrost", "speed"))] + [nazaj]
        if k == "res":
            def da(t):
                fn = p["fn"]
                self.pot = self.pot[:-p.get("nazaj", 1)]
                return fn(t)
            return [(T("Ne"), "", lambda t: self._nazaj()), (T("Da"), "", da)]
        return []

    # ----- gumb -----
    def gumb(self, arg, t):
        """Vrne True, če je treba podobo sestaviti znova (tema, dan/noč, jezik)."""
        if arg not in (1, -1, "press", "hold") or isinstance(arg, bool):
            return False
        p, r = self.pot[-1], False
        if arg == "hold":
            self._nazaj()
        elif p["k"] == "glasnost":
            if arg == "press":
                self._nazaj()
            else:
                r = self._ukaz("volume", min(100, max(0, self.s.radio.glasnost + 5 * arg)), t)
        elif p["k"] == "stevilo":
            if arg == "press":
                self._nazaj()
                p["fn"](p["v"], t)
            else:
                p["v"] = min(p["mx"], max(p["mn"], p["v"] + arg))
        elif p["k"] == "km":
            if arg != "press":
                p["st"][p["i"]] = (p["st"][p["i"]] + arg) % 10
            elif p["i"] < len(p["st"]) - 1:
                p["i"] += 1
            else:
                novo = int("".join(map(str, p["st"])))

                def shrani(t):
                    M = self.meril or {}
                    if M.get("vnesen"):
                        self._most("odofix", dict({"zdaj": self._odo(M), "novo": novo}, **({"enota": "mi"} if MILJE else {})), t=t)
                    else:
                        self._most("odoset", {"mi": novo} if MILJE else novo, t=t)
                self._pod("res", naslov="%d %s" % (novo, ed()), fn=shrani, nazaj=2)
        else:
            v = self.vrstice(t)
            p["i"] = min(p["i"], len(v) - 1)
            if arg == "press":
                r = bool(v[p["i"]][2](t))
            else:
                p["i"] = min(len(v) - 1, max(0, p["i"] + arg))
        self._dotik(t)
        return r

    NASLOVI = {"koren": "MENI", "radio": "RADIO", "postaje": "RADIO", "tema": "TEMA", "jezik": "JEZIK", "servis": "SERVIS OPRAVLJEN", "umeri": "UMERJANJE",
               "gorivo": "GORIVO", "brisi": "IZBRIŠI UMERITEV", "km": "KILOMETRI", "glasnost": "GLASNOST"}

    def podatki(self, t):
        """Slovar za izris ali None, ko je meni zaprt."""
        if not self.pot:
            return None
        p, s = self.pot[-1], self.s
        o = {"naslov": self.T("Res?") + "  " + self.T(p["naslov"]) if p["k"] == "res" else self.T(p["naslov"]) if p["k"] == "stevilo" else self.T(self.NASLOVI[p["k"]]),
             "hitrost": "%d %s" % (round(enot(s.D["speed"])), eh()) if s.vozi(t) else "", "obv": self.obv if t < self.obv_do else "",
             "noga": self.T("vrti: izbira  ·  pritisni: potrdi  ·  drži: nazaj")}
        if p["k"] == "glasnost":
            o["stevilo"], o["delez"] = "%d %%" % s.radio.glasnost, s.radio.glasnost / 100.0
        elif p["k"] == "stevilo":
            o["stevilo"] = "%d %s" % (p["v"], p["enota"])
        elif p["k"] == "km":
            o["km"], o["i"] = list(p["st"]), p["i"]
        else:
            v = self.vrstice(t)
            p["i"] = min(p["i"], len(v) - 1)
            o["vrstice"], o["i"] = [(a, b) for a, b, _ in v], p["i"]
        return o


class MeniOkno:
    """Nariše meni čez podobo števca (enako pri vseh temah). Lučke ob robu ostanejo vidne; hitrost med vožnjo je tudi v meniju."""
    X0, X1, Y0, Y1, VRST = .405, .705, .02, .81, 5       # konča se nad vrstico lučk (Avtodom, Vodoravni lok, Globina)

    def __init__(self):
        self.kljuc, self.im, self.pis = None, None, {}

    def _pis(self, v):
        v = max(8, int(round(v)))
        if v not in self.pis:
            self.pis[v] = pisava(v)
        return self.pis[v]

    def slika(self, m, w, h, sv):
        W, H = max(60, int((self.X1 - self.X0) * w)), max(40, int((self.Y1 - self.Y0) * h))
        B = lambda r, g, b: (int(r * sv), int(g * sv), int(b * sv))
        im = Image.new("RGB", (W, H), B(12, 15, 19))
        d = ImageDraw.Draw(im)
        rob, e = max(4, int(W * .03)), H / 7.9
        debel = max(2, int(H * .005))
        d.rectangle((0, 0, W - 1, H - 1), outline=B(255, 173, 69), width=debel)

        def bes(x, y, b, f, barva, najv, desno=False):
            while b and d.textlength(b, font=f) > najv:
                b = b[:-2].rstrip() + "…" if len(b) > 2 else ""
            sir = d.textlength(b, font=f)
            d.text((x - sir if desno else x, y), b, font=f, fill=barva, anchor="lm")
            return sir
        y = e * .75
        hs = bes(W - rob, y, m["hitrost"], self._pis(e * .62), B(255, 255, 255), W * .4, True) if m["hitrost"] else 0
        bes(rob, y, m["naslov"], self._pis(e * .56), B(255, 173, 69), W - 3 * rob - hs)
        d.line((rob, int(e * 1.35), W - rob, int(e * 1.35)), fill=B(120, 84, 38), width=debel)
        f, fv = self._pis(e * .56), self._pis(e * .46)
        if "stevilo" in m:
            b = m["stevilo"]
            d.text((W / 2, H * .5), b, font=self._pis(e * 1.7), fill=B(255, 255, 255), anchor="mm")
            if "delez" in m:
                d.rectangle((rob * 2, H * .7, W - rob * 2, H * .74), fill=B(40, 46, 53))
                if m["delez"] > 0:
                    d.rectangle((rob * 2, H * .7, rob * 2 + (W - rob * 4) * m["delez"], H * .74), fill=B(255, 173, 69))
        elif "km" in m:
            n = len(m["km"])
            sk = (W - 2 * rob) / n
            for i, c in enumerate(m["km"]):
                x = rob + i * sk
                iz = i == m["i"]
                d.rectangle((x + 2, H * .36, x + sk - 2, H * .64), fill=B(255, 173, 69) if iz else B(30, 35, 41))
                d.text((x + sk / 2, H * .5), str(c), font=self._pis(min(e * 1.5, sk * 1.3)), fill=B(10, 12, 14) if iz else B(235, 235, 235), anchor="mm")
        else:
            v, i = m["vrstice"], m["i"]
            od = max(0, min(i - self.VRST // 2, len(v) - self.VRST))
            for j, (a, b) in enumerate(v[od:od + self.VRST]):
                yy = e * 1.5 + j * e * 1.05
                iz = od + j == i
                if iz:
                    d.rectangle((rob // 2, yy, W - rob * 1.3, yy + e), fill=B(255, 173, 69))
                bv = bes(W - rob * 1.9, yy + e / 2, b, fv, B(40, 28, 10) if iz else B(150, 160, 170), W * .42, True) if b else 0
                bes(rob, yy + e / 2, a, f, B(10, 12, 14) if iz else B(235, 235, 235), W - rob * 3.4 - bv)
            if len(v) > self.VRST:                             # drsnik na desni
                vis = e * 1.05 * self.VRST
                y0 = e * 1.5 + vis * od / len(v)
                d.rectangle((W - rob * .8, y0, W - rob * .5, y0 + vis * self.VRST / len(v)), fill=B(120, 84, 38))
        if m["obv"]:
            bes(rob, H - e * .5, m["obv"], self._pis(e * .46), B(255, 214, 120), W - 2 * rob)
        else:
            bes(rob, H - e * .5, m["noga"], self._pis(e * .36), B(130, 138, 146), W - 2 * rob)
        return im

    def cez(self, kosi, m, w, h, sv):
        """Koščkom slike doda meni: kar je pod njim, prekrije že pred izpisom na zaslon (brez utripanja)."""
        if not m:
            self.kljuc = None
            return kosi
        kl = (repr(m), w, h, sv)
        nov = kl != self.kljuc
        if nov:
            self.kljuc, self.im = kl, self.slika(m, w, h, sv)
        mx, my, (mw, mh) = int(self.X0 * w), int(self.Y0 * h), self.im.size
        izid = []
        for x, y, im in kosi:
            iw, ih = im.size
            if x < mx + mw and x + iw > mx and y < my + mh and y + ih > my:
                if x >= mx and y >= my and x + iw <= mx + mw and y + ih <= my + mh:
                    continue                                   # v celoti pod menijem
                im = im.copy()
                im.paste(self.im, (mx - x, my - y))
            izid.append((x, y, im))
        return izid + [(mx, my, self.im)] if nov else izid


class Stanje:
    def __init__(self, nast=None):
        self.S = {"speed": 0.0, "rpm": 0.0, "fuel": 0.0, "temp": 0.0, "volt": 0.0, "odo": 0.0, "trip": 0.0, "cons": 9.6}
        self.O = {}                              # sestavljeni podatki: house, water, cool, tpms, gps
        self.D = {"speed": 0.0, "rpm": 0.0, "fuel": 0.0, "temp": 0.0}
        self.V = {"speed": 0.0, "rpm": 0.0}
        self.lamps, self.cas = {}, {}
        self.zadnji_esp = 0.0
        self.prvi = True
        self.z = threading.Lock()
        self.nast = nast or AppNast(os.path.join("/tmp", "hymer-app-%d" % os.getpid()))
        self.ukazi = []                          # ukazi z daljinca, ki čakajo na glavno zanko
        self.sonce_noc = None                    # zadnje stanje po soncu (None: še ni lege z GPS-a)
        self.sv_caka = None                      # čas zadnjega zasuka gumba: podoba se z novo svetlostjo sestavi, ko se gumb umiri
        self.daljinec, self.daljinec_viden, self.daljinec_t = None, False, None
        self._zem_odprt, self._zem_od, self._zem_stoji = False, None, None
        self.zagon_t = None                      # čas zahtevanega zagonskega preizkusa
        self.sporocilo, self.sporocilo_do = "", 0.0
        self.stran = "drive"
        self.zavrnjen = ""
        self.pot = {"sek": 0.0, "gorivo0": None, "odo0": None, "gorivo_prej": None, "odo_start": None, "max": 0.0}
        self.zgod = Zgodovina(os.path.dirname(self.nast.pot))
        self.ep = {"temp": [], "tp": [], "boostMax": 0.0, "nizkaV": 0.0, "tekel": False}
        self.lucka_prej, self.alarm_prej, self.alarm_t, self.alarmi_zdaj, self.delni = {}, "", 0.0, [], ""
        self.dnevnik = []                        # dogodki te vožnje (stran SERVIS)
        self.govor = povej_glasno
        self.radio = Radio(os.path.dirname(self.nast.pot), self.nast["radioI"])
        self.radio.glasno(self.nast["glasn"])
        GLASNOST[0] = self.radio.glasnost
        self.stoji_od, self.varuje, self.varovanje_t = 0.0, False, -1e9
        self.smer = str(nastavitve().get("smer", "") or "")
        self.obvesti = poslji_obvestilo
        self.nav, self.koda_smer, self._nav_k = Navigacija(), "", (None, None)
        self.kamera, self.kam_samodejno, self.kam_prej, self.kam_pogled, self.kam_napaka = Kamera(nastavitve().get("kamera", 0)), False, "drive", "ZADAJ", ""
        self.posod = None                        # Posodobitev (nastavi jo tek_zaslon)
        self.posod_javljeno = ""
        self.za_most, self.meni = [], Meni(self)  # sporočila mostu (kilometri, umeritve) in meni z vrtljivim gumbom

    # ----- kamera (enako kot v3tick v index.html: vzvratna ali smernik pod 10 km/h) -----
    def _kamera(self, t):
        S, sv = self.S, self.svez
        vzvratna = S.get("reverse") is True and sv("reverse", t)
        levo, desno = sv("left", t) and S.get("left") is True, sv("right", t) and S.get("right") is True
        # oba hkrati = vse štiri utripalke ali vozilo z eno samo lučko za smernike (stran ni znana): kamere ne odpiramo
        stran = "" if levo and desno else "LEVO" if levo else "DESNO" if desno else ""
        sprozi = vzvratna or bool(stran and sv("speed", t) and S["speed"] < 10)
        if not self.nast["auto"] and self.kam_samodejno:
            self.kam_samodejno, self.stran = False, self.kam_prej
        if self.nast["auto"] and sprozi and not self.kam_samodejno and self.stran != "cam":
            self.kam_prej, self.kam_samodejno, self.stran = self.stran, True, "cam"
        elif self.kam_samodejno and not sprozi:
            self.kam_samodejno, self.stran = False, self.kam_prej
        if self.stran == "cam" and sprozi:
            self.kam_pogled = "ZADAJ" if vzvratna else stran
        self.kamera.vklopi(self.stran == "cam")
        if self.stran == "cam":
            _, _, nap = self.kamera.stanje(t)
            if nap and nap != "NI VIDEA" and nap != self.kam_napaka:
                self.zgod.dodaj(tr(self.nast["lang"], "Izguba video signala"), S["odo"], t)
            self.kam_napaka = nap

    def _kam_stran(self, t, zivo):
        J, S = self.nast["lang"], self.S
        T = lambda b: tr(J, b)
        slika, n, nap = self.kamera.stanje(t)
        raz = "%d cm" % round(S["rearDistance"]) if self.svez("rearDistance", t) and "rearDistance" in S else "—"
        return {"cam": {"n": n, "napaka": T(nap) if nap else "", "pogled": T(self.kam_pogled), "zadaj": self.kam_pogled == "ZADAJ",
                        "hitrost": "%d %s" % (round(enot(self.D["speed"])), eh()) if zivo else "—", "prestava": "R" if S.get("reverse") is True and self.svez("reverse", t) else "—",
                        "razdalja": raz, "blizu": self.svez("rearDistance", t) and S.get("rearDistance", 999) < 50,
                        "video": (T(nap) if nap else "USB · " + T("slika sveža")),
                        "pomoc": T("USB zajemnik ni priklopljen ali manjka python3-opencv") if nap == "NI VIDEA" else T("Vodila so približna – niso umerjena na kamero."),
                        "raz_cm": round(S["rearDistance"]) if self.svez("rearDistance", t) and "rearDistance" in S else None,
                        "bes": {"naslov": T("KAMERA"), "ovira": T("Zadnja ovira"), "prestava": T("Prestava"), "video": T("Video"),
                                "ptica": T("360° · ptičja perspektiva"), "izbrana": T("Izbrana kamera"), "manever": T("Manevriranje"),
                                "avm": T("360° sestavljeno sliko priključi prek AVM video izhoda"), "risba": T("risba – razdalja s tipala zadaj")}},
                "_slika": slika}


    # ----- navigacija -----
    def dogodek_nav(self, zacetek, ime, t):
        J = self.nast["lang"]
        with self.z:
            if zacetek:
                self.stran = "nav"
                self.povej(tr(J, "Pot iz Smeri") + ": " + (ime or tr(J, "Cilj")), t, 4.0)
            else:
                if self.stran == "nav":
                    self.stran = "drive"
                self.povej(tr(J, "Navigacija končana"), t, 4.0)

    def _daljinec_tu(self):
        self.daljinec_viden = True
        if not self.nast["daljinec_ok"]:
            self.nast.nastavi("daljinec_ok", True)

    def dogodek_seznanitve(self, t):
        J = self.nast["lang"]
        with self.z:
            self.zgod.dodaj(tr(J, "Telefon povezan s števcem") + " (Smer)", self.S["odo"], t)
            self.povej(tr(J, "Telefon povezan s števcem"), t, 4.0)

    def _nav_stran(self, t, zivo):
        """Stran NAVIGACIJA: hitrost ostane vidna, ker so merilniki skriti."""
        J, S, D = self.nast["lang"], self.S, self.D
        T = lambda b: tr(J, b)
        g = self.O.get("gps") if self.svez("gps", t, 3.0) else None
        d = self.nav.podatki(t, D["speed"], g is not None, T)
        lucke = [tr(J, OPOZ[k]) for k in OPOZ if self._luc(k, t)]
        return {"nav": d, "naslov": T("NAVIGACIJA"), "hitrost": int(round(enot(D["speed"]))) if zivo else None,
                "zem": (_ZEM[0].verzija, bool(_ZEM[0].v_vrsti), 0 if _ZEM[0].stanje == "ok" else int(t / 3)) if _ZEM and _ZEM[0] else 0,   # nova ploščica -> nova slika; dokler zemljevida ni, nov poskus vsake 3 s (tudi ko vozilo stoji)
                "gorivo": "%d %%" % round(D["fuel"] * 100) if self.svez("fuel", t, 5.0) else "—",
                "temp": "%d °C" % round(40 + D["temp"] * 100) if self.svez("temp", t, 5.0) else "—", "lucke": lucke,
                "bes": {k: T(b) for k, b in (("nipoti", "Ni poti"), ("poslji", "Pot pošlji iz aplikacije Smer na telefonu."), ("prihod", "Prihod"),
                                             ("radar", "Radar"), ("izven", "IZVEN POTI"), ("ocena", "ni signala GPS – lega je ocena"),
                                             ("brez", "ni zemljevida (ni povezave)"), ("nalagam", "nalagam zemljevid"), ("cez", "čez "))}}

    def cas_za_posodobitev(self, t):
        """True, ko je nova različica pripravljena in avtodom stoji vsaj 30 s na strani števca."""
        P = self.posod
        if P is None or not P.pripravljena:
            return False
        J = self.nast["lang"]
        if self.posod_javljeno != P.pripravljena:
            self.posod_javljeno = P.pripravljena
            b = tr(J, "Nova različica števca") + " " + P.pripravljena
            self.zgod.dodaj(b, self.S["odo"], t)
            self.povej(b + " – " + tr(J, "namestila se bo, ko bo avtodom parkiran"), t, 6.0)
        zivo = bool(self.zadnji_esp) and t - self.zadnji_esp < 3.0
        stoji = (self.stoji_od and t - self.stoji_od >= 30) or not zivo
        return bool(stoji and self.stran == "drive" and t >= self.sporocilo_do)

    # ----- varovanje ob parkiranju (enako kot sentryTick v index.html) -----
    def _dogodek_varovanja(self, besedilo, t):
        if t - self.varovanje_t < 60:
            return False
        self.varovanje_t = t
        J = self.nast["lang"]
        b = tr(J, "Varovanje") + ": " + tr(J, besedilo)
        self.zgod.dodaj(b, self.S["odo"], t)
        self.dnevnik.insert(0, time.strftime("%H:%M:%S", time.localtime(t)) + " " + b)
        poslano = self.obvesti(self.smer, self.nast["ckey"], tr(J, besedilo))
        self.povej(b + ("" if poslano else " – " + tr(J, "telefon ni povezan (Smer)")), t, 5.0)
        if self.nast["voice"]:
            self.govor(b, J)
        return True

    def _varovanje(self, t):
        S, sv = self.S, self.svez
        if sv("speed", t) and S["speed"] < 1:
            self.stoji_od = self.stoji_od or t
        else:
            self.stoji_od = 0.0
        self.varuje = bool(self.nast["sentry"] and sv("engine", t) and S.get("engine") is False and sv("handbrake", t)
                           and S.get("handbrake") is True and self.stoji_od and t - self.stoji_od >= 10)
        if self.varuje and S.get("motion") is True and sv("motion", t):
            S["motion"] = False
            self._dogodek_varovanja("zaznano gibanje ob avtodomu", t)

    # ----- opozorila (enaka pravila kot v index.html: v3tick + engineAlerts) -----
    def _luc(self, k, t):
        return self.lamps.get(k) is True and self.svez("lamp:" + k, t)

    def _alarmi(self, t):
        S, O, J, sv, ep = self.S, self.O, self.nast["lang"], self.svez, self.ep
        out = []
        tece = sv("engine", t) and S.get("engine") is True
        if tece and not ep["tekel"]:
            ep.update(temp=[], tp=[], boostMax=0.0, nizkaV=0.0)
        ep["tekel"] = tece
        # Tlak olja: samo rdeča lučka, brez napisa čez števec (odločitev 18. 12.: lučka zadošča vedno, tako kot pri originalnem števcu).
        if self._luc("temp", t):
            out.append(tr(J, "PREGREVANJE – varno ustavite"))
        for k, b in (("door", "Odprta bivalna vrata"), ("step", "Izvlečena stopnica"), ("mains", "Priklopljen kabel 230 V")):
            if sv(k, t) and S.get(k) is True:
                out.append(tr(J, b))
        # K1/4 je po tovarniški shemi lučka »voda v filtru goriva« (06371), ne nivo hladilne tekočine (popravek 19. 12.)
        if self._luc("voda", t):
            out.append(tr(J, "VODA V FILTRU GORIVA – izpustite vodo iz filtra"))
        c = O.get("cool")
        if sv("cool", t) and c:
            if c.get("lvl") == 0:
                out.append(tr(J, "NIZEK NIVO HLADILNE TEKOČINE – takoj ustavite"))
            if c.get("h", 0) > MEJE["headMax"]:
                out.append("%s %d °C – %s" % (tr(J, "GLAVA MOTORJA"), round(c["h"]), tr(J, "zmanjšajte obremenitev")))
            for i in (1, 2):
                if c.get("f%d" % i) == 1 and c.get("fu%d" % i) == 0:
                    out.append("%s %d – %s" % (tr(J, "VAROVALKA VENTILATORJA"), i, tr(J, "ventilator nima napajanja")))
            if c.get("ok") == 1 and not self.nast["hlajenje"]:
                self.nast.nastavi("hlajenje", True)          # krmilnik ventilatorjev je vgrajen (zapomni si za vedno)
            if tece and c.get("ok") == 0 and self.nast["hlajenje"]:   # kdor krmilnika nima (plošča V1), opozorila ne dobi
                out.append(tr(J, "Krmilnik ventilatorjev ne odgovarja – deluje samo originalno termostikalo"))
        if tece and sv("egt", t) and S["egt"] > MEJE["egtMax"]:
            out.append("EGT %d °C – %s" % (round(S["egt"]), tr(J, "zmanjšajte obremenitev")))
        if tece and sv("oilPressure", t) and sv("rpm", t):
            meja = MEJE["oilIdle"] if S["rpm"] < 1.2 else MEJE["oilHi"]
            if S["oilPressure"] < meja:
                out.append("%s %s bar %s %s bar" % (tr(J, "TLAK OLJA"), fmt(S["oilPressure"]), tr(J, "pod mejo"), fmt(meja)))
        if sv("temp", t):
            st = 40 + S["temp"] * 100
            h = ep["temp"]
            h.append((t, st))
            while h and t - h[0][0] > 15:
                h.pop(0)
            if len(h) > 4 and t - h[0][0] > 8:
                r = (st - h[0][1]) / (t - h[0][0])
                if r > MEJE["riseMax"] and st > 70:
                    out.append("%s (%s °C/min)" % (tr(J, "TEMPERATURA HITRO NARAŠČA"), fmt(r * 60, 0)))
        if tece and sv("volt", t) and sv("rpm", t) and S["rpm"] > 1.2 and S["volt"] < MEJE["voltMin"]:
            ep["nizkaV"] = ep["nizkaV"] or t
            if t - ep["nizkaV"] > 15:
                out.append("%s (%s V)" % (tr(J, "ALTERNATOR NE POLNI"), fmt(S["volt"])))
        else:
            ep["nizkaV"] = 0.0
        if sv("tpms", t) and "tpms" in O:
            tp = ep["tp"]
            tp.append((t, list(O["tpms"])))
            while tp and t - tp[0][0] > 60:
                tp.pop(0)
            for i, ime in enumerate(("SL", "SD", "ZL", "ZD")):
                if tp[0][1][i] - O["tpms"][i] >= .3:
                    out.append("%s %s (%s bar)" % (tr(J, "HITRO PADA TLAK – pnevmatika"), ime, fmt(O["tpms"][i])))
        if sv("boost", t) and S["boost"] > ep["boostMax"]:
            ep["boostMax"] = S["boost"]
        if sv("piTemp", t) and S["piTemp"] > 80:
            out.append("%s (%d °C)" % (tr(J, "Raspberry Pi se pregreva"), round(S["piTemp"])))
        return out

    def _opozorila(self, t, zivo, bt):
        """Osveži seznam opozoril (5x na sekundo), zgodovino, dnevnik in glas."""
        if t - self.alarm_t < .2:
            return
        self.alarm_t = t
        J = self.nast["lang"]
        self.alarmi_zdaj = self._alarmi(t) if zivo else []
        manjka = [tr(J, b) for k, b in (("temp", "temperatura"), ("fuel", "gorivo")) if zivo and not self.svez(k, t)]
        self.delni = (tr(J, "NI PODATKA") + ": " + ", ".join(manjka) + " – " + tr(J, "preveri tipalo")) if manjka else ""
        besedilo = " · ".join(self.alarmi_zdaj)
        if besedilo != self.alarm_prej:
            if besedilo:
                self.dnevnik.insert(0, time.strftime("%H:%M:%S", time.localtime(t)) + " " + besedilo)
                del self.dnevnik[300:]
                if self.nast["voice"]:
                    self.govor(besedilo, J)
            self.alarm_prej = besedilo
        for k, ime in OPOZ.items():                      # zgodovina: lučka se prižge med tekom motorja
            on = self._luc(k, t)
            if on and not self.lucka_prej.get(k) and bt >= 6 and self.S.get("engine") is True:
                self.zgod.dodaj(tr(J, "Opozorilo") + ": " + ime, self.S["odo"], t)
            self.lucka_prej[k] = on

    # ----- sprejem -----
    def sprejmi(self, o, t=None):
        """Paket z mostu. Neznane ali napačne vrednosti preskoči (enaka stroga preverba kot v brskalniku)."""
        if not isinstance(o, dict):
            return
        t = time.time() if t is None else t
        st = lambda v: not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)
        ble = o.get("ble") is True                  # Bluetooth tipala (Victron, Mopeka) niso znak, da ESP32 živi
        with self.z:
            esp = False
            for k, v in o.items():
                if k in NUMR:
                    if not st(v) or not NUMR[k][0] <= v <= NUMR[k][1]:
                        continue
                    if k == "tOut":                      # zunanja temperatura: kaže se po pravilih v _zunanja (toplota motorja)
                        self._t_zun = float(v)
                    else:
                        self.S[k] = float(v)
                elif k in BOOLK:
                    if not isinstance(v, bool):
                        continue
                    self.S[k] = v
                elif k == "lamps" and isinstance(v, dict):
                    for i, on in v.items():
                        if i == "nivo":      # starejši program ESP32 pošilja lučko K1/4 še pod starim imenom
                            i = "voda"
                        if i in LUCKE and isinstance(on, bool):
                            self.lamps[i] = on
                            self.cas["lamp:" + i] = t
                elif k in OBJR and isinstance(v, dict):
                    if not all(i in OBJR[k] and st(x) and OBJR[k][i][0] <= x <= OBJR[k][i][1] for i, x in v.items()):
                        continue
                    self.O[k] = dict(v) if k == "gps" else dict(self.O.get(k, {}), **v)
                elif k == "tpms":
                    if not (isinstance(v, list) and len(v) == 4 and all(st(x) and 0 <= x <= 10 for x in v)):
                        continue
                    self.O[k] = list(v)
                elif k == "remote" and isinstance(v, dict) and isinstance(v.get("cmd"), str):
                    self.ukazi.append((v["cmd"], v.get("arg")))
                    self._daljinec_tu()
                    continue
                elif k == "izklop":                # most odšteva do izklopa po odvzemu kontakta
                    if st(v) and 0 <= v <= 3600:
                        J = self.nast["lang"]
                        self.povej("%s %d s – %s" % (tr(J, "Izklop čez"), int(v), tr(J, "pritisni gumb, če ostaneš")), t, 1.6)
                    continue
                elif k == "remoteInfo" and isinstance(v, dict):
                    self.daljinec = {i: str(v.get(i, "")) for i in ("pin", "url", "host")}
                    self.daljinec_t = self.daljinec_t or t
                    continue
                elif k == "glas" and isinstance(v, dict) and isinstance(v.get("b"), str):
                    J = self.nast["lang"]                    # mikrofon v kabini: kaj je slišal
                    self.povej((tr(J, "Poslušam …") if v.get("kaj") == "poslusam" else tr(J, "Glasovni ukaz") + ": " + v["b"][:60]), t, 4.0)
                    continue
                elif k == "espNalaganje":           # most nalaga nov program na ESP32
                    if v is True:
                        self.povej(tr(self.nast["lang"], "Posodabljam program plošče – ne ugašaj kontakta"), t, 4.0)
                    continue
                elif k == "merilo" and isinstance(v, dict):    # odgovor mostu meniju: kilometri in umeritve
                    self.meni.odgovor(v, t)
                    continue
                elif k == "remoteHello":
                    self._daljinec_tu()
                    self.ukazi.append(("_stanje", None))
                    continue
                else:
                    continue
                self.cas[k] = t
                if k not in ("piTemp", "ign", "gps"):
                    esp = True
            if esp and not ble:
                self.zadnji_esp = t
            self._zunanja(t)

    ZUN_VOZNJA_S = 60       # toliko sekund vožnje nad 30 km/h, preden števec spet sprejme višjo zunanjo temperaturo
    ZUN_STOJI_S = 1800      # po pol ure mirovanja z ugasnjenim motorjem je tipalo spet hladno – sprejmi takoj

    def _zunanja(self, t):
        """Kot v avtomobilih: nižjo temperaturo pokaže takoj; višjo (lahko je le toplota motorja ali ceste
        med stanjem) šele po minuti vožnje nad 30 km/h ali po pol ure mirovanja z ugasnjenim motorjem."""
        v = getattr(self, "_t_zun", None)
        if v is None:
            return
        hit = self.S.get("speed", 0.0)
        self._zun_hitro = (getattr(self, "_zun_hitro", None) or t) if hit >= 30 else None
        self._zun_stoji = (getattr(self, "_zun_stoji", None) or t) if hit < 2 and self.S.get("engine") is not True else None
        prej = self.S.get("tOut")
        if (prej is None or v <= prej or (self._zun_hitro is not None and t - self._zun_hitro >= self.ZUN_VOZNJA_S)
                or (self._zun_stoji is not None and t - self._zun_stoji >= self.ZUN_STOJI_S)):
            self.S["tOut"] = v

    def svez(self, k, t, s=2.0):
        return k in self.cas and t - self.cas[k] < s

    def vozi(self, t):
        return bool(self.zadnji_esp) and t - self.zadnji_esp < 3.0 and self.S["speed"] > 2

    def povej(self, besedilo, t, s=2.5):
        self.sporocilo, self.sporocilo_do = besedilo, t + s

    # ----- ukazi z daljinca -----
    ZEM_HITROST, ZEM_PO_S, ZEM_STOJI_S = 15.0, 8.0, 120.0
    def _zem_samodejno(self, t, g, zivo):
        """Kot Waze: med vožnjo z GPS-om se zemljevid odpre sam, tudi brez cilja (nastavitev "zemauto").
        Enkrat na vožnjo: če se vrneš na Vožnjo, ostane tako, dokler vozilo ne stoji 2 minuti."""
        v = self.D["speed"] if zivo else 0.0
        if v < 2:
            if self._zem_stoji is None:
                self._zem_stoji = t
            elif t - self._zem_stoji >= self.ZEM_STOJI_S:
                self._zem_odprt = False                    # nova vožnja: zemljevid se lahko spet odpre sam
        else:
            self._zem_stoji = None
        if not (self.nast["zemauto"] and zivo and g is not None and v >= self.ZEM_HITROST and self.stran == "drive"):
            self._zem_od = None
            return
        if self._zem_odprt:
            return
        if self._zem_od is None:
            self._zem_od = t
        elif t - self._zem_od >= self.ZEM_PO_S:
            self.stran, self._zem_odprt, self._zem_od = "nav", True, None

    def _dan_noc(self, g, t):
        """Nočni način samodejno po soncu: preklopi ob mraku in ob zori (in ob prvi legi po zagonu). Ročni preklop vmes
        ostane do naslednjega mraka ali zore. Brez lege z GPS-a in brez prave ure se ne zgodi nič."""
        if not g:
            return
        ura = g.get("t")
        ura = ura / 1000.0 if ura and ura > 1e11 else ura if ura and ura > 1.7e9 else t if t > 1.7e9 else None
        if ura is None:
            return
        v = visina_sonca(g["lat"], g["lon"], ura)
        noc = True if v < -1.0 else False if v > 1.0 else self.sonce_noc       # med -1 in +1 stopinjo ostane, kar je
        if noc is None:
            noc = v < 0
        if noc != self.sonce_noc:
            self.sonce_noc = noc
            if self.nast["night"] != noc:
                self.ukazi.append(("night", noc))

    def svetlost(self):
        """Svetlost podobe 0..1: posebej za dan in za noč, nastavlja se z vrtljivim gumbom."""
        v = self.nast["svN" if self.nast["night"] else "svD"]
        return min(1.0, max(SV_MIN, v)) if isinstance(v, float) else (.55 if self.nast["night"] else 1.0)

    def svetlost_zrela(self, t):
        """True enkrat, ko je od zadnjega zasuka gumba minilo 0,3 s: takrat se podoba sestavi z novo svetlostjo."""
        if self.sv_caka is not None and t - self.sv_caka >= .3:
            self.sv_caka = None
            return True
        return False

    def _gumb(self, arg, t):
        """Vrtljivi gumb plošče 1DIN: vrtenje = svetlost, kratek pritisk = naslednji pogled, držanje = meni."""
        J = self.nast["lang"]
        if self.meni.odprt:
            return self.meni.gumb(arg, t)
        if isinstance(arg, int) and not isinstance(arg, bool) and arg in (1, -1):
            k = "svN" if self.nast["night"] else "svD"
            nova = round(min(1.0, max(SV_MIN, self.svetlost() + arg * SV_KORAK)), 2)
            if nova != self.nast[k]:
                self.nast.nastavi(k, nova)
                self.sv_caka = t
            self.povej("%s %d %%" % (tr(J, "Svetlost"), round(nova * 100)), t, 1.5)
            return False
        if arg == "hold":
            self.meni.odpri(t)
            return False
        if arg == "press":
            if self.vozi(t):
                krog = MOVING_OK["page"]
            else:
                krog = STRANI_GUMB
            i = krog.index(self.stran) if self.stran in krog else -1
            self.kam_samodejno = False
            self.stran = krog[(i + 1) % len(krog)]
        return False

    def ukaz(self, cmd, arg, t):
        """Izvede ukaz z daljinca. Vrne True, če je treba podobo sestaviti znova (svetlost)."""
        J = self.nast["lang"]
        if cmd == "_stanje":
            return False
        if cmd == "knob":
            return self._gumb(arg, t)
        if self.vozi(t):
            ok = MOVING_OK.get(cmd)
            if not ok or (isinstance(ok, tuple) and arg not in ok):
                self.zavrnjen = cmd + (":" + arg if isinstance(arg, str) else "")
                self.povej(tr(J, "Med vožnjo ni dovoljeno"), t)
                return False
        if cmd == "night" and isinstance(arg, bool):
            if self.nast["night"] == arg:
                return False                              # že nastavljeno: podobe ni treba sestavljati znova
            self.nast.nastavi("night", arg)
            return True
        if cmd == "lang" and arg in [x[0] for x in JEZIKI]:
            if self.nast["lang"] != arg:
                self.nast.nastavi("lang", arg)
                return self.nast["tema"] != "retroskin"         # teme imajo napise v sliki ozadja: podobo sestavi znova
        elif cmd == "unit" and arg in ("km", "mi"):
            if self.nast["enota"] != arg:
                self.nast.nastavi("enota", arg)
                nastavi_enote(arg)
                return True                                     # številke na merilnikih so v sliki ozadja: podobo sestavi znova
        elif cmd == "boot":
            self.zagon_t = t
        elif cmd in ("sentry", "voice", "auto", "zemauto") and isinstance(arg, bool):
            self.nast.nastavi(cmd, arg)
        elif cmd == "service" and isinstance(arg, str):
            for i, ime, _ in SERV:
                if i == arg and self.svez("odo", t, 5.0):
                    d = dict(self.nast["servis"])
                    d[i] = int(self.S["odo"])
                    self.nast.nastavi("servis", d)
                    self.povej(tr(J, "Servis zabeležen") + ": " + tr(J, ime), t)
        elif cmd == "page" and arg in ("drive", "nav", "park", "cam", "service", "settings", "cool"):
            if arg in ("drive", "park", "service", "settings", "cool", "nav", "cam"):
                self.kam_samodejno = False
                self.stran = arg
            else:
                self.povej(tr(J, "Ta stran v aplikaciji še ni narejena"), t, 3.5)
        elif cmd == "radio":
            R = self.radio
            if arg == "play":
                R.predvajaj(True, t)
            elif arg == "stop":
                R.predvajaj(False, t)
            elif arg == "next":
                R.naslednja(t)
            elif isinstance(arg, int) and not isinstance(arg, bool) and 0 <= arg < len(R.postaje):
                R.izberi(arg, t)
            else:
                return False
            if self.nast["radioI"] != R.i:
                self.nast.nastavi("radioI", R.i)
            self.povej("Radio: " + R.ime() + (" – " + tr(J, R.napaka) if R.napaka else "") if (R.on or R.napaka or arg == "next") else tr(J, "Radio ustavljen"), t, 3.0)
        elif cmd == "volume" and isinstance(arg, int) and not isinstance(arg, bool) and 0 <= arg <= 100:
            self.nast.nastavi("glasn", arg)
            GLASNOST[0] = arg
            self.radio.glasno(arg)
        elif cmd == "sentrytest":
            self._dogodek_varovanja("preizkus – zaznano gibanje", t)
        elif cmd == "theme":
            if arg == "retroskin" or mapa_teme(arg):
                if self.nast["tema"] != arg:
                    self.nast.nastavi("tema", arg)
                    return True                                  # podobo je treba sestaviti znova
            else:
                self.povej(tr(J, "Te teme v aplikaciji ni"), t, 3.5)
        elif cmd == "side":
            self.povej(tr(J, "Ta stran v aplikaciji še ni narejena"), t, 3.5)
        return False

    def za_daljinec(self, t):
        """Stanje, ki ga pričakuje daljinec na telefonu (enaka polja kot localState() v index.html)."""
        J = self.nast["lang"]
        return {"theme": self.nast["tema"] if self.nast["tema"] == "retroskin" or mapa_teme(self.nast["tema"]) else "retroskin", "page": self.stran, "sentry": self.nast["sentry"], "voice": self.nast["voice"],
                "auto": self.nast["auto"], "zemauto": self.nast["zemauto"], "night": self.nast["night"], "ver": APPV, "speed": int(round(self.D["speed"])),
                "demo": False, "moving": self.vozi(t), "lang": J, "unit": self.nast["enota"], "side": {"a": "", "b": "", "list": []},
                "radio": {"on": self.radio.on, "i": self.radio.i, "list": [x["n"] for x in self.radio.postaje]}, "themes": [[k, tr(J, ime)] for k, ime in TEME if k == "retroskin" or mapa_teme(k)], "sideL": [],
                "serv": [[i, tr(J, ime)] for i, ime, _ in SERV], "rej": self.zavrnjen}

    # ----- cele strani: SERVIS, HLAJENJE, KAMP, NASTAVITVE -----
    def stran_podatki(self, t):
        """Vsebina izbrane strani: {"naslov", "kartice": [(naslov, [vrstice])], "noga"}.
        Vrstica: (oznaka, vrednost) | (oznaka, vrednost, "slabo") | ("_crta", oznaka, delež, barva) | ("_libela", roll, pitch) | ("_besedilo", niz)."""
        J, S, O, D = self.nast["lang"], self.S, self.O, self.D
        T = lambda b: tr(J, b)
        sv = lambda k: self.svez(k, t, 5.0)
        v = lambda k, f: f(S[k]) if sv(k) and k in S else "—"
        dane = lambda b: T("DA") if b else T("NE")
        zivo = bool(self.zadnji_esp) and t - self.zadnji_esp < 3.0
        if self.stran == "service":
            k1 = [(T("Hitrost"), v("speed", lambda x: fmt(enot(x)) + " " + eh())), (T("Obrati"), v("rpm", lambda x: "%d /min" % round(x * 1000) + (" (" + T("ocena") + ")" if S.get("rpmEst") is True and sv("rpmEst") else ""))),
                  (T("Tresljaji motorja"), "%s Hz · %s mg · %d %%" % (fmt(O["vib"]["hz"]), fmt(O["vib"]["a"] * 1000), round(O["vib"]["q"] * 100))
                   if sv("vib") and all(k in O.get("vib", {}) for k in ("hz", "q", "a")) else "—"),
                  (T("Hladilna tekočina"), v("temp", lambda x: "%d °C" % round(40 + x * 100))),
                  (T("Napetost / polnjenje"), v("volt", lambda x: fmt(x) + " V")), ("EGT", v("egt", lambda x: "%d °C" % round(x))),
                  (T("Tlak olja"), v("oilPressure", lambda x: fmt(x) + " bar")), (T("Temperatura olja"), v("oilTemp", lambda x: "%d °C" % round(x))),
                  ("Turbo", v("boost", lambda x: fmt(x) + " bar")),
                  (T("Turbo – največ ta vožnja"), fmt(self.ep["boostMax"]) + " bar" if self.ep["boostMax"] else "—"),
                  ("TPMS", " / ".join(fmt(x) for x in O["tpms"]) + " bar" if sv("tpms") and "tpms" in O else "—")]
            h, w = O.get("house", {}), O.get("water", {})
            k2 = [(T("Baterija"), "%d %% · %s V" % (round(h["soc"] * 100), fmt(h["v"])) if sv("house") and "soc" in h and "v" in h else "—"),
                  (T("Voda"), "%d / %d %%" % (round(w["fresh"] * 100), round(w["grey"] * 100)) if sv("water") and "fresh" in w and "grey" in w else "—"),
                  (T("Razsmernik 230 V"), "%d W" % round(h["ac"]) if sv("house") and "ac" in h else "—"),
                  (T("Plin"), v("gas", lambda x: "%d %%" % round(x * 100))), (T("Bočni naklon"), v("roll", lambda x: fmt(x) + "°")),
                  (T("Vzdolžni naklon"), v("pitch", lambda x: fmt(x) + "°")), (T("Hladilnik"), v("tFr", lambda x: fmt(x) + " °C"))]
            for i, ime, razmik in SERV:
                if i not in self.nast["servis"]:
                    k2.append((T(ime), T("ni zabeležen")))
                elif sv("odo"):
                    se = self.nast["servis"][i] + razmik - S["odo"]
                    k2.append((T(ime), T("ZAMUJEN"), "slabo") if se < 0 else (T(ime), "%s %d %s" % (T("čez"), enot(se), ed())))
                else:
                    k2.append((T(ime), "—"))
            k3 = [(T("Podatki"), T("ŽIVI") if zivo else T("NI PODATKOV")) + (() if zivo else ("slabo",)),
                  (T("Starost podatkov"), "%d ms" % round((t - self.zadnji_esp) * 1000) if zivo else "—"),
                  (T("Pi temperatura"), v("piTemp", lambda x: fmt(x) + " °C")), (T("Različica"), APPV)]
            dog = self.zgod.v[:3] + self.dnevnik[:2]
            k3.append(("_besedilo", T("ZGODOVINA OPOZORIL")))
            k3 += [("_besedilo", x) for x in dog] or [("_besedilo", T("Brez dogodkov"))]
            return {"naslov": T("SERVIS"), "kartice": [(T("Motor · živi vhodi"), k1), (T("Bivalni del in servis"), k2), (T("Sistem in dogodki"), k3)],
                    "noga": T("Nazaj na števec: v daljincu izberi Vožnja.")}
        if self.stran == "cool":
            c = O.get("cool") if sv("cool") else None
            if not c:
                st = round(40 + D["temp"] * 100) if sv("temp") else None
                k1 = [(T("Hladilna tekočina"), "%d °C" % st if st is not None else "—")]
                if st is not None:
                    k1.append(("_crta", "40 · 88 · 96 · 130 °C", (st - 40) / 90, "rdeca" if st >= 96 else "rumena" if st >= 88 else "zelena"))
                return {"naslov": T("HLAJENJE"), "kartice": [(T("Temperatura in nivo"), k1), (T("Ventilatorja"), [("_besedilo", T("Krmilnik hlajenja ni priklopljen"))]),
                                                             (T("Stanje in varnost"), [("_besedilo", T("Originalni termostikali ostaneta priklopljeni."))])],
                        "noga": T("Nazaj na števec: v daljincu izberi Vožnja.")}
            st_ = lambda x: "—" if x is None or x < -50 else "%d °C" % round(x)
            cc = c.get("c", -99)
            k1 = [(T("Hladilna tekočina"), st_(c.get("c"))), (T("Glava motorja"), st_(c.get("h")))]
            k1.append((T("Nivo v posodi"), T("NIZEK!"), "slabo") if c.get("lvl") == 0 else (T("Nivo v posodi"), T("V redu") if c.get("lvl") == 1 else "—"))
            k1.append(("_crta", "40 · 88 · 96 · 130 °C", 0 if cc < -50 else (cc - 40) / 90, "rdeca" if cc >= 96 else "rumena" if cc >= 88 else "zelena"))
            nacin = ("AUTO", T("VKLOP"), T("IZKLOP"))
            k2 = [("%s %d" % (T("Ventilator"), i), (T("VRTI SE") if c.get("f%d" % i) == 1 else T("miruje")) + " · " + nacin[int(c.get("m%d" % i, 0)) % 3]) for i in (1, 2)]
            k2.append(("_besedilo", T("Originalni termostikali ostaneta priklopljeni.")))
            var = lambda x: (T("PREGORELA / ni napetosti"), "slabo") if x == 0 else (T("V redu") if x == 1 else "—",)
            k3 = [("%s %d" % (T("Varovalka ventilator"), i),) + var(c.get("fu%d" % i)) for i in (1, 2)]
            k3.append((T("Čas delovanja V1 / V2"), "%d min / %d min" % (c.get("r1", 0) // 60, c.get("r2", 0) // 60)))
            k3.append((T("Krmilnik"), T("Odziva se")) if c.get("ok") else (T("Krmilnik"), T("NE ODGOVARJA"), "slabo"))
            return {"naslov": T("HLAJENJE"), "kartice": [(T("Temperatura in nivo"), k1), (T("Ventilatorja"), k2), (T("Stanje in varnost"), k3)],
                    "noga": T("Nazaj na števec: v daljincu izberi Vožnja.")}
        if self.stran == "park":
            # enaka razporeditev kot v brskalniku: libela z risbo avtodoma, bivalni akumulator z vodo in plinom, temperature in servis
            h = O.get("house", {}) if sv("house") else {}
            k = {"soc": round(h["soc"], 3) if "soc" in h else None, "soc_b": "%d %%" % round(h["soc"] * 100) if "soc" in h else "—",
                 "v": fmt(h["v"]) + " V" if "v" in h else "", "a": ("−" if h["a"] < 0 else "+") + fmt(abs(h["a"])) + " A" if "a" in h else "",
                 "solar": "%s %d W" % (T("Sončne celice"), round(h["solar"])) if "solar" in h else "", "dni": ""}
            if "a" in h and "soc" in h:
                k["dni"] = T("Polni se") if h["a"] >= 0 else "%s ~%s %s" % (T("Zdrži še"), fmt(h["soc"] * 150 / -h["a"] / 24, 0), T("dni"))
            elif not h:
                k["dni"] = T("Ni podatka o bateriji")
            w = O.get("water", {}) if sv("water") else {}
            k["voda"] = [("fresh-water", T("Čista voda"), "%d %%" % round(w["fresh"] * 100) if "fresh" in w else "—", round(w["fresh"], 2) if "fresh" in w else None, "fresh" in w and w["fresh"] < .15),
                         ("grey-water", T("Odpadna voda"), "%d %%" % round(w["grey"] * 100) if "grey" in w else "—", round(w["grey"], 2) if "grey" in w else None, "grey" in w and w["grey"] > .85),
                         ("lpg", T("Plin (LPG)"), "%d %%" % round(S["gas"] * 100) if sv("gas") else "—", round(S["gas"], 2) if sv("gas") else None, sv("gas") and S["gas"] < .15)]
            k["temp"] = [("outside-temperature", T("Zunaj"), v("tOut", lambda x: fmt(x) + " °C")), ("inside-temperature", T("Znotraj"), v("tIn", lambda x: fmt(x) + " °C")),
                         ("fridge", T("Hladilnik"), v("tFr", lambda x: fmt(x) + " °C"))]
            k["zmrzal"] = T("Nevarnost zmrzali") if sv("tOut") and S["tOut"] < 3 else ""
            k["servis"] = []
            if sv("odo") and "olje" in self.nast["servis"]:
                se = self.nast["servis"]["olje"] + 10000 - S["odo"]
                k["servis"].append(("oil-service", T("Menjava olja čez") if se >= 0 else T("Menjava olja"), "%d %s" % (enot(se), ed()) if se >= 0 else T("ZAMUJEN"), se < 0))
            if sv("roll") and sv("pitch"):
                r, pt = S["roll"], S["pitch"]
                dR, dP = 180.0 * math.tan(math.radians(r)), 345.0 * math.tan(math.radians(pt))          # cm: kolotek 1,80 m, medosje 3,45 m
                vis_ = {"fl": dR / 2 + dP / 2, "fr": -dR / 2 + dP / 2, "rl": dR / 2 - dP / 2, "rr": -dR / 2 - dP / 2}
                naj = max(vis_.values())
                ravno = abs(r) < .5 and abs(pt) < .5
                kolesa = {}
                for kk, vv in vis_.items():
                    dvig = max(0.0, naj - vv)
                    kolesa[kk] = ("ok", "✓") if ravno else ("gor", "+%d cm" % round(dvig)) if dvig > .5 else ("nic", "0 cm")
                k["libela"] = {"roll": round(r, 1), "pitch": round(pt, 1), "ravno": ravno, "kolesa": kolesa,
                               "vrstica": "%s %s° · %s %s°" % (T("levo–desno"), fmt(abs(r)), T("spredaj–zadaj"), fmt(abs(pt))),
                               "nasvet": T("Vozilo je ravno") if ravno else T("Podloži označena kolesa")}
            else:
                k["libela"] = None
            return {"naslov": T("KAMP"), "kamp": k,
                    "bes": {"libela": T("Libela – ravnanje vozila"), "aku": T("Bivalni akumulator"), "temp": T("Temperature"), "servis": T("Servis"), "ni": T("Ni tipala nagiba")},
                    "noga": T("Nazaj na števec: v daljincu izberi Vožnja.")}
        if self.stran == "settings":
            N = self.nast
            k1 = [(T("Jezik"), T(next((x[1] for x in JEZIKI if x[0] == J), "angleščina"))), (T("Nočni način"), dane(N["night"])),
                  (T("Glasovna opozorila"), dane(N["voice"])), (T("Varovanje ob parkiranju"), dane(N["sentry"])),
                  (T("Samodejni prikaz kamer"), dane(N["auto"])), (T("Samodejni zemljevid med vožnjo"), dane(N["zemauto"]))]
            k2 = [(T("Glava motorja"), "%d °C" % MEJE["headMax"]), (T("EGT opozorilo"), "%d °C" % MEJE["egtMax"]),
                  (T("Tlak olja v prostem teku"), fmt(MEJE["oilIdle"]) + " bar"), (T("Tlak olja nad 1200 /min"), fmt(MEJE["oilHi"]) + " bar"),
                  (T("Najmanjša napetost polnjenja"), fmt(MEJE["voltMin"]) + " V"), (T("Najhitrejši dvig temperature"), fmt(MEJE["riseMax"]) + " °C/s")]
            k3 = [(T("Različica"), APPV), (T("Daljinec"), T("povezan") if self.daljinec_viden else T("ni povezan"))]
            if self.daljinec:
                k3 += [("PIN", self.daljinec["pin"])] + ([("_besedilo", self.daljinec["url"])] if self.daljinec["url"] else [])
            k3.append(("_besedilo", T("Spremembe: drži vrtljivi gumb ali v daljincu.")))
            return {"naslov": T("NASTAVITVE"), "kartice": [(T("Prikaz"), k1), (T("Zaščita motorja – meje"), k2), (T("Aplikacija"), k3)],
                    "noga": T("Nazaj na števec: v daljincu izberi Vožnja.")}
        return None

    # ----- strani s podatki -----
    def _info(self, t):
        J, S, O = self.nast["lang"], self.S, self.O
        sv = lambda k: self.svez(k, t, 5.0)
        v = [time.strftime("%H:%M", time.localtime(t)) + ("   ·   " + tr(J, "akumulator") + " " + fmt(S["volt"]) + " V" if sv("volt") and S["volt"] > 1 else "")]
        if self.varuje:
            v.append("● " + tr(J, "Varovanje vklopljeno"))
        if self.radio.on:
            v.append("♪ %s · %s" % (self.radio.ime(), tr(J, self.radio.napaka or "predvaja")))
        if sv("house") and "v" in O.get("house", {}):
            v.append("%s %s V · %s %s V" % (tr(J, "Zagonski"), fmt(S["volt"]), tr(J, "bivalni"), fmt(O["house"]["v"])))
        if sv("temp"):
            v.append("%s %d °C" % (tr(J, "Motor"), round(40 + self.D["temp"] * 100)) + (" · %s %d °C" % (tr(J, "izpuh"), round(S["egt"])) if sv("egt") else ""))
        if sv("tpms") and "tpms" in O:
            v.append(tr(J, "Pnevmatike") + " " + " / ".join(fmt(x) for x in O["tpms"]) + " bar")
        if sv("fuel"):
            v.append("%s %s · %s %d %s" % (tr(J, "Poraba"), poraba_b(S["cons"]), tr(J, "doseg"), round(enot(S["fuel"] * (S.get("tank") or REZERVOAR) / (S["cons"] or 9.6) * 100)), ed()))
        if sv("alt"):
            v.append("%s %d m" % (tr(J, "Višina"), round(S["alt"])) + (" · %s %s %%" % (tr(J, "naklon"), fmt(S.get("incline", 0), 0)) if sv("incline") else ""))
        P = self.pot
        if sv("trip"):
            # povprečje iz kilometrov TE vožnje: dnevni števec se ohrani čez ponovni zagon, čas vožnje pa ne
            # največja hitrost te vožnje (namesto povprečne – Danielova odločitev 18. 12.)
            najv = "%d" % round(enot(P["max"])) if P["max"] > 2 else "—"
            v.append("%s %s %s · max %s %s · %d:%02d h" % (tr(J, "Vožnja"), fmt(enot(S["trip"])), ed(), najv, eh(), P["sek"] // 3600, P["sek"] % 3600 // 60))
        if P["odo0"] is not None and sv("odo"):
            km, l = S["odo"] - P["odo0"], (P["gorivo0"] - S["fuel"]) * (S.get("tank") or REZERVOAR)
            v.append("%s %s %s · %s l · %s" % (tr(J, "Od tankanja"), fmt(enot(km), 0), ed(), fmt(l), poraba_b(l / km * 100).replace(" km", "")) if km > 2 and l > 0
                     else "%s %s %s" % (tr(J, "Od tankanja"), fmt(enot(max(0, km))), ed()))
        if sv("odo"):
            for i, ime, razmik in SERV:
                if i in self.nast["servis"]:
                    se = self.nast["servis"][i] + razmik - S["odo"]
                    if se < 2000:
                        v.append("%s: %s" % (tr(J, ime), tr(J, "ZAMUJEN") if se < 0 else "%s %d %s" % (tr(J, "čez"), enot(se), ed())))
        return v[int(t / 6) % len(v)]

    # ----- korak prikaza -----
    def korak(self, dt, t=None):
        nastavi_jezik(self.nast["lang"])
        nastavi_enote(self.nast["enota"])
        """Premakne kazalce proti izmerjenim vrednostim in vrne slovar za izris."""
        t = time.time() if t is None else t
        dt = min(.1, max(0.0, dt))
        with self.z:
            S, D, V, J = self.S, self.D, self.V, self.nast["lang"]
            zivo = bool(self.zadnji_esp) and t - self.zadnji_esp < 3.0
            if self.prvi and zivo:                       # prvi podatki: gorivo in temperatura takoj na mesto
                D["fuel"], D["temp"], self.prvi = S["fuel"], S["temp"], False
            # zagonski preizkus (samo prikaz, meritve ostanejo nedotaknjene) – le ob potrjenem mirovanju
            bt = 99.0 if self.zagon_t is None else t - self.zagon_t
            miruje = (not zivo) or (S["speed"] < 1 and S["rpm"] < 1.2)
            pomet = (1.0 if .3 < bt < 1.2 else 0.0) if bt < 2.2 and miruje else None
            test = bt < 1.8 and miruje
            for k, mx, polno in (("speed", 186.0, 180.0), ("rpm", 5.15, 5.0)):
                cilj = polno * pomet if pomet is not None else (S[k] if zivo else 0.0)
                prej = cilj - D[k]
                V[k] += (prej * 81 - 18 * V[k]) * dt      # kritično dušeno (w = 9), brez prekoračitve
                D[k] += V[k] * dt
                if prej * (cilj - D[k]) < 0:
                    D[k], V[k] = cilj, 0.0
                D[k] = min(max(D[k], 0.0), mx)
            for k in ("fuel", "temp"):
                D[k] += (S[k] - D[k]) * min(1.0, dt * .8)
            # dnevni računalnik
            P = self.pot
            if zivo:
                if P["odo_start"] is None and self.svez("odo", t, 5.0):
                    P["odo_start"] = S["odo"]
                if self.svez("speed", t) and P["max"] < S["speed"] <= 180:   # izmerjena hitrost, ne kazalec (preizkus kazalcev ne šteje)
                    P["max"] = S["speed"]
                if S["speed"] > 2:
                    P["sek"] += dt
                if P["gorivo_prej"] is None or S["fuel"] > P["gorivo_prej"] + .05:      # tankanje
                    P["gorivo0"], P["odo0"] = S["fuel"], S["odo"]
                P["gorivo_prej"] = S["fuel"]
            self._opozorila(t, zivo, bt)
            self.radio.preveri(t)
            self._varovanje(t)
            g = self.O.get("gps") if self.svez("gps", t, 3.0) else None
            self.nav.korak(dt, g, D["speed"] if zivo else 0.0)
            self._dan_noc(g, t)
            self._kamera(t)
            self._zem_samodejno(t, g, zivo)
            if self.stran not in ("drive", "nav") and not (self.stran == "cam" and self.kam_samodejno) and zivo and S["speed"] > 2:
                self.stran = "drive"
            self.meni.tik(t)
            lamps = {k: True for k in LUCKE} if test else {k: (v and self.svez("lamp:" + k, t)) for k, v in self.lamps.items()}
            opomba = ""
            if t < self.sporocilo_do:
                opomba = self.sporocilo
            elif not zivo:
                opomba = tr(J, "NI PODATKOV SENZORJEV" if self.zadnji_esp else "ČAKAM NA PODATKE …")
            elif S.get("spdEst") is True and self.svez("spdEst", t):
                opomba = tr(J, "NI SIGNALA GPS – HITROST JE OCENA")
            elif S.get("odoUnset") is True and self.svez("odoUnset", t) and S["speed"] < 2:
                opomba = tr(J, "KILOMETRI NISO VNESENI – vpiši jih v daljincu")
            # zgornja vrstica: če je sporočil več (manjkajoč podatek, koda za Smer, daljinec), se menjajo na 4 s
            vrstice = [self.delni] if self.delni else []
            if self.koda_smer and S["speed"] < 2:
                vrstice.append(tr(J, "KODA ZA SMER") + "  " + self.koda_smer[:3] + " " + self.koda_smer[3:])
            # naslov in PIN daljinca: 3 minute po zagonu; kdor nima Smeri in daljinca še nikoli ni povezal, ju vidi, dokler stoji
            if self.daljinec and not self.daljinec_viden and S["speed"] < 2 and (
                    (self.daljinec_t and t - self.daljinec_t < 180) or (not self.nast["ckey"] and not self.nast["daljinec_ok"])):
                vrstice.append(tr(J, "DALJINEC") + "  " + (self.daljinec["url"] + "   " if self.daljinec["url"] else "") + "PIN " + self.daljinec["pin"])
            vrh = vrstice[int(t / 4) % len(vrstice)] if vrstice else ""
            return {"speed": D["speed"], "rpm": D["rpm"], "fuel": D["fuel"], "temp": D["temp"], "odo": S["odo"], "trip": S["trip"],
                    "cons": S["cons"], "tank": S.get("tank"), "volt": S["volt"] if self.svez("volt", t, 5.0) else None, "lamps": lamps, "info": self._info(t), "opomba": opomba, "vrh": vrh, "test": test,
                    "dnevni": tr(J, "dnevni"), "alarm": self._alarm_vrstica(t),
                    "temp_ni": zivo and not self.svez("temp", t), "fuel_ni": zivo and not self.svez("fuel", t),
                    "tOut": S.get("tOut") if self.svez("tOut", t) else None, "egt": S.get("egt") if self.svez("egt", t) else None,
                    "pot_max": self.pot["max"], "pot_sek": self.pot["sek"], "zunaj": tr(J, "Zunaj"), "doseg_b": tr(J, "doseg"),
                    "stran": self._stran(t, zivo), "meni": self.meni.podatki(t)}

    def _stran(self, t, zivo):
        if self.stran == "drive":
            return None
        if self.stran == "cam":
            return self._kam_stran(t, zivo)
        if self.stran != "nav":
            pod = self.stran_podatki(int(t * 2) / 2.0)
            if isinstance(pod, dict):
                pod["_list"] = int(t / 5)                # listanje dolgih kartic
            return pod
        k = int(t * 5)                                   # navigacija: nova slika največ 5-krat na sekundo
        if self._nav_k[0] != k:
            self._nav_k = (k, self._nav_stran(t, zivo))
        return self._nav_k[1]

    def _alarm_vrstica(self, t):
        """Vsa opozorila v eni vrstici; če jih je preveč, se menjajo vsake 3 s."""
        a = self.alarmi_zdaj
        if not a:
            return ""
        vse = " · ".join(a)
        if len(vse) <= 78:
            return vse
        return "%s   (%d/%d)" % (a[int(t / 3) % len(a)], int(t / 3) % len(a) + 1, len(a))


def poslusaj(stanje, ustavi, izhod=None):
    """Nit: bere pakete z mostu in pošilja stanje za daljinec; ob prekinitvi se znova poveže."""
    import asyncio
    try:
        import websockets
    except ImportError:
        log("Manjka python3-websockets – podatkov ne bo")
        return

    async def tek():
        while not ustavi.is_set():
            try:
                async with websockets.connect(WS_URL, max_size=65536) as ws:
                    log("Povezan z mostom")
                    while not ustavi.is_set():
                        while izhod is not None:
                            try:
                                await ws.send(json.dumps(izhod.get_nowait(), separators=(",", ":")))
                            except queue.Empty:
                                break
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=.25)
                        except asyncio.TimeoutError:
                            continue
                        try:
                            stanje.sprejmi(json.loads(msg))
                        except ValueError:
                            pass
            except Exception:
                await asyncio.sleep(1.0)
    asyncio.run(tek())


# ---------------- zaslon ----------------
_L16 = None


class ZaslonFB:
    """Piše naravnost v zaslonski pomnilnik (/dev/fb0), brez pygame in grafičnih knjižnic – najhitrejši zagon.
    Deluje brez namizja. Podpira 32 in 16 bitov na piko."""
    ime = "zaslonski pomnilnik"

    def __init__(self, pot="/dev/fb0", geom=None):
        import mmap
        self.f = open(pot, "r+b", buffering=0)
        if geom:                                               # (širina, višina, bitov, dolžina vrstice, odmik rdeče) – za preizkus
            self.w, self.h, self.bpp, self.vrsta, rdeca = geom
        else:
            import fcntl, struct
            v = struct.unpack("8I12I", fcntl.ioctl(self.f, 0x4600, bytes(160))[:80])     # FBIOGET_VSCREENINFO
            self.w, self.h, self.bpp, rdeca = v[0], v[1], v[6], v[8]
            fmt = "16sL4I3HI"
            self.vrsta = struct.unpack(fmt, fcntl.ioctl(self.f, 0x4602, bytes(96))[:struct.calcsize(fmt)])[-1]   # FBIOGET_FSCREENINFO: line_length
        if self.bpp not in (16, 32) or self.w < 64 or self.h < 32 or self.vrsta < self.w * self.bpp // 8:
            raise OSError("nepodprt zaslonski pomnilnik %dx%d, %d bitov" % (self.w, self.h, self.bpp))
        self.zapis = "BGRX" if rdeca else "RGBX"
        self.bajtov = self.bpp // 8
        self.m = mmap.mmap(self.f.fileno(), self.vrsta * self.h)

    def velikost(self):
        return self.w, self.h

    def _bajti(self, im):
        if self.bpp == 32:
            return im.tobytes("raw", self.zapis)
        global _L16                                            # 16 bitov (RGB565): spodnji in zgornji bajt sestavi s tabelami
        if _L16 is None:
            _L16 = ([(g >> 2 & 7) << 5 for g in range(256)], [b >> 3 for b in range(256)], [r >> 3 << 3 for r in range(256)], [g >> 5 for g in range(256)])
        r, g, b = im.split()
        nizki = ImageChops.add(g.point(_L16[0]), b.point(_L16[1]))
        visoki = ImageChops.add(r.point(_L16[2]), g.point(_L16[3]))
        return Image.merge("LA", (nizki, visoki)).tobytes()

    def crno(self):
        self.m[:] = bytes(len(self.m))

    def narisi(self, x, y, im):
        x0, y0, x1, y1 = max(0, x), max(0, y), min(self.w, x + im.size[0]), min(self.h, y + im.size[1])
        if x1 <= x0 or y1 <= y0:
            return
        if (x0, y0, x1, y1) != (x, y, x + im.size[0], y + im.size[1]):
            im = im.crop((x0 - x, y0 - y, x1 - x, y1 - y))
        d = self._bajti(im)
        n = (x1 - x0) * self.bajtov
        if n == self.vrsta:                                    # cela širina: en sam zapis
            self.m[y0 * self.vrsta:y0 * self.vrsta + len(d)] = d
            return
        zac = y0 * self.vrsta + x0 * self.bajtov
        m, vrsta = self.m, self.vrsta
        for i in range(y1 - y0):
            m[zac + i * vrsta:zac + i * vrsta + n] = d[i * n:(i + 1) * n]

    def pokazi(self, okna=None):
        pass

    def konec_zahtevan(self):
        return False

    def cakaj(self, t_zac, sl=30):
        time.sleep(max(0.0, 1.0 / sl - (time.time() - t_zac)))

    def zapri(self):
        try:
            self.m.close(); self.f.close()
        except (OSError, ValueError):
            pass


class ZaslonPygame:
    """Okno pygame (namizje X11/Wayland ali KMS)."""

    def __init__(self):
        if not os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY"):
            os.environ.setdefault("SDL_VIDEODRIVER", "kmsdrm")      # brez namizja: naravnost na zaslon
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame
        self.pg = pygame
        pygame.display.init()
        info = pygame.display.Info()
        self.z = pygame.display.set_mode((info.current_w, info.current_h), pygame.FULLSCREEN | pygame.NOFRAME)
        pygame.mouse.set_visible(False)
        self.ime = pygame.display.get_driver()
        self.ura = pygame.time.Clock()

    def velikost(self):
        return self.z.get_size()

    def crno(self):
        self.z.fill((0, 0, 0))

    def narisi(self, x, y, im):
        self.z.blit(self.pg.image.frombuffer(im.tobytes(), im.size, "RGB"), (x, y))

    def pokazi(self, okna=None):
        if okna is None:
            self.pg.display.flip()
        elif okna:
            self.pg.display.update(okna)

    def konec_zahtevan(self):
        pg = self.pg
        return any(e.type == pg.QUIT or (e.type == pg.KEYDOWN and e.key in (pg.K_ESCAPE, pg.K_q)) for e in pg.event.get())

    def cakaj(self, t_zac, sl=30):
        self.ura.tick(sl)

    def zapri(self):
        self.pg.quit()


def odpri_zaslon():
    """Brez namizja najprej zaslonski pomnilnik (hiter zagon), sicer pygame."""
    brez_namizja = not os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY")
    if os.environ.get("HYMER_ZASLON") == "fb" or (brez_namizja and os.environ.get("HYMER_ZASLON") != "pygame" and os.path.exists("/dev/fb0")):
        try:
            if os.environ.get("HYMER_ZASLON") == "fb":         # zgodnji zagon: počakaj, da Linux prevzame zaslon (največ 10 s)
                import glob
                for _ in range(500):
                    try:
                        ime = open("/sys/class/graphics/fb0/name").read().strip()
                    except OSError:
                        ime = ""
                    if ime and not ime.startswith("simple") and glob.glob("/sys/class/drm/card*-HDMI-A-*"):
                        break
                    time.sleep(.02)
                log("Zaslonski pomnilnik pripravljen (%s)" % (ime or "?"))
            return ZaslonFB()
        except Exception as e:
            log("Zaslonski pomnilnik ni na voljo, uporabljam pygame:", e)
    return ZaslonPygame()


def predvajaj_uvod(zaslon, zw, zh, n, stanje=None, svetlost=1.0, hitrost=1.0, pot=None):
    """Uvodni video HYMERMOBIL (uvod.zip: slike 24 na sekundo, 4 s) v polju števca. Vrne število prikazanih slik.
    Če vozilo že vozi (ponovni zagon med vožnjo), se takoj konča."""
    import zipfile
    with zipfile.ZipFile(pot or os.path.join(HERE, "uvod.zip")) as z:
        imena = sorted(i for i in z.namelist() if i.lower().endswith(".jpg"))
        if not imena:
            return 0
        px, py, pw_, ph = polje(zw, zh, n)
        vw, vh = max(16, int(round(pw_ * 1164 / STW))), max(8, int(round(ph)))
        x, y = int(round(px + (pw_ - vw) / 2)), int(round(py))
        rob = max(1, int(vw * .06))                              # mehka robova levo in desno, kot v brskalniku
        g = Image.new("L", (vw, 1))
        g.putdata([int(255 * svetlost * min(1.0, i / rob, (vw - 1 - i) / rob)) for i in range(vw)])
        maska = Image.merge("RGB", [g.resize((vw, vh))] * 3)
        t0, zadnja, prikazanih = time.time(), -1, 0
        while True:
            zdaj = time.time()
            i = int((zdaj - t0) * 24 * hitrost)
            if i >= len(imena) or zaslon.konec_zahtevan() or (stanje is not None and stanje.vozi(zdaj)):
                break
            if i != zadnja:
                im = Image.open(io.BytesIO(z.read(imena[i]))).convert("RGB").resize((vw, vh), Image.BILINEAR)
                zaslon.narisi(x, y, ImageChops.multiply(im, maska))
                zaslon.pokazi([(x, y, vw, vh)])
                zadnja, prikazanih = i, prikazanih + 1
            time.sleep(.004)
        return prikazanih


def tek_zaslon():
    try:                                               # stražar slike (strazar.py): most vidi, ali se kazalci res rišejo
        import strazar
        utrip, GRADI = strazar.Utrip(), strazar.GRADI
    except Exception as e:
        log("Stražar slike ni na voljo:", e)
        GRADI = None
        def utrip(stanje=None):
            pass
    n = nastavitve()
    nast = AppNast()
    nastavi_enote(nast["enota"])
    def svetlost():                                    # posebej za dan in noč (vrtljivi gumb); meje kot v Stanje.svetlost
        v = nast["svN" if nast["night"] else "svD"]
        return min(1.0, max(SV_MIN, v)) if isinstance(v, float) else (.55 if nast["night"] else 1.0)
    # Podoba števca se pripravi že med čakanjem na zaslon – za velikost zaslona iz prejšnjega zagona.
    pripravljen = {}

    def pripravi(w, h):
        try:
            pripravljen[(w, h)] = naredi_risarja(w, h, n, svetlost(), nast["tema"], nast["lang"])
        except Exception as e:
            log("Priprava podobe ni uspela:", e)
    vnaprej = None
    zv = nast["zaslon"]
    if isinstance(zv, list) and len(zv) == 2 and all(isinstance(v, int) and 64 <= v <= 8192 for v in zv):
        vnaprej = threading.Thread(target=pripravi, args=tuple(zv), daemon=True)
        vnaprej.start()
    zaslon = odpri_zaslon()
    zw, zh = zaslon.velikost()
    log("Zaslon %d×%d, gonilnik %s" % (zw, zh, zaslon.ime))
    zaslon.crno()
    zaslon.pokazi()
    if nast["zaslon"] != [zw, zh]:
        nast.nastavi("zaslon", [zw, zh])
    stanje, ustavi, izhod = Stanje(nast), threading.Event(), queue.Queue()
    stanje.zagon_t = time.time()
    threading.Thread(target=poslusaj, args=(stanje, ustavi, izhod), daemon=True).start()
    if n.get("smer"):
        zveza = Smer(n["smer"], stanje)

        def smer_nit():
            while not ustavi.wait(1.0):
                zveza.tik(time.time())
        threading.Thread(target=smer_nit, daemon=True).start()
        stanje.posod = Posodobitev(n["smer"], HERE, najdi_index())

        def posodabljaj():
            while not ustavi.wait(20):
                stanje.posod.preveri(time.time())
        threading.Thread(target=posodabljaj, daemon=True).start()
    if vnaprej is not None and tuple(zv) == (zw, zh):
        nit = vnaprej                                          # že v delu ali končano
    else:
        nit = threading.Thread(target=pripravi, args=(zw, zh), daemon=True)
        nit.start()
    uvod = 0
    if n.get("uvod", False) and os.path.isfile(os.path.join(HERE, "uvod.zip")):    # privzeto brez videa: najhitreje do števca ("uvod": true v nastavitve.json ga vklopi)
        try:
            log("Uvodni video se začne")
            uvod = predvajaj_uvod(zaslon, zw, zh, n, stanje, svetlost())
            log("Uvodni video končan (%d slik)" % uvod)
        except Exception as e:
            log("Uvodnega videa ni mogoče predvajati:", e)
    if not uvod:
        try:
            u = Image.open(os.path.join(HERE, "splash.png")).convert("RGB")
            k = min(zw / u.size[0], zh / u.size[1], 1.0)
            u = u.resize((max(1, int(u.size[0] * k)), max(1, int(u.size[1] * k))))
            zaslon.narisi((zw - u.size[0]) // 2, (zh - u.size[1]) // 2, u)
            zaslon.pokazi()
            log("Napis HYMERMOBIL na zaslonu")
        except Exception as e:
            log("Uvodne slike ni:", e)
    nit.join()
    risar = pripravljen.get((zw, zh)) or naredi_risarja(zw, zh, n, svetlost(), tema_za(stanje), stanje.nast["lang"])
    log("Podoba pripravljena (%d×%d na %d,%d)" % (risar.w, risar.h, risar.x0, risar.y0))
    tema_risarja = tema_za(stanje)
    stanje.zagon_t = time.time()                               # preizkus kazalcev in lučk se začne, ko se pokaže števec

    def pocisti_radio():                                       # radio, ki je ostal od prejšnjega zagona
        try:
            subprocess.run(["pkill", "-f", "force-media-title=hymer-radio"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        except (OSError, subprocess.SubprocessError):
            pass
    threading.Thread(target=pocisti_radio, daemon=True).start()
    zadnji = time.time()
    prva, meni_prej, okno_menija = True, False, MeniOkno()
    stevec, t_izris, t_porocilo, t_stanje, t_celo, zadnja_stran = 0, 0.0, time.time(), 0.0, time.time(), "drive"
    try:
        while True:
            if zaslon.konec_zahtevan():
                return
            zdaj = time.time()
            if stanje.ukazi:                                       # ukazi z daljinca
                with stanje.z:
                    cakajo, stanje.ukazi = stanje.ukazi, []
                znova = False
                for cmd, arg in cakajo:
                    if cmd not in ("_stanje", "knob"):
                        log("Ukaz:", cmd, repr(arg)[:40])
                    if stanje.ukaz(cmd, arg, zdaj):
                        znova = True
                if znova:                                          # več ukazov hkrati (hitro vrtenje gumba): podobo sestavi enkrat
                    stanje.sv_caka = None
                    utrip(GRADI)                                       # menjava podobe sme trajati dlje kot ena slika
                    risar = naredi_risarja(zw, zh, n, svetlost(), tema_za(stanje), stanje.nast["lang"])   # nočni način, nova tema ali jezik
                    risar.vse_znova()                              # nova podoba čez staro, brez vmesne črnine
                    t_celo = 0.0
                izhod.put({"state": stanje.za_daljinec(zdaj)})
                t_stanje = zdaj
            elif zdaj - t_stanje > 3:                              # kot localPush v brskalniku: daljinec vidi tudi samodejne spremembe
                t_stanje = zdaj
                while izhod.qsize() > 5:                           # most ni povezan: ne kopiči
                    try:
                        izhod.get_nowait()
                    except queue.Empty:
                        break
                izhod.put({"state": stanje.za_daljinec(zdaj)})
            while stanje.za_most:                                  # meni: kilometri in umeritve
                izhod.put(stanje.za_most.pop(0))
            if stanje.svetlost_zrela(zdaj):                        # gumb se je umiril: podoba z novo svetlostjo
                utrip(GRADI)                                       # menjava podobe sme trajati dlje kot ena slika
                risar = naredi_risarja(zw, zh, n, svetlost(), tema_za(stanje), stanje.nast["lang"])
                risar.vse_znova()
                t_celo = 0.0
            st = stanje.korak(zdaj - zadnji, zdaj)
            zadnji = zdaj
            if stanje.cas_za_posodobitev(zdaj):
                log("Nameščam različico", stanje.posod.pripravljena, "– ponovni zagon")
                return                                             # zagon_stevca.sh aplikacijo zažene znova
            t0 = time.time()
            obnovi = not prva and (t_celo == 0.0 or (isinstance(zaslon, ZaslonFB) and zdaj - t_celo > 2.0))
            if obnovi:                                             # zaslonski pomnilnik si delimo s konzolo: vsaki 2 s nariši vse znova
                risar.vse_znova()
            if tema_za(stanje) != tema_risarja:                   # začetek ali konec navigacije: Original 1991 ↔ izbrana tema
                utrip(GRADI)                                       # menjava podobe sme trajati dlje kot ena slika
                risar = naredi_risarja(zw, zh, n, svetlost(), tema_za(stanje), stanje.nast["lang"])
                risar.vse_znova()
                obnovi = not prva
            tema_risarja = tema_za(stanje)
            if meni_prej and not st.get("meni"):                   # meni se je zaprl: podobo pod njim nariši znova
                risar.vse_znova()
            meni_prej = bool(st.get("meni"))
            kosi = okno_menija.cez(risar.kosi(st), st.get("meni"), risar.w, risar.h, svetlost())
            if obnovi or prva:
                t_celo = zdaj
            if obnovi:                                             # in počrni pasove okoli podobe
                for bx, by, bw, bh in ((0, 0, zw, risar.y0), (0, risar.y0 + risar.h, zw, zh - risar.y0 - risar.h),
                                       (0, risar.y0, risar.x0, risar.h), (risar.x0 + risar.w, risar.y0, zw - risar.x0 - risar.w, risar.h)):
                    if bw > 0 and bh > 0:
                        zaslon.narisi(bx, by, Image.new("RGB", (bw, bh), (0, 0, 0)))
            if prva:
                zaslon.crno()
            okna = []
            for x, y, im in kosi:
                zaslon.narisi(risar.x0 + x, risar.y0 + y, im)
                okna.append((risar.x0 + x, risar.y0 + y, im.size[0], im.size[1]))
            if prva:
                zaslon.pokazi()
                prva = False
                log("Števec na zaslonu")
            elif okna:
                zaslon.pokazi(okna)
            utrip()                                                # slika je narisana
            t_izris += time.time() - t0
            stevec += 1
            if stanje.stran != zadnja_stran:
                zadnja_stran = stanje.stran
                log("Stran na zaslonu:", zadnja_stran)
            if zdaj - t_porocilo > 30:
                log("izris %.1f ms na sliko, %.0f slik/s · zgoraj: %s" % (1000 * t_izris / stevec, stevec / (zdaj - t_porocilo), (st.get("vrh") or "–")[:40])
                    + (" · zemljevid: %s, %.0f ms, %d ploščic%s" % (_ZEM[0].stanje or "–", _ZEM[0].ms, len(_ZEM[0].plo), " · " + _ZEM[0].zadnja_napaka if _ZEM[0].zadnja_napaka and _ZEM[0].stanje != "ok" else "") if _ZEM and _ZEM[0] and _ZEM[0].ms is not None else ""))
                stevec, t_izris, t_porocilo = 0, 0.0, zdaj
            zaslon.cakaj(zdaj)
    finally:
        ustavi.set()
        stanje.radio.ustavi()
        stanje.kamera.vklopi(False)
        zaslon.zapri()


def main(argv):
    def arg(ime):
        return argv[argv.index(ime) + 1] if ime in argv and argv.index(ime) + 1 < len(argv) else None
    vel = (arg("--zaslon") or "1920x720").lower().split("x")
    zw, zh = int(vel[0]), int(vel[1])
    n = nastavitve()
    if "--tovis" in argv:
        n = dict(n, tovis=True)
    demo = {}
    for kos in (arg("--demo") or "").split(","):
        if "=" in kos:
            k, v = kos.split("=", 1)
            demo[k.strip()] = [x for x in v.split("+") if x] if k.strip() == "lamps" else float(v)
    jez = next((x[0] for x in JEZIKI if "--" + x[0] in argv), "sl")
    if "--png" in argv or "--hitrost" in argv:
        t0 = time.time()
        r = naredi_risarja(zw, zh, n, 1.0, arg("--tema"), jez)
        priprava = time.time() - t0
        st = Stanje()
        if "--noc" in argv:
            r = naredi_risarja(zw, zh, n, .55, arg("--tema"), jez)
        st.nast.d["lang"] = jez
        o = {k: v for k, v in demo.items() if k != "lamps"}
        o["lamps"] = {k: True for k in demo.get("lamps", [])}
        st.sprejmi(o, 1000.0)
        for _ in range(400):
            d = st.korak(.033, 1000.5)
        if "opomba" in demo or arg("--opomba"):
            d["opomba"] = arg("--opomba") or ""
        if "--hitrost" in argv:
            r.zaplate(d, 0.0)
            t0 = time.time()
            for i in range(120):
                d["speed"] = 30 + i * 1.0; d["rpm"] = 1 + i * .02; d["fuel"] = .3 + i * .002
                for x, y, im in r.zaplate(d, 0.0):
                    im.tobytes()
            t1 = (time.time() - t0) / 120 * 1000
            t0 = time.time()
            for i in range(20):
                d["trip"] = i * .1
                for x, y, im in r.zaplate(d, 0.0):
                    im.tobytes()
            t2 = (time.time() - t0) / 20 * 1000
            t0 = time.time()
            for i in range(200):
                r.zaplate(d, 0.0)
            t3 = (time.time() - t0) / 200 * 1000
            print("priprava %.2f s · gibanje kazalcev %.1f ms na sliko · sprememba napisa %.1f ms · mirovanje %.2f ms  (%d×%d)" % (priprava, t1, t2, t3, r.w, r.h))
        if "--png" in argv:
            cela = Image.new("RGB", (zw, zh), (0, 0, 0))
            cela.paste(r.uvodna() if "--uvod" in argv else r.narisi(d, 0.0), (r.x0, r.y0))
            cela.save(arg("--png"))
            print("shranjeno", arg("--png"), "polje", r.x0, r.y0, r.w, r.h)
        return
    tek_zaslon()


if __name__ == "__main__":
    main(sys.argv[1:])
