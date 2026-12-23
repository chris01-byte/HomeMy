from LA1_soa import *
aus=open(R+'LA1_soa5.txt','w')
def p(*a): print(*a,flush=True); print(*a,file=aus)
k=dict(tau=(67e-6,.22e-3))
for nm,Tm,kw in (('Paar 60 °C',60.,dict(**k)),('Paar 97 °C, Nullfehler −2 A',97.,dict(nul=-2.,**k)),('allein 60 °C',60.,dict(dvth=(0,2.),**k)),('allein 97 °C, −2 A',97.,dict(dvth=(0,2.),nul=-2.,**k)),('normal 7,7 mF + 5 A, Nullfehler +2 A, 97 °C',97.,None)):
    if kw is None: r=motion(1e5,Tmb=Tm,Cbus=7.7e-3,Ilast=5.,nul=2.,**k); p(nm,'%.1f A %.0f °C %s'%(r['I'],r['Tj'],r['grund'])); continue
    p(nm,' | '.join('%g Ohm %.0f A %.0f °C SOA %.2f %s'%(Rk,r['I'],r['Tj'],r['nutz'],r['grund']) for Rk in (.005,.1,.3,1.,2.7,8.) for r in [motion(Rk,Tmb=Tm,**kw)]))
