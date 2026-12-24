import sys,time,numpy as np; sys.dont_write_bytecode=True
from LA1_netz import *
t0=time.time()
D=lauf('probe',dict(I3=20.,I5=15.,I8=10.,toff2=1e-6,U0=38.0),'2n 30u 0 25n',keep=False)
t=D['time']; print('Punkte',len(t),'Zeit %.1f s'%(time.time()-t0),D['_o'][:20])
v=lambda n:D['v(%s)'%n.lower()]
g=v('u1gnd')
for k in np.linspace(0,len(t)-1,24).astype(int): print('%.2f us  IQ %.1f  VS %.1f  SYS %.1f  COM %.1f  SRC %.1f  vac %.1f mV  ld1 %.2f  in3 %.1f of3 %.2f vg7 %.1f dg %.1f'%(t[k]*1e6,-D['i(lq)'][k] if 'i(lq)' in D else 0,v('vs')[k]-g[k],v('c4910_1')[k]-v('c4910_2')[k],v('q7s')[k],v('src')[k],v('vacf')[k]*1e3,v('ld1')[k],v('in3')[k],v('of3')[k],v('g7')[k]-v('q7s')[k],v('dg')[k]-v('q456s')[k]))
print('VS min %.1f max %.1f; SYS max %.1f; in3 max %.1f; SRC min %.1f'%((v('vs')-g).min(),(v('vs')-g).max(),(v('c4910_1')-v('c4910_2')).max(),(v('in3')-v('u3gnd')).max(),(v('src')-v('u2gnd')).min()))
