from LA1_verlauf import *
SP2={'IQ':SP['IQ'],'SYS':SP['SYS'],'VS':SP['VS'],'D1':SP['D1'],'CSN1':lambda g:g('v(csn1)')-g('v(u1gnd)'),'VSB?':lambda g:g('v(q123d)'),'MC':lambda g:g('v(q123s)'),'VGS1':SP['VGS1'],'iQ1':lambda g:-g('i(vp_q123d)'),'iD1':SP['iD1'],'VDS1':lambda g:g('v(q123d)')-g('v(q123s)'),'ISCP':lambda g:(g('v(iscp1)')-g('v(csn1)'))*1e3,'ts1':lambda g:g('v(ts1)')}
if __name__=="__main__":
  H=dict(fehler='SYS',LF=60e-9,RF=2e-3,U0=42.,VBR1=50.5,VBR2=50.5)
  for n,p in (("100n",H),("1u",dict(H,C1=(1e-6,'CX7R',0.0)))):
    D=lauf('verl2',p,'2n 14u 0 5n'); t=D['time']; k=np.where(D['v(lh1)']>.5)[0][0]; t0=t[k]*1e6; print(n,'HGATE-Befehl bei %.2f us'%t0); zeig(D,[1.5,3,5,t0,t0+.1,t0+.2,t0+.3,t0+.35,t0+.4,t0+.45,t0+.5,t0+.55,t0+.6,t0+.65,t0+.7,t0+.8,t0+.9,t0+1.0,t0+1.2,t0+1.5,t0+2],SP2); r=kenn(D); print('VS max',r['VS1max'],'Energie Q1 %.1f mJ, D1 %.0f mJ'%(r['E1']*1e3,r['ED1']*1e3))
