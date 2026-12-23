#!/usr/bin/python3.12
"""LA1: Bahnen und Vias der Leistungsnetze nahe U1, C1, D2, C21/C26, U3/U4, TP6 (aus modell/platine_*.json)."""
import json
A='A/'
t=json.load(open(A+'modell/platine_bahnen.json')); v=json.load(open(A+'modell/platine_vias.json')); z=json.load(open(A+'modell/platine_zonen.json')); b=json.load(open(A+'modell/platine_bauteile.json'))
def zeig(netz,x0,y0,x1,y1,txt=''):
    print('==',netz,txt,(x0,y0,x1,y1))
    for q in t:
        if q['netz']==netz and min(q['x1'],q['x2'])<=x1 and max(q['x1'],q['x2'])>=x0 and min(q['y1'],q['y2'])<=y1 and max(q['y1'],q['y2'])>=y0: print('  Bahn %-6s %.2f  (%.2f|%.2f) -> (%.2f|%.2f)  %.2f mm'%(q['lage'],q['breite'],q['x1'],q['y1'],q['x2'],q['y2'],q['laenge']))
    for q in v:
        if q['netz']==netz and x0<=q['x']<=x1 and y0<=q['y']<=y1: print('  Via (%.2f|%.2f) %.1f/%.1f %s-%s'%(q['x'],q['y'],q['durchmesser'],q['bohrung'],q['von'],q['bis']))
def pads(*refs):
    for r in refs:
        for p in b[r]['pads']:
            print('  Pad %s.%s %-18s (%.2f|%.2f) %.2fx%.2f %s'%(r,p['nr'],p['netz'],p['x'],p['y'],p['dx'],p['dy'],','.join(p['kupfer'])))
if __name__=='__main__':
    zeig('BATT_SENSED_P',40,84,90,112,'U1, C1'); pads('C1','C2','U1')
    zeig('BATT_N',66,92,82,108,'U1.13, C1.2')
    zeig('SYS_BUS_P',95,85,126,116,'TP6, C408'); zeig('BATT_N',100,78,126,118,'D2')
    zeig('SYS_BUS_P',20,155,100,185,'eFuses'); pads('C21','C26'); 
    zeig('BATT_N',30,160,50,182,'U3'); zeig('BATT_N',80,160,100,182,'U4')
    zeig('MAIN_COMMON',60,85,80,106,'A/OUT'); zeig('SYS_BUS_P',60,85,95,106,'C')
