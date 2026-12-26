#!/usr/bin/python3.12
"""LA1: freie Plätze für die übrigen neuen Teile (Umriss mit Lötflächen: 0805 3,5x2,1 mm, 1206 4,6x2,3 mm, SOD-123W 4,6x2,3 mm, 2512 7,7x3,9 mm)"""
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from LA1_platz import *
def z(t,w,h,geb,ziel,netze,n=3,**k): print(t,'Ziel (%.1f|%.1f)'%ziel); suche(w,h,geb,ziel,netze,n=n,schritt=.25,**k)
z('U2 Filter CS+/CS- (4 x 0805)',3.5,2.1,(166,86,190,112),(172.5,98),('BATT_N','MOTION_KELVIN_N','MOTION_KELVIN_P','MOTION_CS_P'),n=8)
z('U1 VS: 1 uF 1206',4.6,2.3,(58,86,90,114),(69.75,101.1),('BATT_N','BATT_SENSED_P'),n=5)
z('U1 VS/CS: 0805',3.5,2.1,(58,86,90,114),(70.5,101.1),('BATT_N','BATT_SENSED_P'),n=10)
z('U1: SOD-123W',4.6,2.3,(58,86,90,114),(70.5,101.1),('BATT_N','BATT_SENSED_P'),n=6)
z('U11: 0805',3.5,2.1,(24,66,56,96),(33,79),('BATT_N','LOGIC_GND'),n=5)
z('U30: 0805',3.5,2.1,(205,155,235,185),(217,169),('CHOP_GND','MOTION_BUS_P'),n=3)
print('Elko 12,5 mm mit Widerstand 2512'); 
for r in ((93.0,98.6,106.5,112.1),(92.5,98.6,105.9,112.1),(98.45,90.65,102.35,98.35),(92.0,97.0,105.5,110.4)): print('  ',r,'frei' if frei(r,ab=.1) is None else 'belegt durch '+frei(r,ab=.1),inhalt(r,('SYS_BUS_P','BATT_N')))
for L in ('In1.Cu','In2.Cu','B.Cu'):
    r=(93.,96.,106.,111.); m=[(t['netz'],t['breite']) for t in T if t['lage']==L and max(t['x1'],t['x2'])>r[0] and min(t['x1'],t['x2'])<r[2] and max(t['y1'],t['y2'])>r[1] and min(t['y1'],t['y2'])<r[3]]; fl=[(a['netz'],a['prioritaet']) for a in Z if a['lage']==L and any(q[0]<r[2] and q[2]>r[0] and q[1]<r[3] and q[3]>r[1] for q in a['fuellstuecke_bbox_mm2'])]; print('  Lage',L,'Bahnen',sorted(set(m))[:14],'Flächen',fl)
