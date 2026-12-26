#!/usr/bin/python3.12
"""LA1: weitere Vergleiche: C1 = 1 uF ohne Widerstand (N31-03), Freigabe auf Kurzschluss (U02-01) mit 10/47/100 Ohm."""
import sys,time; sys.dont_write_bytecode=True
from LA1_kenn import *
H=dict(fehler='SYS',LF=60e-9,RF=2e-3,U0=42.,VBR1=50.5,VBR2=50.5)
Fr=dict(fehler='arm',tF=0,LF=1e-9,RF=5e-3,U0=42.,LK3=0.75e-6,RK3=10e-3,VBST=5.05,VBUS0=0.6,toff2=1e-6,C3=1e-9)
F={'C1 100 nF':dict(H),'C1 1 uF':dict(H,C1=(1e-6,'CX7R',0.0)),'C1 1 uF + 0,47':dict(H,C1=(1e-6,'CX7R',0.47)),'frei 10':dict(Fr),'frei 47':dict(Fr,RG=47.),'frei 100':dict(Fr,RG=100.)}
W={'C1 100 nF':'ZT1s: 60..74 V','C1 1 uF':'ZT1s: 73..102 V','C1 1 uF + 0,47':'ZT1s: 54..69 V','frei 10':'U02 typ -44,7/-44,5 V, VDS rund 90 V','frei 47':'U02 typ -13,3/-14,0 V','frei 100':'-'}
for n in F:
    t0=time.time()
    try: r,D=rechne('vgl2_'+n.replace(' ','_').replace(',',''),F[n],'2n 22u 0 20n')
    except Exception as e: print(n,'FEHLER',str(e)[-200:]); continue
    print('%-16s %.0f s | VS %.1f..%.1f | SRC %.1f | VDS7 %.0f | I2 %.0f | SYS %.1f..%.1f | HGATE %.1f us | E7 %.1f mJ | bekannt: %s'%(n,time.time()-t0,r['VS1min'],r['VS1max'],r['SRCmin'],r['VDS7'],r['I7'],r['SYSmin'],r['SYSmax'],r['t_lh1'],r['E7']*1e3,W[n])); sys.stdout.flush()
