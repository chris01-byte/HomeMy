#!/usr/bin/python3.12
"""LA1: schreibt abhilfe/LA1.md und abhilfe/LA1_daten.json aus LA1_satz.py, LA1_tabelle.json und den gesicherten Läufen"""
import json,re,os,sys; sys.dont_write_bytecode=True
from LA1_satz import *
from LA1_tabelle import D,z,CD
B='../abhilfe/'; T=json.load(open('LA1_tabelle.json'))
def zahl(t):
    if t in('–',''): return None
    m=re.search(r'(−?)(\d+(?:,\d+)?)',t.split(';')[-1].replace('> ','')); return None if not m else (-1 if m[1] else 1)*float(m[2].replace(',','.'))
def urteil(gz,w):
    v=zahl(w); m=re.search(r'([≥≤])\s*(±?)(−?)(\d+(?:,\d+)?)',gz)
    if v is None or not m: return '–'
    g=(-1 if m[3] else 1)*float(m[4].replace(',','.'))
    if m[1]=='≥': ok=v>=g; res=v>=.9*g if g<0 else v>=1.1*g
    else: ok=v<=g; res=v<=.9*g
    if '°C' in gz: res=v<=g-7.5
    return 'hält' if ok and res else ('hält knapp' if ok else 'überschritten')
for t in T: t['urteil_heute']=urteil(t['grenze'],t['heute_unguenstig']); t['urteil_mit_satz']=urteil(t['grenze'],t['mit_satz_unguenstig']); t['urteil_ohne_kupfer']=urteil(t['grenze'],t['ohne_kupfer_unguenstig'])
def rows(w): return '\n'.join('| '+' | '.join(str(x).replace(' | ','; ') for x in r)+' |' for r in w)
def kopf(*k): return '| '+' | '.join(k)+' |\n|'+'---|'*len(k)+'\n'
# Einzelbausteine
def g(ev,ec,s,f):
    r=D.get((ev,ec,s)); return None if not r or 'FEHLER' in r else f(r)
def zz(x,n=0): return '–' if x is None else z(x,n)
IN=lambda r:max(r['IN3max'],r['IN4max'])
E=[('heute','heutiger Stand'),('1 R7-R10 47','R7 bis R10 = 47 Ω'),('1 R7-R10 100','R7 bis R10 = 100 Ω'),('1 Elko 220u 0,19','Elko 220 µF, gesamt 0,19 Ω'),('1 Elko 220u 0,05','Elko 220 µF, gesamt 0,05 Ω'),('1 C1 1u','C1 = 1 µF'),('1 Eingang 4,7u+0,33','4,7 µF + 0,33 Ω an Q1 bis Q3'),('1 C21/C26 1u','C21/C26 = 1 µF'),('1 C21/C26 4,7u','C21/C26 = 4,7 µF'),('1 C21/C26 4,7u+0,15','C21/C26 = 4,7 µF + 0,15 Ω'),('1 Klemmdiode IN','Klemmdiode an IN'),('1 D2 breit','D2 breit angeschlossen'),('1 2x4,7u an RSH2','2 × 4,7 µF an RSH2'),('1 CS-Filter U2','Filter 4,7 Ω/100 nF an CS± von U2'),('1 Diode auf R415','Diode auf R415'),('1 VS-Filter','VS-Filter mit Diode'),('1 D404 x4','D404 viermal so groß'),('1 R400 4,7k','R400 = 4,7 kΩ')]
F33=lambda r:r['SR33']
et=[]
for k,n in E: et.append((n,zz(g('J3 Klemme','typ',k,lambda r:r['SRCmin']))+' / '+zz(g('J3 Klemme','hart',k,lambda r:r['SRCmin'])),zz(g('J3 Klemme','typ',k,F33)),zz(g('J3 Klemme','typ',k,IN))+' / '+zz(g('J3 Klemme','hart',k,IN)),zz(g('J9 Klemme','hart',k,lambda r:r['IN3max'])),zz(g('Stopp 110 A','hart',k,lambda r:r['CS1min'])),zz(g('SYS Motion aus','typ',k,lambda r:r['VS1min']))+' / '+zz(g('SYS Motion aus','typ',k,lambda r:r['CS1min']))))
ev=[(t['ereignis'],t['groesse'],t['grenze'],t['heute_typ'],t['heute_unguenstig'],t['mit_satz_typ'],t['mit_satz_unguenstig'],t['urteil_mit_satz'],t['ohne_kupfer_typ'],t['ohne_kupfer_unguenstig'],t['urteil_ohne_kupfer']) for t in T]
def satz(S): return rows([(x['nr'],'**%s**. %s'%(x['teil'][0].upper()+x['teil'][1:],x['aenderung']),x['wert'],'%s; %s'%(x['bauform'],x['bestellnummer']) if x['bestellnummer']!='–' else x['bauform'],x['ort'],{'layout':'Layout','bestueckung':'Bestückung','firmware':'Firmware'}[x['art']],', '.join(x['erledigt'])) for x in S])
def nachweis(S): return rows([(x['nr'],x['nachweis']) for x in S])
MD=f'''# Gemeinsame Abhilfe für den Leistungsteil (Prüfer LA1, ngspice)

Stand 22.12.2026. Alle Zahlen sind gerechnet; an der Platine ist nichts gemessen. „Typisch“ heißt mittlere Quelle (40,8 mΩ, 0,96 µH), mittlere Bausteine, 42 V. „Ungünstig“ ist der schlechteste Wert aus den Ecken (steife Quelle mit schnellen Halbleitern, weiche Quelle mit langsamen), mit und ohne Wandler und Antriebe, oder aus 60 bis 100 Zufallsziehungen.

## 1 Ergebnis in Kürze

1. Ein gemeinsamer Satz von Änderungen ist möglich. Der Kern sind ein gedämpfter Elko am Systembus (220 µF mit 0,15 Ω), 100 Ω an R7 bis R10, je eine Klemmdiode an IN von U3 und U4, größere Kondensatoren an C1, C21 und C26, ein kleines Filter an den Messeingängen von U2 und eine Abbruchregel in der Firmware (K1 bis K11).
2. Mit dem Kern halten alle geforderten Ereignisse die Grenzwerte mit mindestens 10 % Reserve ein, bis auf den Kurzschluss unmittelbar am Systembus. Ausnahmen mit kleiner Folge stehen in Abschnitt 9.
3. Für den Kurzschluss unmittelbar am Systembus braucht U1 einen Zusatz: VS über 100 Ω mit Kondensator und Diode, Widerstände und Schottkydioden an den Messeingängen, Q1 bis Q3 mit verstärkter SOA (Z1 bis Z4). Dann bleibt U1 innerhalb seiner Grenzen und schaltet ab. IN von U3 und U4 fällt trotzdem auf bis zu −7,6 V (erlaubt −0,3 V). Das verhindert kein geprüfter Baustein; die Platine gilt danach als beschädigt.
4. Die Bausteine gehören zusammen. Einzeln schaden mehrere: Der Elko allein zieht SRC von U2 beim Klemmenkurzschluss auf −59 statt −39 V, 100 Ω allein heben den Eingang der eFuses auf 68,6 V, C1 = 1 µF allein hebt VS von U1 bei einem Kurzschluss auf der Platine auf bis zu 81 V.
5. Ohne Kupferänderung (Satz O, mit einem von Hand verdrahteten Elko) halten Stopp, Rückspeisung, Wackelkontakt, Freigabe auf Kurzschluss, Kurzschluss an J9 und J10 und an Motorkabeln ab 0,3 m Länge. Nicht beherrscht werden der Kurzschluss direkt an den Klemmen J3 bis J6 (eFuse-Eingang 64 V typisch, 85 V ungünstig; Flanke 100 V/µs), an J8 (nur Flanke, 83 V/µs) und auf der Platine.
6. Der breite Anschluss von D2 ist für die Grenzwerte nicht mehr nötig, wenn U3 und U4 eigene Klemmdioden haben. Er bleibt trotzdem sinnvoll, sobald das Layout offen ist.
7. A01 (höchstens 100 µF am Systembus) ist nur die Vorgabe für den ersten Einschaltversuch, keine Grenze der Platine. 234 µF sind für Q1 bis Q3 unkritisch (Ausnutzung der SOA höchstens 0,23). Die Annahme muss geändert werden.

## 2 Modell und Prüfung

- Gesamtmodell in ngspice-42: 45 bis 50 Anschlüsse der Kupferflächen mit allen Kopplungen (Matrix aus der Feldrechnung U02, 2 MHz, um 21 Anschlüsse erweitert), Messleitungen, Transistormodelle nach Datenblatt, eigene Verhaltensmodelle für U1, U2, U3, U4 mit den in W03 an Messkurven geeichten Zeiten und Schwellen, Messstrecke A–C 0,63 mΩ/0,7 nH.
- Verkleinertes Modell der Akkuschleife für Stopp, Rückspeisung und Wackelkontakt (0,3 s je Lauf) für die Streuungsrechnung.
- Matrix und Schaltungsauszug selbst geprüft: symmetrisch, positiv definit; sechs Schleifen mit eigenem 0,5-mm-Raster auf 2 bis 10 % bestätigt. Die Matrix zeigt D2 fälschlich breit angeschlossen; die dünne Bahn (82 mΩ) ist hier ergänzt. Mit der 50-kHz-Matrix bleibt Satz K innerhalb der Grenzen (SRC −21 V, Flanke 51 V/µs, IN 57 V, VS 65 V).

{kopf('Bekanntes Ergebnis','Quelle','dieses Modell')}{rows([
('Stopp aus 45 A, 37 V: Systembus höchstens 46,3 V, VS mindestens 33,9 V, U1 sperrt nicht','W03','45,3 V; 33,3 V; sperrt nicht'),
('Stopp aus 100 A, 37 V: Systembus 53,2 V, U1 sperrt nach 9,4 µs','W03','53,7 V; 8,1 µs'),
('Klemmenkurzschluss: Rückstrom durch U3 133 A, Abschaltstrom 271 A, VS 8,7 bis 58,2 V, Eingang U3 64,4 V','W03','130 A; 257 A; 8,4 bis 57,9 V; 65,4 V'),
('Klemmenkurzschluss: SRC von U2 −37 bis −49 V (U02), Median −50 V (W03)','U02, W03','typisch −39 V, Median von 40 Ziehungen −28 V'),
('Kurzschluss am Systembus, Motion aus: VS −11,7 V, Akkustrom 326 A, 1,7 µs unter der Rücksetzschwelle','W03','−13,8 V; 328 A; 1,8 µs'),
('Freigabe auf Kurzschluss, 1 m, 118 A: SRC −44,6 V mit 10 Ω, −13,7 V mit 47 Ω','U02','−37,8 V; −12,5 V'),
('Anteil der Stopps mit VS unter −1 V aus 30/45/60/80/100 A: 4/28/38/37/40 %','W03','5/50/50/43/35 % (je 60 Ziehungen)'),
('Motion-Rampe mit Abbruch 15 A/0,2 ms, 97 °C Fahne: 138 °C, einer allein 162 °C','T04-03','147 °C; 170 °C'),
])}

SRC wird hier weniger negativ als in W03, die Flanke an CS− steiler (Median 126 statt 92 V/µs, weil der Eintritt des Kurzschlusses mitzählt). Für Satz K ist das unerheblich: SRC behält mindestens 14 V Abstand.

## 3 Verwendete Grenzwerte

{kopf('Baustein','Grenze','Fundstelle')}{rows([
('U1 LM74930-Q1','VS, CS+, CS−, ISCP, C −1 bis 70 V; A −65 bis 70 V; CS+ und ISCP gegen CS− ±0,3 V; OUT gegen VS −65 bis 16,5 V; CAP gegen A und OUT höchstens 85 V; C gegen A höchstens 85 V; Rücksetzschwelle VS 2,1 bis 2,7 V','SNOSDF6, S. 5 und 6'),
('U2 TPS4811-Q1','VS, CS+, CS−, ISCP −1 bis 100 V; SRC −30 bis 100 V; PD, PU, BST gegen SRC −0,3 bis 16 V; CS+ gegen CS− ±0,3 V, dabei höchstens 100 mA für 1 ms; Flanke an den Drain-Eingängen 60 V/µs','SLUSEE5E, S. 7'),
('U3, U4 TPS2663','IN, OUT −0,3 bis 67 V; IN 75 V für 10 ms nur bei 25 °C','SLVSE94G, S. 5'),
('U11 INA228','IN+, IN−, VBUS −0,3 bis 85 V, 5 mA je Pin','SLYS021A, S. 3'),
('U30 TPS7A4001','IN −0,3 bis 105 V; OUT höchstens 0,3 V über IN','SBVS162B, S. 4'),
('Q1 bis Q10','100 V, 175 °C; SOA Bild 3: bei 42 V und 25 °C für 1/10 ms ASF 20/7 A, 1R4-ASE 55/26 A, 1R0-ASE 100/42 A','Nexperia 20.10.2025, S. 3 und 4'),
('D1, D2 PTVS1-043C-H','Durchbruch 48 bis 53 V, 56 V typisch bei 1 kA (8/20 µs); keine Angabe zur Haltespannung','Bourns, S. 2'),
])}

Dazu gelten MAIN-001 (Rückstromsperre, Neustart nur über den Taster, drei Transistoren je Bank), MOT-001 (Freigabe nach Fehler nur durch den ESP32), BAT-003 (keine Rückspeisung in den Akku) und E4c (Sofort-Stopp, „der Rechner läuft weiter“). Beide Sätze halten sie ein. Die Rückstromsperre von U1 über den Pin MODE abzuschalten wäre der einfachste Weg gegen die negativen Spitzen, ist aber nach MAIN-001 und BAT-003 nicht erlaubt.

## 4 Ereignistabelle: heute, mit Satz K, mit Satz O

„hält“: mindestens 10 % Reserve zum Grenzwert (bei Temperaturen 10 % der zulässigen Erwärmung). „hält knapp“: unter dem Grenzwert, aber weniger Reserve. „> 500“: der genaue Wert ist numerisch unscharf. Beim Stopp ist „typisch“ der Median der Ziehungen mit 27,5 bis 42 V.

{kopf('Ereignis','Größe','Grenze','heute typ.','heute ungünstig','K typ.','K ungünstig','Urteil K','O typ.','O ungünstig','Urteil O')}{rows(ev)}

Häufigkeiten heute: Der Akkueingang fällt bei Stopps aus 25/45/60/80/110 A in 7/62/68/52/39 % der Ziehungen unter −1 V (Akku 27,5 bis 42 V), der eFuse-Eingang steigt aus 60/80/110 A in 1/8/18 % über 67 V, und die Überspannungsabschaltung der eFuses spricht in 44/70/76 % an. Beim Klemmenkurzschluss (40 Ziehungen, 33 bis 42 V, Kurzschlussschleife 5 bis 100 nH) liegen heute 45 % unter −30 V an SRC, 98 % über 60 V/µs (33 ns) und 18 % über 67 V am eFuse-Eingang; mit Satz K jeweils 0 %; mit Satz O 0, 85 und 0 %.

## 5 Bausteine einzeln

Jede Zeile ändert nur diese eine Stelle am heutigen Stand (V, V/µs; „typ. / ungünstig“).

{kopf('Baustein','SRC von U2, Klemme','Flanke CS−, Klemme typ.','eFuse-Eingang, Klemme','eFuse-Eingang, J9 ungünstig','CS− von U1, Stopp 110 A ungünstig','VS / CS− von U1, Kurzschluss auf der Platine typ.')}{rows(et)}

Pufferkondensator beim Stopp aus 110 A (je 40 Ziehungen, Akku 27,5 bis 42 V): Anteil der Fälle, in denen U1 den Akku trennt, und höchster eFuse-Eingang ohne Klemmdiode.

| wirksame Kapazität | 0,08 Ω | 0,10 Ω | 0,12 Ω | 0,15 Ω | 0,20 Ω | 0,30 Ω |
|---|---|---|---|---|---|---|
| 120 µF | 30 % / 52 V | 10 % / 54 V | 5 % / 55 V | 2 % / 58 V | 0 % / 63 V | 0 % / 68 V |
| 150 µF | 8 % / 51 V | 5 % / 53 V | 2 % / 55 V | 0 % / 58 V | 0 % / 62 V | 0 % / 68 V |
| 180 µF | 5 % / 51 V | 2 % / 52 V | 0 % / 54 V | 0 % / 56 V | 0 % / 62 V | 0 % / 68 V |
| 220 µF | 0 % / 50 V | 0 % / 52 V | 0 % / 54 V | 0 % / 56 V | 0 % / 61 V | 0 % / 68 V |
| 264 µF | 0 % / 50 V | 0 % / 52 V | 0 % / 54 V | 0 % / 56 V | 0 % / 61 V | 0 % / 67 V |

Ein einzelner Elko ohne Widerstand streut zu stark: Sein Innenwiderstand liegt neu und warm unter 0,05 Ω, gealtert und kalt über 0,1 Ω. Mit 0,15 Ω in Reihe bleibt der Zweig zwischen 0,17 und 0,30 Ω. Zusammen mit den Klemmdioden an U3 und U4 ist dieser ganze Bereich zulässig.

Geprüft und nicht aufgenommen: Statt des Elkos hält auch 4,7 µF mit 0,33 Ω am Akkueingang die Grenzwerte beim Stopp (RSH1 mindestens +12,5 V). Dann sperrt U1 aber weiter in 39 bis 89 % der Stopps, die eFuses trennen in 4 bis 31 % wegen Überspannung bis 6,7 ms lang, und E4c ist nicht sicher erfüllt.

## 6 Satz K: mit Kupferänderung

K1 bis K11 sind der kleinste Satz für alle geforderten Ereignisse außer dem Kurzschluss unmittelbar am Systembus. Z1 bis Z4 kommen für diesen Fall dazu. M1 ist von dieser Rechnung unabhängig und sollte beim Öffnen des Layouts mitgenommen werden, X1 liegt außerhalb der Platine.

{kopf('Nr.','Änderung','Wert, Toleranz, Spannung','Bauform; Beispiel','Ort','Art','erledigt (ganz oder zum Teil)')}{satz(SATZ_K)}

Nachweis je Maßnahme:

{kopf('Nr.','Ergebnis')}{nachweis(SATZ_K)}

Weglassprobe in der ungünstigen Ecke (alles andere bleibt):

{kopf('ohne','Folge')}{rows([
('K1/K2 Elko','Stopp: 1 bis 3 % unter −1 V, PC-Abgang bis 7,7 ms stromlos; eFuse-Eingang 60,9 V'),
('K3 100 Ω','SRC −61 V und VDS von Q7/Q8 110 V beim Klemmenkurzschluss'),
('K4 Klemmdioden','eFuse-Eingang 74 V beim Klemmenkurzschluss, 67,6 V bei Freigabe auf Kurzschluss'),
('K5 C21/C26','eFuse-Eingang 60,6 V bei J9 (weniger als 10 % Reserve)'),
('K6 C1','Akkueingang −26 V bei 15 A Rückspeisung'),
('K7 Filter','Flanke an CS− 238 V/µs'),
('K8 R400, C4, C11','PD gegen SRC 14,8 V (weniger als 10 % Reserve); CS+ gegen CS− von U1 0,8 V'),
('K11 Firmware','Q7/Q8 295 °C bei Freigabe auf Kurzschluss'),
('Z1 VS-Filter','VS −14 V und bis 2,5 µs unter der Rücksetzschwelle bei Kurzschluss auf der Platine'),
('D2 breit','keine Überschreitung; Systembus 63 statt 60 V'),
])}

## 7 Satz O: ohne Kupferänderung

Nur Bestückung, Firmware, Kabelbaum und ein von Hand verdrahteter Elko.

{kopf('Nr.','Änderung','Wert','Bauform; Beispiel','Ort','Art','erledigt (ganz oder zum Teil)')}{satz(SATZ_O)}

{kopf('Nr.','Ergebnis')}{nachweis(SATZ_O)}

Was Satz O nicht beherrscht:

- **Kurzschluss direkt an J3 bis J6 oder J8:** An J3 bis J6 steigt der eFuse-Eingang auf 64 V typisch (unter 10 % Reserve) und 81 bis 85 V in der ungünstigen Ecke; in 40 Ziehungen waren es höchstens 66 V. Die Flanke an CS− von U2 liegt dort in 85 % der Fälle über 60 V/µs, an J8 bei 83 V/µs typisch. Ab 0,3 m Kabel sind beide Werte eingehalten. Isolierkappen auf J3 bis J6 vor jedem Einschalten sind deshalb nötig.
- **Kurzschluss auf der Platine am Systembus:** VS von U1 −8 bis −13 V und 0,5 bis 1,4 µs unter der Rücksetzschwelle; ob U1 dann verriegelt abschaltet, ist nicht gesichert. VS steigt danach auf bis zu 74 V.
- **Kurzschluss der Akkuzuleitung:** CS− −60 bis −82 V.
- Alternative gegen den ersten Punkt: Mit Schottkydioden in den Kabeln J9 und J10 sinkt der eFuse-Eingang auf 55 V, dafür löst auch U1 aus und schaltet den ganzen Roboter ab.

## 8 Nebenwirkungen

- **Einschaltstrom und SOA von Q1 bis Q3:** 8 A typisch, 18 A mit schnellem Gate (ngspice); vorsichtige Gegenrechnung bis 42 A. Energie 0,17 bis 0,22 J zusammen. Trägt ein Transistor alles, ist die SOA zu höchstens 0,23 ausgenutzt, die Sperrschicht erwärmt sich um 12 K. Der Akkueingang bleibt über 40 V, U1 (80 A) spricht nicht an.
- **A01:** Die 100 µF stammen aus dem Nachweis für den ersten Versuch (0,0882 J, ein Transistor bei 42 V, 1 A, 100 ms). Mit der dort vorgesehenen 1-A-Quelle lädt Satz K in 10 ms; derselbe SOA-Punkt deckt bis 2,4 mF. Die Annahme darf auf 300 µF steigen. Wer sie nicht ändern will, bestückt K2 erst nach dem ersten Einschaltversuch.
- **Verlustwärme:** K2 führt im Betrieb weniger als 0,1 W. Alle Filterwiderstände zusammen bleiben unter 10 mW. Die Diode im Kabel J9 kostet 1,2 W bei 65 W Last.
- **Q7 bis Q10:** 100 Ω verlängern das Abschalten um rund 1,3 µs. Die Abschaltenergie je Transistor steigt auf 2,6 mJ typisch und 5,6 mJ ungünstig (0,5 bis 0,9 µs bei 19 bis 30 V, 150 bis 320 A); die SOA für 10 µs bei 125 °C liegt bei 430 bis 680 A.
- **Schwellen:** Das Filter an U2 hebt die Überstromschwelle von 59,9 auf 61,0 A und senkt die Kurzschlussschwelle von 100 auf 98,4 A. Die Strommessung zeigt 4,5 % weniger und einen festen Zuschlag von 1,7 A, den der Nullabgleich entfernt; in der Firmware ist der Faktor anzupassen. An U1 hält R21 = 45,3 Ω die Schwelle bei 80 A; der Strom in CS− von U1 ist im Datenblatt nicht genannt (bei 183 µA wie an U2 wären es 78,3 A).
- **Verriegelung und Selektivität:** An der Verriegelung ändert sich nichts. In der ungünstigen Ecke löst U1 beim Klemmenkurzschluss 0,9 µs nach U2 mit aus, der Roboter geht dann ganz aus. In 40 Ziehungen kam das mit Satz K nicht vor, heute in 2 %.
- **PC-Versorgung (E4c):** Die eFuses trennen bei Stopps ab rund 25 A weiter durch ihre Schnellabschaltung und pausieren 0,65 bis 0,87 ms. Der PC-Wandler braucht dafür mindestens 165 µF am Eingang; 220 bis 470 µF vorsehen (X1).
- **Nachlauf:** Ohne angeschlossene Wandler hält der Systembus nach dem Ausschalten einige Sekunden Spannung (0,9 s bis 22 V, danach Zeitkonstante 6 s; heute rund 0,05 s bis 22 V). Mit laufendem PC-Wandler sind es 7 ms.
- **Ausfall des Elkos:** Durchlegiert er, fließen über K2 rund 220 A, U1 trennt. Bricht er, gilt der heutige Stand mit größerem C1: 1 bis 3 % der harten Stopps unter −1 V.
- **Durchlegierte Filterkondensatoren:** Die Widerstände (4,7 Ω, 100 Ω) begrenzen den Strom und brennen auf. Sie müssen deshalb auf der Seite des Messwiderstands beziehungsweise des Akkus sitzen.
- **Prüfanweisungen:** T0 misst R7 bis R10 (100 Ω), K2 (0,15 Ω), den Anschluss von D2 und zeigt am Systembus das Aufladen eines Kondensators statt „offen“. T2 nennt 234 µF. T3 prüft die geänderten Schwellen. T4 misst an IN der eFuses direkt am Baustein. Vor Arbeiten an der Platine den Systembus entladen und messen.
- **Platz:** Der Elko passt mit Ø 12,5 mm in das freie Feld x 92 bis 105,5, y 97 bis 110,4 mm; TP6 bleibt frei. Seine Pins liegen auf y = 104,0 mm, damit die Bahnen MAIN_FAULT_N (In2, y = 105,49) und TEMP_MAIN_ADC (In1, y = 108,59) nicht verlegt werden müssen. Der Widerstand 2512 passt senkrecht in die 4,7 mm breite Lücke zwischen C410 und C409. Höhe 21,5 mm; C312 und C313 sind 35 mm hoch. Den Elko wie C312 und C313 festkleben.

## 9 Ereignisse, die auch Satz K nicht vollständig beherrscht

{kopf('Ereignis','bleibt','Einordnung')}{rows([
('Kurzschluss unmittelbar am Systembus auf der Platine (1 bis 30 nH)','IN von U3/U4 0 bis −7,6 V, OUT bis −6 V für weniger als 1,5 µs; CS− von U2 bis −2,3 V; CS+ gegen CS− von U1 bis 0,9 V über 50 Ω','U1 schaltet sicher ab. Platine danach nicht weiterverwenden.'),
('Kurzschluss an J9 oder J10','OUT der eFuse −12 bis −16 V (D405/D406 zu weich)','bekannt als B09X-02; TI verlangt nur die Schottkydiode'),
('Kurzschluss direkt an J3 bis J6','CS+ gegen CS− von U2 0,6 bis 0,9 V, von U1 bis 0,8 V, wenn U1 mit auslöst; Rückstrom durch U3 136 bis 235 A ohne Diode im Kabel','an U2 höchstens 9 mA über R30, erlaubt sind 100 mA für 1 ms; für U1 nennt TI keinen Strom (höchstens 16 mA über R21), ebenso für den Rückstrom (X1)'),
('Freigabe auf Kurzschluss','OUT von U30 0,4 bis 0,5 V über IN','D64 mit kleinerer Flussspannung (N21-01)'),
('Kurzschluss der Akkuzuleitung (zusätzlich gerechnet)','CS− −1,3 bis −2,2 V; OUT gegen VS bis −116 V','offen, siehe Abschnitt 14'),
])}

## 10 Zurückgezogene oder eingeschränkte Empfehlungen

{kopf('Eintrag','Warum')}{rows(ZURUECK)}

## 11 Stand der Einträge mit beiden Sätzen

{kopf('Eintrag','mit Satz K','mit Satz O','Begründung')}{rows([(k,v[0],v[1],v[2] or '–') for k,v in STATUS.items()])}

## 12 Einwände

{kopf('Einwand','Entscheidung','Grund')}{rows(EINWAENDE)}

## 13 Messungen am Prototyp, in gefahrloser Reihenfolge

Aktoren bleiben abgeklemmt. Jeder Schritt mit Akku oder Kurzschluss braucht die ausdrückliche Freigabe einer anwesenden Person. Alle Spannungen direkt am Baustein mit Differenztastkopf messen.

{kopf('Nr.','Aufbau','Messen','Erwartung mit Satz K','Abbruch')}{rows([
('1','vor der Bestellung, lose Teile: PTVS1-043C-H mit begrenzter Energie zünden','Haltespannung','mindestens 44 V','unter 43 V: Typ 5.0SMDJ43A einplanen'),
('2','vor der Bestellung, Evaluationsplatine LM74930 mit 100 Ω, 1 µF und Diode an VS','Anlauf bei 28, 33 und 42 V; Spannung an 4,7 Ω in CS− (Strom des Pins)','startet sicher; CAP gegen VS über 10 V','kein sicherer Anlauf: Z1 ändern'),
('3','stromlos: Widerstände, Polung des Elkos und der Dioden, D2 gegen BATT_N','R7 bis R10 100 Ω, K2 0,15 Ω, D2.2 unter 2 mΩ','wie genannt','jede Abweichung'),
('4','Netzteil 1 A, Motion aus, K2 zuerst unbestückt, dann bestückt','VS, HGATE, VDS von Q1 bis Q3, Systembus','Anlauf in rund 10 ms, keine Spitze über 45 V','Strom länger als 100 ms'),
('5','Niederspannungsquelle bis 20 A über RSH1 und RSH2','IMON, Nullfehler, Schwellen','Nullfehler von IMON rund +1,7 A, nach Abgleich höchstens ±0,5 A','Abweichung über 5 %'),
('6','Motion-Rampe auf 0,5/0,3/0,1 Ω mit auf 20 A begrenzter Quelle','Strom, Zeit bis zum Sperren','Sperren höchstens 0,5 ms nach 15 A','länger als 1 ms'),
('7','Stopp mit ohmscher Last am Motion-Bus, Quelle 33 V mit gemessener Induktivität, 5, 10, 20, 40, 60 A','RSH1 gegen Masse, Systembus, IN von U3, J9','RSH1 über 25 V, IN unter 50 V, J9 unter 0,9 ms ohne Strom','RSH1 unter 10 V oder IN über 60 V'),
('8','Rückspeisung aus einer Quelle am Motion-Bus 2, 5, 8,6 A in eine Senke','RSH1 beim Trennen von U1','über 17 V','unter 10 V'),
('9','Unterbrechung der Zuleitung mit Schalter, Bus 5, 10, 20 V abgesunken','RSH1, Systembus','kein Sperren von U1','RSH1 unter 5 V'),
('10','Kurzschluss an J9 und J10 aus Kondensatorbank (1 mF) bei 20, 30, 42 V, Akku getrennt','IN und OUT von U3/U4','IN unter 52 V','IN über 60 V'),
('11','Kurzschluss am Motion-Bus aus Kondensatorbank: 1 m Kabel, 0,3 m, dann Klemme; 20, 30, 42 V','SRC gegen Pin 6 von U2, CS− (Flanke), IN von U3, Strom von U1','SRC über −10 V, Flanke unter 50 V/µs, IN unter 59 V','SRC unter −20 V, Flanke über 54 V/µs oder IN über 62 V'),
('12','nur auf einer Opferplatine: Kurzschluss am Systembus aus Kondensatorbank','VS, FLT, Verriegelung von U1','VS über 35 V, U1 verriegelt, kein selbsttätiger Neustart','–'),
])}

Nach den Schritten 10 bis 12 Durchlass und Sperrverhalten von U3 und U4 sowie C312 und C313 prüfen.

## 14 Offen

{chr(10).join('- '+x for x in OFFEN)}

## 15 Quellen und Dateien

- Datenblätter: TI SNOSDF6 (LM74930-Q1), SLUSEE5E (TPS4811-Q1), SLVSE94G (TPS2663), SLYS021A (INA228), SBVS162B (TPS7A4001); Nexperia PSMN1R0-100ASF, PSMN1R0-100ASE, PSMN1R4-100ASE (20.10.2025); Bourns PTVS1-xxxC-H; Chemi-Con KYC, CAT. No. E1001A Ver. 2.
- Neu geladen: [Vishay WSL](https://www.vishay.com/docs/30100/wsl.pdf), [Vishay WSL…E, Pulsenergie](https://www.vishay.com/docs/20033/wsle.pdf), [Vishay WFM](https://www.vishay.com/docs/30387/wfm.pdf), [ST STPS8H100](https://www.st.com/resource/en/datasheet/stps8h100.pdf).
- Händlereinträge nur zur Verfügbarkeit: [WSL2512R1500FEA](https://www.datasheets.com/vishay/wsl2512r1500fea), [GRM21BR72A474KA73L](https://www.datasheets.com/murata/grm21br72a474ka73l), [EKY-101ELL221MK25S](https://www.digikey.it/en/products/detail/chemi-con/EKY-101ELL221MK25S/4001303).
- Projektunterlagen: requirements.yaml (MAIN-001, MOT-001, BAT-003, PC-001), REV_A_ASSUMPTIONS.md (A01), rev-a/design/POWER_STAGE.md Z. 110, DESIGN_REVIEW_AND_BRINGUP.md (T0 bis T4), ENTSCHEIDUNGEN.md (E4c, E6).
- Rechnungen: LA1_netz.py (Gesamtmodell), LA1_kenn.py (Grenzwerte), LA1_klein.py und LA1_mc_*.py (Streuung), LA1_tab*.py mit LA1_tab.jsonl (alle Läufe), LA1_soa*.py, LA1_einschalten.py, LA1_akku.py, LA1_energie.py, LA1_schwellen.py, LA1_platz*.py; Notizen in notizen/LA1.md.
'''
open(B+'LA1.md','w').write(MD)
J=dict(kennung='LA1',satz_empfohlen=[{k:x[k] for k in('teil','aenderung','wert','bauform','bestellnummer','ort','art','erledigt','nachweis')}|{'nr':x['nr']} for x in SATZ_K],satz_ohne_kupfer=[{k:x[k] for k in('teil','aenderung','wert','bauform','bestellnummer','ort','art','erledigt','nachweis')}|{'nr':x['nr']} for x in SATZ_O],
 ereignistabelle=T,zurueckgezogene_empfehlungen=[dict(eintrag=a,warum=b) for a,b in ZURUECK],eintraege_stand=[dict(eintrag=k,mit_satz_k=v[0],mit_satz_o=v[1],grund=v[2]) for k,v in STATUS.items()],einwaende=[dict(einwand=a,entscheidung=b,grund=c) for a,b,c in EINWAENDE],offen=OFFEN)
json.dump(J,open(B+'LA1_daten.json','w'),ensure_ascii=False,indent=1)
print(len(MD),'Zeichen;',len(T),'Ereigniszeilen'); 
from collections import Counter
for k in('urteil_heute','urteil_mit_satz','urteil_ohne_kupfer'): print(k,Counter(t[k] for t in T))
for t in T:
    if t['urteil_mit_satz'] in('überschritten','hält knapp'): print('K',t['urteil_mit_satz'],t['ereignis'],'|',t['groesse'],t['mit_satz_unguenstig'])
for t in T:
    if t['urteil_ohne_kupfer'] in('überschritten','hält knapp'): print('O',t['urteil_ohne_kupfer'],t['ereignis'],'|',t['groesse'],t['ohne_kupfer_unguenstig'])
