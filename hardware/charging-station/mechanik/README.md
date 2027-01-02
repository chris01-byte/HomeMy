# Mechanik der Ladestation

**Stand 2027-01-01: gezeichnet und rechnerisch auf Zusammenstöße geprüft, nichts gedruckt.** Alles entsteht aus [`teile.py`](teile.py). Die Lage der Kontakte und die Form stehen im [Vertrag](../../../contracts/hardware/charging-station.md).

![Die Station von vorn](station.png)

400 mm breit, 102 mm tief, 220 mm hoch. Die Kerbe oben sieht der kleine LiDAR von HomeMY, daran richtet er sich aus. Ohne HomeMY liegt an den Stiften keine Spannung.

## Station

![Von hinten, ohne Rückwand](innen.png)

| Druckteil | Stück | Größe | Hinweis |
| --- | --- | --- | --- |
| [`gehaeuse_links`](druck/gehaeuse_links.stl), [`gehaeuse_rechts`](druck/gehaeuse_rechts.stl) | je 1 | 220 × 200 × 85 mm | liegt auf der Vorderseite. Matt und hell drucken, nicht schwarz, nicht glänzend: der LiDAR muss die Kerbe sehen |
| [`schlitten_b_m`](druck/schlitten_b_m.stl), [`schlitten_r_s`](druck/schlitten_r_s.stl) | je 1 | 57 × 64 × 35 mm | tragen je vier Federkontakte. Beim zweiten sitzen die oberen 2 mm tiefer, das ist die Erkennung |
| [`fuehrung`](druck/fuehrung.stl) | 2 | 78 × 71 × 44 mm | gleich für beide Seiten |

Die Rückwand ist eine Platte 400 × 220 × 5 mm aus Sperrholz oder Kunststoff. Ihre Bohrungen stehen in `teile.py`. Innen haben das Netzteil (195 × 68 × 40 mm) und ein Ladegerät bis 190 × 74 × 75 mm Platz, beide mit Kabelbindern gehalten.

**Federweg:** Jeder Schlitten weicht bis zu 23 mm nach hinten aus, die Kontakte selbst noch einmal 5,5 mm. So passt es auch, wenn HomeMY schief oder ein Stück zu weit steht. Hinter jedem Schlitten sitzen zwei Druckfedern auf den Zapfen der Führung: innen mindestens 5,5 mm, außen höchstens 11 mm, 75 bis 80 mm lang, 0,10 bis 0,13 N/mm, auf 26 mm zusammendrückbar. Zusammen drücken alle Kontakte mit rund 18 N, am Anschlag mit 25 N (gerechnet).

## Kontaktfeld am Roboter

![Auseinandergezogen: Streifen, Feld, Schale, Haube](kontaktfeld.png)

Es sitzt **hinten** an der Wanne, denn HomeMY dockt rückwärts an. Zwei gleiche Felder links und rechts der Mitte, [`feld`](druck/feld.stl) und [`haube`](druck/haube.stl) je zweimal. Von hinten gesehen rechts oben Akku +, darunter Minus, links oben die Erkennung, darunter Netz +. Die Schale bekommt je Feld einen Ausschnitt von 121 × 58 mm: Mitte 75 mm neben der Fahrzeugmitte und 87,5 mm über dem Boden. Die Naht der beiden Schalenhälften in der Mitte bleibt ganz. Das Feld steckt von außen darin und deckt den Rand 3,5 mm breit ab, die Haube klemmt es von innen mit zwei Schrauben M3 × 20. Es steht 1 mm vor.

Jeder Streifen ist aus vernickeltem Messing, 116 × 18 × 2 mm, mit zwei Senkschrauben M3 × 16 befestigt. An ihren Muttern innen sitzen die Kabelschuhe. Im CAD ist die Rückseite dort so eben wie die Front, und hinter der Schale ist bis 90 mm tief nichts im Weg. Die Lenkrollen sitzen tiefer.

![Angedockt, von der Seite aufgeschnitten](angedockt.png)

Links der Roboter (Schale blau), rechts die Station.

## Geprüft

`python3 teile.py` prüft: Kein Teil steckt in einem anderen, auch nicht mit ganz eingedrücktem Schlitten. Fährt HomeMY bis an den Anschlag, sind alle acht Kontakte gedrückt, auch 40 mm neben der Mitte und 5° schräg (dort noch 3 mm).

Nicht geprüft sind Passungen nach dem Druck, die Reibung der Schlitten, die Haltbarkeit und wie gut der echte LiDAR die Flächen sieht. Deshalb zuerst einen Schlitten mit Führung drucken und ausprobieren.

**Die Stationsplatine** sitzt um 180° gedreht an der Rückwand, die Kante mit der Aufschrift „diese Kante unten“ nach unten. Andersherum stieße der Stecker des 24-V-Netzteils an die Führung eines Schlittens. Die Kabel zuerst anschließen, dann einsetzen.

## Kleinteile

8 Federkontakte PTR 1060/G mit runder Spitze (DX, 3,0 mm, 3,0 N, vergoldet) und 8 Hülsen H1060/G-L ([Datenblatt](https://media.distrelec.com/Web/Downloads/_t/ds/PTR_Series_1060_1060G_eng_tds.pdf): 24 A, 5,5 mm Federweg, 3,0 N bei 4,4 mm), 4 Druckfedern, 20 Einpressmuttern M3 × 5, Schrauben M3 × 8 (8 Führung), M3 × 10 (8 Rückwand), M3 × 16 Senkkopf (8), M3 × 20 (4), 2 Schrauben M3 × 16 mit Mutter für die Mittelnaht, 4 Schrauben und Dübel für die Wand.

**Zwei Thermoschalter** KSD9700 (70 °C, Öffner, isoliert) kommen mit Kabelbindern direkt auf die Hülsen der Kontakte S+ und Minus, hinten am Schlitten. Beide liegen in Reihe in der Leitung R: Wird ein Kontakt heiß, erkennt die Station HomeMY nicht mehr und schaltet ab. Ob sie dort genug Platz haben, zeigt der erste gedruckte Schlitten.

**Material:** PETG oder besser ein schwer entflammbarer Kunststoff (V0), weil die Netzteile darin warm werden. Nicht PLA.
