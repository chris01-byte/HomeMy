#!/usr/bin/python3.12
"""LA1: feines Raster (0,2 mm) eines Fensters der Platine; Bahnen unter 0,35 mm werden auf 0,35 mm verbreitert gezeichnet, damit schräge Bahnen verbunden bleiben (Innenlagen-Induktivität ändert sich dadurch um höchstens 0,1 nH/mm).
Aufruf: LA1_fenster_raster.py h x0 y0 x1 y1 name"""
import sys,json,numpy as np,pcbnew
from PIL import Image,ImageDraw
A='A/'
h,x0,y0,x1,y1=[float(a) for a in sys.argv[1:6]]; name=sys.argv[6]
SS=2 if h>=0.2 else 1; sc=SS/h; W,H=x1-x0,y1-y0; nx,ny=int(round(W/h)),int(round(H/h))
b=pcbnew.LoadBoard(A+'kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb'); LAG=[pcbnew.F_Cu,pcbnew.In1_Cu,pcbnew.In2_Cu,pcbnew.B_Cu]; mm=lambda v:v/1e6
nets={n.GetNetname():i for i,n in b.GetNetInfo().NetsByNetcode().items()}; names={v:k for k,v in nets.items()}
grid=np.zeros((4,ny,nx),np.int32); X=lambda v:(mm(v)-x0)*sc-0.5; Y=lambda v:(mm(v)-y0)*sc-0.5
def poly(dr,ps,net):
    for i in range(ps.OutlineCount()):
        o=ps.Outline(i); p=[(X(o.CPoint(k).x),Y(o.CPoint(k).y)) for k in range(o.PointCount())]
        if len(p)>2: dr.polygon(p,fill=net)
        for j in range(ps.HoleCount(i)):
            q=ps.Hole(i,j); q=[(X(q.CPoint(k).x),Y(q.CPoint(k).y)) for k in range(q.PointCount())]
            if len(q)>2: dr.polygon(q,fill=0)
duenn=pcbnew.FromMM(0.35)
for li,L in enumerate(LAG):
    im=Image.new('I',(int(round(W*sc)),int(round(H*sc))),0); dr=ImageDraw.Draw(im)
    for z in b.Zones():
        if z.GetIsRuleArea() or not z.IsOnLayer(L): continue
        poly(dr,z.GetFilledPolysList(L),z.GetNetCode())
    for t in b.GetTracks():
        if t.GetClass()=='PCB_VIA':
            if t.IsOnLayer(L):
                p=t.GetPosition(); r=mm(t.GetWidth(L))/2*sc; cx,cy=X(p.x),Y(p.y); dr.ellipse([cx-r,cy-r,cx+r,cy+r],fill=t.GetNetCode())
        elif t.GetLayer()==L:
            s,e=t.GetStart(),t.GetEnd(); w=max(t.GetWidth(),duenn); wp=mm(w)*sc; a=(X(s.x),Y(s.y)); c=(X(e.x),Y(e.y))
            d=np.hypot(c[0]-a[0],c[1]-a[1]); 
            if d>0:
                ux,uy=(c[0]-a[0])/d*wp/2,(c[1]-a[1])/d*wp/2; dr.polygon([(a[0]-uy,a[1]+ux),(c[0]-uy,c[1]+ux),(c[0]+uy,c[1]-ux),(a[0]+uy,a[1]-ux)],fill=t.GetNetCode())
            for q in (a,c): dr.ellipse([q[0]-wp/2,q[1]-wp/2,q[0]+wp/2,q[1]+wp/2],fill=t.GetNetCode())
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(L): ps=pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps,L,0,10000,pcbnew.ERROR_INSIDE); poly(dr,ps,p.GetNetCode())
    a=np.array(im).reshape(ny,SS,nx,SS).transpose(0,2,1,3).reshape(ny,nx,SS*SS)
    if SS==1: grid[li]=a[:,:,0]
    else:
        g=np.zeros((ny,nx),np.int32); best=np.zeros((ny,nx),int)
        for k in range(SS*SS):
            c=(a==a[:,:,k:k+1]).sum(2)*(a[:,:,k]>0); m=c>best; g[m]=a[:,:,k][m]; best[m]=c[m]
        grid[li]=np.where(best>=SS*SS/2,g,0)
inn=lambda x,y,r=0: x0+r<x<x1-r and y0+r<y<y1-r
vias=[(mm(t.GetPosition().x)-x0,mm(t.GetPosition().y)-y0,mm(t.GetDrillValue()),t.GetNetCode()) for t in b.GetTracks() if t.GetClass()=='PCB_VIA' and inn(mm(t.GetPosition().x),mm(t.GetPosition().y))]
pads=[]
for f in b.GetFootprints():
    for p in f.Pads():
        q=p.GetPosition(); s=p.GetBoundingBox(); d=p.GetDrillSize()
        if inn(mm(q.x),mm(q.y),0.3): pads.append((f.GetReference(),p.GetNumber(),mm(q.x)-x0,mm(q.y)-y0,mm(s.GetLeft())-x0,mm(s.GetTop())-y0,mm(s.GetRight())-x0,mm(s.GetBottom())-y0,p.GetNetCode(),mm(d.x),int(p.IsOnLayer(pcbnew.F_Cu)),int(p.IsOnLayer(pcbnew.B_Cu))))
nt=[]
for f in b.GetFootprints():
    if f.GetReference().startswith('NT'):
        xs=[p.GetBoundingBox() for p in f.Pads()]; u=[min(mm(s.GetLeft()) for s in xs),min(mm(s.GetTop()) for s in xs),max(mm(s.GetRight()) for s in xs),max(mm(s.GetBottom()) for s in xs)]
        if inn(u[0],u[1]) and inn(u[2],u[3]): nt.append((f.GetReference(),u[0]-x0,u[1]-y0,u[2]-x0,u[3]-y0))
import os; os.makedirs(A+'rechnungen/LA1_ras/'+name,exist_ok=True)
np.savez_compressed(A+'rechnungen/LA1_ras/%s/U02_raster_%g.npz'%(name,h),grid=grid,cov=np.zeros(1),vias=np.array(vias),h=h)
json.dump(dict(namen=names,pads=pads,nt=nt),open(A+'rechnungen/LA1_ras/%s/U02_raster_%g.json'%(name,h),'w'))
print(name,grid.shape,'belegt',int((grid>0).sum()),'Vias',len(vias),'Pads',len(pads),[n[0] for n in nt])
