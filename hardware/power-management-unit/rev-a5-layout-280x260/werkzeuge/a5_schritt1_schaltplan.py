#!/usr/bin/env python3
"""A5 Schritt 1: Schaltplanänderungen gegenüber A4. Diese Listen sind die maßgebliche Aufstellung.

Aufruf:  python3 a5_schritt1_schaltplan.py <kicad-ordner>

Räder und Lift bekommen einen eigenen Schalter hinter dem Motion-Schalter (Entscheidung des Projektinhabers vom
2026-12-27, Entwurf unter ../../reviews/2026-12-27-eigener-schalter-raeder-lift). Ändert nur Schaltplan- und
Symboldateien, nicht die Leiterplatte. Nicht wiederholbar: bricht ab, wenn das Blatt schon existiert.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..', 'rev-a4-layout-280x260', 'werkzeuge')))
import a4_schritt1_schaltplan as S4  # noqa: E402
from a4_schaltplan_lib import SchaltplanA4, uid  # noqa: E402

BLATT_S, BLATT_F, DATUM = '13_a5_schalter', '14_a5_freigabe', '2026-12-31'
YAGEO, MURATA, KEMET, TDK = S4.YAGEO, S4.MURATA, S4.KEMET, S4.TDK
C0603, C0805, C1206, C1210 = S4.C0603, S4.C0805, S4.C1206, S4.C1210
BUS, ZWEIG, GND, LOG = 'MOTION_BUS_P', 'DRIVE_BUS_P', 'BATT_N', 'LOGIC_GND'
K100HV = ('100nF100V X7R soft', 'C0805X104K1RACTU')
K100C0G = ('100nF100V5% C0G soft only', 'C3216C0G2A104J160AE')


def R(ref, value, mpn, a, b, footprint=S4.R0805):
    return S4.R(ref, value, mpn, a, b, 'A5-01', footprint=footprint)


def C(ref, value, mpn, a, b, url=KEMET, footprint=C0805):
    return S4.C(ref, value, mpn, a, b, 'A5-01', url=url, footprint=footprint)


def TP(ref, netz):
    d = S4.TP(ref, netz)
    d['id'] = 'A5-01'
    return d


# ---- Leistung: Messwiderstand, Transistor, Stützung vor dem Schalter, Freilauf und Entladung dahinter ----
LEISTUNG = [
    dict(ref='RSH3', value='2mR 1% four-terminal 6W@70C terminal', footprint='PMU_RevA:CSS4J_4026_Kelvin', mpn='CSS4J-4026K-2L00F',
         source_url='https://www.bourns.com/docs/product-datasheets/css4j-4026.pdf',
         pins={'1': BUS, '2': 'DRIVE_KELVIN_P', '3': 'DRIVE_KELVIN_N', '4': 'DRIVE_SENSED_P'},
         pin_names={'1': 'FORCE_P', '2': 'SENSE_P', '3': 'SENSE_N', '4': 'FORCE_N'}, id='A5-01'),
    dict(ref='Q601', value='100V N-MOS 1.36mR@25C linear-mode', footprint='PMU_RevA:CCPAK1212_SOT8000A', mpn='PSMN1R4-100ASEJ',
         source_url='https://assets.nexperia.com/documents/data-sheet/PSMN1R4-100ASE.pdf',
         pins={'1': 'Q601_G', **{str(i): ZWEIG for i in range(2, 7)}, **{str(i): 'DRIVE_SENSED_P' for i in range(7, 14)}},
         pin_names={'1': 'G', **{str(i): 'S' for i in range(2, 7)}, **{str(i): 'D' for i in range(7, 14)}}, pin_types={'1': 'input'}, id='A5-01'),
    *[C(f'C60{i}', '4.7uF100V X7S soft', 'C3225X7S2A475K200AE', BUS, GND, TDK + 'C3225X7S2A475K200AE', C1210) for i in range(1, 5)],
    dict(ref='D601', value='43V standoff TVS 1500W', footprint='Diode_SMD:D_SMC', mpn='SMCJ43A',
         source_url='https://www.littelfuse.com/~/media/electronics/datasheets/tvs_diodes/littelfuse_tvs_diode_smcj_datasheet.pdf.pdf',
         pins={'1': ZWEIG, '2': GND}, pin_names={'1': 'K', '2': 'A'}, id='A5-01'),
    C('C605', *K100HV, ZWEIG, GND),
    # zwei parallel: Der offene Zweig muss auch mit 5,6 mF am Lift-Wandler in 2 s um 0,4 V fallen, sonst gilt der Schalter als defekt
    *[R(r, '22.0k 0.1% drive-branch discharge', 'RT1206BRD0722KL', ZWEIG, GND, footprint='Resistor_SMD:R_1206_3216Metric') for r in ('R601', 'R631')],
]
# ---- Treiber: Werte wie an U2, nur Gate-Widerstand, Rampe, Zeitglied und Bootstrap sind für einen Transistor gewählt ----
TREIBER = [
    dict(ref='U601', value='TPS48111L-Q1', footprint='PMU_RevA:VSSOP_DGX19_3x5.1_P0.5_Missing16', mpn='TPS48111LQDGXRQ1',
         source_url='https://www.ti.com/lit/ds/symlink/tps4811-q1.pdf',
         pins={'1': 'DRIVE_UVLO', '2': GND, '3': 'DRIVE_INP', '4': None, '5': 'DRIVE_FLT_U601', '6': GND, '7': 'DRIVE_IMON', '8': 'DRIVE_IWRN',
               '9': 'DRIVE_TMR', '10': GND, '11': None, '12': 'DRIVE_BST', '13': ZWEIG, '14': 'DRIVE_GATE_DRIVE', '15': 'DRIVE_PU',
               '17': 'DRIVE_CSN_F', '18': 'DRIVE_CS_P', '19': 'DRIVE_ISCP', '20': 'DRIVE_VS'},
         pin_names={'1': 'EN_UVLO', '2': 'INP_G', '3': 'INP', '4': 'FLT_T_N', '5': 'FLT_I_N', '6': 'GND', '7': 'IMON', '8': 'IWRN', '9': 'TMR',
                    '10': 'DIODE', '11': 'G', '12': 'BST', '13': 'SRC', '14': 'PD', '15': 'PU', '17': 'CS-', '18': 'CS+', '19': 'ISCP', '20': 'VS'},
         pin_types={'1': 'input', '2': 'input', '3': 'input', '4': 'open_collector', '5': 'open_collector', '6': 'power_in', '7': 'output', '8': 'input',
                    '10': 'input', '11': 'output', '12': 'output', '14': 'output', '15': 'output', '17': 'input', '18': 'input', '19': 'input', '20': 'power_in'},
         id='A5-01'),
    R('R602', '100R', 'RC0805FR-07100RL', BUS, 'DRIVE_VS'),
    C('C606', *K100HV, 'DRIVE_VS', GND), C('C607', *K100HV, 'DRIVE_VS', GND),
    C('C608', '4.7uF25V X7R soft', 'C1206X475K3RACTU', 'DRIVE_BST', ZWEIG, footprint=C1206),
    R('R603', '100K 1%', 'RC0805FR-07100KL', 'DRIVE_PU', 'DRIVE_GATE_DRIVE'),
    C('C609', '47nF100V5% C0G', 'C1206C473J1GACTU', 'DRIVE_GATE_DRIVE', 'DRIVE_GATE_RC', 'https://yageogroup.com/download/specsheet/C1206C473J1GACTU', C1206),
    R('R604', '4.7k', 'RC0805FR-074K7L', 'DRIVE_GATE_RC', GND),
    R('R605', '33R 1%', 'RC0805FR-0733RL', 'DRIVE_GATE_DRIVE', 'Q601_G'),
    R('R606', '1M 1%', 'RC0805FR-071ML', 'Q601_G', ZWEIG),
    dict(ref='D602', value='BZT52C15 15V', footprint='Diode_SMD:D_SOD-123', mpn='BZT52C15-7-F', source_url='https://www.diodes.com/assets/Datasheets/ds18004.pdf',
         pins={'1': 'DRIVE_GATE_DRIVE', '2': ZWEIG}, pin_names={'1': 'K', '2': 'A'}, id='A5-01'),
    R('R607', '4R7 1%', 'RC0805FR-074R7L', 'DRIVE_KELVIN_N', 'DRIVE_CSN_F'),
    R('R608', '4R7 1%', 'RC0805FR-074R7L', 'DRIVE_KELVIN_P', 'DRIVE_CSP_F'),
    C('C610', *K100C0G, 'DRIVE_CSN_F', GND, TDK + 'C3216C0G2A104J160AE', C1206),
    C('C611', *K100C0G, 'DRIVE_CSP_F', GND, TDK + 'C3216C0G2A104J160AE', C1206),
    C('C612', '10nF50V5% C0G', 'C0805C103J5GACTU', 'DRIVE_CS_P', 'DRIVE_CSN_F'),
    C('C613', '1nF50V5% C0G', 'C0805C102J5GACTU', 'DRIVE_ISCP', 'DRIVE_CSN_F'),
    R('R609', '100R 0.1% 25ppm/K', 'RT0805BRD07100RL', 'DRIVE_CSP_F', 'DRIVE_CS_P'),
    R('R610', '2K74 0.1% 25ppm/K', 'RT0805BRD072K74L', 'DRIVE_CSP_F', 'DRIVE_ISCP'),
    R('R611', '39K7 0.1% 25ppm/K', 'RT0805BRD0739K7L', 'DRIVE_IWRN', GND),
    R('R612', '100K 0.1% 25ppm/K', 'RT0805BRD07100KL', 'DRIVE_TMR', GND),
    C('C614', '1uF 50V X7R', 'GRM21BR71H105KA12L', 'DRIVE_TMR', GND, MURATA),
    R('R613', '10K 0.1% 25ppm/K', 'RT0805BRD0710KL', 'DRIVE_IMON', GND),
    R('R614', '226K 0.1% 25ppm/K', 'RT0805BRD07226KL', BUS, 'DRIVE_UVLO'),
    R('R615', '10K 0.1% 25ppm/K', 'RT0805BRD0710KL', 'DRIVE_UVLO', GND),
    C('C615', '100n 50V X7R', 'CC0805KRX7R9BB104', 'DRIVE_UVLO', GND, YAGEO),
    R('R616', '10k', 'RC0805FR-0710KL', 'DRIVE_GATE_EN', 'DRIVE_INP'),
    R('R617', '100K 1%', 'RC0805FR-07100KL', 'DRIVE_INP', GND),
    R('R618', '1k', 'RC0805FR-071KL', 'DRIVE_FLT_N', 'DRIVE_FLT_U601'),
    S4.QUELLE(13, 'DRIVE_VS'),
]
# ---- Freigabe, Rückmeldung, Messpunkte ----
STEUERUNG = [
    # Der Not-Halt kommt unmittelbar von U61, die zweite Bedingung vom Freigabespeicher U27; 10k davor schützen beide Leitungen vor
    # einem defekten U602, 100k dahinter halten den Eingang bei einer Unterbrechung auf „aus“
    dict(ref='U602', value='SN74LVC1G11DBVR', footprint='Package_TO_SOT_SMD:SOT-23-6', mpn='SN74LVC1G11DBVR',
         source_url='https://www.ti.com/lit/ds/symlink/sn74lvc1g11.pdf',
         pins={'1': 'ESP_DRIVE_REQUEST', '2': LOG, '3': 'DRIVE_ARMED_IN', '4': 'DRIVE_GATE_EN', '5': 'V3V3', '6': 'DRIVE_PERMIT_IN'},
         pin_names={'1': 'A', '2': 'GND', '3': 'B', '4': 'Y', '5': 'VCC', '6': 'C'},
         pin_types={'1': 'input', '2': 'power_in', '3': 'input', '4': 'output', '5': 'power_in', '6': 'input'}, id='A5-02'),
    C('C616', '100n 50V X7R', 'CC0805KRX7R9BB104', 'V3V3', LOG, YAGEO),
    R('R619', '100k', 'RC0805FR-07100KL', 'ESP_DRIVE_REQUEST', LOG),
    R('R620', '10k', 'RC0805FR-0710KL', 'MOTION_ARMED', 'DRIVE_ARMED_IN'),
    R('R628', '100k', 'RC0805FR-07100KL', 'DRIVE_ARMED_IN', LOG),
    R('R621', '10k', 'RC0805FR-0710KL', 'MOTION_PERMIT', 'DRIVE_PERMIT_IN'),
    R('R629', '100k', 'RC0805FR-07100KL', 'DRIVE_PERMIT_IN', LOG),
    R('R622', '10k', 'RC0805FR-0710KL', 'DRIVE_GATE_EN', LOG),
    # Teiler wie bei System- und Motion-Bus: zwei Widerstände in Reihe, damit ein Schluss in einem nicht 42 V an U65 und den ESP32 legt
    R('R630', '100K 0.1% 25ppm/K', 'RT0805BRD07100KL', ZWEIG, 'DRIVE_DIV_MID'),
    R('R623', '100K 0.1% 25ppm/K', 'RT0805BRD07100KL', 'DRIVE_DIV_MID', 'DRIVE_BUS_DIV'),
    R('R624', '6.98k 0.1% 25ppm/K', 'RT0805BRD076K98L', 'DRIVE_BUS_DIV', LOG),
    C('C617', '1n', 'C0805C102J5GACTU', 'DRIVE_BUS_DIV', LOG),
    R('R625', '100k', 'RC0805FR-07100KL', 'DRIVE_BUS_ADC', LOG),
    C('C618', '100nF 50V', 'CC0603KRX7R9BB104', 'DRIVE_BUS_ADC', LOG, YAGEO, C0603),
    R('R626', '10k', 'RC0805FR-0710KL', 'V3V3', 'DRIVE_FLT_N'),
    # 10k statt 100k wie an U2: IO20 hat beim Start einen inneren Pull-up, ein Fehler (Low) bliebe sonst ungelesen
    R('R627', '10k', 'RC0805FR-0710KL', 'DRIVE_FLT_N', 'DRIVE_FLT_ESP_N'),
    TP('TP47', ZWEIG), TP('TP48', 'DRIVE_GATE_EN'), TP('TP49', 'DRIVE_FLT_N'),
]
NEU = LEISTUNG + TREIBER + STEUERUNG

# ---- vorhandene Bauteile mit neuem Wert (ref, wert, mpn, datenblatt, kennung) ----
# U3 begrenzt auf 18 kOhm / R40 = 5,83 A statt 3,36 A: 130 W am 12-V-Wandler für Rechner und L2 (Projektinhaber, 2026-12-31). TI lässt
# 3 bis 30 kOhm zu.
WERTE = [('R40', '3K09 1%', 'RC0805FR-073K09L', YAGEO, 'A5-07')]

# ---- vorhandene Pins: umhängen (ref, pin, netz, kennung) und erstmals anschließen (ref, pin, netz, pintyp) ----
UMHAENGEN = [('J7', '1', ZWEIG, 'A5-01'), ('J8', '1', ZWEIG, 'A5-01'), ('U65', '10', 'SW_RESET_N', 'A5-02')]
ANSCHLIESSEN = [('U10', '16', 'ESP_DRIVE_REQUEST', 'output'), ('U10', '15', 'DRIVE_BUS_ADC', 'input'), ('U10', '14', 'DRIVE_FLT_ESP_N', 'input'),
                ('U65', '9', 'DRIVE_BUS_DIV', 'passive'), ('U65', '8', 'DRIVE_BUS_ADC', 'passive')]
PINNAMEN = [('J7', '1', ZWEIG), ('J8', '1', ZWEIG)]
# Schnittstelle der Hilfen von A4
DATENBLATT, FOOTPRINT, NICHT_BESTUECKEN, ENTFAELLT = [], [], [], []


def sym_uuid(ref):
    return uid('component:' + ref)


def sheet_uuid(ref):
    return uid('sheet:' + (BLATT_F if ref in {c['ref'] for c in STEUERUNG} else BLATT_S))


def deckblatt(sp):
    """Die zwei neuen Blätter passen als flache Kästen unter die vorhandenen; dazu die Zeile mit dem Weg des Stroms."""
    f = 'HomeMy_PMU_RevA.kicad_sch'
    t = sp.files[f]
    for x, name in ((25, BLATT_S), (207, BLATT_F)):
        for alt, neu in ((f'(sheet (at {x} 392) (size 163 34)', f'(sheet (at {x} 383) (size 163 20)'), (f'"{name}" (at {x} 390 0)', f'"{name}" (at {x} 381 0)'),
                         (f'"{name}.kicad_sch" (at {x} 429 0)', f'"{name}.kicad_sch" (at {x} 406 0)')):
            assert t.count(alt) == 1, alt
            t = t.replace(alt, neu)
    alt = 'MOTION_BUS_P -> passive arms / drive / lift converter / independent analog brake chopper'
    assert t.count(alt) == 1
    sp.files[f] = t.replace(alt, 'MOTION_BUS_P -> passive arms / independent analog brake chopper | RSH3 -> Q601 -> DRIVE_BUS_P -> drive / lift converter')


def main():
    kicad = sys.argv[1]
    sp = SchaltplanA4(kicad)
    for ref, value, mpn, url, _ in WERTE:
        sp.set_value(ref, value, mpn=mpn, datasheet=url)
    for ref, pin, net, _ in UMHAENGEN:
        sp.set_pin_net(ref, pin, net)
    for ref, pin, net, typ in ANSCHLIESSEN:
        sp.connect_nc(ref, pin, net, typ)
    for ref, pin, name in PINNAMEN:
        sp.set_pin_name(ref, pin, name)
    sp.add_sheet(BLATT_S, 'HomeMy PMU Rev A5 – Schalter für Räder und Lift', LEISTUNG + TREIBER, page=20)
    sp.add_sheet(BLATT_F, 'HomeMy PMU Rev A5 – Freigabe und Rückmeldung des Schalters', STEUERUNG, page=21)
    deckblatt(sp)
    for c in NEU:
        if c['ref'].startswith('TP'):
            S4.ohne_stueckliste(sp, c['ref'])
    sp.set_title_rev('A5', DATUM)
    sp.save()
    for line in sp.log:
        print(line)


if __name__ == '__main__':
    main()
