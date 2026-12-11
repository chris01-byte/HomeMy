#!/usr/bin/env python3
"""Nachrechnung Motion-Gate / Latch / J22 fuer A3. Aufruf: python3 rechnungen.py > rechnungen.txt
Quellen: TPS4811-Q1 SLUSEE5E (Tab. 6.5/6.6, Gl. 6-11), PSMN1R4-100ASE (vorl. 2024-10-08), TLV3011B SBOS300C,
SN74LVC1G17 (Tab. 5-1), Netzliste A2 + AENDERUNGSLISTE_A3."""
from math import log
def p(*a): print(*a)
RS=0.5e-3
p("== 1. U2 Schwellen ==")
# Ueberstrom Gl.6: RIWRN = 11.9*RSET/(RSNS*IOC+VOS)  -> IOC = (11.9*RSET/RIWRN - VOS)/RSNS
RSET,RIWRN=100.0,39.7e3
vs=11.9*RSET/RIWRN
p(f"OC nominal (Gl.6): Vsns={vs*1e3:.2f} mV -> {vs/RS:.2f} A ; Tabelle 29.2/30.6/31.5 mV bei 39.7k -> "
  f"{29.2e-3/(RS*1.01)/1.001:.1f} / {30.6e-3/RS:.1f} / {31.5e-3/(RS*0.99)*1.001:.1f} A (Shunt 1 %, R 0.1 %)")
RISCP=2740.0
for n,i in (("min",13.7e-6),("typ",15.6e-6),("max",17.6e-6)):
    p(f"SC {n}: I(ISCP)={i*1e6:.1f} uA -> {(RISCP+464)*i/RS:.1f} A (Gl.11 umgestellt)")
p(f"SC aus Tabellenstreuung 35/40/45 mV bei 2.1k (+-12.5 %): {99.96*0.875/1.01:.1f} .. {99.96*1.125/0.99:.1f} A")
p(f"SC-Filter R32*C12 = {RISCP*1e-9*1e6:.2f} us ; tSC 4 us typ / 5 us max")
def ttmr(C,R,I,V): return -R*C*log(1-V/(R*I))
R33=100e3
for C,name in ((33e-6,"33 uF (A2)"),(10e-6,"10 uF (A3-06)")):
    nom=ttmr(C,R33,82e-6,1.2); lo=ttmr(C*0.9*0.98,R33*0.999,91e-6,1.112); hi=ttmr(C*1.1*1.02,R33*1.001,73e-6-1e-6,1.3)
    fn=ttmr(C,R33,82e-6,1.1); fl=ttmr(C*0.9*0.98,R33*0.999,91e-6,1.03); fh=ttmr(C*1.1*1.02,R33*1.001,73e-6-1e-6,1.2)
    p(f"TMR {name}: Gate-aus (1.2 V) {nom:.3f} s ({lo:.3f}..{hi:.3f}) ; FLT_I/ext. Latch (1.1 V) {fn:.3f} s ({fl:.3f}..{fh:.3f})")
p(f"Latch-Bedingung: Retry-Strom 2.1..3.3 uA * 100k = {2.1e-6*R33:.2f}..{3.3e-6*R33:.2f} V < V(TMR_FLT) min 1.03 V -> kein Retry (Latch) ; > V(TMR_LOW) 0.15..0.22 V")
p(f"TMR-Endwert bei Dauer-OC waere 82uA*100k = 8.2 V (>5.5 V abs.max), wird aber bei 1.2 V abgebrochen")
k=(226e3+10e3)/10e3
p(f"UVLO U2 (R35/R36): steigend {1.16*k:.2f}/{1.18*k:.2f}/{1.20*k:.2f} V ; fallend {1.10*k:.2f}/{1.11*k:.2f}/{1.13*k:.2f} V ; Leckstrom 320 nA*9.58k -> {320e-9*9577*k*1e3:.0f} mV am Bus")
p(f"EN/UVLO-Pin bei 42 V: {42/k:.2f} V, bei 100 V: {100/k:.2f} V (abs.max 20 V, empfohlen 15 V)")
for vb in (11.0,11.7,12.3,13.0):
    p(f"VGS bei V(BST-SRC)={vb} V: {vb*2.5e6/(2.5e6+180e3):.2f} V (R34 180k gegen 4x10M)")
p(f"Gatestrom waehrend Rampe (VGS~3..4.5 V): {(12-3)/180e3*1e6:.0f}..{(12-4.5)/180e3*1e6:.0f} uA (< 80 uA min Ladungspumpe)")
C1=47e-9
p(f"TI Gl.3: dU/dt = 0.63*12/(R34*C1) = {0.63*12/(180e3*C1)/1e3:.3f} V/ms -> 42 V in {42/(0.63*12/(180e3*C1))*1e3:.1f} ms ; I(3921 uF)={0.63*12/(180e3*C1)*3921e-6:.2f} A, I(8621 uF)={0.63*12/(180e3*C1)*8621e-6:.2f} A")
p(f"Gl.4: CBST > 4*Qg(max 366 nC) + 10*C1 = {(4*366e-9+10*C1)*1e6:.2f} uF (vorhanden 9.4 uF nominal, ~3.9 uF wirksam)")
p(f"C1-Spannung: 42+12.3={42+12.3:.1f} V ; 46+13={46+13} V ; bei TVS-Klemmung 56+13={56+13} V -> 100 V C0G reicht")
p("\n== 2. U5-Filter (A3-11) ==")
Rth=226e3*10e3/236e3
for C,n in ((15e-6,"nominal"),(15e-6*0.8*0.85,"min (-20 %, -15 %)"),(15e-6*1.2*1.15,"max (+20 %, +15 %)")):
    tau=Rth*C
    row=[f"tau={tau*1e3:.0f} ms"]
    for v0,v1 in ((36,27),(36,25),(36,20),(42,27),(36,29),(33,25)):
        a,b=v0/k,v1/k
        row.append(f"{v0}->{v1} V: {tau*log((a-b)/(1.242-b))*1e3:.0f} ms")
    for v in (42,36,32,31):
        row.append(f"Start {v} V: {tau*log((v/k)/((v/k)-1.242))*1e3:.0f} ms")
    p(n+": "+" | ".join(row))
p(f"U5-Schwelle: {1.242*k:.2f} V nominal; Ref 1.223..1.260, Offset +-9 mV, Hyst 2..8 mV -> grob {(1.223-0.009)*k*0.998:.2f}..{(1.260+0.009+0.008)*k*1.002:.2f} V (Projekt: 27.89..30.73)")
for rins in (6.7e6,3e6,0.67e6):
    p(f"Isolationswiderstand {rins/1e6:.2f} MOhm parallel R63: Schwelle +{226e3/rins/k*100:.2f} %")
p(f"Rueckspeisung bei V3V3=0: Strom ueber R62 max {(42-0.5)/226e3*1e6:.0f} uA (abs.max Eingangsstrom 10 mA) ; Ladung 15 uF*1.78 V = {15e-6*1.78*1e6:.0f} uC, Energie {0.5*15e-6*1.78**2*1e6:.0f} uJ")
p("\n== 3. J22 (A3-12/13) ==")
for vcc in (3.0,3.3,3.6):
    for rk in (0,50,200):
        v=vcc*1500*0.99/(1500*0.99+(440*1.01)+rk)
        p(f"VCC={vcc} V, Kontakt/Kabel {rk} Ohm: RAW={v:.2f} V = {v/vcc:.3f}*VCC")
p("VT+ max / VCC: 3.0 V: 1.92 -> 0.640 ; 4.5 V: 2.74 -> 0.609 ; VT- min/VCC: 3.0 V: 0.89 -> 0.297 ; interpoliert 3.6 V: VT+max ~2.25 V (0.624)")
p(f"zulaessiger Zusatzwiderstand bis RAW=0.66*VCC: {1500*0.99/0.66-1500*0.99-444:.0f} Ohm")
p(f"Filter schliessen: (440||1500)*100n = {440*1500/1940*100e-9*1e6:.0f} us ; oeffnen: 1.5k*100n*ln(2.55/0.89) = {1500*100e-9*log(2.55/0.89)*1e6:.0f} us (bis VT- min)")
p(f"Kontaktstrom {3.3/1940*1e3:.2f} mA ; Pin1->GND: {3.3/220*1e3:.1f} mA, {3.3**2/220*1e3:.0f} mW ; Dauerlast {3.3**2/1940*1e3:.1f} mW")
p(f"Pin1 an 42 V: I={(42-3.3)/220*1e3:.0f} mA in V3V3, P(220R)={(42-3.3)**2/220:.1f} W ; Pin2 an 42 V (ohne TVS): RAW={42*1500/1720:.1f} V (abs.max U61 6.5 V), P(R239)={(42*220/1720)**2/220:.2f} W, P(R238)={(42*1500/1720)**2/1500:.2f} W")
p(f"IO47 falsch als Ausgang: I={3.3/1000*1e3:.1f} mA gegen U61 (VOH>=2.4 V bei 16 mA, VOL<=0.4 V) -> U29 sieht weiter gueltigen Pegel")
p(f"A3-17: IO36/37 faelschlich LOW ueber 10k gegen 10k Pull-up: {3.3*10/20:.2f} V (VIH 2.0 V / VIL 0.8 V von U28: undefiniert); mit 47k: {3.3*47/57:.2f} V ; faelschlich HIGH bei FLT aktiv (90 Ohm): {3.3*90/(5000+90)*1e3:.0f} mV")
p("\n== 4. Entladewiderstand (A3-22) ==")
for v in (42,46,52.8): p(f"10k bei {v} V: {v*v/1e4*1e3:.0f} mW ; R332 22k: {v*v/22e3*1e3:.0f} mW")
for C in (752e-6,3921e-6,8621e-6):
    p(f"C={C*1e6:.0f} uF: tau(10k)={1e4*C:.1f} s, 3 V Abfall von 42 V nur ueber 10k: {1e4*C*log(42/39):.2f} s ; mit 10k||22k: {6875*C*log(42/39):.2f} s")
p("\n== 5. Verluste Q7-Q10 PSMN1R4-100ASE (RDSon max 1.36/2.2/3.1 mOhm bei 25/100/175 C, VGS=10 V) ==")
def rds(T): return 1.36e-3+(T-25)*(2.2-1.36)/75*1e-3 if T<=100 else 2.2e-3+(T-100)*(3.1-2.2)/75*1e-3
for I in (45,50,60):
    for T in (25,100,125,175):
        r=rds(T); p(f"I={I} A, Tj={T} C: R={r*1e3:.2f} mOhm, je FET {(I/2)**2*r:.2f} W, alle vier {I*I*r:.2f} W, Spannungsabfall {I*r*1e3:.0f} mV")
for I in (45,60):
    for rth in (29,58):
        for Ta in (40,60):
            T=Ta
            for _ in range(200): T=Ta+rth*(I/2)**2*rds(T)
            p(f"Beharrung I={I} A, Rth(j-a)={rth} K/W je FET, Ta={Ta} C: Tj={T:.0f} C, P={(I/2)**2*rds(T):.2f} W je FET")
p(f"60 A fuer 0.2 s: Energie je FET {(30**2*2.2e-3)*0.2:.2f} J -> Zth(j-mb) 0.16 K/W: dT < {(30**2*2.2e-3)*0.16:.2f} K gegenueber Kuehlfahne")
p(f"ein FET allein (Bank halb ausgefallen) 45 A, 100 C: {45**2*2.2e-3:.2f} W")
