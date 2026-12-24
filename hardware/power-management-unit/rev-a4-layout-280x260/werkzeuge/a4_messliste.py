#!/usr/bin/python3
"""Messliste für die Inbetriebnahme von A4: rechnet Sollwerte aus Schaltplan und Platine und schreibt ../MESSLISTE.md.

  /usr/bin/python3 a4_messliste.py             rechnet, prüft und schreibt MESSLISTE.md und den Bericht
  /usr/bin/python3 a4_messliste.py --pruefen   schreibt nichts; Rückgabe 1, wenn MESSLISTE.md nicht zum Stand passt oder
                                               eine Anleitung einen Messkontakt nennt, den es so nicht gibt

Grundlage der stromlosen Sollwerte sind nur die Widerstände, Shunts, Netzbrücken und Fühler (25 °C) der Netzliste. Halbleiter
können einen Messwert senken, nicht erhöhen. Die Liste sagt außerdem, welche Lötbrücken zwischen Nachbarlötflächen sie findet:
Jede Brücke wird einzeln eingerechnet und jede Messung danach neu gerechnet.
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import numpy as np
import pcbnew

HIER = os.path.dirname(os.path.abspath(__file__))
A4 = os.path.dirname(HIER)
SCH, PCB = (os.path.join(A4, 'kicad', 'HomeMy_PMU_RevA.kicad_' + x) for x in ('sch', 'pcb'))
ZIEL, BERICHT = os.path.join(A4, 'MESSLISTE.md'), os.path.join(A4, 'reports', '2026-12-24-a4-messliste.json')
ANLEITUNGEN = ('PRUEFSTAND_ANLEITUNG.md', 'PRUEFSTAND_ANLEITUNG_TEIL2.md', 'WARTUNG.md', 'MONTAGE.md')
OFFEN = float('inf')

# ---- Messkontakte: Kontakt, Netz, Bedeutung, Hinweis ------------------------------------------------------------------
KONTAKTE = [
    ('TP1', 'BATT_FUSED_P', 'Akku plus nach dem Kabelschuh', ''),
    ('TP2', 'BATT_SENSED_P', 'Akku plus hinter `RSH1`', 'Akkuspannung hier gegen `TP15` messen, nicht an `TP3`'),
    ('TP3', 'MAIN_KELVIN_P_TP', 'Messleitung `RSH1`, Akkuseite', '10 kΩ eingebaut'),
    ('TP4', 'MAIN_KELVIN_N_TP', 'Messleitung `RSH1`, Schalterseite', '10 kΩ eingebaut'),
    ('TP5', 'MAIN_COMMON', 'Source des Hauptschalters', 'an 42 V'),
    ('TP6', 'SYS_BUS_P', 'Systembus', 'an 42 V'),
    ('TP7', 'MOTION_KELVIN_P_TP', 'Messleitung `RSH2`, Systembus', '10 kΩ eingebaut'),
    ('TP8', 'MOTION_KELVIN_N_TP', 'Messleitung `RSH2`, Motion-Seite', '10 kΩ eingebaut'),
    ('TP9', 'MOTION_COMMON', 'Source des Motion-Schalters', 'an 42 V; Draht mit 10 kΩ'),
    ('TP10', 'MOTION_BUS_P', 'Motion-Bus', 'an 42 V'),
    ('TP11', 'PC_BUCK_IN_P', 'Abgang PC hinter `U3`', '2,6 mm neben dem Systembus: unter Spannung an `J9` messen'),
    ('TP12', 'LOGIC_BUCK_IN_P', 'Abgang 5-V-Wandler hinter `U4`', ''),
    ('TP13', 'V5V', '5 V', ''),
    ('TP14', 'V3V3', '3,3 V', 'Draht mit 10 kΩ'),
    ('TP15', 'BATT_N', 'Minus, Bezug für alles am Akku und an den Bussen', 'Drahtbügel für Masseklemmen'),
    ('TP16', 'LOGIC_GND', 'Logikmasse', 'Drahtbügel für Masseklemmen'),
    ('TP17', 'AON_3V3', 'Dauerversorgung', ''),
    ('TP18', 'AON_WAKE_EN', 'Weckfreigabe des Hauptschalters', ''),
    ('TP19', 'MAIN_FAULT_N', 'Fehlermeldung Hauptschalter (low = Fehler)', 'Leitung ist hochohmig: Tastkopf 10:1'),
    ('TP20', 'MAIN_TMR', 'Zeitglied Überstrom Hauptschalter', '2,4 mm neben `R22`'),
    ('TP21', 'MOTION_GATE_EN', 'Freigabe Motion-Gate (high = offen)', ''),
    ('TP22', 'MOTION_FLT_N', 'Fehler Motion-Gate (low = Fehler)', ''),
    ('TP23', 'MOTION_TEMP_FLT_N', 'Übertemperatur Motion-Gate (low = Fehler)', ''),
    ('TP24', 'MOTION_TMR', 'Zeitglied Überstrom Motion-Gate', '2,6 mm neben `C13`'),
    ('TP25', 'MOTION_IMON_INPUT', 'Motion-Strom, rund 10 mV/A', ''),
    ('TP26', 'CHOP_GATE', 'Gate des Brems-MOSFET `Q40`', 'gegen `TP46`'),
    ('TP27', 'CHOP_10V', '10 V der Chopper-Steuerung', 'gegen `TP46`'),
    ('TP28', 'CHOP_REF2V5', 'Referenz 2,5 V', 'gegen `TP46`; nie zugleich mit `TP29` berühren'),
    ('TP29', 'CHOP_FAULT_N', 'Fehler Chopper (low = Fehler)', ''),
    ('TP30', 'CHOP_ACTIVE_N', 'Chopper schaltet (low)', 'Draht mit 10 kΩ'),
    ('TP33', 'ESP_MAIN_HOLD', 'Selbsthaltung (high = halten)', ''),
    ('TP34', 'ESP_MOTION_RESET', 'Setzimpuls der Freigabe', 'Draht mit 10 kΩ'),
    ('TP37', 'PC_EFUSE_FAULT_N', 'Fehler PC-Sicherung (low = Fehler)', ''),
    ('TP38', 'PC_EFUSE_PGOOD', 'PC-Abgang in Ordnung', 'nur mit 10 kΩ nach `TP14` ablesbar'),
    ('TP39', 'LOGIC_EFUSE_FAULT_N', 'Fehler 5-V-Abgang', 'nur mit 10 kΩ nach `TP14` ablesbar'),
    ('TP40', 'LOGIC_EFUSE_PGOOD', '5-V-Abgang in Ordnung', 'nur mit 10 kΩ nach `TP14` ablesbar'),
    ('TP41', 'MOTION_ARMED', 'Freigabespeicher gesetzt (high)', ''),
    ('TP42', 'MOTION_PERMIT', 'Stopp-Schleife geschlossen (high)', ''),
    ('TP43', 'ESP_WDO_N', 'Hardware-Watchdog (low = ausgelöst)', ''),
    ('TP44', 'SW_RESET_N', '3,3 V in Ordnung (high)', ''),
    ('TP45', 'WAKE_RAW_EN', 'Ausgang des Taster-Bausteins', ''),
    ('TP46', 'CHOP_GND', 'Masse der Chopper-Steuerung', ''),
    ('R1.1', 'MAIN_HGATE', 'Gate `Q1`–`Q3`', 'gegen `TP5`; Draht mit 10 kΩ'),
    ('R4.1', 'MAIN_DGATE', 'Gate `Q4`–`Q6` (Rückstromsperre)', 'gegen `TP5`; Draht mit 10 kΩ'),
    ('R7.1', 'MOTION_GATE_DRIVE', 'Gate Motion-Schalter', 'gegen `TP9`; Draht mit 10 kΩ'),
    ('C29.1', 'MOTION_BST', 'Bootstrap-Spannung Motion-Schalter', 'gegen `TP9`; nur über angelöteten Draht mit 10 kΩ, daneben liegt das Gate'),
    ('R29.1', 'MAIN_EN', 'Einschaltleitung Hauptschalter', 'Sperrdraht nach `TP15` in Stufe 2'),
    ('R517.1', 'STARTUP_GRANT', 'Startfenster', ''),
    ('R213.2', 'WAKE_KILL', 'Abschalteingang des Taster-Bausteins', ''),
    ('R236.1', 'ESP_WDI', 'Puls des ESP32 an den Watchdog', ''),
    ('R234.1', 'ESP_MOTION_REQUEST', 'Anforderung des ESP32', ''),
    ('C4.1', 'MAIN_CS_P', 'Strommessung `U1`, Überstrom', ''),
    ('C4.2', 'MAIN_KELVIN_N', 'Bezug dazu', ''),
    ('C5.1', 'MAIN_ISCP', 'Strommessung `U1`, Kurzschluss', ''),
    ('C5.2', 'MAIN_KELVIN_N', 'Bezug dazu', ''),
    ('C11.1', 'MOTION_CS_P', 'Strommessung `U2`, Überstrom', ''),
    ('C11.2', 'MOTION_CSN_F', 'Bezug dazu', ''),
    ('C12.1', 'MOTION_ISCP', 'Strommessung `U2`, Kurzschluss', ''),
    ('C12.2', 'MOTION_CSN_F', 'Bezug dazu', ''),
    ('C21.1', 'SYS_BUS_P', 'Eingang der PC-Sicherung `U3`', 'an 42 V; nur über angelöteten Draht (Schritt 6.6)'),
    ('C21.2', 'BATT_N', 'Minus dazu', 'nur über angelöteten Draht'),
    ('R31.1', 'MOTION_IWRN', 'Überstromschwelle `U2`', ''),
    ('R32.1', 'MOTION_CSP_F', 'Kurzschlussschwelle `U2`, Busseite', ''),
    ('R32.2', 'MOTION_ISCP', 'Kurzschlussschwelle `U2`, Bausteinseite', ''),
    ('C13.1', 'MOTION_TEMP_DIODE', 'Temperaturdiode `Q11`', ''),
    ('C406.1', 'MOTION_UVLO', 'Unterspannungsteiler `U2`', ''),
    ('C31.1', 'MOTION_UV_REF', 'Referenz `U5`', ''),
    ('R63.1', 'MOTION_LATCH_UV_SENSE', 'Unterspannungsteiler `U5`', ''),
    ('R63.2', 'LOGIC_GND', 'Masse dazu', ''),
    ('J12.2', 'CHOP_DRAIN', 'Drain von `Q40`', 'schaltet mit bis zu 90 V: kurze Masse'),
]

# ---- Stromlose Widerstände: Klasse, Messspitze rot, schwarz, was ------------------------------------------------------
# g = genau (±3 %), l = Logikleitung (±10 %), n = durch Halbleiter kann der Wert kleiner sein, m = Mindestwert, k = Verbindung,
# o = kein Durchgang
WIDERSTAND = [
    ('Kurzschlüsse der Versorgungen', [
        ('m', 'J1.1', 'J2.1', 'Akkueingang', 1e5), ('m', 'TP6', 'TP15', 'Systembus', 1e4), ('m', 'TP10', 'TP15', 'Motion-Bus, `J12` abgezogen', 5e3),
        ('m', 'J9.1', 'J9.2', 'Abgang PC', 2e4), ('m', 'J10.1', 'J10.2', 'Abgang 5-V-Wandler', 2e4), ('m', 'TP13', 'TP16', '5 V', 1e3),
        ('m', 'TP14', 'TP16', '3,3 V', 1e3), ('m', 'TP17', 'TP16', 'Dauerversorgung', 1e4), ('m', 'TP27', 'TP46', '10 V Chopper', 5e3),
        ('m', 'TP28', 'TP46', 'Referenz Chopper', 3e3), ('m', 'C300.1', 'TP46', 'Eingang des 10-V-Reglers', 5e3),
        ('m', 'TP5', 'TP15', 'Source Hauptschalter', 1e5), ('m', 'TP9', 'TP15', 'Source Motion-Schalter', 1e5)]),
    ('Massen und Shunts', [
        ('k', 'TP16', 'TP15', 'Logikmasse (`NT9`)', 0.1), ('k', 'TP46', 'TP15', 'Chopper-Masse (`NT10`)', 0.1), ('k', 'J4.1', 'TP15', 'Rückleiter linker Arm', 0.1),
        ('k', 'J6.1', 'TP15', 'Rückleiter rechter Arm', 0.1), ('k', 'J7.2', 'TP15', 'Rückleiter Antrieb', 0.1), ('k', 'J8.2', 'TP15', 'Rückleiter Lift', 0.1),
        ('k', 'J9.2', 'TP15', 'Rückleiter PC', 0.1), ('k', 'J10.2', 'TP15', 'Rückleiter 5-V-Wandler', 0.1), ('k', 'J11.2', 'TP15', 'Rückleiter 5 V', 0.1),
        ('g', 'J16.3', 'TP16', 'CAN-Masse', 0), ('g', 'J17.3', 'TP16', 'CAN-Masse, zweiter Stecker', 0), ('n', 'J16.4', 'TP16', 'Schirm', 0),
        ('k', 'TP1', 'TP2', 'Shunt `RSH1`', 0.1), ('g', 'TP3', 'TP2', 'Messleitung `RSH1`', 0), ('g', 'TP4', 'TP2', 'Messleitung `RSH1`', 0),
        ('g', 'TP7', 'TP6', 'Messleitung `RSH2`', 0), ('g', 'TP8', 'TP6', 'Messleitung `RSH2`', 0)]),
    ('Hauptschalter `U1`', [
        ('g', 'R22.1', 'TP15', 'Überstromschwelle', 0), ('g', 'TP20', 'TP15', 'Zeitglied; Anzeige steigt langsam, 20 s warten', 0),
        ('g', 'R25.2', 'TP15', 'Unterspannung; 5 s warten', 0), ('g', 'R27.2', 'TP15', 'Überspannung', 0), ('g', 'R29.1', 'TP15', 'Einschaltleitung', 0),
        ('g', 'C4.1', 'TP2', 'Messwiderstand Überstrom', 0), ('g', 'C5.1', 'TP2', 'Messwiderstand Kurzschluss', 0), ('g', 'R504.2', 'TP2', 'Versorgung `U1`', 0),
        ('n', 'R1.2', 'TP5', 'Gate `Q1`–`Q3`', 0), ('n', 'R4.2', 'TP5', 'Gate `Q4`–`Q6`', 0)]),
    ('Motion-Schalter `U2`, `U5`', [
        ('g', 'R31.1', 'TP15', 'Überstromschwelle', 0), ('g', 'TP24', 'TP15', 'Zeitglied; 10 s warten', 0), ('g', 'R35.2', 'TP15', 'Unterspannung `U2`; 5 s warten', 0),
        ('g', 'R62.2', 'TP15', 'Unterspannung `U5`', 0), ('g', 'TP25', 'TP15', 'Strommessung', 0), ('g', 'R30.2', 'TP6', 'Messwiderstand Überstrom', 0),
        ('g', 'R32.2', 'TP6', 'Messwiderstand Kurzschluss', 0), ('g', 'R502.2', 'TP6', 'Filter', 0), ('g', 'R503.2', 'TP6', 'Filter', 0), ('g', 'R418.2', 'TP6', 'Versorgung `U2`', 0),
        ('l', 'R39.1', 'TP15', 'Eingang von `U2`', 0), ('n', 'R34.1', 'R34.2', 'Rampenwiderstand', 0), ('g', 'R400.1', 'TP15', 'Rampenglied', 0),
        ('n', 'R7.2', 'TP9', 'Gate `Q7`–`Q10`', 0), ('g', 'R521.2', 'TP22', 'Meldeleitung', 0), ('g', 'R520.2', 'TP23', 'Meldeleitung', 0)]),
    ('Elektronische Sicherungen `U3`, `U4`', [
        ('g', 'R40.1', 'TP15', 'Stromgrenze PC', 0), ('g', 'R50.1', 'TP15', 'Stromgrenze 5 V', 0), ('g', 'R41.2', 'TP15', 'Unterspannung PC', 0), ('g', 'R51.2', 'TP15', 'Unterspannung 5 V', 0),
        ('g', 'R43.2', 'TP15', 'Überspannung PC', 0), ('g', 'R53.2', 'TP15', 'Überspannung 5 V', 0), ('n', 'R45.2', 'TP15', 'Freigabe PC', 0), ('n', 'R55.2', 'TP15', 'Freigabe 5 V', 0),
        ('g', 'R47.2', 'TP15', 'Meldung PC', 0), ('g', 'R57.2', 'TP15', 'Meldung 5 V', 0)]),
    ('Bremschopper', [
        ('g', 'R300.2', 'TP46', '10-V-Regler', 0), ('g', 'R302.2', 'TP46', 'Einschaltschwelle, oben', 0), ('g', 'R303.2', 'TP46', 'Einschaltschwelle', 0),
        ('g', 'R308.2', 'TP46', '46-V-Abschaltung', 0), ('g', 'R312.2', 'TP46', 'Temperaturgrenze', 0), ('g', 'R314.2', 'TP46', 'Fühlerbruch', 0),
        ('g', 'J14.1', 'TP46', 'Fühlereingang, Fühler abgezogen', 0), ('g', 'R325.2', 'TP46', 'Referenzüberwachung', 0), ('g', 'R328.2', 'TP46', 'Bereitschaft', 0),
        ('g', 'TP26', 'TP46', 'Gate `Q40`', 0), ('l', 'R307.2', 'TP46', 'Chopper-Anforderung', 0), ('l', 'R318.2', 'TP46', 'Sperrleitung', 0), ('l', 'R316.2', 'TP46', 'Temperaturfreigabe', 0),
        ('l', 'R330.2', 'TP46', 'Bereitschaft', 0)]),
    ('Stopp-Schleife und Freigabe', [
        ('g', 'J22.1', 'TP14', 'Speisung der Schleife', 0), ('g', 'J22.3', 'TP16', 'Rückleitung der Schleife; 5 s warten', 0), ('l', 'TP42', 'TP16', '`MOTION_PERMIT`', 0),
        ('l', 'R402.2', 'TP16', 'Rücklesung', 0), ('l', 'R511.1', 'TP16', '`MOTION_LOCAL_OK`', 0), ('l', 'R512.1', 'TP16', '`MOTION_FAULTS_OK`', 0),
        ('l', 'R507.1', 'TP16', '`MOTION_CLEAR_N`', 0), ('l', 'R507.2', 'TP16', 'Löscheingang `U27`', 0), ('l', 'TP41', 'TP16', '`MOTION_ARMED`', 0), ('l', 'TP21', 'TP16', '`MOTION_GATE_EN`', 0),
        ('l', 'TP43', 'TP16', 'Watchdog-Ausgang', 0), ('l', 'TP34', 'TP16', 'Setzimpuls', 0), ('l', 'R234.1', 'TP16', 'Anforderung', 0), ('l', 'R236.1', 'TP16', 'Watchdog-Puls', 0),
        ('l', 'TP22', 'TP14', 'Pull-up', 0), ('l', 'TP23', 'TP14', 'Pull-up', 0), ('l', 'TP29', 'TP14', 'Pull-up', 0), ('l', 'TP30', 'TP14', 'Pull-up', 0)]),
    ('Taster, Wecken, ESP32', [
        ('n', 'J20.1', 'J20.2', 'Tasterleitung', 0), ('l', 'TP18', 'TP16', '`AON_WAKE_EN`', 0), ('g', 'R534.2', 'TP18', 'Weckleitung zu `U50`', 0), ('g', 'R538.2', 'TP18', 'Weckleitung zu `U54`', 0),
        ('l', 'TP45', 'TP16', '`WAKE_RAW_EN`', 0), ('l', 'R262.2', 'TP16', 'Startmaske', 0), ('l', 'R517.1', 'TP16', 'Startfenster', 0), ('l', 'R208.1', 'TP16', 'Zeit des Startfensters', 0),
        ('l', 'R515.1', 'TP16', '`AON_RESET_N`', 0), ('l', 'R516.1', 'TP16', '`PB_PRESSED`', 0), ('l', 'R509.1', 'TP16', 'Setzleitung Hauptfehler', 0), ('l', 'R509.2', 'TP16', 'Setzeingang `U23`', 0),
        ('l', 'R213.2', 'TP16', '`WAKE_KILL`', 0), ('l', 'TP33', 'TP16', '`ESP_MAIN_HOLD`', 0), ('l', 'TP44', 'TP16', '`SW_RESET_N`', 0), ('l', 'R218.2', 'TP16', '`ESP_CHIP_EN`', 0),
        ('l', 'TP19', 'TP17', 'Pull-up `MAIN_FAULT_N`', 0), ('g', 'R202.2', 'TP16', 'Regler der Dauerversorgung', 0), ('g', 'R201.2', 'TP2', 'Vorwiderstand der Dauerversorgung', 0),
        ('n', 'R206.2', 'TP16', 'Freigabe des Taster-Bausteins', 0), ('l', 'R526.2', 'R527.2', 'Fühlerleitungen `TH20` gegen `TH21`', 0)]),
    ('Kein Durchgang zwischen Nachbarn', [
        ('o', 'TP13', 'TP14', '5 V gegen 3,3 V', 1e4), ('o', 'TP24', 'C13.1', 'Zeitglied gegen Temperaturdiode: Schluss nimmt den Überstromschutz', 1e5),
        ('o', 'R4.1', 'TP6', 'Gate der Rückstromsperre gegen Systembus', 1e5), ('o', 'C2.1', 'C2.2', 'Ladungspumpe `U1`', 1e5), ('o', 'C2.1', 'TP6', 'Ladungspumpe `U1` gegen Systembus', 1e5),
        ('o', 'C9.1', 'TP9', 'Bootstrap-Kondensatoren', 1e5), ('o', 'C29.1', 'R34.2', 'Bootstrap gegen Gate', 1e5), ('o', 'J12.2', 'TP15', 'Drain `Q40`, Plus an `J12.2`', 1e5),
        ('o', 'J20.1', 'TP14', 'Tasterleitung gegen 3,3 V', 1e4), ('o', 'J16.1', 'J16.2', 'CAN ohne Abschluss', 1e4)]),
]

DIODEN = [
    ('TP5', 'TP2', '0,3 bis 0,6 V', '`Q1`–`Q3`: umgekehrt offen; nahe 0 V in beiden Richtungen heißt verdreht'),
    ('TP5', 'TP6', '0,3 bis 0,6 V', '`Q4`–`Q6`, umgekehrt offen'),
    ('TP9', 'TP6', '0,3 bis 0,6 V', '`Q7`, `Q8`, umgekehrt offen'),
    ('TP9', 'TP10', '0,3 bis 0,6 V', '`Q9`, `Q10`, umgekehrt offen'),
    ('J12.2', 'J12.1', '0,2 bis 0,4 V', '`D63`; 0 V heißt Kurzschluss, offen heißt verdreht oder nicht verbunden'),
    ('C13.1', 'TP15', '0,5 bis 0,8 V', '`Q11`, Temperaturdiode; 0 V nimmt den Übertemperaturschutz von `U2`'),
    ('TP15', 'TP10', '0,3 bis 0,7 V', '`D60` und Rückwege; umgekehrt kein Durchgang'),
    ('R322.2', 'D65.2', '1,0 bis 1,3 V', 'Optokoppler `U34`'),
    ('R323.2', 'Q42.3', '1,0 bis 1,3 V', 'Optokoppler `U35`'),
    ('TP26', 'TP46', 'über 1 V oder offen', '`D62`; verdreht 0,6 bis 0,7 V'),
    ('TP5', 'C2.2', '0,2 bis 0,4 V', '`D503`; umgekehrt höherer Wert. Verdreht stünde der Systembus auch ausgeschaltet unter Spannung'),
    ('TP10', 'C300.1', '0,5 bis 0,7 V', '`D504`; umgekehrt höherer Wert'),
    ('D65.2', 'D65.1', '0,5 bis 0,7 V', '`D65`'),
    ('D66.2', 'D66.1', '0,5 bis 0,7 V', '`D66`'),
    ('TP9', 'R7.1', '0,6 bis 0,8 V', '`D415`, Gate-Klemmung des Motion-Schalters'),
]


# ---- Netzliste und Platine ----------------------------------------------------------------------------------------------
def netzliste():
    with tempfile.TemporaryDirectory() as d:
        o = os.path.join(d, 'n.xml')
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', o, SCH], check=True, capture_output=True, timeout=300)
        r = ET.parse(o).getroot()
    teile = {c.get('ref'): (c.findtext('value') or '', 'dnp' in {p.get('name') for p in c.findall('property')}) for c in r.find('components')}
    pins = {}
    for n in r.find('nets'):
        for k in n.findall('node'):
            pins.setdefault(k.get('ref'), {})[k.get('pin')] = n.get('name').lstrip('/')
    return teile, pins


def ohm(w):
    m = re.match(r'^(\d+)([RKM])(\d+)', w)
    if m:
        return float(f'{m.group(1)}.{m.group(3)}') * {'R': 1, 'K': 1e3, 'M': 1e6}[m.group(2)]
    m = re.match(r'^(\d+(?:\.\d+)?)\s*([RkKM])?', w)
    return float(m.group(1)) * {None: 1, 'R': 1, 'k': 1e3, 'K': 1e3, 'M': 1e6}[m.group(2)]


class Netz:
    """Widerstandsnetz; r(a, b) mit beliebiger zusätzlicher Brücke"""

    def __init__(self, teile, pins):
        kanten = []
        for r, (w, dnp) in teile.items():
            n = sorted(set(pins.get(r, {}).values()))
            if dnp or not n:
                continue
            if r.startswith('NT') or r.startswith('RSH'):
                kanten += [(n[0], x, 1e-3) for x in n[1:]]
            elif re.match(r'R\d', r) and len(n) == 2:
                kanten.append((n[0], n[1], ohm(w)))
            elif r.startswith('TH') and len(n) == 2:
                kanten.append((n[0], n[1], 1e4))
        self.namen = sorted({x for a, b, _ in kanten for x in (a, b)} | {n for p in pins.values() for n in p.values()})
        self.i = {n: j for j, n in enumerate(self.namen)}
        g = np.eye(len(self.namen)) * 1e-12
        for a, b, w in kanten:
            i, j, y = self.i[a], self.i[b], 1 / w
            g[i, i] += y
            g[j, j] += y
            g[i, j] -= y
            g[j, i] -= y
        self.z = np.linalg.inv(g)

    def _v(self, a, b):
        v = np.zeros(len(self.namen))
        v[self.i[a]] += 1
        v[self.i[b]] -= 1
        return v

    def r(self, a, b, bruecke=None):
        v = self._v(a, b)
        r = v @ self.z @ v
        if bruecke:
            zw = self.z @ self._v(*bruecke)
            r -= (v @ zw) ** 2 / (self._v(*bruecke) @ zw + 0.01)
        return float(r) if r < 1e9 else OFFEN


def nachbarn(board, grenze=0.8):
    """Netzpaare, deren Lötflächen näher als grenze (mm) beieinander liegen"""
    p, raster, z = [], {}, 2000000
    for f in board.GetFootprints():
        if f.IsDNP() or f.GetReference().startswith('NT'):
            continue
        for q in f.Pads():
            for lage in (pcbnew.F_Cu, pcbnew.B_Cu):
                if q.GetNumber() and q.IsOnLayer(lage):
                    b = q.GetBoundingBox()
                    p.append((q.GetNetname().lstrip('/') or f'{f.GetReference()}.{q.GetNumber()}', q.GetEffectivePolygon(lage)))
                    for x in range((b.GetLeft() - 400000) // z, (b.GetRight() + 400000) // z + 1):
                        for y in range((b.GetTop() - 400000) // z, (b.GetBottom() + 400000) // z + 1):
                            raster.setdefault((lage, x, y), set()).add(len(p) - 1)
    paare = set()
    for s in raster.values():
        s = sorted(s)
        for k, i in enumerate(s):
            for j in s[k + 1:]:
                a, b = sorted((p[i][0], p[j][0]))
                if a != b and (a, b) not in paare and p[i][1].Collide(p[j][1], int(grenze * 1e6)):
                    paare.add((a, b))
    return paare


def ohmtext(r):
    if r == OFFEN:
        return 'offen'
    for t, e in ((1e6, 'MΩ'), (1e3, 'kΩ'), (1, 'Ω')):
        if r >= t * 0.9995:
            s = f'{r / t:.3g}' if r / t < 100 else f'{r / t:.0f}'
            return s.replace('.', ',') + ' ' + e
    return f'{r:.1g} Ω'.replace('.', ',')


# ---- Sollfenster der Schutzstufen ---------------------------------------------------------------------------------------
# Feste Zeiten und Ströme unten gelten nur mit diesen Bauteilen; ein anderer Wert im Schaltplan ist ein Fehler dieser Liste.
ANNAHME = {'R24': '100K', 'C3': '33uF', 'R33': '100K', 'C10': '10uF', 'R21': '49R9', 'R22': '14K7', 'R64': '301R', 'R23': '3K65', 'C6': '47uF', 'C401': '15uF',
           'R31': '39K7', 'R32': '2K74', 'C400': '47nF', 'R34': '360K', 'R505': '360K', 'R303': '1.40k', 'R302': '160k', 'R304': '10.0k', 'R308': '174k', 'R309': '10.0k',
           'R300': '75.0k', 'R301': '10.0k', 'R311': '10.0k', 'R312': '90.9k', 'R313': '10.0k', 'R45': '1M', 'R46': '100K', 'R202': '178k', 'R203': '100k', 'C203': '22n',
           'R208': '120k', 'R262': '4.7k', 'C254': '1u', 'C204': '2.2u', 'C243': '2.2uF', 'R238': '3.0k', 'R506': '3.0k'}


def fenster(teile):
    """Rechnung mit den Bauteilwerten von A4 und den Grenzen der Datenblätter, 0 bis 60 °C"""
    def wert(r):
        return ohm(teile[r][0])

    def band(lo, hi, o, u, strom, e='V'):
        """Schwelle lo bis hi am Teiler o/u (0,1 % und 25 ppm/K je Widerstand), dazu der größte Eingangsstrom des Bausteins"""
        k = 1 + wert(o) / wert(u)
        a, b = lo * k * 0.996 + strom[0] * wert(o), hi * k * 1.004 + strom[1] * wert(o)
        return f'{math.floor(a * 10 + 0.2) / 10:.1f} bis {math.ceil(b * 10 - 0.2) / 10:.1f} {e}'.replace('.', ',')

    def zahl(x, st=1):
        return f'{x:.{st}f}'.replace('.', ',')

    # U2: Filter R502/R503 verschiebt Verstärkung (R30 + R503) und Nullpunkt (1,5 bis 1,9 A)
    k = (wert('R30') + wert('R503')) / wert('R30')
    i3, i4 = 18000 / wert('R40'), 18000 / wert('R50')
    h, m, b, e, d, w = 'Hauptschalter', 'Motion-Gate', 'Bremschopper', 'Sicherungen', 'Dauerversorgung und Wecken', 'Stopp und Watchdog'
    return [
        (h, 'Unterspannung aus (fallend)', band(0.533, 0.573, 'R25', 'R26', (0, 2e-7)), 'bei 27,5 V nach 0,3 bis 1,7 s'),
        (h, 'schließt nach Tastendruck ab', band(0.585, 0.630, 'R25', 'R26', (0, 2e-7)), 'bis 33,7 V gut, weil `C6` etwas Strom zieht'),
        (h, 'Überspannung aus (steigend)', band(0.585, 0.630, 'R27', 'R28', (0, 2e-7)), 'sofort'),
        (h, 'Überstrom', '59 bis 105 A', 'nach 0,33 bis 0,77 s; am Prüfstand mit eingespeistem Messstrom'),
        (h, 'Kurzschluss', '102 bis 134 A', 'Mikrosekunden'),
        (h, 'bereit nach dem Anlegen der Spannung', '0,4 bis 1,7 s (36 V)', 'deshalb 3 s warten'),
        (m, 'Unterspannung, Speicher `U5`', band(1.223 - 0.017, 1.260 + 0.012, 'R62', 'R63', (0, 0)), 'nach 0,1 bis 0,2 s; `TP22` low'),
        (m, 'Überstrom', f'{57.4 * k - 1.9:.0f} bis {64.1 * k - 1.5:.0f} A', 'nach 0,11 bis 0,21 s'),
        (m, 'Kurzschluss', f'{86.2 * k - 1.9:.0f} bis {114.2 * k - 1.5:.0f} A', '2,7 bis 5 µs'),
        (m, 'Rampe des Motion-Busses auf 36 V', '27 bis 54 ms', 'typisch 36 bis 47 ms'),
        (b, 'ein / aus', '42,7 bis 43,3 V / 42,1 bis 42,7 V', 'Abstand 0,58 bis 0,62 V'),
        (b, 'Motion-Stopp bei Überspannung', '45,7 bis 46,3 V', '`TP29` low'),
        (b, '10-V-Schiene (`TP27`)', '9,7 bis 10,3 V', 'ab 15 V am Motion-Bus'),
        (b, 'Referenz (`TP28`)', '2,49 bis 2,51 V', ''),
        (b, 'Bank zu heiß (`J14`)', '82 bis 86 °C', 'mit Festwiderstand: 1,3 kΩ gut, 1,0 kΩ löst aus, offen löst aus'),
        (e, 'Unterspannung aus', band(1.09, 1.15, 'R41', 'R42', (-1.5e-7, 1.5e-7)), 'sicher ein ab 22,4 V'),
        (e, 'Überspannung aus', band(1.176, 1.224, 'R43', 'R44', (-1.5e-7, 1.5e-7)), ''),
        (e, 'Strombegrenzung PC (`U3`)', f'{zahl(i3 * 0.93 - 0.02)} bis {zahl(i3 * 1.07)} A', 'trennt nach 0,15 bis 0,24 s und bleibt aus; kurze Spitzen bis rund 6,2 bis 7,2 A'),
        (e, 'Strombegrenzung 5 V (`U4`)', f'{zahl(i4 * 0.92 - 0.02)} bis {zahl(i4 * 1.08)} A', 'ebenso; Spitzen bis rund 3,6 bis 4,3 A'),
        (d, 'Dauerversorgung (`TP17`)', '3,24 bis 3,55 V', ''),
        (d, 'Taster bis zum Einschalten', '0,14 bis 0,24 s', ''),
        (d, 'Startfenster ohne Selbsthaltung', '4,8 bis 5,3 s', ''),
        (d, 'Startmaske (`TP18` bei anliegendem Fehler)', '2,4 bis 6,0 ms', ''),
        (d, 'Taster gehalten, Hardware trennt', '8,8 bis 23,3 s', 'typisch 14 s'),
        (w, 'Watchdog ohne Puls', '1,36 bis 1,84 s', '`TP43` danach 0,17 bis 0,23 s low'),
        (w, 'Stopp-Schleife öffnen bis `TP42` low', '1,5 bis 4,0 ms', '`TP21` folgt in höchstens 10 µs'),
    ]


# ---- Ausgabe ----------------------------------------------------------------------------------------------------------
def main():
    teile, pins = netzliste()
    netz = Netz(teile, pins)
    board = pcbnew.LoadBoard(PCB)
    fehler = []
    lage = {}
    for f in board.GetFootprints():
        c = f.GetPosition()
        for q in f.Pads():
            if not q.GetNumber() or (f.GetReference(), q.GetNumber()) in lage:
                continue
            p = q.GetPosition()
            dx, dy = p.x - c.x, p.y - c.y
            seite = '' if max(abs(dx), abs(dy)) < 100000 else ('rechts' if dx > 0 else 'links') if abs(dx) > abs(dy) else ('unten' if dy > 0 else 'oben')
            lage[f.GetReference(), q.GetNumber()] = (p.x / 1e6, p.y / 1e6, seite)

    def netz_von(k):
        r, _, q = k.partition('.')
        n = pins.get(r, {}).get(q or '1')
        if n is None or teile[r][1]:
            fehler.append(f'{k}: gibt es nicht oder ist nicht bestückt')
        return n

    def ort(k):
        r, _, q = k.partition('.')
        x, y, s = lage[r, q or '1']
        return f'{x:.0f} \\| {y:.0f}' + (f', {s}' if s and r[0] in 'RCD' else '')

    def soll(art, a, b, grenze):
        r = netz.r(netz_von(a), netz_von(b))
        if art in 'mo':
            if r != OFFEN and r < grenze * 1.2:
                fehler.append(f'{a}–{b}: Mindestwert {grenze} passt nicht zu {r:.4g}')
            return r, f'über {ohmtext(grenze)}' + (f' (gerechnet {ohmtext(r)})' if art == 'm' and r != OFFEN else '')
        if art == 'k':
            if r > grenze:
                fehler.append(f'{a}–{b}: {r} statt Verbindung')
            return r, f'höchstens {ohmtext(grenze)}'
        if r == OFFEN:
            fehler.append(f'{a}–{b}: offen statt Sollwert')
        return r, ohmtext(r) + {'g': ' ±3 %', 'l': ' ±10 %'}.get(art, '')

    for r, v in ANNAHME.items():
        if not teile[r][0].startswith(v):
            fehler.append(f'{r} ist {teile[r][0]}, die Sollfenster rechnen mit {v}')
    for k, n, *_ in KONTAKTE:
        if netz_von(k) != n:
            fehler.append(f'{k}: liegt an {netz_von(k)}, nicht an {n}')
    z = ['# Messliste Rev A4', '',
         'Erzeugt von `werkzeuge/a4_messliste.py` aus Schaltplan und Platine; nicht von Hand ändern. Gehört zu [PRUEFSTAND_ANLEITUNG.md](PRUEFSTAND_ANLEITUNG.md) und '
         '[WARTUNG.md](WARTUNG.md). Alle Werte sind gerechnet, noch keiner ist gemessen.', '',
         '`R29.1` heißt Bauteil `R29`, Lötfläche 1. Die Lage steht in mm von der linken oberen Ecke (Oberseite, wie in der Bestückungszeichnung); bei kleinen Teilen steht dahinter, welche der beiden Lötflächen gemeint ist.', '',
         '## 1. Stromlose Widerstände', '',
         'Alles abgezogen, auch `J12`, `J14`, `J15`, `J20` und `J22`. Rote Spitze an den ersten Kontakt, schwarze an den zweiten. Liegt ein Wert zu niedrig, die Spitzen tauschen; der höhere Wert zählt, '
         'weil Halbleiter die Anzeige senken können. Ohne Angabe einer Toleranz ist alles zwischen der Hälfte und 105 % des Sollwerts gut. Bei Verbindungen den Widerstand der Messleitungen abziehen. '
         'Der erste Satz Messwerte ist der Vergleich für alle späteren Messungen.', '']
    basis, nr = [], 0
    for titel, zeilen in WIDERSTAND:
        z += [f'### {titel}', '', '| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |', '|---|---|---|---|---|---|---|']
        for art, a, b, was, grenze in zeilen:
            nr += 1
            r, text = soll(art, a, b, grenze)
            basis.append((art, netz_von(a), netz_von(b), r))
            z.append(f'| W{nr} | `{a}` | `{b}` | {was} | {text} | {ort(a)} | |')
        z.append('')
    z += ['## 2. Diodentests', '', 'Messgerät im Diodentest, stromlos, `J12` abgezogen.', '', '| Nr. | rot (+) | schwarz (−) | Soll | was | Lage rot | Ist |', '|---|---|---|---|---|---|---|']
    for i, (a, b, s, was) in enumerate(DIODEN, 1):
        netz_von(a), netz_von(b)
        z.append(f'| DT{i} | `{a}` | `{b}` | {s} | {was} | {ort(a)} | |')
    z += ['', '## 3. Messen am offenen Gerät', '',
          'Wo „Draht mit 10 kΩ“ steht: vor dem ersten Einschalten spannungsfrei einen bedrahteten Widerstand 10 kΩ, 0,25 W unmittelbar an die Lötfläche löten und nur an seinem freien Ende messen. '
          'Ein Abrutscher bleibt dann ohne Folge. Ohne Hinweis darf der Messpunkt direkt berührt werden.', '',
          '| Kontakt | Signal | Bedeutung | Hinweis | Lage |', '|---|---|---|---|---|']
    z += [f'| `{k}` | `{n}` | {was} | {h} | {ort(k)} |' for k, n, was, h in KONTAKTE]
    z += ['', '## 4. Sollfenster der Schutzstufen', '',
          'Gerechnet mit den Bauteilwerten von A4 und den Grenzen der Datenblätter für 0 bis 60 °C. Ein Wert außerhalb heißt: Bauteil, Lötstelle oder Messung prüfen, nicht das Fenster ändern. Temperatur mit aufschreiben.', '',
          '| Baugruppe | Größe | Sollfenster | Hinweis | Ist |', '|---|---|---|---|---|']
    z += [f'| {a} | {b} | {c} | {d} | |' for a, b, c, d in fenster(teile)]
    z += ['']
    # Welche Lötbrücken fände die Liste?
    paare = nachbarn(board)
    unentdeckt, dioden = [], {frozenset((netz_von(a), netz_von(b))) for a, b, *_ in DIODEN}
    for a, b in sorted(paare):
        if a not in netz.i or b not in netz.i or a.startswith('unconnected') or b.startswith('unconnected'):
            continue
        for art, na, nb, r0 in basis:
            if {na, nb} == {a, b} or frozenset((a, b)) in dioden:
                break
            r1 = netz.r(na, nb, (a, b))
            if r0 == OFFEN or r1 == OFFEN:
                if r0 != r1 and r1 < 1e4:
                    break
            elif abs(r1 - r0) > max({'g': 0.05, 'l': 0.12, 'k': 9}.get(art, 0.5) * r0, 0.3) or (art == 'm' and r1 < 1e3):
                break
        else:
            unentdeckt.append(f'{a} – {b}')
    zahl = sum(1 for a, b in paare if not (a.startswith('unconnected') or b.startswith('unconnected')))
    z += [f'Abdeckung: {nr} Messungen und die Diodentests finden {zahl - len(unentdeckt)} von {zahl} möglichen Lötbrücken zwischen Lötflächen, die weniger als 0,8 mm auseinanderliegen. Die übrigen {len(unentdeckt)} liegen in Logik- und '
          'Meldeleitungen und zeigen sich in den Funktionsprüfungen der Anleitung; Liste im Bericht `reports/' + os.path.basename(BERICHT) + '`.', '']
    text = '\n'.join(z)
    # Kontakte in den Anleitungen
    bekannt = {k: n for k, n, *_ in KONTAKTE}
    for datei in ANLEITUNGEN:
        p = os.path.join(A4, datei)
        if not os.path.exists(p):
            continue
        for k, n in re.findall(r'`((?:TP|[RCDJQU])\d+(?:\.\d+)?)`(?: \(`([A-Z][A-Z0-9_]+)`\))?', open(p, encoding='utf-8').read()):
            r, _, q = k.partition('.')
            if r not in pins or (q and q not in pins[r]):
                fehler.append(f'{datei}: {k} gibt es nicht')
            elif n and pins[r].get(q or '1') != n:
                fehler.append(f'{datei}: {k} liegt an {pins[r].get(q or "1")}, nicht an {n}')
            elif r.startswith('TP') and k not in bekannt:
                fehler.append(f'{datei}: {k} fehlt in der Kontaktliste')
    for f in fehler:
        print('FEHLER', f)
    if '--pruefen' in sys.argv:
        alt = open(ZIEL, encoding='utf-8').read() if os.path.exists(ZIEL) else ''
        if alt != text:
            print('MESSLISTE.md passt nicht zum Stand, neu erzeugen')
        return 1 if fehler or alt != text else 0
    if not fehler:
        open(ZIEL, 'w', encoding='utf-8').write(text)
        json.dump({'schema': 'homemy.pmu.a4-messliste.v1', 'widerstandsmessungen': nr, 'diodentests': len(DIODEN), 'messkontakte': len(KONTAKTE),
                   'nachbarpaare_unter_0_8_mm': zahl, 'davon_gefunden': zahl - len(unentdeckt), 'nur_in_funktionspruefung': unentdeckt},
                  open(BERICHT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        open(BERICHT, 'a').write('\n')
    print(f'{nr} Widerstände, {len(DIODEN)} Diodentests, {len(KONTAKTE)} Kontakte; Brücken gefunden {zahl - len(unentdeckt)} von {zahl}; Fehler {len(fehler)}')
    return 1 if fehler else 0


if __name__ == '__main__':
    sys.exit(main())
