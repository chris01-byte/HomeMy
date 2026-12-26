#!/usr/bin/env python3
"""B03aX: unabhaengige Naeherung zum Waermewiderstand des freiliegenden Pads von U3/U4 (Gegenrechnung zu B03A-03).
Rotationssymmetrisches Vierlagenmodell (Ringe), nicht das Rastermodell des Erstpruefers.
Lagenaufbau aus der Platinendatei: 70/35/35/70 um Kupfer, Dielektrikum 0,15/1,09/0,15 mm, FR-4 0,3 W/mK, Kupfer 390 W/mK.
F.Cu: nur EP 2,7 x 2,7 mm (r = 1,523 mm flaechengleich), danach kein zusammenhaengendes Kupfer; In1 LOGIC_GND-Flaeche; In2: U4 grosse BATT_N-Flaeche (2006 mm2 -> r 25 mm),
U3 Insel 63,8 mm2 (r 4,5 mm), danach 0,2 mm Luecke; B.Cu: LOGIC_GND/andere Flaechen, Deckung 0,7. Via: Huelse 25 um, U3 0,4 mm, U4 0,3 mm, endet auf In2 (B.Cu: nur duenne Bahn).
Quellen: TI SLVSE94G S. 4 (PowerPAD nicht als einzige elektrische Verbindung nach GND), S. 6 (RthJA 31,4, RthJC(bot) 2,8 K/W), S. 7 (RON 53 mOhm max), S. 39 (Masseflaeche unmittelbar unter dem Baustein)."""
import numpy as np
def rth(h,nvia,dvia,r_in2,extra=0,R=60e-3,vias_b=False,dz=(0.15e-3,1.09e-3,0.15e-3),fcu=0.0,frei=0.7e-3,in1=0.85):
    kcu,kfr=390.,0.3; t=[70e-6,35e-6,35e-6,70e-6]
    r=np.concatenate([np.linspace(0,1.523e-3,16),np.geomspace(1.6e-3,R,120)]); rm=(r[1:]+r[:-1])/2; n=len(rm); ar=np.pi*(r[1:]**2-r[:-1]**2)
    def cu(l,x):
        if l==0: return 1.0 if x<1.523e-3 else fcu     # EP ist eine Insel ohne Kupferanschluss
        if l==1: return 0.0 if x<frei else in1     # Freistich um das Via
        if l==2: return 1.0 if x<r_in2 else 0.85
        return 0.7
    N=4*n; M=np.zeros((N,N)); q=np.zeros(N); I=lambda l,i:l*n+i
    for l in range(4):
        for i in range(n-1):
            k=lambda x:kcu*t[l]*cu(l,x)+kfr*0.4e-3
            ks=2/(1/k(rm[i])+1/k(rm[i+1]))
            if l==2 and rm[i]<r_in2<=rm[i+1]: ks=min(ks,kfr*0.4e-3*(rm[i+1]-rm[i])/0.2e-3)     # Luecke der Insel sperrt die Querleitung
            g=ks*2*np.pi*r[i+1]/(rm[i+1]-rm[i]); a,b=I(l,i),I(l,i+1); M[a,a]+=g;M[b,b]+=g;M[a,b]-=g;M[b,a]-=g
    for k in range(3):
        for i in range(n):
            g=kfr*ar[i]/dz[k]; a,b=I(k,i),I(k+1,i); M[a,a]+=g;M[b,b]+=g;M[a,b]-=g;M[b,a]-=g
    def via(num,d,wo):
        for (k1,k2,L) in ((0,2,1.24e-3+35e-6),)+(((2,3,0.15e-3),) if vias_b else ()):
            g=num*kcu*np.pi*(d+25e-6)*25e-6/L; a,b=I(k1,wo),I(k2,wo); M[a,a]+=g;M[b,b]+=g;M[a,b]-=g;M[b,a]-=g
    via(nvia,dvia,1)
    if extra: via(extra,0.3e-3,10)
    for i in range(n):
        M[I(0,i),I(0,i)]+=h*ar[i]; M[I(3,i),I(3,i)]+=h*ar[i]
    ep=rm<1.523e-3; q[:n][ep]=ar[ep]/ar[ep].sum(); T=np.linalg.solve(M,q); return (T[:n][ep]*ar[ep]).sum()/ar[ep].sum()
if __name__=='__main__':
    print('Einfluss der Annahmen (U3, h=5 W/m2K, 1 Via):')
    for name,kw in (('EP als Insel, Freistich 0,7 mm, Dielektrikum 0,15 mm (Platinendatei)',{}),('dito, Dielektrikum 0,2025/1,125 mm (Annahme a3_erwaermung.py)',dict(dz=(0.2025e-3,1.125e-3,0.2025e-3))),
                    ('dito, In1 nur 60 % wirksam (Schlitze durch Bahnen)',dict(dz=(0.2025e-3,1.125e-3,0.2025e-3),in1=0.6)),('falsche Annahme 15 % verbundenes Kupfer um das EP',dict(fcu=0.15,frei=0.0,in1=0.9))):
        print(f"   {name}: {rth(5,1,0.4e-3,4.5e-3,**kw):.0f} K/W")
    for ref,d,ri,fr in (('U3',0.4e-3,4.5e-3,0.7e-3),('U4',0.3e-3,25e-3,0.6e-3)):
        for h in (10,5):
            for nm,dz in (('0,15 mm',(0.15e-3,1.09e-3,0.15e-3)),('0,2025 mm',(0.2025e-3,1.125e-3,0.2025e-3))):
                a=rth(h,1,d,ri,dz=dz,frei=fr); b=rth(h,1,d,ri,extra=8,dz=dz,frei=fr)
                print(f"{ref} h={h} Dielektrikum {nm}: 1 Via {a:.0f} K/W; +8 Vias 0,3 mm {b:.0f} K/W")
    for ref,I,ta in (('U3',2.98*1.07,52),('U4',18/9.09*1.08,52)):
        p=I*I*0.053+42*1.7e-3
        for nm,dz in (('0,15 mm',(0.15e-3,1.09e-3,0.15e-3)),('0,2025 mm',(0.2025e-3,1.125e-3,0.2025e-3))):
            x=rth(5,1,0.4e-3 if ref=='U3' else 0.3e-3,4.5e-3 if ref=='U3' else 25e-3,dz=dz,frei=0.7e-3 if ref=='U3' else 0.6e-3)
            print(f"{ref} ({nm}): I {I:.2f} A, P {p:.2f} W, Tj = {ta} + {p:.2f}*({x:.0f}+2,8) = {ta+p*(x+2.8):.0f} C (oertliche Platinentemperatur {ta} C angenommen)")
