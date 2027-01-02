"""Programm der Ladestation auf dem Raspberry Pi Pico. Der Ablauf steht in ablauf.py, hier stehen nur die Anschlüsse."""
import sys
import time

import machine
from ablauf import Ablauf, Werte, licht
from ina228 import Ina228

netz, akku, relais = (machine.Pin(p, machine.Pin.OUT, value=0) for p in (14, 13, 12))
farben = [machine.PWM(machine.Pin(p), freq=1000, duty_u16=0) for p in (16, 17, 18)]
ERKENNUNG, NETZ_V, LADER_V = (machine.ADC(p) for p in (26, 27, 28))
TEILER_NETZ, TEILER_LADER = 11.0, 19.0                              # R19/R20 und R21/R22


def volt(eingang, teiler=1.0, mal=16):
    return sum(eingang.read_u16() for _ in range(mal)) / mal / 65535 * Werte.speisung * teiler


def speise(stark):
    """Stark: 3,3 V über R16, zusätzlich zu R15. Schwach: der Anschluss ist ein Eingang und stört nicht."""
    if stark:
        machine.Pin(15, machine.Pin.OUT, value=1)
    else:
        machine.Pin(15, machine.Pin.IN)


def laufen():
    ablauf, messmodul = Ablauf(), Ina228(machine.I2C(0, sda=machine.Pin(4), scl=machine.Pin(5), freq=400_000))
    wache, gemeldet, t, vorher = machine.WDT(timeout=2000), None, 0.0, time.ticks_ms()
    speise(True)
    while True:
        jetzt = time.ticks_ms()
        t += time.ticks_diff(jetzt, vorher) / 1000                  # läuft auch nach 12 Tagen weiter, wenn ticks_ms von vorn beginnt
        vorher = jetzt
        strom, bplus = messmodul.lesen()
        r, s, ch = volt(ERKENNUNG), volt(NETZ_V, TEILER_NETZ), volt(LADER_V, TEILER_LADER)
        stark, netz_an, akku_an, relais_an = ablauf.schritt(t, r, s, ch, strom, bplus)
        relais.value(relais_an)
        netz.value(netz_an)
        akku.value(akku_an)
        speise(stark)
        for kanal, hell in zip(farben, licht(ablauf.zustand, t)):
            kanal.duty_u16(int(65535 * hell))
        meldung = ablauf.zustand, ablauf.grund, int(t)
        if meldung != gemeldet:                                     # einmal je Sekunde, für den Versuch auf dem Tisch
            gemeldet = meldung
            print('{:.1f} s; {}; {}; R {:.3f} V; Netz {:.1f} V; Lader {:.1f} V; Akku {} V; {} A; {} Grad'.format(
                t, ablauf.zustand, ablauf.grund or '-', r, s, ch, '?' if bplus is None else round(bplus, 2), '?' if strom is None else round(strom, 3),
                '?' if ablauf.temperatur is None else round(ablauf.temperatur, 1)))
        wache.feed()
        time.sleep_ms(max(0, 10 - time.ticks_diff(time.ticks_ms(), jetzt)))


try:
    laufen()
except Exception as fehler:                                         # erst ausschalten, dann neu beginnen
    netz.value(0)
    akku.value(0)
    time.sleep_ms(30)
    relais.value(0)
    sys.print_exception(fehler)
    time.sleep(1)
    machine.reset()
