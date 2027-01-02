"""Programm der Ladestation auf dem Raspberry Pi Pico. Der Ablauf steht in ablauf.py, hier stehen nur die Anschlüsse.

In den ersten drei Sekunden nach dem Einschalten hält Strg-C das Programm an. Danach nicht mehr: Dann setzt der Wachhund den Pico zurück.
"""
import gc
import sys
import time

import machine
from ablauf import ERKANNT, LEER, PRUEFEN, Ablauf, Werte, licht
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
    """Der Messpunkt mit starker und für 0,5 ms mit schwacher Speisung. Die Hardware merkt davon nichts, C11 überbrückt mindestens 5 ms.

    Bliebe das Programm hier stehen, schaltete sie danach alles aus."""
    stark = summe(ERKENNUNG)
    zustand = machine.disable_irq()
    speise(False)
    time.sleep_us(200)
    schwach = summe(ERKENNUNG)
    speise(True)
    machine.enable_irq(zustand)
    return volt(stark), volt(schwach)


def abgebrochen(neu=None):
    """So oft ging dem Pico selbst beim Einschalten von Netz + der Strom aus. Im Flash, sonst vergäße er es dabei.

    Bei einem Kurzschluss schaltet das Netzteil ganz ab und beginnt neu (Hiccup). Wie lange das dauert, steht nicht im Datenblatt."""
    try:
        if neu is None:
            with open('abgebrochen') as datei:
                return int(datei.read())
        with open('abgebrochen', 'w') as datei:
            datei.write(str(neu))
    except (OSError, ValueError):
        pass
    return 0


def merken(anzahl, wache):
    """Schreibt den Zähler. Das kann 0,5 s dauern, für den Ablauf vergeht dabei keine Zeit: gibt den neuen Anfang der Uhr zurück."""
    wache.feed()
    abgebrochen(anzahl)
    wache.feed()
    return time.ticks_ms()


def laufen():
    ablauf, messmodul = Ablauf(abgebrochen=abgebrochen()), Ina228(machine.I2C(0, sda=machine.Pin(4), scl=machine.Pin(5), freq=400_000))
    wache, gemeldet, t, vorher, runde, zwei, frueh, war_stark = machine.WDT(timeout=2000), None, 0, time.ticks_ms(), 0, None, None, True
    erprobt = False                                                 # seit dem ersten Einschalten einer Prüfung bis zu ihrem Ende
    speise(True)
    while True:
        jetzt = time.ticks_ms()
        t += time.ticks_diff(jetzt, vorher)                         # ganze ms; läuft auch nach 12 Tagen weiter, wenn ticks_ms von vorn beginnt
        vorher, runde = jetzt, (runde + 1) % 10
        strom, bplus = messmodul.lesen()
        r, s, ch = volt(summe(ERKENNUNG)), volt(summe(NETZ_V), TEILER_NETZ), volt(summe(LADER_V), TEILER_LADER)
        stark, netz_an, akku_an, relais_an = ablauf.schritt(t, r, s, ch, strom, bplus, zwei, not HINTER_Q1_LEER.value(), bool(FREI.value()), frueh)
        beginnt = ablauf.zustand == PRUEFEN and ablauf.teil >= ERKANNT
        if beginnt and not erprobt:
            vorher = merken(ablauf.ausfaelle + 1, wache)            # vor dem Einschalten
        relais.value(relais_an)
        netz.value(netz_an)
        akku.value(akku_an)
        speise(stark)
        frueh = None
        if war_stark and not stark:                                 # so schnell folgt nur HomeMY, Metall in Flüssigkeit nicht
            time.sleep_us(300)
            frueh = volt(summe(ERKENNUNG))
        war_stark = stark
        if erprobt and not beginnt:
            vorher = merken(ablauf.ausfaelle, wache)                # nach dem Ausschalten: Der Pico lebt noch
        erprobt = beginnt
        for kanal, hell in zip(farben, licht(ablauf.zustand, t)):
            kanal.duty_u16(int(65535 * hell))
        meldung = ablauf.zustand, ablauf.grund, t // 1000
        if meldung != gemeldet:                                     # einmal je Sekunde, für den Versuch auf dem Tisch
            gemeldet = meldung
            print('{} s; {}; {}; R {:.3f} V; Netz {:.1f} V; Lader {:.1f} V; Akku {} V; {} A; {} Grad; Minus {:.0f} mV; Kennspannung {:.3f} V, wandert {:.0f} mV'.format(
                t // 1000, ablauf.zustand, ablauf.grund or '-', r, s, ch, '?' if bplus is None else round(bplus, 2), '?' if strom is None else round(strom, 3),
                '?' if ablauf.temperatur is None else round(ablauf.temperatur, 1), 1000 * ablauf.minus,
                (ablauf.gesehen or (0.0, 0.0))[0], 1000 * (ablauf.gesehen or (0.0, 0.0))[1]))
        gc.collect()                                                # jetzt und nicht mitten in der Messung
        zwei = paar() if runde == 0 and ablauf.zustand not in (LEER, PRUEFEN) and stark else None
        wache.feed()
        time.sleep_ms(max(0, 10 - time.ticks_diff(time.ticks_ms(), jetzt)))


time.sleep(3)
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
