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
