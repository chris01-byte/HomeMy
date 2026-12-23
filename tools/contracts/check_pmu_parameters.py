#!/usr/bin/env python3
"""Check the PMU parameter and event tables of contracts/hardware/pmu-can-interface.md.

Usage:  python3 tools/contracts/check_pmu_parameters.py

Checks: unique ids and names, required fields, min <= start <= max, value range of the 32-bit field,
hardware bounds (FW-03), the cross-parameter rules for the start values, and unique event codes.
Prints the CRC-32 that the firmware must report as parameter 0x0002 (param_table_crc32).

Canonical form for the CRC-32: JSON array [parameters, rules, events], no spaces, UTF-8, with
parameters sorted by id as [id, name, einheit, klasse, zugriff, typ, min, max, start], the rules as written, and
events sorted by code as [code, name, stufe, loeschen, stopp]. Firmware and Linux service with the same number
therefore check the same limits and rules and react to events in the same way.
"""
import ast
import json
import operator
import sys
import zlib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "contracts" / "hardware" / "pmu-parameters.yaml"
EVENTS = ROOT / "contracts" / "hardware" / "pmu-events.yaml"
FIELDS = ("id", "name", "bezeichnung", "einheit", "klasse", "start", "min", "max", "quelle")
RANGES = {"s32": (-2**31, 2**31 - 1), "u32": (0, 2**32 - 1), "bool": (0, 1)}
STUFEN = {"info", "warnung", "stopp", "fehler", "abschalten"}
LOESCHEN = {"auto", "quittung", "neustart", "service"}
STOPP = {"nein", "geplant", "sofort"}
OPS = {ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Eq: operator.eq}
ARITH = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul}


def evaluate(node, values):
    if isinstance(node, ast.Name):
        return values[node.id]
    if isinstance(node, ast.Constant) and isinstance(node.value, int):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in ARITH:
        return ARITH[type(node.op)](evaluate(node.left, values), evaluate(node.right, values))
    raise ValueError(f"unsupported expression: {ast.dump(node)}")


def check_rule(rule, values):
    tree = ast.parse(rule, mode="eval").body
    if not (isinstance(tree, ast.Compare) and len(tree.ops) == 1 and type(tree.ops[0]) in OPS):
        raise ValueError(f"rule must be one comparison: {rule}")
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    unknown = names - set(values)
    if unknown:
        raise ValueError(f"unknown parameter in rule {rule!r}: {sorted(unknown)}")
    return OPS[type(tree.ops[0])](evaluate(tree.left, values), evaluate(tree.comparators[0], values))


def load_table(path=PARAMS):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def load_events(path=EVENTS):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))["ereignisse"]


def table_crc32(data, events):
    """CRC-32 of the canonical form described in the module docstring."""
    canon = [[[p["id"], p["name"], p["einheit"], p["klasse"], p.get("zugriff", "rw"), p.get("typ", "s32"),
               p["min"], p["max"], p["start"]] for p in sorted(data["parameter"], key=lambda q: q["id"])],
             data.get("regeln", []),
             [[e["code"], e["name"], e["stufe"], e["loeschen"], e.get("stopp", "nein")]
              for e in sorted(events, key=lambda q: q["code"])]]
    return zlib.crc32(json.dumps(canon, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def main():
    errors = []
    data = load_table()
    params = data["parameter"]
    ids, names = {}, {}
    for p in params:
        label = p.get("name", p.get("id"))
        missing = [f for f in FIELDS if f not in p]
        if missing:
            errors.append(f"{label}: missing fields {missing}")
            continue
        typ, access = p.get("typ", "s32"), p.get("zugriff", "rw")
        if typ not in RANGES or access not in ("rw", "ro") or p["klasse"] not in data["klassen"]:
            errors.append(f"{label}: unknown typ, zugriff or klasse")
        if p["id"] in ids or p["name"] in names:
            errors.append(f"{label}: duplicate id or name")
        ids[p["id"]], names[p["name"]] = p, p
        if not 0 < p["id"] <= 0xFFFF:
            errors.append(f"{label}: id outside 1..0xFFFF")
        lo, hi = RANGES.get(typ, RANGES["s32"])
        if not lo <= p["min"] <= p["start"] <= p["max"] <= hi:
            errors.append(f"{label}: needs {lo} <= min <= start <= max <= {hi}")
        if (p["klasse"] == "info") != (access == "ro"):
            errors.append(f"{label}: class info and access ro go together")
        if "hw" in p:
            limit, margin, side, _ = p["hw"]
            if side == "ueber" and p["min"] < limit + margin:
                errors.append(f"{label}: min {p['min']} below hardware bound {limit} + {margin}")
            elif side == "unter" and p["max"] > limit - margin:
                errors.append(f"{label}: max {p['max']} above hardware bound {limit} - {margin}")
            elif side not in ("ueber", "unter"):
                errors.append(f"{label}: hw side must be ueber or unter")
    starts = {p["name"]: p["start"] for p in params}
    for rule in data.get("regeln", []):
        try:
            if not check_rule(rule, starts):
                errors.append(f"rule violated by start values: {rule}")
        except ValueError as exc:
            errors.append(str(exc))
    events = load_events()
    codes = set()
    for e in events:
        if e["code"] in codes or not 0 < e["code"] <= 0xFFFF:
            errors.append(f"event {e.get('name')}: duplicate or invalid code")
        codes.add(e["code"])
        if e["stufe"] not in STUFEN or e["loeschen"] not in LOESCHEN:
            errors.append(f"event {e.get('name')}: unknown stufe or loeschen")
        if e.get("stopp", "nein") not in STOPP:
            errors.append(f"event {e.get('name')}: unknown stopp")
        if e["stufe"] in ("stopp", "fehler", "abschalten") and e.get("stopp", "nein") == "nein":
            errors.append(f"event {e.get('name')}: stufe {e['stufe']} needs stopp: sofort or geplant")
    crc = table_crc32(data, events)
    for e in errors:
        print("ERROR", e)
    print(f"{len(params)} parameters, {len(data.get('regeln', []))} rules, {len(events)} events, "
          f"param_table_crc32 = 0x{crc:08X}, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
