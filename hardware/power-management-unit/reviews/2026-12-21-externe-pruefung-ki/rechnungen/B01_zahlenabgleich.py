#!/usr/bin/env python3
"""B01.4 bis B01.6: technische Zahlen der Unterlagen gegen die A3-Netzliste.

Jede Zeile: Unterlage, Zeile, Textausschnitt (wird in der Datei geprüft), Prüfausdruck auf Netzlistenwerten, A3-Wert, Einstufung bei Abweichung.
Einstufung: F = falsch und irreführend (Aussage wird für A3 gemacht), U = veraltet und nicht gekennzeichnet, G = veraltet und so gekennzeichnet.
Datenblattkonstanten: LM74930-Q1 (SNOSDF6 10/2023) S. 6-9 und Gl. 3, 6, 15; TPS4811-Q1 (SLUSEE5E 04/2026) S. 8-10, Gl. 6, 12;
TPS2663 (SLVSE94G) S. 8-9; TLV3011B; TPS3839 S. 4-6; LTC6993; REF5025.
"""
import json, math, re, sys
from pathlib import Path
A = Path(__file__).resolve().parent.parent
PMU = A.parent/'paket/hardware/power-management-unit'
B = json.loads((A/'modell/bauteile.json').read_text())
D = {'REQ': 'requirements.yaml', 'GES': 'reviews/2026-12-19-pruefkonzept-extern/GESAMTUEBERSICHT.md', 'PK': 'reviews/2026-12-19-pruefkonzept-extern/PRUEFKONZEPT.md', 'FW': 'FIRMWARE_ANFORDERUNGEN.md',
     'PS': 'rev-a/design/POWER_STAGE.md', 'WI': 'rev-a/design/WAKE_IO.md', 'CM': 'rev-a/design/CHOPPER_MECHANICS.md', 'HC': 'rev-a/design/HIGH_CURRENT_RULES.md', 'IL': 'interfaces-and-layout.md',
     'AL': 'reviews/2026-12-06-stand-simulation-kosten/AENDERUNGSLISTE_A3.md', 'EN': 'reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md', 'TR': 'REQUIREMENTS_TRACEABILITY.md', 'AS': 'REV_A_ASSUMPTIONS.md',
     'HO': 'ASTRA_PCB_HANDOFF.md', 'BR': 'DESIGN_REVIEW_AND_BRINGUP.md', 'PA': 'rev-a3-layout-280x260/PRUEFSTAND_ANLEITUNG.md', 'CA': 'rev-a/manufacturing/CONNECTOR_ASSEMBLY.md', 'PF': 'rev-a/manufacturing/PCB_STACKUP_PRESSFIT.md',
     'RA': 'rev-a/README.md', 'AP': 'rev-a3-layout-280x260/A3_ARBEITSPROTOKOLL.md', 'FN': 'rev-a3-layout-280x260/manufacturing/BESTELLPAKET_KANDIDAT/HomeMy_PMU_A3_PCB_fabrication_notes_EN.txt',
     'AN': 'rev-a3-layout-280x260/manufacturing/BESTELLPAKET_KANDIDAT/HomeMy_PMU_A3_assembly_notes_EN.txt', 'EM': 'rev-a3-layout-280x260/manufacturing/DRAFT_NOT_RELEASED/ENTWURF_MANIFEST.json', 'MR': 'rev-a3-layout-280x260/manufacturing/README.md',
     'XS': 'rev-a3-layout-280x260/manufacturing/A3_EXTERNE_STUECKLISTE.csv', 'PM': '../../contracts/hardware/pmu-parameters.yaml',
     'S1': 'rev-a3-layout-280x260/stromlaufplan/quelle/seite_01_uebersicht.py', 'S3': 'rev-a3-layout-280x260/stromlaufplan/quelle/seite_03_motion_gate.py', 'S4': 'rev-a3-layout-280x260/stromlaufplan/quelle/seite_04_motion_abgaenge_chopper.py',
     'S6': 'rev-a3-layout-280x260/stromlaufplan/quelle/seite_06_efuses.py'}
TXT = {k: (PMU/v).read_text(encoding='utf-8').splitlines() for k, v in D.items()}
def R(r):
    w = B[r]['wert']; m = re.match(r'(\d+)([RKM])(\d+)', w) or None
    if m and re.match(r'\d+[RKM]\d+ ', w + ' '): return float(m[1] + '.' + m[3]) * {'R': 1, 'K': 1e3, 'M': 1e6}[m[2]]
    m = re.match(r'([\d.]+)\s*([RKMk]?)', w); return float(m[1]) * {'': 1, 'R': 1, 'K': 1e3, 'k': 1e3, 'M': 1e6}[m[2]]
def C(r):
    m = re.match(r'([\d.]+)\s*([pnu])', B[r]['wert']); return float(m[1]) * {'p': 1e-12, 'n': 1e-9, 'u': 1e-6}[m[2]]
N = lambda r, p: B[r]['pins'][str(p)]['netz']
M = lambda r: B[r]['mpn']
par = lambda a, b: a * b / (a + b)
nah = lambda a, b, t=0.006: abs(a - b) <= t * abs(b)
RS = 0.5e-3
# ---- abgeleitete Größen (typisch)
G = dict(
    main_oc=12 * R('R21') / ((R('R22') + R('R64')) * RS), main_scp=(20e-3 + R('R23') * 11e-6) / RS, main_uv=0.55 * (R('R25') + R('R26')) / R('R26'), main_uvr=0.6 * (R('R25') + R('R26')) / R('R26'),
    main_ov=0.6 * (R('R27') + R('R28')) / R('R28'), tau_uv=par(R('R25'), R('R26')) * C('C6'), tau_ov=par(R('R27'), R('R28')) * C('C7'),
    mot_oc=11.9 * R('R30') / (R('R31') * RS), mot_uvr=1.18 * (R('R35') + R('R36')) / R('R36'), mot_uvf=1.11 * (R('R35') + R('R36')) / R('R36'), tau_u2uv=par(R('R35'), R('R36')) * C('C406'),
    u5=1.242 * (R('R62') + R('R63')) / R('R63'), tau_u5=par(R('R62'), R('R63')) * C('C401'), efuse_uv=1.2 * (R('R41') + R('R42')) / R('R42'), efuse_ov=1.2 * (R('R43') + R('R44')) / R('R44'),
    shdn=2.0 * (R('R45') + R('R46')) / R('R46'), ilim_pc=18 / R('R40') * 1e3, ilim_5v=18 / R('R50') * 1e3, aon=1.22 * (1 + R('R202') / R('R203')), t_start=2**21 * R('R208') / 50e3 * 1e-6,
    ch_on=2.5 * (1 + (R('R302') + R('R303')) / R('R304') + (R('R302') + R('R303')) / (R('R305') + R('R306') + R('R331'))), ch_10v=1.173 * (1 + R('R300') / R('R301')), ch_ov=2.5 * (1 + R('R308') / R('R309')),
    ntc_hot=2.5 * R('R313') / (R('R312') + R('R313')), ntc_open=2.5 * R('R315') / (R('R314') + R('R315')), u36=0.405 * (1 + R('R325') / R('R326')),
    div=(R('R250') + R('R251') + par(R('R252'), R('R253'))) / par(R('R252'), R('R253')), ina_fc=1 / (2 * math.pi * (R('R223') + R('R224')) * C('C241')),
    mainflt=3.343 * R('R259') / (R('R259') + R('R215')), permit=3.3 * R('R238') / (R('R238') + R('R239') + R('R401')), permit_i=3.3 / (R('R238') + R('R239') + R('R401')) * 1e3)
G['ch_off'] = G['ch_on'] - G['ch_10v'] * (R('R302') + R('R303')) / (R('R305') + R('R306') + R('R331'))
z1 = par(R('R59'), R('R60') + R('R61')) * R('R61') / (R('R60') + R('R61')); r61 = par(R('R61'), R('R258')); z2 = par(R('R59'), R('R60') + r61) * r61 / (R('R60') + r61)
G['imon0'] = RS / R('R30') * 0.9 * z1 * 1e3; G['imon1'] = RS / R('R30') * 0.9 * z2 * 1e3
def t(R_, C_, tol, I, V, leak=0): return -R_ * C_ * tol * math.log(1 - V / (R_ * (I - leak)))
G['mot_flt'] = (t(1e5, C('C10'), .95 * .98, 91e-6, 1.03), t(1e5, C('C10'), 1, 82e-6, 1.1), t(1e5, C('C10'), 1.05 * 1.02, 73e-6, 1.2, 1e-6))
G['mot_off'] = (t(1e5, C('C10'), .95 * .98, 91e-6, 1.112), t(1e5, C('C10'), 1, 82e-6, 1.2), t(1e5, C('C10'), 1.05 * 1.02, 73e-6, 1.3, 1e-6))
G['main_flt'] = (t(1e5, C('C3'), .9 * .98, 97e-6, 1.04), t(1e5, C('C3'), 1, 85e-6, 1.1), t(1e5, C('C3'), 1.1 * 1.02, 65e-6, 1.2, 1e-6))
G['bank43'] = 43 / 4.1; G['bank46max'] = 46 / (4.1 * .99)
Z = []
def c(doc, z, text, ok, a3, art='-'):
    if z is None:
        t = [i for i, l in enumerate(TXT[doc], 1) if text in l]; z = t[0] if t else 1
    Z.append((doc, z, text, bool(ok), a3, art))
# ---------------- Gesamtübersicht
c('GES', 31, '378 Bauteile vom Werk, 17 von Hand, 5 eingepresst, 4 unbestückt', False, 'Stückliste: 378 Werk, 19 von Hand, 6 einpressen, 5 unbestückt = 408; 17/5/4 sind Zeilenzahlen', 'F')
c('GES', 41, 'RSH1 0,5 mΩ', M('RSH1') == 'CSS4J-4026R-L500F', 'CSS4J-4026R-L500F'); c('GES', 43, 'Q1–Q6 PSMN1R0-100ASFJ', all(M('Q%d' % i) == 'PSMN1R0-100ASFJ' for i in range(1, 7)), 'Q1–Q6')
c('GES', 48, 'Q7–Q10 PSMN1R4-100ASEJ', all(M('Q%d' % i) == 'PSMN1R4-100ASEJ' for i in range(7, 11)), 'Q7–Q10'); c('GES', 57, '2 × 8,2 Ω', True, 'externe Stückliste EXT_RBANK 8,2 Ω')
c('GES', 61, 'eine einzige Schmelzsicherung (extern, 60 A), keine Sicherungen in den Abgängen', False, 'externe Stückliste EXT_RBANK_SICHERUNG: träge Sicherung 15 A im Bankkabel an J12', 'F')
c('GES', 102, 'Hauptschalter 80 A nach 0,5 s, Kurzschluss 120 A', nah(G['main_oc'], 80) and nah(G['main_scp'], 120), 'OC %.1f A, SCP %.1f A, FLT %.2f/%.2f/%.2f s' % ((G['main_oc'], G['main_scp']) + G['main_flt']))
c('GES', 103, 'Motion 60 A nach 0,12–0,23 s (C10 = 10 µF)', nah(G['mot_oc'], 60) and nah(C('C10'), 1e-5), 'OC %.2f A; TMR bis FLT %.3f/%.3f/%.3f s, bis Gate aus %.3f/%.3f/%.3f s' % ((G['mot_oc'],) + G['mot_flt'] + G['mot_off']))
c('GES', 104, 'Hauptschalter 29,0 V (Toleranz 28,0–30,4 V) nach 0,5 s; Motion-Latch 29,3 V', nah(G['main_uv'], 29.03) and nah(G['u5'], 29.31), 'UV %.2f V, τ %.2f s; U5 %.2f V' % (G['main_uv'], G['tau_uv'], G['u5']))
c('GES', 105, 'Chopper ein 43,0 V / aus 42,4 V; Motion aus 46,0 V; Hauptschalter 44–45 V; eFuses 49,44 V', nah(G['ch_on'], 43) and nah(G['ch_off'], 42.4) and nah(G['ch_ov'], 46) and nah(G['efuse_ov'], 49.44), 'ein %.3f, aus %.3f, OV %.2f, Haupt %.2f, eFuse %.2f V' % (G['ch_on'], G['ch_off'], G['ch_ov'], G['main_ov'], G['efuse_ov']))
c('GES', 115, '4,80–5,27 s', nah(G['t_start'], 5.033), 't = %.3f s nominal' % G['t_start']); c('GES', 131, 'CAN TX IO17, RX IO16, STB IO41', N('U10', 10) == 'CAN_TX' and N('U10', 9) == 'CAN_RX' and N('U10', 34) == 'CAN_STB', 'U10.10/.9/.34')
c('GES', 131, 'PC-eFuse-Fehler IO15; Not-Halt-Rücklesen IO47; Chopper bereit IO48', N('U10', 8) == 'PC_EFUSE_FAULT_GPIO_N' and N('U10', 24) == 'MOTION_PERMIT_SENSE' and N('U10', 25) == 'CHOP_READY_GPIO_N', 'U10.8/.24/.25')
# ---------------- Prüfkonzept
c('PK', 308, 'eFuse-Freigabe 31,4 V', False, 'mit R46/R56 = 82 kΩ: 2,0 V · 1082/82 = %.2f V; 31,4 V gehört zu 68 kΩ' % G['shdn'], 'F')
c('PK', 350, 'Freigabe 31,4 V (R46/R56 82 kΩ)', False, '%.2f V' % G['shdn'], 'F'); c('PK', 382, 'Fehlerleitungen mit 10-kΩ-Serienwiderständen (A3-17)', R('R410') == 1e4, 'R410 330 kΩ, R411–R413 100 kΩ', 'F')
c('PK', 432, 'Teile von Hand (17) und Einpressteile (5)', False, '19 und 6', 'F'); c('PK', 298, '11,25 mV/A ohne Last, 10,465 mV/A mit R258', nah(G['imon0'], 11.25) and nah(G['imon1'], 10.465), '%.3f / %.3f mV/A' % (G['imon0'], G['imon1']))
c('PK', 362, '(10,5 A und 451 W bei 43 V)', nah(G['bank43'], 10.49), '%.2f A, %.0f W' % (G['bank43'], 43 * G['bank43']))
# ---------------- Firmware-Anforderungen
c('FW', 3, 'Firmware gibt es noch nicht', False, 'firmware/pmu-esp32 liegt im Paket (Stand 2026-12-19)', 'U'); c('FW', 5, 'Stand der Platine: Revision A2', False, 'Arbeitsstand ist A3', 'U')
c('FW', 56, 'rund 10,465 mV/A', nah(G['imon1'], 10.465), '%.3f mV/A' % G['imon1']); c('FW', 56, 'Teiler 1/23', nah(G['div'], 23), '1/%.3f' % G['div'])
c('FW', 77, 'bei 57–64 A nach 0,35–0,68 s', False, 'C10 = 10 µF: FLT nach %.2f–%.2f s, Gate aus nach %.2f–%.2f s' % (G['mot_flt'][0], G['mot_flt'][2], G['mot_off'][0], G['mot_off'][2]), 'F')
c('FW', 99, 'Bank nimmt höchstens 8,6 A auf', False, '4,1 Ω: %.1f A bei 43 V' % G['bank43'], 'U'); c('FW', 135, '| sofort | unverändert |', nah(C('C7'), 1e-9), 'C7 1 nF → 100 nF: τ = %.2f ms vor dem OV-Eingang' % (G['tau_ov'] * 1e3), 'F')
c('FW', 133, '29,0 V (28,0–30,4 V) | rund 0,5 s', nah(G['tau_uv'], 0.466), 'τ = %.3f s' % G['tau_uv']); c('FW', 134, '29,3 V (27,9–30,7 V) | 0,1–0,2 s', nah(G['tau_u5'], 0.1436), 'τ = %.3f s' % G['tau_u5'])
c('FW', 137, '49,4 V (48,3–50,6 V)', nah(G['efuse_ov'], 49.44), '%.2f V' % G['efuse_ov']); c('FW', 138, '43,0 V (42,7–43,3 V) / 42,4 V (42,1–42,7 V)', nah(G['ch_on'], 43) and nah(G['ch_off'], 42.4), 'ja')
c('FW', 139, '| 60 A (57–64 A) | 0,35–0,68 s | unverändert |', False, 'Zeit seit A3 geändert (C10 33 → 10 µF)', 'F'); c('FW', 140, '80 A (58–97 A) | 0,33–0,77 s', nah(G['main_oc'], 79.84), '%.2f A; %.2f–%.2f s' % (G['main_oc'], G['main_flt'][0], G['main_flt'][2]))
for z, s, pin, net in ((151, '`BUTTON_INT_N` | IO21', 23, 'BUTTON_INT_N'), (153, '`MOTION_IMON_ADC` | IO5', 5, 'MOTION_IMON_ADC'), (155, '`MAIN_FAULT_GPIO_N` | IO35', 28, 'MAIN_FAULT_GPIO_N'), (156, '`MOTION_FLT_N`, `MOTION_TEMP_FLT_N` | IO36, IO37', 29, 'MOTION_FLT_N'),
                       (157, '`CHOP_FAULT_N`, `CHOP_ACTIVE_N` | IO38, IO39', 31, 'CHOP_FAULT_N'), (158, '`INA_ALERT_N` | IO40', 33, 'INA_ALERT_N'), (159, '`HALL_ADC`', 12, 'HALL_ADC'), (160, '`PC_EFUSE_FAULT_GPIO_N` | IO15', 8, 'PC_EFUSE_FAULT_GPIO_N'),
                       (161, '`MOTION_PERMIT_SENSE` (Not-Halt J22) | IO47', 24, 'MOTION_PERMIT_SENSE'), (162, '`CHOP_READY_GPIO_N` | IO48', 25, 'CHOP_READY_GPIO_N'), (163, '`MOTION_ARMED_SENSE` | IO42', 35, 'MOTION_ARMED_SENSE'),
                       (165, '`ESP_WDI` | IO13', 21, 'ESP_WDI'), (166, '`ESP_MAIN_HOLD` | IO14', 22, 'ESP_MAIN_HOLD'), (168, '`LED_DATA_3V3` | IO18', 11, 'LED_DATA_3V3')):
    c('FW', z, s, N('U10', pin) == net, 'U10.%d = %s' % (pin, N('U10', pin)), 'U')
c('FW', 152, 'IO1, IO2, IO4', (N('U10', 39), N('U10', 38), N('U10', 4)) == ('TEMP_MAIN_ADC', 'TEMP_MOTION_ADC', 'CHOP_TEMP_ADC'), 'U10.39/.38/.4'); c('FW', 154, 'IO6, IO7', (N('U10', 6), N('U10', 7)) == ('MOTION_BUS_ADC', 'SYS_BUS_ADC'), 'U10.6/.7')
c('FW', 164, 'IO11, IO12', (N('U10', 19), N('U10', 20)) == ('ESP_MOTION_REQUEST', 'ESP_MOTION_RESET'), 'U10.19/.20'); c('FW', 167, 'IO17, IO41, IO16', (N('U10', 10), N('U10', 34), N('U10', 9)) == ('CAN_TX', 'CAN_STB', 'CAN_RX'), 'U10.10/.34/.9')
c('FW', 169, 'IO9, IO10', (N('U10', 17), N('U10', 18)) == ('I2C_SDA', 'I2C_SCL'), 'U10.17/.18'); c('FW', 178, 'NTC-Fühler 10 kΩ, B = 3380', False, 'gilt für TH20/TH21; der Fühler an J15 (EXT_NTC NTCLE100E3103) hat B25/85 = 3977 K', 'F')
# ---------------- POWER_STAGE
c('PS', 13, '14.7 kΩ, 301 Ω, 80 A', (R('R22'), R('R64')) == (14700, 301) and nah(G['main_oc'], 80), '%.2f A' % G['main_oc']); c('PS', 14, '47 µF, about 0.5 s', nah(C('C6'), 47e-6), 'τ %.3f s' % G['tau_uv'])
c('PS', 16, 'in series with 10 Ω', R('R400') == 10, 'R400 = 1 kΩ (RC0805FR-071KL)', 'F'); c('PS', 17, '10 µF (TDK B32522C0106J000)', M('C10') == 'B32522C0106J000', M('C10')); c('PS', 18, 'C401 15 µF', nah(C('C401'), 15e-6), 'τ %.3f s' % G['tau_u5'])
c('PS', 19, '402 kΩ, 49.44 V', R('R43') == R('R53') == 402e3, '%.2f V' % G['efuse_ov']); c('PS', 20, '82 kΩ', R('R46') == R('R56') == 82e3, '82 kΩ'); c('PS', 23, 'footprint R415 (2512)', B['R415']['dnp'], 'unbestückt')
c('PS', 37, 'Q1–Q10 | Nexperia PSMN1R0-100ASFJ', False, 'Q7–Q10 = PSMN1R4-100ASEJ', 'G'); c('PS', 39, 'Timing C3/C10 | WIMA MKS4C053306D00KSSD', False, 'C3 = B32524R0336K000 (im A3-Abschnitt nicht genannt), C10 = B32522C0106J000', 'U')
c('PS', 51, 'decoupled by 100 nF', nah(C('C1'), 1e-7), 'C1'); c('PS', 53, 'R21 = 49.9 Ω', R('R21') == 49.9, '49,9 Ω'); c('PS', 53, '3.65 kΩ', R('R23') == 3650, 'R23'); c('PS', 55, 'R34 = 180 kΩ', R('R34') == 180e3, 'R34')
c('PS', 55, 'parallel 4.7 µF / 25 V', nah(C('C9'), 4.7e-6) and nah(C('C29'), 4.7e-6), 'C9, C29'); c('PS', 59, 'through 226 kΩ / 10 kΩ', (R('R62'), R('R63')) == (226e3, 1e4), 'R62/R63 (A3: dazu R416 10 kΩ)')
c('PS', 69, '523 kΩ / 10.1 kΩ | 29.03 V', nah(G['main_uv'], 29.03, .001), '%.2f V' % G['main_uv']); c('PS', 70, '31.67 V', nah(G['main_uvr'], 31.67, .001), '%.2f V' % G['main_uvr']); c('PS', 71, '732 kΩ / 10 kΩ | 44.52 V', nah(G['main_ov'], 44.52, .001), '%.2f V' % G['main_ov'])
c('PS', 72, '18.2 kΩ + 200 Ω | 65.09 A', False, '%.2f A' % G['main_oc'], 'G'); c('PS', 73, '3.65 kΩ | 120.30 A', nah(G['main_scp'], 120.3, .001), '%.2f A' % G['main_scp']); c('PS', 74, 'RIWRN 39.7 kΩ | 59.95 A', nah(G['mot_oc'], 59.95, .001), '%.2f A' % G['mot_oc'])
c('PS', 76, '27.85 / 26.20 V', nah(G['mot_uvr'], 27.85, .001) and nah(G['mot_uvf'], 26.2, .001), '%.2f/%.2f V, in A3 zusätzlich C406: τ = %.2f s (nicht genannt)' % (G['mot_uvr'], G['mot_uvf'], G['tau_u2uv'])); c('PS', 77, '29.31 V', nah(G['u5'], 29.31, .001), '%.2f V' % G['u5'])
c('PS', 78, '191 kΩ / 10 kΩ | 24.12 V', nah(G['efuse_uv'], 24.12, .001), '%.2f V' % G['efuse_uv']); c('PS', 79, '374 kΩ / 10 kΩ | 46.08 V', False, '402 kΩ, %.2f V' % G['efuse_ov'], 'G'); c('PS', 81, 'native fast protection in this prototype', False, 'A3: rund 0,5 s', 'G')
c('PS', 87, 'Both TMR pins use 33 µF', False, 'C10 = 10 µF', 'G'); c('PS', 122, 'ILIM = 6.04 kΩ gives 2.980 A', nah(G['ilim_pc'], 2.98, .001), '%.3f A' % G['ilim_pc']); c('PS', 122, 'ILIM = 9.09 kΩ gives 1.980 A', nah(G['ilim_5v'], 1.98, .001), '%.3f A' % G['ilim_5v'])
c('PS', 124, '1 MΩ / 68 kΩ', False, '1 MΩ / 82 kΩ', 'G'); c('PS', 124, 'dVdT capacitors are 22 nF C0G', nah(C('C20'), 22e-9) and nah(C('C25'), 22e-9), 'C20, C25'); c('PS', 126, '11.25 mV/A', nah(G['imon0'], 11.25, .001), '%.3f' % G['imon0'])
# ---------------- WAKE_IO
for z, s, ok, a in ((15, 'R404', R('R404') == 1e3, 'R404 1 kΩ'), (16, '10 kΩ in series (R409)', R('R409') == 1e4, 'R409'), (17, '1 kΩ in series (R402)', R('R402') == 1e3, 'R402'), (18, '10 kΩ in series (R407)', R('R407') == 1e4, 'R407'),
                    (22, 'R410 (330 kΩ) and R411–R413 (100 kΩ)', R('R410') == 330e3 and R('R411') == R('R412') == R('R413') == 1e5, 'ja')): c('WI', z, s, ok, a)
c('WI', 28, 'R202/R203 are 174 kohm/100 kohm', nah(G['aon'], 3.343, .001), '%.3f V' % G['aon']); c('WI', 28, 'Two 4.99 kohm, 0.75 W', R('R200') == 4990, 'RC2010, 3/4 W')
c('WI', 34, 'U17 TPS3839G33DBZR', M('U17') == 'TPS3839G33DBZR', 'U17 = TPS3839K33DBZR, Schwelle 2,93 V statt 3,08 V', 'U'); c('WI', 38, '100 kohm AON pullup', R('R204') == 1e5, 'R204 = 10 kΩ', 'U')
c('WI', 42, '47 kohm pullup and 1 Mohm pulldown', (R('R206'), R('R207')) == (47e3, 1e6), 'ja'); c('WI', 44, 'ONT capacitor is 22 nF', nah(C('C203'), 22e-9), 'ja'); c('WI', 46, 'RSET=120 kohm', R('R208') == 120e3, '%.3f s' % G['t_start']); c('WI', 46, '887 kohm', R('R210') == 887e3, 'ja')
c('WI', 58, '1 uF PDT', nah(C('C204'), 1e-6), 'ja'); c('WI', 66, 'R262=4.7 kohm and C254=1 uF', nah(R('R262'), 4700) and nah(C('C254'), 1e-6), 'ja'); c('WI', 89, '224 kohm/10 kohm divider targets 29.06 V', False, 'R62 = 226 kΩ, %.2f V (auch schon in A2)' % G['u5'], 'F')
c('WI', 89, 'No input capacitor intentionally delays', False, 'C401 15 µF', 'G'); c('WI', 91, 'pin 1 V3V3 loop supply', N('J22', 1) == 'V3V3', 'J22.1 = MOTION_PERMIT_SUPPLY über R401 220 Ω', 'U'); c('WI', 91, '100 kohm to ground and 10 nF', (R('R238'), C('C243')) == (1e5, 1e-8), 'R238 = 1,5 kΩ, C243 = 100 nF', 'U')
c('WI', 97, 'two 100 kohm MCU-side pulldowns', N('R263', 2) == 'LOGIC_GND', 'R263 = 10 kΩ nach V3V3 (Pull-up), nur R264 zieht nach Masse', 'U'); c('WI', 101, 'TLV1117LV33DCYR', M('U12') == 'TLV1117LV33DCYR', 'ja')
c('WI', 105, 'Two 60.4 ohm series resistors', R('R243') == 60.4 and B['R243']['dnp'], 'unbestückt'); c('WI', 109, '330 ohm series resistor and 100 kohm output pulldown', (R('R248'), R('R249')) == (330, 1e5), 'ja'); c('WI', 113, 'approximately 79.6 kHz', nah(G['ina_fc'], 79577, .001), '%.1f kHz' % (G['ina_fc'] / 1e3))
c('WI', 117, 'nominal gain to 1/23', nah(G['div'], 23, .001), '1/%.3f' % G['div']); c('WI', 119, '70 °C warning, 85 °C motion off and 95 °C main off', False, 'Entscheidung 2026-12-18 und Parametervertrag: 60/70/80 °C', 'U')
# ---------------- CHOPPER_MECHANICS
c('CM', 7, '75.0 kΩ/10.0 kΩ feedback', nah(G['ch_10v'], 9.9705, .001), '%.4f V' % G['ch_10v']); c('CM', 9, '2.308 V using 117 kΩ/24.9 kΩ', nah(G['u36'], 2.308, .001), '%.3f V' % G['u36']); c('CM', 19, '161.4 kΩ total', R('R302') + R('R303') == 161400, 'ja'); c('CM', 19, '2.69 MΩ', R('R305') + R('R306') + R('R331') == 2.69e6, 'ja')
c('CM', 23, '43.000 V on and 42.402 V off', nah(G['ch_on'], 43, 1e-4) and nah(G['ch_off'], 42.402, 1e-4), '%.3f / %.3f V' % (G['ch_on'], G['ch_off'])); c('CM', 23, '174 kΩ/10.0 kΩ', nah(G['ch_ov'], 46, 1e-4), '%.2f V' % G['ch_ov'])
c('CM', 35, 'Vishay RH10010R00FE01**, 10 Ω', False, '2 × 8,2 Ω (Entscheidung 2026-12-18)', 'U'); c('CM', 39, '8.60 A | 369.8 W', False, '%.2f A, %.0f W' % (G['bank43'], 43 * G['bank43']), 'U'); c('CM', 45, '0.24777 V', nah(G['ntc_hot'], .24777, .001), '%.5f V' % G['ntc_hot']); c('CM', 45, '2.47525 V', nah(G['ntc_open'], 2.47525, .001), '%.5f V' % G['ntc_open'])
c('CM', 49, 'at 9.29 A', False, 'bei 46 V und −1 %%: %.2f A' % G['bank46max'], 'U'); hyst = 0.577; c('CM', 55, '5.36 kHz', False, 'mit 4,059 Ω: %.2f kHz; Rippel je Kondensator %.2f A' % (G['bank46max'] / (4 * 752e-6 * hyst) / 1e3, G['bank46max'] / 4), 'U')
c('CM', 57, 'R332, 22.0 kΩ/1%', R('R332') == 22e3, 'ja'); c('CM', 65, 'approximately 9.3 A chopper pulse', False, '%.1f A bei 46 V; Nennstrom des Steckers 12 A' % G['bank46max'], 'U'); c('CM', 81, 'J15 | 1 CHOP_TEMP_ADC', N('J15', 1) == 'CHOP_TEMP_ADC', 'J15.1 = CHOP_TEMP_CONNECTOR (R414 1 kΩ)', 'U')
c('CM', 82, '3 LOGIC_GND', N('J16', 3) == 'LOGIC_GND', 'J16.3/J17.3 = CAN_GND (R419 100 Ω)', 'U'); c('CM', 91, 'seven shaped 2 mm copper bars', False, 'entfallen (E1)', 'U'); c('CM', 99, 'The current PCB (Revision A2)', False, 'A3', 'U')
c('CM', 75, 'J9 | 1 PC_BUCK_IN_P, 2 PC_N | 0.75 mm²', True, 'CONNECTOR_ASSEMBLY Z. 34 nennt 1.0 mm²')
# ---------------- HIGH_CURRENT_RULES, interfaces, Rückverfolgung, Annahmen, Übrige
c('HC', 3, 'Auf A2 enthalten die Ausnahmegruppen 447 Elemente', False, 'A3: 436 + 16 + 6 = 458', 'G'); c('HC', 70, 'BB7 übernehmen den durchgehenden Rückweg', False, 'keine Schienen in A3', 'U'); c('HC', 73, 'Etwa 9,3-A-Anfangsstrom', False, '%.1f A' % G['bank46max'], 'U')
c('IL', 27, 'Micro-Fit 3.0 2-pin candidate', False, 'J7: Phoenix 1776508', 'U'); c('IL', 33, '8.6 A pulse case', False, '10,5 A bei 43 V', 'U'); c('IL', 65, 'specified copper-strip/busbar solution', False, 'entfallen (E1)', 'U'); c('IL', 80, 'four mounting holes', False, 'zehn Löcher H1–H10', 'U')
c('REQ', 422, 'calculated_copper_strip_or_busbar', False, 'PCB-002 (LOCKED): A3 hat keine Schiene', 'U'); c('REQ', 455, 'pulse_current_a: 8.6', False, 'CHOP-002 nennt 10,5 A', 'U'); c('REQ', 151, 'overcurrent_trip_a: 80', nah(G['main_oc'], 80), '%.1f A' % G['main_oc']); c('REQ', 182, 'requested_delay_s: 0.16', nah(G['mot_off'][1], .16, .02), '%.3f s' % G['mot_off'][1])
c('TR', 36, 'OC 65.09 A equation', False, '%.1f A; UV-Verzögerung 0,5 s statt „native fast UV“' % G['main_oc'], 'U'); c('TR', 38, 'Q7–Q10 same exact 100 V FET', False, 'PSMN1R4-100ASEJ, Rampe C400/R400', 'U'); c('TR', 51, '10 Ω/100 W parallel; 5 Ω, 8.6 A/369.8 W', False, '8,2 Ω, 4,1 Ω, 10,5 A/451 W', 'U')
c('TR', 60, 'A09 exact converter model remains unresolved', False, 'Mean Well DDR-30L-5 (2026-12-16)', 'U'); c('TR', 81, 'Seven shaped 2 mm Cu-ETP underside bars', False, 'keine Schienen, keine BC/NB', 'U'); c('TR', 83, 'four mount positions H1 (9, 9)', False, 'zehn Löcher', 'U'); c('TR', 85, '~9.3 A worst pulse', False, '%.1f A' % G['bank46max'], 'U')
c('AS', 14, 'Main UV is native **fast** protection', False, 'A3: τ = %.2f s' % G['tau_uv'], 'U'); c('AS', 16, 'Main OC 65.09 A nominal', False, '%.1f A; C10 10 µF' % G['main_oc'], 'U'); c('AS', 17, 'Q1–Q10 PSMN1R0-100ASFJ', False, 'Q7–Q10 PSMN1R4-100ASEJ', 'U'); c('AS', 18, '5 Ω bank', False, '4,1 Ω', 'U'); c('AS', 24, 'H1–H4 at (9, 9)', False, 'zehn Löcher, keine Schienen', 'U')
c('HO', 122, '33.0 V warning/10 s, 31.5 V task rejection/5 s, 30.5 V controlled shutdown', False, 'SW-002: 33,5/33,0/31,5 V', 'U'); c('HO', 124, 'main latch around 65 A/0.5 s', False, '80 A', 'U'); c('HO', 181, 'two external 10 ohm/100 W', False, '2 × 8,2 Ω', 'U'); c('BR', 48, 'about 8.6 A at 43 V', False, '10,5 A', 'U'); c('BR', 19, 'segmented bars', False, 'keine Schienen', 'U')
c('RA', 33, 'zwei externen 10-Ω-Widerständen', False, '8,2 Ω', 'U'); c('CA', 37, 'zur5-Ω-Bank', False, '4,1 Ω', 'U'); c('CA', 49, '3LOGIC_GND', False, 'CAN_GND', 'U'); c('PF', 30, 'BC/NT:31 Verschraubungs-PTH', False, 'A3: keine Schraubstellen', 'U'); c('AP', 527, 'nennt keine Schienen und gilt unverändert', False, 'Z. 11, 19 und 30 der Unterlage nennen Schienen, Folie und 31 Schraublöcher', 'F')
c('PA', 29, 'die PMU schließt das andere Ende fest ab', not B['R243']['dnp'], 'R243, R244, C244 unbestückt: kein Abschluss auf der PMU', 'F'); c('PA', 36, 'Mittelpunkt an Pin 2 (1,65 V = kein Strom)', False, 'mit R403 100 kΩ an HALL_SIGNAL: 3,3 V · 9,09/(10+9,09) = %.3f V' % (3.3 * par(1e4, R('R403')) / (1e4 + par(1e4, R('R403')))), 'F')
c('FN', 6, 'finished thickness 1.6 mm', False, 'PCB_STACKUP_PRESSFIT Z. 7 verlangt 1,60 +0,10/−0,00 mm; Toleranz fehlt', 'F')
# ---------------- Änderungsliste und Entscheidungen
c('AL', 51, 'in Reihe mit 10 Ω 0805', R('R400') == 10, 'R400 = 1 kΩ', 'F'); c('AL', 58, 'Serienwiderstände 10 kΩ zwischen Fehlerleitung und ESP32', R('R411') == 1e4, 'R410 330 kΩ, R411–R413 100 kΩ', 'F'); c('AL', 194, '10 kΩ Pull-up nach `V3V3`', R('R406') == 1e4, 'R406 = 22 kΩ', 'F')
c('AL', 3, 'Im KiCad-Projekt ist nichts umgesetzt', False, 'umgesetzt laut Abschnitt 8/9 derselben Datei und Netzliste', 'U'); c('EN', 3, 'Umgesetzt ist davon noch nichts', False, 'umgesetzt', 'U'); c('EN', 426, 'Serienwiderstände 10 kΩ an IO35–IO38', False, '330/100 kΩ', 'F'); c('EN', 434, 'Gate-Kondensator 47 nF mit 10 Ω bleibt', False, '1 kΩ', 'F')
c('EN', 91, 'rechnerisch 79,8 A', nah(G['main_oc'], 79.8, .001), '%.2f A' % G['main_oc']); c('EN', 83, 'High-Pegel 2,93 V', nah(G['mainflt'], 2.93, .002), '%.3f V' % G['mainflt']); c('AL', 163, 'Kontaktstrom 1,7 mA', nah(G['permit_i'], 1.7, .002), '%.2f mA' % G['permit_i']); c('AL', 164, 'liegt bei 2,55 V', nah(G['permit'], 2.55, .002), '%.3f V' % G['permit'])
c('EN', 168, 'Motion-Gate ab 57–64 A nach 0,35–0,68 s', False, 'E13 hat C10 geändert', 'U')
# ---------------- Fertigungsunterlagen, weitere Anforderungen
V = json.loads((A/'modell/platine_vias.json').read_text()); PBT = json.loads((A/'modell/platine_bauteile.json').read_text()); BAHN = json.loads((A/'modell/platine_bahnen.json').read_text())
npth = sum(1 for b in PBT.values() for q in b['pads'] if q.get('art') == 'NPTH'); pth = len(V) + sum(1 for b in PBT.values() for q in b['pads'] if q.get('art') == 'PTH')
klein = sum(1 for b in PBT.values() for q in b['pads'] if q.get('bohrung') and min(x for x in (q['bohrung'] if isinstance(q['bohrung'], list) else [q['bohrung']])) == 0.2)
via = lambda x, y, d: any(abs(v['x'] - x) < .01 and abs(v['y'] - y) < .01 and v['bohrung'] == d and v['netz'] == 'BATT_N' for v in V)
c('FN', None, '2306 plated and 10 non-plated holes', (pth, npth) == (2306, 10), 'Platine %d metallisiert, %d nicht metallisiert' % (pth, npth)); c('FN', None, 'Smallest drill 0.2 mm (18 holes, in pads)', klein == 18, '%d Pads mit 0,2-mm-Bohrung (U10.41)' % klein)
c('FN', None, 'X 40.0 mm / Y 176.0 mm (drill 0.4 mm) and X 90.0 mm / Y 176.0 mm (drill 0.3 mm)', via(40, 176, .4) and via(90, 176, .3), 'beide Vias vorhanden, Netz BATT_N')
c('FN', None, 'Minimum track width and spacing 0.20 mm / 0.20 mm', min(b['breite'] for b in BAHN) >= .2, 'kleinste Bahn 0,20 mm; KiCad-Prüflauf mit 0,199 mm Mindestabstand ohne Meldung (B01_drc_mindestabstand_020.json)')
c('FN', None, 'Material FR-4 with Tg 125-135 C', True, 'gleich PCB_STACKUP_PRESSFIT Z. 23'); c('EM', None, 'FR-4 TG150 oder höher', False, 'entschieden ist Tg 125–135 °C (ENTSCHEIDUNGEN, Nachtrag 2026-12-18)', 'G'); c('EM', None, 'der Rohbohrer ist Sache des Fertigers', False, 'Fertigerangaben und Press-fit-Unterlage: Rohbohrung 1,600 +0/−0,030 mm gehört zur Vorgabe', 'U')
c('MR', 32, '1,6 mm, ENIG', False, 'Toleranz +0,10/−0,00 mm fehlt', 'F'); c('GES', 30, '1,6–1,7 mm', True, 'gleich PCB_STACKUP_PRESSFIT Z. 7'); c('BR', 21, '1.60–1.70 mm thickness', True, 'gleich'); c('AS', 24, 'finished board thickness is 1.60–1.70 mm', True, 'gleich'); c('TR', None, '1.60–1.70 mm between outer copper faces', True, 'gleich')
c('AN', None, 'Assemble all 378 SMD parts', True, '378 Teile, 143 Zeilen'); c('AN', None, 'C244, J13, R243, R244, R415', sorted(r for r, b in B.items() if b['dnp']) == ['C244', 'J13', 'R243', 'R244', 'R415'], 'gleich DNP-Kennzeichen im Schaltplan')
c('XS', None, 'Träge Sicherung 15 A mit Halter im Bankkabel', False, 'widerspricht TOP-005 (LOCKED) und CHOP-001', 'F')
c('REQ', None, 'calculated_full_scale_a: 327.68', nah(163.84e-3 / RS, 327.68, 1e-4), '%.2f A' % (163.84e-3 / RS)); c('REQ', None, 'hardware_uv_trip_v: 29.0', nah(G['main_uv'], 29.0), '%.2f V' % G['main_uv']); c('REQ', None, 'restart_recovery_voltage_v: 32.0', nah(G['main_uvr'], 32, .02), '%.2f V (Abweichung in der Matrix genannt)' % G['main_uvr'])
c('REQ', None, 'short_circuit_trip_a: 120', nah(G['main_scp'], 120), '%.1f A' % G['main_scp']); c('REQ', None, 'effective_resistance_ohm: 4.1', True, 'externe Stückliste 2 × 8,2 Ω'); c('REQ', None, 'current_at_43v_a: 10.5', nah(G['bank43'], 10.5), '%.2f A' % G['bank43'])
c('REQ', None, 'off_below_v: 42.4', nah(G['ch_off'], 42.4, .001), '%.3f V' % G['ch_off']); c('REQ', None, 'on_at_v: 43.0', nah(G['ch_on'], 43, .001), '%.3f V' % G['ch_on']); c('REQ', None, 'hardware_motion_off_at_v: 46.0', nah(G['ch_ov'], 46, .001), '%.2f V' % G['ch_ov'])
c('REQ', None, 'allowed_input_current_near_low_battery_a: 3.0', nah(G['ilim_pc'], 3, .01), 'U3 ILIM %.2f A' % G['ilim_pc']); c('REQ', None, 'data_series_resistor_ohm_range: [220, 330]', R('R248') == 330, 'R248'); c('REQ', None, 'local_bulk_capacitance_uf: 1000', M('C246') == 'EEU-FR1A102', 'C246 1000 µF/10 V')
t31 = [-226e3 * 10e3 / 236e3 * C('C401') * k * math.log(1 - 1.242 / (31 * 10 / 236)) for k in (.79, 1, 1.21)]
c('PM', None, 'Unterspannungsmeldung von U5 nach dem Start, rund 0,25 s', True, 'gilt bei rund 35 V; bei 31 V nach dem Einschalten %.2f/%.2f/%.2f s (Mindestwartezeit des Parameters 0,5 s)' % tuple(t31))
# ---------------- lesbarer Stromlaufplan
c('S1', 38, 'Bremswiderstände 2 × 10 Ω', False, '2 × 8,2 Ω (Seite 4 desselben Plans)', 'F'); c('S6', 38, 'Abschalten bei 46,1 V', False, '%.2f V (Fließtext derselben Seite: 49,4 V)' % G['efuse_ov'], 'F'); c('S3', 161, 'Filter R416/C401', False, 'zeitbestimmend sind R62‖R63 = 9,58 kΩ und C401; R416 liegt hinter dem Kondensator', 'F')
c('S4', 78, 'Bremswiderstand 4,1 Ω', True, 'ja')
n = {'stimmt': 0, 'F': 0, 'U': 0, 'G': 0, '-': 0, 'zitat': 0}
for doc, z, text, ok, a3, art in Z:
    vorhanden = text in TXT[doc][z - 1]
    if not vorhanden: n['zitat'] += 1; print('ZITAT NICHT GEFUNDEN', doc, z, repr(text), '|', TXT[doc][z - 1][:160])
    u = 'stimmt' if ok else {'F': 'FALSCH UND IRREFÜHREND', 'U': 'VERALTET, NICHT GEKENNZEICHNET', 'G': 'veraltet, gekennzeichnet', '-': '???'}[art]
    n['stimmt' if ok else art] += 1
    print('%-3s Z.%-4d %-78s | %s | %s' % (doc, z, text[:78], a3, u))
print('Summe', len(Z), n)
print({k: (tuple(round(x, 4) for x in v) if isinstance(v, tuple) else round(v, 4)) for k, v in G.items()})
print('Kürzel:', D)
