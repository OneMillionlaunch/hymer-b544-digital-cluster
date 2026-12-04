# Hymer B544 digital instrument cluster

A retro digital dashboard for a **1991 Hymer B544** on a **Fiat Ducato 290 (1.9 TD)**, replacing the original **Veglia A223** cluster.
The install is fully reversible: the original cluster stays intact and can be plugged back in at any time.

![Dashboard, Hymer 80s theme](docs/img/dashboard_hymer80s.png)
![Dashboard, amber theme with navigation](docs/img/dashboard_amber_nav.png)

> Status: **work in progress.** Electronics are being built on the bench over the winter, the install in the van is planned for spring 2027. See [Status](#status).

---

## How it works

```
 Veglia connectors K1–K4 ──► dummy bulbs ──► PC814 optocouplers ──┐
 Fuel / temp senders ─────► ADS1115 (I2C) ───────────────────────┤
 Speedo cable ─► magnet ──► AS5600 (I2C) ────────────────────────┤──► ESP32 ──USB/JSON──► Raspberry Pi 5 ──HDMI──► 12.3" 1920×720 screen
 Alternator W ─────────────► PC814 ───────────────────────────────┤
 MPU6050 (tilt), BH1750 (light) ─► I2C ──────────────────────────┘
```

* **ESP32** reads every signal and sends one JSON line per update (115200 baud) over USB.
* **Raspberry Pi 5** runs the dashboard (a single HTML page in Chromium kiosk mode) and a small Python bridge that validates the data.
* **Language:** the dashboard is in Slovenian by default. Open it with `?lang=en` or press **E** to switch to English (the choice is remembered).
* **No wiring in the engine bay.** All warning lights and gauges are taken from the original cluster connectors behind the dash.

### Reversible install: dummy bulbs

Every warning lamp in the Veglia board sits in a red T5 holder. A 3D-printed **dummy bulb** (`hardware/stl/lazna_zarnica_T5`) is pushed into the same holder and carries the signal wire out. The original board is unchanged, so swapping back means just moving the plugs.

![Dummy bulb wedge](docs/img/dummy_bulb_wedge.png)

### Speedometer: AS5600 on the speedo cable

A diametric magnet sits on the end of the speedo cable and an AS5600 magnetic angle sensor reads it through a printed cover on the original Veglia flange (`hardware/stl/Hymer_AS5600_*`).

![AS5600 assembly](docs/img/as5600_assembly.jpg)

---

## HymerNav – navigation app and remote control

The [`hymernav/`](hymernav/) folder contains **HymerNav**, a Waze-style navigation web app (English / Slovenian) that runs in the phone's browser. It sends the route to the cluster (3D map between the gauges and in the right-hand panel) and works as the remote control for themes, pages, the info panels, radio, service reminders and security alerts. It runs on a free Cloudflare account – see [hymernav/README.md](hymernav/README.md) to set up your own copy.

## Repository layout

| Folder | Contents |
|---|---|
| `dashboard/` | `index.html`: the complete dashboard (themes, night mode, trip, navigation view, service page). `kalibracija.html`: calibration helper. |
| `firmware/esp32/hymer_esp32_avto/` | **Car firmware**: PC814 inputs, ADS1115, AS5600, MPU6050, BH1750, W-terminal RPM. |
| `firmware/esp32/hymer_esp32_bench/` | Bench/demo firmware (simulated signals). |
| `pi/` | `pi_bridge.py` (serial → dashboard), `pi_loader.py` (kiosk launcher), systemd services, `namesti.sh` install script, Slovenian install notes. |
| `hardware/stl/` | Printable parts, zipped: AS5600 mount / cover / cap, Pi 5 and ESP32 enclosures, T5 dummy bulb. |
| `docs/` | Pinout, wiring, images and interactive HTML pages (2D wiring, 3D assembly, measurement sheet). |

Code comments and some notes are in Slovenian. Tables and docs here are in English.

---

## Hardware

| Part | Purpose |
|---|---|
| Raspberry Pi 5 | Runs the dashboard |
| ESP32 (HW-394 DevKit) | Reads all signals |
| 12.3" 1920×720 bar LCD (HDMI, VESA 75) | Display, mounted upright behind the original hood |
| 15× PC814 + 2.2 kΩ | Warning lamp inputs (PC814 is bidirectional, so lamp polarity doesn't matter) |
| ADS1115 (0x48) | Fuel and coolant sender, +15 voltage |
| AS5600 (0x36) + diametric magnet | Speed and odometer |
| MPU6050 (0x68) | Roll and pitch (level indicator for camping) |
| BH1750 (0x23) | Ambient light → automatic brightness |
| 12 → 5 V 10 A buck, 1N5822, SMBJ24A, 5 A fuse | Power from permanent +30 |
| 68 Ω / 10 W resistor | Keeps the alternator D+ excitation working once the battery lamp bulb is removed |

Full pinout: [docs/pinout.md](docs/pinout.md) · wiring: [docs/wiring.md](docs/wiring.md)

![Wiring](docs/img/wiring_PC814.png)

---

## Install on the Pi

```bash
cd ~/hymer-pi
bash namesti.sh        # installs services, kiosk autostart, watchdog, USB current limit
sudo reboot
```

`namesti.sh` also sets `usb_max_current_enable=1` and `PSU_MAX_CURRENT=5000`, because the Pi 5 is powered from a plain 5 V buck without USB-PD.

### Phone remote (no server needed)

Don't want to set up HymerNav and Cloudflare? The Pi serves a simple remote itself.
Connect the phone to the same Wi-Fi as the Pi (for example, the Pi joins your phone's hotspot) and open:

```
http://<pi-ip>:8080        or        http://<hostname>.local:8080
```

**Over Bluetooth (no shared Wi-Fi):** open https://onemillionlaunch.github.io/hymer-b544-digital-cluster/pi/daljinec.html in Chrome on Android, or in the free **Bluefy** browser on iPhone (Safari has no Web Bluetooth), enter the PIN and pick "Hymer". `pi_ble.py` (service `hymer-ble`) advertises the Pi over Bluetooth LE and hands every message to the same bridge, so the PIN and command checks are identical.

The address and a PIN are shown at the top of the cluster for 3 minutes after it starts (the PIN is stored in `~/cockpit/nastavitve.json`).
The remote switches views and themes, the right-hand panel widgets, radio, security, night lighting and cluster language, and logs services. It works in English and Slovenian.
While the motorhome is moving, only safe functions are allowed. The remote never talks to the ESP32: `pi_bridge.py` checks every command and forwards it to the dashboard only.


Flash the ESP32 with the Arduino IDE (board: *ESP32 Dev Module*). Before driving, set `REV_PER_KM` in the firmware (speedo cable revolutions per km) and calibrate the fuel/temp senders with `dashboard/kalibracija.html`.

---

## Status

Done:
* Veglia A223 connector pinout measured (K1–K4) and every lamp labelled Ž1–Ž18
* Dashboard (several themes, night mode, trip, navigation layout, service page with rejected-data log)
* ESP32 car firmware (compiles, tested against a mock)
* Pi bridge, kiosk autostart, watchdog
* Printable parts: AS5600 mount and cover, enclosures, dummy bulbs
* 2D wiring diagram and 3D layout of the PC814 board

Still open:
* Measure the green lamp Ž13 and record the wire colours of K4/2–6
* Calibrate the fuel and coolant senders, the W-terminal pulses per revolution and `REV_PER_KM`
* Backlight PWM / automatic brightness from the BH1750 (depends on the final screen's driver board)
* Night test in complete darkness (backlight glow at minimum brightness)
* Optional later: real oil pressure gauge (spare M14×1.5 oil gallery ports, ADS1115 A3 is free)

## Interactive pages

Open these HTML files directly in a browser (`docs/interactive/`):
* `Hymer_vezava_2D.html`: 2D wiring diagram
* `Hymer_plosca_PC814_3D.html`: PC814 board, both sides in 3D
* `Hymer_sklop_3D.html`: full assembly in 3D, parts can be dragged
* `Hymer_B544_3D.html`: the van itself in 3D
* `Veglia_merilni_list.html`: measurement sheet used to map the connectors

## Contributing

Ideas and improvements from other classic Hymer / Ducato owners are very welcome, especially engine-bay sensors (oil pressure, oil temperature, RPM pickups) and other Veglia cluster variants. Open an issue or a pull request.

## Disclaimer

This is a hobby project. Work on vehicle electrics at your own risk, fuse every new supply line and keep the original cluster so the van can be returned to stock.

License: MIT
