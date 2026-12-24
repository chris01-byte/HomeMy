#!/usr/bin/python3.12
"""LA1: Ereignistabelle mit dem Gesamtmodell (LA1_netz.py). Ergebnisse werden zeilenweise in LA1_tab.jsonl gesichert; vorhandene Zeilen werden nicht neu gerechnet."""
import sys; sys.dont_write_bytecode=True
import json,time,os
from multiprocessing import Pool
from LA1_kenn import *
F='A/rechnungen/LA1_tab.jsonl'
SCHNELL='RGI=0.6 DVT=0 KC=0.8 KGD=0.7'; LANGSAM='RGI=2.0 DVT=0 KC=1.15 KGD=1.3'
EC={'typ':dict(VBR1=51.5,VBR2=51.5,VBR60=50.3),
 # steife Quelle, große Wandlerkapazität, schnelle Halbleiter, langer Verzug der Kurzschlussstufe, hohe Klemmspannung
 'hart':dict(RQ=23.9e-3,LQ=.56e-6,CPC=1000e-6,RPC=20e-3,LPC=.02e-6,LK9=.15e-6,RK9=14e-3,C5V=816e-6,R5V=50e-3,L5V=.3e-6,LK10=.15e-6,RK10=14e-3,RPD=.7,VBST=13.0,TSC2=5.0,FET7=SCHNELL+' RDX=0.6m',FET1=SCHNELL,FET4=SCHNELL,RHG=20.,IHG=.45,TSC1=2.6,VBR1=53.,VBR2=53.,VBR60=52.8,KCS=.75,KC1=.8,VREV=16e-3,TREV=.9,TSCP=.05,TFALL=.13,TOVP=8.5),
 'weich':dict(RQ=81.6e-3,LQ=2.22e-6,CPC=100e-6,RPC=200e-3,LPC=5e-6,LK9=.75e-6,RK9=56e-3,C5V=544e-6,R5V=250e-3,L5V=10e-6,LK10=.75e-6,RK10=56e-3,RPD=1.4,VBST=10.8,TSC2=3.7,FET7=LANGSAM+' RDX=0.6m',FET1=LANGSAM,FET4=LANGSAM,RHG=42.,IHG=.20,TSC1=5.5,VBR1=53.,VBR2=53.,KCS=.95,KC1=.8,VREV=10.5e-3,TREV=.63,TSCP=.2,TFALL=.25,TOVP=14.)}
FO={'typ':dict(LF=30e-9,RF=2e-3),'hart':dict(LF=5e-9,RF=.5e-3),'weich':dict(LF=100e-9,RF=10e-3)}      # Klemme
FS={'typ':dict(LF=15e-9,RF=3e-3),'hart':dict(LF=2e-9,RF=1e-3),'weich':dict(LF=100e-9,RF=15e-3)}       # Systembus
def kabel(l,lm=.75e-6): return dict(LKF=l*lm,RKF=l*9.9e-3,LF=30e-9,RF=5e-3)
FRG=dict(fehler='arm',tF=0,LF=1e-9,RF=5e-3,VBST=5.05,VBUS0=0.6,toff2=1e-6,C3=1e-9)
EV={'Freigabe Kurzschluss 1 m':(lambda e:dict(FRG,LK3=.75e-6,RK3=10e-3),'2n 24u 0 20n'),'Freigabe Kurzschluss 0,3 m':(lambda e:dict(FRG,LK3=.23e-6,RK3=4e-3),'2n 24u 0 20n'),
 'U1 trennt 110 A':(lambda e:dict(I3=45.,I5=45.,I8=20.,toff1=1e-6),'2n 40u 0 25n'),
 # Name: (Parameter je Ecke, Rechendauer, t0)
 'J3 Klemme':(lambda e:dict(fehler='J3',**FO[e]),'2n 40u 0 25n'),
 'J3 0,3 m':(lambda e:dict(fehler='KAB',**kabel(.3)),'2n 45u 0 25n'),
 'J3 1 m':(lambda e:dict(fehler='KAB',**kabel(1.)),'2n 55u 0 30n'),
 'J3 3 m':(lambda e:dict(fehler='KAB',**kabel(3.)),'2n 90u 0 50n'),
 'J8 Klemme':(lambda e:dict(fehler='J8',**FO[e]),'2n 40u 0 25n'),
 'J9 Klemme':(lambda e:dict(fehler='J9',**FO[e],**({'TSCP':1.0,'TFALL':.13} if e!='typ' else {})),'1n 14u 0 10n'),
 'J10 Klemme':(lambda e:dict(fehler='J10',**FO[e],**({'TSCP':1.0,'TFALL':.13} if e!='typ' else {})),'1n 14u 0 10n'),
 'SYS Motion an':(lambda e:dict(fehler='SYS',**FS[e]),'2n 32u 0 25n'),
 'SYS Motion aus':(lambda e:dict(fehler='SYS',motion=False,**FS[e]),'2n 32u 0 25n'),
 'Stopp 60 A':(lambda e:dict(I3=25.,I5=25.,I8=10.,toff2=1e-6),'2n 45u 0 30n'),
 'Stopp 110 A':(lambda e:dict(I3=45.,I5=45.,I8=20.,toff2=1e-6),'2n 45u 0 30n'),
 'Zuleitung':(lambda e:dict(fehler='AKKU',LF={'typ':100e-9,'hart':30e-9,'weich':300e-9}[e],RF=2e-3),'2n 30u 0 20n'),
}
SATZ={'heute':{}}
def eins(a):
    ev,ec,sn,sp,extra=a; pf,tr=EV[ev]; p=dict(EC[ec]); p.update(pf(ec)); p.update(sp(ec) if callable(sp) else sp); p.update(extra); t0=time.time()
    try: r=kenn(lauf('tab_%d'%os.getpid(),p,tr,timeout=200)); r={k:(round(v,4) if isinstance(v,float) else v) for k,v in r.items()}
    except Exception as e: r=dict(FEHLER=str(e)[-160:])
    return dict(ev=ev,ec=ec,satz=sn,zeit=round(time.time()-t0,1),r=r)
def alle():
    if not os.path.exists(F): return {}
    D={}
    for l in open(F):
        x=json.loads(l); D[(x['ev'],x['ec'],x['satz'])]=x['r']
    return D
def rechne_tab(evs,ecs,saetze,nproc=2,maxz=560,extra={}):
    """saetze: dict Name -> Parameter"""
    D=alle(); J=[(ev,ec,sn,sp,extra) for ev in evs for ec in ecs for sn,sp in saetze.items() if (ev,ec,sn) not in D or 'FEHLER' in D[(ev,ec,sn)]]; t0=time.time(); n=0
    if not J: print('nichts offen'); return alle()
    J=[(ev,ec,sn,sp(ec) if callable(sp) else sp,ex) for ev,ec,sn,sp,ex in J]
    with Pool(nproc) as po:
        for x in po.imap_unordered(eins,J):
            n+=1; open(F,'a').write(json.dumps(x)+'\n'); r=x['r']
            print('%-15s %-6s %-22s %5.0f s | %s'%(x['ev'],x['ec'],x['satz'],x['zeit'],r.get('FEHLER') or 'VS %.1f..%.1f CS1 %.1f..%.1f SRC %.1f SR33 %+.0f/%+.0f SR100 %+.0f/%+.0f VDS7 %.0f I2 %.0f IN3 %.1f..%.1f IN4 %.1f..%.1f SYS %.1f..%.1f i3 %.0f ld1 %.1f/%.0fA CD1 %.1f..%.1f CD2 %.1f..%.1f'%(r['VS1min'],r['VS1max'],r['CS1min'],r['CS1max'],r['SRCmin'],r['SR33auf'],r['SR33ab'],r['SR100auf'],r['SR100ab'],r['VDS7'],r['I7'],r['IN3min'],r['IN3max'],r['IN4min'],r['IN4max'],r['SYSmin'],r['SYSmax'],r['i3min'],r['t_ld1'],r['IQ_ld1'],r['CD1min'],r['CD1max'],r['CD2min'],r['CD2max'])),flush=True)
            if time.time()-t0>maxz: print('Zeitgrenze: %d von %d'%(n,len(J))); po.terminate(); break
    return alle()
