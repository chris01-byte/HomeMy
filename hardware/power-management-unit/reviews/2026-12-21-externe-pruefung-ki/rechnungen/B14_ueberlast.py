#!/usr/bin/python3.12
"""B14: stationäre Temperatur im Band oberhalb 50 A, das keine Hardware-Schwelle abschaltet (Motion 57–64 A, Haupt 80 A), und Zeit bis dahin."""
import json
from B14_waerme_stationaer import *
if __name__ == '__main__':
    pl = Platte(G)
    for I in (57, 64.4):
        for h, Ta in (((5, 5), 40), ('frei', 40)):
            rechne('Überlast', I=I, h=h, Ta=Ta, pl=pl, rk=1e-4, kabel=True)
    # Zeitverlauf: von 50 A stationär (Fall 8) auf 64,4 A; ganze Platine, implizit, 1-mm-Zellen
