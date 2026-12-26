#!/usr/bin/env python3
"""B11X Gegenprüfung zu B11-01: Startfenster der ADC-GPIO nach Espressif Hardware Design Guidelines v1.9 (27.11.2026), Abschn. 1.3.11:
<= 1,4 V oder >= 2,0 V in den ersten 5 ms nach CHIP_PU >= 0,75 VDD.  (1) Verletzung nachrechnen, (2) prüfen, ob Bestückung allein reicht.
Quellen: Netzliste A3 (R260/R261/R324, R250-R253, C248, U60 SEL = SW_RESET_N, R218, R403/R404/C404); TPS3839 td 120/200/350 ms;
Murata R-T-Tabelle NCP18XH103F03RB; Vishay 29049 S. 10; ACS71240 VIOUT(Q) 1,65 V, CL <= 4,7 nF."""
import math,re
A='A'
mur={int(l.split()[0]):[float(x)*1e3 for x in l.split()[1:4]] for l in open(A+'/datenblaetter/ic_modul/NCP18XH103F03RB_RT-Tabelle.txt') if re.match(r'^\s+-?\d+\s+[\d.]+\s+[\d.]+\s+[\d.]+\s*$',l)}
vis=[(-10,55046),(-5,42157),(0,32554),(5,25339),(10,19872),(15,15698),(20,12488),(25,10000),(30,8059),(35,6535),(40,5330),(45,4372),(50,3605),(55,2989),(60,2490),(65,2084),(70,1753),(75,1481),(80,1256),(85,1070)]
def rvis(t):
    for (a,ra),(b,rb) in zip(vis,vis[1:]):
        if a<=t<=b: return math.exp(math.log(ra)+(math.log(rb)-math.log(ra))*(t-a)/(b-a))
def rmur(t):
    a=math.floor(t); f=t-a; return math.exp(math.log(mur[a][1])*(1-f)+math.log(mur[a+1][1])*f)
def band(rf,rp,vcc=3.3):
    ts=[t/10 for t in range(-95,840)]; v=[(t,vcc*rf(t)/(rf(t)+rp)) for t in ts]
    b=[t for t,u in v if 1.4<u<2.0]; return (min(b),max(b)) if b else None
print('Verbotener Bereich 1,4 ... 2,0 V in °C (Nennwerte)')
for rp in (10e3,22e3,47e3): print('  Vorwiderstand %2.0f kOhm: TH20/TH21 %s   J15 (Vishay) %s'%(rp/1e3,band(rmur,rp),band(rvis,rp)))
rmax=mur[0][2]; print('  47 kOhm, 0 °C, ungünstig (R max, V3V3 +1,7 %%, Rp -1,4 %%): TH %.2f V; J15 bei 0 °C +2,9 %%: %.2f V'%(3.356*rmax/(rmax+46.34e3),3.356*33.5e3/(33.5e3+46.34e3)))
print('SYS_BUS_ADC nach dem Einschalten von U60 (gleichzeitig mit CHIP_PU), tau = C248 x (200k||10k||100k)')
rth=1/(1/200e3+1/10e3+1/100e3)
for c,n in ((100e-9,'100 nF'),(1e-6,'1 uF'),(0.7e-6,'1 uF -30 %')):
    tau=c*rth
    for v in (30,32,36,42):
        u=v/23; t=-tau*math.log(1-1.4/u) if u>1.4 else None; u5=u*(1-math.exp(-5e-3/tau))
        print('  C248 %-10s %2d V: Endwert %.2f V, nach 5 ms %.2f V%s'%(n,v,u,u5,'' if t is None or t>5e-3 else ', 1,4 V überschritten nach %.2f ms -> verletzt'%(t*1e3)))
for r in (10e3,6.98e3):
    ru=1/(1/r+1/100e3); print('  R252 = %.2f kOhm: 42,0 V -> %.2f V, 43,3 V -> %.2f V, 46,3 V -> %.2f V'%(r/1e3,*(v*ru/(200e3+ru) for v in (42,43.3,46.3))))
print('HALL_ADC: Sensor-Ruhewert 1,65 V liegt an, sobald V3V3 steht; CHIP_PU kommt td = 120 ... 350 ms später')
for r,c,n in ((1e3,100e-9,'heute 1 kOhm/100 nF'),(47e3,10e-6,'47 kOhm/10 uF'),(47e3,6.5e-6,'47 kOhm/10 uF -35 %')):
    tau=r*c; u=[1.65*(1-math.exp(-(td+5e-3)/tau)) for td in (0.12,0.2,0.35)]
    print('  %-22s tau %.0f ms: 5 ms nach CHIP_PU %.2f / %.2f / %.2f V  %s'%(n,tau*1e3,*u,'eingehalten' if max(u)<=1.4 else 'verletzt'))
print('  Zusatzfehler 47 kOhm x 50 nA = %.1f mV = %.0f mA; Kabelbruch: 1,65 -> 0,3 V in %.1f s'%(47e3*50e-9*1e3,47e3*50e-9/0.132*1e3,(147e3*10e-6)*math.log(1.65/0.3)))
print('Ersatz am Prüfstand (2 x 10 kOhm, PRUEFSTAND_ANLEITUNG): %.3f V mit R403 100 kOhm; unbelastet 1,650 V'%(3.3*(1/(1/10e3+1/100e3))/(10e3+1/(1/10e3+1/100e3))))
u=3.3*(1/(1/10e3+1/100e3))/(10e3+1/(1/10e3+1/100e3)); print('   -> angezeigter Ladestrom ohne Abgleich %.2f A; CALIBRATE_HALL_ZERO wird bei Betrag > 0,30 A (= %.0f ... %.0f mV) abgelehnt'%((u-1.65)/0.132,1650-39.6,1650+39.6))
u1=3.3*(1/(1/1e3+1/100e3))/(1e3+1/(1/1e3+1/100e3)); print('   mit 2 x 1 kOhm: %.3f V = %.2f A'%(u1,(u1-1.65)/0.132))
