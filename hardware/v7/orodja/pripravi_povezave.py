"""Ploskvi GND (In1) in V5 (In2), izvoz za Freerouting (Specctra DSN)."""
import pcbnew, sys
src, out = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(src)
mm = pcbnew.FromMM
bb = b.GetBoardEdgesBoundingBox()
def ploskev(net, layer):
    z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(b.FindNet(net))
    z.SetMinThickness(mm(0.2)); z.SetLocalClearance(mm(0.25)); z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.4))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()), (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
        ol.Append(pcbnew.VECTOR2I(x, y))
    b.Add(z)
ploskev('GND', pcbnew.In1_Cu)
ploskev('V5', pcbnew.In2_Cu)
ds = b.GetDesignSettings()
ds.SetCopperLayerCount(4)
pcbnew.SaveBoard(src.replace('.kicad_pcb', '_pl.kicad_pcb'), b)
ok = pcbnew.ExportSpecctraDSN(b, out)
print('DSN', ok, out)
