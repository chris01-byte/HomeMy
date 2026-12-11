#!/usr/bin/env python3
"""Wertet ergebnisse/pcb_kelvin.json aus: gemeinsamer Leitungsabschnitt von INA228 (R223/R224) und LM74930 (R21/R23, CS-)
auf den Kelvin-Netzen und daraus der Messfehler des INA228; I2C-Leitungslaenge und Anstiegszeit.
Aufruf: /usr/bin/python3 pcb_kelvin.py && python3 kelvin_pfad.py  -> ergebnisse/kelvin_pfad.json"""
import json, os, math, heapq, collections
here=os.path.dirname(os.path.abspath(__file__)); d=json.load(open(os.path.join(here,'ergebnisse','pcb_kelvin.json')))
RHO=1.72e-8*1e3   # Ohm*mm
def rmm(layer,w): return RHO/(w*(0.070 if layer in('F.Cu','B.Cu') else 0.035))   # Ohm je mm
def graph(net):
    g=collections.defaultdict(list); key=lambda p:(round(p[0],2),round(p[1],2))
    for a,b,layer,w in d[net]['segs']:
        L=math.dist(a,b); g[key(a)].append((key(b),L,L*rmm(layer,w))); g[key(b)].append((key(a),L,L*rmm(layer,w)))
    return g
def nearest(g,p): return min(g,key=lambda n:math.dist(n,p))
def path(g,s,t):
    dist={s:0}; prev={}; pq=[(0,s)]
    while pq:
        dd,u=heapq.heappop(pq)
        if u==t: break
        if dd>dist.get(u,1e9): continue
        for v,L,R in g[u]:
            if dd+L<dist.get(v,1e9): dist[v]=dd+L; prev[v]=(u,L,R); heapq.heappush(pq,(dd+L,v))
    edges=[]; u=t
    while u!=s: p,L,R=prev[u]; edges.append((frozenset((p,u)),L,R)); u=p
    return edges
res={}
for net,src,a,b in (('MAIN_KELVIN_P','RSH1','R223','R21'),('MAIN_KELVIN_N','RSH1','R224','U1')):
    g=graph(net); pads={r:(x,y) for r,n,x,y in d[net]['pads']}
    pa=path(g,nearest(g,pads[src]),nearest(g,pads[a])); pb=path(g,nearest(g,pads[src]),nearest(g,pads[b]))
    sh=[e for e in pa if e[0] in {x[0] for x in pb}]
    res[net]=dict(Pfad_Shunt_bis_INA_mm=round(sum(e[1] for e in pa),1),R_bis_INA_mOhm=round(sum(e[2] for e in pa)*1e3,1),
                  Pfad_Shunt_bis_U1_mm=round(sum(e[1] for e in pb),1),R_bis_U1_mOhm=round(sum(e[2] for e in pb)*1e3,1),
                  gemeinsam_mm=round(sum(e[1] for e in sh),1),R_gemeinsam_mOhm=round(sum(e[2] for e in sh)*1e3,1),
                  Abstand_Padsuche_mm={k:round(math.dist(nearest(g,pads[k]),pads[k]),2) for k in (src,a,b)})
Rsh=res['MAIN_KELVIN_P']['R_gemeinsam_mOhm']*1e-3; Rtot=res['MAIN_KELVIN_P']['R_bis_U1_mOhm']*1e-3
res['INA228_Verstaerkungsfehler_durch_RSET_Strom_prozent']=round(-Rsh/(49.9+Rtot)*100,3)
res['INA228_Fehler_durch_ISCP_Bias_uV']=round(-11e-6*Rsh*1e6,2)
res['LM74930_RSET_wirksam_Ohm']=round(49.9+Rtot,3)
res['INA228_Fehler_Eingangsfilter_prozent']=round(-20/92e3*100,3)
for n in ('I2C_SDA','I2C_SCL'):
    L=d[n]['laenge_mm']; res[n]=dict(Laenge_mm=L,C_Leitung_pF=[round(L*0.08,0),round(L*0.13,0)])
cb=[res['I2C_SDA']['C_Leitung_pF'][0]+10,res['I2C_SDA']['C_Leitung_pF'][1]+15]
res['I2C_Anstiegszeit_ns_4k7']=[round(0.8473*4.7e3*c*1e-12*1e9) for c in cb]; res['I2C_Anstiegszeit_ns_2k2']=[round(0.8473*2.2e3*c*1e-12*1e9) for c in cb]
res['I2C_Grenze_ns']=dict(Standard_100kHz=1000,Fast_400kHz=300); res['I2C_Annahme']='0,08..0,13 pF/mm Leiterbahn 0,2 mm ueber Flaeche, plus 10..15 pF Pins/Stecker, ohne externes Kabel an J23'
json.dump(res,open(os.path.join(here,'ergebnisse','kelvin_pfad.json'),'w'),indent=1,ensure_ascii=False)
for k,v in res.items(): print(k,':',v)
