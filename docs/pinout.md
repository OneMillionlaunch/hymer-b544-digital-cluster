# Veglia A223 pinout (Fiat Ducato 290, 1991)

Measured on Daniel's cluster. Pin 1 is on the **left** with the PCB facing down. Your cluster variant may differ, so measure before you cut anything.

![Lamp labels](img/veglia_bulbs_labelled.jpg)

## Connectors

| Pin | Wire colour | Function |
|---|---|---|
| K1/4 | white-yellow | Coolant level lamp (Ž3) |
| K1/5 | brown-grey | Glow plug lamp (Ž4) |
| K2/1 | blue-red | Fuel sender, gauge input A1 |
| K2/2 | light blue | not used |
| K2/4 | orange | Unknown symbol lamp (Ž5) |
| K2/5 | white-black | Brake / handbrake lamp (Ž6) |
| K2/6 | red | Fuel reserve lamp (Ž9) |
| K3/1 | green | Coolant temp sender, gauge input B1 |
| K3/2 | blue | Coolant temp lamp (Ž10) |
| K3/3 | orange | +15 ignition (A3 / B3) |
| K3/4 | brown-red | Oil pressure lamp (Ž11) |
| K3/5 | grey | +15 common for oil and battery lamps (Ž11k / Ž12k) |
| K3/6 | violet | Battery / alternator D+ (Ž12) |
| K4/1 | black | Ground (A2 / B2) |
| K4/2 | not recorded yet | Hazard lights (Ž14) |
| K4/3 | not recorded yet | Indicators (Ž15) |
| K4/4 | not recorded yet | Fog lights (Ž16) |
| K4/5 | not recorded yet | High beam (Ž17) |
| K4/6 | not recorded yet | Position lights and backlight (Ž18) |

Not mapped yet: Ž13 (green lamp). Empty sockets: Ž1, Ž2, Ž7, Ž8.
There is only one indicator lamp, so left and right cannot be told apart from the cluster.

## Lamp contacts

Each lamp has two contacts: **s** (signal, the wire that switches) and **k** (common).
Only the signal wire Ž…s is taken from each dummy bulb. The commons come from:
* **A3** (+15) for most lamps,
* **A2** (ground) for lamps switched by +12 V,
* **Ž12k** (+15 oil/battery, K3/5) for oil and battery.

Ž12 (battery / D+) takes **both** wires, because the 68 Ω / 10 W resistor replaces the bulb in the alternator excitation circuit.

## ESP32 pins

| ESP32 | Signal |
|---|---|
| D18 | Coolant level |
| D22 | Glow plugs |
| D2 | Unknown symbol |
| D27 | Brake |
| D33 | Fuel reserve |
| D36 | Coolant temp lamp (input-only pin, external 10 kΩ pull-up) |
| D25 | Oil pressure |
| D26 | Battery D+ |
| D13 | Hazards |
| D14 | Indicators |
| D23 | Fog lights |
| D4 | High beam |
| D19 | Position lights |
| D32 | Alternator W (RPM), PC814 + 4.7 kΩ |
| D21 | Reverse |
| D17 / D16 | I2C SDA / SCL |

## I2C

| Device | Address | Use |
|---|---|---|
| AS5600 | 0x36 | Speed / odometer |
| BH1750 | 0x23 | Ambient light |
| ADS1115 | 0x48 (ADDR → GND) | A0 fuel sender, A1 coolant sender, A2 +15 via 47k/10k, A3 free |
| MPU6050 | 0x68 | Roll / pitch |

Fuel and coolant senders: 3V3 → 220 Ω → sender wire, the same node goes to the ADS1115 input, with 100 nF to ground. A pull-up is needed because the original gauges are removed.
