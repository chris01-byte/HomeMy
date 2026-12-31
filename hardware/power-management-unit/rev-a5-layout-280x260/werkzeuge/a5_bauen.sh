#!/bin/bash
# Leiterplatte und Schaltplan A5 vollständig aus dem unveränderten Stand A4 aufbauen (Schritte 1 bis 3).
#   ./a5_bauen.sh <zielordner>        Zielordner wird neu angelegt, darf also noch nicht bestehen
# Danach mit a5_pruefen.py prüfen und erst dann nach ../kicad übernehmen.
set -e
W="$(cd "$(dirname "$0")" && pwd)"
Z="$1"
[ -n "$Z" ] && [ ! -e "$Z" ] || { echo "Zielordner angeben, der noch nicht besteht"; exit 2; }
LOG="$(mktemp)"
cp -r "$W/../../rev-a4-layout-280x260/kicad" "$Z"
lauf() { echo "== $*"; "$@" >"$LOG" 2>&1 || { tail -30 "$LOG"; echo "ABGEBROCHEN: $*"; exit 1; }; grep "^OFFEN\|^NETZ\|^FEHLER" "$LOG" | grep -v "nichts" || true; }
lauf python3 "$W/a5_schritt1_schaltplan.py" "$Z"
lauf python3 "$W/a5_hv_regel.py" eintragen "$Z"
lauf /usr/bin/python3 "$W/a5_schritt2_platine.py" "$Z" werte kuehlung leistung treiber logik leitungen
lauf /usr/bin/python3 "$W/a5_schritt3_abschluss.py" "$Z" pads vias aufdruck
lauf python3 "$W/a5_hv_regel.py" fuellen "$Z"
rm -f "$LOG"
echo "fertig: $Z"
