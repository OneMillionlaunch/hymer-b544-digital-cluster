"""Uvozi SES iz Freeroutinga (lasten bralnik), napolni cone in požene DRC.
Uporaba: uvozi_ses.py plošča.kicad_pcb pot.ses izhod.kicad_pcb"""
import pcbnew, sys, subprocess, json, re
from collections import Counter
src, ses, out = sys.argv[1:4]

def sexp(t):
    tok = re.findall(r'\(|\)|"[^"]*"|[^\s()]+', t)
    st = [[]]
    for x in tok:
        if x == '(': st.append([])
        elif x == ')': y = st.pop(); st[-1].append(y)
        else: st[-1].append(x.strip('"'))
    return st[0][0]

def najdi(n, ime):
    return [c for c in n if isinstance(c, list) and c and c[0] == ime]

s = sexp(open(ses).read())
routes = najdi(s, 'routes')[0]
res = najdi(routes, 'resolution')[0]
k = {'um': 1e-3, 'mm': 1.0, 'mil': 0.0254}[res[1]] / float(res[2])   # enota -> mm
pad = {}
for ps in najdi(najdi(routes, 'library_out')[0], 'padstack') if najdi(routes, 'library_out') else []:
    m = re.search(r'_(\d+):(\d+)_um', ps[1])
    pad[ps[1]] = (int(m.group(1)) / 1000, int(m.group(2)) / 1000)

b = pcbnew.LoadBoard(src)
import os
VSE = os.environ.get('VSE') == '1'
if VSE:
    for t in list(b.GetTracks()): b.Remove(t)
F = pcbnew.FromMM
L = {'F.Cu': pcbnew.F_Cu, 'B.Cu': pcbnew.B_Cu, 'In1.Cu': pcbnew.In1_Cu, 'In2.Cu': pcbnew.In2_Cu}
P = lambda x, y: pcbnew.VECTOR2I(F(float(x) * k), F(-float(y) * k))
nt = nv = 0
for net in najdi(najdi(routes, 'network_out')[0], 'net'):
    ni = b.FindNet(net[1])
    for w in najdi(net, 'wire'):
        if not VSE and any(c[0] == 'type' and c[1] in ('protect', 'fix') for c in w if isinstance(c, list)): continue
        for p in najdi(w, 'path'):
            lay, sir, pts = p[1], float(p[2]) * k, p[3:]
            pts = [pts[i:i + 2] for i in range(0, len(pts) - 1, 2)]
            for a, c in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(F(sir))
                t.SetLayer(L[lay]); t.SetNet(ni); b.Add(t); nt += 1
    for v in najdi(net, 'via'):
        if not VSE and any(isinstance(c, list) and c[0] == 'type' and c[1] in ('protect', 'fix') for c in v): continue
        d, dr = pad.get(v[1], (0.6, 0.3))
        x = pcbnew.PCB_VIA(b); x.SetPosition(P(v[2], v[3])); x.SetWidth(F(d)); x.SetDrill(F(dr)); x.SetNet(ni); b.Add(x); nv += 1
print('vodov', nt, 'vij', nv)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(out, b)
print('DRC:', pcbnew.WriteDRCReport(b, out + '.drc.txt', pcbnew.EDA_UNITS_MILLIMETRES, True))
t = open(out + '.drc.txt').read()
vrste = Counter(re.findall(r'^\[(\w+)\]', t, re.M))
print(vrste.most_common(20))
