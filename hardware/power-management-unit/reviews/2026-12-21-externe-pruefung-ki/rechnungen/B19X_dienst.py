#!/usr/bin/env python3
"""B19X (Gegenprüfung B19): Prüfstand-Anleitung Stufe B gegen den nachgereichten Linux-Dienst (src/homemy_pmu_service) und den unveränderten
Firmware-Kern (firmware/pmu-esp32/sim, nachgebildete PMU).  Eigene Kopie unter kopie/B19X; eigene UDP-Ports; Zustand in kopie/B19X/state_*.
Frage 1: Läuft der in der Anleitung genannte Aufruf ohne vorher gesetztes Passwort?
Frage 2: Was sendet das Lebenszeichen am echten Bus (--can, ohne --linux-state)?  Nimmt die PMU damit das Update aus Schritt B16 an?
Frage 3: Funktioniert der Aufruf aus Schritt B17 (update --no-confirm) und die Rücknahme nach 30 s?"""
import hashlib, os, shutil, signal, struct, subprocess, sys, time
from pathlib import Path
sys.dont_write_bytecode = True
A = Path('A')
K = A / 'kopie/B19X'
SVC = K / 'repo/src/homemy_pmu_service'
sys.path.insert(0, str(SVC))
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
from homemy_pmu_service import bridge as BR, protocol as P, __main__ as M

def abbild(version, n=30000):
    b = bytearray(os.urandom(n)); b[0] = 0xE9
    b[32:36] = struct.pack('<I', 0xABCD5432)
    b[48:80] = version.encode().ljust(32, b'\0')
    return bytes(b)

def sim(name, port):
    st = K / ('state_' + name)
    shutil.rmtree(st, ignore_errors=True)
    return subprocess.Popen([str(K / 'build_sim/pmu_sim'), '--port', str(port), '--peer-port', str(port + 1), '--state', str(st)], stdout=open(K / (name + '.log'), 'w'), stderr=subprocess.STDOUT)

print('1) Aufruf aus der Anleitung ohne Passwortdatei')
env = dict(os.environ, XDG_CONFIG_HOME=str(K / 'leer'), HOME=str(K / 'leer'), PYTHONDONTWRITEBYTECODE='1')
r = subprocess.run([sys.executable, '-m', 'homemy_pmu_service', '--can', 'can0'], cwd=SVC, env=env, capture_output=True, text=True, timeout=20)
print('   Rückgabewert', r.returncode, '| Ausgabe:', (r.stdout + r.stderr).strip()[:300])

print('2) Quelle des Linux-Zustands, wie __main__.main sie bildet')
def quelle(sim_, linux_state, linux_source, sock):
    return linux_source or ("fixed" if sim_ or linux_state or not sock else "api")
for t, a in {'--can can0, XDG_RUNTIME_DIR vorhanden (üblicher Linux-PC)': (False, None, None, '/run/user/1000/homemy-pmu.sock'),
             '--can can0, kein Laufzeitordner': (False, None, None, ''), '--can can0 --linux-state SELF_TEST': (False, 'SELF_TEST', None, '/run/user/1000/homemy-pmu.sock')}.items():
    print('   %-62s -> %s' % (t, quelle(*a)))

def lauf(name, port, source, state):
    p = sim(name, port)
    time.sleep(0.5)
    b = BR.PmuBridge(BR.UdpTransport(port, port + 1), linux_state=state, linux_source=source).start()
    time.sleep(1.5)
    z, f = b._heartbeat_content()
    print('   %s: Lebenszeichen Zustand %s, Kennzeichen 0x%02X (%s)' % (name, P.LIFECYCLE[z], f, ', '.join(k for k, v in P.HB_FLAGS.items() if f & v) or 'keine'))
    s = b.param('SAVE_ALL'); q = b.command('FAULT_ACKNOWLEDGE', b'\0\0')
    time.sleep(0.5)
    st = b.status
    print('      nach Speichern (%s) und Quittieren (%s): PMU %s, LED %s, Antriebe %s, Sperrgründe %s' % (s['status_text'], q['result_text'], st['pmu_state'], P.LIFECYCLE_DE[st['led_state']], P.MOTION_STATE_DE[st['motion_state']], st.get('inhibit')))
    try:
        b.update_firmware(abbild('0.1.1'), None)
        print('      B16 Update 0.1.1:', b.update_state['step'], '|', b.update_state['message'])
    except Exception as e:
        print('      B16 Update 0.1.1 FEHLGESCHLAGEN:', type(e).__name__, e, '| Anzeige der Seite: „Update 0.1.1 fehlgeschlagen. %s“' % b.update_state['message'])
    b.stop(); p.send_signal(signal.SIGTERM); p.wait()

print('3) Schritt B16 mit dem Firmware-Kern')
lauf('api_wie_can0', 47610, 'api', 'SELF_TEST')
lauf('fixed_SELF_TEST', 47620, 'fixed', 'SELF_TEST')
