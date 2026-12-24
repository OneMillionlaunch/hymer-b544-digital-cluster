import pcbnew, sys
from shapely.geometry import Point, LineString
T=pcbnew.ToMM
b=pcbnew.LoadBoard(sys.argv[1]); cx,cy,r=float(sys.argv[3]),float(sys.argv[4]),float(sys.argv[5])
c=Point(cx,cy); nets=set()
MOC={'GND','V5','VINB','VPRO','P30X','SW','SW24','V24','VREG','V33','P15','HDMI_5V','USBA1_VBUS','USBA2_VBUS','VUSB','USBC_VBUS'}
for t in b.GetTracks():
    if t.IsLocked(): continue
    if t.Type()==pcbnew.PCB_VIA_T: g=Point(T(t.GetPosition().x),T(t.GetPosition().y))
    else: g=LineString([(T(t.GetStart().x),T(t.GetStart().y)),(T(t.GetEnd().x),T(t.GetEnd().y))])
    if g.distance(c)<r and t.GetNetname() not in MOC: nets.add(t.GetNetname())
rm=[t for t in b.GetTracks() if t.GetNetname() in nets and not t.IsLocked()]
for t in rm: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2],b); print(len(nets), sorted(nets), len(rm))
