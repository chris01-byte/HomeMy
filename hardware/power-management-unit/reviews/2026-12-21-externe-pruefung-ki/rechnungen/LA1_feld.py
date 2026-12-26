#!/usr/bin/python3.12
"""LA1: Erweiterung der Platinenmatrix aus U02 um 21 Anschlüsse (C1, VS/A/C-Abgriffe und Masse von U1, C21/C26, Plätze für Pufferkondensator, Zusatzkeramik, Klemmdiode).
Löser und Raster aus U02_peec.py (selbst gelesen), eigene Strommuster; Kopplung mit den 49 gespeicherten Mustern aus U02_peec_zw. Zur Prüfung werden zwei vorhandene Muster neu gelöst.
Aufruf: LA1_feld.py <frequenz_Hz> <ausgabe.npz> [teil von]"""
import sys,os,time,numpy as np
sys.dont_write_bytecode=True
import U02_peec as U
f=float(sys.argv[1]); aus=sys.argv[2]; h=1.0
teil=int(sys.argv[3]) if len(sys.argv)>3 else 0; von=int(sys.argv[4]) if len(sys.argv)>4 else 1
D=[str(i) for i in range(7,14)]; S=[str(i) for i in range(2,7)]; A8=[str(i) for i in range(1,9)]
REF={'BSENSED':('RSH1_4',[('RSH1',['4'])]),'MCOMMON':('Q123S',[('Q1',S),('Q2',S),('Q3',S)]),'SYS':('Q456D',[('Q4',D),('Q5',D),('Q6',D)]),'SENSED':('RSH2_4',[('RSH2',['4'])]),'COMMON':('Q7S',[('Q7',S)]),
     'BUS':('Q9D',[('Q9',D)]),'GND':('J2',[('J2',A8)]),'FUSED':('J1',[('J1',A8)])}
NEU=[ # Netz, Name, Zellen (Netzname, x, y, Lage)
 ('GND','U1GND',[('BATT_N',72.5,105.5,2)]),('GND','C1_2',[('BATT_N',75.5,95.5,2)]),('GND','CB_2',[('BATT_N',90.5,97.5,2),('BATT_N',91.5,97.5,2)]),('GND','CX_2',[('BATT_N',116.5,57.5,2),('BATT_N',116.5,58.5,2)]),
 ('GND','C21_2',[('BATT_N',36.5,170.5,2)]),('GND','C26_2',[('BATT_N',84.5,171.5,2)]),('GND','DN_2',[('BATT_N',50.5,95.5,2),('BATT_N',51.5,95.5,2)]),('GND','TP15',[('BATT_N',104.0,124.0,0)]),('GND','CY_2',[('BATT_N',88.5,94.5,2),('BATT_N',89.5,94.5,2)]),
 ('SYS','CB_1',[('SYS_BUS_P',89.5,90.5,0),('SYS_BUS_P',90.5,90.5,0),('SYS_BUS_P',89.5,90.5,3),('SYS_BUS_P',90.5,90.5,3)]),('SYS','CX_1',[('SYS_BUS_P',118.5,57.5,0),('SYS_BUS_P',118.5,58.5,0)]),('SYS','CT',[('SYS_BUS_P',88.9,90.3,3)]),
 ('SYS','C21_1',[('SYS_BUS_P',37.5,165.8,0),('SYS_BUS_P',38.5,165.8,0)]),('SYS','C26_1',[('SYS_BUS_P',87.3,166.0,0)]),('SYS','TP6A',[('SYS_BUS_P',100.7,90.3,0)]),
 ('BSENSED','VSB',[('BATT_SENSED_P',60.1,89.7,3)]),('BSENSED','DN_1',[('BATT_SENSED_P',50.5,90.5,0),('BATT_SENSED_P',51.5,90.5,0)]),
 ('MCOMMON','AT',[('MAIN_COMMON',65.3,91.5,0)]),
 ('COMMON','SRCT',[('MOTION_COMMON',179.1,82.2,0)]),
 ('GND','DQ_2',[('BATT_N',196.5,52.5,2)]),('BUS','DQ_1',[('MOTION_BUS_P',194.5,52.5,0)]),
]
KONTR=[('SYS','C4910_1',[('C409',['1']),('C410',['1'])]),('GND','C4910_2',[('C409',['2']),('C410',['2'])])]
M=U.Modell(h,f)
def vert(defs):
    v=np.zeros(M.nn)
    for d in defs:
        if len(d)==4:
            iy,ix=M.zelle(d[1],d[2])
            if M.grid[d[3],iy,ix]!=M.nr[d[0]]: raise SystemExit('Zelle nicht auf Netz: %s ist %s'%(d,M.namen.get(int(M.grid[d[3],iy,ix]))))
            c=[M.idx[d[3],iy,ix]]
        else: c=M.zellen(*d)
        v[c]+=1/len(c)/len(defs)
    return v
sig=lambda n:'LA1_zw/%g_%s.npz'%(f,n); t0=time.time(); lab={k:set(M.lab[np.nonzero(vert(v[1]))[0]]) for k,v in REF.items()}
alle=[(k,REF[k][0],n,d) for k,n,d in NEU]+[(k,REF[k][0],'K_'+n,d) for k,n,d in KONTR]
for q,(k,r,n,d) in enumerate(alle):
    if q%von!=teil or os.path.exists(sig(n)): continue
    v=vert(d)
    if set(M.lab[np.nonzero(v)[0]])!=lab[k]: print('ACHTUNG nicht verbunden',k,n)
    x,it=M.loesen(v-vert(REF[k][1]),tol=2e-3); zi=M.Zmul(x); z=x@zi; np.savez(sig(n),I=x.astype(np.complex64),ZI=zi.astype(np.complex64))
    print('%-8s %-7s -> %-8s L=%7.2f nH R=%6.3f mOhm  Iter %d  %.0f s'%(k,r,n,z.imag/M.w*1e9,z.real*1e3,it,time.time()-t0),flush=True)
if all(os.path.exists(sig(a[2])) for a in alle) and teil==0:
    alt=np.load('U02_L_1mm_%s.npz'%('2MHz' if f>1e6 else '50kHz')); namen=[tuple(str(y) for y in x) for x in alt['namen']]
    E=[np.load('U02_peec_zw/%g_%g_%s_%s_%s.npz'%(h,f,*n)) for n in namen]+[np.load(sig(a[2])) for a in alle]
    I=np.array([e['I'] for e in E]); ZI=np.array([e['ZI'] for e in E]); Z=I.astype(complex)@ZI.astype(complex).T; Z=(Z+Z.T)/2
    na=namen+[(a[0],a[1],a[2]) for a in alle]; n0=len(namen)
    print('Kontrolle alter Block: größte Abweichung %.3g nH'%(np.abs((Z[:n0,:n0]-alt['Z']).imag).max()/M.w*1e9))
    ix={n[2]:i for i,n in enumerate(na)}
    for k in ('C4910_1','C4910_2'): i,j=ix[k],ix['K_'+k]; print('Kontrolle neu gelöst',k,'%.3f / %.3f nH, Kopplung %.3f nH'%(Z[i,i].imag/M.w*1e9,Z[j,j].imag/M.w*1e9,Z[i,j].imag/M.w*1e9))
    be=[i for i,n in enumerate(na) if not n[2].startswith('K_')]; Z=Z[np.ix_(be,be)]; na=[na[i] for i in be]
    ev=np.linalg.eigvalsh(Z.imag/M.w)*1e9; print('Eigenwerte L nH: kleinster %.4f, zweiter %.4f, größter %.1f'%(ev[0],ev[1],ev[-1]))
    np.savez(aus,Z=Z,namen=np.array(na),f=f,h=h); print('gespeichert',aus,Z.shape,'%.0f s'%(time.time()-t0))
