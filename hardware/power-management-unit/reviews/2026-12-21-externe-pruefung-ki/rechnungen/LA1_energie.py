#!/usr/bin/python3.12
"""LA1: Abschaltenergie und SOA von Q7/Q8, Ströme und Energie der Schutzdioden, Belastung des Pufferzweigs (Klemmenkurzschluss J3)"""
import sys; sys.dont_write_bytecode=True
from LA1_tab12 import *
from LA1_soa import soa
aus=open('LA1_energie.txt','w')
for nm,f in (('heute',lambda e:{}),('K4',K4),('K4 o. Antriebe',lambda e:dict(K4(e),antriebe=False))):
    for ec in ('typ','hart'):
        pp=dict(EC[ec]); pp.update(EV['J3 Klemme'][0](ec)); pp.update(f(ec)); D=lauf('energie',pp,'2n 40u 0 10n'); t=D['time']; q=D['_q']; v=lambda n:D.get('v(%s)'%n.lower(),np.zeros(len(t))); i=lambda n:D.get('i(%s)'%n.lower(),np.zeros(len(t)))
        z=[]
        for a in ('7','8'):
            vds=v('q%sd'%a)-v('q%ss'%a); ii=np.abs(i('vp_q%sd'%a)); P=vds*ii; k=t>1.3e-6; E=np.trapezoid(P*k,t); pk=(P*k).max(); te=E/pk; ve=np.trapezoid(P*k*vds,t)/E; z.append((E,pk,te,ve,pk/ve,ii.max(),soa('ASE',max(ve,8.),1e-5,125.)))
        lh=np.where(v('lh1')>.5)[0]; lp=np.where(v('lp2')>.5)[0]
        s='%-15s %-5s Q7/Q8 je FET: E %.1f/%.1f mJ, Spitze %.1f/%.1f kW, gleichwertig %.2f us bei %.0f V und %.0f A (SOA 10 us, 125 °C: %.0f A) | U2 %.1f us, U1 %s | D1 %.0f A %.2f J, D2 %.0f A %.2f J | Puffer %.0f A, I2t %.3f A2s, E(R) %.0f mJ | U3 rückwärts %.0f A, I2t %.3f A2s'%(nm,ec,z[0][0]*1e3,z[1][0]*1e3,z[0][1]/1e3,z[1][1]/1e3,z[0][2]*1e6,z[0][3],z[0][4],z[0][6],t[lp[0]]*1e6-1 if len(lp) else -1,('%.1f us'%(t[lh[0]]*1e6-1)) if len(lh) else 'nicht',np.abs(i('vp_d1_1')).max(),np.trapezoid(np.abs(i('vp_d1_1'))*53,t),np.abs(i('vp_d2_1')).max(),np.trapezoid(np.abs(i('vp_d2_1'))*53,t),np.abs(i('lcb')).max(),np.trapezoid(i('lcb')**2,t),np.trapezoid(i('lcb')**2,t)*150,-(-i('vp_c21_1')).min(),np.trapezoid(np.minimum(-i('vp_c21_1'),0)**2,t)); print(s,flush=True); print(s,file=aus)
