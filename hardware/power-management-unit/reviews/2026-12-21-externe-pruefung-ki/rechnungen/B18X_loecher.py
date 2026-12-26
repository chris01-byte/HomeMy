#!/usr/bin/python3.12
"""Gegenprüfung B18-01: kleinster Abstand Lochmitte -> Kupfer je Lage/Netz und nächstes Bauteil, direkt aus der Platinendatei.
Eigenes Verfahren: Kupfer als Polygone (Bahnen, Vias, Pads, gefüllte Zonen), Abstand Punkt-Polygon über SHAPE_POLY_SET.
"""
import math, sys
import pcbnew
P='A/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb'
b=pcbnew.LoadBoard(P)
LAG=[pcbnew.F_Cu,pcbnew.In1_Cu,pcbnew.In2_Cu,pcbnew.B_Cu]
mm=lambda v:v/1e6
def dist_poly(ps,pt):
    # Abstand Punkt zu Polygonsatz (0 innerhalb)
    if ps.OutlineCount()==0: return 1e9
    if ps.Contains(pt): return 0.0
    best=1e18
    for i in range(ps.OutlineCount()):
        ketten=[ps.Outline(i)]+[ps.Hole(i,h) for h in range(ps.HoleCount(i))]
        for k in ketten:
            n=k.PointCount()
            for a in range(n):
                p=k.CPoint(a); q=k.CPoint((a+1)%n)
                dx,dy=q.x-p.x,q.y-p.y; L=dx*dx+dy*dy
                t=0 if L==0 else max(0,min(1,((pt.x-p.x)*dx+(pt.y-p.y)*dy)/L))
                d=math.hypot(p.x+t*dx-pt.x,p.y+t*dy-pt.y)
                best=min(best,d)
    return best/1e6
loch={}
for f in b.GetFootprints():
    if f.GetReference().startswith('H') and f.GetReference()[1:].isdigit():
        for p in f.Pads(): loch[f.GetReference()]=(p.GetPosition(),mm(p.GetDrillSize().x))
print('Loch   Lage   kleinster Abstand Lochmitte->Kupfer je Netz (mm), bis 6 mm')
for h in sorted(loch,key=lambda s:int(s[1:])):
    pt,d=loch[h]
    for lay in LAG:
        erg={}
        for t in b.GetTracks():
            if t.GetClass()=='PCB_VIA':
                if not t.IsOnLayer(lay): continue
                dd=math.hypot(t.GetPosition().x-pt.x,t.GetPosition().y-pt.y)/1e6-mm(t.GetWidth(lay))/2
            else:
                if t.GetLayer()!=lay: continue
                a,e=t.GetStart(),t.GetEnd(); dx,dy=e.x-a.x,e.y-a.y; L=dx*dx+dy*dy
                q=0 if L==0 else max(0,min(1,((pt.x-a.x)*dx+(pt.y-a.y)*dy)/L))
                dd=math.hypot(a.x+q*dx-pt.x,a.y+q*dy-pt.y)/1e6-mm(t.GetWidth())/2
            if dd<6: erg[t.GetNetname()]=min(erg.get(t.GetNetname(),9e9),dd)
        for z in b.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(lay): continue
            bb=z.GetBoundingBox(); bb.Inflate(int(7e6))
            if not bb.Contains(pt): continue
            dd=dist_poly(z.GetFilledPolysList(lay),pt)
            if dd<6: erg[z.GetNetname()+'*']=min(erg.get(z.GetNetname()+'*',9e9),dd)
        for f in b.GetFootprints():
            for p in f.Pads():
                if f.GetReference()==h or not p.IsOnLayer(lay): continue
                if math.hypot(p.GetPosition().x-pt.x,p.GetPosition().y-pt.y)>12e6: continue
                ps=pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps,lay,0,5000,pcbnew.ERROR_INSIDE)
                dd=dist_poly(ps,pt)
                if dd<6: erg[p.GetNetname()+'(Pad %s.%s)'%(f.GetReference(),p.GetNumber())]=dd
        print('%-4s (%6.1f|%6.1f) Ø%.1f %-6s '%(h,mm(pt.x),mm(pt.y),d,b.GetLayerName(lay)),', '.join('%s %.2f'%(k,v) for k,v in sorted(erg.items(),key=lambda x:x[1])[:5]))
print('\nBauteile nahe den Löchern: Abstand Lochmitte -> Courtyard / Pad-Hülle (mm), kleiner 9 mm')
for h in sorted(loch,key=lambda s:int(s[1:])):
    pt,_=loch[h]; l=[]
    for f in b.GetFootprints():
        if f.GetReference()==h: continue
        cy=f.GetCourtyard(pcbnew.F_CrtYd)
        dd=dist_poly(cy,pt) if cy.OutlineCount() else 1e9
        if dd<9: l.append((round(dd,2),f.GetReference(),f.GetValue()[:18]))
    print(h,sorted(l)[:8])
