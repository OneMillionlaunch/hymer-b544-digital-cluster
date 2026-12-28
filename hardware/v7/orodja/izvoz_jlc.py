"""Izvoz za JLCPCB: Gerber (4 sloji), vrtine, BOM in CPL.
Koordinate v CPL so v koordinatah izvornega načrta (mm, y navzgor) – izhodišče Gerberjev je postavljeno enako.
Uporaba: izvoz_jlc.py plošča.kicad_pcb izhodna_mapa"""
import sys, os, csv, subprocess, zipfile, collections, math
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gradi_v7 as G

src, outd = sys.argv[1], sys.argv[2]
os.makedirs(outd, exist_ok=True)
T, F = pcbnew.ToMM, pcbnew.FromMM
b = pcbnew.LoadBoard(src)
# izhodišče za vrtanje/postavitev = (0, 0) načrta  -> KiCad (0, 100)
ds = b.GetDesignSettings()
ds.SetAuxOrigin(pcbnew.VECTOR2I(0, F(100)))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
tmp = os.path.join(outd, 'plosca_izvoz.kicad_pcb')
pcbnew.SaveBoard(tmp, b)

gdir = os.path.join(outd, 'gerber'); os.makedirs(gdir, exist_ok=True)
for f in os.listdir(gdir): os.remove(os.path.join(gdir, f))
slo = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'
r = subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', slo, '--use-drill-file-origin', '--subtract-soldermask',
                    '--no-x2', '-o', gdir + '/', tmp], capture_output=True, text=True); print(r.stdout[-300:], r.stderr[-300:])
r = subprocess.run(['kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--drill-origin', 'plot', '--excellon-units', 'mm',
                    '--excellon-separate-th', '--generate-map', '--map-format', 'gerberx2', '-o', gdir + '/', tmp], capture_output=True, text=True)
print(r.stdout[-300:], r.stderr[-300:])
zp = os.path.join(outd, 'Hymer_V7_Gerber.zip')
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(gdir)): z.write(os.path.join(gdir, f), f)
print('gerber', zp, sorted(os.listdir(gdir)))

# ---- BOM + CPL ----
info = {}
for q in G.PARTS: info[q['ref']] = dict(val=q['val'], lcsc=q.get('lcsc', ''), fp=q['fp'], rot=q.get('rot', 0), x=q['x'], y=q['y'], src='v6')
for ref, val, lcsc, lib, name, x, y, a, padnet, tht in G.NOVI:
    info[ref] = dict(val=val, lcsc=lcsc, fp=name, rot=a, x=x, y=y, src=lib)
bom = collections.OrderedDict(); cpl = []; brez = []
for fp in b.GetFootprints():
    ref = fp.GetReference()
    q = info.get(ref)
    if not q or not q['lcsc']:
        if q: brez.append(ref)
        continue
    # središče = središče blazinic (za odtise iz knjižnic), za stare dele središče iz načrta
    if q['src'] == 'v6':
        cx, cy = q['x'], q['y']
    else:
        xs, ys = [], []
        for p in fp.Pads():
            pb = p.GetBoundingBox(); xs += [T(pb.GetLeft()), T(pb.GetRight())]; ys += [T(pb.GetTop()), T(pb.GetBottom())]
        cx, cy = (min(xs) + max(xs)) / 2, 100 - (min(ys) + max(ys)) / 2
    # knjižnica JLC ima te dele zasukane drugače kot KiCad (preverjeno v predogledu JLCPCB 28. 12. 2026)
    rot = (q['rot'] + {'J22': 90, 'U201': 270, 'U202': 270}.get(ref, 0)) % 360
    lay = 'Top' if fp.GetLayer() == pcbnew.F_Cu else 'Bottom'
    cpl.append((ref, f'{cx:.3f}mm', f'{cy:.3f}mm', lay, f'{rot:g}'))
    import re as _re
    val = _re.sub(r'\s*\(.*?\)\s*$', '', q['val']) if q['lcsc'] in ('C6782225', 'C7519') else q['val']
    k = next((kk for kk in bom if kk[2] == q['lcsc']), (val, q['fp'], q['lcsc']))
    bom.setdefault(k, []).append(ref)
with open(os.path.join(outd, 'Hymer_V7_BOM.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
    for (val, fpn, lcsc), refs in bom.items():
        refs.sort(key=lambda r: (''.join(c for c in r if not c.isdigit()), int(''.join(c for c in r if c.isdigit()) or 0)))
        w.writerow([val, ','.join(refs), fpn, lcsc])
with open(os.path.join(outd, 'Hymer_V7_CPL.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation']); w.writerows(sorted(cpl))
print('BOM vrstic', len(bom), 'delov', len(cpl), 'brez LCSC:', brez)
