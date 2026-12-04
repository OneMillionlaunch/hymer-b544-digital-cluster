/* Jezik števca: ?lang=en ali tipka E (shrani se). Slovenščina ostane privzeta. */
(function () {
  var qs = new URLSearchParams(location.search), ls = null;
  try { ls = window.localStorage; } catch (e) {}
  var LANG = qs.get('lang') || (ls && ls.getItem('lang')) || 'sl';
  if (qs.get('lang') && ls) try { ls.setItem('lang', LANG); } catch (e) {}
  window.HYMER_LANG = LANG;
  addEventListener('keydown', function (e) {
    if (e.target && e.target.matches && e.target.matches('input,select,textarea')) return;
    if (e.key.toLowerCase() === 'e' && !e.ctrlKey && !e.metaKey) {
      try { ls.setItem('lang', LANG === 'en' ? 'sl' : 'en'); } catch (er) {}
      var u = new URL(location.href); u.searchParams.delete('lang'); location.href = u.toString();
    }
  });
  if (LANG !== 'en') return;
  document.documentElement.lang = 'en';

  // datumi in ure v angleškem zapisu
  ['toLocaleDateString', 'toLocaleTimeString', 'toLocaleString'].forEach(function (f) {
    var o = Date.prototype[f];
    Date.prototype[f] = function (l, opt) { if (typeof l === 'string' && l.indexOf('sl') === 0) l = 'en-GB'; return o.call(this, l, opt); };
  });

  var D = [
    // hlajenje
    ['HLAJENJE', 'COOLING'],
    ['Temperatura in nivo', 'Temperature and level'],
    ['Glava motorja (dodatno tipalo)', 'Cylinder head (extra sensor)'],
    ['Nivo v posodi', 'Header tank level'],
    ['Ventilatorja', 'Fans'],
    ['sredinski · samodejno nad 88 °C', 'centre · auto above 88 °C'],
    ['zunanji · samodejno nad 96 °C', 'outer · auto above 96 °C'],
    ['Stanje in varnost', 'Status and safety'],
    ['Varovalka ventilator', 'Fan fuse'],
    ['Čas delovanja V1 / V2', 'Run time F1 / F2'],
    ['Krmilnik ventilatorjev ne odgovarja – deluje samo originalno termostikalo', 'Fan controller not responding – original thermo switch only'],
    ['Krmilnik', 'Controller'],
    ['Odziva se', 'Responding'],
    ['NE ODGOVARJA', 'NOT RESPONDING'],
    ['VRTI SE', 'RUNNING'],
    ['miruje', 'stopped'],
    ['Ventilator', 'Fan'],
    ['VKLOP', 'ON'],
    ['IZKLOP', 'OFF'],
    ['V redu', 'OK'],
    ['NIZEK!', 'LOW!'],
    ['PREGORELA / ni napetosti', 'BLOWN / no voltage'],
    ['Originalni termostikali ostaneta priklopljeni. Števec lahko ventilator samo dodatno vklopi – nikoli ga ne ugasne. Ročni vklop se po 20 min vrne na AUTO.', 'The original thermo switches stay connected. The cluster can only switch a fan on in addition – never off. Manual ON returns to AUTO after 20 min.'],
    ['GLAVA MOTORJA', 'CYLINDER HEAD'],
    [' – zmanjšajte obremenitev', ' – reduce load'],
    ['VAROVALKA VENTILATORJA', 'FAN FUSE'],
    [' – ventilator nima napajanja', ' – fan has no power'],
    ['Ni povezave s krmilnikom', 'No connection to controller'],
    ['88 · V1', '88 · F1'],
    ['96 · V2', '96 · F2'],
    // opozorila in stanja
    ['NIZEK TLAK OLJA – varno ustavite in ugasnite motor', 'LOW OIL PRESSURE – stop safely and switch off the engine'],
    ['NIZEK NIVO HLADILNE TEKOČINE – takoj ustavite', 'LOW COOLANT LEVEL – stop immediately'],
    ['TEMPERATURA HITRO NARAŠČA', 'TEMPERATURE RISING FAST'],
    [' °C – zmanjšajte obremenitev', ' °C – reduce load'],
    ['Uporabi neodvisne instrumente. Prikaz ni veljaven.', 'Use independent instruments. Display not valid.'],
    ['NI PODATKOV SENZORJEV', 'NO SENSOR DATA'],
    ['NI PODATKOV', 'NO DATA'],
    ['Med vožnjo ni na voljo', 'Not available while driving'],
    ['Kamera ni dovoljena brez veljavne nizke hitrosti', 'Camera not allowed without a valid low speed'],
    ['Test samo v demo načinu', 'Test only in demo mode'],
    ['Demo vklopljen', 'Demo on'], ['Demo izklopljen', 'Demo off'],
    ['Stranski pas vklopljen', 'Side panel on'], ['Stranski pas izklopljen', 'Side panel off'],
    ['Okvir odprtine 295 × 95 mm', 'Opening frame 295 × 95 mm'], ['Cel zaslon', 'Full screen'],
    ['Način TOVIS (1920×1080 prek adapterja)', 'TOVIS mode (1920×1080 via adapter)'], ['Običajni način', 'Normal mode'],
    ['Obvestila ni bilo mogoče poslati', 'Notification could not be sent'],
    ['Najprej poveži telefon (koda za Smer)', 'Pair your phone first (Smer code)'],
    ['Telefon povezan s števcem', 'Phone connected to the cluster'],
    ['KODA ZA SMER', 'SMER CODE'],
    ['Nova različica števca', 'New cluster version'], ['Nameščam različico', 'Installing version'], ['Na strežniku je različica', 'Server has version'],
    ['neznana lučka ali vrednost', 'unknown lamp or value'], ['napačna polja', 'wrong fields'], ['izven območja', 'out of range'],
    ['ni objekt', 'not an object'], ['ni da/ne', 'not yes/no'], ['ni JSON', 'not JSON'], ['pričakujem 4 tlake 0–10 bar', 'expecting 4 pressures 0–10 bar'],
    ['DEMO podatki niso meritve. Živi način zahteva senzorje in WebSocket (?ws=IP:vrata). Tipke: N navigacija, P kamp, R kamera, K tema, S servis, G nastavitve, A zagon, F celozaslonsko.',
     'DEMO data are not measurements. Live mode needs sensors and a WebSocket (?ws=IP:port). Keys: N navigation, P camp, R camera, K theme, S service, G settings, A start-up, F full screen.'],
    ['K tema · N navigacija · P parkirni način · R kamera · I podatki · D demo · L noč · T TOVIS · ↑↓←→ poravnava · O okvir · F celozaslonsko · S servis · G nastavitve · A zagon · J stranski pas · W/Q prikaz desno zgoraj/spodaj · Y/U radio · 1–8, Z–M lučke',
     'K theme · N navigation · P camp mode · R camera · I info · D demo · L night · T TOVIS · ↑↓←→ align · O frame · F full screen · S service · G settings · A start-up · J side panel · W/Q right panel top/bottom · Y/U radio · E language · 1–8, Z–M lamps'],
    ['DEMO / SIMULACIJA', 'DEMO / SIMULATION'],

    ['PREGREVANJE – varno ustavite', 'OVERHEATING – stop safely'],
    ['HITRO PADA TLAK – pnevmatika', 'PRESSURE DROPPING FAST – tyre'],
    ['Kamera samo pri mirovanju ali vzvratni vožnji', 'Camera only when stopped or reversing'],
    ['Izbiro pogleda upravlja AVM enota', 'View selection is handled by the AVM unit'],
    ['zaznano gibanje ob avtodomu', 'motion detected near the motorhome'],
    ['preizkus – zaznano gibanje', 'test – motion detected'],
    ['Vozilo v levem mrtvem kotu', 'Vehicle in left blind spot'], ['Vozilo v desnem mrtvem kotu', 'Vehicle in right blind spot'],
    ['Samodejni 360° vklopljen', 'Automatic 360° on'],
    ['Glasovna opozorila vklopljena', 'Voice warnings on'], ['Glasovna opozorila izklopljena', 'Voice warnings off'],
    ['Varovanje vklopljeno', 'Guard on'], ['Varovanje izklopljeno', 'Guard off'], ['Varovanje:', 'Guard:'],
    ['namestila se bo, ko bo avtodom parkiran', 'will install when the motorhome is parked'],
    ['Odprta bivalna vrata', 'Habitation door open'], ['Odprta vrata', 'Door open'],
    ['Napetost / polnjenje', 'Voltage / charging'], ['NAPETOST', 'VOLTAGE'],
    ['Temperatura olja', 'Oil temperature'], ['motor še hladen', 'engine still cold'],
    ['Nizek tlak olja', 'Low oil pressure'], ['TLAK OLJA', 'OIL PRESSURE'], ['Tlak olja', 'Oil pressure'],
    ['Bivalni del · diagnostika', 'Living area · diagnostics'], ['Simulacija vozila', 'Vehicle simulation'],
    ['Vzvratna prestava', 'Reverse gear'], ['Levi smernik', 'Left indicator'], ['Desni smernik', 'Right indicator'],
    ['Priklop 230 V', 'Mains 230 V'], ['Pregrevanje', 'Overheating'], ['Zadnja ovira (cm)', 'Rear obstacle (cm)'],
    ['Grelne svečke', 'Glow plugs'], ['Dolge luči', 'High beam'], ['Pozicijske luči', 'Position lights'], ['Zavore', 'Brakes'], ['zavore', 'brakes'],
    ['Polni se', 'Charging'], ['Zagonski', 'Starter'], ['bivalni', 'leisure'], ['pretvorba', 'converted'], ['meja', 'limit'],
    ['Hitrost', 'Speed'], ['Obrati', 'Engine speed'], ['Baterija', 'Battery'], ['Voda', 'Water'],
    ['3D · SAMO POT', '3D · ROUTE ONLY'], ['3D · ZEMLJEVID', '3D · MAP'], ['Pot iz Smeri:', 'Route from Smer:'],
    ['Demo pogled', 'Demo view'], ['Opozorilo:', 'Warning:'], ['ovira', 'obstacle'], ['tukaj', 'here'],
    ['Vidne vrstice:', 'Visible rows:'], ['Širina (okroglost):', 'Width (roundness):'], ['Višina števca', 'Cluster height'], ['Širina števca', 'Cluster width'],
    ['Parkirni način', 'Camp mode'], ['gorivo', 'fuel'],
    // meni
    ['VOŽNJA', 'DRIVE'], ['KAMP', 'CAMP'], ['SERVIS', 'SERVICE'], ['NASTAVITVE', 'SETTINGS'], ['TEMA', 'THEME'],
    // teme
    ['Osrednji merilnik', 'Centre gauge'], ['Odprti loki', 'Open arcs'], ['Dirkalna', 'Racing'], ['Pasovna', 'Bars'], ['Jantarna', 'Amber'],
    ['Tema:', 'Theme:'],
    // vožnja
    ['Poraba', 'Consumption'], ['doseg', 'range'], ['Doseg', 'Range'], ['Pnevmatike', 'Tyres'],
    ['Motor · živi vhodi', 'Engine · live inputs'], ['Motor', 'Engine'], ['izpuh', 'exhaust'],
    ['Višina', 'Altitude'], ['naklon', 'grade'], ['Od tankanja', 'Since refuel'],
    ['Vožnja', 'Trip'], ['dnevni', 'trip'], ['Dnevni', 'Trip'], ['SKUPAJ', 'TOTAL'], ['Čas vožnje', 'Driving time'], ['Ø hitrost', 'Avg speed'],
    ['Turbo – največ ta vožnja', 'Turbo – max this trip'],
    ['Nivo hladilne tekočine', 'Coolant level'], ['Hladilna tekočina', 'Coolant'], ['HLADILNA', 'COOLANT'], ['Hladilna', 'Coolant'],
    ['Zračni filter', 'Air filter'], ['GORIVO', 'FUEL'], ['Gorivo', 'Fuel'], ['OLJE', 'OIL'],
    ['ŽIVI NAČIN', 'LIVE MODE'], ['ŽIVI PODATKI', 'LIVE DATA'],
    ['Zunaj', 'Outside'], ['ZUNAJ', 'OUTSIDE'], ['Znotraj', 'Inside'], ['Hladilnik', 'Fridge'],
    ['Možna poledica', 'Possible ice'], ['Nevarnost zmrzali', 'Frost risk'], ['dež', 'rain'], ['veter', 'wind'],
    // navigacija
    ['Cilj na desni', 'Destination on the right'], ['Cilj na levi', 'Destination on the left'],
    ['Desno na', 'Turn right onto'], ['Levo na', 'Turn left onto'], ['Naravnost', 'Straight on'],
    ['Navigacija končana', 'Navigation finished'], ['Ni dogodkov na poti', 'No events on route'],
    ['GPS / POT NI NA VOLJO', 'GPS / ROUTE NOT AVAILABLE'], ['GPS / pot ni na voljo', 'GPS / route not available'],
    ['NA POTI', 'ON ROUTE'], ['Nizek podvoz', 'Low bridge'], ['Podvoz', 'Bridge'], ['avtodom', 'motorhome'],
    ['Nevarnost na cesti', 'Road hazard'], ['Nesreča', 'Accident'], ['najcenejši', 'cheapest'],
    ['Prihod', 'Arrival'], ['Cilj', 'Destination'], ['cilj', 'destination'], ['čez', 'in'],
    // kamp
    ['Libela – ravnanje vozila', 'Level – vehicle levelling'], ['LIBELA – RAVNANJE VOZILA', 'LEVEL – VEHICLE LEVELLING'],
    ['Bivalni akumulator', 'Leisure battery'], ['BIVALNI AKUMULATOR', 'LEISURE BATTERY'],
    ['Zdrži še', 'Lasts'], ['dni', 'days'], ['Sončne celice', 'Solar'],
    ['Čista voda', 'Fresh water'], ['Odpadna voda', 'Waste water'], ['Plin', 'Gas'],
    ['Temperature', 'Temperatures'], ['TEMPERATURE', 'TEMPERATURES'],
    ['Menjava olja čez', 'Oil change in'], ['Tehnični pregled', 'Inspection due'],
    ['Kampi v bližini', 'Campsites nearby'], ['KAMPI V BLIŽINI', 'CAMPSITES NEARBY'], ['Kamp', 'Camp'],
    ['(demo podatki)', '(demo data)'], ['demo podatki', 'demo data'],
    ['levo–desno', 'left–right'], ['spredaj–zadaj', 'front–rear'], ['Podloži označena kolesa', 'Chock the marked wheels'],
    ['Vozilo je ravno', 'Vehicle is level'], ['Bočni naklon (°)', 'Side tilt (°)'], ['Vzdolžni naklon (°)', 'Fore-aft tilt (°)'],
    ['Bočni naklon', 'Side tilt'], ['Vzdolžni naklon', 'Fore-aft tilt'], ['Uporabi nastavljen naklon', 'Use set tilt'],
    ['Odpri libelo', 'Open level'], ['Odpri kamere', 'Open cameras'], ['Parkiranje in niveliranje', 'Parking & levelling'],
    ['Izvlečena stopnica', 'Step extended'], ['Preizkusi varovanje', 'Test guard'], ['VAROVANJE', 'GUARD'],
    ['korekcija libele uporablja približne mere', 'level correction uses approximate dimensions'],
    // kamere
    ['360° · ptičja perspektiva', "360° · bird's-eye view"], ['Izbrana kamera', 'Selected camera'], ['Manevriranje', 'Manoeuvring'],
    ['Prestava', 'Gear'], ['Zadnja ovira', 'Rear obstacle'], ['Priključi USB video', 'Connect USB video'],
    ['DEMO · ilustracija, ne dejanski video', 'DEMO · illustration, not real video'],
    ['demo – pravi video bo s kamere na Raspberry Pi', 'demo – real video will come from the camera on the Raspberry Pi'],
    ['Enota AVM mora sama sestaviti in kalibrirati štiri kamere. USB prikaz sprejme izhod enote; izbira pogleda je v demo načinu simulirana.',
     'The AVM unit stitches and calibrates the four cameras itself. The USB view takes the unit output; view selection is simulated in demo mode.'],
    ['360° sestavljeno sliko priključi prek AVM video izhoda', 'Connect the stitched 360° image via the AVM video output'],
    ['Samodejni prikaz kamer (vzvratna, smernik pod 10 km/h)', 'Automatic camera view (reverse, indicator below 10 km/h)'],
    ['Samodejni 360° izklopljen', 'Automatic 360° off'], ['NI SLIKE – čakam na video', 'NO IMAGE – waiting for video'],
    ['NI SIGNALA – kamera izklopljena', 'NO SIGNAL – camera off'], ['ZAMRZNJENA SLIKA – ni novih sličic', 'FROZEN IMAGE – no new frames'],
    ['Video ni dosegljiv – preveri dovoljenja in USB zajemnik', 'Video unavailable – check permissions and the USB capture'],
    ['USB priklop · slika sveža', 'USB connected · image fresh'], ['NI VIDEA', 'NO VIDEO'],
    ['VZVRATNA KAMERA', 'REVERSE CAMERA'], ['DESNA KAMERA', 'RIGHT CAMERA'], ['LEVA KAMERA', 'LEFT CAMERA'], ['KAMERA', 'CAMERA'],
    ['vzvratna kamera', 'reverse camera'], ['ptičja', "bird's-eye"],
    ['SPREDAJ', 'FRONT'], ['ZADAJ', 'REAR'], ['LEVO', 'LEFT'], ['DESNO', 'RIGHT'],
    // servis in nastavitve
    ['Sistem in dogodki', 'System & events'], ['Starost podatkov', 'Data age'], ['Pi temperatura', 'Pi temperature'],
    ['Zavrnjeni podatki', 'Rejected data'], ['Povezava', 'Connection'], ['Test lučk (demo)', 'Lamp test (demo)'], ['Izvozi dnevnik', 'Export log'],
    ['Glasovna opozorila', 'Voice warnings'], ['Varovanje ob parkiranju (obvestilo na telefon)', 'Parking guard (phone notification)'],
    ['Zaščita motorja – meje (nastavi po specifikaciji motorja)', 'Engine protection – limits (set per engine spec)'],
    ['EGT opozorilo (°C)', 'EGT warning (°C)'], ['Tlak olja v prostem teku (bar)', 'Oil pressure at idle (bar)'],
    ['Tlak olja nad 1200 /min (bar)', 'Oil pressure above 1200 rpm (bar)'], ['Najmanjša napetost polnjenja (V)', 'Minimum charging voltage (V)'],
    ['Najhitrejši dovoljen dvig temperature (°C/s)', 'Max allowed temperature rise (°C/s)'],
    ['Dan / noč', 'Day / night'], ['Demo / živo', 'Demo / live'], ['Vozni način', 'Drive mode'],
    ['Nastavitve', 'Settings'], ['Servis', 'Service'], ['Navigacija', 'Navigation'],
    ['Mestna občina', 'Municipality of'], ['Občina', 'Municipality of'],
    // desni pas
    ['Nivo', 'Level'],
    ['BIVALNI DEL', 'HABITATION'],
    ['Napetost', 'Voltage'],
    ['Tok', 'Current'],
    ['Sončne', 'Solar'],
    ['Sveža voda', 'Fresh water'],
    ['Siva voda', 'Grey water'],
    ['PNEVMATIKE', 'TYRES'],
    ['MOTOR', 'ENGINE'],
    ['Olje', 'Oil'],
    ['Izpuh', 'Exhaust'],
    ['Turbo', 'Turbo'],
    ['Akumulator', 'Battery'],
    ['Tekočina', 'Coolant'],
    ['NIZEK', 'LOW'],
    ['Glava', 'Head'],
    ['Ventilator 1', 'Fan 1'],
    ['Ventilator 2', 'Fan 2'],
    ['izklop', 'off'],
    ['ROČNO', 'MANUAL'],
    ['IZKL.', 'OFF'],
    ['NAPAKA', 'FAULT'],
    ['POTOVANJE', 'TRIP'],
    ['od zagona', 'since start'],
    ['Prevoženo', 'Distance'],
    ['Povprečno', 'Average'],
    ['Dnevni števec', 'Trip meter'],
    ['NIVELACIJA', 'LEVELLING'],
    ['VODORAVNO', 'LEVEL'],
    ['PORAVNAJ', 'ADJUST'],
    ['Bočno', 'Side'],
    ['Vzdolžno', 'Length'],
    ['KOLEDAR', 'CALENDAR'],
    ['teden', 'week'],
    ['ustavljen', 'stopped'],
    ['predvaja', 'playing'],
    ['nalaganje', 'loading'],
    ['ni povezave', 'no connection'],
    ['ni zvoka', 'no sound'],
    ['SISTEM', 'SYSTEM'],
    ['ni priklopljen', 'not connected'],
    ['povezan', 'connected'],
    ['izpad', 'lost'],
    ['Procesor Pi', 'Pi CPU'],
    ['Različica', 'Version'],
    ['Delovanje', 'Uptime'],
    ['Način', 'Mode'],
    ['živi', 'live'],
    ['še do', 'remaining'],
    ['Olje in filter', 'Oil and filter'],
    ['Filter goriva', 'Fuel filter'],
    ['Zobati jermen', 'Timing belt'],
    ['nastavi', 'set'],
    ['ZAMUJENO', 'OVERDUE'],
    ['Najbližja', 'Nearest'],
    ['Najcenejša', 'Cheapest'],
    ['Črpalke', 'Stations'],
    ['vklopi navigacijo', 'start navigation'],
    ['PLIN', 'GAS'],
    ['jeklenka', 'cylinder'],
    ['Zamenjaj jeklenko', 'Replace cylinder'],
    ['Grelec in hladilnik', 'Heater and fridge'],
    ['NOTRANJOST', 'INTERIOR'],
    ['Notri', 'Inside'],
    ['Vrata', 'Door'],
    ['ODPRTA', 'OPEN'],
    ['zaprta', 'closed'],
    ['Elektrika 230 V', 'Mains 230 V'],
    ['priklopljena', 'connected'],
    ['AKTIVNO', 'ACTIVE'],
    ['vklopljeno', 'on'],
    ['izklopljeno', 'off'],
    ['Gibanje', 'Motion'],
    ['ZAZNANO', 'DETECTED'],
    ['Zadnji dogodek', 'Last event'],
    ['KOMPAS', 'COMPASS'],
    ['ni dogodkov', 'no events'],
    ['ni vklopljena', 'not active'],
    ['Ni poti', 'No route'],
    ['Navigacija ni vklopljena', 'Navigation not active'],
    ['Zgoraj', 'Top'],
    ['Spodaj', 'Bottom'],
    ['Radio ustavljen', 'Radio stopped'],
    ['DEMO – ESP32 ni priklopljen (miza)', 'DEMO – ESP32 not connected (bench)'],
    ['Ura in vreme', 'Clock and weather'],
    ['Motor in olje', 'Engine and oil'],
    ['Hlajenje', 'Cooling'],
    ['Bivalni del', 'Habitation'],
    ['Potovanje', 'Trip'],
    ['Nivelacija', 'Levelling'],
    ['Koledar', 'Calendar'],
    ['Sistem', 'System'],
    ['Servisni opomnik', 'Service reminder'],
    ['Doseg in črpalka', 'Range and fuel station'],
    ['Notranjost in hladilnik', 'Interior and fridge'],
    ['Varovanje', 'Security'],
    ['Navigacija – na poti', 'Navigation – on route'],
    ['Kompas', 'Compass'],
    ['Y vklop / izklop · U naslednja postaja', 'Y on / off · U next station'],
    // pomožne besede
    ['GOR', 'UP']
  ];
  var MAP = new Map(D);
  var esc = function (s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); };
  var keys = D.map(function (d) { return d[0]; }).sort(function (a, b) { return b.length - a.length; });
  var RE = new RegExp('(?<![\\p{L}])(' + keys.map(esc).join('|') + ')(?![\\p{L}])', 'gu');
  var CMP = { S: 'N', J: 'S', V: 'E', Z: 'W', SZ: 'NW', SV: 'NE', JZ: 'SW', JV: 'SE' };
  var cache = new Map();
  function tr(s) {
    if (!s || !/\p{L}{2}|^\s*[SJVZ]{1,2}\b/u.test(s)) return s;
    var c = cache.get(s); if (c !== undefined) return c;
    var out, m = s.match(/^(\s*)(SZ|SV|JZ|JV|S|J|V|Z)(\s*\d*°?.*)$/);
    if (m && /^\s*(SZ|SV|JZ|JV|S|J|V|Z)(\s+\d+°.*)?\s*$/.test(s)) out = m[1] + CMP[m[2]] + m[3];
    else out = s.replace(RE, function (w) { return MAP.get(w); });
    if (cache.size > 5000) cache.clear();
    cache.set(s, out); return out;
  }
  window.HYMER_TR = tr;
  var mine = new WeakMap();
  function fix(n) {
    if (n.nodeType === 3) {
      var p = n.parentNode; if (p && /^(SCRIPT|STYLE)$/.test(p.nodeName)) return;
      var v = n.nodeValue; if (mine.get(n) === v) return;
      var t = tr(v); if (t !== v) { n.nodeValue = t; } mine.set(n, n.nodeValue);
    } else if (n.nodeType === 1) {
      if (/^(SCRIPT|STYLE)$/.test(n.nodeName)) return;
      ['title', 'aria-label', 'placeholder'].forEach(function (a) { if (n.hasAttribute && n.hasAttribute(a)) { var v = n.getAttribute(a), t = tr(v); if (t !== v) n.setAttribute(a, t); } });
      for (var c = n.firstChild; c; c = c.nextSibling) fix(c);
    }
  }
  function start() {
    fix(document.body);
    new MutationObserver(function (ms) {
      for (var i = 0; i < ms.length; i++) {
        var m = ms[i];
        if (m.type === 'characterData') fix(m.target);
        else for (var j = 0; j < m.addedNodes.length; j++) fix(m.addedNodes[j]);
      }
    }).observe(document.body, { subtree: true, childList: true, characterData: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  // glasovna opozorila v angleščini
  if ('speechSynthesis' in window) {
    var sp = speechSynthesis.speak.bind(speechSynthesis);
    speechSynthesis.speak = function (u) { try { u.text = tr(u.text); u.lang = 'en-GB'; } catch (e) {} return sp(u); };
  }
})();
