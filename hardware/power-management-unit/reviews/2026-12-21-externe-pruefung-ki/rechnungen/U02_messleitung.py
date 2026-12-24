#!/usr/bin/python3.12
"""U02: Induzierte Spannung in den Messleitungen CS- (RSH2.3 -> U2.17), CS+ (RSH2.2 -> R30.1) und in der SRC-Leitung (COMMON -> U2.13):
M_j = Integral von A_j längs der Leitung für jedes gespeicherte Strommuster j der Feldlösung (U02_peec_zw). Ergebnis U02_M_leitungen_<f>.npz."""
import sys,os,time,numpy as np, scipy.fft as sf
import U02_peec as U
f=float(sys.argv[1]); h=1.0
class M2(U.Modell):
    pass
# Modell ohne LU-Zerlegung aufbauen
import scipy.sparse.linalg as sla
class KeinLU:
    def solve(s,x): raise RuntimeError
_alt=sla.splu; U.sla.splu=lambda *a,**k: KeinLU()
M=U.Modell(h,f); U.sla.splu=_alt
LAGE={'F.Cu':0,'In1.Cu':1,'In2.Cu':2,'B.Cu':3}
# Leitungswege Anfang -> Ende (Lage, Punkte)
WEG={'CSN':[('F.Cu',[(129.03,46.75),(129.03,45.0)]),('In2.Cu',[(129.03,45.0),(125.15,45.65),(125.15,90.75),(127.25,92.85),(170.27,92.85),(177.42,100.0)]),('F.Cu',[(177.42,100.0),(174.0,99.45),(173.4,99.45),(172.2,98.25),(171.2,98.25)])],
     'CSP':[('F.Cu',[(120.97,46.75),(120.97,45.0)]),('In2.Cu',[(120.97,45.0),(124.5,45.0),(124.5,91.4),(126.6,93.5),(170.0,93.5),(178.0,101.5),(180.3,101.5),(180.24,100.36)]),('F.Cu',[(180.24,100.36),(179.0,99.91)])],
     'SRC':[('F.Cu',[(179.14,82.24),(180.12,82.24),(182.27,84.38)]),('In1.Cu',[(182.27,84.38),(182.27,101.2),(182.28,101.21)]),('B.Cu',[(182.28,101.21),(181.0,101.95),(171.8,101.95),(170.1,100.25)]),('F.Cu',[(170.1,100.25),(171.2,100.25)])]}
def punkte(weg,ds=0.1):
    for lage,p in weg:
        for a,b in zip(p,p[1:]):
            L=np.hypot(b[0]-a[0],b[1]-a[1]); n=max(1,int(round(L/ds))); t=(np.arange(n)+0.5)/n
            yield LAGE[lage],a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,(b[0]-a[0])/n,(b[1]-a[1])/n
def feld(I):
    """E-Feld-Koeffizient (Spannung je 1-mm-Kante und dI/dt) auf allen Lagen, x- und y-Richtung"""
    out=[]
    for off,mask,n in ((0,M.mx,M.nbx),(M.nbx,M.my,M.nby)):
        fl=np.zeros(M.grid.shape,np.float32); fl[mask]=I[off:off+n]
        H=[sf.rfft2(fl[l],s=(2*M.ny,2*M.nx)) for l in range(4)]
        g=np.empty_like(fl)
        for a in range(4):
            acc=0
            for b in range(4): acc=acc+H[b]*M.K[(min(a,b),max(a,b))]
            g[a]=sf.irfft2(acc,s=(2*M.ny,2*M.nx))[:M.ny,:M.nx]
        out.append(g)
    return out
def ip(g,fy,fx):
    y0=np.clip(np.floor(fy).astype(int),0,g.shape[0]-2); x0=np.clip(np.floor(fx).astype(int),0,g.shape[1]-2); dy=fy-y0; dx=fx-x0
    return g[y0,x0]*(1-dy)*(1-dx)+g[y0,x0+1]*(1-dy)*dx+g[y0+1,x0]*dy*(1-dx)+g[y0+1,x0+1]*dy*dx
def linie(gx,gy,weg):
    s=0.0
    for l,x,y,dx,dy in punkte(weg):
        if dx: s+=(ip(gx[l],y/h-0.5,x/h-1.0)*dx/h).sum()
        if dy: s+=(ip(gy[l],y/h-1.0,x/h-0.5)*dy/h).sum()
    return s
z=np.load('U02_L_1mm_%s.npz'%('2MHz' if f>1e6 else '50kHz')); namen=[tuple(x) for x in z['namen']]
R={k:np.zeros(len(namen),complex) for k in WEG}; t0=time.time()
for j,n in enumerate(namen):
    p='U02_peec_zw/%g_%g_%s_%s_%s.npz'%(h,f,*n); I=np.load(p)['I']
    gr=feld(I.real.astype(np.float32)); gi=feld(I.imag.astype(np.float32))
    for k in WEG: R[k][j]=linie(gr[0],gr[1],WEG[k])+1j*linie(gi[0],gi[1],WEG[k])
    if j%10==0: print(j,n,{k:round(R[k][j].real*1e9,3) for k in WEG},'%.0f s'%(time.time()-t0),flush=True)
np.savez('U02_M_leitungen_%s.npz'%('2MHz' if f>1e6 else '50kHz'),namen=np.array(namen),**{k:R[k] for k in WEG})
print('fertig'); 
for k in WEG: print(k,'Laenge %.0f mm'%sum(np.hypot(dx,dy)*len(x) for l,x,y,dx,dy in punkte(WEG[k])))
