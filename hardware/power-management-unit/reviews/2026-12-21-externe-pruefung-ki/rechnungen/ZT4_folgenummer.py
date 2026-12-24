#!/usr/bin/env python3
"""ZT4 zu N28-05: Folgenummer nach Neustart des Dienstes; unveraenderter Dienst gegen die unveraenderte nachgebildete PMU (echter Kern)."""
import shutil, subprocess, sys, time
from pathlib import Path
A = Path('A')
sys.dont_write_bytecode = True
sys.path.insert(0, str(A / 'kopie/ZT4/repo/src/homemy_pmu_service'))
from homemy_pmu_service.bridge import PmuBridge, UdpTransport
from homemy_pmu_service import protocol as P
state = A / 'kopie/ZT4/bau/simstate2'
shutil.rmtree(state, ignore_errors=True)
sim = subprocess.Popen(['stdbuf', '-oL', str(A / 'kopie/ZT4/bau' / (sys.argv[1] if len(sys.argv) > 1 else 'sim/pmu_sim')), '--port', '47330', '--peer-port', '47331', '--state', str(state)],
                       stdout=subprocess.DEVNULL)
time.sleep(0.3)
def dienst(): b = PmuBridge(UdpTransport(47330, 47331)).start(); time.sleep(0.8); return b
def zustand(b, s=1.5): time.sleep(s); return P.MOTION_STATE[b.status['motion_state']]
b = dienst(); b.param('SAVE_ALL'); b.command('FAULT_ACKNOWLEDGE'); b.command('LED_TEST'); b.stop(); time.sleep(0.5)
b = dienst()
r = b.command('MOTION_ENABLE'); print('1. Sitzung, einziger Befehl MOTION_ENABLE, Folge', r['sequence'], '->', r['result_text'], '| Zustand', zustand(b)); b.stop()
time.sleep(3)
b = dienst(); print('   Dienst 3 s weg, neue Sitzung | Zustand', zustand(b, 0.2), '| Sperrgruende', b.status['inhibit'])
r = b.command('MOTION_ENABLE'); print('2. Sitzung, MOTION_ENABLE, Folge', r['sequence'], '->', r['result_text'], '| Zustand', zustand(b), '| last_enable gesetzt:', b.last_enable is not None)
r = b.command('MOTION_ENABLE'); print('2. Sitzung, MOTION_ENABLE, Folge', r['sequence'], '->', r['result_text'], '| Zustand', zustand(b))
# Stopp: vorige Sitzung endete mit STOP_NOW Folge 1, seither keine andere Freigabe moeglich
b.stop(); time.sleep(1)
b = dienst(); r = b.command('MOTION_STOP_NOW'); print('3. Sitzung, MOTION_STOP_NOW, Folge', r['sequence'], '->', r['result_text'], '| Zustand', zustand(b, 0.3)); b.stop(); time.sleep(1)
b = dienst(); r = b.command('MOTION_STOP_NOW'); print('4. Sitzung, MOTION_STOP_NOW, Folge', r['sequence'], '->', r['result_text'], '| Zustand', zustand(b, 0.3))
b.stop(); sim.terminate(); sim.wait()
src = A / 'nachgereicht/src/homemy_pmu_service'
t = subprocess.run(['grep', '-rniE', 'protocol_version|0x0004', str(src)], capture_output=True, text=True).stdout
print('Suche nach protocol_version / 0x0004 im Dienst:', t.strip().replace(str(A), 'A') or 'kein Treffer')
