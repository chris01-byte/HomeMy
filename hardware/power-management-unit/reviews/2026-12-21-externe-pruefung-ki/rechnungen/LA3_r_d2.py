#!/usr/bin/python3.12
"""LA3: Gleichstromwiderstand D2.2 -> J2 nur über die BATT_N-Flächen auf In2 (Raster 0,5 mm, 35 um, 20 °C; ohne Hilfe der Außenlagen, also obere Schranke) und Vergleich der Füllung bei R33"""
import sys; sys.dont_write_bytecode=True
import pcbnew as p, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
A='SCRATCH/pruefung/'; F=p.FromMM; T=p.ToMM; h=.5
def raster(b,lay=None,name=None,h_=None):
    from PIL import Image, ImageDraw
    k=8; im=Image.new('1',(280*k,260*k)); d=ImageDraw.Draw(im); m=k
    for z in b.Zones():
        if z.GetNetname()!='BATT_N' or z.GetIsRuleArea() or p.In2_Cu not in z.GetLayerSet().Seq(): continue
        f=z.GetFilledPolysList(p.In2_Cu)
        for o in range(f.OutlineCount()):
            c=f.Outline(o); d.polygon([(T(c.CPoint(i).x)*m,T(c.CPoint(i).y)*m) for i in range(c.PointCount())],fill=1)
            for q in range(f.HoleCount(o)): c=f.Hole(o,q); d.polygon([(T(c.CPoint(i).x)*m,T(c.CPoint(i).y)*m) for i in range(c.PointCount())],fill=0)
    a=np.array(im); q=k//2; return a[q//2::q,q//2::q][:520,:560]
def solve(M,q,s):
    ix=-np.ones(M.shape,int); ix[M]=np.arange(M.sum()); n=M.sum(); I=[];J=[]
    for a,b_ in ((ix[:,:-1],ix[:,1:]),(ix[:-1],ix[1:])): m=(a>=0)&(b_>=0); I.append(a[m]); J.append(b_[m])
    I=np.concatenate(I);J=np.concatenate(J); g=1/(1.7241e-8/35e-6); W=sp.coo_matrix((np.full(len(I),g),(I,J)),(n,n)); W=W+W.T; L=sp.diags(np.asarray(W.sum(1)).ravel())-W
    near=lambda x,y: sorted(((i-y/h+.5)**2+(j-x/h+.5)**2,ix[i,j]) for i in range(int(y/h)-3,int(y/h)+4) for j in range(int(x/h)-3,int(x/h)+4) if 0<=i<520 and 0<=j<560 and ix[i,j]>=0)[:4]
    r=np.zeros(n); Q=[k for x,y in q for _,k in near(x,y)]; S=sorted({k for x,y in s for _,k in near(x,y)})
    comp=sp.csgraph.connected_components(W)[1]
    if not set(comp[Q])&set(comp[S]): return None
    e=np.where(comp==comp[S[0]],0.,1.); e[S]+=1e9; L=L+sp.diags(e)
    for k in Q: r[k]+=1/len(Q)
    M_=sp.diags(1/L.diagonal()); v,inf=sl.cg(L.tocsr(),r,tol=1e-8,maxiter=20000,M=M_); print('CG',inf); return v[Q].mean()
V={}
for nm,f in (('Original',A+'paket/hardware/power-management-unit/rev-a3-layout-280x260/kicad/HomeMy_PMU_RevA.kicad_pcb'),('Satz a',A+'arbeit/kopie/LA3/kicad/HomeMy_PMU_RevA.kicad_pcb')):
    b=p.LoadBoard(f); d=[(T(t.GetPosition().x),T(t.GetPosition().y)) for t in b.GetTracks() if t.Type()==p.PCB_VIA_T and t.GetNetname()=='BATT_N' and 104<T(t.GetPosition().x)<106 and 81<T(t.GetPosition().y)<87]; j=[(T(a.GetPosition().x),T(a.GetPosition().y)) for a in b.FindFootprintByReference('J2').Pads()]
    r=solve(raster(b),d,j); print(nm,'Vias D2.2',d,'J2-Stifte',len(j),'R über In2:',None if r is None else '%.2f mOhm'%(r*1e3))

def fl(f):
    b=p.LoadBoard(f); o=[]
    for z in b.Zones():
        if z.GetNetname()=='BATT_N' and p.F_Cu in z.GetLayerSet().Seq() and z.GetZoneName()=='A2/BATTERY_RETURN':
            c=p.SHAPE_POLY_SET(z.GetFilledPolysList(p.F_Cu)); r=p.SHAPE_POLY_SET(); r.NewOutline(); [r.Append(F(x),F(y)) for x,y in ((160,105.5),(166,105.5),(166,110.5),(160,110.5))]; c.BooleanIntersection(r); o.append(round(c.Area()/1e12,4))
    return o
print('BATT_N-Fläche auf F.Cu um R33 (mm2):',fl(A+'paket/hardware/power-management-unit/rev-a3-layout-280x260/kicad/HomeMy_PMU_RevA.kicad_pcb'),fl(A+'arbeit/kopie/LA3/kicad/HomeMy_PMU_RevA.kicad_pcb'))
