#!/usr/bin/env python3
"""A4 Schritt 1: Schaltplanänderungen gegenüber A3. Diese Listen sind die maßgebliche Aufstellung.

Aufruf:  python3 a4_schritt1_schaltplan.py [kicad-ordner]
         python3 a4_schritt1_schaltplan.py --liste      Tabelle für AENDERUNGSLISTE_A4.md ausgeben (ändert nichts)

Ändert nur Schaltplan- und Symboldateien, nicht die Leiterplatte. Nicht wiederholbar: Das Skript bricht ab,
wenn das Blatt 11_a4_leistung schon existiert. Die Nummern A4-xx verweisen auf AENDERUNGSLISTE_A4.md.
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from a4_schaltplan_lib import SchaltplanA4, uid  # noqa: E402

BLATT_L, BLATT_S = '11_a4_leistung', '12_a4_steuerung'
DATUM = '2026-12-23'
YAGEO = 'https://www.yageo.com/en/Product/Index/rchip'
MURATA = 'https://www.murata.com/en-us/products/capacitor/mlcc'
KEMET = 'https://search.kemet.com/'
TDK = 'https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no='
R0805, C0805 = 'Resistor_SMD:R_0805_2012Metric', 'Capacitor_SMD:C_0805_2012Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C1206, C1210 = 'Capacitor_SMD:C_1206_3216Metric', 'Capacitor_SMD:C_1210_3225Metric'
ESD = dict(value='TPD1E10B06', footprint='Diode_SMD:D_SOD-523', mpn='TPD1E10B06DYAR',
           source_url='https://www.ti.com/lit/ds/symlink/tpd1e10b06.pdf')
PTVS = dict(value='43V TVS 1kA 8/20us, observe pin 1', footprint='PMU_RevA:PTVS1_DFN8x6', mpn='PTVS1-043C-H',
            source_url='https://www.bourns.com/docs/product-datasheets/ptvs1-xxxc-h.pdf')
MC = 'PMU_RevA:Phoenix_MC_1,5_%d-GF-3.81_Randmontage'      # abgeleitet von der KiCad-Bauform, siehe randstecker()


def R(ref, value, mpn, a, b, id_, url=YAGEO, footprint=R0805):
    return dict(ref=ref, value=value, footprint=footprint, mpn=mpn, source_url=url, pins={'1': a, '2': b}, id=id_)


def C(ref, value, mpn, a, b, id_, url=MURATA, footprint=C0805):
    return dict(ref=ref, value=value, footprint=footprint, mpn=mpn, source_url=url, pins={'1': a, '2': b}, id=id_)


def D(ref, base, eins, zwei, id_):
    d = dict(base)
    d.update(ref=ref, pins={'1': eins, '2': zwei}, id=id_)
    return d


def QUELLE(nr, netz):
    return dict(ref=f'#PWR{nr:03d}', value=f'ERC source: {netz}', footprint='', mpn='', pins={'1': netz},
                pin_names={'1': 'PWR_FLAG'}, pin_types={'1': 'power_out'}, virtual=True, id='')


def TP(ref, netz):
    return dict(ref=ref, value=netz, footprint='TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm', mpn='', source_url='',
                pins={'1': netz}, id='A4-18')


# ---- vorhandene Bauteile: neue Werte (ref, wert, bestellnummer, datenblatt oder None, kennung) ----
K100 = ('100n 50V X7R', 'CC0805KRX7R9BB104', YAGEO)
K100_WEICH = ('100n 50V X7R soft', 'C0805X104K5RACTU', KEMET)
K100HV = ('100nF100V X7R soft', 'C0805X104K1RACTU', KEMET)
K1UHV = ('1uF100V X7S soft', 'C2012X7S2A105K125AE', TDK + 'C2012X7S2A105K125AE')
K4U7HV = ('4.7uF100V X7S soft', 'C3225X7S2A475K200AE', TDK + 'C3225X7S2A475K200AE')
WERTE = [
    # Leistungsteil
    *[(f'R{i}', '100R 1%', 'RC0805FR-07100RL', None, 'A4-03') for i in (7, 8, 9, 10)],
    ('R400', '4.7k', 'RC0805FR-074K7L', None, 'A4-03'),
    ('C251', '33nF50V5% C0G', 'GRM2165C1H333JA01D', MURATA, 'A4-03'),
    ('C21', *K1UHV, 'A4-04'), ('C26', *K1UHV, 'A4-04'), ('C1', *K1UHV, 'A4-06'),
    ('C11', '10nF50V5% C0G', 'C0805C103J5GACTU', KEMET, 'A4-05'),
    ('R29', '22k', 'RC0805FR-0722KL', None, 'A4-07'), ('R417', '22k', 'RC0805FR-0722KL', None, 'A4-07'),
    ('C300', *K4U7HV, 'A4-08'),
    ('R34', '360K 1%', 'RC0805FR-07360KL', None, 'A4-09'),
    # Not-Halt, Löschwege, Wecklogik
    ('R401', '120R', 'RC0805FR-07120RL', None, 'A4-11'), ('R239', '120R', 'RC0805FR-07120RL', None, 'A4-11'),
    ('R238', '3.0k', 'RC0805FR-073KL', None, 'A4-11'), ('R402', '10k', 'RC0805FR-0710KL', None, 'A4-11'),
    ('C243', '2.2uF 25V X7R', 'GRM21BR71E225KE11L', MURATA, 'A4-11'),
    # Pull-up an FLT_T von U2: Bei einer Brücke von Pin 3 nach Pin 4 bleibt INP mit 47k unter 0,55 V, mit 10k wären es 1,5 V
    ('R230', '47k', 'RC0805FR-0747KL', YAGEO, 'A4-10'),
    ('J22', 'STOP loop 3.3V, dry contact only', '1827871', 'https://www.phoenixcontact.com/en-pc/products/1827871', 'A4-11'),
    ('J20', 'Power button, dry contact only', '1827868', 'https://www.phoenixcontact.com/en-pc/products/1827868', 'A4-14'),
    ('U17', 'TPS3839G18DBZR', 'TPS3839G18DBZR', None, 'A4-20'),
    ('R215', '10k', 'RC0805FR-0710KL', None, 'A4-20'),
    # eFuses
    *[(r, '137K 0.1% 25ppm/K', 'RT0805BRD07137KL', None, 'A4-20') for r in ('R41', 'R47', 'R51', 'R57')],
    ('R46', '100K 1%', 'RC0805FR-07100KL', None, 'A4-20'), ('R56', '100K 1%', 'RC0805FR-07100KL', None, 'A4-20'),
    ('R40', '5K36 1%', 'RC0805FR-075K36L', YAGEO, 'A4-20'),
    # Analogeingänge
    ('R252', '6.98k 0.1% 25ppm/K', 'RT0805BRD076K98L', None, 'A4-20'), ('R256', '6.98k 0.1% 25ppm/K', 'RT0805BRD076K98L', None, 'A4-20'),
    *[(r, '100K 0.1% 25ppm/K', 'RT0805BRD07100KL', None, 'A4-20') for r in ('R250', 'R251', 'R254', 'R255')],
    *[(r, '47k', 'RC0805FR-0747KL', YAGEO, 'A4-20') for r in ('R260', 'R261', 'R324', 'R404')],
    ('R414', '22k', 'RC0805FR-0722KL', None, 'A4-20'), ('R225', '15k', 'RC0805FR-0715KL', None, 'A4-20'),
    ('TH20', '10k NTC B3380 1%', 'NCU18XH103F60RB', 'https://www.murata.com/en-us/products/thermistor/ntc', 'A4-20'),
    ('TH21', '10k NTC B3380 1%', 'NCU18XH103F60RB', 'https://www.murata.com/en-us/products/thermistor/ntc', 'A4-20'),
    ('R202', '178k 1%', 'RC0805FR-07178KL', None, 'A4-19'),
    ('R246', '1k', 'RC0805FR-071KL', None, 'A4-20'),
    ('J21', 'HTSW-105-07-G-S', 'HTSW-105-07-G-S', 'https://www.samtec.com/products/htsw', 'A4-16'),
    ('R226', '2.2k', 'RC0805FR-072K2L', None, 'A4-20'), ('R227', '2.2k', 'RC0805FR-072K2L', None, 'A4-20'),
    # Bremschopper
    ('C305', '2.2nF 50V5% C0G', 'GRM1885C1H222JA01D', MURATA, 'A4-20'),
    ('C306', '100pF 50V5% C0G', 'CC0603JRNPO9BN101', YAGEO, 'A4-20'),
    ('R329', '10k', 'RC0805FR-0710KL', YAGEO, 'A4-20'),
    ('D416', 'BAV199 low leakage', 'BAV199LT1G', 'https://www.onsemi.com/pdf/datasheet/bav199lt1-d.pdf', 'A4-20'),
    # CAN-Schirm
    ('C245', '4.7n 1kV X7R', 'GRM31BR73A472KW01L', MURATA, 'A4-17'),
    ('R245', '1M 400V', 'RCV08051M00FKEA', 'https://www.vishay.com/docs/20054/rcve3.pdf', 'A4-17'),
    # Bezeichnung: elektrisch symmetrisch, mechanisch nicht
    ('D1', PTVS['value'], PTVS['mpn'], None, 'A4-22'), ('D2', PTVS['value'], PTVS['mpn'], None, 'A4-22'),
    # Lieferbare oder nicht auslaufende Nummern; Keramik an 42 V und 5 V mit weichen Anschlüssen
    *[(r, *K4U7HV, 'A4-20') for r in ('C408', 'C409', 'C410')],
    *[(r, *K100HV, 'A4-20') for r in ('C8', 'C200', 'C241')],
    *[(r, *K100_WEICH, 'A4-20') for r in ('C7', 'C207', 'C209', 'C236')],
    *[(r, '10n 100V X7R soft', 'C0805X103K1RACTU', KEMET, 'A4-20') for r in ('C202', 'C242')],
    ('C9', '4.7uF25V X7R soft', 'C1206X475K3RACTU', KEMET, 'A4-20'), ('C29', '4.7uF25V X7R soft', 'C1206X475K3RACTU', KEMET, 'A4-20'),
    # Zwangs-Aus von U16 bei gehaltenem Taster: 8,8 bis 23,3 s statt 4,0 bis 10,6 s, damit die Arme vorher liegen
    ('C204', '2.2u 50V X7R soft', 'C2012X7R1H225K125AE', TDK + 'C2012X7R1H225K125AE', 'A4-26'),
    ('C254', '1u 50V X7R soft', 'C2012X7R1H105K125AE', TDK + 'C2012X7R1H105K125AE', 'A4-20'),
    ('C22', '1uF100V X7R soft', 'C1210X105K1RACTU', KEMET, 'A4-20'), ('C27', '1uF100V X7R soft', 'C1210X105K1RACTU', KEMET, 'A4-20'),
    *[(r, *K100, 'A4-20') for r in ('C205 C206 C208 C210 C211 C212 C213 C214 C215 C216 C217 C218 C219 C220 C221 C222 C223 C224 C225 C226 '
                                    'C227 C228 C229 C230 C231 C232 C233 C234 C235 C240 C255 C256 C257 C258 C403 C404').split()],
    *[(r, '100nF 50V', 'CC0603KRX7R9BB104', YAGEO, 'A4-20') for r in ('C248', 'C250', 'C252', 'C253', 'C302', 'C304', 'C307', 'C308', 'C310', 'C311')],
    ('C303', '2.2uF 25V X7R', 'GRM21BR71E225KE11L', MURATA, 'A4-20'), ('C309', '1uF 50V X7R', 'GRM21BR71H105KA12L', MURATA, 'A4-20'),
    *[(r, '10u 10V X5R', 'CL21A106KPFNNNE', 'https://www.samsungsem.com/global/product/passive-component/mlcc.do', 'A4-20') for r in ('C238', 'C239')],
    ('C237', '10u 10V X7R soft', 'C2012X7R1A106K125AE', TDK + 'C2012X7R1A106K125AE', 'A4-20'),
    ('Q43', 'BSS84AK', 'BSS84AK,215', 'https://assets.nexperia.com/documents/data-sheet/BSS84AK.pdf', 'A4-20'),
    ('R200', '4.99k 1%', 'AC2010FK-074K99L', YAGEO, 'A4-20'), ('R201', '4.99k 1%', 'AC2010FK-074K99L', YAGEO, 'A4-20'),
    ('R302', '160k 0.1% 25ppm/K', 'RT0805BRD07160KL', YAGEO, 'A4-20'), ('R303', '1.40k 0.1% 25ppm/K', 'RT0805BRD071K4L', YAGEO, 'A4-20'),
    ('R308', '174k 0.1% 25ppm/K', 'RT0805BRD07174KL', YAGEO, 'A4-20'), ('R325', '115k 0.1% 25ppm/K', 'RT0805BRD07115KL', YAGEO, 'A4-20'),
    ('R331', '681k 0.1% 25ppm/K', 'RT0805BRD07681KL', YAGEO, 'A4-20'), ('R332', '22.0k 0.1% motion-bulk discharge', 'RT1206BRD0722KL', YAGEO, 'A4-20'),
    ('R320', '2.20 1%', 'RC0805FR-072R2L', YAGEO, 'A4-20'),
    ('D63', '100V 10A resistor cable freewheel', 'MBR10100-E3/4W', None, 'A4-20'),
]
# falsche oder fehlende Datenblattfelder
DATENBLATT = [('C244', KEMET), ('C247', KEMET), ('C249', KEMET), ('C301', TDK + 'C3225X7R1E106K250AC'),
              ('D65', 'https://www.vishay.com/docs/85751/1n4148ws.pdf'), ('D66', 'https://www.vishay.com/docs/85751/1n4148ws.pdf')]
FOOTPRINT = [('C300', C1210), ('J22', MC % 3), ('J20', MC % 2),
             *[(r, C0603) for r in ('C248', 'C250', 'C252', 'C253')]]        # A4-15: unmittelbar an die Pins des ESP32
NICHT_BESTUECKEN = ['D40', 'J23']                      # A4-17, A4-16; Plätze bleiben
ENTFAELLT = ['D64', 'R219']                            # A4-08, A4-12 (an die Stelle von R219 tritt C510)

# ---- neue Bauteile, Blatt 11: Leistungsteil ----
LEISTUNG = [
    dict(ref='C501', value='220uF100V20% low-ESR, hand-solder after T2', footprint='Capacitor_THT:CP_Radial_D12.5mm_P5.00mm',
         mpn='EKYC101ELL221MK20S', source_url='https://www.chemi-con.co.jp/products/relatedfiles/capacitor/catalog/KYCLL-e.PDF',
         pins={'1': 'SYS_BUS_DAMP', '2': 'BATT_N'}, pin_names={'1': '+', '2': '-'}, id='A4-01'),
    R('R501', '0R15 1% 1W', 'WSL2512R1500FEA', 'SYS_BUS_P', 'SYS_BUS_DAMP', 'A4-01', url='https://www.vishay.com/docs/30100/wsl.pdf',
      footprint='Resistor_SMD:R_2512_6332Metric'),
    D('D501', PTVS, 'SYS_BUS_P', 'BATT_N', 'A4-04'),
    D('D502', PTVS, 'SYS_BUS_P', 'BATT_N', 'A4-04'),
    R('R502', '4R7 1%', 'RC0805FR-074R7L', 'MOTION_KELVIN_N', 'MOTION_CSN_F', 'A4-05'),
    R('R503', '4R7 1%', 'RC0805FR-074R7L', 'MOTION_KELVIN_P', 'MOTION_CSP_F', 'A4-05'),
    C('C502', '100nF100V5% C0G soft only', 'C3216C0G2A104J160AE', 'MOTION_CSN_F', 'BATT_N', 'A4-05', url=TDK + 'C3216C0G2A104J160AE', footprint=C1206),
    C('C503', '100nF100V5% C0G soft only', 'C3216C0G2A104J160AE', 'MOTION_CSP_F', 'BATT_N', 'A4-05', url=TDK + 'C3216C0G2A104J160AE', footprint=C1206),
    R('R504', '100R 1%', 'RC0805FR-07100RL', 'BATT_SENSED_P', 'MAIN_VS', 'A4-06'),
    dict(ref='D503', value='PMEG10020ELR 100V 2A', footprint='Diode_SMD:Nexperia_CFP3_SOD-123W', mpn='PMEG10020ELRX',
         source_url='https://assets.nexperia.com/documents/data-sheet/PMEG10020ELR.pdf', pins={'1': 'MAIN_VS', '2': 'MAIN_COMMON'},
         pin_names={'1': 'K', '2': 'A'}, id='A4-06'),
    C('C504', '1uF100V X7R soft', 'C3216X7R2A105K160AE', 'BATT_SENSED_P', 'BATT_N', 'A4-06', url=TDK + 'C3216X7R2A105K160AE', footprint=C1206),
    C('C505', '10nF50V5% C0G', 'C0805C103J5GACTU', 'MAIN_EN', 'BATT_N', 'A4-07', url=KEMET),
    dict(ref='D504', value='1N4148WS', footprint='Diode_SMD:D_SOD-323', mpn='1N4148WS-E3-08',
         source_url='https://www.vishay.com/docs/85751/1n4148ws.pdf', pins={'1': 'CHOP_IN', '2': 'MOTION_BUS_P'},
         pin_names={'1': 'K', '2': 'A'}, id='A4-08'),
    R('R505', '360K 1%', 'RC0805FR-07360KL', 'MOTION_PU', 'MOTION_GATE_DRIVE', 'A4-09'),
    C('C506', *K100HV[:2], 'MOTION_VS', 'BATT_N', 'A4-10', url=KEMET),
    R('R519', '10k', 'RC0805FR-0710KL', 'MOTION_GATE_EN', 'MOTION_INP_U2', 'A4-10'),
    R('R520', '1k', 'RC0805FR-071KL', 'MOTION_TEMP_FLT_N', 'MOTION_TFLT_U2', 'A4-10'),
    R('R521', '1k', 'RC0805FR-071KL', 'MOTION_FLT_N', 'MOTION_FLT_U2', 'A4-10'),
    R('R522', '10k', 'RC0805FR-0710KL', 'MAIN_KELVIN_P', 'MAIN_KELVIN_P_TP', 'A4-18'),
    R('R523', '10k', 'RC0805FR-0710KL', 'MAIN_KELVIN_N', 'MAIN_KELVIN_N_TP', 'A4-18'),
    R('R524', '10k', 'RC0805FR-0710KL', 'MOTION_KELVIN_P', 'MOTION_KELVIN_P_TP', 'A4-18'),
    R('R525', '10k', 'RC0805FR-0710KL', 'MOTION_KELVIN_N', 'MOTION_KELVIN_N_TP', 'A4-18'),
    dict(ref='D509', value='BZT52C5V1 AON clamp', footprint='Diode_SMD:D_SOD-123', mpn='BZT52C5V1-7-F',
         source_url='https://www.diodes.com/assets/Datasheets/ds18004.pdf', pins={'1': 'AON_3V3', '2': 'LOGIC_GND'},
         pin_names={'1': 'K', '2': 'A'}, id='A4-19'),
    QUELLE(11, 'MAIN_VS'), QUELLE(12, 'CHOP_IN'),
]
# ---- neue Bauteile, Blatt 12: Steuerteil ----
STEUERUNG = [
    # Not-Halt und Löschwege
    R('R506', '3.0k', 'RC0805FR-073KL', 'MOTION_PERMIT_RAW', 'LOGIC_GND', 'A4-11'),
    R('R507', '1k', 'RC0805FR-071KL', 'MOTION_CLEAR_N', 'MOTION_CLEAR_F', 'A4-12'),
    C('C507', '2.2nF 50V5% C0G', 'GRM1885C1H222JA01D', 'MOTION_CLEAR_F', 'LOGIC_GND', 'A4-12', footprint=C0603),
    R('R508', '33k', 'RC0805FR-0733KL', 'MOTION_CLEAR_F', 'LOGIC_GND', 'A4-12'),
    C('C508', *K100[:2], 'V3V3', 'LOGIC_GND', 'A4-12', url=YAGEO),
    R('R509', '1k', 'RC0805FR-071KL', 'MAIN_FAULT_SET_N', 'MAIN_FAULT_SET_F', 'A4-12'),
    C('C509', '2.2nF 50V5% C0G', 'GRM1885C1H222JA01D', 'MAIN_FAULT_SET_F', 'LOGIC_GND', 'A4-12', footprint=C0603),
    C('C510', '100nF 50V', 'CC0603KRX7R9BB104', 'ESP_CHIP_EN', 'LOGIC_GND', 'A4-12', url=YAGEO, footprint=C0603),
    R('R535', '100k', 'RC0805FR-07100KL', 'ESP_CHIP_EN', 'LOGIC_GND', 'A4-12'),
    R('R537', '33k', 'RC0805FR-0733KL', 'MAIN_FAULT_SET_F', 'LOGIC_GND', 'A4-12'),
    # Wecksignal über je 1k an U50 und U54: Eine Brücke zu 3,3 V an diesen Eingängen hält den Hauptschalter dann nicht mehr ein
    R('R534', '1k', 'RC0805FR-071KL', 'AON_WAKE_EN', 'AON_WAKE_U50', 'A4-13'),
    R('R538', '1k', 'RC0805FR-071KL', 'AON_WAKE_EN', 'AON_WAKE_U54', 'A4-13'),
    # Ableitwiderstände am Empfänger
    R('R510', '33k', 'RC0805FR-0733KL', 'MOTION_PERMIT', 'LOGIC_GND', 'A4-13'),
    R('R511', '33k', 'RC0805FR-0733KL', 'MOTION_LOCAL_OK', 'LOGIC_GND', 'A4-13'),
    R('R512', '33k', 'RC0805FR-0733KL', 'MOTION_FAULTS_OK', 'LOGIC_GND', 'A4-13'),
    R('R513', '33k', 'RC0805FR-0733KL', 'MOTION_ARMED', 'LOGIC_GND', 'A4-13'),
    R('R514', '100k', 'RC0805FR-07100KL', 'ESP_WDO_N', 'LOGIC_GND', 'A4-13'),
    R('R515', '22k', 'RC0805FR-0722KL', 'AON_RESET_N', 'LOGIC_GND', 'A4-13'),
    R('R516', '22k', 'RC0805FR-0722KL', 'PB_PRESSED', 'LOGIC_GND', 'A4-13'),
    R('R517', '22k', 'RC0805FR-0722KL', 'STARTUP_GRANT', 'LOGIC_GND', 'A4-13'),
    R('R518', '22k', 'RC0805FR-0722KL', 'WAKE_RAW_EN', 'LOGIC_GND', 'A4-13'),
    R('R536', '220k', 'RC0805FR-07220KL', 'MOTION_PERMIT_SENSE', 'LOGIC_GND', 'A4-13'),
    # Eingänge des ESP32
    C('C511', '1nF 50V5% C0G', 'GRM1885C1H102JA01D', 'MAIN_FAULT_ESP_N', 'LOGIC_GND', 'A4-15', footprint=C0603),
    C('C512', '1nF 50V5% C0G', 'GRM1885C1H102JA01D', 'BUTTON_INT_N', 'LOGIC_GND', 'A4-15', footprint=C0603),
    R('R526', '10k', 'RC0805FR-0710KL', 'TEMP_MAIN_SENSE', 'TEMP_MAIN_ADC', 'A4-15'),
    R('R527', '10k', 'RC0805FR-0710KL', 'TEMP_MOTION_SENSE', 'TEMP_MOTION_ADC', 'A4-15'),
    R('R528', '470R', 'RC0805FR-07470RL', 'CAN_RX_XCVR', 'CAN_RX', 'A4-15'),
    # CAN-Masse je Stecker
    R('R529', '100R', 'RC0805FR-07100RL', 'CAN_GND_OUT', 'LOGIC_GND', 'A4-17'),
    # Dienststecker J21
    R('R530', '1k', 'RC0805FR-071KL', 'UART_RX_CONNECTOR', 'UART_RX_SERVICE', 'A4-16'),
    R('R533', '470R', 'RC0805FR-07470RL', 'UART_TX_CONNECTOR', 'UART_TX_SERVICE', 'A4-16'),
    R('R531', '470R', 'RC0805FR-07470RL', 'BOOT_CONNECTOR', 'ESP_BOOT_N', 'A4-16'),
    R('R532', '220R', 'RC0805FR-07220RL', 'EN_CONNECTOR', 'ESP_CHIP_EN', 'A4-16'),
    D('D505', ESD, 'UART_RX_CONNECTOR', 'LOGIC_GND', 'A4-16'),
    D('D506', ESD, 'UART_TX_CONNECTOR', 'LOGIC_GND', 'A4-16'),
    D('D507', ESD, 'BOOT_CONNECTOR', 'LOGIC_GND', 'A4-16'),
    D('D508', ESD, 'EN_CONNECTOR', 'LOGIC_GND', 'A4-16'),
    # Messpunkte mit Loch
    TP('TP41', 'MOTION_ARMED'), TP('TP42', 'MOTION_PERMIT'), TP('TP43', 'ESP_WDO_N'), TP('TP44', 'SW_RESET_N'),
    TP('TP45', 'WAKE_RAW_EN'), TP('TP46', 'CHOP_GND'),
]
NEU = LEISTUNG + STEUERUNG

# ---- Netze an vorhandenen Pins umhängen (ref, pin, neues netz, kennung) ----
UMHAENGEN = [
    ('U1', '22', 'MAIN_VS', 'A4-06'), ('C2', '2', 'MAIN_VS', 'A4-06'), ('C1', '1', 'MAIN_VS', 'A4-06'),
    ('U2', '17', 'MOTION_CSN_F', 'A4-05'), ('C11', '2', 'MOTION_CSN_F', 'A4-05'), ('C12', '2', 'MOTION_CSN_F', 'A4-05'),
    ('R30', '1', 'MOTION_CSP_F', 'A4-05'), ('R32', '1', 'MOTION_CSP_F', 'A4-05'),
    ('U2', '3', 'MOTION_INP_U2', 'A4-10'), ('R39', '1', 'MOTION_INP_U2', 'A4-10'),
    ('U2', '4', 'MOTION_TFLT_U2', 'A4-10'), ('U2', '5', 'MOTION_FLT_U2', 'A4-10'),
    ('U30', '5', 'CHOP_IN', 'A4-08'), ('U30', '8', 'CHOP_IN', 'A4-08'), ('C300', '1', 'CHOP_IN', 'A4-08'),
    ('TP3', '1', 'MAIN_KELVIN_P_TP', 'A4-18'), ('TP4', '1', 'MAIN_KELVIN_N_TP', 'A4-18'),
    ('TP7', '1', 'MOTION_KELVIN_P_TP', 'A4-18'), ('TP8', '1', 'MOTION_KELVIN_N_TP', 'A4-18'),
    # Not-Halt: Rücklesen vor U61, Freigabe neben Masse statt neben 3,3 V, Masse in der Mitte von J22
    ('R402', '1', 'MOTION_PERMIT_RAW', 'A4-11'),
    ('U29', '1', 'MOTION_PERMIT', 'A4-11'), ('U29', '6', 'ESP_CHIP_EN', 'A4-11'),
    ('U28', '1', 'CHOP_FAULT_N', 'A4-11'), ('U28', '6', 'MOTION_FLT_N', 'A4-11'),
    ('J22', '2', 'LOGIC_GND', 'A4-11'), ('J22', '3', 'MOTION_PERMIT_CONNECTOR', 'A4-11'),
    ('U27', '6', 'MOTION_CLEAR_F', 'A4-12'), ('U23', '7', 'MAIN_FAULT_SET_F', 'A4-12'),
    ('TH20', '1', 'TEMP_MAIN_SENSE', 'A4-15'), ('R260', '2', 'TEMP_MAIN_SENSE', 'A4-15'),
    ('TH21', '1', 'TEMP_MOTION_SENSE', 'A4-15'), ('R261', '2', 'TEMP_MOTION_SENSE', 'A4-15'),
    ('U13', '4', 'CAN_RX_XCVR', 'A4-15'),
    ('J17', '3', 'CAN_GND_OUT', 'A4-17'),
    ('U50', '6', 'AON_WAKE_U50', 'A4-13'), ('U54', '6', 'AON_WAKE_U54', 'A4-13'),
    ('U65', '2', 'UART_RX_SERVICE', 'A4-16'), ('U65', '5', 'UART_TX_SERVICE', 'A4-16'), ('J21', '4', 'BOOT_CONNECTOR', 'A4-16'), ('J21', '5', 'EN_CONNECTOR', 'A4-16'),
]
PINNAMEN = [('J15', '1', 'CHOP_TEMP_CONNECTOR'), ('J16', '3', 'CAN_GND'), ('J17', '3', 'CAN_GND_OUT'), ('J21', '2', 'UART_RX'), ('J21', '3', 'UART_TX'),
            ('J21', '4', 'BOOT_CONNECTOR'), ('J21', '5', 'EN_CONNECTOR'),
            ('J22', '1', 'STOP_3V3'), ('J22', '2', 'GND'), ('J22', '3', 'STOP_RETURN')]


def sym_uuid(ref):
    return uid('component:' + ref)


def sheet_uuid(ref):
    return uid('sheet:' + (BLATT_L if ref in {c['ref'] for c in LEISTUNG} else BLATT_S))


def randstecker(kicad):
    """Phoenix MC 1,5/x-GF-3,81 für die Montage bündig am Platinenrand: KiCad-Bauform mit den zwei Schraublöchern des Herstellers.
    Die Front liegt 8,0 mm vor der Stiftreihe; der Aufdruck endet deshalb 0,45 mm vorher, die Linie der Vorderkante entfällt."""
    for n in (2, 3):
        name = MC.split(':')[1] % n
        s = open(f'/usr/share/kicad/footprints/Connector_Phoenix_MC.pretty/PhoenixContact_MC_1,5_{n}-GF-3.81_1x0{n}_P3.81mm_'
                 'Horizontal_ThreadedFlange_MountHole.kicad_mod', encoding='utf-8').read()
        s = re.sub(r'^\(footprint "[^"]*"', f'(footprint "{name}"', s, count=1)
        teile = re.split(r'(?=\n\t\(fp_line\b)', s)
        neu = []
        for t in teile:
            m = re.match(r'\n\t\(fp_line\s*\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)', t)
            if m and '(layer "F.SilkS")' in t[:t.index('\n\t)') + 3]:
                y = [float(m[2]), float(m[4])]
                if min(y) > 7.6:                     # Linie an der Vorderkante weglassen
                    neu.append(t[t.index('\n\t)') + 3:])
                    continue
                t = t.replace('8.11)', '7.55)', 1)
            neu.append(t)
        ziel = os.path.join(kicad, 'libraries', 'PMU_RevA.pretty', name + '.kicad_mod')
        open(ziel, 'w', encoding='utf-8').write(''.join(neu))
        print('Bauform angelegt:', name)


def footprints_uebernehmen(kicad):
    """Footprints aus der KiCad-Standardbibliothek in libraries/ kopieren und die Bibliothek eintragen."""
    randstecker(kicad)
    std, table = '/usr/share/kicad/footprints', os.path.join(kicad, 'fp-lib-table')
    for fp in [c['footprint'] for c in NEU if not c.get('virtual')] + [f for _, f in FOOTPRINT]:
        lib, name = fp.split(':')
        dst = os.path.join(kicad, 'libraries', lib + '.pretty')
        if lib == 'PMU_RevA' or os.path.exists(os.path.join(dst, name + '.kicad_mod')):
            continue
        os.makedirs(dst, exist_ok=True)
        shutil.copy(os.path.join(std, lib + '.pretty', name + '.kicad_mod'), dst)
        print('Footprint übernommen:', fp)
        t = open(table, encoding='utf-8').read()
        if f'(name "{lib}")' not in t:
            t = t.rstrip()
            t = (t[:-1] + f'\n(lib (name "{lib}") (type "KiCad") (uri "${{KIPRJMOD}}/libraries/{lib}.pretty") (options "") '
                 f'(descr "Project-vendored footprint"))\n)\n')
            open(table, 'w', encoding='utf-8').write(t)
            print('Bibliothek eingetragen:', lib)


def ohne_stueckliste(sp, ref):
    """Messpunkte: auf der Platine, aber nicht in der Stückliste (wie TP1 bis TP40)."""
    f = sp.sheet_of(ref)
    for g, kopf in ((f, f'(symbol (lib_id "PMU_RevA:{ref}")'), (f, f'(symbol "PMU_RevA:{ref}"'), ('PMU_RevA.kicad_sym', f'(symbol "{ref}"')):
        t = sp.files[g]
        i = t.index(kopf)
        j = t.index('(in_bom yes)', i)
        sp.files[g] = t[:j] + '(in_bom no)' + t[j + len('(in_bom yes)'):]


def main():
    kicad = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'kicad')
    footprints_uebernehmen(kicad)
    sp = SchaltplanA4(kicad)
    for ref in ENTFAELLT:
        sp.remove(ref)
    for ref, value, mpn, url, _ in WERTE:
        sp.set_value(ref, value, mpn=mpn, datasheet=url)
    for ref, url in DATENBLATT:
        sp.set_prop(ref, 'Datasheet', url)
    for ref, fp in FOOTPRINT:
        sp.set_prop(ref, 'Footprint', fp, also_lib=True)
    for ref in NICHT_BESTUECKEN:
        sp.set_dnp(ref, True)
    for ref, pin, net, _ in UMHAENGEN:
        sp.set_pin_net(ref, pin, net)
    for ref, pin, name in PINNAMEN:
        sp.set_pin_name(ref, pin, name)
    sp.add_sheet(BLATT_L, 'HomeMy PMU Rev A4 – Ergänzungen Leistungsteil', LEISTUNG, page=18)
    sp.add_sheet(BLATT_S, 'HomeMy PMU Rev A4 – Ergänzungen Steuerteil', STEUERUNG, page=19)
    for c in NEU:
        if c['ref'].startswith('TP'):
            ohne_stueckliste(sp, c['ref'])
    sp.set_title_rev('A4', DATUM)
    sp.save()
    for line in sp.log:
        print(line)


if __name__ == '__main__':
    main()
