"""Programm der Ladestation auf dem Raspberry Pi Pico. Der Ablauf steht in ablauf.py, hier stehen nur die Anschlüsse."""
import gc
import sys
import time

import machine
from ablauf import PRUEFEN, Ablauf, Werte, licht
from ina228 import Ina228

netz, akku, relais = (machine.Pin(p, machine.Pin.OUT, value=0) for p in (14, 13, 12))
farben = [machine.PWM(machine.Pin(p), freq=1000, duty_u16=0) for p in (16, 17, 18)]
ERKENNUNG, NETZ_V, LADER_V = (machine.ADC(p) for p in (26, 27, 28))
TEILER_NETZ, TEILER_LADER = 11.0, 19.0                              # R19/R20 und R21/R22
FREI, HINTER_Q1_LEER = machine.Pin(11, machine.Pin.IN), machine.Pin(10, machine.Pin.IN)         # R36 und Q7
SPEISUNG = machine.Pin(15, machine.Pin.OUT, value=1)


def summe(eingang):
    """16 Messungen, nur mit ganzen Zahlen: So braucht es mittendrin keinen neuen Speicher."""
    n = 0
    for _ in range(16):
        n += eingang.read_u16()
    return n


def volt(n, teiler=1.0):
    return n / (16 * 65535) * Werte.adc_v * teiler


def speise(stark):
    """Stark: 3,3 V über R16, zusätzlich zu R15. Schwach: der Anschluss ist ein Eingang und stört nicht."""
    if stark:
        SPEISUNG.init(machine.Pin.OUT, value=1)
    else:
        SPEISUNG.init(machine.Pin.IN)


def paar():
    """Der Messpunkt mit starker und für 0,4 ms mit schwacher Speisung. Die Hardware merkt davon nichts, ihr Filter braucht 10 ms.

    Bliebe das Programm hier stehen, schaltete sie nach 3 bis 10 ms alles aus."""
    stark = summe(ERKENNUNG)
    zustand = machine.disable_irq()
    speise(False)
    time.sleep_us(200)
    schwach = summe(ERKENNUNG)
    speise(True)
    machine.enable_irq(zustand)
    return volt(stark), volt(schwach)


def laufen():
    ablauf, messmodul = Ablauf(), Ina228(machine.I2C(0, sda=machine.Pin(4), scl=machine.Pin(5), freq=400_000))
    wache, gemeldet, t, vorher, runde, zwei, frueh, war_stark = machine.WDT(timeout=2000), None, 0.0, time.ticks_ms(), 0, None, None, True
    speise(True)
    while True:
        jetzt = time.ticks_ms()
        t += time.ticks_diff(jetzt, vorher) / 1000                  # läuft auch nach 12 Tagen weiter, wenn ticks_ms von vorn beginnt
        vorher, runde = jetzt, (runde + 1) % 10
        strom, bplus = messmodul.lesen()
        r, s, ch = volt(summe(ERKENNUNG)), volt(summe(NETZ_V), TEILER_NETZ), volt(summe(LADER_V), TEILER_LADER)
        stark, netz_an, akku_an, relais_an = ablauf.schritt(t, r, s, ch, strom, bplus, zwei, not HINTER_Q1_LEER.value(), bool(FREI.value()), frueh)
        relais.value(relais_an)
        netz.value(netz_an)
        akku.value(akku_an)
        speise(stark)
        frueh = None
        if war_stark and not stark:                                 # so schnell folgt nur HomeMY, Metall in Flüssigkeit nicht
            time.sleep_us(300)
            frueh = volt(summe(ERKENNUNG))
        war_stark = stark
        for kanal, hell in zip(farben, licht(ablauf.zustand, t)):
            kanal.duty_u16(int(65535 * hell))
        meldung = ablauf.zustand, ablauf.grund, int(t)
        if meldung != gemeldet:                                     # einmal je Sekunde, für den Versuch auf dem Tisch
            gemeldet = meldung
            print('{:.1f} s; {}; {}; R {:.3f} V; Netz {:.1f} V; Lader {:.1f} V; Akku {} V; {} A; {} Grad; Minus {:.0f} mV'.format(
                t, ablauf.zustand, ablauf.grund or '-', r, s, ch, '?' if bplus is None else round(bplus, 2), '?' if strom is None else round(strom, 3),
                '?' if ablauf.temperatur is None else round(ablauf.temperatur, 1), 1000 * ablauf.minus))
        gc.collect()                                                # jetzt und nicht mitten in der Messung
        zwei = paar() if runde == 0 and ablauf.zustand != PRUEFEN and stark and ablauf.temperatur is not None else None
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
