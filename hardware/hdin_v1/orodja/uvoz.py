import pcbnew,sys,re
from collections import Counter
sys.argv=[sys.argv[0]]
src=open('/home/claude/hymer-b544-digital-cluster/hardware/v7/orodja/uvozi_ses.py').read()
F=pcbnew.FromMM
ns={}
def sexp(t):
    st=[[]]
    for x in re.findall(r'\(|\)|"[^"]*"|[^\s()]+',t):
        if x=='(':st.append([])
        elif x==')':y=st.pop();st[-1].append(y)
        else:st[-1].append(x.strip('"'))
    return st[0][0]
fd=lambda n,i:[c for c in n if isinstance(c,list) and c and c[0]==i]
s=sexp(open('hdin.ses').read()); ro=fd(s,'routes')[0]; res=fd(ro,'resolution')[0]; k={'um':1e-3,'mm':1.}[res[1]]/float(res[2])
b=pcbnew.LoadBoard('hdin.kicad_pcb'); Lr={'F.Cu':pcbnew.F_Cu,'B.Cu':pcbnew.B_Cu}; P=lambda x,y:pcbnew.VECTOR2I(F(float(x)*k),F(-float(y)*k))
pr=lambda o:any(isinstance(c,list) and c[0]=='type' and c[1] in('protect','fix') for c in o)
for n in fd(fd(ro,'network_out')[0],'net'):
    ni=b.FindNet(n[1])
    for w in fd(n,'wire'):
        if pr(w):continue
        for p in fd(w,'path'):
            q=p[3:];q=[q[i:i+2] for i in range(0,len(q)-1,2)]
            for a,c in zip(q,q[1:]):
                t=pcbnew.PCB_TRACK(b);t.SetStart(P(*a));t.SetEnd(P(*c));t.SetWidth(F(float(p[2])*k));t.SetLayer(Lr[p[1]]);t.SetNet(ni);b.Add(t)
    for v in fd(n,'via'):
        if pr(v):continue
        x=pcbnew.PCB_VIA(b);x.SetPosition(P(v[2],v[3]));x.SetWidth(F(.6));x.SetDrill(F(.3));x.SetNet(ni);b.Add(x)
bb=b.GetBoardEdgesBoundingBox()
for lay in (pcbnew.F_Cu,pcbnew.B_Cu):
    z=pcbnew.ZONE(b);z.SetLayer(lay);z.SetNet(b.FindNet('GND'));z.SetMinThickness(F(.25));z.SetLocalClearance(F(.25));z.SetThermalReliefGap(F(.3));z.SetThermalReliefSpokeWidth(F(.5));z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    o=z.Outline();o.NewOutline()
    for x,y in((bb.GetLeft(),bb.GetTop()),(bb.GetRight(),bb.GetTop()),(bb.GetRight(),bb.GetBottom()),(bb.GetLeft(),bb.GetBottom())):o.Append(pcbnew.VECTOR2I(x,y))
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
# povezovalne luknjice mase: mreza 2,5 mm, kjer je prostor na obeh straneh
import math
g=b.FindNet('GND'); ov=[]
for t in b.GetTracks(): ov.append(t)
P_=[p for f in b.GetFootprints() for p in f.Pads()]
zs=list(b.Zones())
def prosto(x,y):
    q=pcbnew.VECTOR2I(F(x),F(100-y))
    if not all(z.HitTestFilledArea(z.GetLayer(),q,0) for z in zs): return False
    for a in range(0,360,30):
        r=pcbnew.VECTOR2I(F(x+.55*math.cos(math.radians(a))),F(100-y-.55*math.sin(math.radians(a))))
        if not all(z.HitTestFilledArea(z.GetLayer(),r,0) for z in zs): return False
    return all((p.GetPosition()-q).EuclideanNorm()>max(p.GetSize().x,p.GetSize().y)/2+F(.6) for p in P_)
bw,bh=pcbnew.ToMM(b.GetBoardEdgesBoundingBox().GetWidth()),pcbnew.ToMM(b.GetBoardEdgesBoundingBox().GetHeight()); n_=0
y=1.2
while y<bh-1:
    x=1.2
    while x<bw-1:
        if prosto(x,y):
            v=pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(F(x),F(100-y))); v.SetWidth(F(.6)); v.SetDrill(F(.3)); v.SetNet(g); b.Add(v); n_+=1
        x+=4.0
    y+=4.0
print('masnih luknjic',n_); pcbnew.ZONE_FILLER(b).Fill(b.Zones());pcbnew.SaveBoard('hdin_r.kicad_pcb',b)
pcbnew.WriteDRCReport(b,'hdin_r.drc.txt',pcbnew.EDA_UNITS_MILLIMETRES,True);t=open('hdin_r.drc.txt').read()
print(Counter(re.findall(r'^\[(\w+)\]',t,re.M)))
for q in re.split(r'\n(?=\[)',t):
    if not re.match(r'\[(lib_|silk)',q) and q[0]=='[':print(q[:300])
