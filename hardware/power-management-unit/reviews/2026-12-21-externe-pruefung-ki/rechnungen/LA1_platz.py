#!/usr/bin/python3.12
"""LA1: freie Plätze auf F.Cu für neue Teile suchen: Freiheit gegen Bauteilumrisse (Abstand 0,25 mm), fremde Bahnen auf F.Cu und fremde Vias im Umriss werden gezählt."""
import json,sys,numpy as np
A='A/modell/'
B=json.load(open(A+'platine_bauteile.json')); T=json.load(open(A+'platine_bahnen.json')); V=json.load(open(A+'platine_vias.json')); Z=json.load(open(A+'platine_zonen.json')); G=json.load(open(A+'platine_allgemein.json'))
print('Seiten:',{s:sum(1 for x in B.values() if x['seite']==s) for s in set(x['seite'] for x in B.values())}); print({k:str(v)[:160] for k,v in (G.items() if isinstance(G,dict) else [])})
PX=[];PN=[];PW=[]
for t in T:
    if t['lage']!='F.Cu': continue
    n=max(2,int(np.hypot(t['x2']-t['x1'],t['y2']-t['y1'])/0.25)+1); u=np.linspace(0,1,n)
    PX.append(np.c_[t['x1']+(t['x2']-t['x1'])*u,t['y1']+(t['y2']-t['y1'])*u]); PN+= [t['netz']]*n; PW+=[t['breite']]*n
PX=np.vstack(PX); PN=np.array(PN); PW=np.array(PW); VX=np.array([(v['x'],v['y']) for v in V]); VN=np.array([v['netz'] for v in V]); BU=[(n,b['umriss']) for n,b in B.items() if b['umriss']]; BA=np.array([u for _,u in BU]); BN=[n for n,_ in BU]
def frei(r,ab=.25,ohne=()):
    m=(BA[:,0]<r[2]+ab)&(BA[:,2]>r[0]-ab)&(BA[:,1]<r[3]+ab)&(BA[:,3]>r[1]-ab)
    for k in np.where(m)[0]:
        if BN[k] not in ohne: return BN[k]
    return None
def inhalt(r,netze):
    m=(PX[:,0]>r[0])&(PX[:,0]<r[2])&(PX[:,1]>r[1])&(PX[:,1]<r[3]); fr={}
    for n in set(PN[m]):
        if n not in netze: fr[str(n)]=float(PW[m&(PN==n)].max())
    m=(VX[:,0]>r[0])&(VX[:,0]<r[2])&(VX[:,1]>r[1])&(VX[:,1]<r[3]); fv={}
    for n in VN[m]:
        if n not in netze: fv[str(n)]=fv.get(str(n),0)+1
    z=sorted({(a['netz'],a['prioritaet']) for a in Z if a['lage']=='F.Cu' and not a['sperrflaeche'] and any(q[0]<r[2] and q[2]>r[0] and q[1]<r[3] and q[3]>r[1] for q in a['fuellstuecke_bbox_mm2'])},key=lambda x:-x[1])
    return fr,fv,[a for a,_ in z][:5]
def suche(w,h,geb,ziel,netze,n=6,schritt=.5,ohne=()):
    out=[]
    for (ww,hh) in ((w,h),(h,w)) if w!=h else ((w,h),):
        for x in np.arange(geb[0],geb[2]-ww+1e-6,schritt):
            for y in np.arange(geb[1],geb[3]-hh+1e-6,schritt):
                r=(x,y,x+ww,y+hh)
                if frei(r,ohne=ohne) is None:
                    fr,fv,z=inhalt(r,netze); d=np.hypot(x+ww/2-ziel[0],y+hh/2-ziel[1]); out.append((d+3*len(fr)+1.0*sum(fv.values()),d,r,fr,fv,z))
    out.sort(key=lambda a:a[0]); w=[]
    for o in out:
        if all(abs(o[2][0]-q[2][0])+abs(o[2][1]-q[2][1])>2 for q in w): w.append(o)
        if len(w)>=n: break
    for o in w: print('   Mitte (%.1f|%.1f) %4.1fx%4.1f mm, Abstand %.1f mm, fremde Bahnen %s, fremde Vias %s, Flächen %s'%((o[2][0]+o[2][2])/2,(o[2][1]+o[2][3])/2,o[2][2]-o[2][0],o[2][3]-o[2][1],o[1],o[3],o[4],o[5]))
    if not w: print('   nichts frei')
def pad(ref,netz=None): return [(p['nr'],p['netz'],round(p['x'],2),round(p['y'],2)) for p in B[ref]['pads'] if netz is None or p['netz']==netz]
if __name__=='__main__':
    for r in ('U3','U4'): print(r,'IN:',pad(r,'SYS_BUS_P'),'GND:',pad(r,'BATT_N'))
    print('U1 VS/CS:',[p for p in pad('U1') if p[0] in('22','23','24','20','21','19','2','15','13','14','1')]); print('U2:',pad('U2'))
    for r in ('U3','U4'):
        x=[p for p in pad(r,'SYS_BUS_P')]; zx=np.mean([p[2] for p in x]); zy=np.mean([p[3] for p in x]); print('Klemmdiode PTVS1 (7,2 x 9,2 mm) nahe %s IN (%.1f|%.1f):'%(r,zx,zy)); suche(7.2,9.2,(zx-22,zy-20,zx+22,zy+20),(zx,zy),('SYS_BUS_P','BATT_N'),n=5)
    for nm,w,h in (('Elko 10x10 mm (10,8 x 13,5)',10.8,13.5),('Elko 12,5 mm (13,6 x 16,5)',13.6,16.5),('Elko 16 mm (17,5 x 20)',17.5,20.),('Widerstand 2512 (7,7 x 3,9)',7.7,3.9)):
        print(nm,'nahe Q4..Q6/C409 (100|95):'); suche(w,h,(62,55,142,130),(100,95),('SYS_BUS_P','BATT_N','MAIN_COMMON'),n=6,schritt=1.)
