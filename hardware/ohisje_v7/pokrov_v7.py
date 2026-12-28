"""Zadnji pokrov za V7: premaknjeni luknji za pletenico + reža za kable nad HDMI in dvojnim USB-A; odprtina K1-K4 spodaj ostane odprta."""
import trimesh, numpy as np, manifold3d as mf
cv=trimesh.load('/home/claude/cad-0a64/src/zadnji_pokrov.stl')
M=mf.Manifold(mf.Mesh(vert_properties=np.asarray(cv.vertices,np.float32), tri_verts=np.asarray(cv.faces,np.uint32)))
box=lambda sx,sy,sz,cx,cy,z0: mf.Manifold.cube([sx,sy,sz]).translate([cx-sx/2,cy-sy/2,z0])
cyl=lambda d,h,cx,cy,z0: mf.Manifold.cylinder(h,d/2,d/2,64).translate([cx,cy,z0])
# 28. 12.: zapora nad K1-K4 in zavoj pri K1 (dodana 23. 12.) odstranjena - zapirala sta pot vticem do jezickov; odprtina ostane kot v izvirniku
M=M+cyl(4.2,2,162.9,60,0)+cyl(4.2,2,203.9,60,0)
M=M-cyl(3.5,3.5,297,73.5,-1)-cyl(3.5,3.5,297,114.5,-1)
reza=mf.Manifold.batch_hull([cyl(24,5,256,100,-2),cyl(24,5,280,100,-2)])
M=M-reza
m=M.to_mesh(); t=trimesh.Trimesh(m.vert_properties[:,:3],m.tri_verts); print(t.is_watertight, round(t.volume/1000,2)); t.export('Hymer_ohisje_V7_zadnji_pokrov.stl')

# ===== 28. 12.: vodila za okvirja vticev (okvirja iz v12, glej hardware/okvirja_vticev) =====
# Mere pokrova: x, y kot v ohisju, zn = 49.9 - globina.  Okvir v ohisju: y 13.47-27.47 (ustje dol), globina 14.1-27.7 (zn 22.2-35.8).
def prizma_x(tocke_y_zn, x0, x1):                       # prerez v (y, zn), izvlecen po x
    return mf.CrossSection([tocke_y_zn]).extrude(x1-x0).transform(np.array([[0,0,1,x0],[1,0,0,0],[0,1,0,0]],float))
def prizma_zn(tocke_x_y, z0, z1):                       # prerez v (x, y), izvlecen po zn (pri tisku navpicno)
    return mf.CrossSection([tocke_x_y]).extrude(z1-z0).translate([0,0,z0])
PARA=((103.6,194.5),(205.5,300.5)); VODILA=(106.8,148.275,191.5,208.5,253.0,297.5)
ZS=22.0                                                 # hrbet okvirja (globina 27,9)
kb=lambda x0,x1,y0,y1,z0,z1: mf.Manifold.cube([x1-x0,y1-y0,z1-z0]).translate([x0,y0,z0])
for a,b in PARA: M=M-kb(a-0.4,b+0.4,25.9,27.6,ZS,26.3)   # notranja stena pokrova se umakne vrhu okvirja
D=mf.Manifold()
D=D+kb(103.2,300.9,27.6,29.2,1.9,33.3)                  # strop nad okvirjema: prevzame silo, ko vtic potisnes gor
for a,b in PARA: D=D+prizma_x([(27.7,ZS-6.2),(27.7,ZS),(21.5,ZS)],a-0.4,b+0.4)   # naslon za hrbet okvirja, 45 stopinj (tisk brez podpor)
for c in VODILA:                                        # T-vodilo pod stropom, tece po globini; zadnji 3 mm so tesnejsi (zatakne)
    T=lambda hw: [(c-1.0,27.7),(c-1.0,25.9),(c-hw,25.9),(c-hw,24.1),(c+hw,24.1),(c+hw,25.9),(c+1.0,25.9),(c+1.0,27.7)]
    D=D+prizma_zn(T(2.0),ZS-0.1,33.3)+prizma_zn(T(2.15),ZS-0.1,ZS+3.0)
M=M+D
m=M.to_mesh(); t=trimesh.Trimesh(m.vert_properties[:,:3],m.tri_verts); print('z vodili:',t.is_watertight, round(t.volume/1000,2), len(t.split()))
t.export('Hymer_ohisje_V7_zadnji_pokrov.stl')

# ===== 28. 12. (2): celni steni ob koncih okvirjev - zapreta pogled na tiskanino in privezeta strop =====
# Levo (K1): stena od hrbta pokrova do 0,6 mm pred tiskanino; spodaj se konca nad stebrickom plosce (y do 12,5); 0,43 mm od dela na tiskanini (x do 101,97).
D2=kb(102.4,103.2,12.9,29.2,1.9,33.3)
# Desno (K4): stena od dna pokrova do stropa + strop podaljsan do stranske stene pokrova (x 304,1).
D2=D2+kb(300.9,301.7,4.7,29.2,1.9,33.3)+kb(300.9,304.2,27.6,29.2,1.9,33.3)
M=M+D2
m=M.to_mesh(); t=trimesh.Trimesh(m.vert_properties[:,:3],m.tri_verts); print('s celnima stenama:',t.is_watertight, round(t.volume/1000,2), len(t.split()))
t.export('Hymer_ohisje_V7_zadnji_pokrov.stl')
