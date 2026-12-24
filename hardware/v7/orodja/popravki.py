"""Ročni popravki po usmerjanju + pravila plošče, ki ustrezajo pravilom v DSN (JLC 4-slojna).
Uporaba: popravki.py vhod.kicad_pcb izhod.kicad_pcb"""
import pcbnew, sys
F, T = pcbnew.FromMM, pcbnew.ToMM
src, out = sys.argv[1:3]
b = pcbnew.LoadBoard(src)

# pravila: najmanjši razmik 0.1 mm (JLC 4-slojna 0.09), via 0.45/0.2, rob 0.3 mm
ds = b.GetDesignSettings()
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetClearance(F(0.1)); nc.SetTrackWidth(F(0.1)); nc.SetViaDiameter(F(0.45)); nc.SetViaDrill(F(0.2))
ds.m_MinClearance = F(0.1); ds.m_TrackMinWidth = F(0.1); ds.m_ViasMinSize = F(0.45); ds.m_MinThroughDrill = F(0.2)
ds.m_HoleClearance = F(0.2); ds.m_CopperEdgeClearance = F(0.3); ds.m_HoleToHoleMin = F(0.25)

gnd = b.FindNet('GND')
def vod(x1, y1, x2, y2, w=0.2, net=gnd, sloj=pcbnew.F_Cu):
    t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(F(x1), F(y1))); t.SetEnd(pcbnew.VECTOR2I(F(x2), F(y2)))
    t.SetWidth(F(w)); t.SetLayer(sloj); t.SetNet(net); t.SetLocked(True); b.Add(t)

# HDMI: blazinice GND med pari nimajo prostora za vijo -> zbiralka pod ohišjem konektorja do oklopa
fp = b.FindFootprintByReference('J22')
YB = 26.9
xs = []
for p in fp.Pads():
    if p.GetNumber() in ('2', '5', '8', '11', '17'):
        x = T(p.GetPosition().x); xs.append(x)
        vod(x, 27.7, x, YB, 0.2)
vod(255.3, YB, 268.7, YB, 0.25)
pcbnew.SaveBoard(out, b)
print('ok', xs)
