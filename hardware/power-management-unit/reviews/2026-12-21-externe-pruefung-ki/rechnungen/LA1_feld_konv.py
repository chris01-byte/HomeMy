#!/usr/bin/python3.12
"""LA1: Netzfeinheit der Platinenmatrix prüfen: geschlossene Schleifen mit 0,5-mm-Raster (eigenes Raster LA1_ras) gegen die Matrix (1 mm)."""
import sys,time,numpy as np, resource
sys.dont_write_bytecode=True
import U02_peec as U
h=float(sys.argv[1]); f=float(sys.argv[2])
R='A/rechnungen/'
z=np.load(R+('LA1_L_2MHz.npz' if f>1e6 else 'LA1_L_50kHz.npz')); n=[str(x[2]) for x in z['namen']]; ix={k:i for i,k in enumerate(n)}; w=2*np.pi*f
if h<1: U.A=R+'LA1_ras/'
M=U.Modell(h,f); D=[str(i) for i in range(7,14)]; S=[str(i) for i in range(2,7)]; A8=[str(i) for i in range(1,9)]
T={'J1':[('J1',A8)],'J2':[('J2',A8)],'J3':[('J3',A8)],'J4':[('J4',A8)],'RSH1_1':[('RSH1',['1'])],'RSH1_4':[('RSH1',['4'])],'D1_1':[('D1',['1'])],'D1_2':[('D1',['2'])],'Q123D':[('Q1',D),('Q2',D),('Q3',D)],'Q123S':[('Q1',S),('Q2',S),('Q3',S)],
 'Q456S':[('Q4',S),('Q5',S),('Q6',S)],'Q456D':[('Q4',D),('Q5',D),('Q6',D)],'C4910_1':[('C409',['1']),('C410',['1'])],'C4910_2':[('C409',['2']),('C410',['2'])],'RSH2_1':[('RSH2',['1'])],'RSH2_4':[('RSH2',['4'])],'Q7D':[('Q7',D)],'Q7S':[('Q7',S)],'Q9S':[('Q9',S)],'Q9D':[('Q9',D)],
 'C312_1':[('C312',['1'])],'C312_2':[('C312',['2'])],'U3IN':[('SYS_BUS_P',38.0,163.0,0)],'U3GND':[('BATT_N',37.5,178.0,2)],'D404_1':[('D404',['1'])],'D404_2':[('D404',['2'])]}
BEZ={'RSH1_1':'J1','D1_1':'J1','Q123D':'RSH1_4','Q456S':'Q123S','C4910_1':'Q456D','RSH2_1':'Q456D','U3IN':'Q456D','D404_1':'Q456D','Q7D':'RSH2_4','Q9S':'Q7S','J3':'Q9D','C312_1':'Q9D'}
def vert(k):
    v=np.zeros(M.nn); defs=T[k]
    for d in defs:
        if len(d)==4: iy,ix_=M.zelle(d[1],d[2]); c=[M.idx[d[3],iy,ix_]]; assert M.grid[d[3],iy,ix_]==M.nr[d[0]]
        else: c=M.zellen(*d)
        v[c]+=1/len(c)/len(defs)
    return v
# Schleifen als Liste (von, nach) je Leiter
SCH={'J1-RSH1-Q123-Q456-C409/410-J2':[('J1','RSH1_1'),('RSH1_4','Q123D'),('Q123S','Q456S'),('Q456D','C4910_1'),('C4910_2','J2')],
 'C409/410-RSH2-Q7-Q9-J3/J4':[('C4910_1','RSH2_1'),('RSH2_4','Q7D'),('Q7S','Q9S'),('Q9D','J3'),('J4','C4910_2')],
 'C312-J3/J4':[('C312_1','J3'),('J4','C312_2')],
 'C409/410-U3':[('C4910_1','U3IN'),('U3GND','C4910_2')],
 'J1-D1-J2':[('J1','D1_1'),('D1_2','J2')],
 'C409/410-D404':[('C4910_1','D404_1'),('D404_2','C4910_2')]}
t0=time.time()
for k,L in SCH.items():
    if len(sys.argv)>3 and k not in sys.argv[3:]: continue
    J=sum(vert(b)-vert(a) for a,b in L); x,it=M.loesen(J,tol=2e-3); zz=x@M.Zmul(x)
    y=np.zeros(len(n))
    for a,b in L:
        for q,vz in ((a,-1),(b,1)):
            if q in ix: y[ix[q]]+=vz
    zm=y@z['Z']@y
    print('%-32s h=%.2f mm: %.2f nH %.2f mOhm | Matrix (1 mm): %.2f nH %.2f mOhm | Iter %d %.0f s %.1f GB'%(k,h,zz.imag/w*1e9,zz.real*1e3,zm.imag/w*1e9,zm.real*1e3,it,time.time()-t0,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e6),flush=True)
