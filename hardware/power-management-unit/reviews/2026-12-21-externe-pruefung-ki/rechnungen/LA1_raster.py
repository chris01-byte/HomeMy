#!/usr/bin/python3.12
"""U02: Kupfer der vier Lagen auf ein Raster abbilden (Netznummer je Zelle), Vias und Netzbrücken erfassen.
Eingang: A/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb (nur lesend). Ausgang: U02_raster_<h>.npz"""
import sys,json,math
import numpy as np
import pcbnew
from PIL import Image, ImageDraw
A='A/'
h=float(sys.argv[1]) if len(sys.argv)>1 else 1.0
SS=int(round(h/0.25))            # Unterabtastung 0,25 mm
b=pcbnew.LoadBoard(A+'kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb')
W,H=280,260
nx,ny=int(W/h),int(H/h)
LAG=[pcbnew.F_Cu,pcbnew.In1_Cu,pcbnew.In2_Cu,pcbnew.B_Cu]
mm=lambda v:v/1e6
nets={n.GetNetname():i for i,n in b.GetNetInfo().NetsByNetcode().items()}
names={v:k for k,v in nets.items()}
grid=np.zeros((4,ny,nx),dtype=np.int32)
cov=np.zeros((4,ny,nx),dtype=np.float32)
sc=1/0.25
def poly(draw,ps,net):
    for i in range(ps.OutlineCount()):
        o=ps.Outline(i)
        pts=[(mm(o.CPoint(k).x)*sc-0.5,mm(o.CPoint(k).y)*sc-0.5) for k in range(o.PointCount())]
        if len(pts)>2: draw.polygon(pts,fill=net)
        for j in range(ps.HoleCount(i)):
            hh=ps.Hole(i,j); q=[(mm(hh.CPoint(k).x)*sc-0.5,mm(hh.CPoint(k).y)*sc-0.5) for k in range(hh.PointCount())]
            if len(q)>2: draw.polygon(q,fill=0)
for li,L in enumerate(LAG):
    im=Image.new('I',(int(W*sc),int(H*sc)),0); dr=ImageDraw.Draw(im)
    for z in b.Zones():
        if z.GetIsRuleArea() or not z.IsOnLayer(L): continue
        poly(dr,z.GetFilledPolysList(L),z.GetNetCode())
    for t in b.GetTracks():
        if t.GetClass()=='PCB_VIA':
            if t.IsOnLayer(L):
                p=t.GetPosition(); r=mm(t.GetWidth(L))/2
                dr.ellipse([(mm(p.x)-r)*sc-0.5,(mm(p.y)-r)*sc-0.5,(mm(p.x)+r)*sc-0.5,(mm(p.y)+r)*sc-0.5],fill=t.GetNetCode())
        elif t.GetLayer()==L:
            ps=pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(ps,L,0,10000,pcbnew.ERROR_INSIDE); poly(dr,ps,t.GetNetCode())
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(L):
                ps=pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps,L,0,10000,pcbnew.ERROR_INSIDE); poly(dr,ps,p.GetNetCode())
    a=np.array(im)
    a=a.reshape(ny,SS,nx,SS).transpose(0,2,1,3).reshape(ny,nx,SS*SS)
    for iy in range(ny):
        for ix in range(nx):
            v,c=np.unique(a[iy,ix],return_counts=True)
            m=v>0
            if m.any():
                k=np.argmax(c*m); 
                if c[k]>=0.5*SS*SS: grid[li,iy,ix]=v[k]; cov[li,iy,ix]=c[k]/(SS*SS)
vias=[]
for t in b.GetTracks():
    if t.GetClass()=='PCB_VIA':
        p=t.GetPosition(); vias.append((mm(p.x),mm(p.y),mm(t.GetDrillValue()),t.GetNetCode()))
pads=[]
for f in b.GetFootprints():
    for p in f.Pads():
        q=p.GetPosition(); s=p.GetBoundingBox()
        d=p.GetDrillSize()
        pads.append((f.GetReference(),p.GetNumber(),mm(q.x),mm(q.y),mm(s.GetLeft()),mm(s.GetTop()),mm(s.GetRight()),mm(s.GetBottom()),p.GetNetCode(),mm(d.x),int(p.IsOnLayer(pcbnew.F_Cu)),int(p.IsOnLayer(pcbnew.B_Cu))))
nt=[]
for f in b.GetFootprints():
    if f.GetReference().startswith('NT'):
        q=f.GetBoundingBox(False); xs=[p.GetBoundingBox() for p in f.Pads()]
        nt.append((f.GetReference(),min(mm(s.GetLeft()) for s in xs),min(mm(s.GetTop()) for s in xs),max(mm(s.GetRight()) for s in xs),max(mm(s.GetBottom()) for s in xs)))
np.savez_compressed(A+'rechnungen/LA1_ras/U02_raster_%g.npz'%h,grid=grid,cov=cov,vias=np.array(vias),h=h)
json.dump(dict(namen=names,pads=pads,nt=nt),open(A+'rechnungen/LA1_ras/U02_raster_%g.json'%h,'w'))
for n in ('SYS_BUS_P','MOTION_SENSED_P','MOTION_COMMON','MOTION_BUS_P','CHOP_DRAIN','CHOPPER_N','BATT_N','LOGIC_GND','ARM_L_N','ARM_R_N','DRIVE_N','LIFT_N','CHOP_GND'):
    print(n,[int((grid[l]==nets[n]).sum()*h*h) for l in range(4)],'mm2 je Lage')
print(nt)
