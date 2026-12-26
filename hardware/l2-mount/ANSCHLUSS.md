# Unitree L2 anschließen

Am 22.12.2026 entschieden: Der L2 bekommt den freien Netzwerkanschluss des PCs für sich und einen eigenen festen 12-V-Wandler. Am echten Gerät ist noch nichts ausprobiert.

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

**Benutzt dein Heimnetz auch 192.168.1.x**, weiß der PC nicht, wohin er senden soll. Das Prüfprogramm meldet das. Dann bekommt der L2 andere Adressen, mit Unitrees Programm Unilidar 2 (Windows) oder dem Beispiel `set_ip_address` aus `unilidar_sdk2`. Danach Schritt 2 mit der neuen Adresse des PCs wiederholen (vorher `sudo nmcli connection delete l2`) und beide Adressen ans Ende von `~/.config/homemy/robot_local.yaml` schreiben, hier als Beispiel:

```yaml
l2_driver:
  ros__parameters:
    lidar_ip: 192.168.77.62
    host_ip: 192.168.77.2
```

An `pruefen`, `modus`, `einmessen` und `messen` dann jedes Mal `--lidar 192.168.77.62 --host 192.168.77.2` anhängen.

Ist eine Firewall aktiv: `sudo ufw allow in on enp3s0 from 192.168.1.62 to any port 6201 proto udp`.

Zurück: `sudo nmcli connection delete l2`.

## Strom

| | Wert | Quelle |
| --- | --- | --- |
| Spannung | 12 V Gleichspannung | Handbuch |
| Leistung | 10 W, beim Aufheizen bis 13 W (1,1 A) | Handbuch |
| Stecker | Hohlstecker 3,5 × 1,35 mm; rote Ader plus, schwarze minus | Handbuch |
| Zulässige Abweichung der Spannung | nicht angegeben | – |

**Eigener fester Wandler nur für den L2**, zum Beispiel Mean Well DDR-30L-12: Eingang 18 bis 75 V, Ausgang fest 12 V bis 2,5 A, Wirkungsgrad 89 %, 35 × 90 × 58 mm. Er hängt hinter der Sicherung des PC-Zweigs (TPS26631), parallel zum Wandler des PCs. So geht der L2 mit dem PC an und aus, und an der PMU ändert sich nichts.

- **Warum nicht am 12-V-Wandler des PCs?** Der ist bis 36 V verstellbar und noch ungeprüft. Ein verdrehter Regler oder ein Fehler könnte den Sensor zerstören.
- **Bedarf auf der Akkuseite:** 11 bis 15 W, bei leerem Akku (27,5 V) höchstens 0,55 A. Das zählt in die 65 W für PC und Sensoren (`PC-002`). Neben den gemessenen 25 W bleiben rund 25 bis 29 W für den Rest.
- **Leitung:** 0,5 mm² oder mehr. Keine Schmelzsicherung, die PMU-Vorgabe lässt nur die 60-A-Sicherung am Akku zu. Den Überlastschutz des Wandlers vor dem Kauf im Datenblatt prüfen.

Vor dem ersten Einstecken, ohne L2:

1. **Polung:** Am mitgelieferten Netzteil messen, ob plus innen oder außen liegt. Das Handbuch sagt es nicht. Das eigene Kabel genauso anschließen und nachmessen.
2. **Spannung:** Am Stecker müssen 11,8 bis 12,2 V anliegen (eigene Vorgabe), auch 10 Sekunden nach dem Einschalten.
3. Zuerst mit dem mitgelieferten Netzteil am Tisch testen, dann erst am Roboter.
