#!/usr/bin/python3.12
"""LA1: Endgültige Streuungsrechnung der Akkuschleifen-Ereignisse für heute / K (mit Kupfer) / O (ohne Kupfer) / OE (ohne Kupfer, Elko an Drähten)."""
import sys,time,json; sys.dont_write_bytecode=True
from LA1_mc_saetze import *
def fuer(satz):
    def f(p):
        p=dict(p); r=np.random.default_rng(int(p['LQ']*1e12)%2**31)
        if satz in('K','OE'): p['BULK']=(tri(r,130e-6,200e-6,264e-6),tri(r,.12,.15,.22),15e-9 if satz=='K' else 45e-9)
        if satz=='K1': p['BULK']=(tri(r,65e-6,100e-6,132e-6),tri(r,.24,.30,.40),15e-9)      # ein Zweig offen
        if satz in('K','K1'): p.update(D2='breit',C1=(1e-6,'CX7S',0.),tf=1e-6)
        if satz in('O','OE'): p.update(C1=(1e-6,'CX7S',0.),CEF=(1e-6,'CX7S',0.),tf=1e-6)
        if satz=='heute': p.update(tf=.15e-6)
        if satz in('K4','OE47'): p['BULK']=(tri(r,130e-6,200e-6,264e-6),tri(r,.17,.20,.30),15e-9 if satz=='K4' else 45e-9); p.update(CEF=(1e-6,'CX7S',0.),tf=1e-6)
        if satz=='K4': p.update(D2='breit',C1=(1e-6,'CX7S',0.))
        if satz=='OE47': p.update(C1=(.47e-6,'CX7R',0.))
        if satz=='O47': p.update(C1=(.47e-6,'CX7R',0.),CEF=(1e-6,'CX7S',0.),tf=1e-6)
        return p
    return f
def zeile(P,E,n):
    g=[e for e in E if e]; f=lambda k:np.array([e[k] for e in g]); q=lambda k,ps:'/'.join('%.1f'%x for x in np.percentile(f(k),ps))
    pcs,bad,T=pc(P,E); r=dict(n=len(g),VS=np.percentile(f('VSmin'),[50,5,0]).tolist(),RSH=np.percentile(f('BSmin'),[50,5,0]).tolist(),SYS=np.percentile(f('SYSmax'),[50,95,100]).tolist(),IN3=np.percentile(f('IN3'),[50,95,100]).tolist(),IN4=np.percentile(f('IN4'),[50,95,100]).tolist(),VSmax=np.percentile(f('VSmax'),[50,95,100]).tolist(),sperrt=float((f('t_rcb')>=0).mean()),neg=float((f('BSmin')<-1).mean()),ueb=float((f('IN3')>67).mean()),ovp=float(f('ovp').mean()),pc=np.percentile(T,[50,95,100]).tolist(),pcbad=bad)
    if 'Ib' in g[0]: r.update(Ib=float(f('Ib').max()),Eb=float(f('Eb').max()),Vb=float(f('Vb').max()))
    return '%-24s n %d | U1 sperrt %3.0f %% | RSH1 min 50/5/0 %%: %s | unter -1 V %2.0f %% | SYS max 50/95/100: %s | IN3 50/95/100: %s (>67: %.0f %%) | OVP %2.0f %% | PC stromlos 50/95/100: %s ms, <8 V %.0f %%'%(n,len(g),100*r['sperrt'],q('BSmin',(50,5,0)),100*r['neg'],q('SYSmax',(50,95,100)),q('IN3',(50,95,100)),100*r['ueb'],100*r['ovp'],'/'.join('%.2f'%x for x in r['pc']),100*bad),r
if __name__=='__main__':
    aus=open('LA1_mc_ende.txt','a'); F='LA1_mc_ende.json'; G=json.load(open(F)) if os.path.exists(F) else {}; N=int(sys.argv[3]); t00=time.time()
    for satz in sys.argv[1].split(','):
        for I in [float(x) for x in sys.argv[2].split(',')]:
            k='%s|%g'%(satz,I)
            if k in G: continue
            if time.time()-t00>560: sys.exit('Zeit')
            P,E=mc(N,dict(I0=I),U=(27.5,37.,42.),seed=101,mod=fuer(satz)); s,r=zeile(P,E,'%s Stopp %g A'%(satz,I)); print(s,flush=True); print(s,file=aus); aus.flush(); G[k]=r; json.dump(G,open(F,'w'),indent=0)
