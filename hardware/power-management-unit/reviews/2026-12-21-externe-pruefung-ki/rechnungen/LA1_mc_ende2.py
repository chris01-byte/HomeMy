#!/usr/bin/python3.12
"""LA1: Rückspeisung und Wackelkontakt mit den endgültigen Sätzen"""
from LA1_mc_ende import *
from LA1_mc_rueck import mod as rmod
if __name__=='__main__':
    F='LA1_mc_ende.json'; aus=open('LA1_mc_ende.txt','a')
    for satz in ('heute','K4','OE47','O47'):
        for ev,plus,extra in (('Rück 8.6 A',dict(I0=0.,IRUECK=8.6,tend=16e-6),rmod(8.6)),('Rück 15 A',dict(I0=0.,IRUECK=15.,tend=16e-6),rmod(15.)),('Wackel 5 V',dict(I0=0.,USTUFE=5.,tend=40e-6),None),('Wackel 10 V',dict(I0=0.,USTUFE=10.,tend=40e-6),None),('Wackel 20 V',dict(I0=0.,USTUFE=20.,tend=40e-6),None)):
            G=json.load(open(F)); k='%s|%s'%(satz,ev)
            if k in G: continue
            f=fuer(satz); g=(lambda p,f=f,extra=extra: f(extra(p))) if extra else f
            P,E=mc(60,plus,U=(27.5,37.,42.),seed=101,mod=g); s,r=zeile(P,E,'%s %s'%(satz,ev)); print(s,flush=True); print(s,file=aus); aus.flush(); G[k]=r; json.dump(G,open(F,'w'),indent=0)
