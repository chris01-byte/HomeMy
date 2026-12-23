#!/usr/bin/env python3
"""ZT4 zu N28-04: unveraenderte Sendeschleife des Linux-Dienstes (bridge.py, PmuBridge._tx_loop und SocketCanTransport.send) an einer
nachgebildeten CAN-Schnittstelle, mit kuenstlicher Uhr (kein Einfluss der Rechnerlast).
Regeln der Nachbildung (Linux SocketCAN): die Sendeschlange fasst C Rahmen (txqueuelen, Vorgabe 10, dazu der Puffer in Treiber und
Adapter); ist sie voll, liefert send() sofort ENOBUFS (105). Quittiert niemand auf dem Bus, laeuft sie nicht ab.
Teilen sich die Gelenke dieselbe Schnittstelle (COM-001: 12 Gelenke, 100 Hz; Entscheidung 2026-09-10: ein isolierter USB-CAN-Adapter),
fuellen auch ihre 12 Rahmen je 10 ms die Schlange. Ausgewertet: Anteil der Phasenlagen, in denen das Lebenszeichen danach fuer immer fehlt."""
import errno, struct, sys, types
A = 'A'
sys.dont_write_bytecode = True
sys.path.insert(0, A + '/kopie/ZT4/repo/src/homemy_pmu_service')
from homemy_pmu_service import bridge as B

class Ende(Exception): pass
class Uhr:
    t, ende = 0.0, 9e9
    def monotonic(self): return self.t
    def time(self): return 1.7e9 + self.t
    def sleep(self, s):
        self.t += s + 0.0003
        if self.t > self.ende: raise Ende
class Bus:
    RAHMEN = 160e-6
    def __init__(self, uhr, cap, gelenke, a, e): self.u, self.cap, self.g, self.a, self.e = uhr, cap, gelenke, a, e; self.q, self.t, self.n, self.hb = 0.0, 0.0, 0, []
    def bis(self, t):                                   # Schlange bis zur Zeit t fortschreiben; Gelenke senden alle 10 ms einen Stoss
        while True:
            nj = (self.n + 1) * 0.010 if self.g else 9e9
            s = min(t, nj)
            von, zu = self.t, s
            frei = max(0.0, zu - von) - max(0.0, min(zu, self.e) - max(von, self.a))   # Zeit mit Quittung
            je = self.RAHMEN * (2 if self.g else 1)     # Antwort der Gelenke belegt den Bus ebenso lange
            self.q = max(0.0, self.q - frei / je)
            self.t = s
            if nj > t: return
            self.n += 1
            self.q = min(self.cap, self.q + 12)
    def send(self, f):
        self.bis(self.u.t)
        if self.q > self.cap - 1: raise OSError(errno.ENOBUFS, 'No buffer space available')
        self.q += 1
        if struct.unpack_from('<I', f)[0] == 0x301: self.hb.append(self.u.t)

def lauf(cap, gelenke, dauer, phase):
    u = Uhr(); a = 5.0 + phase; u.ende = a + dauer + 20.0
    bus = Bus(u, cap, gelenke, a, a + dauer)
    t = B.SocketCanTransport.__new__(B.SocketCanTransport); t.s = bus
    b = B.PmuBridge.__new__(B.PmuBridge)
    b.t, b.running, b.send_heartbeat, b.hb_counter, b.linux_source, b.linux_state, b.hb_flags = t, True, True, 0, 'fixed', 3, 3
    import threading; b.lock = threading.Lock()
    alt = B.time; B.time = u
    try: b._tx_loop()
    except Ende: err = None
    except OSError as e: err = e
    finally: B.time = alt
    return err is not None and err.errno == errno.ENOBUFS, (bus.hb[-1] if bus.hb else 0)

for g in (False, True):
    print('Gelenke auf derselben Schnittstelle (12 Rahmen je 10 ms):' if g else 'nur der PMU-Dienst auf der Schnittstelle:')
    for cap in (11, 20, 26, 1010):
        z = []
        for d in (0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 0.8, 1.0, 1.5, 2.0, 2.5):
            n = sum(lauf(cap, g, d, k * 0.0101)[0] for k in range(100))
            z.append(f'{d*1000:.0f} ms {n} %')
        print(f'  Schlange {cap:4d} Rahmen: Lebenszeichen endgueltig tot nach Unterbrechung von ' + ', '.join(z))
