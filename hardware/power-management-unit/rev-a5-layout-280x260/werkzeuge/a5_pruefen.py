#!/usr/bin/env python3
"""Prüfungen der Leiterplatte A5: gleicher Umfang wie a4_pruefen.py (ERC, DRC mit neuer Füllung und Schaltplanabgleich, DRC mit
gespeicherter Füllung, einheitliches Schriftfeld), nur für den Ordner A5.

Aufruf:  python3 a5_pruefen.py [--kicad <ordner>] [--bericht <name>]
Rückgabewert 0 nur, wenn alle Läufe vollständig und ohne Meldung sind.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', 'rev-a4-layout-280x260', 'werkzeuge')))
import a4_pruefen as Q  # noqa: E402

Q.A4 = os.path.abspath(os.path.join(HERE, '..'))      # Vorgabe für Projekt und Berichte

if __name__ == '__main__':
    Q.main()
