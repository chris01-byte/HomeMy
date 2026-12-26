#!/usr/bin/env python3
"""ZT4 zu T05-06: Rangfolge und Buslast. Quellen: RobStride RS02 Handbuch, PDF-S. 41 bis 48 (29-bit-Kennung: Typ Bit 28-24, Daten 23-8,
Ziel 7-0); requirements.yaml COM-001 (LOCKED): 12 Gelenke, 1 Mbit/s, planned_joint_rate_hz 100, measured_bus_load_target_percent_max 50;
pmu-can-interface.md: PMU und Linux zusammen rund 46 Rahmen/s."""
def laenge(ext, dlc=8, stopf=True):
    roh = (1 + 11 + 1 + 1 + 18 + 1 + 2 + 4 if ext else 1 + 11 + 1 + 1 + 1 + 4) + 8 * dlc + 15      # SOF bis CRC (stopfbar)
    return roh + ((roh - 1) // 4 if stopf else 0) + 13                                                # CRC-, ACK-Feld, EOF, Pause
print('Rahmenlaenge 8 Datenbyte: 29 bit', laenge(True, stopf=False), 'bis', laenge(True), 'bit; 11 bit', laenge(False, stopf=False), 'bis', laenge(False), 'bit')
print('Obere 11 bit der Gelenkkennungen (Typ << 6 | Bit 23-18) gegen den PMU-Bereich 0x300-0x33F:')
for typ, name in ((1, 'Steuerbefehl (Betriebsart Operation control)'), (2, 'Antwort'), (3, 'Freigabe'), (4, 'Stopp'), (6, 'Nullpunkt'), (17, 'Parameter lesen'), (18, 'Parameter schreiben: Strom-, Drehzahl-, Lagebetrieb'), (21, 'Fehlermeldung'), (24, 'selbsttaetige Meldung')):
    a, b = typ << 6, typ << 6 | 63
    if typ not in (1, 2, 21, 24): b = a
    print(f'  Typ {typ:2d} {name:52s} 0x{a:03X}{"-0x%03X" % b if b != a else "":7s} {"gewinnt gegen" if b < 0x300 else "verliert gegen"} die PMU')
pmu = 46 * laenge(False) / 1e6
for f in (50, 100, 128, 150, 200, 250):
    l = 24 * laenge(True) * f / 1e6
    print(f'Takt {f:3d} Hz: Gelenke {l*100:5.1f} %, mit PMU {100*(l+pmu):5.1f} %{"  > 50 % (COM-001)" if l + pmu > 0.5 else ""}')
print('Hoechster Takt fuer 50 %%: %.0f Hz; Stoss von 24 Rahmen: %.2f ms' % ((0.5 - pmu) * 1e6 / (24 * laenge(True)), 24 * laenge(True) / 1000))
