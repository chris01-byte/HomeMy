# Prüfung der zwei Ersatzkondensatoren gegen das Datenblatt (2026-12-11)

Anlass: In der Stücklistenprüfung (ST-02 bis ST-05) habe ich zwei Bestellnummern eingesetzt, ohne sie gegen ein Datenblatt zu prüfen. Das ist hier nachgeholt. Datenblätter liegen nicht im Repository.

## Ergebnis

| Bauteil | Typ | Ergebnis |
|---|---|---|
| C202 (und C244, nicht bestückt) | KEMET C0805C103K5RACTU | **passt**, gegen eine Kopie des KEMET-Katalogs geprüft |
| C301 | TDK C3225X7R1E106K250AC | **passt**; die Restkapazität bei 10 V ist seit dem 2026-12-16 belegt (Nachtrag unten) |

## C0805C103K5RACTU

Quelle: KEMET-Katalog „Ceramic Chip Capacitors", Katalogseiten 71–77 (Ausgabe 2005/2006), Kopie auf einem Server des CERN. Der Katalog nennt als Beispiel genau diese Teilenummer: „Part Number Example: C0805C103K5RAC".

| Merkmal | Katalog | Bedarf auf der Platine | passt |
|---|---|---|---|
| Kapazität | „103" = 10 000 pF | 10 nF | ja |
| Toleranz | „K – ±10%" | keine engere Forderung (Entprellung und Störfilter) | ja |
| Spannung | „5 - 50V" | C202 liegt über R204 (10 kΩ) an `AON_3V3`, also höchstens 3,3 V | ja |
| Dielektrikum | „R – X7R (±15%) (-55°C + 125°C)" | – | ja |
| Anschlüsse | „C-Standard (Tin-plated nickel barrier)" | bleifrei lötbar | ja |
| Baugröße 0805 | 2,0 ± 0,2 × 1,25 ± 0,2 mm, Anschlussbreite 0,5 ± 0,25 mm | Footprint `C_0805_2012Metric`: Pads 1,0 × 1,45 mm, Mittenabstand 1,9 mm | ja |
| Bauhöhe | Tabelle X7R, 0805, 10 000 pF: Dickencode „DC" = 0,78 ± 0,10 mm in allen Spannungsspalten | keine Höhengrenze | ja |
| Lieferform im Katalog | 10 000 pF in 0805 mit K, M oder J gelistet | – | ja |

Nicht belegt: Die Endung „TU" (Verpackung) steht in dieser alten Ausgabe nicht. Der heutige Produktstatus beim Hersteller war nicht lesbar (die Produktseite lieferte keinen Inhalt). Lieferbarkeit ist nicht geprüft.

## C3225X7R1E106K250AC

Ein Herstellerdokument war nicht zu lesen: Die TDK-Seiten (Produktseite, Kennliniendatenblatt, Katalog) haben den automatischen Abruf abgewiesen. Die Angaben stammen deshalb aus zweiter Hand und stimmen untereinander überein:

| Merkmal | Angabe | Quelle | Bedarf | passt |
|---|---|---|---|---|
| Kapazität, Toleranz | 10 µF ±10 % | TDK-Produktseite laut Suchmaschine; element14; LCSC | 10 µF | ja |
| Spannung | 25 V | wie vor | `CHOP_10V`, nominal 9,97 V | ja |
| Dielektrikum | X7R (±15 %), −55 bis 125 °C | wie vor | X7R oder X5R (TI) | ja |
| Baugröße | 3,2 × 2,5 mm (1210), Höhe 2,5 mm ± 0,3 | element14; Arrow; Mouser | Footprint `C_1210_3225Metric`: Pads 1,15 × 2,7 mm, Mittenabstand 2,95 mm | ja |
| Status | „Active" | Arrow | – | – |

Offen ist die Kapazität unter Gleichspannung. C301 ist der Ausgangskondensator des Reglers U30 (TPS7A4001). TI verlangt mindestens 4,7 µF „over temperature and tolerance" und empfiehlt 10 µF; `rev-a/design/CHOPPER_MECHANICS.md` fordert, dass bei Arbeitsspannung mindestens 4,7 µF bleiben.

Rechnung: 10 µF × 0,90 (Toleranz) × 0,85 (Temperatur) = 7,65 µF. Für 4,7 µF darf die Kapazität bei 10 V Gleichspannung um höchstens 38 % fallen. C309 (1 µF) und drei 100-nF-Kondensatoren am selben Netz sind dabei nicht mitgezählt.

Erwartung aus Erfahrung, **nicht aus dem Datenblatt**: Diese Baugröße verliert bei 40 % ihrer Nennspannung meist 10 bis 25 %. Das läge innerhalb der Grenze.

So wird der Punkt geschlossen (eines von beiden genügt):

1. Auf der TDK-Produktseite die Kennlinie „DC Bias" bei 10 V ablesen. Kriterium: höchstens −38 %.
2. Am Prototyp messen: Lastsprung an `CHOP_10V`, kein Schwingen und kein Überschwingen über die Grenzen der angeschlossenen Bauteile.

Rückfallweg: Auf denselben Pads passt der 50-V-Schwestertyp C3225X7R1H106K250AC, der bei 10 V weniger verliert; er wäre vor dem Einsatz genauso zu prüfen.

Stand 2026-12-16: Ein zweiter Versuch, das Kennlinienblatt abzurufen, ist gescheitert. Der TDK-Server weist automatische Abrufe ab (HTTP 403, auch für das Blatt des baugleichen Automotive-Typs CGA6P1X7R1E106K250AC); bei Händlern liegt keine Kopie. Die Adresse des Blatts lautet `https://product.tdk.com/system/files/dam/doc/product/capacitor/ceramic/mlcc/charasheet/c3225x7r1e106k250ac.pdf`. Der Punkt bleibt offen, bis die Kurve von Hand abgelesen oder am Prototyp gemessen ist.

## Nachtrag 2026-12-16: Kennlinie abgelesen

Der Projektinhaber hat die Grafik „DC Bias Characteristic“ von der TDK-Produktseite für genau diese Teilenummer abgelesen und als Bildschirmfoto übermittelt (liegt nicht im Repository). Abgelesen: **8,415 µF bei 10 V**, also −15,9 % gegenüber dem Nennwert. Die Kurve fällt weiter auf rund 6,4 µF bei 16 V und rund 4,1 µF bei 25 V.

Die Achse heißt „Capacitance (Nom.)“; es ist die typische Kurve, kein garantierter Mindestwert. Deshalb mit Toleranz und Temperatur gerechnet: 8,415 µF × 0,90 × 0,85 = 6,44 µF. Gefordert sind 4,7 µF; die Reserve beträgt 37 %. Auch mit 5 % Alterung bleiben 6,1 µF. C309 und die drei 100-nF-Kondensatoren sind weiterhin nicht mitgezählt.

Ergebnis: Das Kriterium (höchstens −38 % bei 10 V) ist mit −15,9 % deutlich eingehalten. C301 passt. Offen bleibt nur die ohnehin geplante Messung am Prototyp.

## Hinweis zum Eingang von U30

TI verlangt am Eingang mehr als 1 µF. C300 (1 µF, 100 V, 7,8 mm von U30) liegt an bis zu 46 V und hat dort weniger als seinen Nennwert. Am selben Netz `MOTION_BUS_P` sitzen aber C312 und C313 (je 470 µF) in rund 40 mm Abstand; die Forderung ist damit erfüllt. Keine Änderung.

## Quellen

- KEMET-Katalog (Kopie): `https://sy-dep-epc-lpc.web.cern.ch/components/datasheets/epc-lpc%20(converters)/_capacitors%20CERAMIC_Kemet.pdf`
- TDK-Produktseite (nur über die Suchmaschine gelesen): `https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=C3225X7R1E106K250AC`
- Arrow: `https://www.arrow.com/en/products/c3225x7r1e106k250ac/tdk`
- element14: `https://www.element14.cn/en-CN/tdk/c3225x7r1e106k250ac/cap-10-f-25v-10-x7r-1210/dp/1907366`
- LCSC: `https://www.lcsc.com/product-detail/Multilayer-Ceramic-Capacitors-MLCC-SMD-SMT_TDK_C2168246.html`
- TI TPS7A4001, Datenblatt SBVS162B, Abschnitte 3 und 8.2.2: `https://www.ti.com/product/TPS7A4001`
