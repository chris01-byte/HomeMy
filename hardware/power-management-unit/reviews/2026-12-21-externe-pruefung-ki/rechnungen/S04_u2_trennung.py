#!/usr/bin/env python3
"""S04: Was erreicht die Stoppkette, wenn U2 innen durchschlaegt? INP (U2.3) haengt ohne Widerstand an U54.4, FLT_I/FLT_T (U2.5/U2.4) an U28.1/U28.3, U5.1 und ueber R229/R230 (10 k) an V3V3.
TI SLUSEE5E S.39, Tabelle 9-3: RINP, RFLT_I, RFLT_T 1..10 kOhm 'for protection especially for reverse polarity fault events'.
Fall: Pin liegt innen auf VS (42 V hinter R418 100 Ohm). U54 treibt high (Freigabe steht): der P-Kanal von U54 leitet auch rueckwaerts nach V3V3 (SCES487J S.4: Ausgang nur bis VCC + 0,5 V zulaessig).
V3V3 kann nur die eigene Last aufnehmen; darueber begrenzt die Rueckwaertsdiode von U12 bei V5V + 0,7 V."""
Vb,R418=42.0,100.0
def fall(rs,ron,last=0.10,v5=5.0):
    i=(Vb-3.3)/(R418+rs+ron)
    if i<=last: return i,3.3
    v=v5+0.7; return (Vb-v)/(R418+rs+ron),v
print('Innenwiderstand von U54 (VOH 2,4 V bei -16 mA, VCC 3 V): hoechstens %.0f Ohm, typisch rund 15 Ohm'%((3.0-2.4)/16e-3))
for rs in(0,1e3,4.7e3,10e3):
    for ron in(15,37.5):
        i,v=fall(rs,ron); print('Serienwiderstand %5.0f Ohm, U54 %4.1f Ohm: %6.1f mA nach V3V3, V3V3 rund %.1f V (ESP32 absolut 3,6 V)%s'%(rs,ron,i*1e3,v,', R418 nimmt %.1f W auf (0,125 W)'%(i*i*R418) if rs==0 else ''))
print('FLT-Leitungen mit Serienwiderstand Rs und Pull-up 10 k an V3V3 3,355 V, Ausgang 70 Ohm (S.9): Low-Pegel gegen VIL 0,8 V')
for rs in(0,1e3,2.2e3,4.7e3,10e3): print('  Rs %5.0f Ohm: %.2f V %s'%(rs,3.355*(rs+70)/(rs+70+10e3),'ok' if 3.355*(rs+70)/(rs+70+10e3)<0.65 else 'zu hoch'))
print('INP mit 10 k vor R39 (100 k): %.2f V gegen VIH 2,0 V'%(3.21*0.97*100/110))
