#!/usr/bin/python3.12
"""LA2: Ergänzung der Platinenmatrix aus U02 (1-mm-Raster) um Anschlüsse für mögliche neue Bauteile. Benutzt den Feldlöser U02_peec.py unverändert.
Neue Strommuster (Bezug wie in U02: SYS -> Q456D, GND -> J2):
 EKA  Elko zwischen C410 und C409, Rand der SYS_BUS_P-Fläche (100|91,5) und BATT_N-Fläche (100|104,6)
 EKB  Elko rechts von C408: SYS_BUS_P-Rand (122,5|89) und BATT_N In2 (128|96)
 MKR  Keramik neben RSH2: SYS_BUS_P-Rand (122,5|58) und BATT_N In2 (125,5|58)
 EIN  Klemmdiode und RC-Glied am Akkueingang hinter RSH1: BATT_SENSED_P (44,5|70), BATT_N In2 (40,5|70); Bezug RSH1.4
Aufruf: LA2_feld.py <frequenz> ; Ausgabe LA2_work/feld_<f>.npz mit Zeilen gegen alle 49 Muster und untereinander"""
import sys,os,time
os.environ.setdefault('OMP_NUM_THREADS','1')
import numpy as np
A='A/rechnungen/'; os.chdir(A); sys.path.insert(0,A); sys.dont_write_bytecode=True
import U02_peec as U
f=float(sys.argv[1]); h=1.0; M=U.Modell(h,f); t0=time.time()
D=[str(i) for i in range(7,14)]; A8=[str(i) for i in range(1,9)]
def vert(defs):
    v=np.zeros(M.nn)
    for d in defs:
        if d[0]=='XY':
            iy,ix=M.zelle(d[2],d[3]); assert M.grid[d[4],iy,ix]==M.nr[d[1]],('XY nicht auf Netz',d,M.namen.get(int(M.grid[d[4],iy,ix]))); c=[M.idx[d[4],iy,ix]]
        else: c=M.zellen(*d)
        v[c]+=1/len(c)/len(defs)
    return v
REF={'SYS':vert([('Q4',D),('Q5',D),('Q6',D)]),'GND':vert([('J2',A8)]),'BSENSED':vert([('RSH1',['4'])])}
xy=lambda n,P,l:[('XY',n,x,y,l) for x,y in P]
NEU={('SYS','EKA_1'):xy('SYS_BUS_P',[(98.5,90.5),(99.5,90.5),(100.5,90.5),(101.5,90.5)],0),
     ('GND','EKA_2'):xy('BATT_N',[(98.5,105.5),(99.5,105.5),(100.5,105.5),(101.5,105.5)],0),
     ('SYS','EKB_1'):xy('SYS_BUS_P',[(121.5,87.5),(121.5,88.5),(121.5,89.5)],0),
     ('GND','EKB_2'):xy('BATT_N',[(128.5,96.5),(129.5,96.5),(130.5,96.5)],2),
     ('SYS','MKR_1'):xy('SYS_BUS_P',[(121.5,57.5),(121.5,58.5),(121.5,59.5)],0),
     ('GND','MKR_2'):xy('BATT_N',[(126.5,57.5),(126.5,58.5),(126.5,59.5)],2),
     ('BSENSED','EIN_1'):xy('BATT_SENSED_P',[(44.5,68.5),(44.5,69.5),(44.5,70.5),(44.5,71.5)],0),
     ('GND','EIN_2'):xy('BATT_N',[(40.5,68.5),(40.5,69.5),(40.5,70.5),(40.5,71.5)],2)}
z=np.load('U02_L_1mm_%s.npz'%('2MHz' if f>1e6 else '50kHz')); alt=[tuple(str(q) for q in x) for x in z['namen']]
E={}
for (n,p),d in NEU.items():
    J=vert(d)-REF[n]; x,k=M.loesen(J,tol=2e-3); zi=M.Zmul(x); E[p]=(x,zi); q=x@zi
    print('%-6s L=%7.2f nH R=%6.3f mOhm Iter %d %.0f s'%(p,q.imag/M.w*1e9,q.real*1e3,k,time.time()-t0),flush=True)
nn=list(E); Zn=np.array([[E[a][0]@E[b][1] for b in nn] for a in nn]); Zn=(Zn+Zn.T)/2
Za=np.zeros((len(nn),len(alt)),complex)
for j,n in enumerate(alt):
    I=np.load('U02_peec_zw/%g_%g_%s_%s_%s.npz'%(h,f,*n))['I']
    for i,a in enumerate(nn): Za[i,j]=I@E[a][1]
np.savez('LA2_work/feld_%s.npz'%('2MHz' if f>1e6 else '50kHz'),Zn=Zn,Za=Za,neu=np.array(nn),alt=np.array(alt),f=f)
print('fertig %.0f s'%(time.time()-t0))
