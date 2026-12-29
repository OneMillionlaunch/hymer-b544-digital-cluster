"""1-DIN plošča V2: iz opisa design_hdin.py naredi KiCad ploščo (2 sloja). KiCad Y = 100 - y."""
import pcbnew,math,sys,runpy
D=runpy.run_path('design_hdin.py')
pads,parts=D['pads'],D['parts']; BW,BH=D['BW'],D['BH']
mm=pcbnew.FromMM
KP=lambda x,y:pcbnew.VECTOR2I(mm(x),mm(100-y))
def build():
    b=pcbnew.BOARD(); b.SetCopperLayerCount(2); nets={}
    ds=b.GetDesignSettings(); nc=ds.m_NetSettings.m_DefaultNetClass
    nc.SetClearance(mm(.15)); nc.SetTrackWidth(mm(.25)); nc.SetViaDiameter(mm(.6)); nc.SetViaDrill(mm(.3))
    ds.m_MinClearance=mm(.127); ds.m_TrackMinWidth=mm(.127); ds.m_ViasMinSize=mm(.5); ds.m_MinThroughDrill=mm(.3); ds.m_CopperEdgeClearance=mm(.3); ds.m_HoleClearance=mm(.2); ds.m_HoleToHoleMin=mm(.25)
    def net(n):
        if n not in nets: nets[n]=pcbnew.NETINFO_ITEM(b,n); b.Add(nets[n])
        return nets[n]
    Q=[(0,0),(BW,0),(BW,BH),(0,BH),(0,0)]
    for a,c in zip(Q,Q[1:]):
        s=pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts); s.SetStart(KP(*a)); s.SetEnd(KP(*c)); s.SetWidth(mm(.1)); b.Add(s)
    for i,(x,y) in enumerate(D['holes25']):
        fp=pcbnew.FOOTPRINT(b); fp.SetReference(f'H{i+1}'); fp.SetValue('2.7'); p=pcbnew.PAD(fp); p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.VECTOR2I(mm(2.7),mm(2.7))); p.SetDrillSize(pcbnew.VECTOR2I(mm(2.7),mm(2.7))); p.SetLayerSet(p.UnplatedHoleMask()); p.SetLocalClearance(mm(1.3)); fp.Add(p); fp.SetPosition(KP(x,y)); fp.Reference().SetVisible(False); fp.Value().SetVisible(False); b.Add(fp)
    for q in parts:
        fp=pcbnew.FOOTPRINT(b); fp.SetReference(q['ref']); fp.SetValue(q['val']); fp.Value().SetVisible(False); fp.Reference().SetVisible(False)
        for p in [p for p in pads if p['ref']==q['ref']]:
            pd=pcbnew.PAD(fp); pd.SetNumber(p['pin']); th=p['layers']=='TB'
            pd.SetAttribute(pcbnew.PAD_ATTRIB_PTH if th else pcbnew.PAD_ATTRIB_SMD); pd.SetShape(pcbnew.PAD_SHAPE_CIRCLE if p['shape']=='C' else pcbnew.PAD_SHAPE_RECT)
            pd.SetSize(pcbnew.VECTOR2I(mm(p['w']),mm(p['h'])))
            if th: pd.SetDrillSize(pcbnew.VECTOR2I(mm(p['hole']),mm(p['hole']))); pd.SetLayerSet(pd.PTHMask())
            else:
                m=pcbnew.LSET()
                for q_ in ((pcbnew.F_Cu,pcbnew.F_Mask,pcbnew.F_Paste) if p['layers']=='T' else (pcbnew.B_Cu,pcbnew.B_Mask,pcbnew.B_Paste)): m.addLayer(q_)
                pd.SetLayerSet(m)
            fp.Add(pd); v=pcbnew.VECTOR2I(mm(p['x']-q['x']),mm(-(p['y']-q['y']))); pd.SetPos0(v); pd.SetPosition(v)
            if not p['net'].startswith('NC_'): pd.SetNet(net(p['net']))
        fp.SetPosition(KP(q['x'],q['y'])); fp.SetAttributes(pcbnew.FP_THROUGH_HOLE if q['tht'] else pcbnew.FP_SMD); b.Add(fp)
    for p in pads:
        if not p.get('zone'): continue
        w,h=p['w'],p['h']; s=min(w,h); dx,dy=((w-s)/2,0) if w>=h else (0,(h-s)/2)
        t=pcbnew.PCB_TRACK(b); t.SetStart(KP(p['x']-dx,p['y']-dy)); t.SetEnd(KP(p['x']+dx,p['y']+dy)); t.SetWidth(mm(s)); t.SetLayer(pcbnew.F_Cu if p['layers']=='T' else pcbnew.B_Cu); t.SetNet(net(p['net'])); t.SetLocked(True); b.Add(t)
    for n,q,w in D['VODI']:
        for a,c in zip(q,q[1:]):
            t=pcbnew.PCB_TRACK(b); t.SetStart(KP(*a)); t.SetEnd(KP(*c)); t.SetWidth(mm(w)); t.SetLayer(pcbnew.B_Cu); t.SetNet(net(n)); t.SetLocked(True); b.Add(t)
    for n,x,y in D['VIJE']:
        v=pcbnew.PCB_VIA(b); v.SetPosition(KP(x,y)); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(net(n)); v.SetLocked(True); b.Add(v)
    def txt(t,x,y,s):
        for lay in (pcbnew.F_SilkS,):
            k=pcbnew.PCB_TEXT(b); k.SetText(t); k.SetPosition(KP(x,y)); k.SetLayer(lay); k.SetTextSize(pcbnew.VECTOR2I(mm(max(s,.8)),mm(max(s,.8)))); k.SetTextThickness(mm(.13)); b.Add(k)
    for t,x,y,s,rot in D['silk']: txt(t,x,y,s)
    for x0,y0,x1,y1 in D['outlines']:
        s=pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_RECT); s.SetLayer(pcbnew.F_SilkS); s.SetStart(KP(x0,y0)); s.SetEnd(KP(x1,y1)); s.SetWidth(mm(.12)); b.Add(s)
    return b,net
if __name__=='__main__':
    b,net=build(); pcbnew.SaveBoard('hdin.kicad_pcb',b); print(pcbnew.ExportSpecctraDSN(b,'hdin.dsn'),len(parts))
    pcbnew.WriteDRCReport(b,'hdin.drc.txt',pcbnew.EDA_UNITS_MILLIMETRES,True)
