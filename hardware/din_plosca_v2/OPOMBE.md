# Plošča 1-DIN V2 (28. 12. 2026) – nadomešča V1

- Nova lučka **rezerva goriva** (rumena, D9/D10): J1 nožica 14 = L5 (na V1 je bila GND). **Potrebuje glavno ploščo V6.1 (ali V7) z diodo D17 (28. 12.).**
  Na V5.6f/g in V6 je nožica 14 še GND: lučka za rezervo bi tam gorela ves čas.
- Bela osvetlitev oznak: vklop, puščica, USB ter okvirček okoli USB-A in USB-C. Ista veja (LW) kot napis Hymermobil.
- Upori belih LED 220 -> 470 ohm: 16 mest x ~3,8 mA = ~61 mA (tranzistor Q11, bazni tok ~2,5 mA). Napis je zato temnejši kot po načrtu V1.
- Premaknjeni F1, C3, C11, C12, R21, R22 (bili so pod stenami komor v pokrovu).
- Podatkovni par USB položen vzporedno, 33,9 / 34,2 mm.
- Masa v kablu: 2 žici namesto 3 (nožici 3 in 4), +5 V prav tako 2.
- KiCad DRC: 0 napak na bakru, 0 nepovezanih. Ujemanje s pokrovom: `orodja/ujemanje.py`, noben del pod steno.
- Ni preverjeno: predogled pri JLCPCB (zasuk delov), svetlost v živo.
