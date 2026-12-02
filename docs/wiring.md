# Wiring

![Wiring diagram](img/wiring_PC814.png)

## Warning lamp input (×15)

```
Ž…s ──[2.2 kΩ]── PC814 pin 1
common (A3 / A2 / Ž12k) ── PC814 pin 2
PC814 pin 4 (collector) ── ESP32 pin   (internal pull-up, LOW = lamp on)
PC814 pin 3 (emitter)   ── GND
```

The PC814 has two anti-parallel LEDs, so it works whichever way the lamp is switched (to +12 V or to ground).
Alternator W terminal: same circuit with a 4.7 kΩ resistor, to D32.

## Power

```
+30 (permanent) ─ 5 A fuse ─ 1N5822 ─ SMBJ24A to GND ─ 12→5 V 10 A buck
                                                          ├─ USB-C (2-pin pigtail, 10–15 cm) → Raspberry Pi 5
                                                          └─ USB-C (4-pin pigtail)          → screen
```

* Pi 5: `usb_max_current_enable=1` in `config.txt` and `PSU_MAX_CURRENT=5000` in the EEPROM (`namesti.sh` does both).
* Ignition +15 goes to the Pi through its own PC814 (Pi header pins 1 and 11) for a clean shutdown.
* 68 Ω / 10 W cement resistor across the battery lamp position, mounted upright with air around it (about 2–3 W only with the ignition on and the engine off).

## Layout in the van

* Pi 5, ESP32 and buck converter sit inside a **spare Veglia housing** behind the dash (`hardware/stl/Hymer_Pi5_*`, `Hymer_ESP32_*`).
* The 12.3" screen stands upright behind the original hood. The hood is 307 mm wide, about 93 mm high, 70 mm deep at the top and 20 mm at the bottom, and its screws are 315 mm apart.

![Enclosures](img/enclosures.png)
![Hood measurements](img/screen_hood_measurements.jpg)

## Optional connectors

The first plan used 4× Molex Micro-Fit 6-pin connectors (M1–M4) between the cluster loom and the board; the firmware comments still list that mapping. They are optional. Wiring direct is simpler, but then the electronics cannot be removed from the housing without desoldering.
