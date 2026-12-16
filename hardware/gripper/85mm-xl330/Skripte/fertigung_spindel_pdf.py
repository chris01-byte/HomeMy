"""Erzeugt das Einstell- und Bedienblatt fuer die Spindel Tr8x2 auf der Weiler LZ 280 S.

Aufruf: python3 fertigung_spindel_pdf.py   (braucht reportlab)
"""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
                                Image, ListFlowable, ListItem)
from reportlab.graphics.shapes import Drawing, Rect, Line, String, Polygon, PolyLine
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "Fertigung_Spindel_Tr8x2_Weiler_LZ280S.pdf")
FOTO1 = os.path.join(ROOT, "Bilder", "weiler_hebel_spindelstock.jpg")
FOTO2 = os.path.join(ROOT, "Bilder", "weiler_hebel_schlossplatte.jpg")

F = "/System/Library/Fonts/Supplemental/"
pdfmetrics.registerFont(TTFont("Ar", F + "Arial.ttf"))
pdfmetrics.registerFont(TTFont("ArB", F + "Arial Bold.ttf"))
pdfmetrics.registerFontFamily("Ar", normal="Ar", bold="ArB")

ACC = colors.HexColor("#1f4e79")
LIGHT = colors.HexColor("#e8eef5")
WARN = colors.HexColor("#fff4e0")

base = ParagraphStyle("b", fontName="Ar", fontSize=8.6, leading=11)
small = ParagraphStyle("s", parent=base, fontSize=7.6, leading=9.5, textColor=colors.HexColor("#444444"))
h1 = ParagraphStyle("h1", parent=base, fontName="ArB", fontSize=15, leading=18, textColor=ACC)
h2 = ParagraphStyle("h2", parent=base, fontName="ArB", fontSize=10.5, leading=13, textColor=ACC,
                    spaceBefore=7, spaceAfter=3)
cell = ParagraphStyle("c", parent=base, fontSize=8.2, leading=10)
cellb = ParagraphStyle("cb", parent=cell, fontName="ArB")


CIRC = {chr(0x2460 + i): i + 1 for i in range(20)}   # ①..⑳ -> rote Nummer (Arial hat keine Kreisziffern)


def P(t, s=base):
    for ch, n in CIRC.items():
        t = t.replace(ch, f'<font name="ArB" color="#c81e1e">({n})</font>')
    t = t.replace("[3b]", '<font name="ArB" color="#c81e1e">(3b)</font>')
    return Paragraph(t, s)


def tbl(rows, widths, head=True):
    data = [[P(c, cellb if (head and i == 0) else cell) if isinstance(c, str) else c for c in r]
            for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b0b8c4")),
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), LIGHT))
    t.setStyle(TableStyle(st))
    return t


def box(text, bg=WARN):
    t = Table([[P(text, cell)]], colWidths=[180 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg),
                           ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#d9a441")),
                           ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 4),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t


def steps(items, start=1):
    return ListFlowable([ListItem(P(i), leftIndent=12, value=start + k) for k, i in enumerate(items)],
                        bulletType="1", bulletFontName="ArB", bulletFontSize=8.6, leftIndent=12)


def bullets(items):
    return ListFlowable([ListItem(P(i), leftIndent=10) for i in items], bulletType="bullet",
                        start="•", bulletFontName="Ar", bulletFontSize=8, leftIndent=10)


def skizze():
    W, H = 180 * mm, 40 * mm
    d = Drawing(W, H)
    s = 2.6 * mm
    cy = 21 * mm
    x = 12 * mm
    gray = colors.HexColor("#c9d1db")

    def seg(x0, length, dia, fill=gray):
        r = dia * s / 2
        d.add(Rect(x0, cy - r, length, 2 * r, fillColor=fill, strokeColor=colors.black, strokeWidth=0.6))
        return x0 + length

    d.add(Rect(2 * mm, cy - 13 * mm, 8 * mm, 26 * mm, fillColor=colors.HexColor("#888888"), strokeColor=None))
    d.add(String(2 * mm, cy + 14 * mm, "Futter", fontName="ArB", fontSize=7.5))
    xs = x
    x = seg(x, 16 * mm, 12, colors.HexColor("#b7c4d4"))
    xf = x
    x = seg(x, 26 * mm, 10)
    xl = x
    x = seg(x, 9 * mm, 5.2, colors.HexColor("#f2c48d"))
    xg0 = x
    r8, r55 = 8 * s / 2, 5.5 * s / 2
    glen = 78 * mm
    x = seg(x, glen, 5.5)
    p = 4.2 * mm
    for sign in (1, -1):
        pts = [xg0, cy + sign * r55]
        for k in range(int(glen // p)):
            a = xg0 + k * p
            pts += [a + 0.18 * p, cy + sign * r8, a + 0.5 * p, cy + sign * r8, a + 0.68 * p, cy + sign * r55,
                    a + p, cy + sign * r55]
        d.add(PolyLine(pts, strokeColor=colors.black, strokeWidth=0.6))
    xe = x
    d.add(Polygon([xe, cy + r8, xe + 3 * mm, cy + r55, xe + 3 * mm, cy - r55, xe, cy - r8],
                  fillColor=gray, strokeColor=colors.black, strokeWidth=0.6))
    d.add(Polygon([xe + 3 * mm, cy, xe + 9 * mm, cy + 4 * mm, xe + 9 * mm, cy - 4 * mm],
                  fillColor=colors.HexColor("#888888"), strokeColor=None))
    d.add(String(xe + 2 * mm, cy + 9 * mm, "Reitstockspitze", fontName="ArB", fontSize=7.5))
    lab = dict(fontName="Ar", fontSize=7.2, textAnchor="middle")
    d.add(String((xs + xf) / 2, 6.5 * mm, "Flansch", **lab))
    d.add(String((xs + xf) / 2, 3.5 * mm, "zum Motor", **lab))
    d.add(String((xf + xl) / 2, 6.5 * mm, "Ø10 Lagersitz", **lab))
    d.add(String((xf + xl) / 2, 3.5 * mm, "j6/k6", **lab))
    d.add(String(xl - 4 * mm, cy + 10 * mm, "Freistich", fontName="ArB", fontSize=7.2))
    d.add(String(xl - 4 * mm, cy + 7 * mm, "Ø5,2 × 4", fontName="Ar", fontSize=7.2))
    d.add(String((xg0 + xe) / 2, 3 * mm, "Tr8x2 (Rohling Ø7,9) – Länge = Mutterweg + Mutterlänge", **lab))
    ya = cy + 12.5 * mm
    red = colors.HexColor("#c0392b")
    d.add(Line(xe - 6 * mm, ya, xg0 + 6 * mm, ya, strokeColor=red, strokeWidth=1.2))
    d.add(Polygon([xg0 + 6 * mm, ya, xg0 + 9 * mm, ya + 1.3 * mm, xg0 + 9 * mm, ya - 1.3 * mm],
                  fillColor=red, strokeColor=None))
    d.add(String((xg0 + xe) / 2, ya + 2 * mm, "Vorschub beim Gewindeschneiden: Richtung Futter, Ende im Freistich",
                 fontName="ArB", fontSize=7.2, textAnchor="middle", fillColor=red))
    return d


def footer(c, doc):
    c.saveState()
    c.setFont("Ar", 7)
    c.setFillColor(colors.HexColor("#777777"))
    c.drawString(15 * mm, 9 * mm, "Robotergreifer 85 mm – Spindel Tr8x2 auf Weiler LZ 280 S")
    c.drawRightString(195 * mm, 9 * mm, f"Seite {doc.page}")
    c.restoreState()


S = []
S += [P("Spindel Tr8x2 drehen – Weiler LZ 280 S", h1),
      P("Einstellungen, Ablauf und Hinweise auf einen Blick. Maschinenwerte aus der Vorschub- und Gewindetabelle "
        "des Weiler-Handbuchs (LZ 280 / LZ 300, Leitspindel h = 6 mm) und den Schildern an der Maschine. "
        "Die Nummern ①–⑬ verweisen auf die Fotos auf Seite 3 und 4.", small), Spacer(1, 4)]

# 1 Gewinde + Werkzeug
S.append(P("1  Gewinde und Werkzeug", h2))
S += [tbl([["Größe", "Wert", "Größe", "Wert"],
           ["Gewinde", "Tr8x2, rechts, eingängig", "Flankenwinkel", "30° (15° je Flanke)"],
           ["Außen-Ø d (Rohling)", "8 mm → auf 7,9 mm drehen", "Flanken-Ø d2", "7,0 mm"],
           ["Kern-Ø d3", "5,5 mm", "Gewindetiefe h3", "1,25 mm (radial)"],
           ["Steigung P", "2,0 mm", "Prüfmaß", "5 Gänge = 10,0 mm"]],
          [32 * mm, 58 * mm, 32 * mm, 58 * mm]), Spacer(1, 4)]
S += [tbl([["Teil", "Bezeichnung / Hinweis"],
           ["Wendeplatte", "GARANT Semiprofilplatte 30° außen rechts, HB7010 (Hoffmann 270850-2): <b>16 ER 2.0 TR</b>, "
                           "Plattengröße 16, Dicke 3,6 mm, 3 Schneiden, PVD-beschichtet, DIN 103 7e"],
           ["Halter", "Außengewinde rechts für Plattengröße 16, z. B. SER 1616 H16 (16×16) oder SER 2020 K16 (20×20) – "
                      "Schaft nach deinem Stahlhalter wählen, Plattenzuordnung im Halter-Datenblatt prüfen"],
           ["Einrichten", "Schneide exakt auf Mitte; mit Gewindeschablone rechtwinklig zur Drehachse ausrichten "
                          "(das gilt unabhängig von der Oberschlitten-Stellung)"]],
          [28 * mm, 152 * mm])]

# 2 Spindel + Freistich
S.append(P("2  Aufbau der Spindel und Freistich", h2))
S.append(skizze())
S.append(bullets([
    "<b>Freistich:</b> Ø5,2 mm (0,3 mm unter Kern-Ø), Breite 4 mm (2 × P); zum Gewinde hin 30–45° anschrägen, "
    "im Grund R0,5. Kein nutzbares Gewinde – die Mutter darf höchstens bis ca. 1 mm davor laufen.",
    "<b>Gewindelänge:</b> Mutterweg + Mutterlänge (im 85-mm-Modell mindestens 29,7 mm → 30 mm), dazu kommen die 4 mm Freistich.",
    "<b>Lager- und Stellringsitze glatt</b>, nie auf Gewindespitzen. Lagersitz Ø10 j6/k6 (10,000–10,008), "
    "zum Aufschieben und Einkleben h6.",
    "<b>Festigkeit:</b> max. ca. 270 N Zug → im Freistich ca. 13 N/mm², unkritisch.",
]))
S.append(P("<b>Reihenfolge in einer Aufspannung</b> (alles läuft rund zueinander):", base))
S.append(steps([
    "Flanschseite ins Futter, plandrehen, zentrieren, mitlaufende Spitze (MK 2) ansetzen.",
    "Flansch, Ø10-Lagersitz und Gewinde-Außen-Ø 7,9 mm drehen.",
    "Freistich mit Einstechmeißel 2–3 mm in zwei Stichen einstechen (nicht mit der Gewindeplatte).",
    "Am freien Ende Fase 45° bis etwa Kern-Ø.",
    "Gewinde schneiden (Abschnitte 3–5).",
]))

# 3 Maschineneinstellung
S.append(P("3  Maschineneinstellung für Steigung 2,0 mm", h2))
S += [tbl([["Einstellung", "Wert", "Hinweis"],
           ["Wechselräder a / c1 / d", "<b>25 / 95 / 60</b>", "Bild Nr. 1 der Tabelle; c2 entfällt"],
           ["Doppelrad e / f", "<b>48 / 24</b>", "normale (grobe) Stellung, nicht vertauschen"],
           ["③ Wahlhebel A/B/C (oberer Hebel, schwarzer Knopf, links am Nortonkasten)", "<b>A</b>", "zeigt auf den Buchstaben am Ring dahinter, muss einrasten; Kontrolle über die Steigung (Abschnitt 5)"],
           ["④ Stufenhebel 1–6 (unten am Nortonkasten)", "<b>3</b>",
            "Knopf ziehen, ins Loch unter der 3 einrasten; Probe: 6 mm × 25/60 × 0,8 = 2,0 mm"],
           ["① Vorschubantrieb 0/I (links am Spindelstock)", "<b>I</b>", "nach rechts umlegen"],
           ["② Vorgelegehebel (rechts am Spindelstock)", "<b>waagerecht</b>", "langsamer Bereich"],
           ["⑥ Motorstufe I / II", "<b>I</b>", "mit Vorgelege waagerecht: 48–140 U/min (Schild am Spindelstock)"],
           ["⑤ Variator (Handrad unten)", "<b>48 U/min</b> (ganz langsam)",
            "nur bei laufender Maschine auf den langsamsten Wert drehen; 48 U/min = 12 Futterumdrehungen in 15 s"],
           ["[3b] Wendehebel (unterer Hebel mit gelber Spitze, gleiche Achse wie ③)", "<b>zum Futter</b>", "zwei Stellungen (Schild: Doppelpfeil); erst so lassen, Probelauf ohne Span; läuft der Schlitten zum Reitstock, im Stillstand umlegen"],
           ["⑦ Einhebel PLAN/LANG (Schlossplatte)", "<b>senkrecht</b>",
            "beim Gewindeschneiden nicht benutzt – Leerlauf; in PLAN oder LANG sperrt die Verriegelung die Schlossmutter"],
           ["⑩ Oberschlitten", "<b>Skala 75°</b>",
            "aus der Längsstellung (Skala 0) um 75° drehen: Kurbel zeigt zu dir, 15° Richtung Reitstock geneigt. "
            "Der Meißel wandert beim Zustellen dann unter 15° zur Querrichtung Richtung Futter."]],
          [58 * mm, 25 * mm, 97 * mm]), Spacer(1, 3)]
S.append(bullets([
    "<b>Vorschub = Steigung:</b> Beim Gewindeschneiden fährt der Schlitten immer 2 mm pro Umdrehung – kleiner geht nicht, "
    "sonst entsteht eine andere Steigung. Mehr Reaktionszeit gibt nur die Drehzahl: 48 U/min → 1,6 mm/s → 2,5 s für den 4-mm-Freistich "
    "(70 U/min → 2,3 mm/s → 1,7 s). Die feinen Vorschübe auf dem Schild gelten nur fürs Längs- und Plandrehen.",
    "Wechselräder mit Papierstreifen zwischen den Zähnen einstellen, Schere festziehen, Papier herausdrehen.",
    "Hebel ①–④ und [3b] nur im Stillstand schalten („Nur im Stillstand schalten“), den Variator ⑤ nur im Lauf.",
    "Vor dem Start: Schlitten-Klemmschraube gelöst, Leitspindel und Führungen geölt, Ölstand Spindelstock Mitte Schauglas.",
    "<b>Reicht die Oberschlitten-Skala nicht bis 75°:</b> Oberschlitten längs lassen (Skala 0), mit dem Querschlitten "
    "radial zustellen und den Oberschlitten bei jedem Schnitt zusätzlich um ca. 0,25 × Zustellung Richtung Futter versetzen.",
]))

# 4 Ablauf
S.append(P("4  Ablauf Gewindeschneiden – Schlossmutter-Methode", h2))
S.append(box("<b>Keine Gewindeuhr nötig:</b> Die Leitspindel (6 mm) ist genau das Dreifache der Steigung (2 mm). "
             "Die Schlossmutter darf deshalb an <b>jeder</b> Stelle wieder eingerückt werden – der Meißel trifft immer "
             "denselben Gang. <b>Bedingung:</b> bis zum fertigen Gewinde nichts am Räderzug ändern (kein Wechselrad, "
             "kein Nortonhebel, kein Vorschubantriebshebel).", LIGHT))
S.append(Spacer(1, 3))
S.append(P("<b>Vorher im Stillstand testen:</b> Schlossmutterhebel ⑧ ziehen → Handrad ⑫ blockiert; "
           "Auslösehebel ⑨ nach oben tippen → Handrad wieder frei.", base))
S.append(steps([
    "Querschlitten ⑪ auf Ankratzen stellen, Skalenring auf Null; Oberschlitten-Skala ⑩ auf Null.",
    "Spindel vorwärts starten (Motorhebel ⑬), Schlossmutter einrücken: Hebel ⑧ zu dir ziehen.",
    "Meißel schneidet Richtung Futter.",
    "Im Freistich <b>Auslösehebel ⑨ kurz nach oben tippen</b> – Schlitten steht sofort, Spindel läuft weiter.",
    "Querschlitten ⑪ in Ruhe herausdrehen.",
    "Schlitten mit dem Handrad ⑫ <b>über den Gewindeanfang hinaus</b> zurückkurbeln (Spiel immer auf derselben Seite).",
    "Querschlitten zurück auf Null, mit dem Oberschlitten ⑩ nach Tabelle zustellen.",
    "Schlossmutter wieder einrücken (beliebige Stelle) – nächster Durchgang.",
]))
S.append(Spacer(1, 2))
S.append(P("<b>Alternative:</b> Schlossmutter bleibt zu; im Freistich Spindel aus (Motorhebel ⑬), "
           "Querschlitten raus, Rücklauf bis vor den Anfang. Abschaltpunkt vorher trocken ermitteln "
           "(Meißel 1 mm über dem Werkstück; Nachlauf ½ Umdrehung = 1 mm Weg).", base))

# 5 Zustellung
S.append(P("5  Zustellung am Oberschlitten (Skala 0,05 mm; 0,025 = halber Strich)", h2))
S += [tbl([["Schnitt"] + [str(i) for i in range(1, 13)] + ["Summe"],
           ["mm", "0,20", "0,20", "0,15", "0,15", "0,15", "0,10", "0,10", "0,10", "0,05", "0,05", "0,025",
            "0,025", "≈ 1,30"]],
          [16 * mm] + [11.5 * mm] * 10 + [12 * mm] * 2 + [17 * mm]), Spacer(1, 3)]
S.append(bullets([
    "1,30 mm am Oberschlitten = 1,25 mm Gewindetiefe / cos 15°. Danach 1–2 Leerschnitte ohne Zustellung.",
    "Nach dem ersten Schnitt nur ankratzen und Steigung prüfen: über 5 Gänge 10,0 mm. Bei 20 mm steht ③ auf C, bei 5 mm auf B.",
    "Gegen Ende mit der Mutter probieren: maßgeblich ist, dass sie leicht und ohne Wackeln läuft.",
    "Mit Schneidöl arbeiten; niedrige Schnittgeschwindigkeit (ca. 1,2 m/min bei 48 U/min und Ø8) ist für das Gewindeschneiden von Hand in Ordnung.",
]))

# 6 Sicherheit
S.append(P("6  Wichtige Warnungen", h2))
S.append(box(
    "• <b>Nie gegen einen Anschlag fahren</b>, solange die Schlossmutter geschlossen ist: der Längsanschlag mit Rutschkupplung "
    "wirkt nur beim Vorschub über die Zugspindel; die Leitspindel ist nur mit einem Scherstift gesichert.<br/>"
    "• Vor dem Rücklauf immer den Querschlitten herausdrehen – sonst schleift die Hartmetallschneide durch das Spiel an der Flanke und bricht aus.<br/>"
    "• Wer die letzten Feinschnitte von Hand am Futter dreht: Hauptschalter aus, Futterschlüssel abziehen.<br/>"
    "• Vorschub-Einhebel und Schlossmutter sind gegeneinander verriegelt – nie mit Gewalt schalten."))

# 7 Fotos
for titel, foto in (("7  Hebel an der Maschine: Spindelstock und Nortonkasten", FOTO1),
                    ("8  Hebel an der Maschine: Schlossplatte und Schlitten", FOTO2)):
    S.append(PageBreak())
    S.append(P(titel, h2))
    S.append(Image(foto, width=180 * mm, height=180 * mm * 2000 / 2480))
    S.append(Spacer(1, 3))
    S.append(P("Mit „vermutlich“ markierte Hebel vor dem ersten Schnitt im Stillstand ausprobieren.", small))

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=13 * mm,
                        bottomMargin=15 * mm, title="Spindel Tr8x2 – Weiler LZ 280 S",
                        author="Robotergreifer-Projekt")
doc.build(S, onFirstPage=footer, onLaterPages=footer)
print(OUT)
