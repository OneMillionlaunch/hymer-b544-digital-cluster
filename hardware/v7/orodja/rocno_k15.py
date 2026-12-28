"""K1/5 (svečke): prehod čez vod K1/4 po spodnji strani; odstrani viseče ostanke vodov po vrnitvi kontaktov."""
import pcbnew,sys
import gradi_v7 as G
F,T=pcbnew.FromMM,pcbnew.ToMM;b=pcbnew.LoadBoard(sys.argv[1]);n=b.FindNet('K1_5')
def tr(a,c,l):
    t=pcbnew.PCB_TRACK(b);t.SetStart(G.KP(*a));t.SetEnd(G.KP(*c));t.SetWidth(F(.15));t.SetLayer(l);t.SetNet(n);b.Add(t)
def via(x,y):
    v=pcbnew.PCB_VIA(b);v.SetPosition(G.KP(x,y));v.SetWidth(F(.52));v.SetDrill(F(.3));v.SetNet(n);b.Add(v)
for a,c in (((115.8,17.32),(117.02,16.1)),((117.02,16.1),(119.0,16.1))): tr(a,c,pcbnew.F_Cu)
via(119.0,16.1); tr((119.0,16.1),(124.6,16.1),pcbnew.B_Cu); via(124.6,16.1); tr((124.6,16.1),(125.73,14.97),pcbnew.F_Cu)
P=lambda q:(T(q.x),100-T(q.y))
rm=[]
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T: continue
    a,c=sorted((P(t.GetStart()),P(t.GetEnd()))); m=t.GetNetname()
    if m=='P15' and a[0]>215.5 and abs(c[0]-221.65)<.1 and c[1]<15.5 and t.GetLayer()==pcbnew.B_Cu: rm.append(t)
    if m=='K1_5' and c[0]<125.3 and a[0]>123.1 and c[1]<14.5: rm.append(t)
for t in rm: print('odstranjeno',t.GetNetname(),P(t.GetStart()),P(t.GetEnd())); b.Remove(t)
pcbnew.SaveBoard(sys.argv[2],b)
