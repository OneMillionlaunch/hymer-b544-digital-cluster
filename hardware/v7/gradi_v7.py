"""Plošča V7 = vezje V6 + Raspberry Pi Compute Module 5 namesto letvice za Pi 5.
Koordinate v opisu so kot v izvornem programu V5.6f (mm, y navzgor); v KiCadu Y = 100 - y.
Zagon: python3 gradi_v7.py  -> hymer_v7.kicad_pcb (brez povezav), slika razporeda.
"""
import json, math, collections, copy, os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, 'v56f.json')))
PADS, PARTS = copy.deepcopy(D['pads']), copy.deepcopy(D['parts'])
KLIB = '/usr/share/kicad/footprints'
V7LIB = os.path.join(HERE, 'lib', 'V7.pretty')

# ---------------- mere plošče ----------------
BW, YB, FY0, TOP0 = 285.09, 16.0, 3.0, 70.62
DT = 10.3                      # vrsta sponk gre za toliko navzgor
DM = 9.8                       # srednji sklop (čipi) gre za toliko navzgor
TOP = TOP0 + DT                # nov zgornji rob (80,92)
OFF = 134 * 0.635
TONG = [('K1', 18.0, 25.0), ('K2', 58.0, 30.0), ('K3', 118.0, 30.0), ('K4', 164.0, 30.0)]
EXT = (0.0, 93.5, 3.0)

def outline():
    Q = [(0, EXT[2]), (EXT[1], EXT[2]), (EXT[1], YB)]
    for _, x0, w in TONG:
        x0 += OFF; Q += [(x0, YB), (x0, FY0), (x0 + w, FY0), (x0 + w, YB)]
    return Q + [(BW, YB), (BW, TOP), (0, TOP), (0, EXT[2])]

HOLES = [(3.2, 19.6, 3.2), (3.2, 58.8, 3.2), (88.29, 19.6, 3.2), (231.67, 73.45, 2.75), (280.67, 73.45, 2.75), (3.2, 77.0, 3.2)]

# ---------------- V6: Grove namesto JS3, brez letvice za Pi ----------------
def drop(ref):
    global PADS, PARTS
    PADS = [p for p in PADS if p['ref'] != ref]; PARTS = [q for q in PARTS if q['ref'] != ref]
js3 = next(q for q in PARTS if q['ref'] == 'JS3')
gx, gy = js3['x'], js3['y']
drop('JS3'); drop('JP1')
for i, n in enumerate(['GND', 'V33', 'SDA', 'SCL']):     # Megastar ZX-HY2.0-4PZZ, korak 2 mm
    PADS.append(dict(zone=False, ref='JG1', pin=str(i + 1), x=gx - 3 + 2 * i, y=gy, shape='R' if i == 0 else 'C',
                     w=1.2, h=1.75, layers='TB', hole=0.8, net=n))
PARTS.append(dict(ref='JG1', val='ZX-HY2.0-4PZZ (Grove 4P)', lcsc='C7429580', fp='HY2.0-4P THT P=2mm', x=gx, y=gy, rot=0, tht=True))

# ---------------- skupine ----------------
BY = collections.defaultdict(list)
for p in PADS: BY[p['ref']].append(p)
NETS = {r: {p['net'] for p in ps} for r, ps in BY.items()}
PART = {q['ref']: q for q in PARTS}
def bbox(ref):
    ps = BY[ref]
    return (min(p['x'] - p['w'] / 2 for p in ps), min(p['y'] - p['h'] / 2 for p in ps),
            max(p['x'] + p['w'] / 2 for p in ps), max(p['y'] + p['h'] / 2 for p in ps))
CH = {i: [f'U{i}', f'R{i}'] for i in range(1, 22)}
for q in PARTS:
    if q['fp'] == '0402':
        for i in range(1, 22):
            if f'M{i}' in NETS[q['ref']]: CH[i].append(q['ref'])
CHREF = {r: i for i, v in CH.items() for r in v}
DESNI = ['D11', 'R74', 'D12', 'SW1', 'R75', 'C26', 'R60', 'R61', 'U26', 'R76', 'R63', 'SW2', 'R64', 'Q8', 'C25',
         'R62', 'Q9', 'C29', 'U27', 'C28', 'BZ1']
ZONE_REFS = {r for r in BY if r not in PART}

def skupina(ref):
    if ref in ZONE_REFS: return 'polje'
    if ref in CHREF: return 'kanal'
    if ref in DESNI: return 'desni'
    q = PART[ref]
    x0, y0, x1, y1 = bbox(ref)
    if q['fp'] == 'KF301': return 'sponke_gor' if y0 > 40 else 'mirno'
    if x1 < 93.5: return 'mirno'
    if ref == 'JG1': return 'sredina'
    return 'sredina'

# ---------------- premiki ----------------
PREMIK = {}          # ref -> (dx, dy, dodatni zasuk okrog izhodišča dela v stopinjah, nova lega x,y ali None)
CP = 8.89
for i, refs in CH.items():
    k = i - 1
    old = 9.525 + CP * k + OFF
    if i <= 10: new, dy = old, 0.0                       # spodnja vrsta ostane
    else: new, dy = 94.615 + 8.0 * (i - 11), 19.5       # zgornja vrsta
    for r in refs: PREMIK[r] = (new - old, dy)
for r in PART:
    g = skupina(r)
    if g == 'sponke_gor': PREMIK[r] = (0.0, DT)
    elif g == 'sredina': PREMIK[r] = (0.0, DM)
    elif g == 'mirno': PREMIK.setdefault(r, (0.0, 0.0))

# desni sklop ESP32: nove lege (sredina dela) in zasuk
ESPX, ESPY = 188.1, 16.0 + 12.75 + 0.3
NOVO = {   # ref: (x, y, dodatni zasuk)
    'U27': (ESPX, ESPY, -90),           # antena navzdol, na spodnjem robu med K2 in K3
    'C28': (ESPX + 10.6, 39.0, 90), 'C25': (ESPX + 10.6, 34.0, 0), 'C29': (183.0, 46.0, 0),
    'R62': (186.0, 46.0, 0), 'R63': (189.0, 46.0, 0), 'R64': (192.0, 46.0, 0), 'R60': (195.0, 46.0, 0), 'R61': (198.0, 46.0, 0),
    'Q8': (183.5, 51.5, 0), 'Q9': (188.5, 51.5, 0), 'R75': (193.0, 51.5, 0), 'R76': (196.5, 51.5, 0), 'R74': (200.0, 51.5, 0),
    'SW1': (205.0, 50.0, 0), 'SW2': (213.0, 50.0, 0),
    'U26': (222.0, 46.0, 0), 'C26': (221.5, 38.0, 90), 'D11': (204.5, 40.0, 90), 'D12': (209.5, 40.0, 90),
    'BZ1': (214.5, 25.5, 0),
}

def rot(dx, dy, a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return dx * c - dy * s, dx * s + dy * c

# uporabi premike na blazinice in dele (design koordinate)
for q in PARTS:
    r = q['ref']
    if r in NOVO:
        nx, ny, a = NOVO[r]
        for p in BY[r]:
            dx, dy = rot(p['x'] - q['x'], p['y'] - q['y'], a)
            p['x'], p['y'] = nx + dx, ny + dy
            if a % 180: p['w'], p['h'] = p['h'], p['w']
        q['x'], q['y'], q['rot'] = nx, ny, (q['rot'] + a) % 360
    else:
        dx, dy = PREMIK.get(r, (0.0, 0.0))
        for p in BY[r]: p['x'] += dx; p['y'] += dy
        q['x'] += dx; q['y'] += dy
# polja (cone): napajanje in prsti ostanejo; polja ob starem delu (kanali, I2C, 3,3 V …) odpadejo – v V7 so ploskve
OBDRZI_POLJA = {'GV', 'GNDF', 'K1', 'K2', 'K3', 'K4', 'ZVINB', 'ZSW', 'ZSW24', 'ZV24', 'ZVPRO', 'ZP30X'}
PADS = [p for p in PADS if p['ref'] in PART or p['ref'] in OBDRZI_POLJA or (p['ref'] == 'ZV5' and p['x'] < 93.5)]

# ---------------- CM5 in nova vezja ----------------
CM5X0, CM5Y0 = 229.0, 17.0                 # levi spodnji vogal modula (design, y gor)
CM5 = dict(x0=CM5X0, y0=CM5Y0, w=55.0, h=40.0)
CMB = (CM5X0 + 30.0, CM5Y0 + 40.0 - 3.0)   # konektor B (101–200) zgoraj
CMA = (CM5X0 + 30.0, CM5Y0 + 3.0)          # konektor A (1–100) spodaj
PIN = {int(k): v for k, v in json.load(open(os.path.join(HERE, 'cm5_nozice_uradno.json'))).items()}

def cm5_net(n):
    s = PIN[n]
    m = {55: 'PI_TX', 51: 'PI_RX', 50: 'O_PI_C', 48: 'PI_ENA', 46: 'PI_ENB', 47: 'PI_ENS', 34: 'PI_EN', 30: 'PI_IO0',
         78: 'CM_3V3', 84: 'CM_3V3', 86: 'CM_3V3', 88: 'CM_1V8', 90: 'CM_1V8',
         170: 'HDMI_D2P', 172: 'HDMI_D2N', 176: 'HDMI_D1P', 178: 'HDMI_D1N', 182: 'HDMI_D0P', 184: 'HDMI_D0N',
         188: 'HDMI_CKP', 190: 'HDMI_CKN', 153: 'HDMI_HPD', 199: 'HDMI_SDA', 200: 'HDMI_SCL', 151: 'HDMI_CEC',
         134: 'USBA1_P', 136: 'USBA1_N', 163: 'USBA2_P', 165: 'USBA2_N', 103: 'USBC_N', 105: 'USBC_P',
         93: 'CM_RPIBOOT', 76: 'CM_VBAT', 21: 'CM_LEDACT', 19: 'CM_FANPWM', 16: 'CM_FANTACH',}
    if n in m: return m[n]
    if s.startswith('GND'): return 'GND'
    if s.startswith('5V'): return 'V5'
    return f'NC_CM{n}'

NOVI = []      # (ref, val, lcsc, knjižnica, ime odtisa, x, y, zasuk, {blazinica: net}, tht)
NOVI.append(('J21', 'Amphenol 10164227-1001A1RLF (CM5 B 101-200)', 'C6782225', V7LIB, 'Conn_Socket_Hirose_DF40_2x50_DF40HC-3.0-100DS-0.4V',
             CMB[0], CMB[1], 0, {str(k): cm5_net(100 + k) for k in range(1, 101)}, False))
NOVI.append(('J20', 'Amphenol 10164227-1001A1RLF (CM5 A 1-100)', 'C6782225', V7LIB, 'Conn_Socket_Hirose_DF40_2x50_DF40HC-3.0-100DS-0.4V',
             CMA[0], CMA[1], 0, {str(k): cm5_net(k) for k in range(1, 101)}, False))
# HDMI (Molex 2086581001, C916313) – odprtina navzgor na zgornjem robu
HDMI_NET = {'1': 'HDMI_D2P', '2': 'GND', '3': 'HDMI_D2N', '4': 'HDMI_D1P', '5': 'GND', '6': 'HDMI_D1N', '7': 'HDMI_D0P', '8': 'GND',
            '9': 'HDMI_D0N', '10': 'HDMI_CKP', '11': 'GND', '12': 'HDMI_CKN', '13': 'HDMI_CEC', '15': 'HDMI_SCL', '16': 'HDMI_SDA',
            '17': 'GND', '18': 'HDMI_5V', '19': 'HDMI_HPD', 'SH': 'GND'}
NOVI.append(('J22', 'Molex 2086581001 HDMI-A', 'C916313', KLIB + '/Connector_HDMI.pretty', 'HDMI_A_Molex_208658-1001_Horizontal',
             262.0, TOP - 7.03 + 0.6, 90, HDMI_NET, False))   # rob priključka 0,6 mm čez rob plošče



# ---- odtisi iz knjižnice JLC/EasyEDA (prebrano 24. 12. 2026): [številka, oblika, x, y, w, h, plast, luknja, zasuk, dolžina reže] ----
EDA = {
 'C456021': [["1","RECT",-3.5,-2.45,1.6,1.6,"11",1,0,0],["2","ELLIPSE",-1,-2.45,1.6,1.6,"11",1,0,0],["3","ELLIPSE",1,-2.45,1.6,1.6,"11",1,0,0],
             ["4","ELLIPSE",3.5,-2.45,1.6,1.6,"11",1,0,0],["5","RECT",-3.5,0.15,1.6,1.6,"11",1,0,0],["6","ELLIPSE",-1,0.15,1.6,1.6,"11",1,0,0],
             ["7","ELLIPSE",1,0.15,1.6,1.6,"11",1,0,0],["8","ELLIPSE",3.5,0.15,1.6,1.6,"11",1,0,0],["9","ELLIPSE",-6.55,-2.85,3,3,"11",2.3,0,0],
             ["10","ELLIPSE",6.55,-2.85,3,3,"11",2.3,0,0],["11","ELLIPSE",-6.55,2.85,3,3,"11",2.3,0,0],["12","ELLIPSE",6.55,2.85,3,3,"11",2.3,0,0]],
 'C165948': [["B8","RECT",-1.75,-2.474,0.3,1.3,"1",0,0,0],["A5","RECT",-1.25,-2.474,0.3,1.3,"1",0,0,0],["B7","RECT",-0.75,-2.474,0.3,1.3,"1",0,0,0],
             ["A6","RECT",-0.25,-2.474,0.3,1.3,"1",0,0,0],["A7","RECT",0.25,-2.474,0.3,1.3,"1",0,0,0],["B6","RECT",0.75,-2.474,0.3,1.3,"1",0,0,0],
             ["A8","RECT",1.25,-2.474,0.3,1.3,"1",0,0,0],["B5","RECT",1.75,-2.474,0.3,1.3,"1",0,0,0],["A1B12","RECT",-3.2,-2.474,0.6,1.3,"1",0,0,0],
             ["B1A12","RECT",3.2,-2.474,0.6,1.3,"1",0,0,0],["B4A9","RECT",2.4,-2.474,0.6,1.3,"1",0,0,0],["A4B9","RECT",-2.4,-2.474,0.6,1.3,"1",0,0,0],
             ["S2","OVAL",4.325,2.474,1.2,1.8,"11",0.8,0,1.2],["S1","OVAL",4.325,-1.706,1.2,2,"11",0.8,0,1.5],["S4","OVAL",-4.325,-1.706,1.2,2,"11",0.8,0,1.5],
             ["S3","OVAL",-4.325,2.474,1.2,1.8,"11",0.8,0,1.2],["","NPTH",-2.9,-1.206,0.6,0.6,"11",0.6,0,0],["","NPTH",2.9,-1.206,0.6,0.6,"11",0.6,0,0]],
}
USBA_NET = {'1': 'USBA1_VBUS', '2': 'USBA1_N', '3': 'USBA1_P', '4': 'GND', '5': 'USBA2_VBUS', '6': 'USBA2_N', '7': 'USBA2_P', '8': 'GND',
            '9': 'GND', '10': 'GND', '11': 'GND', '12': 'GND'}
USBC_NET = {'A6': 'USBC_P', 'B6': 'USBC_P', 'A7': 'USBC_N', 'B7': 'USBC_N', 'A5': 'USBC_CC1', 'B5': 'USBC_CC2', 'A1B12': 'GND', 'B1A12': 'GND',
            'A4B9': 'USBC_VBUS', 'B4A9': 'USBC_VBUS', 'S1': 'GND', 'S2': 'GND', 'S3': 'GND', 'S4': 'GND'}
NOVI.append(('J31', 'AF SS-JB17.6 dvojni USB-A (GPS, kamera)', 'C456021', 'EDA', 'C456021', 243.0, TOP - 12.83 + 0.5, 180, USBA_NET, True))
NOVI.append(('J30', 'HRO TYPE-C-31-M-12 (USB-C, nalaganje)', 'C165948', 'EDA', 'C165948', BW - 5.2 + 0.3, 63.0, 90, USBC_NET, False))
# ventilator CM5 in baterija ure: JST SH kot na Raspberry Pi 5 (vrstni red nožic PREVERI pred naročilom)
NOVI.append(('J32', 'JST SM04B-SRSS-TB (ventilator)', 'C160404', KLIB + '/Connector_JST.pretty', 'JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal',
             262.0, 66.0, 0, {'1': 'V5', '2': 'CM_FANPWM', '3': 'GND', '4': 'CM_FANTACH', 'MP': 'GND'}, False))
NOVI.append(('J33', 'JST SM02B-SRSS-TB (baterija ure)', 'C160402', KLIB + '/Connector_JST.pretty', 'JST_SH_SM02B-SRSS-TB_1x02-1MP_P1.00mm_Horizontal',
             227.9, 52.5, 90, {'1': 'CM_VBAT', '2': 'GND', 'MP': 'GND'}, False))
NOVI.append(('U201', 'USBLC6-2SC6 (ESD USB-A 1)', 'C7519', KLIB + '/Package_TO_SOT_SMD.pretty', 'SOT-23-6', 241.6, 60.3, 0,
             {'1': 'USBA1_P', '6': 'USBA1_P', '3': 'USBA1_N', '4': 'USBA1_N', '2': 'GND', '5': 'V5'}, False))
NOVI.append(('U202', 'USBLC6-2SC6 (ESD USB-A 2)', 'C7519', KLIB + '/Package_TO_SOT_SMD.pretty', 'SOT-23-6', 246.0, 60.3, 0,
             {'1': 'USBA2_P', '6': 'USBA2_P', '3': 'USBA2_N', '4': 'USBA2_N', '2': 'GND', '5': 'V5'}, False))

# ---- mali deli okoli CM5 (enake blazinice kot pri V6) ----
def dodaj(ref, val, lcsc, fp, x, y, pads, rot=0, tht=False):
    PARTS.append(dict(ref=ref, val=val, lcsc=lcsc, fp=fp, x=x, y=y, rot=rot, tht=tht))
    for pin, dx, dy, w, h, net, *th in pads:
        PADS.append(dict(zone=False, ref=ref, pin=str(pin), x=x + dx, y=y + dy, shape='R' if not th else th[0][0],
                         w=w, h=h, layers='TB' if th else 'T', hole=th[0][1] if th else 0, net=net))
    BY[ref] = [p for p in PADS if p['ref'] == ref]
def r0805(ref, val, lcsc, x, y, n1, n2, vert=False):
    d = 0.9525
    if vert: dodaj(ref, val, lcsc, '0805', x, y, [(1, 0, d, 1.25, 1.0, n1), (2, 0, -d, 1.25, 1.0, n2)], 90)
    else: dodaj(ref, val, lcsc, '0805', x, y, [(1, -d, 0, 1.0, 1.25, n1), (2, d, 0, 1.0, 1.25, n2)])
def c1206(ref, val, lcsc, x, y, n1, n2):     # navpično, pin1 zgoraj
    dodaj(ref, val, lcsc, '1206', x, y, [(1, 0, 1.5, 1.8, 1.15, n1), (2, 0, -1.5, 1.8, 1.15, n2)], 90)
def sma(ref, val, lcsc, x, y, nk, na):       # vodoravno, katoda levo
    dodaj(ref, val, lcsc, 'SMA', x, y, [(1, -2.0, 0, 2.2, 1.8, nk), (2, 2.0, 0, 2.2, 1.8, na)])
def tipka(ref, x, y, na, nb):                # TS-1187A (C318884), kot SW1/SW2
    dodaj(ref, 'tipka TS-1187A', 'C318884', 'SW-SMD-4P 5.1x5.1', x, y,
          [(1, -3.0, 1.9, 1.4, 1.0, na), (2, 3.0, 1.9, 1.4, 1.0, 'NC_' + ref + 'b'), (3, -3.0, -1.9, 1.4, 1.0, 'NC_' + ref + 'c'), (4, 3.0, -1.9, 1.4, 1.0, nb)])

c1206('C201', '22µF 25V', 'C12891', 226.6, 23.0, 'V5', 'GND')
c1206('C202', '22µF 25V', 'C12891', 226.6, 29.0, 'V5', 'GND')
r0805('R202', '5,1 kΩ', 'C27834', 272.8, 71.0, 'USBC_CC1', 'GND', vert=True)
r0805('R203', '5,1 kΩ', 'C27834', 275.2, 71.0, 'USBC_CC2', 'GND', vert=True)
tipka('SW3', 272.3, 60.5, 'CM_RPIBOOT', 'GND')                  # BOOT: drži med vklopom = nalaganje sistema prek USB-C
r0805('R201', '1 kΩ', 'C17513', 261.0, 60.5, 'CM_3V3', 'LEDA')
dodaj('LD74', 'LED zelena 0805 (ACT)', 'C2297', '0805', 265.0, 60.5, [(1, -0.9525, 0, 1.0, 1.25, 'CM_LEDACT'), (2, 0.9525, 0, 1.0, 1.25, 'LEDA')])
# 28. 12. 2026: lučka za rezervo goriva na plošči 1DIN V2 (JDIN nožica 14, prej GND). Kot olje: katoda LED gre čez diodo na žico K2/6 -> dela brez Pi-ja.
for _p in PADS:
    if _p['ref'] == 'JDIN' and _p['pin'] == '14': _p['net'] = 'DL5'
sma('D17', 'SS14', 'C2480', 82.5, 32.2, 'K2_6', 'DL5')
sma('D201', 'SS14', 'C2480', 256.0, 60.5, 'HDMI_5V', 'V5')
c1206('F201', 'SMD1206B110TFT 1,1 A', 'C269119', 234.6, 60.5, 'V5', 'USBA1_VBUS')
c1206('F202', 'SMD1206B110TFT 1,1 A', 'C269119', 237.6, 60.5, 'V5', 'USBA2_VBUS')        # 5 V za HDMI (nožica 18) prek diode
for i, (hx, hy) in enumerate([(3.5, 3.5), (51.5, 3.5), (3.5, 36.5), (51.5, 36.5)]):
    HOLES.append((CM5X0 + hx, CM5Y0 + hy, 2.7))
# KONTAKTI JEZIČKOV K1-K4 (28. 12. 2026: pri prenosu v V7 so izpadli!) – natanko kot na V5.6/V6: 3,0 x 11,4 mm, obe strani, y 3,0-14,4, korak 5 mm
PRSTI = [(k, i + 1, x0 + OFF + 2.5 + 5 * i) for k, x0, w in TONG for i in range(int(w // 5))]
KEEPOUT = [(ESPX - 9.0, 16.0, ESPX + 9.0, 22.6),                    # antena ESP32
           (CM5X0 + 48.5, CM5Y0 + 9.0, BW, CM5Y0 + 21.0)]           # antena CM5 (brezžični izrez modula)

def mm(v): return pcbnew.FromMM(v)
def KP(x, y): return pcbnew.VECTOR2I(mm(x), mm(100.0 - y))

def rel(pd, dx, dy):
    """Lega blazinice relativno na del (KiCad 7): del mora biti še v izhodišču, premakne se šele na koncu."""
    v = pcbnew.VECTOR2I(mm(dx), mm(dy)); pd.SetPos0(v); pd.SetPosition(v)

def eda_fp(b, pads):
    fp = pcbnew.FOOTPRINT(b)
    for num, oblika, x, y, w, h, plast, luk, zas, reza in pads:
        pd = pcbnew.PAD(fp); pd.SetNumber(num)
        if oblika == 'NPTH':
            pd.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); pd.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
            pd.SetSize(pcbnew.VECTOR2I(mm(luk), mm(luk))); pd.SetDrillSize(pcbnew.VECTOR2I(mm(luk), mm(luk))); pd.SetLayerSet(pd.UnplatedHoleMask())
        else:
            th = plast == '11'
            pd.SetAttribute(pcbnew.PAD_ATTRIB_PTH if th else pcbnew.PAD_ATTRIB_SMD)
            pd.SetShape({'RECT': pcbnew.PAD_SHAPE_RECT, 'ELLIPSE': pcbnew.PAD_SHAPE_CIRCLE, 'OVAL': pcbnew.PAD_SHAPE_OVAL}[oblika])
            pd.SetSize(pcbnew.VECTOR2I(mm(w), mm(h)))
            if th:
                if reza:
                    pd.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG); pd.SetDrillSize(pcbnew.VECTOR2I(mm(luk), mm(reza)))
                else: pd.SetDrillSize(pcbnew.VECTOR2I(mm(luk), mm(luk)))
                pd.SetLayerSet(pd.PTHMask())
            else: pd.SetLayerSet(pd.SMDMask())
        fp.Add(pd); rel(pd, x, y)
    return fp

def df40(b):
    """Konektor za CM5 (Amphenol 10164227-1001A1RLF = Hirose DF40C-100DS-0.4V): 100 blazinic 0,2 x 0,7 mm, korak 0,4,
    vrsti na +-1,54 mm; liha (1, 3 ...) na +y (KiCad), od x = -9,8. Preverjeno s tremi neodvisnimi odtisi."""
    fp = pcbnew.FOOTPRINT(b)
    for n in range(1, 101):
        pd = pcbnew.PAD(fp); pd.SetNumber(str(n)); pd.SetAttribute(pcbnew.PAD_ATTRIB_SMD); pd.SetShape(pcbnew.PAD_SHAPE_RECT)
        pd.SetSize(pcbnew.VECTOR2I(mm(0.2), mm(0.7))); pd.SetLayerSet(pd.SMDMask())
        col = (n - 1) // 2
        fp.Add(pd)
        rel(pd, -9.8 + 0.4 * col, 1.54 if n % 2 else -1.54)
    return fp

def build():
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(4)
    ds = b.GetDesignSettings()
    nets = {}
    def net(n):
        if n not in nets:
            ni = pcbnew.NETINFO_ITEM(b, n); b.Add(ni); nets[n] = ni
        return nets[n]
    # obris
    Q = outline()
    for (x1, y1), (x2, y2) in zip(Q, Q[1:]):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(KP(x1, y1)); s.SetEnd(KP(x2, y2)); s.SetWidth(mm(0.1)); b.Add(s)
    # luknje za vijake
    for i, (x, y, d) in enumerate(HOLES):
        fp = pcbnew.FOOTPRINT(b); fp.SetReference(f'H{i+1}'); fp.SetValue(f'luknja {d}')
        pd = pcbnew.PAD(fp); pd.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); pd.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        pd.SetSize(pcbnew.VECTOR2I(mm(d), mm(d))); pd.SetDrillSize(pcbnew.VECTOR2I(mm(d), mm(d)))
        pd.SetLayerSet(pd.UnplatedHoleMask()); fp.Add(pd); fp.SetPosition(KP(x, y)); b.Add(fp)
        fp.Reference().SetVisible(False)
    # obstoječi deli – odtis iz blazinic izvornega opisa
    for q in PARTS:
        r = q['ref']
        fp = pcbnew.FOOTPRINT(b); fp.SetReference(r); fp.SetValue(q['val'])
        for p in BY[r]:
            pd = pcbnew.PAD(fp); pd.SetNumber(p['pin'])
            th = p['layers'] == 'TB'
            pd.SetAttribute(pcbnew.PAD_ATTRIB_PTH if th else pcbnew.PAD_ATTRIB_SMD)
            pd.SetShape(pcbnew.PAD_SHAPE_CIRCLE if p['shape'] == 'C' else pcbnew.PAD_SHAPE_RECT)
            pd.SetSize(pcbnew.VECTOR2I(mm(p['w']), mm(p['h'])))
            if th:
                pd.SetDrillSize(pcbnew.VECTOR2I(mm(p['hole']), mm(p['hole']))); pd.SetLayerSet(pd.PTHMask())
            else:
                pd.SetLayerSet(pd.SMDMask())
            fp.Add(pd)
            rel(pd, p['x'] - q['x'], -(p['y'] - q['y']))
            if not p['net'].startswith('NC_'): pd.SetNet(net(p['net']))
        fp.SetPosition(KP(q['x'], q['y']))
        fp.SetAttributes(pcbnew.FP_THROUGH_HOLE if q.get('tht') else pcbnew.FP_SMD)
        fp.SetField('LCSC', q['lcsc']) if hasattr(fp, 'SetField') else None
        fp.SetField('ROT', str(q['rot'])) if hasattr(fp, 'SetField') else None
        b.Add(fp)
    # bakrena polja napajanja in prsti (kot pri V6) – kot blazinice brez dela
    for r in OBDRZI_POLJA | {'ZV5'}:
        ps = [p for p in PADS if p['ref'] == r]
        if not ps: continue
        fp = pcbnew.FOOTPRINT(b); fp.SetReference(r); fp.SetValue('polje')
        fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        for p in ps:
            pd = pcbnew.PAD(fp); pd.SetNumber(p['pin'])
            th = p['layers'] == 'TB' and p['hole'] > 0
            pd.SetAttribute(pcbnew.PAD_ATTRIB_PTH if th else pcbnew.PAD_ATTRIB_SMD)
            pd.SetShape(pcbnew.PAD_SHAPE_CIRCLE if p['shape'] == 'C' else pcbnew.PAD_SHAPE_RECT)
            pd.SetSize(pcbnew.VECTOR2I(mm(p['w']), mm(p['h'])))
            if th: pd.SetDrillSize(pcbnew.VECTOR2I(mm(p['hole']), mm(p['hole']))); pd.SetLayerSet(pd.PTHMask())
            else: pd.SetLayerSet(pd.SMDMask())
            fp.Add(pd); rel(pd, p['x'] - ps[0]['x'], -(p['y'] - ps[0]['y']))
            if not p['net'].startswith('NC_'): pd.SetNet(net(p['net']))
        fp.SetPosition(KP(ps[0]['x'], ps[0]['y'])); fp.Reference().SetVisible(False); b.Add(fp)
    # novi deli iz knjižnic
    for ref, val, lcsc, lib, name, x, y, a, padnet, tht in NOVI:
        fp = df40(b) if name.startswith('Conn_Socket_Hirose_DF40') else eda_fp(b, EDA[name]) if lib == 'EDA' else pcbnew.FootprintLoad(lib, name)
        if fp is None: raise SystemExit(f'ni odtisa {lib}/{name}')
        fp.SetReference(ref); fp.SetValue(val)
        fp.SetPosition(KP(x, y)); fp.SetOrientationDegrees(a)
        for pd in fp.Pads():
            n = padnet.get(pd.GetNumber())
            if n is None and pd.GetNumber() in ('', 'SH', 'MP'): n = padnet.get('SH')
            if n and not n.startswith('NC_'): pd.SetNet(net(n))
        b.Add(fp)
    for x0, y0, x1, y1 in KEEPOUT:
        z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET(); [ls.AddLayer(l) for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)]; z.SetLayerSet(ls)
        ol = z.Outline(); ol.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): ol.Append(KP(x, y))
        b.Add(z)
    return b

if __name__ == '__main__':
    b = build()
    out = os.path.join(HERE, 'hymer_v7.kicad_pcb')
    pcbnew.SaveBoard(out, b)
    print('shranjeno', out, 'delov', len(b.GetFootprints()), 'povezav', b.GetNetCount())
