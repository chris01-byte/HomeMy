#!/usr/bin/python3
"""Masseführung und Kupferinseln der Leistungsnetze von A5: a4_masse.py mit den Teilen und Netzen des neuen Schalters.

Aufruf:  /usr/bin/python3 a5_masse.py [--kicad <ordner>] [--bericht <name>]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', 'rev-a4-layout-280x260', 'werkzeuge')))
import a4_masse as M  # noqa: E402

M.A4 = os.path.abspath(os.path.join(HERE, '..'))
M.NETZE = [*M.NETZE, 'DRIVE_BUS_P', 'DRIVE_SENSED_P']
M.LAST = [*M.LAST, 'RSH3', 'Q601', 'D601', 'C601', 'C602', 'C603', 'C604']
M.ERLAUBT = {**M.ERLAUBT, 'U601': 'Steuerbaustein des Schalters für Räder und Lift'}

if __name__ == '__main__':
    M.main()
