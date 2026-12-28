import pcbnew,sys
from shapely.geometry import LineString,box,Point
import gradi_v7 as G
T=pcbnew.ToMM;b=pcbnew.LoadBoard(sys.argv[1])
F=[(k,str(i),box(x-1.5,3,x+1.5,14.4)) for k,i,x in G.PRSTI]
net={(k,str(i)):next(p.GetNetname() for p in b.FindFootprintByReference(k).Pads() if p.GetNumber()==str(i)) for k,i,x in G.PRSTI}
rm=[]
for t in b.GetTracks():
    s,e=t.GetStart(),t.GetEnd(); g=(Point(T(s.x),100-T(s.y)) if t.Type()==pcbnew.PCB_VIA_T else LineString([(T(s.x),100-T(s.y)),(T(e.x),100-T(e.y))])).buffer(T(t.GetWidth())/2)
    for k,i,f in F:
        if g.distance(f)<.12 and (t.GetNetname()!=net[k,i] or not t.GetNetname()): rm.append(t);print(t.GetNetname(),b.GetLayerName(t.GetLayer()),t.Type()==pcbnew.PCB_VIA_T,round(T(t.GetWidth()),2),[round(v,1) for v in g.bounds]);break
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T or t in rm: continue
    p=[(round(T(q.x),1),round(100-T(q.y),1)) for q in (t.GetStart(),t.GetEnd())]
    n=t.GetNetname()
    if (n=='K35' and p[0][1]<14.7 and p[1][1]<14.7) or (n=='P15' and max(p)[0]<218 and min(p)[0]>215 and max(q[1] for q in p)<14.8) or (n=='K4_2' and max(q[1] for q in p)<14.8): rm.append(t);print('ogrizek',n,p)
for t in rm:b.Remove(t)
pcbnew.SaveBoard(sys.argv[2],b)
