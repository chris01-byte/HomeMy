#!/usr/bin/python3.12
"""LA1: Wirkung der Widerstände in den Messleitungen auf Schwellen und Strommessung (Formeln SLUSEE5E Gl. 28/29, SNOSDF6 Gl. 14/15)"""
aus=open('LA1_schwellen.txt','w')
def p(*a): print(*a); print(*a,file=aus)
RS=.5e-3; ICS=(160e-6,183e-6,200e-6)
def u2(rset,rfb,ics): # Überstrom I = (11,9*(RSET+RFB)/RIWRN - RFB*ICS)/RS ; IMON-Verstärkung ~ 1/(RSET+RFB)
    return (11.9*(rset+rfb)/39.7e3-rfb*ics)/RS, 100/(rset+rfb), rfb*ics/RS
for n,rs,rf in (('heute',100.,0.),('4,7 Ohm davor, R30 100 Ohm',100.,4.7),('4,7 Ohm davor, R30 95,3 Ohm',95.3,4.7)):
    a=[u2(rs,rf,i) for i in ICS]; p('U2 %-30s Überstromschwelle %.1f/%.1f/%.1f A, Verstärkung IMON x %.3f, Nullfehler IMON +%.2f/%.2f/%.2f A; Kurzschlussschwelle 100 A -> %.1f A'%(n,*[x[0] for x in a],a[1][1],*[x[2] for x in a],100-(rf*183e-6-rf*15.6e-6)/RS))
for n,rs,rf in (('heute',49.9,0.),('4,7 Ohm davor, R21 49,9 Ohm',49.9,4.7),('4,7 Ohm davor, R21 45,3 Ohm',45.3,4.7)):
    p('U1 %-30s Überstromschwelle %.1f A (I(CS-) = 0), %.1f A (falls I(CS-) = 183 uA wie bei U2)'%(n,12*(rs+rf)/(14.7e3+301)/RS,(12*(rs+rf)/(14.7e3+301)-rf*183e-6)/RS))
p('U11: 2 x 100 Ohm gegen RDIFF 92 kOhm: Verstärkungsfehler -%.2f %% (abgleichbar), Nullfehler %.2f uV'%(200/92e3*100,2.5e-9*100*1e6))
p('MAIN_EN: Kopplung 3,1 pF, 42 V Sprung: ohne Kondensator (28 pF) %.1f V, mit 1 nF %.2f V; Zeitkonstante %.0f us'%(42*3.1/28,42*3.1/1028,50e3*1e-9*1e6))
p('Nachlauf Systembus: 234 uF von 42 auf 8 V mit PC-Last 1,2 A: %.1f ms; ohne Wandler 5,1 mA bis 22 V %.1f s, danach 27 kOhm: Zeitkonstante %.1f s'%(234e-6*34/1.2*1e3,234e-6*20/5.1e-3,234e-6*27e3))
p('A01: 234 uF an 42 V: %.3f J; Ladezeit mit 1 A %.1f ms; 1 A über 100 ms (SOA-Punkt der POWER_STAGE.md) entspräche %.1f mF'%(.5*234e-6*42**2,234e-6*42*1e3,.1/42*1e3))
p('Elko-Reihenwiderstand im Systembuskurzschluss: I2t 0,6 bis 0,9 A2s x 0,15 Ohm = %.0f bis %.0f mJ; Klemmenkurzschluss 0,12 bis 0,16 A2s = %.0f bis %.0f mJ'%(.6*150,.9*150,.12*150,.16*150))
p('VS-Widerstand 100 Ohm: Ruhestrom höchstens 0,78 mA -> %.0f mV; bei durchlegiertem Kondensator 42 V/100 Ohm = %.2f A, %.0f W (brennt auf, U1 schaltet ab)'%(.78e-3*100*1e3,.42,17.6))
