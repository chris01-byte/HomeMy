# Unitree L2 anschließen

Am 22.12.2026 entschieden: Der L2 bekommt den freien Netzwerkanschluss des PCs für sich. Seinen Strom nimmt er seit dem 31.12.2026 vom 12-V-Wandler des PCs, vorher war ein eigener geplant. Am echten Gerät ist noch nichts ausprobiert.

## Netzwerk

| | L2 | PC |
| --- | --- | --- |
| Adresse | 192.168.1.62 | 192.168.1.2, Netzmaske 255.255.255.0 (/24) |
| Anschluss (UDP) | 6101 | 6201 |

Das sind die Werkseinstellungen des L2 (Handbuch v1.1). Ein gewöhnliches Netzwerkkabel genügt, der L2 nutzt nur vier Adern und braucht rund 2,5 Mbit/s.

1. Namen des freien Anschlusses finden. Kabel einstecken, er steht dann auf `verbunden` oder `wird verbunden`:

   ```bash
   nmcli device status
   ```

2. Feste Adresse einrichten. `enp3s0` durch den eigenen Namen ersetzen:

   ```bash
   sudo nmcli connection add type ethernet ifname enp3s0 con-name l2 ipv4.method manual ipv4.addresses 192.168.1.2/24 ipv4.never-default yes ipv6.method disabled connection.autoconnect yes
   ```

   `never-default` sorgt dafür, dass der PC das Internet nie über den L2 sucht. Der Anschluss funktioniert ohne Internet und ohne Router.

3. Prüfen, der Treiber muss dafür aus sein:

   ```bash
   python3 -m homemy_l2 pruefen
   ```

   Das Programm nennt bei jedem Fehler die Abhilfe und ändert nichts.

**Benutzt dein Heimnetz auch 192.168.1.x**, weiß der PC nicht, wohin er senden soll. Das Prüfprogramm meldet das. Dann bekommt der L2 andere Adressen, mit Unitrees Programm Unilidar 2 (Windows) oder dem Beispiel `set_ip_address` aus `unilidar_sdk2`. Danach Schritt 2 mit der neuen Adresse des PCs wiederholen (vorher `sudo nmcli connection delete l2`) und beide Adressen in der örtlichen Datei (`~/.config/homemy/robot_local.yaml`) im Abschnitt `l2_driver` eintragen, zum Beispiel `lidar_ip: 192.168.77.62` und `host_ip: 192.168.77.2`. An `pruefen`, `modus`, `einmessen` und `messen` dann jedes Mal `--lidar 192.168.77.62 --host 192.168.77.2` anhängen.

Ist eine Firewall aktiv: `sudo ufw allow in on enp3s0 from 192.168.1.62 to any port 6201 proto udp`.

Zurück: `sudo nmcli connection delete l2`.

## Strom

| | Wert | Quelle |
| --- | --- | --- |
| Spannung | 12 V Gleichspannung | Handbuch |
| Leistung | 10 W, beim Aufheizen bis 13 W (1,1 A) | Handbuch |
| Stecker | Hohlstecker 3,5 × 1,35 mm; rote Ader plus, schwarze minus | Handbuch |
| Zulässige Abweichung der Spannung | nicht angegeben | – |

**Der L2 hängt am 12-V-Wandler des PCs**, einem galvanisch getrennten Victron Orion-Tr 48/12 mit 110 W (gekauft, Typenschild vom Projektinhaber abgelesen, Mitteilung des Projektinhabers vom 31.12.2026, letzter Nachtrag der [PMU-Entscheidungen](../power-management-unit/reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md)). So geht der L2 mit dem PC an und aus. Einbauen, einstellen und prüfen: [Montage](../power-management-unit/rev-a5-layout-280x260/MONTAGE.md) und [Prüfstand](../power-management-unit/rev-a5-layout-280x260/PRUEFSTAND_ANLEITUNG_TEIL2.md), Schritt 6.4.

- **Warum kein eigener mehr?** Der Grund war das alte Modul ohne Typenschild am PC, bis 36 V verstellbar und ungeprüft. Es kommt nicht in den Roboter.
- **Erst einstellen, dann anstecken.** Der Orion ist von 10 bis 15 V verstellbar und kommt mit 12,2 V. Auf 12,0 V stellen, bevor der L2 daran kommt.
- **Schutz der Leitung:** In die Plusader kommt ein selbstrückstellendes Bauteil, Littelfuse RUEF250, höchstens 5 cm hinter der Ausgangsklemme des Wandlers (Projektinhaber, 31.12.2026). Es wird nie getauscht, anders als eine Schmelzsicherung. Einbauen nach der Montageanleitung, Abschnitt 10. **Den L2 erst an den Wandler anschließen, wenn das fertige Kabel Schritt 6.13 am Prüfstand bestanden hat**, auch im Kurzschluss.
- **Warum direkt am Wandler:** Im Kurzschluss liefert er 27 A, ein größerer 50 bis 60 A (Datenblatt, Angabe der PMU-Sitzung). Eine Leitung mit 0,75 mm² würde schon bei 27 A auf Dauer rund 140 bis 180 °C heiß, übliches PVC darf 70 °C (gerechnet, Annahme: 14 bis 16 A wären dauernd erlaubt). Die elektronische Sicherung der PMU merkt davon nichts, denn am Eingang des Wandlers fließen dabei nur wenige Ampere.
- **Hat es ausgelöst:** Strom aus, den Fehler im Kabel beheben, 5 Minuten abkühlen lassen, Strom wieder an. Bis es sperrt, vergeht rund eine Sekunde. So lange bricht die 12-V-Spannung ein, und der PC kann dabei ausgehen.
- **Leitung:** 0,75 mm² auf ganzer Länge. Beim Aufheizen (1,1 A) fallen auf 1,5 m Leitung und am Schutz zusammen bis zu 0,16 V ab. Von 12,0 V am Wandler bleiben am Stecker also mindestens 11,84 V (gerechnet).
- **Bedarf:** 11,5 bis 15 W auf der Akkuseite. PC und L2 brauchen zusammen gerechnet rund 75 W an 12 V, wenn der Prozessor auf 45 W begrenzt ist. Der jetzige Wandler gibt 110 W ab, bei 40 °C 85 W. Fällt er aus, fehlen beide zugleich.

Zurück: ein eigener fester Wandler nur für den L2, zum Beispiel Mean Well DDR-30L-12 (Eingang 18 bis 75 V, Ausgang fest 12 V bis 2,5 A), hinter der Sicherung des PC-Zweigs (TPS26631), parallel zum Wandler des PCs.

Vor dem ersten Einstecken, ohne L2:

1. **Polung:** Am mitgelieferten Netzteil messen, ob plus innen oder außen liegt. Das Handbuch sagt es nicht. Das eigene Kabel genauso anschließen und nachmessen.
2. **Spannung:** Am Stecker müssen 11,8 bis 12,2 V anliegen (eigene Vorgabe), auch 10 Sekunden nach dem Einschalten, während der PC startet und während er voll rechnet.
3. **Den Wandler ohne L2 prüfen.** Braucht eine Messung eine Last, nimm eine 12-V-Lampe mit 10 W. Der L2 kommt erst daran, wenn der Wandler alle Prüfungen bestanden hat.
4. Zuerst mit dem mitgelieferten Netzteil am Tisch testen, dann erst am Roboter.
