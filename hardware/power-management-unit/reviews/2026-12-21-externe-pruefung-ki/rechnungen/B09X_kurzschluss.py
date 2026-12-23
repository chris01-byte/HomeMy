#!/usr/bin/env python3
"""B09X: harter Kurzschluss am Ausgang von U3; Spannung an IN und OUT beim Abschalten, mit ngspice.
Werte: Quelle 42 V, 60 mOhm, 1,5 uH (Annahme); C408..C410 zusammen 5,55 uF bei 42 V (TDK-Kurve in index_nutzer.json: 1,95 uF bei 40 V, 1,5 uF bei 50 V je Teil);
D2 PTVS1-043C-H am Busanfang ab 48 V, 20 mOhm; Zuleitung 64 nH, 15 mOhm (B09X_induktivitaet: 62..66 nH im feinsten Netz);
letzte 9 mm Bahn 0,8 mm bis zu den IN-Anschlüssen 4,5 nH hinter dem Abzweig von C21; C21 selbst über 3 mm Bahn 0,2 mm und ein Via: 4 nH, 20 mOhm.
C21 GCM21BR72A104KA37: fest 67 nF (Wert bei 42 V laut Murata-DC-Bias); bei 60 V sind es nur noch 49 nF, die Spitzen sind also eher zu klein gerechnet.
U3: RON 31 mOhm, Sättigungsstrom als Parameter (im Datenblatt nicht angegeben), Abschaltung 1 us nach Überschreiten von 45 A (S. 7, 9), Fallzeit als Parameter.
OUT: C22 1 uF X7R 1210 mit 5 nH (0,2-mm-Bahn und ein Via auf der Masseseite), D405 PMEG10020ELR 0,55 V + 40 mOhm, 8 nH (11 mm, je zwei Vias).
Die Substratdiode im Baustein ist nicht enthalten (keine Angabe); Grenzwert OUT -0,3 V, IN 67 V bzw. 75 V für 10 ms bei 25 °C (S. 5)."""
import re, subprocess, sys, os
from pathlib import Path
H = Path(__file__).resolve().parent
def lauf(isat, tf, lout, cin='100n', kabelr=0.034):
    t0 = 1e-6                                     # Kurzschluss bei 1 us
    ltot = 64e-9 + 4.5e-9 + lout
    # Zeit bis 45 A aus einem ersten Lauf ohne Abschaltung
    def netz(toff):
        c = {'100n': '67n', '1u': '0.49u'}[cin]
        return """* B09X
Vq q 0 42
Rq q q1 0.06
Lq q1 b 1.5u ic=1
Cb b 0 5.55u ic=42
Btv b 0 I = v(b) > 48 ? (v(b)-48)/0.02 : 0
Lz b z1 64n ic=1
Rz z1 a 0.015
C1 c1 0 %s ic=42
Lc1 a c0 4n
Rc1 c0 c1 0.02
Lin a in 4.5n ic=1
Cin in 0 0.3n ic=42
Vg g 0 PWL(0 1 %.6g 1 %.6g 0 1 0)
Bf in x I = %g*v(g)*tanh((v(in)-v(out))/(0.031*%g*(v(g)+1e-3)))
Vi x out 0
Cp out 0 0.3n ic=42
Lco out o1 5n
C2 o1 0 0.7u ic=42
Ld d1 out 8n
Bd 0 d1 I = v(d1) < -0.55 ? (-0.55-v(d1))/0.04 : 0
Rk out k0 %g
Lk k0 k1 %g ic=1
S1 k1 0 s 0 sw
Vs s 0 PULSE(0 1 %g 10n 10n 1 2)
.model sw sw(vt=0.5 ron=5m roff=42)
.options reltol=1e-4 method=gear
.tran 0.5n 45u 0 1n uic
.control
run
let ifet = i(Vi)
meas tran imax MAX ifet
meas tran t45 WHEN ifet=45 RISE=1
meas tran vinmax MAX v(in) from=%g to=%g
meas tran voutmin MIN v(out) from=%g to=44u
meas tran vplat AVG v(out) from=%g to=%g
meas tran busmin MIN v(b)
meas tran ioff FIND ifet AT=%g
meas tran tneg TRIG v(out) VAL=-0.3 FALL=1 TARG v(out) VAL=-0.3 RISE=LAST
.endc
.end
""" % (c, toff, toff + tf, isat, isat, kabelr if lout > 2e-7 else 0.004, lout, t0, max(toff, 0), min(toff + 3e-6, 44e-6), max(toff, 0), toff + tf + 1e-6, toff + tf + 2e-6, max(toff - 5e-9, 1e-9))
    def run(toff):
        f = H / ('.B09X_%d.cir' % os.getpid()); f.write_text(netz(toff)); o = subprocess.run(['ngspice', '-b', str(f)], capture_output=True, text=True, timeout=120).stdout; f.unlink()
        return {m.group(1): float(m.group(2)) for m in re.finditer(r'^(\w+)\s+=\s+([-+\d.eE]+)', o, re.M)}, o
    r, o = run(50e-6)
    if 't45' not in r: return None
    toff = r['t45'] + 1e-6
    r2, o2 = run(toff); r2['toff'] = toff - t0; return r2
if __name__ == '__main__':
    for name, l in (('Kurzschluss am Stecker J9 (60 nH)', 60e-9), ('Kurzschluss am Ende von 1 m Kabel (750 nH)', 750e-9)):
        for cin in ('100n', '1u'):
            print('%s, Eingangskondensator %s' % (name, cin))
            for isat in (50., 80., 120.):
                z = []
                for tf in (100e-9, 200e-9, 400e-9):
                    r = lauf(isat, tf, l, cin)
                    z.append((r.get('vinmax', float('nan')), r.get('voutmin', float('nan')), r.get('vplat', float('nan')), r.get('ioff'), r['toff'], r.get('busmin'), r.get('tneg')))
                print('  I(sat) %3.0f A, ab nach %.2f us bei %5.1f A: IN max %5.0f / %5.0f / %5.0f V (Fallzeit 100/200/400 ns); OUT kurz %5.1f V, danach %.1f V, unter -0,3 V fuer %.0f us; Bus min %.0f V' %
                      (isat, z[0][4] * 1e6, z[0][3] or 0, z[0][0], z[1][0], z[2][0], z[1][1], z[1][2], (z[1][6] or 0) * 1e6, z[0][5] or 0), flush=True)
