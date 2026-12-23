#!/usr/bin/env python3
"""ZT4 zu T03-02: Update mit gleicher Versionsnummer, neues Programm stuerzt beim Start ab.
Unveraenderter Linux-Dienst (bridge.py) gegen die unveraenderte nachgebildete PMU des Projekts (pmu_sim, echter Kern). Der
Absturz ist nachgestellt, indem die Nachbildung direkt nach dem Neustart in das neue Programm hart beendet und neu gestartet
wird; ihre Startauswahl nimmt das unbestaetigte Programm dann wie der Bootloader zurueck."""
import os, shutil, struct, subprocess, sys, threading, time
from pathlib import Path
A = Path('A')
sys.dont_write_bytecode = True
sys.path.insert(0, str(A / 'kopie/ZT4/repo/src/homemy_pmu_service'))
from homemy_pmu_service.bridge import PmuBridge, UdpTransport
from homemy_pmu_service import protocol as P
SIM = A / 'kopie/ZT4/bau/sim/pmu_sim'
kopf = (A / 'kopie/ZT4/bau/esp32/pmu_esp32.bin').read_bytes()

def abbild(version):
    b = bytearray(kopf[:24000])
    b[48:80] = version.encode().ljust(32, b'\0')
    return bytes(b)

def sim_start(state):
    return subprocess.Popen(['stdbuf', '-oL', str(SIM), '--port', '47310', '--peer-port', '47311', '--state', str(state)],
                            stdout=subprocess.PIPE, text=True)

def lauf(version, absturz, zweites_mal=False, probe=False):
    state = A / 'kopie/ZT4/bau/simstate'
    if not zweites_mal:
        shutil.rmtree(state, ignore_errors=True)
    proc = [sim_start(state)]
    aus = []
    neu = threading.Event()

    def lesen(p):
        for z in p.stdout:
            aus.append(z.strip())
            if 'Neustart der PMU' in z:
                neu.set()
    threading.Thread(target=lesen, args=(proc[0],), daemon=True).start()
    time.sleep(0.4)
    b = PmuBridge(UdpTransport(47310, 47311), linux_state='SELF_TEST').start()
    time.sleep(0.8)
    b.param('SAVE_ALL')
    b.command('FAULT_ACKNOWLEDGE')

    def stoeren():
        neu.wait(60)
        time.sleep(0.05)
        proc[0].kill()                              # neues Programm stuerzt beim Start ab
        proc[0].wait()
        time.sleep(0.4)
        proc[0] = sim_start(state)                  # Bootloader: unbestaetigt -> altes Programm
        threading.Thread(target=lesen, args=(proc[0],), daemon=True).start()
    if absturz:
        threading.Thread(target=stoeren, daemon=True).start()
    if probe:                                        # Gegenvorschlag: vor UPDATE_CONFIRM den PMU-Zustand UPDATING (5) verlangen
        echt = b.command
        def command(name, *a, **k):
            if name == 'UPDATE_CONFIRM':
                time.sleep(0.4)
                if b.status['pmu_state'] != 5:
                    raise RuntimeError('neues Programm laeuft nicht (PMU-Zustand %s statt UPDATING)' % P.PMU_STATE[b.status['pmu_state']])
            return echt(name, *a, **k)
        b.command = command
    try:
        b.update_firmware(abbild(version), restart_timeout=6.0)
        erg = 'Erfolg'
    except Exception as e:
        erg = f'Fehler: {e}'
    time.sleep(0.5)
    laeuft = P.version_text(b.param('READ', 0x0001)['value'])
    print(f'  Datei traegt {version}, neues Programm stuerzt ab: {"ja" if absturz else "nein"} -> Dienst: {erg}')
    print(f'    Anzeige: {b.update_state["step"]!r} {b.update_state["message"]!r}; PMU meldet Version {laeuft}, Zustand {P.PMU_STATE[b.status["pmu_state"]]}')
    print('    Ereignisse 0x08xx:', [(e['name'], e['value']) for e in reversed(b.events) if e['code'] >> 8 == 8])
    print('    Nachbildung:', [z for z in aus if 'Start Version' in z or 'Neustart' in z])
    b.stop()
    proc[0].terminate()
    proc[0].wait()

print('Version im selbst gebauten Abbild (idf.py ohne Angabe):', P.version_text(P.image_version(kopf)))
lauf('0.1.0', False)
lauf('0.1.0', True)
lauf('0.1.1', True)
print('Gegenvorschlag nur im Dienst: vor UPDATE_CONFIRM muss die PMU den Zustand UPDATING melden')
lauf('0.1.0', False, probe=True)
lauf('0.1.0', True, probe=True)
