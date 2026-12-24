#!/usr/bin/python3.12
"""LA2: erzeugt die Ereignistabelle (JSON-Zeilen und Markdown) aus den Endläufen voll_{A3,K,O}_*.json und den langsamen Rechnungen (freigabe.txt, freigabe2.txt)"""
from LA2_ereignistab import *
def z_(v):
    s = ('%.0f' % v if abs(v) >= 100 else '%.1f' % v if abs(v) >= 1 else '%.2f' % v); s = s.replace('.', ',').replace('-', '−'); return '0' if s in ('−0,00', '0,00') else s
TEXT = {'VSmin': 'U1.VS gegen Masse, kleinster Wert', 'VSmax': 'U1.VS gegen Masse, größter Wert', 'CSmin': 'U1.CS+/CS−/ISCP, kleinster Wert', 'CSmax': 'U1.CS+/CS−/ISCP, größter Wert', 'Cmin': 'U1.C, kleinster Wert', 'Cmax': 'U1.C, größter Wert', 'CSD': 'U1.CS+/ISCP gegen CS−, Betrag', 'OVSmin': 'U1.OUT gegen VS, kleinster Wert', 'OVSmax': 'U1.OUT gegen VS, größter Wert', 'CAPmin': 'U1.CAP gegen OUT, kleinster Wert', 'CAPmax': 'U1.CAP gegen OUT, größter Wert', 'CA': 'U1.C gegen A, größter Wert', 'U11': 'U11.IN+/IN−/VBUS, kleinster Wert', 'U11max': 'U11.IN+/IN−/VBUS, größter Wert', 'SRC': 'U2.SRC gegen Masse, kleinster Wert', 'U2CS': 'U2.CS+/CS−/ISCP, kleinster Wert', 'CSSRC': 'U2.CS gegen SRC, größter Wert', 'PD': 'U2.PU/PD gegen SRC, größter Wert', 'CSD2': 'U2.CS+ gegen CS−, Betrag', 'ICS': 'U2: Strom in CS+', 'Flanke': 'U2.CS+/CS−/ISCP, Flanke über 100 ns', 'INmin': 'U3/U4.IN, kleinster Wert', 'INmax': 'U3/U4.IN, größter Wert', 'OUT': 'U3/U4.OUT, kleinster Wert', 'U30': 'U30.IN, kleinster Wert', 'V13': 'V(DS) Q1–Q3', 'V46': 'V(DS) Q4–Q6', 'V710': 'V(DS) Q7–Q10', 'EKV': 'Spannung am Elko'}
EINH = {'ICS': 'A', 'Flanke': 'V/µs'}
FTX = {'EN': 'U1.EN unter 0,41 V (Freigabe fällt kurz weg), Anteil', 'POR': 'U1.VS unter Rücksetzschwelle 2,45 V, Anteil', 'OVP': 'U3/U4 trennen wegen Überspannung für Millisekunden, Anteil', 'TR': 'U3 oder U4 trennt kurz (rund 0,7 bis 0,9 ms), Anteil', 'U1SCP': 'U1 schaltet mit aus, Anteil'}
def daten(nurAK=False):
    """Zeilen; weggelassen werden Größen, die einer gezeigten fast gleich sind: CS+/CS−/ISCP von U1 (wie VS, außer mit Satz K unter 0 V), CAP gegen OUT (= 13,2 V − (OUT gegen VS)), V(DS) Q4–Q6 (= C gegen A)"""
    R = {n: lade(n) for n in ('A3', 'K', 'O')}; Z = []
    for e in R['A3']:
        w = {q: {n: zeile(R[n], e, q) for n in R} for q in G2}; wahl = [q for q in G2 if q != 'EKV' and (w[q]['A3']['nah'] or w[q]['K']['nah'] or w[q]['O']['nah'])]
        if nurAK: wahl = [q for q in wahl if w[q]['A3']['nah'] or w[q]['K']['nah']]
        if 'VSmin' in wahl and 'CSmin' in wahl and w['CSmin']['K']['zieh'] > 0: wahl.remove('CSmin')
        for a_, b_ in (('OVSmin', 'CAPmax'), ('OVSmax', 'CAPmin'), ('CA', 'V46')):
            if a_ in wahl and b_ in wahl: wahl.remove(b_)
        if not wahl: wahl = ['VSmin', 'INmax']
        for q in wahl: Z.append(dict(e=e, q=q, text=TEXT[q], grenze=G2[q][2], einh=EINH.get(q, 'V'), **{n: w[q][n] for n in R}))
        for f, (t, g) in FUN.items():
            if f == 'U1SCP' and ('Überstrom U1' in e or 'Systembus' in e) or f == 'POR' and 'Anstecken' in e: continue
            a = {n: 100 * np.mean([g(w_) for t_, w_ in zip(*R[n][e]) if t_[0] == 'z']) for n in R}
            if max(a[n] for n in (('A3', 'K') if nurAK else R)) > 0: Z.append(dict(e=e, q=f, text=FTX[f], grenze=None, einh='%', **a))
    return Z
def u_(z, einh): return '%s (ungünstigste Ziehung), %s (Eckfall); außerhalb %s %% der Ziehungen' % (z_(z['zieh']), z_(z['eck']), z_(z['anteil']) if z['anteil'] % 1 else '%.0f' % z['anteil'])
def json_zeilen():
    J = []
    for z in daten(True):
        if z['grenze'] is None: J.append(dict(ereignis=z['e'], groesse=z['text'], grenze='Ziel 0 %', heute_typ='', heute_unguenstig='%.0f %% der Ziehungen' % z['A3'], mit_satz_typ='', mit_satz_unguenstig='%.0f %% der Ziehungen' % z['K']))
        else: r = '≥ ' if G2[z['q']][1][0].endswith('|min') else '≤ '; J.append(dict(ereignis=z['e'], groesse=z['text'], grenze='%s%s %s' % (r, ('%g' % z['grenze']).replace('.', ',').replace('-', '−'), z['einh']), heute_typ='%s %s' % (z_(z['A3']['typ']), z['einh']), heute_unguenstig=u_(z['A3'], z['einh']), mit_satz_typ='%s %s' % (z_(z['K']['typ']), z['einh']), mit_satz_unguenstig=u_(z['K'], z['einh'])))
    L = [('Einschalten des Hauptschalters auf den Systembus', 'Einschaltstrom', 'kein eigener Grenzwert', '0,8 bis 1,9 A', '1,4 A (ein FET trägt alles)', '9,1 A', '17,5 A (ein FET trägt alles)'),
         ('Einschalten des Hauptschalters auf den Systembus', 'SOA-Ausnutzung Q1–Q3', '≤ 1', '0,01', '0,01', '0,03', '0,07'), ('Einschalten des Hauptschalters auf den Systembus', 'Sperrschicht Q1–Q3 (Start 60 °C)', '≤ 175 °C', '60 °C', '61 °C', '64 °C', '69 °C'),
         ('Einschalten auf Kurzschluss am Systembus, 5 mΩ bis 8 Ω', 'SOA-Ausnutzung Q1–Q3', '≤ 1', '1,44 (Schwellen 0,3 V verschieden)', '2,92 (Schwellen 0,5 V verschieden, langsame Schaltung); 3,83 (ein FET trägt alles)', '0,40', '0,65; 1,44 (ein FET trägt alles, bei Teilen einer Rolle nicht zu erwarten)'),
         ('Einschalten auf Kurzschluss am Systembus, 5 mΩ bis 8 Ω', 'Sperrschicht Q1–Q3 (Start 60 °C)', '≤ 175 °C', '171 °C', '199 °C', '119 °C', '157 °C'),
         ('Hochlauf des Motion-Gates, 2,5/4,3/6,7 mF', 'größter Strom', 'Abbruchschwelle 12 A', '2,5/4,3/6,5 A', '4,9/6,7/9,2 A (13 V, 97 °C, 2 A Grundlast)', '2,5/4,3/6,5 A', '4,9/6,7/9,2 A'), ('Hochlauf des Motion-Gates, 2,5/4,3/6,7 mF', 'SOA-Ausnutzung Q7/Q8', '≤ 1', '0,06/0,10/0,14', '0,20/0,32/0,47', '0,06/0,10/0,14', '0,20/0,32/0,47'),
         ('Freigabe auf bestehenden Kurzschluss und auf 0,3 bis 8 Ω', 'SOA-Ausnutzung Q7/Q8', '≤ 1', '1,63', '2,51 (97 °C, 0,5 V); 3,92 (97 °C, ein FET trägt alles)', '0,31', '0,52 (97 °C, 0,5 V); 0,65 (97 °C, ein FET trägt alles)'), ('Freigabe auf bestehenden Kurzschluss und auf 0,3 bis 8 Ω', 'Sperrschicht Q7/Q8', '≤ 175 °C', '280 °C', '326 bis 457 °C', '107 °C', '147 bis 160 °C')]
    k = ('ereignis', 'groesse', 'grenze', 'heute_typ', 'heute_unguenstig', 'mit_satz_typ', 'mit_satz_unguenstig'); return [dict(zip(k, x)) for x in L] + J
def md():
    A = ['| Ereignis | Größe | Grenze | heute: typ / Ziehung / Ecke (Anteil) | Satz K | Satz O |', '|---|---|---|---|---|---|']; vor = None
    f = lambda z: '%s / %s / %s (%.0f %%)%s' % (z_(z['typ']), z_(z['zieh']), z_(z['eck']), z['anteil'], ' **!**' if z['schlecht'] else '')
    for z in daten():
        e = z['e'] if z['e'] != vor else ''; vor = z['e']
        if z['grenze'] is None: A.append('| %s | %s | 0 %% | %.0f %% | %.0f %% | %.0f %% |' % (e, z['text'], z['A3'], z['K'], z['O']))
        else: A.append('| %s | %s | %s %s | %s | %s | %s |' % (e, z['text'], ('%g' % z['grenze']).replace('.', ',').replace('-', '−'), z['einh'], f(z['A3']), f(z['K']), f(z['O'])))
    return '\n'.join(A)
if __name__ == '__main__':
    J = json_zeilen(); json.dump(J, open(WK + 'ereigniszeilen.json', 'w'), ensure_ascii=False, indent=1); open(WK + 'ereignistab.md', 'w').write(md()); print(len(J), 'Zeilen', len(md()), 'Zeichen'); print('\n'.join(md().split('\n')[:30]))
