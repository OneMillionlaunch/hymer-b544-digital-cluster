# Preizkus samostojne aplikacije na Pi-ju (prvič)

Nič od tega še ni teklo na pravem zaslonu. Preverjeno je samo z računom in izrisom v sliko (140 preverb).
Števec v brskalniku ostane in se vrne sam, če se aplikacija trikrat zapored sesuje.

## 1. Namestitev (enkrat)
Datoteke morajo biti na Pi-ju v mapi z namestitveno skripto: `stevec_app.py`, `merilnik.py`, `pi_bridge.py`, `daljinec.html`,
`izberi_stevec.sh`, `namesti.sh`, `index.html`, `splash.png`. Potem:

    bash namesti.sh

Skripta namesti še: python3-pygame, python3-pil, python3-opencv, mpv, espeak-ng.

## 2. Preklop
    bash ~/cockpit/izberi_stevec.sh app
    bash ~/cockpit/izberi_stevec.sh brskalnik

## 3. Če zaslon ostane črn ali se vrne brskalnik
    tail -40 ~/cockpit/stevec_app.log

## 4. Kaj pogledati (po vrsti)
1. Zagon: koliko sekund od vklopa do napisa HYMERMOBIL in do števca (primerjaj z brskalnikom).
2. Podoba: je slika prava in ostra, so kazalci na pravih mestih (0, 60, 120 km/h; 0, 3, 5 ×1000).
3. Gladkost kazalcev. V dnevniku je vsakih 30 s vrstica »izris … ms na sliko, … slik/s«. Cilj: vsaj 25 slik/s.
4. Daljinec na telefonu: nočni način, jezik, strani Servis / Hlajenje / Kamp / Nastavitve / Navigacija / Kamera, radio.
5. Opozorila: ugasnjen motor + kontakt -> lučke; rdeča vrstica ob lučki olja med tekom motorja.
6. Radio: ali se sliši (zvočni izhod Pi-ja), ali se ustavi ob preklopu na brskalnik.
7. Kamera: USB zajemnik priklopljen -> stran Kamera; vzvratna prestava jo odpre sama.
8. Smer: na zaslonu (ko stojiš) je KODA ZA SMER – vpiši jo v telefon. Aplikacija ima SVOJ ključ, ločen od brskalnika.
   Nato v Smeri zaženi pot: na števcu se mora odpreti navigacija (pot kot črta, brez zemljevida).
9. Libela na strani Kamp: nagni Pi/tipalo in poglej, ali gre mehurček v pravo smer (če ne, je treba obrniti predznak).

## 5. Znane razlike do brskalnika
- ena podoba (retro slika), brez drugih tem in brez desnega pasu
- navigacija brez zemljevida, brez podvozov, prijav voznikov, vremena, črpalk
- meje zaščite motorja se ne dajo spreminjati
- kamera: brez ptičje perspektive; vodila niso umerjena

## 6. Posodobitev prek strežnika
Strežnik Smer ima naslova /cluster/appver in /cluster/apppy, a nanj še ni naložena nobena aplikacija.
Naloži se šele, ko je aplikacija preizkušena na Pi-ju.
