# Glavna plošča – V6.1 (28. 12. 2026)

V6.1 = V6 (Raspberry Pi 5, Grove za AS5600) + dve spremembi, narejeni neposredno v datotekah Gerber (`orodja/pcb/v61.py`):

1. **Rezerva goriva:** nožica 14 priključka JDIN ni več na masi. K2/6 (belo-rdeča, stikalo proti masi) → D17 (SS14, C2480, katoda na K2/6)
   → JDIN 14 → lučka na 1-DIN plošči V2. Dela brez Pi. Masa na JDIN ostane na nožicah 3 in 4.
   **1-DIN plošča V2 ne sodi na V6 ali V5.6f/g** (tam je nožica 14 na masi in bi lučka za rezervo stalno gorela).
2. **Tipalo nagiba na plošči:** U30 je LIS2DH12TR (C110926, LGA-12 2×2) namesto LIS3DHTR (C15134, 28. 12. pri JLC le 1 kos).
   Isti naslov I2C (0x19), WHO_AM_I 0x33 in registra 0x20/0x23, zato program ESP32 ostane enak.
   Smeri osi po vgradnji preveri in po potrebi nastavi v nastavitvah (»nagib«).

Preverjeno (`orodja/pcb/verify61.py`): vseh 875 skupnih blazinic na istih povezavah kot na V6, razen JDIN 14 (namerno); vse nožice U30 in D17 prave;
novi vodniki razmik ≥ 0,15 mm, nove vije 0,3/0,5 mm, znotraj obrisa plošče. Vezje še ni bilo izdelano ali preizkušeno.
- U30: JLC ima nožico 1 pri zasuku 0 spodaj levo, zato je v CPL zasuk 270 (preverjeno v predogledu JLC 28. 12.).
- JG1 (Grove): zareza mora biti zgoraj (stran napisa GROVE AS5600), da je vrstni red GND, VCC, SDA, SCL enak Seeedovemu kablu; v CPL zato zasuk 180. Vir: Seeed OPL_Kicad_Library, GROVE-HW4-2.0 (nožica 1 = SCL levo, zareza spodaj).
- 28. 12. 2026 v košarici JLCONE (Y15): 5 plošč, 2 sestavljeni, ENIG, 199,10 $ brez poštnine.
