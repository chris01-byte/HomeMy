#!/usr/bin/python3.12
"""LA1: Welche Vias/Bahnen berühren die gefüllten BATT_N- und SYS-Flächen? (für die wahre Lage der Masseanbindung von U1, C1, C21, C26, D2)"""
import pcbnew, math
b=pcbnew.LoadBoard('A/kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb')
L={'F.Cu':pcbnew.F_Cu,'In1.Cu':pcbnew.In1_Cu,'In2.Cu':pcbnew.In2_Cu,'B.Cu':pcbnew.B_Cu}
zon=[z for z in b.Zones() if not z.GetIsRuleArea()]
def fl(x,y,netz,r=0.3):
    o=[]
    for n,l in L.items():
        for z in zon:
            if z.GetNetname()==netz and z.IsOnLayer(l):
                ps=z.GetFilledPolysList(l)
                p=pcbnew.VECTOR2I(int(x*1e6),int(y*1e6))
                if ps.Contains(p,-1,int(r*1e6)):
                    # zugehöriges Teilstück und Fläche
                    for i in range(ps.OutlineCount()):
                        q=pcbnew.SHAPE_POLY_SET(); q.AddOutline(ps.Outline(i))
                        if q.Contains(p,-1,int(r*1e6)): o.append('%s:%s(%.0f mm2)'%(n,z.GetZoneName(),abs(q.Area())/1e12))
    return o
for t,x,y,n in (('U1.13 Via',72.05,104.92,'BATT_N'),('U1 Via',66.69,105.10,'BATT_N'),('U1 Via',72.74,102.46,'BATT_N'),('C1.2 Via',75.36,95.35,'BATT_N'),('C1 Via',72.35,97.43,'BATT_N'),('In2-Bahn Mitte',69.5,104.75,'BATT_N'),('R29.2 F.Cu',65.0,105.09,'BATT_N'),
    ('C21.2 Via',36.50,170.63,'BATT_N'),('C21 In2',36.57,170.57,'BATT_N'),('C26.2 Via',84.74,171.01,'BATT_N'),('U3 EP Via',40.0,176.0,'BATT_N'),('U4 EP Via',90.0,176.0,'BATT_N'),('D2.2 Via',104.9,84.7,'BATT_N'),('D2 Bahn-Via',111.27,83.66,'BATT_N'),('D2 Bahnende',110.58,116.36,'BATT_N'),
    ('D404 Via',110.80,97.80,'BATT_N'),('VS-Abgriff B.Cu',60.08,89.66,'BATT_SENSED_P'),('A-Abgriff',65.26,91.92,'MAIN_COMMON'),('C-Abgriff',88.91,90.27,'SYS_BUS_P'),('TP6-Bahn',100.66,90.25,'SYS_BUS_P'),('C409.2 Via',106.5,94.2,'BATT_N'),('C410.2 Via',98.25,94.6,'BATT_N'),('C410 Via2',94.6,93.4,'BATT_N'),('C408 Via',120.6,96.8,'BATT_N')):
    print('%-18s (%.2f|%.2f) %-14s %s'%(t,x,y,n,fl(x,y,n)))
