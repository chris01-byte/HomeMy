#!/usr/bin/env python3
"""Probelauf der 42-V-Abstandsregel aus E8 auf einer Kopie des KiCad-Projekts.

Kopiert den KiCad-Ordner in einen Arbeitsordner, hängt die Probe-Regeln an die
Kopie der .kicad_dru an, startet den DRC mit kicad-cli und fasst das Ergebnis
zusammen. Das Original wird nicht verändert.

Aufruf:
  python3 a3_hv_regeltest.py <kicad-ordner> <arbeitsordner> <ausgabe.json>

Varianten:
  E8 wörtlich      42-V-Netz gegen jedes andere Netz, Außenlage, mindestens ein Pad, >= 0,4 mm
  ohne 42V-42V     wie oben, aber nur 42-V-Netz gegen Netz außerhalb der 42-V-Liste
  mit IC-Ausnahme  zusätzlich Pad gegen Pad im selben Feinraster-IC auf 0,2 mm (Gehäuseraster)
"""
import collections
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HV_SOURCE = os.path.join(HERE, "..", "..", "2026-11-16-rev-a2-gegenpruefung", "daten", "hv_clearance.json")
FINE_PITCH_ICS = ["U1", "U2", "U3", "U4", "U11", "U15", "U30"]


def rules(hv_nets, variant):
    ca = " || ".join(f"A.NetName == '{n}'" for n in hv_nets)
    cb = " || ".join(f"B.NetName == '{n}'" for n in hv_nets)
    other = "A.Net != B.Net" if variant == "E8 wörtlich" else f"!({cb})"
    text = (f'\n(rule "HV42 probe pad clearance outer layers"\n  (layer outer)\n'
            f'  (condition "({ca}) && {other} && (A.Type == \'Pad\' || B.Type == \'Pad\')")\n'
            f'  (constraint clearance (min 0.4mm)))\n')
    if variant == "mit IC-Ausnahme":
        for u in FINE_PITCH_ICS:
            text += (f'\n(rule "HV42 probe exception pin pitch {u}"\n  (layer outer)\n'
                     f'  (condition "A.memberOfFootprint(\'{u}\') && B.memberOfFootprint(\'{u}\') '
                     f'&& A.Type == \'Pad\' && B.Type == \'Pad\'")\n  (constraint clearance (min 0.2mm)))\n')
    return text


def run(src, work, variant, hv_nets):
    d = os.path.join(work, re.sub(r"\W+", "_", variant))
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(src, d)
    pcb = [f for f in os.listdir(d) if f.endswith(".kicad_pcb")][0]
    dru = pcb.replace(".kicad_pcb", ".kicad_dru")
    with open(os.path.join(d, dru), "a", encoding="utf-8") as fh:
        fh.write(rules(hv_nets, variant))
    out = os.path.join(d, "drc.json")
    subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "-o", out,
                    os.path.join(d, pcb)], check=False, capture_output=True)
    with open(out, encoding="utf-8") as fh:
        rep = json.load(fh)
    v = [x for x in rep["violations"] if "HV42 probe pad clearance" in x.get("description", "")]
    exc = [x for x in rep["violations"] if "HV42 probe exception" in x.get("description", "")]
    pads = set()
    for x in v:
        for it in x["items"]:
            m = re.search(r"[Pp]ad (\w+) \[[^\]]+\] of (\w+)", it["description"])
            if m:
                pads.add(f"{m.group(2)}.{m.group(1)}")
    kinds = collections.Counter("+".join(sorted(it["description"].split()[0] for it in x["items"])) for x in v)
    ic = [p for p in pads if p.split(".")[0] in FINE_PITCH_ICS]
    return {"meldungen": len(v), "ausnahme_unter_0_2_mm": len(exc),
            "andere_meldungen": len(rep["violations"]) - len(v) - len(exc),
            "nicht_verbunden": len(rep.get("unconnected_items", [])), "arten": dict(kinds),
            "beteiligte_pads": len(pads), "davon_feinraster_ic": len(ic),
            "pads_ohne_ic": sorted(p for p in pads if p not in ic)}


def main(src, work, out_json):
    with open(HV_SOURCE, encoding="utf-8") as fh:
        hv_nets = json.load(fh)["hv_nets"]
    res = {"hv_netze": hv_nets, "feinraster_ics": FINE_PITCH_ICS,
           "varianten": {v: run(src, work, v, hv_nets) for v in ("E8 wörtlich", "ohne 42V-42V", "mit IC-Ausnahme")}}
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    for k, v in res["varianten"].items():
        print(k, v["meldungen"], "Meldungen,", v["beteiligte_pads"], "Pads, davon IC", v["davon_feinraster_ic"],
              "| Ausnahme unter 0,2 mm:", v["ausnahme_unter_0_2_mm"])


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
