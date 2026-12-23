#!/usr/bin/python3.12
"""LA1: Kennwerte eines Laufs gegen die absoluten Grenzwerte (Quellen: notizen/LA1.md, Abschnitt 2)."""
import numpy as np
if not hasattr(np,'trapezoid'): np.trapezoid=np.trapz
from LA1_netz import lauf, STD
# Schlüssel: (Text, Grenze, Richtung +1 oben / -1 unten)
GR={'VS1max':('U1 VS gegen GND (V)',70,1),'VS1min':('U1 VS gegen GND (V)',-1,-1),'CS1max':('U1 CS-, CS+, ISCP gegen GND (V)',70,1),'CS1min':('U1 CS-, CS+, ISCP gegen GND (V)',-1,-1),'C1max':('U1 C gegen GND (V)',70,1),'C1min':('U1 C gegen GND (V)',-1,-1),
 'CAmax':('U1 C gegen A (V)',85,1),'OVSmax':('U1 OUT gegen VS (V)',16.5,1),'OVSmin':('U1 OUT gegen VS (V)',-65,-1),'CAOmax':('U1 CAP gegen A/OUT (V)',85,1),'CAOmin':('U1 CAP gegen A/OUT (V)',-0.3,-1),'CD1max':('U1 CS+ gegen CS- (V)',0.3,1),'CD1min':('U1 CS+ gegen CS- (V)',-0.3,-1),'IS1max':('U1 ISCP gegen CS- (V)',0.3,1),'IS1min':('U1 ISCP gegen CS- (V)',-0.3,-1),
 'U11min':('U11 IN+, IN-, VBUS gegen GND (V)',-0.3,-1),'U11max':('U11 IN+, IN-, VBUS (V)',85,1),
 'SRCmin':('U2 SRC gegen GND (V)',-30,-1),'SR33':('U2 Flanke CS- über 33 ns (V/us)',60,1),'SR100':('U2 Flanke CS- über 100 ns (V/us)',60,1),'CS2min':('U2 CS- gegen GND (V)',-1,-1),'CS2SRC':('U2 CS- gegen SRC (V)',100,1),'CD2max':('U2 CS+ gegen CS- (V)',0.3,1),'CD2min':('U2 CS+ gegen CS- (V)',-0.3,-1),'PDmax':('U2 PD gegen SRC (V)',16,1),
 'IN3max':('U3 IN (V)',67,1),'IN3min':('U3 IN (V)',-0.3,-1),'IN4max':('U4 IN (V)',67,1),'IN4min':('U4 IN (V)',-0.3,-1),'OUT3min':('U3 OUT (V)',-0.3,-1),'OUT4min':('U4 OUT (V)',-0.3,-1),
 'U30OI':('U30 OUT gegen IN (V)',0.3,1),'U30min':('U30 IN (V)',-0.3,-1),
 'VDS1':('Q1..Q3 VDS (V)',100,1),'VDS4':('Q4..Q6 VDS (V)',100,1),'VDS7':('Q7/Q8 VDS (V)',100,1),'VDS9':('Q9/Q10 VDS (V)',100,1)}
def dauer(t,m): dt=np.diff(t); return float((dt*(m[:-1]&m[1:])).sum())
def flanke(t,y,fen,t0):
    tu=np.arange(max(t[0],t0-0.2e-6),t[-1],1e-9); yu=np.interp(tu,t,y); n=int(round(fen/1e-9)); d=(yu[n:]-yu[:-n])/fen*1e-6
    return float(d.max()),float(d.min())
def kenn(D,t0=1e-6):
    t=D['time']; nul=np.zeros(len(t)); v=lambda n:D.get('v(%s)'%n.lower(),nul); i=lambda n:D.get('i(%s)'%n.lower(),nul); m=t>=t0-0.05e-6; q=D['_q']
    g1=v('u1gnd'); vs=(v('vsp') if q['VSRC'] else v('vs'))-g1; csn=v('csn1')-g1; csp=v('cspp1')-g1; isc=v('iscp1')-g1; a=v('apin')-g1; o=v('outpin')-g1; c=v('cpin')-g1; cap=v('cap')-g1
    g2=v('u2gnd'); src=v('src')-g2; c2=v('csn2')-g2; e3=v('u3gnd'); e4=v('u4gnd'); i3=v('in3')-e3; i4=v('in4')-e4; mx=lambda y:float(y[m].max()); mn=lambda y:float(y[m].min())
    r=dict(VS1max=mx(vs),VS1min=mn(vs),CS1max=max(mx(csn),mx(csp),mx(isc)),CS1min=min(mn(csn),mn(csp),mn(isc)),C1max=mx(c),C1min=mn(c),CAmax=mx(c-a),OVSmax=mx(o-vs),OVSmin=mn(o-vs),CAOmax=max(mx(cap-a),mx(cap-o)),CAOmin=min(mn(cap-a),mn(cap-o)),CD1max=mx(csp-csn),CD1min=mn(csp-csn),IS1max=mx(isc-csn),IS1min=mn(isc-csn),
     U11min=min(mn(v('in11p')),mn(v('in11n')),mn(v('in11b'))),U11max=max(mx(v('in11p')),mx(v('in11n')),mx(v('in11b'))),SRCmin=mn(src),CS2min=mn(c2),CS2SRC=mx(c2-src),CD2max=mx(v('cspp2')-v('csn2')),CD2min=mn(v('cspp2')-v('csn2')),PDmax=mx(v('gd')-v('src')),
     IN3max=mx(i3),IN3min=mn(i3),IN4max=mx(i4),IN4min=mn(i4),OUT3min=mn(v('out3')-e3),OUT4min=mn(v('out4')-e4),VDS1=mx(v('q123d')-v('q123s')),VDS4=mx(v('q456dx')-v('q456s')),VDS7=max(mx(v('q7d')-v('q7s')),mx(v('q8d')-v('q8s'))),VDS9=max(mx(v('q9d')-v('q9s')),mx(v('q10d')-v('q10s'))))
    if q['u30']: r.update(U30OI=mx(v('v10')-v('u30in')),U30min=mn(v('u30in')-v('q40s')))
    f33=flanke(t,c2,33e-9,t0); f100=flanke(t,c2,100e-9,t0); r.update(SR33=max(f33[0],-f33[1]),SR100=max(f100[0],-f100[1]),SR33auf=f33[0],SR33ab=f33[1],SR100auf=f100[0],SR100ab=f100[1])
    sy=v('c4910_1')-v('c4910_2'); iq=-i('lq') if 'i(lq)' in D else nul; iq=iq if iq[0]>=0 else -iq
    r.update(SYSmax=mx(sy),SYSmin=mn(sy),IQmax=mx(iq),IQmin=mn(iq),ID1=float(np.abs(i('vp_d1_1')[m]).max()),ID2=float(np.abs(i('vp_d2_1')[m]).max()),ID404=float(np.abs(i('vp_d404_1')[m]).max()),I7=float(np.abs(i('vp_rsh2_1')[m]).max()),
     ED1=float(np.trapezoid(np.abs((v('d1_1')-v('d1_2'))*i('vp_d1_1')),t)),ED2=float(np.trapezoid(np.abs((v('d2_1')-v('d2_2') if 'v(d2_2)' in D else v('d2_1'))*i('vp_d2_1')),t)),
     t_vsneg=dauer(t,vs<-1)*1e6,t_csneg=dauer(t,csn<-1)*1e6,t_por=dauer(t,(vs<2.1)&m)*1e6,t_src30=dauer(t,src<-30)*1e6,t_in3=dauer(t,i3>67)*1e6,t_ovp3=dauer(t,i3>49.44)*1e6,
     i3max=float((-i('vp_c21_1'))[m].max()),i3min=float((-i('vp_c21_1'))[m].min()),i4max=float((-i('vp_c26_1'))[m].max()),i4min=float((-i('vp_c26_1'))[m].min()),i2t3r=float(np.trapezoid(np.minimum(-i('vp_c21_1'),0)**2,t)),of3=float(v('of3')[-1]>.5),of4=float(v('of4')[-1]>.5),ld1=float(v('ld1')[-1]>.5),lh1=float(v('lh1')[-1]>.5),lp2=float(v('lp2')[-1]>.5))
    def t_(n): 
        k=np.where(v(n)>0.5)[0]; return float((t[k[0]]-t0)*1e6) if len(k) else -1.0
    r.update(t_ld1=t_('ld1'),t_lh1=t_('lh1'),t_lp2=t_('lp2'),t_of3=t_('of3'),t_of4=t_('of4'))
    k=np.where(v('ld1')>0.5)[0]; r['IQ_ld1']=float(iq[k[0]]) if len(k) else 0.0
    k=np.where(v('lp2')>0.5)[0]; r['I2off']=float(np.abs(i('vp_rsh2_1'))[k[0]]) if len(k) else 0.0
    P=lambda a,b,ii: float(np.trapezoid((v(a)-v(b))*np.abs(i(ii)),t)); r.update(E7=P('q7d','q7s','vp_q7d'),E8=P('q8d','q8s','vp_q8d'),E1=float(np.trapezoid(((v('q123d')-v('q123s'))*np.abs(i('vp_q123d')))*m,t)))
    if q['BULK']: ib=i('lcb'); rs=q['BULK'][1]+q['BULK'][3]; r.update(Ibulk=float(np.abs(ib[m]).max()),Ebulk=float(np.trapezoid(ib**2,t)*rs),I2tbulk=float(np.trapezoid(ib**2,t)),Vbulk=mx(v('cb2')-v('cb_2')))
    return r
def anteil(k,w):
    """Ausnutzung des Grenzwerts (1 = Grenze); bei Untergrenzen nahe null als Verhältnis w/Grenze"""
    _,g,ri=GR[k]; return w/g if ri>0 or g<0 else 0
def verletzt(k,w): _,g,ri=GR[k]; return w>g if ri>0 else w<g
def reserve10(k,w): _,g,ri=GR[k]; return (w<=0.9*g) if ri>0 else (w>=0.9*g)
def kurz(r,nur=None):
    s=[]
    for k in GR:
        if k in r and (nur is None or k in nur):
            z='!!' if verletzt(k,r[k]) else ('! ' if not reserve10(k,r[k]) else '  ')
            if z!='  ' or nur: s.append('%s%s=%.2f(%g)'%(z.strip(),k,r[k],GR[k][1]))
    return ' '.join(s)
def rechne(name,p,tran='2n 36u 0 25n',t0=1e-6,**k):
    D=lauf(name,p,tran,**k); return kenn(D,t0),D
