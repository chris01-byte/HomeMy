#!/usr/bin/env python3
"""ZV1: eigener Feldloeser fuer Leiterplattenkupfer (magnetoquasistatisch, PEEC auf gleichmaessigem Raster, FFT-beschleunigt).
Vier Kupferlagen nach dem Lagenaufbau der Platinendatei (0,07/0,035/0,035/0,07 mm; Abstaende 0,15/1,09/0,15 mm).
Jede Zelle gehoert zu dem Netz mit der groessten Kupferflaeche. Unbeteiligte Netze (z. B. LOGIC_GND in In1) sind als
passive Leiter mit Wirbelstroemen enthalten. Durchkontaktierungen: Widerstand und Eigeninduktivitaet, ohne Gegeninduktivitaet."""
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl, scipy.fft as fft, json
A='A'
MU=4e-7*np.pi; RHO20=1.724e-8
T=np.array([0.07,0.035,0.035,0.07])*1e-3
ZC=np.array([0.035,0.07+0.15+0.0175,0.07+0.15+0.035+1.09+0.0175,0.07+0.15+0.035+1.09+0.035+0.15+0.035])*1e-3
_d=np.load(A+'/rechnungen/ZV1_kupfer.npz'); KARTE=_d['karte']; NAMEN=[str(x) for x in _d['namen']]; VIAS=_d['vias']
PADS=json.load(open(A+'/rechnungen/ZV1_pads.json'))
BAHNEN=json.load(open(A+'/modell/platine_bahnen.json')); LN=['F.Cu','In1.Cu','In2.Cu','B.Cu']
_gl=np.polynomial.legendre.leggauss(12)
def kern(nx,ny,h,dz):
    """Gegeninduktivitaet zweier gleich gerichteter Zellstuecke (Laenge h, Breite h) im Abstand (m*h laengs, n*h quer, dz)."""
    m=np.arange(nx)[:,None]*h; n=np.arange(ny)[None,:]*h
    out=np.zeros((nx,ny))
    def G(u,r2):
        r=np.sqrt(r2); return u*np.arcsinh(u/r)-np.sqrt(u*u+r2)
    # Quadratur ueber den Querversatz v in [-h,h], Gewicht (h-|v|); nahe v=-n*h feiner
    schnitte=np.concatenate([-h*np.array([1,.5,.25,.1,.04,.015,.005,.0015]),[0],h*np.array([.0015,.005,.015,.04,.1,.25,.5,1])])
    for a,b in zip(schnitte[:-1],schnitte[1:]):
        for xi,wi in zip(*_gl):
            v=.5*(a+b)+.5*(b-a)*xi; w=.5*(b-a)*wi*(h-abs(v))
            r2=(n+v)**2+dz*dz
            out+=w*(G(m+h,r2)-2*G(m,r2)+G(m-h,r2))
    return MU/(4*np.pi)*out/h**2
class Brett:
    def __init__(s,x0,y0,x1,y1,h,temp=25.,nur=None,verbinde=(),duenn=()):
        """Bereich in mm, Zellweite h in mm. verbinde: Liste (netz1,x,y,netz2,x,y,lage) fuer Netzverbinder."""
        s.h=h*1e-3; s.x0,s.y0,s.hm=x0,y0,h; f=int(round(h/0.1)); s.nx=int(round((x1-x0)/h)); s.ny=int(round((y1-y0)/h))
        rho=RHO20*(1+0.00393*(temp-20)); s.rho=rho
        K=KARTE[:,int(round(y0*10)):int(round(y1*10)),int(round(x0*10)):int(round(x1*10))]
        s.netz=np.zeros((4,s.ny,s.nx),np.int32); s.ant=np.zeros((4,s.ny,s.nx))
        B=K.reshape(4,s.ny,f,s.nx,f).transpose(0,1,3,2,4).reshape(4,s.ny,s.nx,f*f)
        bs=np.sort(B,axis=3)
        best=np.zeros(B.shape[:3],np.int32); cnt=np.zeros(B.shape[:3],np.int32); lauf=np.ones(B.shape[:3],np.int32)
        best[...]=bs[...,0]; cnt[...]=np.where(bs[...,0]>0,1,0)
        for k in range(1,f*f):
            gl=bs[...,k]==bs[...,k-1]; lauf=np.where(gl,lauf+1,1)
            bes=(lauf>cnt)&(bs[...,k]>0); best=np.where(bes,bs[...,k],best); cnt=np.where(bes,lauf,cnt)
        s.netz=np.where(cnt>=0.35*f*f,best,0); s.ant=cnt/(f*f)
        if nur is not None:
            erl=[NAMEN.index(q) for q in nur]; s.netz[~np.isin(s.netz,erl)]=0
        # schmale Bahnen der genannten Netze als durchgehende Zellenkette nachziehen (Breite geht in den Widerstand ein)
        for t in BAHNEN:
            if t['netz'] in duenn and t['breite']<1.3*h: s.male(NAMEN.index(t['netz']),LN.index(t['lage']),t['x1'],t['y1'],t['x2'],t['y2'],t['breite'])
        s.bauen(verbinde)
    def male(s,n,l,x1,y1,x2,y2,w):
        N=max(2,int(np.hypot(x2-x1,y2-y1)/(s.hm*.2))+1); alt=None
        for k in np.linspace(0,1,N):
            ix,iy=s.zelle(x1+k*(x2-x1),y1+k*(y2-y1))
            if not(0<=ix<s.nx and 0<=iy<s.ny): alt=None; continue
            zs=[(ix,iy)]
            if alt is not None and alt[0]!=ix and alt[1]!=iy: zs.insert(0,(ix,alt[1]))
            for a,b in zs:
                if s.netz[l,b,a]!=n and (s.netz[l,b,a]==0 or s.ant[l,b,a]<0.6): s.netz[l,b,a]=n; s.ant[l,b,a]=min(1,w/s.hm)
            alt=(ix,iy)
    def zelle(s,x,y): return int((x-s.x0)/s.hm),int((y-s.y0)/s.hm)
    def bauen(s,verbinde):
        nz=s.netz; s.knr=-np.ones(nz.shape,np.int64); s.knr[nz>0]=np.arange((nz>0).sum()); s.nk=int((nz>0).sum())
        # waagrechte und senkrechte Zweige
        xl,xy,xx=np.nonzero((nz[:,:,:-1]>0)&(nz[:,:,:-1]==nz[:,:,1:])); yl,yy,yx=np.nonzero((nz[:,:-1,:]>0)&(nz[:,:-1,:]==nz[:,1:,:]))
        s.xb=(xl,xy,xx); s.yb=(yl,yy,yx); nxb,nyb=len(xl),len(yl)
        fx=.5*(s.ant[xl,xy,xx]+s.ant[xl,xy,xx+1]); fy=.5*(s.ant[yl,yy,yx]+s.ant[yl,yy+1,yx])
        Rx=s.rho/T[xl]/np.clip(fx,.15,1); Ry=s.rho/T[yl]/np.clip(fy,.15,1)
        vb=[];Rv=[];Lv=[]
        def via(x,y,d,n):
            ix,iy=s.zelle(x,y)
            if not(0<=ix<s.nx and 0<=iy<s.ny): return
            da=[l for l in range(4) if nz[l,iy,ix]==n]
            for a,b in zip(da[:-1],da[1:]):
                l=ZC[b]-ZC[a]; q=np.pi*(d*1e-3)*25e-6; r=d*.5e-3
                vb.append((s.knr[a,iy,ix],s.knr[b,iy,ix])); Rv.append(s.rho*l/q); Lv.append(MU/(2*np.pi)*l*(np.log(2*l/r+1)-.75+.25*0) if l>2*r else MU/(2*np.pi)*l*.5)
        for n,x,y,d,w in VIAS: via(x,y,d,int(n))
        for ref,pn,n,x,y,d,lay in PADS:
            if d>0:  # bedrahtete Anschluesse: mehrere Zellen am Rand der Bohrung
                for k in range(8): via(x+d*.6*np.cos(k*np.pi/4),y+d*.6*np.sin(k*np.pi/4),d/8,n)
        for (n1,x1,y1,n2,x2,y2,l) in verbinde:
            a=s.zelle(x1,y1); b=s.zelle(x2,y2); ka=s.knr[l,a[1],a[0]]; kb=s.knr[l,b[1],b[0]]
            assert nz[l,a[1],a[0]]==NAMEN.index(n1) and nz[l,b[1],b[0]]==NAMEN.index(n2),(n1,n2,NAMEN[nz[l,a[1],a[0]]],NAMEN[nz[l,b[1],b[0]]])
            vb.append((ka,kb)); Rv.append(s.rho/T[l]); Lv.append(1e-9)
        s.vb=np.array(vb,np.int64).reshape(-1,2); nvb=len(vb); s.n=(nxb,nyb,nvb)
        s.R=np.concatenate([Rx,Ry,np.array(Rv)]); s.Lv=np.array(Lv)
        a=np.concatenate([s.knr[xl,xy,xx],s.knr[yl,yy,yx],s.vb[:,0]]); b=np.concatenate([s.knr[xl,xy,xx+1],s.knr[yl,yy+1,yx],s.vb[:,1]])
        nb=len(a); s.nb=nb
        s.Inz=sp.csr_matrix((np.concatenate([np.ones(nb),-np.ones(nb)]),(np.concatenate([np.arange(nb)]*2),np.concatenate([a,b]))),shape=(nb,s.nk))
        from scipy.sparse.csgraph import connected_components
        nc,lab=connected_components(sp.csr_matrix((np.ones(nb),(a,b)),shape=(s.nk,s.nk)),directed=False)
        s.lab=lab; anker=np.unique(lab,return_index=True)[1]; frei=np.ones(s.nk,bool); frei[anker]=False; s.frei=np.nonzero(frei)[0]
        s.Af=s.Inz[:,s.frei]
        # Kerne
        px,py=fft.next_fast_len(2*s.nx),fft.next_fast_len(2*s.ny); s.p=(py,px); s.KFx={};s.KFy={}; cache={}
        def spiegel(k,ax,ay): # k[m laengs, n quer]
            return k
        s.Lself=np.zeros(4)
        nm=max(s.nx,s.ny)+1
        for i in range(4):
            for j in range(i,4):
                dz=abs(ZC[i]-ZC[j]) if i!=j else 0.2235*T[i]
                key=round(dz*1e9)
                if key not in cache: cache[key]=kern(nm,nm,s.h,dz)
                k=cache[key]
                if i==j: s.Lself[i]=k[0,0]
                def feld(langs_x):
                    F=np.zeros((py,px)); iy=np.arange(py); iy=np.minimum(iy,py-iy); ix=np.arange(px); ix=np.minimum(ix,px-ix)
                    iy2=np.minimum(iy,nm-1); ix2=np.minimum(ix,nm-1)
                    F=(k[np.ix_(ix2,iy2)].T if langs_x else k[np.ix_(iy2,ix2)])
                    return fft.rfft2(F,workers=2)
                s.KFx[i,j]=s.KFx[j,i]=feld(True); s.KFy[i,j]=s.KFy[j,i]=feld(False)
    def Lmal(s,I):
        nxb,nyb,nvb=s.n; out=np.empty_like(I)
        def teil(vals,idx,KF,ny,nx):
            res=np.zeros(len(vals),I.dtype)
            for re in ((0,1) if np.iscomplexobj(I) else (0,)):
                q=vals.real if re==0 else vals.imag
                F=[]
                for l in range(4):
                    g=np.zeros(s.p); m=idx[0]==l; g[idx[1][m],idx[2][m]]=q[m]; F.append(fft.rfft2(g,workers=2) if m.any() else None)
                for l in range(4):
                    m=idx[0]==l
                    if not m.any(): continue
                    S=0
                    for j in range(4):
                        if F[j] is not None: S=S+KF[l,j]*F[j]
                    g=fft.irfft2(S,s.p,workers=2)[idx[1][m],idx[2][m]]
                    res[m]+= g if re==0 else 1j*g
            return res
        out[:nxb]=teil(I[:nxb],s.xb,s.KFx,s.ny,s.nx-1); out[nxb:nxb+nyb]=teil(I[nxb:nxb+nyb],s.yb,s.KFy,s.ny-1,s.nx); out[nxb+nyb:]=s.Lv*I[nxb+nyb:]
        return out
    def loesen(s,f,J,tol=1e-4,maxit=250,still=False):
        """J: (nk, nq) Einspeisungen (Summe je Netzverbund 0). Rueckgabe Zweigstroeme I, Potentiale V."""
        w=2*np.pi*f; nb=s.nb; nf=len(s.frei)
        Ls=np.concatenate([s.Lself[s.xb[0]],s.Lself[s.yb[0]],s.Lv])
        D=s.R+1j*w*Ls; Di=1/D
        S=(s.Af.T@sp.diags(Di)@s.Af).tocsc(); lu=sl.splu(S)
        Is=[];Vs=[]
        for q in range(J.shape[1]):
            rhs=np.concatenate([np.zeros(nb,complex),J[s.frei,q].astype(complex)])
            def mv(x):
                I=x[:nb]; V=x[nb:]; return np.concatenate([s.R*I+1j*w*s.Lmal(I)-s.Af@V, s.Af.T@I])
            def pc(r):
                a=r[:nb]; c=r[nb:]; V=lu.solve(c-s.Af.T@(Di*a)); return np.concatenate([Di*(a+s.Af@V),V])
            M=sl.LinearOperator((nb+nf,)*2,matvec=pc,dtype=complex); O=sl.LinearOperator((nb+nf,)*2,matvec=mv,dtype=complex)
            z=[0]
            def cb(rk): z[0]+=1
            x,info=sl.gmres(O,rhs,M=M,tol=tol,restart=maxit,maxiter=1,callback=cb,callback_type='pr_norm')
            res=np.linalg.norm(mv(x)-rhs)/np.linalg.norm(rhs)
            if not still: print('   f=%.3g MHz Muster %d: %d Schritte, Rest %.1e'%(f/1e6,q,z[0],res),flush=True)
            V=np.zeros(s.nk,complex); V[s.frei]=x[nb:]; Is.append(x[:nb]); Vs.append(V)
        return np.array(Is).T,np.array(Vs).T
    def padzellen(s,ref,pin,lage=None):
        """Zellen unter einem Anschluss (ref, pin): Liste (Knoten)."""
        zs=set()
        for r,p,n,x,y,d,lay in PADS:
            if r==ref and p==str(pin):
                import pickle
                for l in range(4):
                    if lay[l] and (lage is None or l==lage):
                        dx,dy=PG[(r,p,x,y)]
                        for ax in np.arange(x-dx/2+.05,x+dx/2,.1):
                            for ay in np.arange(y-dy/2+.05,y+dy/2,.1):
                                ix,iy=s.zelle(ax,ay)
                                if 0<=ix<s.nx and 0<=iy<s.ny and s.netz[l,iy,ix]==n: zs.add(int(s.knr[l,iy,ix]))
        return sorted(zs)
    def quelle(s,liste):
        """liste: [(knotenliste, strom)]"""
        J=np.zeros(s.nk)
        for kn,i in liste:
            kn=np.unique(np.asarray(kn,int)); assert len(kn)>0; J[kn]+=i/len(kn)
        su=np.bincount(s.lab,weights=J); assert np.abs(su).max()<1e-9,('Einspeisung in getrennten Kupferstuecken',np.nonzero(np.abs(su)>1e-9)[0],su[np.abs(su)>1e-9])
        return J
PG={}
for ref,f in json.load(open(A+'/modell/platine_bauteile.json')).items():
    for p in f['pads']: PG[(ref,p['nr'],p['x'],p['y'])]=(p['dx'],p['dy'])
def _nachschlagen():
    # Koordinaten aus pcbnew und Modell auf 1e-4 mm abgleichen
    neu={}
    for (r,p,x,y),v in PG.items(): neu[(r,p,round(x,3),round(y,3))]=v
    for r,p,n,x,y,d,lay in PADS:
        k=(r,p,round(x,3),round(y,3))
        if k in neu: PG[(r,p,x,y)]=neu[k]
_nachschlagen()
if __name__=='__main__':
    # Selbsttest: gerades Band 100 x 5 mm ueber Rueckleiterflaeche, Vergleich mit Formel
    pass
