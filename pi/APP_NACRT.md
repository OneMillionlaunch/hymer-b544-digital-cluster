# Samostojna aplikacija števca – načrt in stanje

Datoteka: `pi/stevec_app.py` (števec brez brskalnika). Števec v brskalniku (`dashboard/index.html`) ostane nedotaknjen.
Naročilo uporabnika (17. 12. 2026 zvečer): dodati vse funkcije iz brskalnika razen desnega pasu; delo ponoči do 8:00.

## Pravila
- Ne pošiljaj na GitHub. Ne spreminjaj `index.html`, razen če je nujno.
- Po vsaki točki: `python3 pi/test_merilnik.py`, `python3 pi/test_stevec_app.py`, izris PNG in pogled slike.
- Knjižnice pygame tukaj ni: zaslonski del se preverja samo z nadomestkom. To povej v poročilu.
- Podoba v aplikaciji je oblikovalčeva celotna slika (»retroskin«), ki je v index.html prisotna, a je v seznamu tem ni.
  Uporabnik mora jutri povedati, ali je to prava podoba ali hoče videz teme, ki jo uporablja v brskalniku.

## Stanje
- [x] 0.1 Osnova: podoba, kazalci, kilometri, lučke, opombe, napis HYMERMOBIL, preklop app/brskalnik, samodejni povratek na brskalnik
- [x] 0.2 Prvi sklop: zagonski preizkus kazalcev in lučk, strani s podatki, dnevni računalnik, nočni način, jezik SL/EN,
      ukazi z daljinca (night, lang, boot, service, sentry/voice/auto se shranijo; page/theme/side/radio javijo »še ni narejeno«),
      stanje za daljinec, PIN daljinca na vrhu, servisni opomniki, app_stanje.json. Test: pi/test_stevec_app.py (32 preverb).
- [x] 0.3 Opozorila: rdeča vrstica čez vrh (pravila iz v3tick + engineAlerts: olje, pregrevanje, nivo, glava, varovalke,
      EGT, tlak olja pod mejo, hitro naraščanje temperature, alternator, tlak pnevmatik, Pi), manjkajoč podatek na vrhu,
      zgodovina (app_zgodovina.json), dnevnik vožnje, glas prek espeak-ng (če je nameščen; ni preizkušeno z zvokom), prevodi EN.
- [x] 0.4 Strani SERVIS, HLAJENJE, KAMP (baterija, voda, plin, libela), NASTAVITVE: cele strani s tremi karticami,
      rdeča vrstica opozoril ostane, ob speljevanju se sam vrne števec. V daljinec in most dodan gumb Hlajenje (page cool),
      v index.html ena beseda, da gumb deluje tudi v brskalniku (ni preizkušeno v brskalniku). Meje zaščite motorja so samo
      prikazane (spreminjanje z daljinca še ni). Smer mehurčka libele ni preverjena s pravim tipalom.
- [x] 0.5 Radio: mpv / cvlc / ffplay kot ločen program, privzete postaje kot v brskalniku ali radio.json, ukazi play/stop/next/številka,
      izbrana postaja se shrani, ob izpadu poskusi znova čez 15 s, ime postaje v vrstici s podatki. Z zvokom ni preizkušeno.
      namesti.sh mora namestiti mpv (dodano).
- [x] 0.6 Varovanje ob parkiranju: enaki pogoji kot sentryTick (motor ugasnjen, ročna zavora, 10 s mirovanja), gibanje -> zgodovina,
      sporočilo, glas, največ enkrat na minuto, preizkus z daljinca. Obvestilo na telefon gre prek Smer (POST /sentry), a samo če sta
      v nastavitve.json naslov "smer" in v app_stanje.json ključ "ckey" – POVEZOVANJA TELEFONA (koda za Smer) aplikacija še nima (pride z 0.8).
- [x] 0.7 Samodejna posodobitev (razred Posodobitev): podoba index.html prek /cluster/ver + /cluster/app kot pi_loader; aplikacija prek
      /cluster/appver + /cluster/apppy – TEH DVEH NASLOVOV STREŽNIK SMER ŠE NIMA (dodati v Worker samo z Danielovim OK). Preverba pred
      zamenjavo (prevod + poskusni izris), stara datoteka ostane *.prejsnja, ponovni zagon šele po 30 s mirovanja na strani števca.
- [x] 0.8 Navigacija BREZ ZEMLJEVIDA (razred Navigacija, enaka računica kot rnLocate/rnStep): pot kot črta s smerjo vožnje gor, naslednji
      zavoj, razdalja, ulica, prihod, omejitev, radar, izven poti, ocena lege brez GPS; hitrost in prižgane lučke ostanejo na strani.
      Razred Smer: seznanitev telefona s kodo (pair/wait), pot (/cluster?t=), ukazi s telefona (cmd/poll), stanje (state). GPS paket mostu se zdaj sprejme.
      Ni: zemljevid (MapLibre v aplikaciji ne gre), podvozi, prijave voznikov, vreme, bencinske, prosti način z zemljevidom, glasovna navodila.
      Preizkušeno samo z lažnim strežnikom in izmišljeno potjo – ne s pravo potjo iz Smeri.
- [x] 0.9 Kamera (razred Kamera, OpenCV VideoCapture, naprava iz nastavitve.json "kamera", privzeto 0): bere samo, ko je stran odprta;
      samodejno ob vzvratni ali smerniku pod 10 km/h (enako kot v3tick), vrnitev na prejšnjo stran; vodila pri vzvratni (približna,
      neumerjena); razdalja do ovire; NI VIDEA / NI SIGNALA / ZAMRZNJENA SLIKA, ponovni poskus na 5 s. Ptičje perspektive 360° ni
      (to sestavi enota AVM; aplikacija kaže njen izhod). Preizkušeno samo z lažnim virom sličic – ne s pravim zajemnikom.
- [ ] 1.0 Druge teme (original, gotham, knight, vfd, retro, premium, turbo, minimal, center, arcs, race, bars): vsaka je svoja risba v SVG

## Dnevnik
- 17. 12. 20:45 – 0.1 končana. Izris 1920×720: ~19 ms na sliko med gibanjem vseh kazalcev (v oblaku, ne na Pi-ju). Logika: 16/17 preverb (ena je bila napačno pričakovana številka v testu).
- 17. 12. 21:05 – 0.2 končana, 32/32 preverb (z nadomestkom pygame), merilnik 37/37. Naslednje: 0.3 opozorila.
- 17. 12. 21:20 – 0.3 končana, 46 preverb. Naslednje: 0.4 strani SERVIS / HLAJENJE / KAMP / NASTAVITVE (ukaz page z daljinca; zdaj javi »še ni narejeno«).
- 17. 12. 21:10 – 0.4 končana. Naslednje: 0.5 radio (mpv/cvlc, seznam RADIO iz index.html, ukaz radio z daljinca).
- 17. 12. 21:10 – 0.5 končana. Naslednje: 0.6 varovanje ob parkiranju (sentry) – poglej sentryEvent v index.html.
- 17. 12. 21:15 – 0.6 končana. Naslednje: 0.7 samodejna posodobitev (poglej, kako to dela pi_loader.py / index.html).
- 17. 12. 21:20 – 0.7 končana. Naslednje: 0.8 navigacija (največji kos: poglej, kako index.html dobi pot iz Smer – ckPost, pairWait, nav stran).
- 17. 12. 21:12 – Z Danielovim OK dodana naslova /cluster/appver in /cluster/apppy v Worker gentle-salad-1efe (živa koda, ne lokalna kopija).
  Prejšnja različica Workerja: 665745fa-2d38-4678-9966-b9583813ec70 (za vrnitev). Preverjeno: /cluster/appver vrne {"ver":""}, /cluster/ver še 10.5,
  vezave in urnik nespremenjeni. POZOR: hymernav/worker.js v repozitoriju je starejši od žive kode (4. 12. proti 14. 12.) – ne nameščaj ga čez živo.
  Na strežnik še ni naložena nobena aplikacija (naloži se šele po preizkusu na Pi-ju).
- 17. 12. 21:30 – 0.8 končana (brez zemljevida). Naslednje: 0.9 kamera (USB video prek pygame.camera / v4l2; samodejno ob vzvratni in smerniku pod 10 km/h).
- 17. 12. 21:35 – 0.9 končana, 140 preverb. Ostane samo 1.0 (druge teme) – vsaka tema je svoja risba; pred tem raje pregled kode in navodila za preizkus na Pi-ju.
- 17. 12. 21:55 – pregled kode: brez nedefiniranih imen; radio se ob ponovnem zagonu počisti (pkill po naslovu hymer-radio); napisana navodila pi/APP_PREIZKUS.md.
  Naslednje (če je čas): pregled robnih primerov (prazen/pokvarjen app_stanje.json, zelo majhen zaslon, tovis), meritve hitrosti izrisa strani kamere.
- 17. 12. 21:52 – pregledano: povezava z mostom (poslusaj) in pošiljanje stanja daljincu. NAJDENO: stanje se je pošiljalo samo po ukazu z daljinca,
  zato telefon ne bi videl samodejnih sprememb (navigacija, kamera, izpad radia). Popravljeno: pošilja vsake 3 s kot brskalnik. Naslednjič preglej: Stanje.korak + dnevni računalnik.
- 17. 12. 22:25 – pregledano: Stanje.korak in dnevni računalnik. NAJDENO: povprečna hitrost je delila shranjeni dnevni števec s časom te seje (po ponovnem
  zagonu nesmiselno, npr. 9000 km/h). Popravljeno v aplikaciji (kilometri te vožnje). ISTA NAPAKA JE V index.html (vrstica INFO »Vožnja«) – ni popravljena,
  povej Danielu. Opomba: »od tankanja« se ob ponovnem zagonu začne znova (enako kot v brskalniku). Naslednjič preglej: Risar._osnova in zaplate (lučke, napisi).
- 17. 12. 22:55 – pregledano: Risar._osnova (lučke, napisi) in znaki v pisavi (vsi uporabljeni so v Liberation Sans Narrow). NAJDENO: brez tipala je števec kazal
  »40 °C« in doseg »0 km«, kot da sta izmerjena. Popravljeno: črtica. Naslednjič preglej: merilnik.py robne primere (ura nazaj, zelo dolg izpad) in pi_bridge spremembe.
- 17. 12. 23:25 – pregledano: merilnik.py robni primeri. Skok ure nazaj (−500 s) in naprej (+1 leto): kilometri štejejo normalno, brez skoka. NaN, negativno,
  niz, None, True, 1e9 kot hitrost: brez izjeme, kilometri nespremenjeni. Obe datoteki stanja pokvarjeni: začne z 0 in »ni vnesen« (zadnji ročni vnos ostane v
  kilometri_dnevnik.csv – samodejne obnovitve iz dnevnika ni). Napak ni. Naslednjič preglej: pi_bridge.py spremembe (meril_loop, ukazi) še enkrat z branjem kode.
- 17. 12. 23:55 – pregledano z branjem: vse spremembe v pi_bridge.py (merilnik, GPS/NMEA, meril_loop, zastavica odoUnset). Napak ni. Zastavica odoUnset se
  pošilja samo, dokler kilometri niso vneseni; števec in aplikacija jo po 2 s brez osvežitve sama opustita. Naslednjič preglej: daljinec.html (novi razdelki) z branjem.
- 18. 12. 00:25 – pregledano: daljinec.html in index.html – sintaksa vseh skript (node --check) v redu; gumb Hlajenje je v seznamu strani, označi se po polju page,
  ki ga pošiljata aplikacija in brskalnik. Napak ni. Naslednjič preglej: namesti.sh in izberi_stevec.sh (branje, bash -n, vrstni red korakov).
- 18. 12. 00:58 – pregledano: namesti.sh, izberi_stevec.sh (bash -n v redu). NAJDENO: vseh pet paketov aplikacije se je nameščalo z enim ukazom – če bi eden
  manjkal (npr. python3-opencv), se ne bi namestil nobeden, tudi pygame ne. Popravljeno: pygame+pil skupaj, ostali trije vsak posebej.
  VSI DELI SO PREGLEDANI (most, merilnik, aplikacija po delih, daljinec, skripte). Od tu naprej samo preverbe.
- 18. 12. 01:27 – preverbe v redu; ker ni več kaj pregledati, je namesto polurnih pregledov nastavljen en opomnik ob 08:00 za končno poročilo.
- 18. 12. 05:55 – NOVO (Daniel naročil ob 05:44): glasovni ukazi v angleščini. pi/glas.py (razberi, Zbujanje s sprožilno besedo "camper"/"computer", Poslusalec = arecord + Vosk
  z omejeno slovnico), most: ukaz "say" s telefona + glas_loop (nastavitve.json "glas": true), daljinec: gumb z mikrofonom + polje za vtipkan ukaz, aplikacija pokaže
  »Poslušam …« / »Glasovni ukaz: …«. Preverbe: pi/test_glas.py 48, aplikacija 144. NI preizkušeno z glasom (ni mikrofona, vosk tukaj ni nameščen). Števec v brskalniku
  povratnega sporočila ne pokaže (index.html ni spremenjen). "Navigate to <kraj>" ni podprto. Mikrofon v daljincu dela samo na https (lokalni daljinec je http).
- 18. 12. – Daniel poslal risbo CDTech 12,3" (1232035-LCM): 301,0×123,9×6,83 mm, AA 292,03×109,51, 1200 nit, −30…+80 °C, LVDS 50-pin, s ploščo HDMI. Čaka specifikacijo naslednji teden.
- 18. 12. 08:30 – Daniel: retro podoba je prava in glavna; ostale teme doda po izbiri (poslana pregledna lista 1–12, čakam številke). Povprečna hitrost zamenjana z
  NAJVEČJO hitrostjo vožnje v aplikaciji IN v index.html (TRIP.max, vrstica Vožnja, tema Osrednji merilnik »Max hitrost«); APPV v index.html ostane 10.5 (če bi ga
  dvignil, bi nalagalnik s strežnika povozil lokalno datoteko s starejšo). Prenos na Pi: prek oddaljene lupine. Mikrofon: preizkus, ko ga kupi; vprašal, ali gre na ploščo.
  Na posnetkih so teme 9, 10, 11 videti prekrite z desnim poljem merilnikov – preveri, ali je to napaka v index.html ali samo posnetek.

## 18. 12. dopoldne – teme v aplikaciji (A1.1)

Daniel je izbral teme 1, 4, 8, 9, 10. Vse so zdaj v aplikaciji, glavna ostane Retro.

- `RisarTema` bere paket slik iz `pi/teme/<tema>/` (`tema.json` + slike). Paketi so zajeti iz `dashboard/index.html`
  z brezglavim Chromom (`orodja/zajem.py`), zato je videz enak brskalniku.
- Graditelji: `orodja/tema_kazalci.py` (original), `orodja/tema_digitalna.py` (vfd, minimal), `orodja/tema_plasti.py` (center, arcs).
  Po spremembi videza v index.html je treba paket zgraditi znova.
- Vrste delov v paketu: kazalci (zasuk + nagib), celice (7-segmentne števke), stolpci, številke (velik napis s sijem),
  loki (odkrivanje slike ali risan lok s prelivom), napisi (levo / sredina / desno). `"plasti": true` = deli, ki se prekrivajo, se rišejo skupaj.
- Primerjava z brskalnikom pri istem stanju (hitrost 137, obrati 3,3): povprečna razlika 0,6–1,4 od 255, pod 1 % pik se razlikuje za več kot 40.
- Hitrost izrisa v peskovniku: 0,1–7 ms na sliko pri gibanju, 0 v mirovanju. Na Pi-ju še ni izmerjeno.
- `namesti.sh` kopira mapo `teme` in namesti `fonts-liberation` (pisava napisov v temah).
- Znano: napisi v ozadju tem 9 in 10 (VOŽNJA, Hladilna, Gorivo, ZUNAJ …) so del slike in ostanejo slovenski tudi pri angleškem jeziku.
  Posodobitev aplikacije prek strežnika prenese samo `stevec_app.py`, ne map s temami.
- Zajem: teme 9–11 so bile na prvem pregledu videti prekrite, ker je bil posnetek narejen med prehodom med temami; v brskalniku napake ni.

Popravek v `dashboard/index.html`: kazalca hitrosti in obratov sta bila v vseh temah z okroglimi merilniki zamenjana
(`needles` je bil sestavljen po vrstnem redu v dokumentu, ta pa se je obrnil, ko sta merilnika dobila svoji plasti). Zdaj sta izbrana po imenu.

### Angleščina v temah (18. 12., 09:45)
- Graditelji zajamejo tudi ozadje z `?lang=en`; če se razlikuje, ga shranijo kot `ozadje_en.png` (center, arcs). Aplikacija ga izbere po jeziku.
- Menjava jezika z daljinca sestavi podobo teme znova.
- V angleščini je decimalni znak pika in ločilo tisočic vejica (`nastavi_jezik`, velja za celo aplikacijo). Brskalniška verzija ima še vejico.

### 18. 12., 11:30 – Smer: zaslon »Števec v Hymerju« za aplikacijo
- Dodatek `orodja/smer_ckapp_patch.html` je vstavljen pred `</body>` v živo Smer (KV ključ `app:index`); prejšnja vsebina je v `app:index:bak-20261218`.
- Ko se števec javi z različico, ki se začne z A (aplikacija), zaslon pokaže samo 6 tem (z »Retro (glavna)«), doda stran Hlajenje in skrije Desni pas ter Posodobitev števca. Za brskalniški števec ostane vse enako.
- Če se Smer objavi znova iz druge mape, bo dodatek izginil – vstaviti ga je treba znova.

## 18. 12. – zemljevid na strani NAVIGACIJA (A1.2)
- Nov modul `zemljevid.py`: vektorske ploščice OpenFreeMap (stopnja 14, isti vir kot brskalniška različica), branje MVT v čistem Pythonu,
  risanje s Pillow v pogledu poševno naprej (ceste kot trakovi, stavbe s stenami do 330 m, voda, zelenje, megla v daljavi).
- Ploščice se prenašajo v ozadju in ostanejo v `zemljevid_cache` (stisnjene, največ 4000); ob poti se 25 km vnaprej prenesejo na kartico.
- Lega za prikaz teče med dvema legama GPS-a naprej s hitrostjo vozila (na poti po poti), smer se obrača mehko, med stanjem miruje.
- Brez povezave: isti pogled samo s potjo, napis »ni zemljevida (ni povezave)«. Izklop: `"zemljevid": false` v nastavitve.json.
- Ni še: imena ulic in krajev na zemljevidu, dnevne barve. Hitrost risanja na Pi-ju še ni izmerjena (dnevnik jo izpiše vsakih 30 s).

## 18. 12. zvečer – navigacija, kamp in kamera kot v brskalniku (A1.3)
- NAVIGACIJA (retro podoba): merilnika hitrosti in obratov se pomanjšata v spodnja kota (merilo 0,52, s kilometri), zemljevid je v okvirju
  `navFrame` na sredini, desni del (temperatura, gorivo, lučke) ostane. Napisi: naslednji zavoj zgoraj, omejitev levo zgoraj, prihod spodaj.
  Teme (A1.4): zemljevid v svojem polju, merilniki ostanejo vidni – original, VFD in minimal s pomanjšanima izrezoma v spodnjih kotih,
  osrednji merilnik z zemljevidom na levi, loki z zemljevidom na sredini za vrednostmi (RisarTema.NAV_TEME).
- KAMP: tri kartice kot v brskalniku – libela z risbo avtodoma in dvigom po kolesih, bivalni akumulator z vodo in plinom, temperature in servis.
  Ikone in risba so izrisane iz SVG v index.html in vdelane v stevec_app.py (KAMP_PNG), da pridejo tudi s samodejno posodobitvijo.
  »Kampi v bližini« so izpuščeni, ker so bili v brskalniku demo podatki. Risba avtodoma je brez napisa znamke.
- KAMERA: tri kartice – ptičja perspektiva (risba z razdaljo zadnjega tipala, ne video), izbrana kamera (slika z zajemnika, vodila pri vzvratni), manevriranje.
- Kamera se ne odpre več, ko utripata obe strani hkrati (vse štiri utripalke ali vozilo z eno lučko za smernike).
- Preverjeno samo s preizkusi in slikami na računalniku; na Pi-ju in v vozilu še ne.

## 23. 12. – obnovljeno delo z 22. 12. (Bluetooth tipala, paket posodobitve, nalaganje ESP32 s Pi-ja)
Lokalne spremembe z 22. 12. so se izgubile ob zamenjavi delovnega okolja (niso bile potisnjene). Napisano znova:
- `ble_senzorji.py` (Victron Instant Readout 0x02E1, Mopeka 0x0059), most `ble_loop`; števec: `house.ac`, vrstica »Razsmernik 230 V«,
  paketi z `"ble": true` ne štejejo kot živ ESP32. Preverbe: `test_ble.py`.
- Paket posodobitve (`Posodobitev._paket`, `/cluster/paketver` + `/cluster/paket`), orodje `orodja/naredi_paket.py`. Preverbe: `test_paket.py`.
  Naslova v Workerju Smer sta že v živo (22. 12., različica 0ad80eee); paket še ni naložen.
- `esp_nalaganje.py` + most `esp_zanka`, rezervacija vrat, obvestilo `espNalaganje`. Preverbe: `test_esp_nalaganje.py`.
- Most se po posodobitvi svojih datotek sam zažene znova, ko avtodom stoji 60 s.

## 29. 12. – meni z vrtljivim gumbom (A1.15)
- Držanje 1 s odpre meni (prej dan/noč), vrtenje izbira, pritisk potrdi, držanje = nazaj; po 10 s (vnos števil in potrditev 30 s) se zapre sam.
- V meniju: radio, dan/noč, tema, kamera, dnevni km, servis, varovanje, glas, samodejna kamera in zemljevid, jezik, umerjanje (kilometri, gorivo, temperatura, rezervoar, samo GPS, izbris).
- Med vožnjo samo radio in dan/noč; hitrost je izpisana v meniju. Nova rdeča lučka ali opozorilo meni zapre. Okno ne pokrije vrstice z lučkami.
- Kamere med vožnjo v meniju ni: stran kamere pokrije hitrost in jo program med vožnjo že zapira. Samodejni prikaz (vzvratna, smernik) ostane.
- Ukazi gredo po poti daljinca (Stanje.ukaz); kilometri in umeritve prek mostu: {"meril": {"cmd","arg"}} -> {"merilo": {"cmd","ok","kaj","stanje"}}.
- Preverjeno s testi in slikami, na pravem gumbu (plošča DIN + V6.1) še ne.
- A1.16: glasnost (0–100, korak 5) v meniju, tudi med vožnjo; pri mpv takoj prek --input-ipc-server, shranjena v app_stanje.json ("glasn"). Govorna opozorila nikoli tišja od 40.
  Ojačevalnika na ploščah ni in Pi 5 nima analognega izhoda: potreben je zunanji (USB zvočna kartica + 12 V ojačevalnik, ali izhod gonilnika zaslona, če ga ima).
- A1.17 (30. 12.): stražar slike – utrip iz zanke risanja (`strazar.py`), most ob zamrznitvi počrni zaslon in aplikacijo zažene znova. Ni še na Pi-ju.
- A1.18 (31. 12.): zaslon 12,3" 1920×720 je zapolnjen do robov. Teme z okroglimi merilniki imajo zanj svoje slike (`teme/<ime>/cel`, naredi jih `orodja/tema_cel.py`), ostale se raztegnejo. Ni še na Pi-ju.
- A1.19 (31. 12.): enote km ali milje (meni »Enote« in daljinec): hitrost, skale 0–90 mph (`mi.png`, `mi.json`; naredi jih `orodja/tema_mi.py`), stanje števca, doseg, navigacija v mi/yd, omejitve, poraba v mpg, vnos stanja v miljah. Shranjeno je vedno v km. Ni še na Pi-ju.
- A1.20 (31. 12.): italijanščina (meni »Jezik« je zdaj seznam, daljinec ima IT, glas espeak `it`, teme center/arcs/globina `ozadje_it.png`, naredi jih `orodja/tema_jeziki.py`). Prevod mora pregledati Italijan. Glasovni ukazi so še angleški. Ni še na Pi-ju.
- A1.21 (31. 12.): še nemščina, francoščina in španščina, enako kot italijanščina (slovarji `DE`, `FR`, `ES` v `PREVODI`; v daljincu izbira s seznama). Prevode mora pregledati domačin. Ni še na Pi-ju.
