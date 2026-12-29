# 1/2 DIN V1 (29. 12. 2026) – pokrov in plošča za zgornjo luknjo 86 x 69 mm
- Blenda 88 x 75 mm (pokrije 1 mm levo/desno in 3 mm zgoraj/spodaj), ohišje 85 x 65,6 mm, globina 35 mm (konektorji in kabli zadaj dodatno: skupaj računaj 60–70 mm).
- 2 + 2 vzmetna zoba, visoka 3 mm, stopničke 1,9 / 2,2 / 2,5 / 2,75 / 3,0 mm. Pod konicami so tanke nogice, po tisku jih odlomi.
- Na blendi vse kot na 1-DIN: Hymermobil, 5 lučk, tipka, vrtljivi gumb s puščico, USB-A, USB-C, napis USB. Črki o in b sta spredaj celi.
- Plošča 80 x 58 mm, 2 sloja, 75 delov, isti deli in isti razpored J1 kot DIN_V2; potrebuje glavno ploščo V6.1. Upori, kondenzatorji in varovalki so ZADAJ – sestavljanje na OBEH straneh.
- Pritrditev plošče: 4 vijaki M2,5 x 5–6 mm v stebričke.
- Preverjeno računsko: DRC 0 napak, 0 nepovezanih, stene komor se ne dotikajo delov, zobje se upognejo brez trka. NI natisnjeno, NI naročeno. Pri JLCPCB obvezno preglej lego in zasuk delov v predogledu.
- `Preizkus_HDIN_okvircka.stl`: samo okvir in zobje za preizkus v avtu.
- Izdelava: `python3 orodja/pokrov.py`; plošča: `orodja/design_hdin.py` -> gradi, usmeri.sh 400, uvoz, izvoz.
