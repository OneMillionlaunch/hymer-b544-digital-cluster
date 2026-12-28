"""28. 12. 2026: na jezičke K1–K4 plošče V7 vrne kontakte (3,0 x 11,4 mm, obe strani) in umakne notranji ploskvi iz jezičkov."""
import pcbnew,sys
import gradi_v7 as G
b=pcbnew.LoadBoard(sys.argv[1])
for k,x0,w in G.TONG:
    n={p.GetNumber():p.GetNet() for p in b.FindFootprintByReference(k).Pads()}
    for p in b.FindFootprintByReference(k).Pads():           # proste kontakte poimenuj, da sta luknja in ploščica ista povezava
        if not p.GetNetname():
            q=pcbnew.NETINFO_ITEM(b,f'NC_{k}{p.GetNumber()}'); b.Add(q); p.SetNet(q); n[p.GetNumber()]=q
    for lay,s in ((pcbnew.F_Cu,'F'),(pcbnew.B_Cu,'B')):
        fp=pcbnew.FOOTPRINT(b); fp.SetReference(k+s); fp.SetValue('kontakti'); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM|pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        for kk,i,x in G.PRSTI:
            if kk!=k: continue
            pd=pcbnew.PAD(fp); pd.SetNumber(str(i)); pd.SetAttribute(pcbnew.PAD_ATTRIB_CONN); pd.SetShape(pcbnew.PAD_SHAPE_RECT); pd.SetSize(pcbnew.VECTOR2I(G.mm(3.0),G.mm(11.4)))
            ls=pcbnew.LSET(); ls.AddLayer(lay); ls.AddLayer(pcbnew.F_Mask if s=='F' else pcbnew.B_Mask); pd.SetLayerSet(ls)
            fp.Add(pd); G.rel(pd,x-(x0+G.OFF),0); pd.SetNet(n[str(i)])
        fp.SetPosition(G.KP(x0+G.OFF,8.7)); b.Add(fp)
    z=pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls=pcbnew.LSET(); ls.AddLayer(pcbnew.In1_Cu); ls.AddLayer(pcbnew.In2_Cu); z.SetLayerSet(ls); o=z.Outline(); o.NewOutline()
    for x,y in ((x0+G.OFF-.5,2.5),(x0+G.OFF+w+.5,2.5),(x0+G.OFF+w+.5,14.0),(x0+G.OFF-.5,14.0)): o.Append(G.KP(x,y))
    b.Add(z)
pcbnew.SaveBoard(sys.argv[2],b)
