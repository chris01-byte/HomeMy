"""Programm des Ladebausteins auf dem Raspberry Pi Pico am USB des Rechners. Beim Start ist weder STOP noch HOLD gesetzt.

In den ersten drei Sekunden nach dem Einstecken hält Strg-C das Programm an, danach nicht mehr. Zeiten sind ganze ms, siehe station/ablauf.py.
"""
import select
import sys
import time

import machine
import micropython
from zeilen import Wunsch, grad, zustandszeile

stop, hold = machine.Pin(14, machine.Pin.OUT, value=0), machine.Pin(15, machine.Pin.OUT, value=0)
da, fuehler = machine.Pin(16, machine.Pin.IN), machine.ADC(26)      # da: 0, wenn die Station liefert


def laufen():
    wunsch, hoeren, wache = Wunsch(), select.poll(), machine.WDT(timeout=2000)
    hoeren.register(sys.stdin, select.POLLIN)
    micropython.kbd_intr(-1)                                        # ein Zeichen 3 auf der Leitung hält das Programm nicht an
    versorgt, gezaehlt, gesendet, t, vorher = False, 0, -1000, 0, time.ticks_ms()
    while True:
        jetzt = time.ticks_ms()
        t += time.ticks_diff(jetzt, vorher)
        vorher = jetzt
        while hoeren.poll(0):
            wunsch.zeichen(sys.stdin.read(1), t)
        an_stop, an_hold = wunsch.jetzt(t)
        stop.value(an_stop)
        hold.value(an_hold)
        gezaehlt = gezaehlt + 1 if (da.value() == 0) != versorgt else 0
        if gezaehlt >= 4:                                           # 20 ms lang anders
            versorgt, gezaehlt = not versorgt, 0
            gesendet = t - 1000                                     # gleich sagen
        if t - gesendet >= 200:
            gesendet = t
            # Die Referenz des Pico liegt rund 30 mV unter seinen 3,3 V (Datenblatt, 4.3)
            print(zustandszeile(versorgt, an_stop, an_hold, grad(sum(fuehler.read_u16() for _ in range(16)) / 16 / 65535 * 3.27 / 3.3)))
        wache.feed()
        time.sleep_ms(5)


time.sleep(3)
try:
    laufen()
except Exception:
    stop.value(0)
    hold.value(0)
    time.sleep(1)
    machine.reset()
