"""Ročni popravki po usmerjanju + pravila plošče, ki ustrezajo pravilom v DSN (JLC 4-slojna).
Uporaba: popravki.py vhod.kicad_pcb izhod.kicad_pcb"""
import pcbnew, sys
F, T = pcbnew.FromMM, pcbnew.ToMM
src, out = sys.argv[1:3]
b = pcbnew.LoadBoard(src)

# pravila: najmanjši razmik 0.1 mm (JLC 4-slojna 0.09), via 0.45/0.2, rob 0.3 mm
ds = b.GetDesignSettings()
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetClearance(F(0.1)); nc.SetTrackWidth(F(0.1)); nc.SetViaDiameter(F(0.52)); nc.SetViaDrill(F(0.3))
ds.m_MinClearance = F(0.1); ds.m_TrackMinWidth = F(0.1); ds.m_ViasMinSize = F(0.45); ds.m_MinThroughDrill = F(0.3)
ds.m_HoleClearance = F(0.2); ds.m_CopperEdgeClearance = F(0.3); ds.m_HoleToHoleMin = F(0.25)


# HDMI: vije GND pod ohisjem konektorja (0,5/0,3)
gnd = b.FindNet('GND'); fp = b.FindFootprintByReference('J22')
for pd in fp.Pads():
    if pd.GetNumber() in ('2', '5', '8', '11', '17'):
        x = T(pd.GetPosition().x)
        v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(F(x), F(26.9))); v.SetWidth(F(0.52)); v.SetDrill(F(0.3)); v.SetNet(gnd); v.SetLocked(True); b.Add(v)
        t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(F(x), F(27.6))); t.SetEnd(pcbnew.VECTOR2I(F(x), F(26.9))); t.SetWidth(F(0.15)); t.SetLayer(pcbnew.F_Cu); t.SetNet(gnd); t.SetLocked(True); b.Add(t)
pcbnew.SaveBoard(out, b); print('ok')
