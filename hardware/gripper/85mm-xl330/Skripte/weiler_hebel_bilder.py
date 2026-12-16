from PIL import Image, ImageDraw, ImageFont
import textwrap
import os
HERE = os.path.dirname(os.path.abspath(__file__))
# Originalfotos (1.jpg = Schlossplatte, 2.jpg = Spindelstock) sind nicht im Projekt enthalten;
# zum Neuerzeugen hier ablegen. Die beschrifteten Ergebnisse liegen in Bilder/.
IMG = os.path.join(HERE, "..", "Bilder", "fotos_original") + os.sep
OUT = os.path.join(HERE, "..", "Bilder") + os.sep
FR = "/System/Library/Fonts/Supplemental/Arial.ttf"
FB = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
RED = (200, 30, 30)

def make(src, dst, title, marks, legend, note):
    im = Image.open(IMG + src).convert("RGB")
    W, H = im.size
    PW = 980
    can = Image.new("RGB", (W + PW, H), "white")
    can.paste(im, (0, 0))
    d = ImageDraw.Draw(can)
    fnum = ImageFont.truetype(FB, 44)
    for n, (bx, by), targets in marks:
        for tx, ty in targets:
            d.line([(bx, by), (tx, ty)], fill=(255, 255, 255), width=11)
            d.line([(bx, by), (tx, ty)], fill=RED, width=6)
            d.ellipse([tx - 13, ty - 13, tx + 13, ty + 13], fill=RED, outline="white", width=4)
        r = 40
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=RED, outline="white", width=6)
        d.text((bx, by), str(n), font=fnum if len(str(n)) < 2 or str(n).isdigit() else ImageFont.truetype(FB, 36), fill="white", anchor="mm")
    x0, y = W + 45, 45
    d.text((x0, y), title, font=ImageFont.truetype(FB, 44), fill=(31, 78, 121)); y += 80
    fb, fr = ImageFont.truetype(FB, 33), ImageFont.truetype(FR, 31)
    for n, head, body in legend:
        r = 27
        d.ellipse([x0, y, x0 + 2 * r, y + 2 * r], fill=RED)
        d.text((x0 + r, y + r), str(n), font=ImageFont.truetype(FB, 32), fill="white", anchor="mm")
        d.text((x0 + 75, y + 6), head, font=fb, fill="black"); y += 48
        for line in textwrap.wrap(body, 50):
            d.text((x0 + 75, y), line, font=fr, fill=(40, 40, 40)); y += 38
        y += 26
    y += 10
    d.rectangle([x0 - 15, y - 10, W + PW - 30, y + 40 * (len(textwrap.wrap(note, 54))) + 20], fill=(255, 244, 224),
                outline=(217, 164, 65), width=3)
    for line in textwrap.wrap(note, 54):
        d.text((x0, y + 4), line, font=fr, fill="black"); y += 40
    can.save(OUT + dst, quality=88)
    print(OUT + dst, y)

make("2.jpg", "weiler_hebel_spindelstock.jpg", "Spindelstock + Nortonkasten",
     [(1, (250, 540), [(430, 650)]),
      (2, (640, 1000), [(820, 870)]),
      (3, (330, 1120), [(100, 1050)]),
      ("3b", (260, 1720), [(85, 1590)]),
      (4, (480, 1720), [(650, 1530), (850, 1360)]),
      (5, (760, 1880), [(1000, 1960)]),
      (6, (1230, 470), [(1040, 690)])],
     [(1, "Vorschubantrieb 0 / I  →  auf I",
       "Steht jetzt auf 0. Nach rechts auf I umlegen, sonst dreht sich die Leitspindel nicht."),
      (2, "Vorgelege  →  waagerecht lassen",
       "So wie jetzt: waagerecht = langsamer Bereich (Stufe I: 48–140 U/min)."),
      (3, "Wahlhebel A / B / C (oben, schwarzer Knopf)  →  A",
       "Zeigt auf den Buchstaben am Ring dahinter und muss spürbar einrasten."),
      ("3b", "Wendehebel (unten, gelbe Spitze)  →  Richtung",
       "Kehrt die Vorschubrichtung um (Schild: zwei Stellungen, Doppelpfeil). Erst so lassen; läuft der Schlitten im Probelauf zum Reitstock, im Stillstand umlegen."),
      (4, "Stufenhebel 1–6  →  von 1 auf 3",
       "Knopf herausziehen, zum Loch unter der 3 schieben, einrasten lassen. Rastet er nicht: Futter von Hand etwas drehen."),
      (5, "Variator  →  ganz langsam (48 U/min)",
       "Nur bei laufender Maschine verstellen (steht auf dem Schild). 48 U/min = 12 Futterumdrehungen in 15 s; der Schlitten fährt dann 1,6 mm/s."),
      (6, "Drehzahlschild  →  Motorstufe I",
       "Motorschalter auf I. Zusammen mit Hebel 2 waagerecht ergibt das 48–140 U/min.")],
     "Hebel 1–4 nur im Stillstand schalten. Kontrolle von Hebel 3: Ankratzschnitt messen, 5 Gänge = 10 mm. 20 mm → C, 5 mm → B. "
     "Die Wechselräder 25 / 95 / 60 und 48 / 24 bleiben bis zum fertigen Gewinde unverändert.")

make("1.jpg", "weiler_hebel_schlossplatte.jpg", "Schlossplatte + Schlitten",
     [(7, (410, 1240), [(565, 1135)]),
      (8, (1000, 650), [(825, 760)]),
      (9, (1000, 1180), [(912, 1050)]),
      (10, (1300, 250), [(1400, 455), (640, 528)]),
      (11, (330, 560), [(560, 690)]),
      (12, (110, 860), [(190, 1060)]),
      (13, (1350, 1230), [(1190, 1335)])],
     [(7, "Einhebel PLAN / LANG  →  senkrecht",
       "Beim Gewindeschneiden nicht benutzt: senkrecht lassen. In PLAN oder LANG sperrt die Verriegelung die Schlossmutter."),
      (8, "Schlossmutterhebel  →  zu dir ziehen",
       "Schlossmutter zu: Schlitten läuft mit der Leitspindel (Gewinde schneiden)."),
      (9, "Auslösehebel  →  kurz nach oben tippen",
       "Schlossmutter auf, Schlitten steht sofort. Vermutlich dieser kleine Hebel – erst im Stillstand testen."),
      (10, "Oberschlitten  →  75° drehen",
       "Kurbel zeigt dann zu dir, 15° Richtung Reitstock geneigt. Skala von 0 auf 75. Damit wird zugestellt."),
      (11, "Querschlitten  →  Null-Stellung",
       "Ankratzen, Skala auf 0. Nach jedem Durchgang heraus, vor dem nächsten wieder auf 0."),
      (12, "Handrad  →  Schlitten zurück",
       "Nur bei offener Schlossmutter, etwas über den Gewindeanfang hinaus."),
      (13, "Motorhebel (Schaltstange)  →  Ein / Aus",
       "Vermutlich Start, Stopp und Rücklauf. Funktion vor dem ersten Schnitt prüfen.")],
     "Test im Stillstand: Hebel 8 ziehen → Handrad 12 blockiert. Hebel 9 tippen → Handrad wieder frei. "
     "Probelauf ohne Span: Schlitten muss zum Futter laufen, sonst Wendehebel 3b (unten am A/B/C-Knopf) umlegen.")
