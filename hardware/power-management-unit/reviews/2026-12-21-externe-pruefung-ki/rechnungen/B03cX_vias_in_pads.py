#!/usr/bin/python3.12
"""Gegenprüfung B03C-02: Vias in Lötflächen, direkt aus der KiCad-Platine (pcbnew), ohne das Datenmodell und ohne das Skript des ersten Prüfers.

Für jedes Via gegen jede bestückte SMD-Lötfläche mit Paste:
 - Anteil der Bohrungsfläche innerhalb der Lötstoppöffnung (Polygonschnitt)
 - Schutzmerkmale (Tenting/Plugging/Filling/Capping) des Vias
 - Lotvolumen je Pad aus der Pastenöffnung gegen Hülsenvolumen bei 0,25 und 0,30 mm fertigem Durchmesser
"""
import math, pcbnew
PCB='A/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb'
b=pcbnew.LoadBoard(PCB)
mm=pcbnew.ToMM
def circ(x,y,r,n=64):
    p=pcbnew.SHAPE_POLY_SET(); p.NewOutline()
    for i in range(n):
        a=2*math.pi*i/n; p.Append(int(x+r*math.cos(a)),int(y+r*math.sin(a)))
    return p
vias=[t for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T]
print('Vias gesamt',len(vias))
ds=b.GetDesignSettings()
for n in ('m_TentViasFront','m_TentViasBack','m_CoverViasFront','m_CoverViasBack','m_PlugViasFront','m_PlugViasBack','m_CapVias','m_FillVias'):
    print(n, getattr(ds,n,'-'))
print('SolderMaskExpansion',mm(ds.m_SolderMaskExpansion),'PasteMargin',mm(ds.m_SolderPasteMargin))
res=[]
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetAttribute()!=pcbnew.PAD_ATTRIB_SMD: continue
        if not p.IsOnLayer(pcbnew.F_Mask): continue
        poly=pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(poly,pcbnew.F_Cu,p.GetSolderMaskExpansion(pcbnew.F_Cu),2000,pcbnew.ERROR_INSIDE)
        bb=poly.BBox()
        for v in vias:
            pos=v.GetPosition(); d=v.GetDrillValue()
            if not(bb.GetLeft()-d<pos.x<bb.GetRight()+d and bb.GetTop()-d<pos.y<bb.GetBottom()+d): continue
            c=circ(pos.x,pos.y,d/2); a0=c.Area(); c.BooleanIntersection(poly)
            an=c.Area()/a0
            if an<=0.005: continue
            res.append((f.GetReference(),p.GetNumber(),p.GetNetname(),v.GetNetname(),mm(pos.x),mm(pos.y),mm(d),mm(v.GetWidth(pcbnew.F_Cu)),an,p,v,f))
import collections
print('%-6s %-4s %-26s %-26s %8s %8s %5s %5s %6s  Paste Pad  Padmass  Flaeche'%('Ref','Pad','Padnetz','Vianetz','x','y','Bohr','Via','Anteil'))
for r in sorted(res,key=lambda r:(-r[6],r[0],r[1])):
    p=r[9]; v=r[10]
    prot=[]
    for n in ('GetFrontTentingMode','GetBackTentingMode','GetFrontPluggingMode','GetBackPluggingMode','GetFillingMode','GetCappingMode'):
        if hasattr(v,n): prot.append('%s=%s'%(n[3:-4],getattr(v,n)()))
    paste=p.IsOnLayer(pcbnew.F_Paste)
    s=p.GetSize(pcbnew.F_Cu)
    pp=pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(pp,pcbnew.F_Cu,0,2000,pcbnew.ERROR_INSIDE)
    A=pp.Area()/1e12
    print('%-6s %-4s %-26s %-26s %8.3f %8.3f %5.2f %5.2f %5.0f%%  %-5s %s %.2fx%.2f A=%.3f %s'%(r[0],r[1] or '-',r[2],r[3],r[4],r[5],r[6],r[7],100*r[8],paste,'DNP' if r[11].IsDNP() else '',mm(s.x),mm(s.y),A,' '.join(prot)))
