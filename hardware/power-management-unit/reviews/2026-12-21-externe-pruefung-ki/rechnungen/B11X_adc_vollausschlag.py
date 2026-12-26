#!/usr/bin/env python3
"""B11X Gegenprüfung zu B11-02 und B11-06: Was meldet die Kette ESP32-S3-ADC (12 dB) -> ESP-IDF-Kalibrierung -> pmu_ntc_dc()
bei Vollausschlag (Fühler offen, 3,3 V am Pin)?  Eigene Nachbildung in Python mit 64-Bit-Überlauf wie im C-Programm.
Quellen: ESP-IDF release/v5.5 esp_efuse_rtc_calib.c (Dout = eFuse 8 bit + 900 bei 850 mV, 12 dB), adc_cali_curve_fitting.c,
curve_fitting_coefficients.c (ADC1 atten3); measure.c Z. 23-30; ESP32-S3-Datenblatt v2.2 Tab. 5-6 (0 bis 2900 mV, +-50 mV)."""
import math
M=(1<<64)-1
K=[(644403418269478,10**15,-1),(644334888647536,10**16,-1),(1297891447611,10**16,1),(70769718,10**15,-1),(13515,10**15,1)]
def i32(x):
    x&=0xffffffff
    return x-(1<<32) if x&0x80000000 else x
def cali(raw,dout):
    a=65536*850//dout
    v=raw*a//65536
    if v==0: return 0
    err=0; var=1
    for i,(c,d,s) in enumerate(K):
        if i: var=(var*v)&M
        term=((var*c)&M)//d
        err=i32(err+i32(term)*s)
    return i32(v)-err
def exakt(raw,dout):
    v=raw*850/dout
    return v-sum(s*c/d*v**i for i,(c,d,s) in enumerate(K))
def ntc(mv,sup=3300,pu=10000,r25=10000,beta=3380):
    if mv<sup//100 or mv>sup-sup//100: return None
    r=pu*mv/(sup-mv); return 1/(1/298.15+math.log(r/r25)/beta)-273.15
print('Schwelle "offen" der Firmware: > %d mV'%(3300-3300//100))
res=[]
for e in range(256):
    d=900+e; mv=cali(4095,d); res.append((d,mv,exakt(4095,d),ntc(mv) if mv>=0 else None))
gueltig=[r for r in res if r[3] is not None]
print('eFuse-Werte, bei denen ein offener Fühler als gültig gilt: %d von 256'%len(gueltig))
print('  Anzeige Fühler offen: %.1f bis %.1f °C'%(min(r[3] for r in gueltig),max(r[3] for r in gueltig)))
print('  Vollausschlag mV: %d bis %d'%(min(r[1] for r in gueltig),max(r[1] for r in gueltig)))
ung=[r for r in res if r[3] is None]
print('  ungültig bei Dout',(ung[0][0],ung[-1][0]) if ung else '-','gemeldet z. B.',ung[0][1],ung[-1][1],'mV; ohne Überlauf wären es %.0f bis %.0f mV'%(ung[0][2],ung[-1][2]) if ung else '')
print('Dout  Vollausschlag  ohne Überlauf  Anzeige')
for d in (900,923,924,950,1000,1050,1086,1087,1100,1155):
    r=res[d-900]; print('%5d %8d mV %10.0f mV   %s'%(r[0],r[1],r[2],'ungültig' if r[3] is None else '%.1f °C'%r[3]))
n=sum(1 for r in res if 0<=r[1]<=3000); print('Vollausschlag <= 3000 mV (Hall-Grenze hall_valid_max_mv):',n,'von 256')
# Welche Schwelle wäre sicher? kleinster Vollausschlag
print('kleinster Vollausschlag über alle eFuse-Werte (ohne Überlauf gerechnet): %.0f mV'%min(r[2] for r in res))
print('NTC-Anzeige an einer Schwelle von 2800 mV: %.1f °C, 2900 mV: %.1f °C'%(ntc(2800),ntc(2900)))
# Messfehler: Fühler kurz
print('Fühler kurz: 0 mV ->',ntc(0),'; +50 mV ->',ntc(50))
