#!/usr/bin/env python3
"""B12.5/B12.6/B12.3: Regler U12, Speiseweg von U10, I2C-Flanken, Service-UART mit falschem Adapter, CAN-Leitung an 42 V.
Quellen: TLV1117LV SBVS160C S. 4-5, 13-15; ESP32-S3-WROOM-1 v1.8 S. 27, 29; TCAN1042-Q1 SLLSES9D S. 6, 9-11; ESD2CAN24-Q1 SLVSFW5D S. 4-6;
TMUX1511 SCDS390B S. 4, 6, 21; INA228 SLYS021A S. 7; HDG v1.9 S. 4-5, 22; Platine: modell/platine_*.json, Lagenaufbau der KiCad-Datei."""
import math
print('1) Strombedarf V3V3 (mA)            typisch   unguenstig')
posten=[('ESP32-S3, 240 MHz, beide Kerne, Funk aus (Tab. 6-6: 66..108; unguenstig +40 %)',90,150),('Flash schreiben/loeschen im Modul',0,25),('TCAN1042 VIO',0.1,0.3),
        ('INA228',0.7,1.1),('TMUX1511 x2, TPS3431, TPS3839, Logik',0.1,0.4),('Pull-ups, NTC-Teiler',1.5,6),('Not-Halt-Schleife J22 (Kurzschluss: 3,35 V/220 Ohm)',1.7,15.4),
        ('Hall-Sensor J24 (ACS71240 7,5/12 mA; Kurzschluss: U401 begrenzt auf 40..80 mA, SLVS832D S. 4)',7.5,80)]
s=[0,0]
for n,a,b in posten: print('   %-98s %6.1f %6.1f'%(n,a,b)); s[0]+=a; s[1]+=b
print('   Summe %96s %6.0f %6.0f'%('',*s))
print('2) Verlust und Sperrschicht U12 (TLV1117LV33, SOT-223)')
for fall,vin,vout,i,tu in (('typisch',5.0,3.3,s[0]/1e3,40+22.8),('unguenstig (5,25 V, Kurzschluss an J22 und J24)',5.25,3.21,s[1]/1e3,40+30),('Vorgabe Espressif 500 mA (nur mit Funk noetig)',5.25,3.21,0.5,40+30)):
    p=(vin-vout)*i
    print('   %-52s P=%.2f W; Tj mit 62,9 K/W (JEDEC): %.0f Grad C; mit 100 K/W (kleine Flaeche): %.0f Grad C (Grenze 125)'%(fall,p,tu+62.9*p,tu+100*p))
print('   Annahme Umgebung am Bauteil: 40 Grad C + 22,8 K mittlere Plattenerwaermung bei 50 A eingebaut (laeufe/erwaermung.log), unguenstig + 30 K')
print('   Reserve zum Mindeststrom der Strombegrenzung 1,1 A: %.1f-fach; Dropout 1 A max 0,7 V -> V5V >= 4,1 V genuegt'%(1100/s[1]))
print('   Ausgangskapazitaet: C238+C239 je 10 uF/10 V X5R, C405 22 uF/6,3 V X5R, C402 1 uF, 17 x 100 nF; wirksam bei 3,3 V rund 15..30 uF >> 0,5 uF Mindestwert; keine Elkos am Ausgang')
rho=0.0175e-3 # Ohm mm
L=22.6;w=0.2;t=0.07
R=rho*L/(w*t); print('3) Speiseweg U10 Pin 2: F.Cu %.1f mm x %.1f mm x %.0f um ab Via (257,0|225,0): R = %.0f mOhm (20 C) -> %.1f mV bei 100 mA, %.1f mV bei 355 mA; HDG S. 22 empfiehlt >= 25 mil (0,64 mm)'%(L,w,t*1e3,R*1e3,R*100,R*355))
print('4) I2C bei 400 kHz: Leitungslaenge SDA 484 mm, SCL 481 mm; Pull-up 4,7k')
def mikro(w,h,t,er): z=87/math.sqrt(er+1.41)*math.log(5.98*h/(0.8*w+t)); tp=3.337*math.sqrt(0.475*er+0.67); return tp*1e3/z
c=mikro(0.2,0.15,0.07,4.3); print('   Mikrostreifen 0,2 mm / 0,15 mm: %.0f pF/m (IPC-2141); Annahme innen 80..110 pF/m'%c)
for name,cl,extra in (('ohne Anschluss an J23, min',80,10),('ohne Anschluss an J23, typ',100,18),('ohne Anschluss an J23, max',c*1.1,28),('mit 0,5 m Kabel und Baustein an J23',100,18+35+10)):
    C=0.484*cl+extra; tr=0.8473*4.7e3*C*1e-12*1e9; print('   %-40s C=%3.0f pF -> Anstiegszeit %3.0f ns (Grenze Fast-mode 300 ns, INA228 S. 7)'%(name,C,tr))
print('5) UART-Adapter mit 5-V-Pegel an J21.2 bei laufender PMU: U65 leitet bis 5,5 V durch (Beyond-Supply, S. 21), kein Serienwiderstand')
for rq in (25,50,100): print('   Ausgangswiderstand %3d Ohm: Strom in die Klemmdiode von IO44 = (5,0-3,3-0,6)/(%d+4,5) = %.0f mA; mit 1 kOhm in Reihe %.1f mA'%(rq,rq,(5-3.9)/(rq+4.5)*1e3,(5-3.9)/(rq+4.5+1000)*1e3))
print('   PMU aus: Schutz ohne Versorgung nur bis 3,6 V zugesichert (S. 4); 5 V liegt zwischen 3,6 V und dem Grenzwert 6 V')
print('6) CAN-Ader (J16/J17) an 42 V: U13 haelt +-70 V aus (S. 6), D40 (Durchbruch 25,5..35,5 V, Haltespannung 30 V) nicht')
for rl,name in ((0.05,'0,3 m AWG20 im Gelenkkabel'),(0.3,'1 m AWG26 + JST-GH-Kontakte'),(1.0,'2 m AWG28 + Kontakte')):
    i=(42-30)/(rl+0.35+0.02); print('   Schleifenwiderstand %.2f Ohm (%s): Strom %.0f A, Leistung in D40 %.0f W (Grenzwert 210 W fuer 8/20 us)'%(rl,name,i,i*30))
A_=0.2*0.07; 
for zeit in (1e-3,1e-2,1.0):
    # Onderdonk: I = A[cmil]*sqrt(log10((Tm-Ta)/(234+Ta)+1)/(33 t)), 1 mm2 = 1973.5 cmil
    print('   Bahn 0,2 mm x 70 um schmilzt nach %.3f s bei rund %.0f A (Onderdonk)'%(zeit,A_*1973.5*math.sqrt(math.log10((1083-40)/(234+40)+1)/(33*zeit))))
print('7) Unterbrochener Arm-Rueckleiter (J4/J6): Masse der Gelenke steigt ueber die Lasten gegen Bus-Plus; die CAN-Leitungen folgen -> derselbe Fall fuer D40')
print('8) R419 100 Ohm: CAN_GND an 42 V -> %.1f W in 0805 (0,125 W) -> brennt frei; bei 1 V Masseversatz %.0f mA, %.0f mW'%(42**2/100,10,10))
