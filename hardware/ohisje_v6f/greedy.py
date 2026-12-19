import numpy as np,struct
def rects2d(M):
    """Greedy: merge runs in rows, then identical runs across consecutive rows. M[i,j] bool. returns (i0,i1,j0,j1)."""
    out=[];open_={}
    for i in range(M.shape[0]+1):
        runs=set()
        if i<M.shape[0]:
            r=np.flatnonzero(np.diff(np.r_[0,M[i].astype(np.int8),0]))
            runs={(int(a),int(b)) for a,b in zip(r[::2],r[1::2])}
        new={}
        for k,i0 in open_.items():
            if k in runs: new[k]=i0
            else: out.append((i0,i,k[0],k[1]))
        for k in runs:
            if k not in new: new[k]=i
        open_=new
    return out
def mesh(V,origin,res):
    """V[x,y,z] bool -> triangles with outward normals"""
    tris=[]
    P=np.pad(V,1)
    o=np.array(origin,float)-res
    for ax in range(3):
        D=np.diff(P.astype(np.int8),axis=ax)  # +1: empty->solid along +ax (face normal -ax), -1: solid->empty (normal +ax)
        for s in range(D.shape[ax]):
            sl=np.take(D,s,axis=ax)
            for sign in (1,-1):
                M=(sl==sign)
                if not M.any(): continue
                for a0,a1,b0,b1 in rects2d(M):
                    # coords: axis ax at plane s+1 (in padded index), other two axes
                    oth=[k for k in range(3) if k!=ax]
                    def pt(u,v):
                        p=[0,0,0];p[ax]=s+1;p[oth[0]]=u;p[oth[1]]=v
                        return o+np.array(p,float)*res
                    A,B,C,Dd=pt(a0,b0),pt(a1,b0),pt(a1,b1),pt(a0,b1)
                    # determine orientation: normal = sign<0 -> +ax
                    n=np.cross(B-A,C-A); want=np.zeros(3);want[ax]=1 if sign<0 else -1
                    if np.dot(n,want)>0: tris+= [(A,B,C),(A,C,Dd)]
                    else: tris+= [(A,C,B),(A,Dd,C)]
    return np.array(tris)
def write(fn,T,name=b'Hymer'):
    T=T.astype(np.float32);n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);n/=np.linalg.norm(n,axis=1)[:,None]+1e-12
    with open(fn,'wb') as o:
        o.write(name.ljust(80,b' '));o.write(struct.pack('<I',len(T)))
        a=np.zeros(len(T),dtype=[('n','<3f4'),('v','<9f4'),('a','<u2')]);a['n']=n;a['v']=T.reshape(-1,9);o.write(a.tobytes())
    vol=np.einsum('ij,ij->i',T[:,0].astype(float),np.cross(T[:,1].astype(float),T[:,2].astype(float))).sum()/6
    print(fn,len(T),'tris, vol cm3',round(vol/1000,2))

def mesh_rect(V,xe,ye,ze):
    """V[x,y,z] bool na pravokotni mrezi z robovi xe,ye,ze -> trikotniki"""
    E=[np.r_[xe[0],xe,xe[-1]],np.r_[ye[0],ye,ye[-1]],np.r_[ze[0],ze,ze[-1]]]
    tris=[];P=np.pad(V,1)
    for ax in range(3):
        D=np.diff(P.astype(np.int8),axis=ax); oth=[k for k in range(3) if k!=ax]
        for s in range(D.shape[ax]):
            sl=np.take(D,s,axis=ax)
            for sign in (1,-1):
                M=(sl==sign)
                if not M.any(): continue
                for a0,a1,b0,b1 in rects2d(M):
                    def pt(u,v):
                        p=[0.0,0.0,0.0];p[ax]=E[ax][s+1];p[oth[0]]=E[oth[0]][u];p[oth[1]]=E[oth[1]][v];return np.array(p)
                    A,B,C,Dd=pt(a0,b0),pt(a1,b0),pt(a1,b1),pt(a0,b1)
                    n=np.cross(B-A,C-A); want=np.zeros(3);want[ax]=1 if sign<0 else -1
                    if np.dot(n,want)>0: tris+= [(A,B,C),(A,C,Dd)]
                    else: tris+= [(A,C,B),(A,Dd,C)]
    return np.array(tris)
