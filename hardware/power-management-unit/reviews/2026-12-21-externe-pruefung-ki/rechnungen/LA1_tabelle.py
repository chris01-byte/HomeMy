#!/usr/bin/python3.12
"""LA1: Ereignistabelle aus den gesicherten Läufen zusammenstellen (LA1_tab.jsonl, LA1_mc_ende.json, LA1_mc_gross.json)"""
import json,numpy as np
D={}
for l in open('LA1_tab.jsonl'): x=json.loads(l); D[(x['ev'],x['ec'],x['satz'])]=x['r']
G=json.load(open('LA1_mc_ende.json')); M=json.load(open('LA1_mc_gross.json'))
S3=('heute','K4','OE47')
def z(x,n=0):
    if abs(x)>=500: return '> 500'
    s=('%.*f'%(n,x)).replace('.',',').replace('-','−'); return '0' if s in('−0','-0') else s
def wert(ev,satz,f,schl,n=0):
    """typisch und ungünstigster Wert über die gerechneten Ecken (auch ohne Wandler/Antriebe)"""
    t=[f(r) for (e,c,s),r in D.items() if e==ev and s==satz and c=='typ' and 'FEHLER' not in r]; a=[f(r) for (e,c,s),r in D.items() if e==ev and (s==satz or s in(satz+' o.Wandler',satz+' o.Antriebe',satz+' 1 nH',satz+' 5 nH',satz+' 30 nH')) and 'FEHLER' not in r]
    if not t or not a: return ('–','–')
    return z(t[0],n),z(min(a) if schl<0 else max(a),n)
T=[]
def reihe(ev,gr,gz,w): T.append(dict(ereignis=ev,groesse=gr,grenze=gz,heute_typ=w[0][0],heute_unguenstig=w[0][1],mit_satz_typ=w[1][0],mit_satz_unguenstig=w[1][1],ohne_kupfer_typ=w[2][0],ohne_kupfer_unguenstig=w[2][1]))
def voll(ev,name,gr,gz,f,schl,n=0,einh=''):
    w=[wert(ev,s,f,schl,n) for s in S3]; w=[tuple((x+einh) if x!='–' else x for x in y) for y in w]; reihe(name,gr,gz,w)
IN=lambda r:max(r['IN3max'],r['IN4max']); INm=lambda r:min(r['IN3min'],r['IN4min']); PMIN=lambda r:min(r['VS1min'],r['CS1min']); CD=lambda r:max(r['CD1max'],-r['CD1min'])
def mcr(key,name,gr,gz,f,n=1,einh=' V'):
    w=[]
    for s in S3:
        g=G.get('%s|%s'%(s,key)); w.append(tuple(x+einh for x in f(g,n)) if g else ('–','–'))
    reihe(name,gr,gz,w)
mi=lambda k:(lambda g,n:(z(g[k][0],n),z(g[k][2],n)))
mc_=lambda ev,s,f:np.array([f(r) for k,r in M.items() if k.startswith('%s|%s|'%(ev,s)) and 'FEHLER' not in r])
if __name__=='__main__':
    for I in (5,25,45,60,80,110):
        mcr('%d'%I,'Stopp aus %d A'%I,'Akkueingang an RSH1 und VS von U1, tiefster Wert','≥ −1 V',mi('RSH'))
        if I>=45: mcr('%d'%I,'Stopp aus %d A'%I,'IN von U3/U4, höchster Wert','≤ 67 V',mi('IN3')); mcr('%d'%I,'Stopp aus %d A'%I,'PC-Abgang ohne Strom','E4c: Rechner läuft weiter',lambda g,n:(z(g['pc'][0],2),z(g['pc'][2],1)),2,' ms')
    voll('Stopp 60 A','Überstromabschaltung U2 (61 A)','SRC von U2','≥ −30 V',lambda r:r['SRCmin'],-1,0,' V'); voll('Stopp 110 A','Stopp aus 110 A','SRC von U2','≥ −30 V',lambda r:r['SRCmin'],-1,0,' V'); voll('Stopp 110 A','Stopp aus 110 A','Flanke an CS− von U2 (33 ns)','≤ 60 V/µs',lambda r:r['SR33'],1,0,' V/µs')
    for ev,nm in (('J3 Klemme','Kurzschluss J3/J4 an der Klemme'),('J3 0,3 m','Kurzschluss J3/J4, 0,3 m Kabel'),('J3 1 m','Kurzschluss J3/J4, 1 m Kabel'),('J3 3 m','Kurzschluss J3/J4, 3 m Kabel'),('J8 Klemme','Kurzschluss J8')):
        voll(ev,nm,'SRC von U2','≥ −30 V',lambda r:r['SRCmin'],-1,0,' V'); voll(ev,nm,'Flanke an CS− von U2 (33 ns)','≤ 60 V/µs',lambda r:r['SR33'],1,0,' V/µs'); voll(ev,nm,'IN von U3/U4','≤ 67 V',IN,1,1,' V'); voll(ev,nm,'VDS von Q7/Q8','≤ 100 V',lambda r:r['VDS7'],1,0,' V'); voll(ev,nm,'VS, CS−, CS+, ISCP von U1, tiefster Wert','≥ −1 V',PMIN,-1,1,' V')
        if ev=='J3 Klemme': voll(ev,nm,'VS von U1, höchster Wert','≤ 70 V',lambda r:r['VS1max'],1,0,' V'); voll(ev,nm,'PD gegen SRC von U2','≤ 16 V',lambda r:r['PDmax'],1,1,' V'); voll(ev,nm,'CS+ gegen CS− von U1','≤ ±0,3 V',CD,1,1,' V'); voll(ev,nm,'Rückstrom durch U3','kein Wert von TI',lambda r:-r['i3min'],1,0,' A')
    voll('J9 Klemme','Kurzschluss J9','IN von U3','≤ 67 V',lambda r:r['IN3max'],1,1,' V'); voll('J9 Klemme','Kurzschluss J9','OUT von U3','≥ −0,3 V',lambda r:r['OUT3min'],-1,0,' V'); voll('J10 Klemme','Kurzschluss J10','IN von U4','≤ 67 V',lambda r:r['IN4max'],1,1,' V')
    for ev in ('Freigabe Kurzschluss 1 m','Freigabe Kurzschluss 0,3 m'):
        nm=ev.replace('Freigabe Kurzschluss','Freigabe auf Kurzschluss,'); voll(ev,nm,'SRC von U2','≥ −30 V',lambda r:r['SRCmin'],-1,0,' V'); voll(ev,nm,'VDS von Q7/Q8','≤ 100 V',lambda r:r['VDS7'],1,0,' V'); voll(ev,nm,'IN von U3/U4','≤ 67 V',IN,1,1,' V')
    voll('U1 trennt 110 A','Überstromabschaltung U1 (110 A)','VS von U1','≤ 70 V',lambda r:r['VS1max'],1,0,' V'); voll('U1 trennt 110 A','Überstromabschaltung U1 (110 A)','CS+ gegen CS− von U1','≤ ±0,3 V',CD,1,1,' V')
    for ev,nm in (('SYS Motion aus','Kurzschluss am Systembus auf der Platine, Motion aus'),('SYS Motion an','Kurzschluss am Systembus auf der Platine, Motion an')):
        voll(ev,nm,'VS von U1, tiefster Wert','≥ −1 V',lambda r:r['VS1min'],-1,0,' V'); voll(ev,nm,'VS unter 2,1 V (Rücksetzschwelle)','0 µs',lambda r:r['t_por'],1,1,' µs'); voll(ev,nm,'CS−, CS+, ISCP und C von U1','≥ −1 V',lambda r:min(r['CS1min'],r['C1min']),-1,1,' V'); voll(ev,nm,'VS von U1, höchster Wert','≤ 70 V',lambda r:r['VS1max'],1,0,' V'); voll(ev,nm,'OUT gegen VS von U1','≥ −65 V',lambda r:r['OVSmin'],-1,0,' V'); voll(ev,nm,'IN von U3/U4','≥ −0,3 V',INm,-1,1,' V')
    voll('Zuleitung','Kurzschluss der Akkuzuleitung (zusätzlich)','CS−, CS+ von U1','≥ −1 V',lambda r:r['CS1min'],-1,1,' V'); voll('Zuleitung','Kurzschluss der Akkuzuleitung (zusätzlich)','OUT gegen VS von U1','≥ −65 V',lambda r:r['OVSmin'],-1,0,' V')
    for I in ('8.6','15'): mcr('Rück %s A'%I,'Rückspeisung %s A'%I.replace('.',','),'Akkueingang an RSH1 und VS von U1','≥ −1 V',mi('RSH'))
    for d in ('5','10','20'): mcr('Wackel %s V'%d,'Wackelkontakt, Bus um %s V abgesunken'%d,'Akkueingang an RSH1 und VS von U1','≥ −1 V',mi('RSH'))
    # langsame Vorgänge und Handwerte aus LA1_einschalten.txt, LA1_soa*.txt, LA1_akku.txt
    def hand(ev,gr,gz,*w): reihe(ev,gr,gz,(w[0:2],w[2:4],w[4:6]))
    hand('Einschalten des Hauptschalters auf den Systembus','Strom (Q1 bis Q3)','SOA, Ausnutzung ≤ 1','0,5 A; 0,01','1,1 A; 0,03','8 A; 0,07','18 A; 0,23','8 A; 0,07','18 A; 0,23')
    hand('Anstecken des Akkus (Hauptschalter aus)','VS von U1, höchster Wert','≤ 70 V','57 V','58 V','14 V','14 V','57 V','58 V')
    hand('Hochlauf des Motion-Gates (4,3 mF; ungünstig 7,7 mF und 5 A)','Sperrschicht Q7/Q8 bei 60 °C Fahne','≤ 175 °C','74 °C','97 °C','74 °C','97 °C','74 °C','97 °C')
    hand('Freigabe auf harten Kurzschluss (60 °C; ungünstig 97 °C Fahne)','Sperrschicht Q7/Q8','≤ 175 °C','259 °C','295 °C','99 °C','142 °C','99 °C','142 °C')
    hand('Freigabe auf harten Kurzschluss, ein Transistor trägt alles','Sperrschicht Q7/Q8','≤ 175 °C','403 °C','435 °C','121 °C','167 °C','121 °C','167 °C')
    hand('Freigabe auf 0,3 Ω (60 °C; ungünstig 97 °C Fahne)','Sperrschicht Q7/Q8','≤ 175 °C','166 °C','202 °C','100 °C','140 °C','100 °C','140 °C')
    hand('Freigabe auf 1 bis 8 Ω (60 °C; ungünstig 97 °C Fahne)','Sperrschicht Q7/Q8','≤ 175 °C','99 °C','135 °C','95 °C','133 °C','95 °C','133 °C')
    hand('Einschalten des Hauptschalters auf Kurzschluss am Systembus (60 °C)','SOA-Ausnutzung Q1 bis Q3','≤ 1','0,66','2,50','0,35','0,65','0,35','0,65')
    hand('Unterbrechung der Akkuleitung unter Last (45 A; ungünstig 80 A)','VS von U1, tiefster Wert','≥ −1 V','37 V','33 V','38 V','35 V','38 V','35 V')
    json.dump(T,open('LA1_tabelle.json','w'),ensure_ascii=False,indent=1)
    for t in T: print('| '+' | '.join(t[k] for k in('ereignis','groesse','grenze','heute_typ','heute_unguenstig','mit_satz_typ','mit_satz_unguenstig','ohne_kupfer_typ','ohne_kupfer_unguenstig'))+' |')
    for s in S3:
        f=lambda g:mc_('J3 Klemme',s,g); print(s,'n',len(f(IN)),'SRC<-30 %.0f %%'%(100*(f(lambda r:r['SRCmin'])<-30).mean()),'33ns>60 %.0f %%, 100ns>60 %.0f %%'%(100*(f(lambda r:r['SR33'])>60).mean(),100*(f(lambda r:r['SR100'])>60).mean()),'IN>67 %.0f %%, >60,3 %.0f %%'%(100*(f(IN)>67).mean(),100*(f(IN)>60.3).mean()),'U1 mit %.0f %%'%(100*(f(lambda r:r['t_lh1'])>=0).mean()))
