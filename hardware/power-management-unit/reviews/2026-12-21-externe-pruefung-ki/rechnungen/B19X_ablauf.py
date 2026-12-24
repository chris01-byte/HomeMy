#!/usr/bin/env python3
"""B19X: Schritte B1, B4, B6, B7, B8, B10, B13-B15 der Prüfstand-Anleitung mit dem unveränderten Firmware-Kern (pmu_sim) und dem echten Dienst.
Pegel am Prüfstand aus der Netzliste: Systembus 0 V -> U5 zieht MOTION_FLT_N low; Akkueingang 0 V -> MAIN_FAULT_N low (R215 an AON_3V3).
Ladestromsensor-Ersatz an J24: Teiler aus zwei gleichen Widerständen, belastet durch R403 = 100 kOhm (HALL_SIGNAL nach Masse)."""
import os, shutil, signal, subprocess, sys, time
from pathlib import Path
sys.dont_write_bytecode = True
K = Path('A/kopie/B19X')
sys.path.insert(0, str(K / 'repo/src/homemy_pmu_service'))
from homemy_pmu_service import bridge as BR, protocol as P
def par(a, b): return a * b / (a + b)
print('Ersatz an J24: Spannung und angezeigter Strom (Empfindlichkeit 132 mV/A, Nullpunkt 1650 mV)')
werte = {}
for r in (10e3, 4.7e3, 2.2e3, 1e3):
    for r403, vdd in ((99e3, 3.234), (100e3, 3.3), (101e3, 3.366)):
        u = vdd * par(r, r403) / (r + par(r, r403)) * 1000
        werte[(r, r403)] = u
        print('   2 x %5.1f kOhm, R403 %.0f kOhm, 3V3 = %.3f V: %.0f mV -> %+.2f A' % (r / 1e3, r403 / 1e3, vdd, u, (u - 1650) / 132))
port = 47630
st = K / 'state_ablauf'; shutil.rmtree(st, ignore_errors=True)
p = subprocess.Popen([str(K / 'build_sim/pmu_sim'), '--port', str(port), '--peer-port', str(port + 1), '--state', str(st)], stdout=open(K / 'ablauf.log', 'w'), stderr=subprocess.STDOUT)
time.sleep(0.4)
t = BR.UdpTransport(port, port + 1)
b = BR.PmuBridge(t, linux_state='SELF_TEST', linux_source='api').start()
s = t.sim_control
def z(txt, warten=0.7):
    time.sleep(warten)
    x = b.status
    ev = [(hex(e['code']), e['text'], e.get('active')) for e in list(b.events)[:8]]
    print('%-58s PMU %-16s LED %-12s Sperrgründe %s' % (txt, P.PMU_STATE_DE[x['pmu_state']], P.LIFECYCLE_DE[x['led_state']], x.get('inhibit')))
    return ev
s('battery 36'); s('load 0')
s('fault motion_flt 1')
z('B1: Akku 36 V, Systembus 0 V (MOTION_FLT_N low)')
print('      Ereignisse:', '; '.join(sorted({'%s %s' % (hex(e['code']), e['text']) for e in b.events})))
s('fault motion_flt 0'); z('B2: Hauptpfad ein (MOTION_FLT_N high)')
b.param('SAVE_ALL'); b.command('FAULT_ACKNOWLEDGE', b'\0\0'); z('B4: gespeichert und quittiert')
for name, r in (('2 x 10 kOhm', 10e3), ('2 x 1 kOhm', 1e3)):
    u = werte[(r, 100e3)]
    s('charger %.4f' % ((u - 1650) / 132)); time.sleep(6)
    rep = b.command('CALIBRATE_HALL_ZERO')
    print('B6 mit %s (%.0f mV): %s %s, Ladestrom %s, Nullpunkt danach %s mV' % (name, u, rep['result_text'], rep.get('reason_text', ''), b.meas.get('charge_a', b.meas), b.param('READ', 0x0506)['value']))
s('hall 0'); z('B7: J24 abgezogen'); s('hall 1'); z('B7: wieder gesteckt')
s('permit 0'); z('B8: J22 offen'); s('permit 1'); z('B8: wieder geschlossen')
b.send_heartbeat = False; z('B10: Dienst beendet (kein Lebenszeichen)', 1.0); b.send_heartbeat = True; z('B10: Dienst wieder da', 1.0)
# einmaliger Low-Pegel an MAIN_FAULT_N beim Einschalten (EN-Flanke von U1), ESP32 läuft schon aus J11
s('fault main_fault 1'); time.sleep(0.03); s('fault main_fault 0'); z('MAIN_FAULT_N 30 ms low beim Einschalten')
b.command('FAULT_ACKNOWLEDGE', b'\0\0'); z('   danach quittiert')
b.command('PMU_RESTART'); time.sleep(1.0); z('   nach Neustart des ESP32')
b.stop(); p.send_signal(signal.SIGTERM); p.wait()
