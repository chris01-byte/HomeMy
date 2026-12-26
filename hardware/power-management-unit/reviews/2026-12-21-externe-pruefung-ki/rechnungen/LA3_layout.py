#!/usr/bin/python3
"""LA3: Machbarkeitsprobe: Kupfer und neue Plätze des Satzes (a) in einer Kopie der Platine (A/kopie/LA3/kicad). Original bleibt unverändert."""
import sys; sys.dont_write_bytecode=True
import pcbnew as p, os, math
A='SCRATCH/pruefung/'; Q=A+'paket/hardware/power-management-unit/rev-a3-layout-280x260/kicad/HomeMy_PMU_RevA.kicad_pcb'; Z=A+'arbeit/kopie/LA3/kicad/HomeMy_PMU_RevA.kicad_pcb'; LIB=os.path.dirname(Z)+'/libraries/'
b=p.LoadBoard(Q); F=p.FromMM; T=p.ToMM; V=lambda x,y:p.VECTOR2I(F(x),F(y)); FC,I1,I2,BC=p.F_Cu,p.In1_Cu,p.In2_Cu,p.B_Cu
TAP=[g for g in b.Groups() if g.GetName()=='PWR_TAP_CONTROL'][0]; ref={f.GetReference() for f in b.GetFootprints()}
def netz(n):
    x=b.FindNet(n)
    if not x or x.GetNetCode()<=0: x=p.NETINFO_ITEM(b,n); b.Add(x)
    return x
def nah(v,x,y,t=.03): return abs(T(v.x)-x)<t and abs(T(v.y)-y)<t
def such(n,l=None,a=None,e=None,via=None):
    r=[]
    for t in b.GetTracks():
        if t.GetNetname()!=n: continue
        if via: 
            if t.Type()==p.PCB_VIA_T and nah(t.GetPosition(),*via): r.append(t)
        elif t.Type()!=p.PCB_VIA_T and t.GetLayer()==l and ((nah(t.GetStart(),*a) and nah(t.GetEnd(),*e)) or (nah(t.GetStart(),*e) and nah(t.GetEnd(),*a))): r.append(t)
    assert r,('nicht gefunden',n,l,a,e,via); return r
def weg(*a,**k):
    for t in such(*a,**k): b.Delete(t)
def bahn(n,l,pts,w=.2,gr=True):
    for a,e in zip(pts,pts[1:]):
        t=p.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*e)); t.SetWidth(F(w)); t.SetLayer(l); t.SetNet(netz(n)); b.Add(t)
        if gr: TAP.AddItem(t)
def via(n,x,y,d=.6,h=.3,gr=True):
    v=p.PCB_VIA(b); v.SetPosition(V(x,y)); v.SetWidth(F(d)); v.SetDrill(F(h)); v.SetNet(netz(n)); b.Add(v)
    if gr: TAP.AddItem(v)
def teil(lib,name,r,wert,x,y,rot,nets):
    assert r not in ref,r; f=p.FootprintLoad(LIB+lib+'.pretty',name); f.SetFPID(p.LIB_ID(lib,name)); f.SetReference(r); f.SetValue(wert); b.Add(f); f.SetPosition(V(x,y)); f.SetOrientationDegrees(rot)
    f.Reference().SetLayer(p.F_Fab); f.Value().SetLayer(p.F_Fab)      # Aufdruck setzt der Bearbeiter
    for a in f.Pads():
        if a.GetNumber() in nets: a.SetNet(netz(nets[a.GetNumber()]))
    print('%-5s %-28s (%.2f|%.2f) %3.0f°'%(r,wert,x,y,rot),[(a.GetNumber(),a.GetNetname(),round(T(a.GetPosition().x),2),round(T(a.GetPosition().y),2)) for a in f.Pads()]); return f
def flaeche(n,l,pts,prio,mind=.25,abst=.25,name=''):
    z=p.ZONE(b); z.SetLayer(l); z.SetNet(netz(n)); o=z.Outline(); o.NewOutline(); [o.Append(F(x),F(y)) for x,y in pts]; z.SetMinThickness(F(mind)); z.SetLocalClearance(F(abst)); z.SetAssignedPriority(prio); z.SetPadConnection(p.ZONE_CONNECTION_FULL); z.SetZoneName(name); b.Add(z); return z
RE=lambda x0,y0,x1,y1:[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
# ---- 2512-Bauform für den Dämpfungswiderstand (fehlt in der Projektbibliothek)
f=p.FootprintLoad(LIB+'Resistor_SMD.pretty','R_0805_2012Metric'); f.SetFPID(p.LIB_ID('PMU_RevA','R_2512_6332Metric'))
for a in f.Pads(): a.SetPosition(V(-3.05 if a.GetNumber()=='1' else 3.05,0)); a.SetSize(p.VECTOR2I(F(1.3),F(3.4)))
for d in list(f.GraphicalItems()): f.Delete(d)
for lay,w,h in ((p.F_CrtYd,3.95,1.95),(p.F_Fab,3.15,1.6)):
    s=p.PCB_SHAPE(f,p.SHAPE_T_RECTANGLE); s.SetStart(V(-w,-h)); s.SetEnd(V(w,h)); s.SetLayer(lay); s.SetWidth(F(.05 if lay==p.F_CrtYd else .1)); f.Add(s)
p.FootprintSave(LIB+'PMU_RevA.pretty',f)
# ==== STUFE 1
# D2 breit: eigene BATT_N-Fläche auf In2, dünne Bahn weg
flaeche('BATT_N',I2,RE(100,76,116,92),60,.5,.3,'LA3/D2_BATT_N')
n=0
for t in list(b.GetTracks()):
    if t.GetNetname()!='BATT_N': continue
    if t.Type()==p.PCB_VIA_T:
        if nah(t.GetPosition(),111.27,83.66) or nah(t.GetPosition(),110.58,116.36): b.Delete(t); n+=1
    elif t.GetLayer()==I1 and all(109.9<T(v.x)<111.4 and 83.5<T(v.y)<116.5 for v in (t.GetStart(),t.GetEnd())): b.Delete(t); n+=1
print('dünne Bahn an D2: %d Stücke gelöscht'%n)
# Elko und Dämpfungswiderstand
weg('SYS_BUS_P',via=(100.66,90.25)); weg('SYS_BUS_P',FC,(100.66,90.25),(102.0,91.58)); weg('SYS_BUS_P',FC,(102.0,91.58),(102.0,113.0)); bahn('SYS_BUS_P',FC,[(102.4,90.0),(102.4,112.6),(102.0,113.0)])
teil('PMU_RevA','R_2512_6332Metric','R501','0R15 1% 1W',100.15,93.45,-90,{'1':'SYS_BUS_P','2':'SYS_BUS_DAMP'})
teil('Capacitor_THT','CP_Radial_D12.5mm_P5.00mm','C501','220uF100V',99.5,103.95,180,{'1':'SYS_BUS_DAMP','2':'BATT_N'})
flaeche('SYS_BUS_DAMP',FC,[(98.0,95.8),(101.6,95.8),(101.6,105.6),(97.6,105.6),(97.6,102.0),(98.0,101.0)],70,.25,.25,'LA3/SYS_BUS_DAMP')
flaeche('BATT_N',FC,RE(90.5,101.8,96.9,107.5),69,.25,.25,'LA3/C501_BATT_N')
for x,y in ((92.2,102.7),(92.2,104.3),(94.5,106.7),(96.0,106.7)): via('BATT_N',x,y,.8,.4,False)
D={f.GetReference():f for f in b.GetFootprints()}
if len(sys.argv)>1 and sys.argv[1]=='1':
    import shutil; Z=Z.replace('/LA3/kicad/','/LA3/stufe1/'); shutil.copytree(os.path.dirname(LIB[:-1]),os.path.dirname(Z),dirs_exist_ok=True)
    p.ZONE_FILLER(b).Fill(b.Zones()); p.SaveBoard(Z,b); print('nur Stufe 1 gespeichert'); sys.exit()
# ==== STUFE 2
# Klemmdioden an der Zuleitung von U3 und U4
teil('PMU_RevA','PTVS1_DFN8x6','D501','PTVS1-043C-H',34.6,162.6,180,{'1':'SYS_BUS_P','2':'BATT_N'})
flaeche('BATT_N',FC,RE(28.8,160.4,35.6,167.4),69,.25,.25,'LA3/D501_BATT_N')
for x,y in ((29.5,163.0),(29.5,164.8),(29.9,166.6),(31.4,166.6),(32.9,166.6)): via('BATT_N',x,y,.8,.4,False)
teil('PMU_RevA','PTVS1_DFN8x6','D502','PTVS1-043C-H',93.6,158.1,90,{'1':'SYS_BUS_P','2':'BATT_N'})
flaeche('BATT_N',FC,RE(89.8,154.5,97.5,159.7),69,.25,.25,'LA3/D502_BATT_N'); bahn('BATT_N',I2,[(93.6,157.2),(93.6,163.0)],7.4,False)
for x in (90.4,96.8):
    for y in (155.6,158.9): via('BATT_N',x,y,.8,.4,False)
# Filter an den Messeingängen von U2: neue Netze MOTION_CSN_F, MOTION_CSP_F
D={f.GetReference():f for f in b.GetFootprints()}
def padnetz(r,n,net): [a.SetNet(netz(net)) for a in D[r].Pads() if a.GetNumber()==n]
for r,n in (('U2','17'),('C11','2'),('C12','2')): padnetz(r,n,'MOTION_CSN_F')
for r,n in (('R30','1'),('R32','1')): padnetz(r,n,'MOTION_CSP_F')
KN,KP='MOTION_KELVIN_N','MOTION_KELVIN_P'
weg(KN,FC,(174.0,99.45),(177.42,100.0)); weg(KN,FC,(175.95,99.45),(174.0,99.45)); weg(KN,FC,(175.95,95.2),(175.95,99.45))
for a,e in (((173.4,99.45),(174.0,99.45)),((172.2,98.25),(173.4,99.45)),((171.2,98.25),(172.2,98.25))):
    for t in such(KN,FC,a,e): t.SetNet(netz('MOTION_CSN_F'))
teil('Resistor_SMD','R_0805_2012Metric','R502','4R7 1%',176.6,97.9,90,{'1':KN,'2':'MOTION_CSN_F'})
bahn(KN,FC,[(177.42,100.0),(176.6,99.18),(176.6,98.81)])
bahn('MOTION_CSN_F',FC,[(175.95,95.2),(176.6,95.85),(176.6,96.99),(175.9,96.99),(175.35,97.54),(175.35,98.9),(174.8,99.45),(174.0,99.45)])
weg(KP,I2,(180.3,101.5),(180.24,100.36))
for t in such(KP,I2,(180.24,100.36),(180.3,94.4))+such(KP,FC,(179.0,99.91),(180.24,100.36))+such(KP,FC,(179.0,93.91),(180.3,94.4))+such(KP,via=(180.3,94.4))+such(KP,via=(180.24,100.36)): t.SetNet(netz('MOTION_CSP_F'))
teil('Resistor_SMD','R_0805_2012Metric','R503','4R7 1%',182.6,98.6,0,{'1':'MOTION_CSP_F','2':KP})
bahn('MOTION_CSP_F',FC,[(180.24,100.36),(181.0,99.6),(181.69,98.91),(181.69,98.6)])
via(KP,183.6,99.95); bahn(KP,FC,[(183.51,98.6),(183.6,99.95)]); bahn(KP,I2,[(180.3,101.5),(181.2,100.6),(182.95,100.6),(183.6,99.95)])
teil('Capacitor_SMD','C_1206_3216Metric','C502','100nF100V C0G',182.4,96.1,0,{'1':'MOTION_CSN_F','2':'BATT_N'})
teil('Capacitor_SMD','C_1206_3216Metric','C503','100nF100V C0G',182.4,93.6,0,{'1':'MOTION_CSP_F','2':'BATT_N'})
bahn('MOTION_CSN_F',FC,[(175.95,95.2),(177.05,95.2),(177.35,95.5),(180.3,95.5),(180.92,96.1)]); bahn('MOTION_CSP_F',FC,[(180.3,94.4),(180.92,93.6)])
bahn('BATT_N',FC,[(183.88,96.1),(183.88,94.85),(183.88,93.6)],.5); via('BATT_N',183.88,94.85)
# zweite Durchkontaktierungen in der Leitung zu SRC von U2
via('MOTION_COMMON',181.55,101.72); bahn('MOTION_COMMON',I1,[(181.55,101.72),(182.28,101.21)]); bahn('MOTION_COMMON',FC,[(181.55,101.72),(181.5,102.0)])
# VS von U1: Netz MAIN_VS; der Platz C1 wird zum Kondensator hinter dem Widerstand
BS='BATT_SENSED_P'; weg(BS,I2,(60.24,96.79),(61.52,98.06)); n=0
for t in list(b.GetTracks()):
    if t.GetNetname()==BS and all(61.4<T(v.x)<77.2 and 94.9<T(v.y)<101.3 for v in (t.GetStart(),t.GetEnd())): t.SetNet(netz('MAIN_VS')); n+=1
for r,k in (('U1','22'),('C2','2'),('C1','1')): padnetz(r,k,'MAIN_VS')
D['C1'].SetValue('1uF100V'); print('MAIN_VS: %d Leitungsstücke umbenannt'%n)
teil('Resistor_SMD','R_0805_2012Metric','R504','100R 1%',59.6,99.0,0,{'1':BS,'2':'MAIN_VS'})
bahn(BS,FC,[(59.0,96.91),(58.69,97.4),(58.69,99.0)]); via('MAIN_VS',61.75,99.0); bahn('MAIN_VS',FC,[(60.51,99.0),(61.75,99.0)]); bahn('MAIN_VS',I2,[(61.75,99.0),(61.75,98.29),(61.52,98.06)])
teil('Diode_SMD','Nexperia_CFP3_SOD-123W','D503','PMEG10020ELR',81.0,92.4,90,{'1':'MAIN_VS','2':'MAIN_COMMON'})
bahn('MAIN_VS',FC,[(81.0,93.8),(81.0,95.95),(79.0,97.95),(77.0,97.95)])
teil('Capacitor_SMD','C_1206_3216Metric','C504','1uF100V X7R',44.0,92.6,-90,{'1':BS,'2':'BATT_N'})
bahn('BATT_N',FC,[(44.0,94.07),(44.0,95.6)],.8); via('BATT_N',43.4,95.6); via('BATT_N',44.6,95.6); bahn('BATT_N',FC,[(43.4,95.6),(44.6,95.6)],.5)
# EN-Kondensator neben R29
teil('Capacitor_SMD','C_0805_2012Metric','C505','1nF50V C0G',62.9,106.0,90,{'1':'MAIN_EN','2':'BATT_N'})
bahn('MAIN_EN',FC,[(65.0,106.91),(62.9,106.95)]); bahn('BATT_N',FC,[(62.9,105.05),(60.0,105.05)],1.0)
# Eingang von U30: Netz CHOP_IN
MB='MOTION_BUS_P'; n=0
for t in list(b.GetTracks()):
    if t.GetNetname()==MB and all(216.5<T(v.x)<224.6 and 159.9<T(v.y)<172.1 for v in (t.GetStart(),t.GetEnd())): t.SetNet(netz('CHOP_IN')); n+=1
for r,k in (('U30','5'),('U30','8'),('C300','1'),('D64','1')): padnetz(r,k,'CHOP_IN')
print('CHOP_IN: %d Leitungsstücke umbenannt'%n)
teil('Resistor_SMD','R_0805_2012Metric','R505','47R 1%',218.0,157.75,180,{'1':MB,'2':'CHOP_IN'})
bahn(MB,FC,[(218.91,157.75),(220.0,157.75)]); bahn('CHOP_IN',FC,[(217.09,157.75),(217.09,159.5),(217.45,160.0)])
teil('Diode_SMD','Nexperia_CFP3_SOD-123W','D504','PMEG10020ELR',220.2,165.5,180,{'1':'CHOP_IN','2':'CHOP_GND'})
bahn('CHOP_IN',FC,[(221.6,165.5),(221.6,167.0),(223.09,168.49),(223.09,168.89)]); via('CHOP_GND',218.9,164.35); bahn('CHOP_GND',FC,[(218.8,165.5),(218.9,164.35)])
for r,w in (('R7','100R'),('R8','100R'),('R9','100R'),('R10','100R'),('R400','4K7'),('C21','1uF100V'),('C26','1uF100V'),('C4','22nF50V'),('C11','10nF50V')): D[r].SetValue(w)
p.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); p.SaveBoard(Z,b)
print('gespeichert; offene Verbindungen',b.GetConnectivity().GetUnconnectedCount(False),'Bohrungen',sum(1 for t in b.GetTracks() if t.Type()==p.PCB_VIA_T))
