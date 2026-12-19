# Veglia A223 pinout (Fiat Ducato 290, 1991)

Measured on Daniel's cluster. Pin 1 is on the **left** with the PCB facing down. Your cluster variant may differ, so measure before you cut anything.

![Lamp labels](img/veglia_bulbs_labelled.jpg)

## Connectors

| Pin | Wire colour | Function |
|---|---|---|
| K1/4 | white-yellow (factory diagram: white-blue or white-yellow) | Water in fuel filter lamp (Ž3; factory no. 06371) |
| K1/5 | brown-white | Glow plug lamp (Ž4) |
| K2/1 | blue-red | Fuel sender, gauge input A1 |
| K2/2 | light blue-green | not used |
| K2/4 | orange | Air filter clogged lamp (Ž5; factory no. 06395) |
| K2/5 | white-black | Brake / handbrake lamp (Ž6) |
| K2/6 | white-red | Fuel reserve lamp (Ž9) |
| K3/1 | green-white | Coolant temp sender, gauge input B1 |
| K3/2 | blue | Coolant temp lamp (Ž10) |
| K3/3 | orange | +15 ignition (A3 / B3) |
| K3/4 | grey-red | Oil pressure lamp (Ž11) |
| K3/5 | blue-black | +15 common for oil and battery lamps (Ž11k / Ž12k) |
| K3/6 | black-violet | Battery / alternator D+ (Ž12) |
| K4/1 | black | Ground (A2 / B2) |
| K4/2 | red-green | Hazard lights (Ž14) |
| K4/3 | brown-white | Indicators (Ž15) |
| K4/4 | grey | Fog lights (Ž16) |
| K4/5 | green | High beam (Ž17) |
| K4/6 | yellow-red | Position lights and backlight (Ž18) |

K1/1–3 and K2/3 are empty (no wires).
Not mapped yet: Ž13 (green lamp). Empty sockets: Ž1, Ž2, Ž7, Ž8.
There is only one indicator lamp, so left and right cannot be told apart from the cluster.

## Lamp contacts

Each lamp has two contacts: **s** (signal, the wire that switches) and **k** (common).
Only the signal wire Ž…s is taken from each dummy bulb. The commons come from:
* **A3** (+15) for most lamps,
* **A2** (ground) for lamps switched by +12 V,
* **Ž12k** (+15 oil/battery, K3/5) for oil and battery.

Ž12 (battery / D+) takes **both** wires, because the 68 Ω / 10 W resistor replaces the bulb in the alternator excitation circuit.

## ESP32 pins (interface PCB V1)

| ESP32 | Signal |
|---|---|
| D23 | Water in fuel filter (K1/4) |
| D22 | Glow plugs (K1/5) |
| D21 | Air filter clogged (K2/4) |
| D19 | Brake (K2/5) |
| D18 | Fuel reserve (K2/6) |
| D5 | Coolant temp lamp (K3/2) |
| D4 | Oil pressure (K3/4) |
| D15 | Battery D+ (K3/6) |
| D32 | Hazards (K4/2) |
| D33 | Indicators (K4/3) |
| D25 | Fog lights (K4/4) |
| D26 | High beam (K4/5) |
| D27 | Position lights (K4/6) |
| D14 | Alternator W (RPM), PC814 + 4.7 kΩ |
| D13 | Reverse |
| D17 / D16 | I2C SDA / SCL |

All inputs use the internal pull-up; LOW = lamp on.

## I2C

| Device | Address | Use |
|---|---|---|
| AS5600 | 0x36 | Speed / odometer |
| BH1750 | 0x23 | Ambient light |
| ADS1115 | 0x48 (ADDR → GND) | A0 fuel sender, A1 coolant sender, A2 +15 via 47k/10k, A3 free |
| MPU6050 | 0x68 | Roll / pitch |

Fuel and coolant senders: 3V3 → 220 Ω → sender wire, the same node goes to the ADS1115 input, with 100 nF to ground. A pull-up is needed because the original gauges are removed.
