import sys; sys.dont_write_bytecode=True
from LA1_kenn import *
def zeig(D,ts,sp):
    t=D['time']; g=lambda n:D.get(n.lower(),np.zeros(len(t)))
    print('   t/us '+' '.join('%9s'%k for k in sp))
    for x in ts:
        k=int(np.searchsorted(t,x*1e-6)); k=min(k,len(t)-1); print('%7.3f '%(t[k]*1e6)+' '.join('%9.2f'%f(g)[k] for f in sp.values()))
SP={'IQ':lambda g:-g('i(lq)') if g('i(lq)')[0]<0 else g('i(lq)'),'SYS':lambda g:g('v(c4910_1)')-g('v(c4910_2)'),'VS':lambda g:g('v(vs)')-g('v(u1gnd)'),'D1':lambda g:g('v(d1_1)')-g('v(d1_2)'),'CSN2':lambda g:g('v(csn2)')-g('v(u2gnd)'),'COM':lambda g:g('v(q7s)'),'SRC':lambda g:g('v(src)')-g('v(u2gnd)'),'J3':lambda g:g('v(j3)')-g('v(j4)'),'VG7':lambda g:g('v(g7)')-g('v(q7s)'),'I(RSH2)':lambda g:np.abs(g('i(vp_rsh2_1)')),'iU3':lambda g:-g('i(vp_c21_1)'),'iU4':lambda g:-g('i(vp_c26_1)'),'iD1':lambda g:-g('i(vp_d1_1)'),'iD2':lambda g:-g('i(vp_d2_1)'),'vac mV':lambda g:g('v(vacf)')*1e3,'VGS1':lambda g:g('v(hg1)')-g('v(q123s)'),'IN3':lambda g:g('v(in3)')-g('v(u3gnd)')}
if __name__=='__main__':
    p=dict(fehler='J3',LF=30e-9,RF=2e-3,U0=42.,VBR1=51.5,VBR2=51.5); D=lauf('verl',p,'2n 12u 0 10n'); r=kenn(D)
    zeig(D,[0,1,1.05,1.1,1.2,1.5,2,2.5,3,3.5,4,4.5,4.8,4.9,4.95,5,5.05,5.1,5.15,5.2,5.3,5.5,6,7,8,10,12],SP); print({k:round(r[k],1) for k in ('i3min','i4min','I2off','SRCmin','SR33auf','SR33ab','SR100auf','SR100ab','E7','VDS7')})
