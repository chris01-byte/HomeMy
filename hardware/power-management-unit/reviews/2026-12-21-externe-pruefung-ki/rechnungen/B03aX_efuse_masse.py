#!/usr/bin/env python3
"""B03aX: Anbindung der Massepins (8) und freiliegenden Pads (25) von U3/U4, dazu U30.4/9, U51.4/9, U1.13/16, U2.6: alle Bahnen, Vias und gefuellten Flaechen,
die das Pad oder eine angeschlossene Bahn beruehren (Kopie der Platinendatei, pcbnew)."""
import pcbnew
A='A'
b=pcbnew.LoadBoard(A+'/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb')
mm=lambda v:round(v/1e6,3)
tr=[t for t in b.GetTracks() if t.Type()!=pcbnew.PCB_VIA_T]; vi=[t for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T]
zo=[z for z in b.Zones() if not z.GetIsRuleArea()]
def pads(ref,num): return [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber()==num]
def zeig(ref,num):
    for p in pads(ref,num):
        net=p.GetNetCode(); c=p.GetPosition(); lay=pcbnew.F_Cu
        T=[t for t in tr if t.GetNetCode()==net and t.GetLayer()==lay and (p.HitTest(t.GetStart()) or p.HitTest(t.GetEnd()))]
        V=[v for v in vi if v.GetNetCode()==net and p.HitTest(v.GetPosition())]
        Z=[]
        for z in zo:
            if z.GetNetCode()==net and z.IsOnLayer(lay):
                f=z.GetFilledPolysList(lay)
                poly=pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(poly,lay,0,5000,pcbnew.ERROR_INSIDE)
                q=pcbnew.SHAPE_POLY_SET(poly); q.BooleanIntersection(f)
                if q.Area()>0: Z.append((z.GetZoneName(),round(q.Area()/1e12,3)))
        print(f"{ref}.{num} {p.GetNetname()} Pad ({mm(c.x)}|{mm(c.y)}) {mm(p.GetSizeX())}x{mm(p.GetSizeY())}")
        for t in T: print(f"    Bahn F.Cu {mm(t.GetWidth())} mm ({mm(t.GetStart().x)}|{mm(t.GetStart().y)})-({mm(t.GetEnd().x)}|{mm(t.GetEnd().y)})")
        for v in V: print(f"    Via ({mm(v.GetPosition().x)}|{mm(v.GetPosition().y)}) {mm(v.GetWidth(pcbnew.F_Cu))}/{mm(v.GetDrillValue())}")
        print('    Flaeche F.Cu im Pad:',Z or 'keine')
for r,n in (('U3','8'),('U3','25'),('U4','8'),('U4','25'),('U30','4'),('U30','9'),('U51','4'),('U51','9'),('U1','13'),('U1','16'),('U2','6'),('U2','2')): zeig(r,n)
print('\nUmgebung U4: alle Bahnen und Vias des Netzes BATT_N im Fenster 84..96 / 170..184')
for t in tr+vi:
    if t.GetNetname()=='BATT_N':
        q=t.GetPosition() if t in vi else t.GetStart(); e=q if t in vi else t.GetEnd()
        if 84e6<q.x<96e6 and 170e6<q.y<184e6 or 84e6<e.x<96e6 and 170e6<e.y<184e6:
            print('  ', 'Via' if t in vi else b.GetLayerName(t.GetLayer()), mm(q.x),mm(q.y),'->',mm(e.x),mm(e.y), mm(t.GetWidth(pcbnew.F_Cu)) if t in vi else mm(t.GetWidth()))
print('\nUmgebung U3: BATT_N im Fenster 34..46 / 170..184')
for t in tr+vi:
    if t.GetNetname()=='BATT_N':
        q=t.GetPosition() if t in vi else t.GetStart(); e=q if t in vi else t.GetEnd()
        if 34e6<q.x<46e6 and 170e6<q.y<184e6 or 34e6<e.x<46e6 and 170e6<e.y<184e6:
            print('  ', 'Via' if t in vi else b.GetLayerName(t.GetLayer()), mm(q.x),mm(q.y),'->',mm(e.x),mm(e.y), mm(t.GetWidth(pcbnew.F_Cu)) if t in vi else mm(t.GetWidth()))
