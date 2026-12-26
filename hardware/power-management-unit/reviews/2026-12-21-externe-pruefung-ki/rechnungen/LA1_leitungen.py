#!/usr/bin/python3.12
"""LA1: induzierte Spannung in den Messleitungen von U1 und U2 und in der dünnen Bahn von D2 (Integral des Vektorpotentials längs der Leitung) für alle 70 Strommuster der Platinenmatrix.
Verfahren wie U02_messleitung.py (selbst gelesen), eigene Leitungswege aus modell/platine_bahnen.json. Ausgabe LA1_leit_<f>.npz"""
import sys,time,numpy as np, scipy.fft as sf
sys.dont_write_bytecode=True
import U02_peec as U
R='A/rechnungen/'; f=float(sys.argv[1]); h=1.0; tag='2MHz' if f>1e6 else '50kHz'
class KeinLU:
    def solve(s,x): raise RuntimeError
alt=U.sla.splu; U.sla.splu=lambda *a,**k: KeinLU(); M=U.Modell(h,f); U.sla.splu=alt
LAGE={'F':0,'1':1,'2':2,'B':3}
WEG={'VS':[('B',[(60.08,89.66),(60.24,89.82),(60.24,96.79)]),('2',[(60.24,96.79),(61.52,98.06),(69.21,97.48)]),('1',[(69.21,97.48),(69.87,98.87),(69.87,100.34)]),('F',[(69.87,100.34),(69.75,101.10)])],
 'VSC1':[('2',[(69.87,100.34),(75.16,100.36),(75.47,100.05)]),('B',[(75.47,100.05),(75.47,97.90),(75.09,97.51)]),('F',[(75.09,97.51),(75.52,97.95),(77.0,97.95)])],
 'C1N':[('F',[(77.0,96.05),(76.30,95.35),(75.36,95.35)])],
 'CSN1':[('F',[(39.02,46.75),(38.5,45.0)]),('2',[(38.5,45.0),(36.15,45.65),(36.15,91.85),(37.15,92.85),(65.95,92.85),(72.80,99.70)]),('F',[(72.80,99.70),(71.95,98.90),(71.25,99.60),(71.25,101.10)])],
 'CSP1':[('F',[(30.98,46.75),(31.50,45.0)]),('2',[(31.50,45.0),(35.50,45.0),(35.50,92.50),(36.50,93.50),(66.0,93.50),(66.80,94.30),(66.80,96.60)]),('F',[(66.80,96.60),(67.70,96.59)])],
 'A1':[('1',[(65.26,91.92),(65.55,102.52)]),('2',[(65.55,102.52),(66.69,102.52),(66.82,102.39)]),('F',[(66.82,102.39),(66.96,102.25),(68.10,102.25)])],
 'OUT1':[('1',[(65.26,91.92),(65.55,102.52)]),('2',[(65.55,102.52),(66.69,102.52),(66.82,102.39),(67.49,103.06),(73.76,103.06),(74.55,102.27)]),('F',[(74.55,102.27),(73.57,103.25),(71.90,103.25)])],
 'C1P':[('B',[(88.91,90.27),(86.76,92.41),(86.76,92.58)]),('2',[(86.76,92.58),(67.35,92.58),(66.71,91.94)]),('1',[(66.71,91.94),(66.19,92.47),(66.19,101.41),(66.27,101.50)]),('F',[(66.27,101.50),(67.51,100.25),(68.21,100.25),(68.75,100.80),(68.75,101.10)])],
 'D2G':[('1',[(111.27,83.66),(110.29,84.64),(110.29,116.07),(110.58,116.36)])],
 'CSN2':[('F',[(129.03,46.75),(129.03,45.0)]),('2',[(129.03,45.0),(125.15,45.65),(125.15,90.75),(127.25,92.85),(170.27,92.85),(177.42,100.0)]),('F',[(177.42,100.0),(174.0,99.45),(173.4,99.45),(172.2,98.25),(171.2,98.25)])],
 'CSP2':[('F',[(120.97,46.75),(120.97,45.0)]),('2',[(120.97,45.0),(124.5,45.0),(124.5,91.4),(126.6,93.5),(170.0,93.5),(178.0,101.5),(180.3,101.5),(180.24,100.36)]),('F',[(180.24,100.36),(179.0,99.91)])],
 'SRC2':[('F',[(179.14,82.24),(180.12,82.24),(182.27,84.38)]),('1',[(182.27,84.38),(182.27,101.2),(182.28,101.21)]),('B',[(182.28,101.21),(181.0,101.95),(171.8,101.95),(170.1,100.25)]),('F',[(170.1,100.25),(171.2,100.25)])]}
def punkte(weg,ds=0.1):
    for lage,p in weg:
        for a,b in zip(p,p[1:]):
            L=np.hypot(b[0]-a[0],b[1]-a[1]); n=max(1,int(round(L/ds))); t=(np.arange(n)+.5)/n; yield LAGE[lage],a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,(b[0]-a[0])/n,(b[1]-a[1])/n
def feld(I):
    out=[]
    for off,mask,n in ((0,M.mx,M.nbx),(M.nbx,M.my,M.nby)):
        fl=np.zeros(M.grid.shape,np.float32); fl[mask]=I[off:off+n]; H=[sf.rfft2(fl[l],s=(2*M.ny,2*M.nx)) for l in range(4)]; g=np.empty_like(fl)
        for a in range(4): g[a]=sf.irfft2(sum(H[b]*M.K[(min(a,b),max(a,b))] for b in range(4)),s=(2*M.ny,2*M.nx))[:M.ny,:M.nx]
        out.append(g)
    return out
def ip(g,fy,fx):
    y0=np.clip(np.floor(fy).astype(int),0,g.shape[0]-2); x0=np.clip(np.floor(fx).astype(int),0,g.shape[1]-2); dy=fy-y0; dx=fx-x0
    return g[y0,x0]*(1-dy)*(1-dx)+g[y0,x0+1]*(1-dy)*dx+g[y0+1,x0]*dy*(1-dx)+g[y0+1,x0+1]*dy*dx
def linie(gx,gy,weg):
    s=0.0
    for l,x,y,dx,dy in punkte(weg):
        if dx: s+=(ip(gx[l],y/h-.5,x/h-1.)*dx/h).sum()
        if dy: s+=(ip(gy[l],y/h-1.,x/h-.5)*dy/h).sum()
    return s
z=np.load(R+'LA1_L_%s.npz'%tag); na=[tuple(str(q) for q in x) for x in z['namen']]; E={k:np.zeros(len(na),complex) for k in WEG}; t0=time.time()
import os
for j,n in enumerate(na):
    p=R+'U02_peec_zw/%g_%g_%s_%s_%s.npz'%(h,f,*n)
    if not os.path.exists(p): p=R+'LA1_zw/%g_%s.npz'%(f,n[2])
    I=np.load(p)['I']; gr=feld(I.real.astype(np.float32)); gi=feld(I.imag.astype(np.float32))
    for k in WEG: E[k][j]=linie(gr[0],gr[1],WEG[k])+1j*linie(gi[0],gi[1],WEG[k])
np.savez(R+'LA1_leit_%s.npz'%tag,namen=np.array(na),laenge=np.array([sum(np.hypot(dx,dy)*len(x) for l,x,y,dx,dy in punkte(WEG[k])) for k in WEG]),wege=np.array(list(WEG)),**{k:E[k] for k in WEG})
print('fertig %.0f s'%(time.time()-t0)); print({k:round(sum(np.hypot(dx,dy)*len(x) for l,x,y,dx,dy in punkte(WEG[k])),1) for k in WEG})
