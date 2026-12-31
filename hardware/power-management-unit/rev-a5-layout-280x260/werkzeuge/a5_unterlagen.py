#!/usr/bin/python3
"""Unterlagen zur Platine A5: die Skripte von A4 mit den Namen, Teilen und Messpunkten von A5. Setzt keine Freigabe.

Aufruf:  /usr/bin/python3 a5_unterlagen.py <teil> [weitere Angaben]

  fertigung [--paket]    Gerber, Bohrdaten, IPC-Netzliste, Stückliste, Bestückungsdaten, Bestelltexte -> ../manufacturing
  zeichnung              Bestückungs- und Montagezeichnung (PDF, 1:1 auf A3)                         -> ../manufacturing
  lochbild               Lochbild für den Träger                                                    -> ../mechanik
  messliste [--pruefen]  MESSLISTE.md aus Schaltplan und Platine; --pruefen schreibt nichts und vergleicht auch die Anleitungen

Jede Ersetzung muss im Skript von A4 genau so oft vorkommen wie angegeben, sonst bricht das Programm ab. Fertigungsdaten nur nach
bestandener Prüfung (last_check in release-status.json); danach die Gegenprüfung mit a3_gerber_gegenpruefung.py.
"""
import os
import sys
import types

A5W = os.path.dirname(os.path.abspath(__file__))
A4W = os.path.abspath(os.path.join(A5W, '..', '..', 'rev-a4-layout-280x260', 'werkzeuge'))
sys.path.insert(0, A4W)


def lade(name, *ersetzen):
    t = open(os.path.join(A4W, name + '.py'), encoding='utf-8').read()
    for a, b, n in ersetzen:
        if t.count(a) != n:
            raise SystemExit(f'{name}: „{a[:60]}“ kommt {t.count(a)}-mal vor statt {n}-mal')
        t = t.replace(a, b)
    m = types.ModuleType(name)
    m.__file__ = os.path.join(A5W, name + '.py')              # daraus leiten die Skripte den Ordner der Platine ab
    exec(compile(t, name + '.py', 'exec'), m.__dict__)
    return m


def fertigung():
    m = lade('a4_fertigung', ("NAME = 'HomeMy_PMU_A4'", "NAME = 'HomeMy_PMU_A5'", 1), ('HomeMy PMU Rev A4', 'HomeMy PMU Rev A5', 2), ('A4_STUECKLISTE_PLATINE.csv', 'A5_STUECKLISTE_PLATINE.csv', 2),
             ('ZEIT = (2026, 12, 23, 0, 0, 0)', 'ZEIT = (2026, 12, 31, 0, 0, 0)', 1), ('U24, U27, U30 and U55 by', 'U24, U27, U30, U55 and U601 by', 1),
             ('- RSH1, RSH2: narrow sense pads towards the top edge, marking readable from the top edge downwards.',
              '- RSH1, RSH2: narrow sense pads towards the top edge, marking readable from the top edge downwards. RSH3: narrow sense pads towards the right edge.', 1),
             ('D509, J16, J17, J24, Q40, RSH1, RSH2 and Q1-Q10\n', 'D509, D601, J16, J17, J24, Q40, RSH1 to RSH3, Q601 and Q1-Q10\n', 1),
             ('0.15 mm for Q1-Q10, Q40, D1, D2, D501, D502, RSH1, RSH2;', '0.15 mm for Q1-Q10, Q40, Q601, D1, D2, D501, D502, RSH1 to RSH3;', 1), ('at U2, U3, U4, U11 and the VSSOP-8', 'at U2, U3, U4, U11, U601 and the VSSOP-8', 1),
             ('split on purpose (Q1-Q10, Q40, U1,', 'split on purpose (Q1-Q10, Q40, Q601, U1,', 1), ('- X-ray of Q1-Q10, Q40, U1,', '- X-ray of Q1-Q10, Q40, Q601, U1,', 1),
             ('measure R26, R31, C5, C12 and R300 to R332', 'measure R26, R31, C5, C12, R610, R611, C613 and R300 to R332', 1), ('the TVS diodes D60, D61 and', 'the TVS diodes D60, D61, D601 and', 1),
             ('D60 and D61 (SMCJ43A)', 'D60, D61 and D601 (SMCJ43A)', 1))
    m.main()


def zeichnung():
    m = lade('a4_zeichnung', ('HomeMy PMU Rev A4, Oberseite', 'HomeMy PMU Rev A5, Oberseite', 1), ('A4_BESTUECKUNGSZEICHNUNG.pdf', 'A5_BESTUECKUNGSZEICHNUNG.pdf', 1),
             ("open(os.path.join(HERE, 'a4_schritt5_aufdruck.py')", f'open({os.path.join(A4W, "a4_schritt5_aufdruck.py")!r}', 1),
             ('schmale Messflächen nach oben, Aufdruck von oben nach unten lesbar.', 'schmale Messflächen nach oben, Aufdruck von oben nach unten lesbar. RSH3: schmale Messflächen nach rechts.', 1))
    m.main()


def lochbild():
    lade('a4_lochbild', ('PMU Rev A4, Ansicht von oben', 'PMU Rev A5, Ansicht von oben', 1))


def messliste():
    m = lade('a4_messliste', ('# Messliste Rev A4', '# Messliste Rev A5', 1), ('werkzeuge/a4_messliste.py` aus', 'werkzeuge/a5_unterlagen.py messliste` aus', 1), ('Bauteilwerten von A4 und', 'Bauteilwerten von A5 und', 2),
             ("'2026-12-24-a4-messliste.json'", "'2026-12-31-a5-130w-messliste.json'", 1), ('homemy.pmu.a4-messliste.v1', 'homemy.pmu.a5-messliste.v1', 1),
             ("    return [\n        (h, 'Unterspannung aus (fallend)'", "    zweig = [\n        (z, 'Unterspannung aus (fallend)', band(1.110, 1.137, 'R614', 'R615', (-1e-7, 1e-7)), 'Treiber `U601`; darunter ist der Zweig aus'),\n"
              "        (z, 'Überstrom', '14,6 bis 16,3 A', 'nach 10 bis 23 ms; bleibt aus, bis die Anforderung einmal weg war'),\n        (z, 'Kurzschluss', '22 bis 29 A', 'höchstens 1,6 µs'),\n"
              "        (z, 'bereit nach dem Motion-Bus', '0,3 bis 0,6 s', 'Bootstrap an `C608`'),\n        (z, 'Rampe des Zweigs auf 36 V', '20 bis 35 ms', 'nach der Anforderung; Lift-Wandler bis 4,7 mF'),\n"
              "        (z, 'Entladung des offenen Zweigs', 'Zeitkonstante 10,4 kΩ mal Kapazität', 'ohne Verbraucher; 1 mF: 9 s bis 15 V'),\n    ]\n    return zweig + [\n        (h, 'Unterspannung aus (fallend)'", 1),
             ('kurze Spitzen bis rund 6,2 bis 7,2 A', 'kurze Spitzen bis rund 10,8 bis 12,5 A', 1),
             ("    h, m, b, e, d, w = 'Hauptschalter',", "    z = 'Räder und Lift'\n    h, m, b, e, d, w = 'Hauptschalter',", 1))
    i = [k for k, *_ in m.KONTAKTE].index('TP46') + 1
    m.ANNAHME['R40'] = '3K09 1%'
    m.KONTAKTE[i:i] = [
        ('TP47', 'DRIVE_BUS_P', 'Spannung an Rädern und Lift', 'an 42 V'),
        ('TP48', 'DRIVE_GATE_EN', 'Freigabe des Schalters für Räder und Lift (high = ein)', ''),
        ('TP49', 'DRIVE_FLT_N', 'Fehler dieses Schalters (low = Fehler)', '')]
    m.KONTAKTE += [
        ('R605.1', 'DRIVE_GATE_DRIVE', 'Gate `Q601`', 'gegen `TP47`; Draht mit 10 kΩ'),
        ('C608.2', 'DRIVE_BUS_P', 'Bezug des Treibers `U601`', 'nur über angelöteten Draht; beim Kurzschlussversuch hier messen, nicht an `TP47`'),
        ('C612.1', 'DRIVE_CS_P', 'Strommessung `U601`, Überstrom', ''), ('C612.2', 'DRIVE_CSN_F', 'Bezug dazu', ''),
        ('C613.1', 'DRIVE_ISCP', 'Strommessung `U601`, Kurzschluss', ''), ('C613.2', 'DRIVE_CSN_F', 'Bezug dazu', '')]
    kurz = m.WIDERSTAND[0][1]
    kurz.insert([z[1] for z in kurz].index('TP10') + 1, ('m', 'TP47', 'TP15', 'Räder und Lift, `J7` und `J8` abgezogen', 5e3))
    m.WIDERSTAND.insert([t for t, _ in m.WIDERSTAND].index('Elektronische Sicherungen `U3`, `U4`'), ('Schalter für Räder und Lift `U601`, `U602`', [
        ('g', 'C612.1', 'TP10', 'Messwiderstand Überstrom', 0), ('g', 'C613.1', 'TP10', 'Messwiderstand Kurzschluss', 0), ('g', 'R607.2', 'TP10', 'Filter', 0), ('g', 'R608.2', 'TP10', 'Filter', 0), ('g', 'R602.2', 'TP10', 'Versorgung `U601`', 0),
        ('g', 'R611.1', 'TP15', 'Überstromschwelle', 0), ('g', 'R612.1', 'TP15', 'Zeitglied; 2 s warten', 0), ('g', 'R613.1', 'TP15', 'Strommonitor', 0), ('g', 'R615.1', 'TP15', 'Unterspannung', 0),
        ('g', 'R604.1', 'TP15', 'Rampenglied', 0), ('n', 'R603.1', 'R603.2', 'Rampenwiderstand', 0), ('n', 'R605.2', 'TP47', 'Gate `Q601`', 0), ('g', 'R618.2', 'TP49', 'Meldeleitung', 0),
        ('g', 'R624.1', 'TP16', 'Spannungsteiler', 0), ('l', 'TP48', 'TP16', '`DRIVE_GATE_EN`', 0), ('l', 'R617.1', 'TP48', 'Eingang von `U601`', 0), ('l', 'R619.1', 'TP16', '`ESP_DRIVE_REQUEST`', 0),
        ('l', 'R628.1', 'TP41', 'Freigabespeicher zu `U602`', 0), ('l', 'R629.1', 'TP42', 'Stopp-Schleife zu `U602`', 0), ('l', 'TP49', 'TP14', 'Pull-up', 0), ('l', 'R625.1', 'TP16', '`DRIVE_BUS_ADC`', 0)]))
    m.WIDERSTAND[-1][1].extend([('o', 'C608.1', 'TP47', 'Bootstrap-Kondensator `U601`', 1e5), ('o', 'C608.1', 'R603.2', 'Bootstrap gegen Gate `Q601`', 1e5)])
    m.DIODEN += [('TP47', 'TP10', '0,3 bis 0,6 V', '`Q601`, umgekehrt offen; 0 V in beiden Richtungen heißt durchlegiert'),
                 ('TP15', 'TP47', '0,3 bis 0,7 V', '`D601`; umgekehrt kein Durchgang')]
    m.ANNAHME.update({'R610': '2K74', 'R611': '39K7', 'R612': '100K', 'C614': '1uF', 'R603': '100K', 'C609': '47nF', 'C608': '4.7uF', 'R605': '33R', 'R601': '22.0k', 'R631': '22.0k'})
    sys.exit(m.main())


if __name__ == '__main__':
    teile = dict(fertigung=fertigung, zeichnung=zeichnung, lochbild=lochbild, messliste=messliste)
    if len(sys.argv) < 2 or sys.argv[1] not in teile:
        sys.exit(__doc__)
    teile[sys.argv.pop(1)]()
