#!/usr/bin/env python3
"""Eigene Entwurfsregeln von A5: die Regeln von A4, ergänzt um die Netze des Schalters für Räder und Lift. Keine Regel ist schwächer.

Aufruf wie a4_hv_regel.py: text | eintragen <kicad-ordner> | fuellen <kicad-ordner>

Neu: 42-V-Abstände für alle Netze des neuen Zweigs, Breiten und Vias der Leistungsklasse PWR_MOTION für DRIVE_BUS_P und
DRIVE_SENSED_P, 0,5 mm zwischen der Freigabe des neuen Schalters und dauernd hohen Leitungen, und die benannte Ausnahme für die
Anschlüsse von U601 (gleiches Gehäuse wie U2, Raster 0,5 mm). U602 steht neben U54 in dessen Ausnahme (gleiches Gehäuse).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', 'rev-a4-layout-280x260', 'werkzeuge')))
import a4_hv_regel as R4  # noqa: E402

NEUE_NETZE = ['DRIVE_BUS_P', 'DRIVE_SENSED_P', 'DRIVE_KELVIN_P', 'DRIVE_KELVIN_N', 'DRIVE_CSP_F', 'DRIVE_CSN_F', 'DRIVE_CS_P', 'DRIVE_ISCP',
              'DRIVE_VS', 'DRIVE_BST', 'DRIVE_PU', 'DRIVE_GATE_DRIVE', 'Q601_G']
if 'DRIVE_BUS_P' not in R4.HV_NETZE:
    R4.HV_NETZE = sorted(R4.HV_NETZE + NEUE_NETZE)
    R4.AUSNAHME_ICS = {**R4.AUSNAHME_ICS, 'U601': 'TPS48111, VSSOP-19, Raster 0,5 mm'}
    R4.FREIGABE = (*R4.FREIGABE, 'DRIVE_GATE_EN', 'DRIVE_INP')
    R4.LEISTUNGSNETZE = {**R4.LEISTUNGSNETZE, 'DRIVE_BUS_P': 'PWR_MOTION', 'DRIVE_SENSED_P': 'PWR_MOTION'}
HV_NETZE = R4.HV_NETZE
_text_a4 = R4.regeltext


def regeltext():
    """Regeln von A4 mit U602 neben U54: gleiches Gehäuse, gleiches Raster, Freigabe und 3,3 V auf benachbarten Lötflächen."""
    t = _text_a4()
    for alt, neu in (("!B.memberOfFootprint('U54')", "!B.memberOfFootprint('U54') && !B.memberOfFootprint('U602')"),
                     ('nur die Lötflächen von U54 untereinander', 'nur die Lötflächen von U54 und von U602 untereinander')):
        if t.count(alt) != 1:
            raise SystemExit(f'Regeltext von A4 hat sich geändert: {alt}')
        t = t.replace(alt, neu)
    return t


R4.regeltext = regeltext

if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'text':
        print(regeltext())
    elif len(sys.argv) >= 3 and sys.argv[1] == 'eintragen':
        R4.eintragen(sys.argv[2])
        print('Regeln eingetragen')
    elif len(sys.argv) >= 3 and sys.argv[1] == 'fuellen':
        n, o = R4.A3.fuellen(sys.argv[2])
        print(f'Flächen neu gefüllt und gespeichert; DRC dabei: {n} Meldungen, {o} offen')
    else:
        sys.exit(__doc__)
