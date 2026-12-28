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

# ===== 28. 12.: lezisci za okvirja vticev (okvirja stojita na jezickih; glej OPOMBE) =====
# Mere pokrova: x, y kot v ohisju, zn = 49.9 - globina. Okvir: y 11.4-26.4, globina 14.3-27.9 (zn 22.0-35.6).
def prizma(tocke_y_zn, x0, x1):
    cs=mf.CrossSection([tocke_y_zn]); s=cs.extrude(x1-x0)            # (y, zn, h)
    return s.transform(np.array([[0,0,1,x0],[1,0,0,0],[0,1,0,0]],float))  # -> (x, y, zn)
ZB=21.8                      # hrbet okvirja (globina 28.1)
def rebro(x0,x1,ydno=11.4): return prizma([(26.7,ZB-(26.7-ydno)),(26.7,ZB),(ydno,ZB)],x0,x1)   # trikotnik 45 stopinj, tiska se brez podpor
def polica(x0,x1): return rebro(x0,x1,8.3)+box(x1-x0,3.0,35.3-ZB,(x0+x1)/2,9.8,ZB)            # nosi okvir od spodaj (y 8.3-11.3)
def naslon(x0,x1,y0=11.4): return rebro(x0,x1,y0)+box(x1-x0,26.4-y0,2.5,(x0+x1)/2,(26.4+y0)/2,ZB)
def zaskocka(x0,x1):       # prst nad okvirjem z nosom pred sprednjo ploskvijo okvirja (globina 14.1)
    return prizma([(26.6,25.7),(27.8,25.7),(27.8,36.7),(26.6,36.7),(26.0,36.1),(26.0,35.8),(26.6,35.8)],x0,x1)
L=mf.Manifold()
for a,b in ((106.6,110.7),(144.0,151.4),(188.7,192.8),(207.0,211.3),(248.6,257.4),(294.7,298.8)): L=L+polica(a,b)
for a,b in ((126.0,128.0),(169.0,171.0),(229.0,231.0),(275.0,277.0)): L=L+rebro(a,b)
L=L+naslon(193.2,194.6)+naslon(205.4,206.7)
# krajna naslona sta zunaj notranje stene (ta sega od x 107,6 do 299), zato sta spojena s sosednjo polico
L=L+rebro(105.0,106.7,14.5)+box(1.3,26.4-14.5,2.5,105.65,(26.4+14.5)/2,ZB)+rebro(298.7,300.4)+box(1.3,15.0,2.5,299.75,18.9,ZB)
# okvir ima na sredini rezo (x 146,5-150 oz. 250-256), zato prst sega cez obe steni ob njej; jezickov tam ni (K1 do 140, K2 od 155; K3 do 245, K4 od 261)
L=L+zaskocka(141.5,153.5)+zaskocka(246.5,259.5)
M=M+L
m=M.to_mesh(); t=trimesh.Trimesh(m.vert_properties[:,:3],m.tri_verts); print('z lezisci:',t.is_watertight, round(t.volume/1000,2), len(t.split()))
t.export('Hymer_ohisje_V7_zadnji_pokrov.stl')
