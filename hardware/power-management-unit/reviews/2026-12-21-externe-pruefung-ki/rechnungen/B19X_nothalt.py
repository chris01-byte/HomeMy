#!/usr/bin/env python3
"""B19X: Not-Halt J22 bei freigegebenen Antrieben, einmal mit heilem und einmal mit defektem Hardware-Pfad (U61-U29-U50-U27 löscht das Latch nicht).
Nachbildung: unveränderter Firmware-Kern, Platinenmodell pmu_sim mit einer Zeile Änderung (Umgebungsvariable HW_DEFEKT); Takt der Nachbildung 10 ms wie die Firmware."""
import os, shutil, subprocess, sys, time
from pathlib import Path
sys.dont_write_bytecode = True
K = Path('A/kopie/B19X'); sys.path.insert(0, str(K / 'repo/src/homemy_pmu_service'))
from homemy_pmu_service import bridge as BR, protocol as P
import math
rc = 1.5e3 * 100e-9
print('Hardware-Pfad: C243 100 nF über R238 1,5 kOhm von 2,55 V auf die untere Schwelle von U61 (0,89..1,2 V bei 3 V): %.2f..%.2f ms, dahinter vier Gatter/Flipflop im ns-Bereich' % (rc * math.log(2.55 / 1.2) * 1e3, rc * math.log(2.55 / 0.89) * 1e3))
for n, port, env in (('Hardware-Pfad heil', 47680, {}), ('Hardware-Pfad DEFEKT', 47690, {'HW_DEFEKT': '1'})):
    st = K / ('state_nh%d' % port); shutil.rmtree(st, ignore_errors=True); log = K / ('nh%d.log' % port)
    p = subprocess.Popen([str(K / 'pmu_sim_nothalt'), '--port', str(port), '--peer-port', str(port + 1), '--state', str(st)], stdout=open(log, 'w'), stderr=subprocess.STDOUT, env=dict(os.environ, **env))
    time.sleep(0.4); b = BR.PmuBridge(BR.UdpTransport(port, port + 1), linux_state='READY').start(); time.sleep(0.8)
    b.param('SAVE_ALL'); b.command('FAULT_ACKNOWLEDGE', b'\0\0'); time.sleep(0.5)
    b.command('MOTION_ENABLE'); time.sleep(1.2); vor = P.MOTION_STATE_DE[b.status['motion_state']]
    b.t.sim_control('permit 0'); time.sleep(0.5)
    print('%-22s Antriebe vorher %s, nach dem Öffnen von J22 %s; Ereignis „Not-Halt-Schleife offen“: %s' % (n, vor, P.MOTION_STATE_DE[b.status['motion_state']], any(e['code'] == 0x0406 for e in b.events)))
    b.stop(); p.terminate(); p.wait(); print('   ', '; '.join(l.strip() for l in open(log) if 'Gate zu' in l))
