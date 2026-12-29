"""Izvoz 1-DIN V2 za JLCPCB (2 sloja): Gerber, vrtine, BOM, CPL. Izhodišče = levi spodnji vogal plošče."""
import pcbnew,os,subprocess,zipfile,csv,collections,runpy,shutil
F=pcbnew.FromMM;b=pcbnew.LoadBoard('hdin_r.kicad_pcb');b.GetDesignSettings().SetAuxOrigin(pcbnew.VECTOR2I(0,F(100)));pcbnew.ZONE_FILLER(b).Fill(b.Zones())
shutil.rmtree('jlc',ignore_errors=True);os.makedirs('jlc/g');pcbnew.SaveBoard('jlc/Hymer_HDIN_V1.kicad_pcb',b)
for c in (['gerbers','--layers','F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts','--use-drill-file-origin','--subtract-soldermask','--no-x2'],['drill','--format','excellon','--drill-origin','plot','--excellon-units','mm','--excellon-separate-th']):
    r=subprocess.run(['kicad-cli','pcb','export',*c,'-o','jlc/g/','jlc/Hymer_HDIN_V1.kicad_pcb'],capture_output=True,text=True);print(r.returncode,r.stderr[-200:])
with zipfile.ZipFile('jlc/Hymer_HDIN_V1_Gerber.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir('jlc/g')):z.write('jlc/g/'+f,f);print(f)
P=runpy.run_path('design_hdin.py')['parts'];bom=collections.OrderedDict()
for q in P:bom.setdefault((q['val'],q['fp'],q['lcsc']),[]).append(q['ref'])
w=csv.writer(open('jlc/Hymer_HDIN_V1_BOM.csv','w',newline=''));w.writerow(['Comment','Designator','Footprint','LCSC Part #']);[w.writerow([v,','.join(r),f,l]) for (v,f,l),r in bom.items()]
w=csv.writer(open('jlc/Hymer_HDIN_V1_CPL.csv','w',newline=''));w.writerow(['Designator','Mid X','Mid Y','Layer','Rotation']);[w.writerow([q['ref'],'%.3fmm'%q['x'],'%.3fmm'%q['y'],q['side'],q['rot']]) for q in P]
print(len(P),'delov',len(bom),'vrstic')
