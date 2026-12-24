# V7 – vezje okoli CM5 (osnutek, 24. 12. 2026)

Vse po uradnem podatkovnem listu CM5 (RP-008180-DS-9). Vezje V6 ostane enako; letvica JP1 za Pi 5 odpade.

| Nožice CM5 | Kam | Opomba |
|---|---|---|
| 77, 79, 81, 83, 85, 87 – 5 V | V5 (AP64500, 5 A) | + 2 × 22 µF in 100 µF ob modulu; 5 V naraste monotono |
| GND (vse) | GND | notranja plast GND v celoti |
| 78 GPIO_VREF | 84/86 CM5_3.3V | obvezno (ne sme plavati) |
| 55 GPIO14 / 51 GPIO15 | PI_TX / PI_RX | UART do ESP32 – kot na Pi 5 |
| 50 GPIO17 | O_PI_C | |
| 48 GPIO27 / 46 GPIO22 / 47 GPIO23 | PI_ENA / PI_ENB / PI_ENS | vrtljivi gumb |
| 34 GPIO5 / 30 GPIO6 | PI_EN / PI_IO0 | nalaganje programa v ESP32 |
| 170–190 HDMI0 TX0–2, CLK; 153 HPD; 199 SDA; 200 SCL; 151 CEC | konektor HDMI-A | pari 100 Ω, +5 V na HDMI 18 prek varovalke |
| 134/136 USB3-0 DP/DM, 163/165 USB3-1 DP/DM | 2 × USB-A (GPS, kamera) | le USB 2.0; napajanje prek tokovno omejenega stikala, ESD |
| 103/105 USB_N/P | USB-C (naprava) | nalaganje sistema na eMMC (rpiboot); 5,1 k na CC1/CC2, VBUS ni vezan na 5 V |
| 93 nRPIBOOT | tipka BOOT na GND | med vklopom drži za nalaganje |
| 76 VBAT | držalo baterije (ura) | 2,5–3,5 V |
| 21 LED_nACT | zelena LED | 5 V odporna |
| 19 Fan_PWM / 16 Fan_Tacho | konektor ventilatorja (kot Pi 5) | za hladilnik CM5 z ventilatorjem |
| 92 PWR_Button | rezervna blazinica / tipka | |
| 20 EEPROM_nWP, 89, 91, 99, 101 | prosto | notranji upori |

Odprto: kam na plošči (55 × 40 mm + HDMI + USB), da antena ostane prosta; usklajeno z ohišjem.
