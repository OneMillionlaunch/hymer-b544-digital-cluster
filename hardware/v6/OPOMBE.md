# Glavna plošča – V6 (23. 12. 2026)

V6 = V5.6g + Grove konektor namesto SENZOR 3 (JS3), za ploščico Seeed Grove AS5600 (101020692) s priloženim kablom.
- JG1: Megastar ZX-HY2.0-4PZZ (JLC C7429580), pokončen, korak 2 mm. Pini: 1 GND, 2 VCC, 3 SDA, 4 SCL (enako kot na Grove ploščici).
- SENZOR 1 in 2 (JS1, JS2) ostaneta JST XH (vrstni red VCC, GND, SCL, SDA). Vsi trije so na istem vodilu I2C.
- Sprememba je narejena neposredno v datotekah Gerber z `orodja/pcb/v6.py`: odstranjene blazinice JS3, nove ovalne blazinice
  1,2 × 1,75 mm (luknja 0,8 mm), nova via VCC (51,435; 42,545), vodnik SDA nad konektorjem, SCL po spodnji strani, GND na izliv.
- Preverjeno (`orodja/pcb/verify.py`): 214 povezav, vse enake kot na V5.6g; pini JG1 na istih povezavah kot JS1/JS2;
  najmanjši nov razmik baker–baker 0,22 mm; luknje ne bližje kot 0,25 mm drugemu bakru; drobni ostanki izliva odstranjeni.
- **Ni preverjeno:** odtis JLC za C7429580 (podatkovnega lista ni bilo mogoče odpreti) – v predogledu JLC preveri, ali konektor
  sede na luknje, in po potrebi popravi zasuk ali lego (CPL: sredina vrste pinov, 55,88; 42,545).
- **28. 12.:** v CPL je bil JG1 zasukan za 180° narobe (zareza spodaj); popravljeno. Za naročilo uporabi V6.1.
