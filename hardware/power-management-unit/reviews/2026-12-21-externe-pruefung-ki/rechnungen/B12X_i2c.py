#!/usr/bin/env python3
"""B12X: I2C-Anstiegszeit SDA/SCL aus Lagenaufbau und wirklicher Lage der Bahnen (eigene Rechnung zu B12-06).
Kapazitaet je Bahnstueck: Streifenleiter/Mikrostreifen nach Wheeler/IPC, mit Pruefung ob ueber/unter der Bahn Kupfer liegt
(0,5-mm-Raster). Quellen: Lagenaufbau aus der .kicad_pcb, INA228 SLYS021A S. 5-7, ESP32-S3-WROOM-1 v1.8 S. 27 (CIN 2 pF),
Yageo RC0805FR 1 %.
"""
import math, re
from pathlib import Path
import pcbnew
A = Path(__file__).resolve().parent.parent
PCB = A/'kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb'
txt = PCB.read_text(encoding='utf-8')
i = txt.find('(stackup'); stk = txt[i:i+3000]
print('Lagenaufbau aus der Platinendatei:')
for m in re.finditer(r'\(layer "([^"]+)"\s*\(type "([^"]+)"\)(.*?)\n\t\t\t\)', stk, re.S):
    t = re.search(r'\(thickness ([\d.]+)', m[3]); e = re.search(r'\(epsilon_r ([\d.]+)', m[3])
    print('  ', m[1], m[2], t and t[1], e and e[1])
b = pcbnew.LoadBoard(str(PCB)); MM = 1e6
L = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
polys = {l: [] for l in L}
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for l in L:
        if z.IsOnLayer(l): polys[l].append((z.GetNetname(), z.GetFilledPolysList(l)))
def kupfer(l, x, y):
    p = pcbnew.VECTOR2I(int(x*MM), int(y*MM))
    return any(ps.Collide(p, int(0.3*MM)) for n, ps in polys[l])
# Abstaende (mm) und er aus dem Aufbau; Standard-JLC/PCBWay-Aufbau der Datei wird unten gedruckt
def aufbau():
    d = {}
    for m in re.finditer(r'\(layer "([^"]+)"\s*\(type "([^"]+)"\)(.*?)\n\t\t\t\)', stk, re.S):
        t = re.search(r'\(thickness ([\d.]+)', m[3]); e = re.search(r'\(epsilon_r ([\d.]+)', m[3])
        d[m[1]] = (float(t[1]) if t else 0, float(e[1]) if e else 0)
    return d
S = aufbau()
diel = [v for k, v in S.items() if k.startswith('dielectric')]
h12, e12 = diel[0]; h23, e23 = diel[1]; h34, e34 = diel[2]
e0 = 8.854e-12
def micro(w, h, t, er):   # F/m, Mikrostreifen nach Hammerstad (mit Dickenkorrektur)
    we = w + t/math.pi*(1+math.log(2*h/t))
    u = we/h
    ee = (er+1)/2+(er-1)/2/math.sqrt(1+12/u)
    z = 60/math.sqrt(ee)*math.log(8/u+u/4) if u < 1 else 120*math.pi/math.sqrt(ee)/(u+1.393+0.667*math.log(u+1.444))
    return math.sqrt(ee)/(299792458*z)
def platte(w, h, er): # eine Seite: Platte + Randfeld (2*h Verbreiterung)
    return e0*er*(w/h + 0.77 + 1.06*(w/h)**0.25 )
w, tA, tI = 0.2, S.get('F.Cu', (0.07, 0))[0], S.get('In1.Cu', (0.035, 0))[0]
print(f'   h(F-In1) {h12} er {e12}; h(In1-In2) {h23} er {e23}; h(In2-B) {h34} er {e34}; tA {tA} tI {tI}')
def cseg(l, x, y):
    # Nachbarlagen mit Kupfer
    if l == pcbnew.F_Cu:
        if kupfer(L[1], x, y): return micro(w, h12, tA, e12)*1.08     # Lack
        if kupfer(L[2], x, y): return micro(w, h12+h23, tA, e12)*1.08
        return micro(w, h12+h23+h34, tA, e12)
    if l == pcbnew.B_Cu:
        if kupfer(L[2], x, y): return micro(w, h34, tA, e34)*1.08
        if kupfer(L[1], x, y): return micro(w, h34+h23, tA, e34)*1.08
        return micro(w, h12+h23+h34, tA, e34)
    if l == pcbnew.In1_Cu: oben, unten, ho, hu, eo, eu = L[0], L[2], h12, h23, e12, e23
    else: oben, unten, ho, hu, eo, eu = L[3], L[1], h34, h23, e34, e23
    c = 0
    c += platte(w, ho, eo) if kupfer(oben, x, y) else platte(w, ho*6, eo)*0.5
    c += platte(w, hu, eu) if kupfer(unten, x, y) else platte(w, hu*3, eu)*0.7
    return c
for netz in ('I2C_SDA', 'I2C_SCL'):
    ges = 0; Ltot = 0; je = {}
    nv = 0
    for t in b.GetTracks():
        if t.GetNetname() != netz: continue
        if t.GetClass() == 'PCB_VIA': nv += 1; continue
        s, e = t.GetStart(), t.GetEnd(); n = max(1, int(t.GetLength()/MM/0.5))
        for k in range(n):
            f = (k+.5)/n; x = (s.x+(e.x-s.x)*f)/MM; y = (s.y+(e.y-s.y)*f)/MM
            c = cseg(t.GetLayer(), x, y)*t.GetLength()/MM/n*1e-3
            ges += c; je[t.GetLayer()] = je.get(t.GetLayer(), 0)+c
        Ltot += t.GetLength()/MM
    cv = nv*0.4e-12
    print(f'{netz}: {Ltot:.0f} mm, {nv} Vias: Bahn {ges*1e12:.1f} pF ({ges/Ltot*1e15:.0f} pF/m), Vias {cv*1e12:.1f} pF;', {b.GetLayerName(k): round(v*1e12, 1) for k, v in je.items()})
    for name, cpin, fr, fc in (('min', 2+2+1, .99, .85), ('typ', 5+3+3, 1.0, 1.0), ('max', 10+10+5, 1.01, 1.15)):
        C = (ges+cv)*fc + cpin*1e-12
        print(f'   {name}: C = {C*1e12:.0f} pF, tr(0,3..0,7 VDD) = 0,8473*R*C = {0.8473*4700*fr*C*1e9:.0f} ns; mit 0,5 m Kabel (50 pF) + 10 pF: {0.8473*4700*fr*(C+60e-12)*1e9:.0f} ns; mit 2,2 kOhm: {0.8473*2200*fr*C*1e9:.0f} ns')
# SCL bis zur sicher erkannten Flanke am ESP32 (0,75 VDD) und bis INA228-VIH (1,2 V); Treiber ESP-IDF v5.5 i2c_ll.h: scl_wait_high = half/2-2
half = 40e6/400e3/2; wait = (half/2-2+1)/40e6
print('ESP-IDF bei 400 kHz: SCL low %.2f us, Wartezeit auf die SCL-Flanke %.2f us (TRM v1.8 S. 991: SCL muss in dieser Zeit high werden)' % ((half+1)/40, wait*1e6))
for name, C in (('min', 62), ('typ', 78), ('max', 102), ('typ + Kabel an J23', 138)):
    rc = 4700*C*1e-12
    print('   SCL %-20s C %3d pF: 1,2 V nach %.0f ns, 0,55 VDD nach %.0f ns, 0,75 VDD nach %.0f ns' % (name, C, rc*math.log(3.3/2.1)*1e9, rc*math.log(1/.45)*1e9, rc*math.log(4)*1e9))
