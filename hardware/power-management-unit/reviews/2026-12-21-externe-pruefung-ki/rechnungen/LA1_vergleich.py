#!/usr/bin/python3.12
"""LA1: Prüfung des ngspice-Modells an bekannten Ergebnissen (W03 geeicht typisch: Kern W03_c; U02; ZT1s)."""
import sys,time,json; sys.dont_write_bytecode=True
from LA1_kenn import *
F={'stopp45':dict(I3=22.5,I5=22.5,U0=37.,toff2=1e-6),'stopp100':dict(I3=50.,I5=50.,U0=37.,toff2=1e-6),
 'klemme':dict(fehler='J3',LF=30e-9,RF=2e-3,U0=42.),'sysg':dict(fehler='SYS',LF=10e-9,RF=2e-3,U0=42.,motion=False),'sys':dict(fehler='SYS',LF=10e-9,RF=2e-3,U0=42.),'j9':dict(fehler='J9',LF=30e-9,RF=5e-3,U0=42.)}
W={'stopp45':'SYSmax 46.3, VS1min 33.9, U1 sperrt nicht','stopp100':'SYSmax 53.2, VS1min -16.5, sperrt nach 9.4 us bei -16.4 A, OVP 23 us','klemme':'SRC -63 (Streuung -74/-50/-20), SR33 110, SR100 67, I2off 271, VDS7 98, VS 8.7..58.2, SYS 7.2..62.5, IN3 64.4, Rueckstrom U3 133',
 'sysg':'VS -11.7..67.6, SYS -13.3, IQmax 326, unter -1 V 1.1 us, POR 1.7 us, U3 rueck 293','sys':'VS -3.7..64.2, SYSmin -6.2, IQ 282, POR 0.8 us','j9':'IN3 am Kern 51.7 (0,5 m Kabel?), ngspice W03 75..90 V am Pin, 68 V an C21 am Stecker'}
E={}
for n in (sys.argv[1:] or F):
    t0=time.time(); p=dict(F[n],VBR1=51.5,VBR2=51.5); r,D=rechne('vgl_'+n,p,'2n 40u 0 25n' if n!='j9' else '1n 12u 0 10n'); E[n]=r
    print('%-9s %.0f s | SYS %.1f..%.1f | VS %.1f..%.1f | CS1min %.1f | SRC %.1f | SR33 %.0f SR100 %.0f | I2off %.0f t %.2f | VDS7 %.0f | IQ %.0f..%.0f | IN3 %.1f..%.1f | I3 %.0f..%.0f | t_neg %.2f t_por %.2f | U1 sperrt %.1f us bei %.1f A | HGATE %.1f us | OVP-Zeit %.1f'%(n,time.time()-t0,r['SYSmin'],r['SYSmax'],r['VS1min'],r['VS1max'],r['CS1min'],r['SRCmin'],r['SR33'],r['SR100'],r['I2off'],r['t_lp2'],r['VDS7'],r['IQmin'],r['IQmax'],r['IN3min'],r['IN3max'],r['i3min'],r['i3max'],r['t_vsneg'],r['t_por'],r['t_ld1'],r['IQ_ld1'],r['t_lh1'],r['t_ovp3']))
    print('          bekannt:',W[n]); print('          Grenzen:',kurz(r)); sys.stdout.flush()
json.dump(E,open('A/rechnungen/LA1_vergleich.json','w'),indent=1)
