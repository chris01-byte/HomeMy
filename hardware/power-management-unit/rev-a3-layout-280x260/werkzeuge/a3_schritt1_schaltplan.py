#!/usr/bin/env python3
"""A3 Schritt 1: Schaltplanänderungen (Pakete P1 und P3 der Änderungsliste, ergänzt um die Vorprüfung 2026-12-07).

Aufruf:  python3 a3_schritt1_schaltplan.py [kicad-ordner]
Ändert nur Schaltplan- und Symboldateien, nicht die Leiterplatte. Die Liste NEU unten ist zugleich die
maßgebliche Aufstellung der neuen Bauteile; a3_schritt2_bauteile.py liest sie für die Leiterplatte.
Nicht wiederholbar: Das Skript bricht ab, wenn das Blatt 10_a3_ergaenzungen schon existiert.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from a3_schaltplan_lib import Schaltplan, uid  # noqa: E402

BLATT = '10_a3_ergaenzungen'
YAGEO = 'https://www.yageo.com/en/Product/Index/rchip'
MURATA = 'https://www.murata.com/en-us/products/capacitor/mlcc'
TDK = 'https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no='
R0805 = 'Resistor_SMD:R_0805_2012Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
ESD = dict(value='TPD1E10B06', footprint='Diode_SMD:D_SOD-523', mpn='TPD1E10B06DYAR',
           source_url='https://www.ti.com/lit/ds/symlink/tpd1e10b06.pdf')
MBR = dict(value='MBR140SF 40V 1A', footprint='PMU_RevA:D_SOD-123FL_onsemi', mpn='MBR140SFT1G',
           source_url='https://www.onsemi.com/pdf/datasheet/mbr140sft1-d.pdf', pin_names={'1': 'K', '2': 'A'})


def R(ref, value, mpn, a, b, **kw):
    return dict(ref=ref, value=value, footprint=kw.pop('footprint', R0805), mpn=mpn, source_url=YAGEO, pins={'1': a, '2': b}, **kw)


def C(ref, value, mpn, a, b, url=MURATA, footprint=C0805):
    return dict(ref=ref, value=value, footprint=footprint, mpn=mpn, source_url=url, pins={'1': a, '2': b})


def D(ref, base, k, a):
    d = dict(base)
    d.update(ref=ref, pins={'1': k, '2': a})
    return d


# ---- vorhandene Bauteile: neue Werte (ref, wert, bestellnummer, datenblatt oder None) ----
WERTE = [
    # P1
    ('R43', '402K 0.1% 25ppm/K', 'RT0805BRD07402KL', None),      # A3-01
    ('R53', '402K 0.1% 25ppm/K', 'RT0805BRD07402KL', None),
    ('R259', '330k', 'RC0805FR-07330KL', None),                  # A3-02
    ('R22', '14K7 0.1% 25ppm/K', 'RT0805BRD0714K7L', None),      # A3-03
    ('R64', '301R 0.1% 25ppm/K', 'RT0805BRD07301RL', None),
    ('C6', '47uF6.3V X5R', 'C2012X5R0J476M125AC', TDK + 'C2012X5R0J476M125AC'),  # A3-04
    ('Q7', '100V N-MOS 1.36mR@25C linear-mode', 'PSMN1R4-100ASEJ', 'https://assets.nexperia.com/documents/data-sheet/PSMN1R4-100ASE.pdf'),  # A3-05
    ('Q8', '100V N-MOS 1.36mR@25C linear-mode', 'PSMN1R4-100ASEJ', 'https://assets.nexperia.com/documents/data-sheet/PSMN1R4-100ASE.pdf'),
    ('Q9', '100V N-MOS 1.36mR@25C linear-mode', 'PSMN1R4-100ASEJ', 'https://assets.nexperia.com/documents/data-sheet/PSMN1R4-100ASE.pdf'),
    ('Q10', '100V N-MOS 1.36mR@25C linear-mode', 'PSMN1R4-100ASEJ', 'https://assets.nexperia.com/documents/data-sheet/PSMN1R4-100ASE.pdf'),
    ('C10', '10uF63V5% PET film', 'B32522C0106J000', 'https://www.tdk-electronics.tdk.com/inf/20/20/db/fc_2009/MKT_B32520_529.pdf'),  # A3-06
    ('R46', '82K 1%', 'RC0805FR-0782KL', None),                  # A3-07
    ('R56', '82K 1%', 'RC0805FR-0782KL', None),
    # A3-12 Not-Halt J22
    ('R239', '220R', 'RC0805FR-07220RL', None),
    ('R238', '1.5k', 'RC0805FR-071K5L', None),
    ('C243', '100n', 'GRM21BR71C104KA01L', MURATA),
    # Vorprüfung 2026-12-07
    ('C7', '100n', 'GRM21BR71C104KA01L', MURATA),               # HS-01: Überspannungsfilter des Hauptschalters 1 ms
    ('R29', '100k', 'RC0805FR-07100KL', YAGEO),                  # HS-02: Teiler am EN-Eingang von U1
    ('U17', 'TPS3839K33DBZR', 'TPS3839K33DBZR', None),           # EW-06: Schwelle 2,93 V
    ('R204', '10k', 'RC0805FR-0710KL', None),                    # EW-07: Tasterstrom 0,3 mA
    ('R263', '10k', 'RC0805FR-0710KL', None),                    # E-05: UART-RX-Ruhepegel
    ('D64', 'BAT46WS 100V Schottky', 'BAT46WS-E3-08', 'https://www.vishay.com/docs/85662/bat46ws.pdf'),  # CH-08
    ('C303', '2.2uF 25V', 'GRM21BR71E225KA73L', MURATA),         # CH-11: Mindestkapazität der Referenz
    ('C3', '33uF63V10% PET film', 'B32524R0336K000', 'https://www.tdk-electronics.tdk.com/inf/20/20/db/fc_2009/MKT_B32520_529.pdf'),  # lieferbar
]

# ---- nur die Bestellnummer berichtigen (Vorprüfung ST-01 bis ST-05: Nummern waren bei keinem Händler gelistet) ----
NUR_MPN = [(r, 'GCM21BR72A104KA37L') for r in ('C1', 'C8', 'C21', 'C26', 'C30', 'C200', 'C241')] + \
          [(r, 'C0805C103K5RACTU') for r in ('C202', 'C244')] + \
          [(r, 'C0805C102J5GACTU') for r in ('C247', 'C249')] + \
          [('C300', 'C3216X7R2A105K160AA'), ('C301', 'C3225X7R1E106K250AC')]

# ---- neue Bauteile (Blatt 10_a3_ergaenzungen) ----
NEU = [
    # A3-10 Gate-Kondensator mit Klemmdiode (Vorprüfung M-03)
    C('C400', '47nF100V5% C0G', 'C1206C473J1GACTU', 'MOTION_GATE_DRIVE', 'MOTION_GATE_RC',
      url='https://yageogroup.com/download/specsheet/C1206C473J1GACTU', footprint='Capacitor_SMD:C_1206_3216Metric'),
    R('R400', '1k', 'RC0805FR-071KL', 'MOTION_GATE_RC', 'BATT_N'),
    dict(ref='D415', value='BZT52C15 15V', footprint='Diode_SMD:D_SOD-123', mpn='BZT52C15-7-F',
         source_url='https://www.diodes.com/assets/Datasheets/ds18004.pdf', pins={'1': 'MOTION_GATE_DRIVE', '2': 'MOTION_COMMON'},
         pin_names={'1': 'K', '2': 'A'}),
    # A3-11 Filter am Unterspannungs-Latch U5 mit Schutzwiderstand (M-05); Filter an der UVLO von U2 (M-01)
    C('C401', '15uF25V X5R', 'C2012X5R1E156M125AC', 'MOTION_LATCH_UV_SENSE', 'LOGIC_GND', url=TDK + 'C2012X5R1E156M125AC'),
    R('R416', '10k', 'RC0805FR-0710KL', 'MOTION_LATCH_UV_SENSE', 'MOTION_LATCH_UV_IN'),
    C('C406', '47uF6.3V X5R', 'C2012X5R0J476M125AC', 'MOTION_UVLO', 'BATT_N', url=TDK + 'C2012X5R0J476M125AC'),
    # A3-12 Not-Halt J22
    R('R401', '220R', 'RC0805FR-07220RL', 'V3V3', 'MOTION_PERMIT_SUPPLY'),
    D('D400', ESD, 'MOTION_PERMIT_SUPPLY', 'LOGIC_GND'),
    D('D401', ESD, 'MOTION_PERMIT_CONNECTOR', 'LOGIC_GND'),
    # A3-13 Not-Halt lesen
    R('R402', '1k', 'RC0805FR-071KL', 'MOTION_PERMIT', 'MOTION_PERMIT_SENSE'),
    # A3-14 Hall-Stromsensor
    dict(ref='J24', value='BM03B-GHS-TBT Hall sensor', footprint='Connector_JST:JST_GH_BM03B-GHS-TBT_1x03-1MP_P1.25mm_Vertical',
         mpn='BM03B-GHS-TBT(LF)(SN)', source_url='https://www.jst-mfg.com/product/pdf/eng/eGH.pdf',
         pins={'1': 'HALL_SUPPLY', '2': 'HALL_SIGNAL', '3': 'LOGIC_GND', 'MP': 'LOGIC_GND'},
         pin_names={'1': 'VDD', '2': 'OUT', '3': 'GND', 'MP': 'MP'}),
    dict(ref='U401', value='TPS22943 40mA current-limited switch', footprint='Package_TO_SOT_SMD:SOT-353_SC-70-5', mpn='TPS22943DCKR',
         source_url='https://www.ti.com/lit/ds/symlink/tps22943.pdf',
         pins={'1': 'HALL_SUPPLY', '2': 'LOGIC_GND', '3': None, '4': 'V3V3', '5': 'V3V3'},
         pin_names={'1': 'VOUT', '2': 'GND', '3': 'OC_N', '4': 'ON', '5': 'VIN'},
         pin_types={'1': 'power_out', '2': 'power_in', '3': 'no_connect', '4': 'input', '5': 'power_in'}),
    C('C402', '1u', 'GRM21BR71C105KA01L', 'V3V3', 'LOGIC_GND'),
    C('C403', '100n', 'GRM21BR71C104KA01L', 'HALL_SUPPLY', 'LOGIC_GND'),
    D('D402', ESD, 'HALL_SIGNAL', 'LOGIC_GND'),
    D('D403', ESD, 'HALL_SUPPLY', 'LOGIC_GND'),
    R('R403', '100k', 'RC0805FR-07100KL', 'HALL_SIGNAL', 'LOGIC_GND'),
    R('R404', '1k', 'RC0805FR-071KL', 'HALL_SIGNAL', 'HALL_ADC'),
    C('C404', '100n', 'GRM21BR71C104KA01L', 'HALL_ADC', 'LOGIC_GND'),
    # A3-15 Chopper bereit
    dict(ref='U400', value='Isolated chopper ready', footprint='Package_SO:SSOP-4_4.4x2.6mm_P1.27mm', mpn='VOS618A-3T',
         source_url='https://www.vishay.com/docs/83465/vos618a.pdf',
         pins={'1': 'CHOP_READY_LED_A', '2': 'CHOP_GND', '3': 'LOGIC_GND', '4': 'CHOP_READY_N'},
         pin_names={'1': 'A', '2': 'K', '3': 'E', '4': 'C'}, pin_types={'4': 'open_collector'}),
    R('R405', '4.7k', 'RC0805FR-074K7L', 'CHOP_FAULT_PWR', 'CHOP_READY_LED_A'),
    R('R406', '22k', 'RC0805FR-0722KL', 'V3V3', 'CHOP_READY_N'),   # 22 k statt 10 k: Reserve bei gealterter LED (CH-06)
    R('R407', '10k', 'RC0805FR-0710KL', 'CHOP_READY_N', 'CHOP_READY_GPIO_N'),
    # A3-16 Fehler PC-eFuse
    R('R408', '10k', 'RC0805FR-0710KL', 'V3V3', 'PC_EFUSE_FAULT_N'),
    R('R409', '10k', 'RC0805FR-0710KL', 'PC_EFUSE_FAULT_N', 'PC_EFUSE_FAULT_GPIO_N'),
    # A3-17 Serienwiderstände an den Fehlerleitungen (Werte nach Vorprüfung E-02)
    R('R410', '330k', 'RC0805FR-07330KL', 'MAIN_FAULT_GPIO_N', 'MAIN_FAULT_ESP_N'),
    R('R411', '100k', 'RC0805FR-07100KL', 'MOTION_FLT_N', 'MOTION_FLT_ESP_N'),
    R('R412', '100k', 'RC0805FR-07100KL', 'MOTION_TEMP_FLT_N', 'MOTION_TEMP_FLT_ESP_N'),
    R('R413', '100k', 'RC0805FR-07100KL', 'CHOP_FAULT_N', 'CHOP_FAULT_ESP_N'),
    # A3-18, A3-19 Freilauf-Schottkys
    dict(ref='D404', value='STPS3H100U 100V 3A', footprint='Diode_SMD:D_SMB', mpn='STPS3H100U',
         source_url='https://www.st.com/resource/en/datasheet/stps3h100.pdf', pins={'1': 'SYS_BUS_P', '2': 'BATT_N'},
         pin_names={'1': 'K', '2': 'A'}),
    dict(ref='D405', value='PMEG10020ELR 100V 2A', footprint='Diode_SMD:Nexperia_CFP3_SOD-123W', mpn='PMEG10020ELRX',
         source_url='https://assets.nexperia.com/documents/data-sheet/PMEG10020ELR.pdf', pins={'1': 'PC_BUCK_IN_P', '2': 'BATT_N'},
         pin_names={'1': 'K', '2': 'A'}),
    dict(ref='D406', value='PMEG10020ELR 100V 2A', footprint='Diode_SMD:Nexperia_CFP3_SOD-123W', mpn='PMEG10020ELRX',
         source_url='https://assets.nexperia.com/documents/data-sheet/PMEG10020ELR.pdf', pins={'1': 'LOGIC_BUCK_IN_P', '2': 'BATT_N'},
         pin_names={'1': 'K', '2': 'A'}),
    # A3-20 ESD-Schutz
    D('D407', ESD, 'PB_CONNECTOR', 'LOGIC_GND'),
    D('D408', ESD, 'CHOP_TEMP_CONNECTOR', 'LOGIC_GND'),
    R('R414', '1k', 'RC0805FR-071KL', 'CHOP_TEMP_CONNECTOR', 'CHOP_TEMP_ADC'),
    D('D409', ESD, 'LED_DATA_OUT', 'LOGIC_GND'),
    D('D410', ESD, 'CHOP_NTC', 'CHOP_GND'),
    # A3-21 Massedioden
    D('D411', MBR, 'BATT_N', 'LOGIC_GND'),
    D('D412', MBR, 'LOGIC_GND', 'BATT_N'),
    D('D413', MBR, 'BATT_N', 'LOGIC_GND'),
    D('D414', MBR, 'LOGIC_GND', 'BATT_N'),
    # A3-22 Entladewiderstand, unbestückt
    R('R415', '4.7k DNP', 'RC2512FK-074K7L', 'MOTION_BUS_P', 'BATT_N', footprint='Resistor_SMD:R_2512_6332Metric', dnp=True),
    # Vorprüfung E-06: Stützkondensator am ESP32-Modul
    C('C405', '22uF6.3V X5R', 'GRM21BR60J226ME39L', 'V3V3', 'LOGIC_GND'),
    # Vorprüfung HS-02: Teiler am EN-Eingang von U1 (mit R29)
    R('R417', '100k', 'RC0805FR-07100KL', 'AON_WAKE_EN', 'MAIN_EN'),
    # Vorprüfung EW-05: Störfilter an MAIN_FAULT_N
    C('C407', '1nF50V5% C0G', 'C0805C102J5GACTU', 'MAIN_FAULT_N', 'LOGIC_GND', url='https://yageogroup.com/download/specsheet/C0805C102J5GACTU'),
    # Vorprüfung M-04: Stützkapazität an SYS_BUS_P und Filter vor VS von U2
    C('C408', '4.7uF100V X7S', 'C3225X7S2A475K200AB', 'SYS_BUS_P', 'BATT_N', url=TDK + 'C3225X7S2A475K200AB', footprint='Capacitor_SMD:C_1210_3225Metric'),
    C('C409', '4.7uF100V X7S', 'C3225X7S2A475K200AB', 'SYS_BUS_P', 'BATT_N', url=TDK + 'C3225X7S2A475K200AB', footprint='Capacitor_SMD:C_1210_3225Metric'),
    C('C410', '4.7uF100V X7S', 'C3225X7S2A475K200AB', 'SYS_BUS_P', 'BATT_N', url=TDK + 'C3225X7S2A475K200AB', footprint='Capacitor_SMD:C_1210_3225Metric'),
    R('R418', '100R', 'RC0805FR-07100RL', 'SYS_BUS_P', 'MOTION_VS'),
    dict(ref='#PWR010', value='ERC source: MOTION_VS', footprint='', mpn='', pins={'1': 'MOTION_VS'},
         pin_names={'1': 'PWR_FLAG'}, pin_types={'1': 'power_out'}, virtual=True),
    # Vorprüfung HS-03: CAN-Masse nur über 100 Ω an die Logikmasse
    R('R419', '100R', 'RC0805FR-07100RL', 'CAN_GND', 'LOGIC_GND'),
    # Vorprüfung CH-09: NTC-Eingang des Komparators gegen Busspannung an der NTC-Ader schützen
    R('R421', '10k', 'RC0805FR-0710KL', 'CHOP_NTC', 'CHOP_NTC_CMP'),
    dict(ref='D416', value='BAT54S', footprint='Package_TO_SOT_SMD:SOT-23', mpn='BAT54S,215',
         source_url='https://assets.nexperia.com/documents/data-sheet/BAT54_SER.pdf',
         pins={'1': 'CHOP_GND', '2': 'CHOP_10V', '3': 'CHOP_NTC_CMP'}, pin_names={'1': 'A1', '2': 'K2', '3': 'K1A2'}),
]

# ---- Netze an vorhandenen Pins umhängen (ref, pin, neues netz) ----
UMHAENGEN = [
    ('J22', '1', 'MOTION_PERMIT_SUPPLY'),
    ('U10', '28', 'MAIN_FAULT_ESP_N'), ('U10', '29', 'MOTION_FLT_ESP_N'),
    ('U10', '30', 'MOTION_TEMP_FLT_ESP_N'), ('U10', '31', 'CHOP_FAULT_ESP_N'),
    ('U5', '3', 'MOTION_LATCH_UV_IN'),
    ('J15', '1', 'CHOP_TEMP_CONNECTOR'), ('R324', '2', 'CHOP_TEMP_CONNECTOR'),
    ('R263', '2', 'V3V3'),                                        # E-05
    ('U1', '6', 'MAIN_EN'), ('U1', '7', 'MAIN_EN'), ('R29', '1', 'MAIN_EN'),  # HS-02
    ('U24', '5', 'SW_RESET_ASSERTED'), ('U24', '6', 'SW_RESET_ASSERTED'), ('U55', '1', 'SW_POWER_CLK'),  # EW-01
    ('U2', '20', 'MOTION_VS'), ('C8', '1', 'MOTION_VS'),          # M-04
    ('J16', '3', 'CAN_GND'), ('J17', '3', 'CAN_GND'),             # HS-03
    ('U32', '9', 'CHOP_NTC_CMP'), ('U32', '10', 'CHOP_NTC_CMP'),  # CH-09
]
# ---- bisher freie Pins anschließen (ref, pin, netz, pintyp) ----
ANSCHLIESSEN = [
    ('U10', '8', 'PC_EFUSE_FAULT_GPIO_N', 'input'), ('U10', '12', 'HALL_ADC', 'input'),
    ('U10', '24', 'MOTION_PERMIT_SENSE', 'input'), ('U10', '25', 'CHOP_READY_GPIO_N', 'input'),
    ('U24', '3', 'SW_POWER_CLK', 'output'),                       # EW-01: freies NAND als Inverter
]
FOOTPRINT = [('C10', 'PMU_RevA:C_Rect_L31.5mm_W13mm_P27.5mm_P15mm')]


def sym_uuid(ref):
    return uid('component:' + ref)


def sheet_uuid():
    return uid('sheet:' + BLATT)


def footprints_uebernehmen(kicad):
    """Footprints der neuen Bauteile aus der KiCad-Standardbibliothek in libraries/ kopieren."""
    import shutil
    std = '/usr/share/kicad/footprints'
    table = os.path.join(kicad, 'fp-lib-table')
    for c in NEU:
        if c.get('virtual') or c['footprint'].startswith('PMU_RevA:'):
            continue
        lib, name = c['footprint'].split(':')
        dst = os.path.join(kicad, 'libraries', lib + '.pretty')
        if not os.path.exists(os.path.join(dst, name + '.kicad_mod')):
            os.makedirs(dst, exist_ok=True)
            shutil.copy(os.path.join(std, lib + '.pretty', name + '.kicad_mod'), dst)
            print('Footprint übernommen:', c['footprint'])
        t = open(table, encoding='utf-8').read()
        if f'(name "{lib}")' not in t:
            raise SystemExit(f'Bibliothek {lib} fehlt in fp-lib-table')


def main():
    kicad = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'kicad')
    footprints_uebernehmen(kicad)
    sp = Schaltplan(kicad)
    for ref, value, mpn, url in WERTE:
        sp.set_value(ref, value, mpn=mpn, datasheet=url)
    for ref, mpn in NUR_MPN:
        sp.set_prop(ref, 'MPN', mpn)
    for ref, fp in FOOTPRINT:
        sp.set_prop(ref, 'Footprint', fp, also_lib=True)
    for ref, pin, net in UMHAENGEN:
        sp.set_pin_net(ref, pin, net)
    for ref, pin, net, kind in ANSCHLIESSEN:
        sp.connect_nc(ref, pin, net, kind)
    sp.add_sheet(BLATT, 'HomeMy PMU Rev A3 – Ergänzungen A3', NEU, page=17)
    sp.set_title_rev('A3', '2026-12-07')
    sp.save()
    for line in sp.log:
        print(line)


if __name__ == '__main__':
    main()
