#!/usr/bin/env python3
"""NEU1 zu B14X-01: Schmelzen die vier Vias 0,8/0,4 an D1.2 wirklich adiabatisch?
Gekoppeltes elektrisch-thermisches 3D-Modell (finite Volumen, implizit):
 F.Cu-Insel (x 31,2-38,35 / y 68,3-74,35, 70 um) mit D1.2 (5,04 x 4,93 mm, Anschlussplatte 0,2 mm Cu als Waermespeicher, wahlweise ohne),
 vier Huelsen (31,9 | 69,0 70,35 71,7 73,05), In2-Flaeche 35 um, FR4 0,15/1,09/0,15 mm.  Quelle: Platinendatei (stackup, Zonen, Vias, Pads).
 Strom tritt gleichmaessig ueber die Padflaeche ein und in In2 am Rand (y = 81, Richtung J2) aus.
Kupfer: rho20 1,7241e-8, alpha 0,00393, c 3,45e6 J/m3K (1+2e-4 dT), k 398-0,068 dT.  FR4: k 0,35 (senkrecht) W/mK, c 2,0e6 J/m3K.
Schmelzbeginn: heissester Huelsenknoten 1083 C."""
import sys, math, time
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
VX=31.9; VY=[69.0,70.35,71.7,73.05]
def achse(a,b,f0,f1,h,g=1.25,hm=.8):
    m=list(np.arange(f0,f1+h/2,h)); s=h; l=[f0]
    while l[-1]>a: s=min(s*g,hm); l.append(l[-1]-s)
    l[-1]=a; s=h; r=[m[-1]]
    while r[-1]<b: s=min(s*g,hm); r.append(r[-1]+s)
    r[-1]=b
    return np.array(l[::-1][:-1]+m+r[1:])
def lauf(I, wand=25e-6, d_innen=.4e-3, platte=.2e-3, T0=40., tmax=.3, h=.075, rhof=1.0, verlust=0., Tst=1083., nur=None, laut=False):
    xk=achse(24,42,31.3,32.5,h); yk=achse(61,81,68.4,73.65,h)
    xm=(xk[1:]+xk[:-1])/2; ym=(yk[1:]+yk[:-1])/2; dx=np.diff(xk)*1e-3; dy=np.diff(yk)*1e-3
    nx,ny=len(xm),len(ym); X,Y=np.meshgrid(xm,ym,indexing='ij'); DX,DY=np.meshgrid(dx,dy,indexing='ij'); A=DX*DY
    # Schichten: 0 Platte, 1 F.Cu, dann FR4 prepreg 2, Kern 10, In2, prepreg 2
    dz=[platte if platte else 1e-9,70e-6,60e-6,125e-6]+[1.09e-3/9]*9+[35e-6,60e-6,90e-6]; dz=np.array(dz); nz=len(dz); LI=13
    ra=(d_innen/2+wand)*1e3; rad=[np.hypot(X-VX,Y-y) for y in VY]; loch=np.zeros_like(X,bool)
    for r in rad: loch|=(r<ra)
    insel=(X>31.2)&(X<38.35)&(Y>68.3)&(Y<74.35)&~loch
    pad=(X>32.48)&(X<37.52)&(Y>68.48)&(Y<73.41)&insel
    cu=np.zeros((nz,nx,ny),bool); cu[1]=insel; cu[LI]=~loch
    if platte: cu[0]=pad
    aktiv=np.zeros((nz,nx,ny),bool); aktiv[2:]=True; aktiv[1]=True; aktiv[0]=pad if platte else False
    aktiv[:,loch]=False
    idx=-np.ones((nz,nx,ny),int); n3=aktiv.sum(); idx[aktiv]=np.arange(n3)
    # Huelsenknoten: je Via Schichten 1..LI+2 (F.Cu bis B.Cu)
    zl=list(range(1,nz)); nh=len(zl); hid=np.array([[n3+v*nh+i for i in range(nh)] for v in range(4)]); N=n3+4*nh
    Ah=math.pi*(d_innen+wand)*wand; hz=np.array([dz[z] for z in zl])
    vol=np.zeros(N); V3=dz[:,None,None]*A[None]; vol[:n3]=V3[aktiv]
    for v in range(4): vol[hid[v]]=Ah*hz
    vol[hid[:,-1]]+=math.pi*(.4e-3**2-.2e-3**2)*70e-6  # Lötauge B.Cu
    istcu=np.zeros(N,bool); istcu[:n3]=cu[aktiv]; istcu[n3:]=True
    # Verbindungen: (a,b,geometrie ga, gb) Leitwert = 1/(ga/ka+gb/kb)
    a=[];b=[];ga=[];gb=[]; hor=[]
    def add(i,j,x,y,o):
        a.append(i);b.append(j);ga.append(x);gb.append(y);hor.append(np.full(len(i),o))
    m=aktiv[:,1:]&aktiv[:,:-1]; Dz=np.broadcast_to(dz[:,None,None],aktiv.shape)
    F=(Dz*DY[None]); add(idx[:,:-1][m],idx[:,1:][m],(np.broadcast_to(DX/2,aktiv.shape)/F)[:,:-1][m],(np.broadcast_to(DX/2,aktiv.shape)/F)[:,1:][m],True)
    m=aktiv[:,:,1:]&aktiv[:,:,:-1]; F=(Dz*DX[None]); add(idx[:,:,:-1][m],idx[:,:,1:][m],(np.broadcast_to(DY/2,aktiv.shape)/F)[:,:,:-1][m],(np.broadcast_to(DY/2,aktiv.shape)/F)[:,:,1:][m],True)
    m=aktiv[1:]&aktiv[:-1]; H=Dz/2/A[None]; add(idx[:-1][m],idx[1:][m],H[:-1][m],H[1:][m],False)
    for v in range(4):
        nb=np.zeros_like(loch); l=rad[v]<ra
        nb[1:]|=l[:-1]; nb[:-1]|=l[1:]; nb[:,1:]|=l[:,:-1]; nb[:,:-1]|=l[:,1:]; nb&=~loch
        ix,iy=np.where(nb); w=np.ones(len(ix))/len(ix)
        for i,z in enumerate(zl):
            ok=aktiv[z,ix,iy]; k=idx[z,ix,iy][ok]; r=rad[v][ix,iy][ok]*1e-3
            # radialer Widerstand vom Huelsenmantel bis zur Zellmitte, auf Nachbarzellen verteilt
            g=np.log(np.maximum(r/(ra*1e-3),1.05))/(2*math.pi*dz[z])*len(k)
            add(np.full(len(k),hid[v,i]),k,np.full(len(k),1e-6),g,True)
            if i: add(np.array([hid[v,i-1]]),np.array([hid[v,i]]),np.array([hz[i-1]/2/Ah]),np.array([hz[i]/2/Ah]),False)
    a=np.concatenate(a);b=np.concatenate(b);ga=np.concatenate(ga);gb=np.concatenate(gb)
    e=istcu[a]&istcu[b]  # elektrische Verbindungen
    ek=np.unique(np.concatenate([a[e],b[e]])); em=-np.ones(N,int); em[ek]=np.arange(len(ek)); ne=len(ek); ea,eb=em[a[e]],em[b[e]]
    q=np.zeros(N); 
    if platte: q[idx[0][pad]]=A[pad]/A[pad].sum()*I
    else: q[idx[1][pad]]=A[pad]/A[pad].sum()*I
    rand=np.zeros_like(loch); rand[:,-1]=True; gr=np.zeros(N,bool); gr[idx[LI][rand&aktiv[LI]]]=True
    T=np.full(N,float(T0)); t=0.; dt=2e-5; heiss=[]; phi=None; out=[]
    def kcu(T): return 398-.068*(np.clip(T,20,1083)-20)
    def rho(T): return rhof*1.7241e-8*(1+.00393*(np.clip(T,20,1083)-20))
    while t<tmax:
        r=rho(T); ge=1/(ga[e]*r[a[e]]+gb[e]*r[b[e]])
        L=sp.coo_matrix((np.concatenate([ge,ge,-ge,-ge]),(np.concatenate([ea,eb,ea,eb]),np.concatenate([ea,eb,eb,ea]))),shape=(ne,ne)).tocsr()
        fest=gr[ek]; fr=~fest; phi_=np.zeros(ne); M=L[fr][:,fr]; Dm=sp.diags(1/M.diagonal())
        x0=None if phi is None else phi[fr]
        if ne<60000: lsg=sl.splu(M.tocsc()).solve(q[ek][fr])
        else: lsg,_=sl.cg(M,q[ek][fr],x0=x0,M=Dm,tol=1e-6)
        phi_[fr]=lsg; phi=phi_; du=phi[ea]-phi[eb]; P=ge*du*du; w=np.zeros(N)
        # Verlust anteilig nach Teilwiderstand
        wa=ga[e]*r[a[e]]*ge; np.add.at(w,a[e],P*wa); np.add.at(w,b[e],P*(1-wa))
        if verlust and platte: w[idx[0][pad]]+=verlust*A[pad]/A[pad].sum()
        k=np.where(istcu,kcu(T)/rhof,.35); c=np.where(istcu,3.45e6*(1+2e-4*(np.clip(T,20,1083)-20)),2.0e6)
        G=1/(ga/k[a]+gb/k[b]); C=vol*c/dt
        K=sp.coo_matrix((np.concatenate([G,G,-G,-G]),(np.concatenate([a,b,a,b]),np.concatenate([a,b,b,a]))),shape=(N,N)).tocsr()+sp.diags(C)
        Tn,inf=sl.cg(K,C*T+w,x0=T,M=sp.diags(1/K.diagonal()),tol=1e-7,maxiter=3000)
        dT=(Tn-T).max(); T=Tn; t+=dt; hm=max(T[hid[v]].max() for v in range(4))
        ih=[P[(a[e]==hid[v,3])&(b[e]==hid[v,4])] for v in range(4)]
        out.append((t,hm,T[idx[1][insel]].max(),T[idx[LI][~loch]].max(),phi[em[idx[0][pad][0] if platte else idx[1][pad][0]]]))
        if laut and len(out)%10==1: print('   t %.3f ms  Huelse %.0f  F.Cu %.0f  In2 %.0f  U %.3f V'%(t*1e3,hm,out[-1][2],out[-1][3],out[-1][4]),flush=True)
        if hm>=Tst: return ('schmilzt',t,out)
        dt=min(dt*(1.35 if dT<25 else (1.0 if dT<45 else .7)),tmax/25)
    return ('haelt',t,out)
if __name__=='__main__':
    q=lambda w,di: (math.pi*(di+w)*w)**2*8.05e16
    print('Adiabatisch (Onderdonk, 40 -> 1083 C): je Huelse %.0f A2s, vier gleichmaessig %.0f A2s'%(q(25e-6,.4e-3),16*q(25e-6,.4e-3)))
    t0=time.time()
    for I in [float(x) for x in sys.argv[1].split(',')]:
        for name,kw in (('Huelse 25 um, Platte 0,2 mm Cu',{}),('Huelse 25 um, ohne Anschlussplatte',{'platte':0})):
            s,t,o=lauf(I,**kw)
            ad=16*q(25e-6,.4e-3)/I**2
            print('I %4.0f A  %-36s %-9s nach %7.1f ms  (adiabatisch %.1f ms)  Huelse max %.0f C, F.Cu %.0f, In2 %.0f, U %.2f V   [%.0f s]'%(I,name,s,t*1e3,ad*1e3,o[-1][1],o[-1][2],o[-1][3],o[-1][4],time.time()-t0),flush=True)
