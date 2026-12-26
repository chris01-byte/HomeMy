#!/usr/bin/env python3
"""B07X_einzelfehler_betrieb.py - Einzelfehler, die erst IM BETRIEB eintreten (Roboter ist ein, danach bleibt ein Netz fest auf 0 oder 1).

Der Einzelfehlerlauf des ersten Pruefers setzt jeden Fehler schon beim Anstecken des Akkus; ein Netz, mit dem der Roboter gar nicht erst
startet, erscheint dort als harmlos.  Hier: normal eingeschaltet, HOLD uebernommen, Startfenster abgelaufen, dann Fehler, dann je ein Reiz.
Reine Logik nach der Netzliste (eigene Nachbildung, ohne Zeitglieder): Funktion aus() liefert AON_WAKE_EN nach Abklingen aller Vorgaenge.
"""

def logik(fest, z):
    """z: Zustand (en, hold, grant, rn, flt_n, swr, u23, u55, wdo_n, permit, mflt, req, u27, chip_en).  Gibt neue Netzwerte zurueck."""
    n = {}
    def s(name, wert):
        n[name] = fest.get(name, int(bool(wert)))
        return n[name]
    for _ in range(12):
        rn = s('AON_RESET_N', z['rn'])
        eno = s('WAKE_EN_OD', z['en'])
        raw = s('WAKE_RAW_EN', eno)
        gr = s('STARTUP_GRANT', z['grant'])
        ho = s('ESP_MAIN_HOLD_AON', z['hold'])
        khor = s('KILL_HOLD_OR', gr or ho)
        swr = s('SW_RESET_N', z['swr'])
        wr = s('SW_RESET_ASSERTED', not swr)
        ck = s('SW_POWER_CLK', not wr)
        if not raw: z['u55'] = 0
        elif ck and not z['ck']: z['u55'] = 1
        z['ck'] = ck
        seen = s('SW_POWER_SEEN', z['u55'])
        br = s('SW_BROWNOUT', seen and wr)
        fn = s('MAIN_FAULT_N', z['flt_n'])
        fa = s('MAIN_FAULT_ASSERTED', not fn)
        any_ = s('MAIN_FAULT_ANY', fa or br)
        cen = s('MAIN_CAPTURE_EN', raw and rn)            # Maske laengst abgelaufen
        pre = s('MAIN_FAULT_SET_N', not (cen and any_))
        if not raw: z['u23'] = 0
        elif not pre: z['u23'] = 1
        lat = s('MAIN_FAULT_LATCHED', z['u23'])
        ok = s('MAIN_LATCH_OK', not z['u23'])
        kill = s('WAKE_KILL', khor and not lat)
        if not kill: z['en'] = 0                          # LTC2954: KILL low (> 30 us) gibt EN frei
        wake = s('AON_WAKE_EN', raw and ok and rn)
        lo = s('MOTION_LOCAL_OK', s('ESP_CHIP_EN', swr and z['chip_en']) and s('ESP_WDO_N', z['wdo_n']) and s('MOTION_PERMIT', z['permit']))
        fo = s('MOTION_FAULTS_OK', z['mflt'])
        cl = s('MOTION_CLEAR_N', lo and fo and wake)
        if not cl: z['u27'] = 0
        arm = s('MOTION_ARMED', z['u27'])
        s('MOTION_GATE_EN', s('ESP_MOTION_REQUEST', z['req']) and arm and wake and swr)
    return n


def ein():
    return dict(en=1, hold=1, grant=0, rn=1, flt_n=1, swr=1, u23=0, u55=1, ck=1, wdo_n=1, permit=1, mflt=1, req=1, u27=1, chip_en=1)


def pruefe(fest):
    r = {}
    z = ein(); n = logik(fest, z); r['bleibt ein'] = n['AON_WAKE_EN']; r['Gate'] = n['MOTION_GATE_EN']
    z = ein(); logik(fest, z); z['hold'] = 0; z['req'] = 0; r['HOLD loesen'] = not logik(fest, z)['AON_WAKE_EN']
    z = ein(); logik(fest, z); z['en'] = 0; r['langer Druck'] = not logik(fest, z)['AON_WAKE_EN']
    z = ein(); logik(fest, z); z['flt_n'] = 0; logik(fest, z); z['flt_n'] = 1; r['Hauptfehler'] = not logik(fest, z)['AON_WAKE_EN']
    z = ein(); logik(fest, z); z['swr'] = 0; z['hold'] = 0; z['req'] = 0; r['3,3-V-Einbruch'] = not logik(fest, z)['AON_WAKE_EN']
    for name, feld in (('Watchdog', 'wdo_n'), ('J22', 'permit'), ('Motion-Fehler', 'mflt')):
        z = ein(); logik(fest, z); z[feld] = 0; r[name] = not logik(fest, z)['MOTION_GATE_EN']
    return r


NETZE = ('WAKE_EN_OD WAKE_RAW_EN STARTUP_GRANT ESP_MAIN_HOLD_AON KILL_HOLD_OR WAKE_KILL MAIN_CAPTURE_EN MAIN_FAULT_N MAIN_FAULT_ASSERTED MAIN_FAULT_ANY '
         'MAIN_FAULT_SET_N MAIN_FAULT_LATCHED MAIN_LATCH_OK SW_RESET_N SW_RESET_ASSERTED SW_POWER_CLK SW_POWER_SEEN SW_BROWNOUT AON_RESET_N AON_WAKE_EN '
         'ESP_CHIP_EN ESP_WDO_N MOTION_PERMIT MOTION_LOCAL_OK MOTION_FAULTS_OK MOTION_CLEAR_N MOTION_ARMED ESP_MOTION_REQUEST MOTION_GATE_EN').split()

print(__doc__)
print('fehlerfrei:', pruefe({}))
print()
print('%-20s %-4s | %s' % ('Netz', 'fest', 'im Betrieb unwirksam werdende Funktionen (Roboter laeuft zunaechst unveraendert weiter)'))
for netz in NETZE:
    for w in (0, 1):
        r = pruefe({netz: w})
        if not r['bleibt ein']:
            continue                                       # schaltet sofort ab: faellt auf
        aus = [k for k in ('HOLD loesen', 'langer Druck', 'Hauptfehler', '3,3-V-Einbruch') if not r[k]]
        mot = [k for k in ('Watchdog', 'J22', 'Motion-Fehler') if not r[k]] if r['Gate'] else []
        if aus or mot:
            print('%-20s %-4d | Abschalten: %-55s Motion: %s' % (netz, w, ', '.join(aus) or '-', ', '.join(mot) or '-'))
