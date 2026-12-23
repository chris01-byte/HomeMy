#!/bin/bash
# Leiterplatte und Schaltplan A4 vollständig aus dem unveränderten Stand A3 aufbauen (Schritte 1 bis 5).
#   ./a4_bauen.sh <zielordner>        Zielordner wird neu angelegt, darf also noch nicht bestehen
# Danach mit a4_pruefen.py prüfen und erst dann nach ../kicad übernehmen.
set -e
W="$(cd "$(dirname "$0")" && pwd)"
Z="$1"
[ -n "$Z" ] && [ ! -e "$Z" ] || { echo "Zielordner angeben, der noch nicht besteht"; exit 2; }
LOG="$(mktemp)"
cp -r "$W/../../rev-a3-layout-280x260/kicad" "$Z"
lauf() { echo "== $*"; "$@" >"$LOG" 2>&1 || { tail -30 "$LOG"; echo "ABGEBROCHEN: $*"; exit 1; }; grep "^OFFEN\|^NETZ\|^FEHLER" "$LOG" | grep -v "nichts" || true; }
lauf python3 "$W/a4_schritt1_schaltplan.py" "$Z"
lauf python3 "$W/a4_hv_regel.py" eintragen "$Z"
lauf /usr/bin/python3 "$W/a4_schritt2_leistung.py" "$Z" bauformen werte u2 d2 u1 d1 efuse chopper schiene abstaende
lauf /usr/bin/python3 "$W/a4_schritt3_steuerung.py" "$Z" stecker stopp weck can regler esp drei hall reste punkte
lauf /usr/bin/python3 "$W/a4_schritt4_abschluss.py" "$Z" messpunkte ringe_loecher vias_einzeln vias_neben_pads efuse_ausgang naht zweite_vias waermefallen
lauf /usr/bin/python3 "$W/a4_schritt5_aufdruck.py" "$Z"
lauf python3 "$W/a4_hv_regel.py" fuellen "$Z"
rm -f "$LOG"
echo "fertig: $Z"
