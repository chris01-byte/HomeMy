#!/usr/bin/env python3
"""Gegenprüfung B03b, neuer Befund: Schluss der Sensorversorgung J24.1 (HALL_SUPPLY) gegen die Ladeleitung (Akkuspannung).
ngspice. Netzliste: J24.1 - C403 100n - D403 (TPD1E10B06: VBR 6 V, RDYN 0,32 Ohm, VC 10 V bei 1 A, 14 V bei 5 A) - U401.VOUT;
U401 TPS22943: PMOS mit Bodydiode VOUT->VIN, SLVS832D S.11 (9.1.3 "If the voltage at the VOUT pin is larger than the VIN pin, large currents may flow");
V3V3: 44,5 µF nominal (C238, C239, C402, C405, 100-nF-Stützer), mit 0,8 gerechnet; Last 33 Ohm (100 mA).
Annahmen: Quelle 60 mOhm, Litze AWG 26 0,135 Ohm/m (hin; Rückweg über die Leistungsmasse 20 mOhm), 1 µH/m, Bahnwiderstand der Bodydiode 0,3/1/3 Ohm.
Fall a: D403 bleibt ganz (günstigster Fall), Fall b: D403 brennt offen."""
import subprocess, tempfile, os
from pathlib import Path
def lauf(u, l, rb, d403):
    r = 0.06 + 0.135*l + 0.02; L = 1e-6*l
    net = f"""* J24
V1 bat 0 DC 0 PWL(0 0 1u 0 1.05u {u})
R1 bat n1 {r}
L1 n1 hs {L}
C403 hs 0 100n
{'D403 hs 0 DESD' if d403 else '* D403 offen'}
.model DESD D(IS=1e-20 N=1 BV=6.5 IBV=1m RS=0.32)
DB hs v3 DBODY
.model DBODY D(IS=1e-10 N=1.2 RS={rb})
C3 v3 0 35.6u IC=3.3
RL v3 0 33
.ic v(v3)=3.3 v(hs)=3.3
.tran 50n 2m 0 50n UIC
.control
set noaskquit
run
meas tran t36 when v(v3)=3.6 rise=1
meas tran t60 when v(v3)=6.0 rise=1
meas tran t65 when v(v3)=6.5 rise=1
meas tran v100 find v(v3) at=101u
meas tran v1m find v(v3) at=1001u
meas tran imax max v1#branch
meas tran imin min v1#branch
quit
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)/'x.cir'; p.write_text(net)
        # Kathode/Anode: D403 leitet im Durchbruch von hs (Kathode) nach 0 -> D hier mit Kathode an hs
        net2 = net.replace('D403 hs 0 DESD', 'D403 0 hs DESD'); p.write_text(net2)
        o = subprocess.run(['ngspice','-b',str(p)], capture_output=True, text=True, cwd=d).stdout
    w = {}
    for z in o.splitlines():
        t = z.split('=')
        if len(t) >= 2 and t[0].strip() in ('t36','t60','t65','v100','v1m','imax','imin'):
            try: w[t[0].strip()] = float(t[1].split()[0])
            except ValueError: pass
    return w
f = lambda x: '%.1f µs' % ((x-1e-6)*1e6) if x else 'nie'
for d403 in (True, False):
    print('D403', 'bleibt ganz' if d403 else 'offen')
    for u in (30.0, 42.0):
        for l in (0.5, 2.0):
            for rb in (0.3, 1.0, 3.0):
                w = lauf(u, l, rb, d403)
                print('  U=%.0f V, Leitung %.1f m, Rb=%.1f Ohm: V3V3 > 3,6 V nach %s, > 6,0 V nach %s, > 6,5 V nach %s; nach 0,1 ms %.1f V, nach 1 ms %.1f V; Strom aus der Quelle bis %.0f A' % (u, l, rb, f(w.get('t36')), f(w.get('t60')), f(w.get('t65')), w.get('v100',float('nan')), w.get('v1m',float('nan')), -w.get('imin',0)))
print('J24.2 / J15.1 an 42 V über 1 kOhm (R404/R414): %.0f mA in den ADC-Pin, %.2f W im Widerstand 0805; mit 10 kOhm %.1f mA, %.2f W' % ((42-3.6-.3), (42-3.9)**2/1000, (42-3.9)/10, (42-3.9)**2/10000))
