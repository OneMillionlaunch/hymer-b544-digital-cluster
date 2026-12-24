"""Pravila za Freerouting: notranji plasti sta ploskvi, razredi povezav (tanki vodi za CM5, široki za napajanje)."""
import re, sys
src, out = sys.argv[1], sys.argv[2]
t = open(src).read()
for L in ('In1.Cu', 'In2.Cu'):
    t = t.replace(f'(layer {L}\n      (type signal)', f'(layer {L}\n      (type power)')
t = t.replace('(rule\n      (width 200)\n      (clearance 200.1)\n      (clearance 200.1 (type default_smd))\n      (clearance 50 (type smd_smd))\n    )',
              '(rule\n      (width 150)\n      (clearance 150)\n      (clearance 150 (type default_smd))\n      (clearance 50 (type smd_smd))\n    )')
# manjša via za drobne vode
t = t.replace('    (padstack "Via[0-3]_600:300_um"', '''    (padstack "Via[0-3]_520:300_um"
      (shape (circle F.Cu 520))
      (shape (circle In1.Cu 520))
      (shape (circle In2.Cu 520))
      (shape (circle B.Cu 520))
      (attach off)
    )
    (padstack "Via[0-3]_800:400_um"
      (shape (circle F.Cu 800))
      (shape (circle In1.Cu 800))
      (shape (circle In2.Cu 800))
      (shape (circle B.Cu 800))
      (attach off)
    )
    (padstack "Via[0-3]_600:300_um"''')
t = t.replace('    (via "Via[0-3]_600:300_um")', '    (via "Via[0-3]_600:300_um" "Via[0-3]_520:300_um" "Via[0-3]_800:400_um")')
m = re.search(r'\(class kicad_default "" (.*?)\n      \(circuit', t, re.S)
nets = m.group(1).split()
FINE = [n for n in nets if n.startswith(('PI_', 'HDMI_', 'USBA', 'USBC', 'CM_')) or n in ('O_PI_C',)]
POWER = [n for n in nets if n in ('VINB', 'VPRO', 'P30X', 'SW', 'SW24', 'V24', 'VREG', 'V33', 'P15', 'HDMI_5V', 'USBA1_VBUS', 'USBA2_VBUS', 'VUSB')]
FINE = [n for n in FINE if n not in POWER]
rest = [n for n in nets if n not in FINE and n not in POWER]
def cls(name, ns, w, c, via):
    return (f'    (class {name} ' + ' '.join(ns) + f'\n      (circuit\n        (use_via {via})\n      )\n      (rule\n        (width {w})\n        (clearance {c})\n      )\n    )\n')
a = t.index('    (class kicad_default'); b = t.index('  (wiring')
t = t[:a] + cls('kicad_default ""', rest, 150, 150, 'Via[0-3]_600:300_um') + cls('FINE', FINE, 100, 100, 'Via[0-3]_520:300_um') + \
    cls('POWER', POWER, 600, 200, 'Via[0-3]_800:400_um') + '  )\n' + t[b:]
open(out, 'w').write(t)
print('razredi: tanki', len(FINE), 'napajanje', len(POWER), 'ostali', len(rest))
