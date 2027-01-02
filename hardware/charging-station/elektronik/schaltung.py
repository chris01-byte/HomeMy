"""Die Schaltung der Ladestation als Netzliste: drei Platinen, alle Bauteile, alle Verbindungen.

Aus dieser Datei entstehen Stückliste und Platinen, und gegen sie werden die Schaltpläne geprüft.

    python3 schaltung.py            prüft alles und schreibt stueckliste.csv

S  Stationsplatine, in der Station
L  Ladebaustein, am Ladeanschluss des Akkus im Roboter
W  Weiche, vor den Wandlern im Roboter
"""
import csv
import os
from collections import defaultdict

R_FP, R1W_FP = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', 'Resistor_THT:R_Axial_DIN0411_L9.9mm_D3.6mm_P15.24mm_Horizontal'
D35, D41 = 'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal', 'Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal'
D15, D201 = 'Diode_THT:D_DO-15_P12.70mm_Horizontal', 'Diode_THT:D_DO-201AE_P15.24mm_Horizontal'
# homemy: eigene Fassungen mit größeren Bohrungen oder Lücken, kicad_platine.py legt sie an
T220, T92 = 'homemy:TO-220-3_Bohrung_1.3mm', 'Package_TO_SOT_THT:TO-92_Inline_Wide'
T220F = 'homemy:TO-220F-3_Bohrung_1.3mm'                       # Kühlfahne isoliert, 2000 V
DIP4, DIP8 = 'Package_DIP:DIP-4_W7.62mm', 'Package_DIP:DIP-8_W7.62mm'
C5, CF, CE = 'Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm', 'Capacitor_THT:C_Rect_L7.2mm_W4.5mm_P5.00mm', 'Capacitor_THT:CP_Radial_D6.3mm_P2.50mm'
CE8, CE10 = 'Capacitor_THT:CP_Radial_D8.0mm_P3.50mm', 'Capacitor_THT:CP_Radial_D10.0mm_P5.00mm'
XT30, SO8 = 'homemy:XT30UPB-M_Bohrung_1.9mm', 'homemy:SOIC-8_Luecke_3.85mm'
K2, K4 = (f'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-{n}-5.08_1x0{n}_P5.08mm_Horizontal' for n in (2, 4))
S2, S3, S4, S5_ = (f'Connector_JST:JST_XH_B{n}B-XH-A_1x0{n}_P2.50mm_Vertical' for n in (2, 3, 4, 5))
VH2 = 'Connector_JST:JST_VH_B2P-VH_1x02_P3.96mm_Vertical'
PICO = 'homemy:RaspberryPi_Pico_ohne_Funk'

# Höchste Spannung je Netz gegen das Minus seiner Gruppe, auch im Fehlerfall (V)
SPANNUNG = {'S': {'CH': 54.6, 'P24': 34, 'V24': 34, 'ANLAUF': 34, 'B+': 54.6, 'B_M': 54.6, 'S+': 34.7, 'G_S': 34, 'G_B': 54.6, 'C_S': 34, 'C_B': 54.6, 'S_Q': 34, 'B_I': 54.6, 'K_S': 36},
            'L': {'B+': 54.6, 'S+': 34.7, 'S_W': 34.7, 'B_Z': 54.6, 'B_A': 54.6, 'B_K': 43.5, 'BAT': 43.5, 'AKKU': 43.5, 'K_C': 36, 'V12': 13, 'TH': 13, 'S_Z': 34.7},
            'W': {'J9P': 47, 'J10P': 47, 'V43': 65, 'A12': 65, 'A5': 65, 'Z1': 47, 'FH': 35, 'FL': 35}}


def w(wert, n1, n2, typ='Metallfilm 0,6 W, 1 %', fp=R_FP, preis=0.10, **mehr):
    return dict(wert=wert, typ=typ, fp=fp, pins={'1': n1, '2': n2}, preis=preis, grenze=200, **mehr)


def c(wert, n1, n2, typ, grenze, fp=C5, preis=0.15, **mehr):
    return dict(wert=wert, typ=typ, fp=fp, pins={'1': n1, '2': n2}, preis=preis, grenze=grenze, **mehr)


def d(wert, k, a, typ, fp, preis, **mehr):
    return dict(wert=wert, typ=typ, fp=fp, pins={'1': k, '2': a}, preis=preis, **mehr)          # 1 Ring (Kathode), 2 Anode


def npn(kollektor, basis, emitter):
    return dict(wert='BC546B', typ='Diotec BC546B, 65 V, Beine Kollektor, Basis, Emitter; kein BC547', fp=T92, pins={'1': kollektor, '2': basis, '3': emitter}, preis=0.10, grenze=65)


def klemme(text, *netze):
    return dict(wert=text, typ=f'Schraubklemme 5,08 mm, {len(netze)}-polig, Phoenix MKDS 1,5', fp={2: K2, 4: K4}[len(netze)],
                pins={str(i + 1): n for i, n in enumerate(netze)}, preis=0.6 * len(netze))


def stecker(text, *netze):
    return dict(wert=text, typ=f'JST XH, {len(netze)}-polig, mit Gegenstück', fp={2: S2, 3: S3, 4: S4, 5: S5_}[len(netze)],
                pins={str(i + 1): n for i, n in enumerate(netze)}, preis=0.3)


def stecker_gross(text, *netze):
    """Größer als JST XH und keine Schraubklemme: passt zu nichts anderem im Roboter."""
    return dict(wert=text, typ='JST VH, 2-polig, mit Gegenstück', fp=VH2, pins={str(i + 1): n for i, n in enumerate(netze)}, preis=0.4)


def xt30(text, minus, plus):
    """Passt nur in einer Richtung und in keine Schraubklemme: 1 Minus, 2 Plus. Am Kabel sitzt die Buchse XT30U-F."""
    return dict(wert='XT30UPB-M', typ=f'AMASS, Stecker für die Platine, {text}; 1 Minus, 2 Plus', fp=XT30, pins={'1': minus, '2': plus}, preis=1.2)


def pico(**netze):
    """Anschlüsse nach Namen: GP0 bis GP28, VSYS, V3, GND, VBUS. Alles andere bleibt frei."""
    nummer = {f'GP{i}': n for i, n in zip(range(23), (1, 2, 4, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 17, 19, 20, 21, 22, 24, 25, 26, 27, 29))}
    nummer |= {'GP26': 31, 'GP27': 32, 'GP28': 34, 'V3': 36, 'VSYS': 39, 'VBUS': 40}
    pins = {str(i): 'NC' for i in range(1, 41)}
    for name, netz in netze.items():
        for n in ((3, 8, 13, 18, 23, 28, 33, 38) if name == 'GND' else (nummer[name],)):
            pins[str(n)] = netz
    return dict(wert='Raspberry Pi Pico H', typ='RP2040, mit Stiftleisten, auf zwei Buchsenleisten 1 x 20', fp=PICO, pins=pins, preis=6.5)


S = {
    'X1': klemme('Ladegerät 42 V', 'CH', 'M'), 'X2': xt30('Netzteil 24 V', 'M', 'P24'), 'X3': klemme('Kontakte', 'B+', 'S+', 'M', 'R'),
    'X4': klemme('Messmodul VIN+ VIN-', 'B_M', 'B_I'),
    # Schalter für Netz +
    'Q1': dict(wert='IRF4905PBF', typ='Infineon, P-Kanal 55 V, 20 mOhm', fp=T220, pins={'1': 'G_S', '2': 'S_Q', '3': 'P24'}, preis=2.0, grenze=55, kuehler=True),
    'R1': w('6,8 k', 'P24', 'G_S'), 'D1': d('12 V', 'P24', 'G_S', 'Zenerdiode 1N4742A, 1 W', D41, 0.15), 'C1': c('470 n', 'G_S', 'S_Q', 'Folie 63 V', 63, CF, 0.4),
    'R2': w('6,8 k', 'G_S', 'C_S'), 'Q2': npn('C_S', 'B_S', 'E_H'), 'R3': w('10 k', 'EN_S', 'B_S'), 'R4': w('100 k', 'EN_S', 'M'),
    # S_Q darf nicht geladen stehen bleiben: Schlösse K1 dann auf den leeren Wandler, zöge C1 das Gate mit, und Q1 leitete voll (über 50 A).
    # Q7 meldet, ob S_Q über rund 2 V hat. Vorher schließt das Programm K1 nicht
    'R31': w('10 k', 'S_Q', 'M'), 'R33': w('47 k', 'S_Q', 'B_Q'), 'R34': w('22 k', 'B_Q', 'M'), 'Q7': npn('A_Q', 'B_Q', 'M'), 'R35': w('10 k', '3V3', 'A_Q'),
    # Schalter für Akku +
    'Q3': dict(wert='IRF5210PBF', typ='Infineon, P-Kanal 100 V, 60 mOhm', fp=T220, pins={'1': 'G_B', '2': 'B_M', '3': 'CH'}, preis=3.0, grenze=100, kuehler=True),
    'C10': c('22 µ', 'CH', 'M', 'Elko 100 V, 105 Grad', 100, CE8, 0.2), 'R32': w('22 k', 'B_I', 'M'),
    'R5': w('10 k', 'CH', 'G_B'), 'D2': d('12 V', 'CH', 'G_B', 'Zenerdiode 1N4742A, 1 W', D41, 0.15), 'C2': c('100 n', 'G_B', 'B_M', 'Folie 100 V', 100, CF, 0.3),
    'R6': w('22 k', 'G_B', 'C_B'), 'Q4': npn('C_B', 'B_B', 'E_H'), 'R7': w('10 k', 'EN_B', 'B_B'), 'R8': w('100 k', 'EN_B', 'M'),
    # Zweite Sperre: Legiert ein Schalter durch, hält das Relais die Kontakte spannungslos. Es schaltet ohne Strom, zuerst ein und zuletzt aus
    'K1': dict(wert='40.52.9.024.0000', typ='Finder, 24 V, zwei Wechsler 8 A', fp='Relay_THT:Relay_DPDT_Finder_40.52',
               pins={'A1': 'P24', 'A2': 'K_S', '11': 'S_Q', '14': 'S+', '12': 'NC', '21': 'B_I', '24': 'B+', '22': 'NC'}, preis=6.0),
    'D9': d('1N4007', 'P24', 'K_S', 'Diode 1000 V, 1 A', D41, 0.05), 'Q6': npn('K_S', 'B_K', 'E_H'), 'R29': w('2,2 k', 'EN_K', 'B_K'), 'R30': w('100 k', 'EN_K', 'M'),
    # Alle drei hängen an Q5: ohne gültige Erkennung sperrt er, was das Programm auch will
    # C11 überbrückt die 0,5 ms mit schwacher Speisung, in denen das Programm misst. Er sitzt hinter dem Vergleicher: Davor, am Messpunkt,
    # speiste er beim Umschalten so viel Strom zurück wie die schwache Speisung selbst, und die Station erkannte niemanden (zweite Fassung)
    'Q5': npn('E_H', 'B_H', 'M'), 'R9': w('680', 'FREI', 'F_X'), 'C11': c('22 µ', 'F_X', 'M', 'Elko 25 V, 105 Grad', 25, CE, 0.2), 'R37': w('820', 'F_X', 'B_H'),
    'R10': w('2,2 k', '5V', 'FREI'), 'R36': w('10 k', 'FREI', 'A_F'),
    'U1': dict(wert='LM393P', typ='TI, zwei Vergleicher, DIP-8', fp=DIP8, pins={'1': 'FREI', '2': 'R_F', '3': 'VH', '4': 'M', '5': 'R_F', '6': 'VL', '7': 'FREI', '8': 'V24'}, preis=0.4, grenze=36),
    'R11': w('2,4 k', '3V3', 'VH'), 'R12': w('12 k', 'VH', 'VL'), 'R13': w('22 k', 'VL', 'M'), 'C3': c('100 n', 'V24', 'M', 'Keramik X7R 50 V', 50),
    # Erkennung
    'R14': w('2,2 k', 'R', 'R_N', 'Metallfilm 2 W, 1 %, Vishay PR02', R1W_FP, 0.3), 'D3': d('6,2 V', 'R_N', 'M', 'Zenerdiode BZX55C6V2', D35, 0.1),
    'R15': w('82 k', '3V3', 'R_N'), 'R16': w('4,7 k', 'STARK', 'R_N'), 'R17': w('10 k', 'R_N', 'R_F'), 'C4': c('330 p', 'R_F', 'M', 'Keramik C0G 50 V', 50),
    'R18': w('10 k', 'R_N', 'A_R'), 'C5': c('330 p', 'A_R', 'M', 'Keramik C0G 50 V', 50),       # klein: alles hier muss in 0,2 ms eingeschwungen sein
    # Versorgung und Steuerung
    # D10 und C6 halten den Pico rund 0,25 s am Leben, wenn ein Kurzschluss am Kontakt das Netzteil herunterzieht. Sonst vergäße er die Versuche
    'D10': d('1N4007', 'V24', 'P24', 'Diode 1000 V, 1 A', D41, 0.05), 'C6': c('470 µ', 'V24', 'M', 'Elko 50 V, 105 Grad', 50, CE10, 0.4),
    'U2': dict(wert='TSR 1-2450', typ='Traco, 6,5 bis 36 V auf 5 V, 1 A', fp='Converter_DCDC:Converter_DCDC_TRACO_TSR-1_THT', pins={'1': 'V24', '2': 'M', '3': '5V'}, preis=6.0),
    'C7': c('22 µ', '5V', 'M', 'Elko 25 V, 105 Grad', 25, CE, 0.2),
    'D4': d('1N5819', 'VSYS', '5V', 'Schottky 40 V, 1 A', D41, 0.15),
    'U3': pico(VSYS='VSYS', V3='3V3', GND='M', GP26='A_R', GP27='A_S', GP28='A_CH', GP14='EN_S', GP13='EN_B', GP12='EN_K', GP11='A_F', GP10='A_Q', GP15='STARK', GP4='SDA', GP5='SCL', GP16='L_R', GP17='L_G', GP18='L_B'),
    'J1': stecker('Messmodul INA228 (3V3, GND, SCL, SDA, VBUS)', '3V3', 'M', 'SCL', 'SDA', 'B+'),
    'R19': w('100 k', 'S+', 'A_S'), 'R20': w('10 k', 'A_S', 'M'), 'C8': c('100 n', 'A_S', 'M', 'Keramik X7R 50 V', 50),
    'R21': w('180 k', 'CH', 'A_CH'), 'R22': w('10 k', 'A_CH', 'M'), 'C9': c('100 n', 'A_CH', 'M', 'Keramik X7R 50 V', 50),
    'D5': d('1.5KE33A', 'S+', 'M', 'Schutzdiode, sperrt bis 28 V', D201, 0.6), 'D6': d('P6KE51A', 'B+', 'M', 'Schutzdiode, sperrt bis 43,6 V', D15, 0.3),
    'R26': w('10 k', 'S+', 'M'), 'R27': w('47 k', 'B+', 'M'),
    'J2': stecker('Leuchtdiode (rot, Minus, grün, blau)', 'LA_R', 'M', 'LA_G', 'LA_B'),
    # Bleiben leer. Nur bestücken, wenn das Ladegerät ohne Akku keine Spannung ausgibt: 24 V zum Anlaufen
    'R28': w('1 k', 'P24', 'ANLAUF', 'Metallfilm 1 W, 5 %; nicht bestücken', R1W_FP, 0.2, option=True), 'D8': d('1N4007', 'CH', 'ANLAUF', 'Diode 1000 V, 1 A; nicht bestücken', D41, 0.05, option=True),
    'R23': w('330', 'L_R', 'LA_R'), 'R24': w('220', 'L_G', 'LA_G'), 'R25': w('220', 'L_B', 'LA_B'),
}

L = {
    'X1': klemme('Kontakte', 'B+', 'S+', 'M', 'R'), 'X3': klemme('zum Wandler 24/48', 'S_W', 'M'),
    # Der Akku hat eine eigene Bauform: An einer Schraubklemme ließe er sich mit Netz + vertauschen. Am Akkukabel sitzt die Buchse (XT30U-F)
    'X2': xt30('Akku', 'M', 'AKKU'),
    # Fest eingelötet. Sie löst nur aus, wenn auf dieser Platine etwas durchgebrannt ist: Dann braucht es ohnehin eine neue
    'F1': dict(wert='8 A träge', typ='Schurter SPT 5x20 Pigtail, trennt 1500 A bei 150 V Gleichspannung, 0001.2513.PT', fp='Resistor_THT:R_Axial_DIN0617_L17.0mm_D6.0mm_P30.48mm_Horizontal',
               pins={'1': 'BAT', '2': 'AKKU'}, preis=1.5),
    # Der Wandler hat innen einen großen Kondensator. Ohne D8 hielte er nach dem Abschalten Streifen und Relais noch Sekunden unter Spannung
    'D8': dict(wert='STPS20H100CFP', typ='ST, zwei Schottky 100 V, 10 A, Kühlfahne isoliert', fp=T220F, pins={'1': 'S+', '2': 'S_W', '3': 'S+'}, preis=1.3, grenze=100, kuehler=True),
    # Weg des Ladestroms: Relais (beide Kontakte in Reihe), Diode, Stromsensor
    'K1': dict(wert='40.52.9.024.0000', typ='Finder, 24 V, zwei Wechsler 8 A', fp='Relay_THT:Relay_DPDT_Finder_40.52',
               pins={'A1': 'S+', 'A2': 'K_C', '11': 'B+', '14': 'B_Z', '12': 'NC', '21': 'B_Z', '24': 'B_A', '22': 'NC'}, preis=6.0),
    'D1': dict(wert='STPS20H100CFP', typ='ST, zwei Schottky 100 V, 10 A, Kühlfahne isoliert', fp=T220F, pins={'1': 'B_A', '2': 'B_K', '3': 'B_A'}, preis=1.3, grenze=100, kuehler=True),
    'U1': dict(wert='TMCS1108A2UQDR', typ='TI, Stromsensor 100 mV/A, SO-8', fp=SO8,
               pins={'1': 'B_K', '2': 'B_K', '3': 'BAT', '4': 'BAT', '5': 'GND_P', '6': 'GND_P', '7': 'SIG', '8': '3V3_P'}, preis=2.1),
    'C1': c('100 n', '3V3_P', 'GND_P', 'Keramik X7R 50 V', 50), 'J1': stecker('PMU J24 (3,3 V, Signal, Masse)', '3V3_P', 'SIG', 'GND_P'),
    # Relais: zieht an, sobald die Station Netz + liefert. Nicht, wenn der Akku 42,6 V oder weniger als rund 25,5 V hat oder HomeMY es offen hält
    # J4: ein Thermoschalter am Akku. Er hängt an keinem Kontakt: Schmutz am Kontakt R lässt den Akku für die Station kälter aussehen
    'D2': d('1N4007', 'S+', 'K_C', 'Diode 1000 V, 1 A', D41, 0.05), 'Q1': npn('K_C', 'B_K1', 'M'), 'J4': stecker('Thermoschalter am Akku', 'V12', 'TH'), 'R1': w('22 k', 'TH', 'B_K1'),
    'R2': w('4,7 k', 'S+', 'V12'), 'D3': d('12 V', 'V12', 'M', 'Zenerdiode 1N4742A, 1 W', D41, 0.15), 'C2': c('1 µ', 'V12', 'M', 'Keramik X7R 50 V', 50, C5, 0.25),
    # Die untere Grenze wirkt auch, wenn R3 bricht: Dann sähe der Wächter 0 V und schaltete sonst nie ab. R5 und R12 liegen doppelt: Bräche
    # ein einzelner, blieben beide Ausgänge offen und das Relais zu. So verschiebt sich die Grenze nur auf 42,9 V
    'U2': dict(wert='TPS3701DDCR', typ='TI, Spannungswächter 0,75 %, SOT-23-6', fp='Package_TO_SOT_SMD:SOT-23-6_Handsoldering',
               pins={'1': 'B_K1', '2': 'M', '3': 'UV', '4': 'OV', '5': 'V12', '6': 'B_K1'}, preis=1.6),
    'R3': w('1 M', 'BAT', 'UV', 'Metallfilm 0,1 %, 25 ppm/K', preis=0.6), 'R5': w('12,4 k', 'UV', 'OV'), 'R12': w('12,4 k', 'UV', 'OV'), 'R4': w('9,53 k', 'OV', 'M', 'Metallfilm 0,1 %, 25 ppm/K', preis=0.6),
    'C3': c('100 n', 'OV', 'M', 'Keramik X7R 50 V', 50),
    'D4': d('1.5KE33A', 'S+', 'M', 'Schutzdiode, sperrt bis 28 V', D201, 0.6), 'D5': d('P6KE51A', 'B+', 'M', 'Schutzdiode, sperrt bis 43,6 V', D15, 0.3),
    'R6': w('10 k', 'B+', 'M'),
    # Erkennung: 1,235 V und Temperaturfühler am Akku. Blick auf die flache Seite, Beine nach unten: frei, Kathode, Anode (TI SLVS075J, S. 3)
    'D6': dict(wert='LM385BLP-1-2', typ='TI, Referenz 1,235 V, TO-92', fp=T92, pins={'1': 'NC', '2': 'R', '3': 'NT'}, preis=0.9),
    'J2': stecker('Fühler 1 für die Station', 'NT', 'M'), 'D9': d('P6KE33A', 'R', 'M', 'Schutzdiode gegen Entladungen, sperrt bis 28,2 V', D15, 0.3),      # mit halb so viel Kapazität wie eine für 15 V
    # Verbindung zum Rechner, getrennt durch Optokoppler
    'U3': dict(wert='PC817X3NSZ1B', typ='Sharp PC817 Rang C, Optokoppler 5 kV, DIP-4', fp=DIP4, pins={'1': 'O_ST', '2': 'GND_U', '3': 'M', '4': 'R'}, preis=0.3, rolle='STOP'),
    'U4': dict(wert='PC817X3NSZ1B', typ='Sharp PC817 Rang C, Optokoppler 5 kV, DIP-4', fp=DIP4, pins={'1': 'O_HO', '2': 'GND_U', '3': 'M', '4': 'B_K1'}, preis=0.3, rolle='HOLD'),
    'U5': dict(wert='PC817X3NSZ1B', typ='Sharp PC817 Rang C, Optokoppler 5 kV, DIP-4', fp=DIP4, pins={'1': 'O_DA', '2': 'M', '3': 'GND_U', '4': 'DA'}, preis=0.3, rolle='Station liefert'),
    'R7': w('330', 'STOP', 'O_ST'), 'R8': w('330', 'HOLD', 'O_HO'), 'R9': w('2,2 k', 'S+', 'S_Z'), 'R11': w('10 k', '3V3_U', 'DA'),
    # Erst ab rund 13,5 V gilt: Die Station liefert
    'D7': d('12 V', 'S_Z', 'O_DA', 'Zenerdiode BZX55C12', D35, 0.1),
    'U6': pico(V3='3V3_U', GND='GND_U', GP14='STOP', GP15='HOLD', GP16='DA', GP26='NT2'),
    'R10': w('4,7 k', '3V3_U', 'NT2'), 'C4': c('100 n', 'NT2', 'GND_U', 'Keramik X7R 50 V', 50), 'J3': stecker('Fühler 2 für den Rechner', 'NT2', 'GND_U'),
}

W = {
    # X5 ist ein Stecker: An gleichen Klemmen hinge der 12-V-Wandler leicht an D2, die keinen Kühlkörper hat
    'X1': klemme('von PMU J9', 'J9P', 'N9'), 'X2': klemme('von PMU J10', 'J10P', 'N10'), 'X3': klemme('vom Wandler 24/48, 43 V', 'V43', 'N9'),
    'X4': klemme('zum 12-V-Wandler', 'A12', 'N9'), 'X5': stecker_gross('zum 5-V-Wandler', 'A5', 'N10'), 'X6': stecker('Fernschalter des 24/48 (H, L)', 'FH', 'FL'),
    'D1': dict(wert='STPS20H100CFP', typ='ST, zwei Schottky 100 V, 10 A, Kühlfahne isoliert', fp=T220F, pins={'1': 'J9P', '2': 'A12', '3': 'V43'}, preis=1.3, grenze=100, kuehler=True),
    'D2': dict(wert='STPS20H100CFP', typ='ST, zwei Schottky 100 V, 10 A, Kühlfahne isoliert', fp=T220F, pins={'1': 'J10P', '2': 'A5', '3': 'V43'}, preis=1.3, grenze=100),
    # Fernschalter: 6 bis 15 mA durch die Leuchtdiode von U1, nötig sind bei 60 Grad höchstens 5,5 mA (Panasonic ASCTB126E); aus unter rund 20 V
    'D3': d('20 V', 'J9P', 'Z1', 'Zenerdiode 1N4747A, 1 W', D41, 0.15), 'R1': w('1,5 k', 'Z1', 'O_F'),
    'U1': dict(wert='AQY212EH', typ='Panasonic PhotoMOS 60 V, 5 kV, DIP-4', fp=DIP4, pins={'1': 'O_F', '2': 'N9', '3': 'FL', '4': 'FH'}, preis=2.5, grenze=60),
}

PLATINEN = {'S': S, 'L': L, 'W': W}
NAMEN = {'S': 'Stationsplatine', 'L': 'Ladebaustein', 'W': 'Weiche'}
# Gruppen, zwischen denen es nur die genannten trennenden Bauteile gibt
TRENNUNG = {'L': ({'M', 'B+', 'S+', 'S_W', 'BAT', 'AKKU', 'R', 'V12', 'TH', 'UV', 'OV', 'K_C', 'B_K1', 'B_Z', 'B_A', 'B_K', 'NT', 'O_DA', 'S_Z'}, {'GND_P', '3V3_P', 'SIG'},
                  {'GND_U', '3V3_U', 'STOP', 'HOLD', 'DA', 'NT2', 'O_ST', 'O_HO'}), 'W': ({'J9P', 'N9', 'J10P', 'N10', 'V43', 'A12', 'A5', 'Z1', 'O_F'}, {'FH', 'FL'})}
# Am Akku, AKKU noch vor der Sicherung: auf der Platine 2 mm Abstand zu allem anderen
AKKUNETZE = {'L': {'AKKU', 'BAT', 'B_K'}}
TRENNER = {'L': {'U1', 'U3', 'U4', 'U5'}, 'W': {'U1'}}

# Was nicht auf einer Platine sitzt
SONST = (('Netzteil 24 V, 8,3 A', 'Mean Well OWA-200E-24', 1, 67, 'Schutzklasse II, EN 60335-1'), ('Ladegerät 42 V, 2 A', 'das mitgelieferte', 1, 0, 'vorhanden'),
         ('Getrennter Wandler', 'Victron Orion-Tr 24/48-2,5', 1, 69, 'vor dem Einbau auf 43,0 V stellen'), ('Messmodul', 'Adafruit 5832 (INA228)', 1, 18, 'zu X4 und J1 der Stationsplatine; die Brücke VBUS auf dem Modul bleibt offen'),
         ('Federkontakt', 'PTR 1060/G, 24 A, 5,5 mm Federweg', 8, 8, 'zwei je Streifen'), ('Kontaktstreifen', 'Messing vernickelt, 110 x 18 x 2 mm', 4, 3, 'geschätzt'),
         ('Thermoschalter', 'KSD9700, öffnet bei 70 Grad, isoliert', 2, 1, 'in Reihe in der Leitung R, an den Kontakten S+ und Minus'),
         ('Thermoschalter', 'KSD9700, öffnet bei 45 Grad, isoliert', 1, 1, 'auf den Akku geklebt, an J4 des Ladebausteins'),
         ('Leuchtdiode rot/grün/blau', '5 mm, gemeinsame Kathode, matt, mit Kabel an J2', 1, 0.5, 'im Deckel der Station'),
         ('Fühler', 'Vishay NTCALUG02A472FA, 4,7 kOhm, 1 %', 2, 4, 'außen auf den Akku geklebt; gegen die Öse bis 1500 V isoliert'), ('XLR-Einbaubuchse und -Stecker, 3-polig', 'Neutrik', 1, 12, 'für Ladegerät und Akku; Belegung vorher messen'),
         ('XLR-Einbaubuchse, 4-polig', 'Neutrik', 1, 6, 'für das Netzteil'), ('Kühlkörper', 'Fischer SK 104 25,4 STS, 14 K/W, mit zwei Lötstiften, zum Anschrauben', 4, 2, 'KK1, KK2; nicht STC, der ist für Federklammern'),
         ('Schraube M3 x 12, Mutter, Federring, etwas Wärmeleitpaste', 'Stahl', 4, 0.5, 'für die Kühlkörper'),
         ('Isolierscheibe und Isolierbuchse TO-220', 'Silikon', 1, 0.5, 'für Q1 der Station: Seine Kühlfahne führt Spannung'),
         ('Isolierende Zwischenlage', 'Polycarbonat oder Hartpapier, 1 mm, 126 x 120 mm', 1, 1, 'unter den Ladebaustein'), ('Kabelbinder', '2,5 mm breit', 2, 0.1, 'halten die USB-Kabel der beiden Pico an der Platine'),
         ('Buchse für das Kabel', 'AMASS XT30U-F', 2, 1.0, 'am Akku und am Netzteil'), ('Abstandshalter aus Kunststoff', 'M3 x 10, mit Kunststoffschrauben', 8, 0.3, 'für die zwei Platinen im Roboter: Metall könnte das Lademinus mit dem Gestell verbinden. Unten stehen die Stifte des Relais 4 mm heraus'),
         ('Abstandshalter aus Kunststoff', 'M3 x 5', 4, 0.3, 'für die Stationsplatine, vor der Rückwand aus Holz oder Kunststoff'),
         ('Leiterplatten, unbestückt', 'drei Typen', 1, 25, 'geschätzt, je fünf Stück'), ('Gehäuse gedruckt, Kabel, Schrauben, Federn', '', 1, 35, 'geschätzt'))


def netze(teile):
    alle = defaultdict(list)
    for ref, t in teile.items():
        for pin, netz in t['pins'].items():
            if netz != 'NC':
                alle[netz].append((ref, pin))
    return alle


def pruefen():
    fehler = []
    for name, teile in PLATINEN.items():
        n = netze(teile)
        fehler += [f'{name}: Netz {netz} hat nur {stellen}' for netz, stellen in n.items() if len(stellen) < 2]
        for ref, t in teile.items():
            if 'grenze' in t:
                hoch = max(SPANNUNG[name].get(x, 0) for x in t['pins'].values())
                if hoch > t['grenze']:
                    fehler.append(f'{name}: {ref} ({t["wert"]}) verträgt {t["grenze"]} V, kann aber {hoch} V bekommen')
        for gruppe in TRENNUNG.get(name, ()):
            for ref, t in teile.items():
                drin = {x for x in t['pins'].values() if x != 'NC'}
                if drin & gruppe and drin - gruppe and ref not in TRENNER[name]:
                    fehler.append(f'{name}: {ref} verbindet getrennte Gruppen: {sorted(drin)}')
        if name in TRENNUNG and set(n) - set().union(*TRENNUNG[name]):
            fehler.append(f'{name}: ohne Gruppe {sorted(set(n) - set().union(*TRENNUNG[name]))}')
    return fehler


def stueckliste(pfad):
    zeilen, summe = [], 0.0
    for name, teile in PLATINEN.items():
        gleich = defaultdict(list)
        for ref, t in teile.items():
            gleich[t['wert'], t['typ'], t['preis']].append(ref)
        for (wert, typ, preis), refs in gleich.items():
            zeilen.append((NAMEN[name], ' '.join(refs), len(refs), wert, typ, f'{preis:.2f}', f'{preis * len(refs):.2f}',
                           'nur bei Bedarf' if all(teile[r].get('option') for r in refs) else ''))
            summe += preis * len(refs)
    for was, typ, anzahl, preis, hinweis in SONST:
        zeilen.append(('außerhalb', '', anzahl, was, typ, f'{preis:.2f}', f'{preis * anzahl:.2f}', hinweis))
        summe += preis * anzahl
    with open(pfad, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f, delimiter=';').writerows([('Platine', 'Bezeichnung', 'Anzahl', 'Wert', 'Typ', 'Einzelpreis etwa (Euro)', 'Summe etwa (Euro)', 'Hinweis'), *zeilen])
    return summe


if __name__ == '__main__':
    fehler = pruefen()
    print('\n'.join(fehler) or 'Netzliste in Ordnung')
    for name, teile in PLATINEN.items():
        print(f'{NAMEN[name]}: {len(teile)} Bauteile, {len(netze(teile))} Netze')
    print(f'Alles zusammen etwa {stueckliste(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stueckliste.csv")):.0f} Euro')
    raise SystemExit(bool(fehler))
