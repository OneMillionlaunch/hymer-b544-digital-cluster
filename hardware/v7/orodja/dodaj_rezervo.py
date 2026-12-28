"""28. 12. 2026: v razvedeno ploščo V7 doda diodo D17 in povezavo DL5 (JDIN.14). Uporaba: dodaj_rezervo.py vhod izhod"""
import pcbnew,sys,copy
import gradi_v7 as G
b=pcbnew.LoadBoard(sys.argv[1])
n=pcbnew.NETINFO_ITEM(b,'DL5'); b.Add(n)
j=b.FindFootprintByReference('JDIN')
for p in j.Pads():
    if p.GetNumber()=='14': p.SetNet(n)
q=next(q for q in G.PARTS if q['ref']=='D17')
fp=pcbnew.FOOTPRINT(b); fp.SetReference('D17'); fp.SetValue(q['val'])
for p in G.BY['D17']:
    pd=pcbnew.PAD(fp); pd.SetNumber(p['pin']); pd.SetAttribute(pcbnew.PAD_ATTRIB_SMD); pd.SetShape(pcbnew.PAD_SHAPE_RECT)
    pd.SetSize(pcbnew.VECTOR2I(G.mm(p['w']),G.mm(p['h']))); pd.SetLayerSet(pd.SMDMask()); fp.Add(pd); G.rel(pd,p['x']-q['x'],-(p['y']-q['y'])); pd.SetNet(b.FindNet(p['net']))
fp.SetPosition(G.KP(q['x'],q['y'])); fp.SetAttributes(pcbnew.FP_SMD)
r=b.FindFootprintByReference('D14').Reference(); t=fp.Reference(); t.SetTextSize(r.GetTextSize()); t.SetTextThickness(r.GetTextThickness()); t.SetPosition(G.KP(q['x'],q['y']))
b.Add(fp); pcbnew.SaveBoard(sys.argv[2],b)
