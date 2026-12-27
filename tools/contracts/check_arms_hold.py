#!/usr/bin/env python3
"""Check the handshake of contracts/hardware/pmu-arms-hold.md: can a wheel ever turn while the PMU takes the base for locked?

Usage:  python3 tools/contracts/check_arms_hold.py

Breadth-first search over every order of messages, losses, delays, crashes and restarts. A message may wait for any time on
its way. Instead of the numbers (`seq`, the echoed number) each message carries whether it belongs to the present request; that is
what the numbers are for. Then five planted faults, which the search has to find: a check that finds none proves nothing.

It checks the rules of the contract, not a program.
"""
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor

FIELDS = ("lock", "wheel", "service", "up", "down", "to_service", "to_lock", "motion", "hold", "count", "echo", "dead", "command")
# lock:       the drive driver. S just started, has reported nothing yet; L locked, R asks for the release, M may start motors, X crashed
# wheel:      turns
# service:    None (crashed) or (locked, has a request, request is the present one, Linux ready)
# up:         heartbeat on the bus: None or (BASE_LOCKED, ready, sent without the flag after the present request)
# down:       HOLD_STATUS on the bus: None or (F free, C covered, H holding; echoes such a heartbeat)
# to_service: /homemy/base_lock: None or (locked, present)      to_lock: /pmu/status: None or (base_lock, present, motion)
# motion:     E enabled, H holding, K locked       hold: F, C   count: heartbeats in a row with the flag    echo: as in down
# dead:       the whole computer                   command: only if the motion gate locked instead: on its way to the driver
START = ("S", False, None, None, None, None, None, "K", "F", 0, False, False, False)
FAULTS = {
    "no number": "the service takes any FREE for the release",
    "no seq": "the lock takes the answer to an earlier request",
    "locks early": "the lock does not wait until the wheel stands",
    "starts free": "after its start the lock may move at once",
    "reports early": "after its start the lock reports \"locked\" before the wheel stands",
    "switched off": "a lock that is switched off moves although the flag of an earlier run still stands",
    "gate, old standstill": "the motion gate locks instead, while a command is still on its way",
}


def outdated(state, new, fields):
    """These messages belong to an earlier request from now on."""
    for name in fields:
        i = FIELDS.index(name)
        v = new.get(name, state[i])
        if name == "echo":
            new[name] = False
        elif v is not None:
            new[name] = {"up": lambda: (v[0], v[1], False), "down": lambda: (v[0], False), "to_service": lambda: (v[0], False),
                         "to_lock": lambda: (v[0], False, v[2]), "service": lambda: (v[0], v[1], False, v[3])}[name]()
    return new


def steps(state, fault):
    """Everything that can happen next: [(what, state)]."""
    lock, wheel, service, up, down, to_service, to_lock, motion, hold, count, echo, dead, command = state
    out = []
    gate = fault.startswith("gate")                         # the motion gate locks; otherwise the drive driver

    def go(what, **new):
        out.append((what, tuple(new.get(name, old) for name, old in zip(FIELDS, state))))

    request = ("service", "to_service", "to_lock")          # what a new request of the lock leaves behind
    if not dead:
        power = motion != "K"
        enabled = to_lock is not None and to_lock[2] == "E"
        if lock == "M":
            if wheel:
                go("wheel stops", wheel=False)
            elif enabled and power and not gate:
                go("wheel starts", wheel=True)
            if gate and enabled and not command:
                go("gate sends a command", command=True)
            if fault == "locks early" or not wheel and (not command or fault == "gate, old standstill"):
                go("lock locks", **outdated(state, {"lock": "L"}, request))
        if lock == "S":
            if wheel:
                go("lock stops the wheel", wheel=False)
            if not wheel or fault == "reports early":
                go("lock locks", **outdated(state, {"lock": "L"}, request))
        if lock == "O" and power and not wheel:
            go("wheel starts", wheel=True)
        if command:
            go("driver obeys the command", command=False, wheel=power or wheel)
            go("command lost", command=False)
        if lock == "L":
            go("lock wants to move", **outdated(state, {"lock": "R"}, request))
        if lock == "R" and enabled and to_lock[0] == "free" and (to_lock[1] or fault == "no seq"):
            go("lock is released", lock="M")
        if lock in "LRMO":
            go("lock reports", to_service=(lock == "L", True))
        if lock != "X":
            go("lock crashes", lock="X")
        else:
            go("lock starts", **outdated(state, {"lock": {"starts free": "M", "switched off": "O"}.get(fault, "S")}, request))
            if fault == "switched off":
                go("lock starts", **outdated(state, {"lock": "S"}, request))
            if wheel:
                go("guard stops the wheel", wheel=False)
        if service:
            locked, asked, present, ready = service
            if to_service and to_service + (True,) == (locked, present, asked):
                go("service hears the same", to_service=None)
            elif to_service:
                go("service hears the lock", **outdated(state, {"service": (to_service[0], True, to_service[1], ready), "to_service": None},
                                                        ("up", "down", "echo")))
            go("robot software ready or not", service=(locked, asked, present, not ready))
            if up is None:
                go("heartbeat", up=(locked, ready, asked and not locked))
            if down:
                free = down[0] == "F" and asked and not locked and (down[1] or fault == "no number")
                word = {"C": "covered", "H": "holding"}.get(down[0]) or ("free" if free else "locked" if locked else "")
                go("service answers", down=None, to_lock=(word, present, "H" if down[0] == "H" else motion))
            go("service crashes", service=None, to_service=None)
        else:
            go("service starts", **outdated(state, {"service": (False, False, False, False)}, ("up", "down", "echo")))
        if up:
            go("heartbeat lost", up=None)
        if down:
            go("status lost", down=None)
        else:
            go("PMU sends HOLD_STATUS", down=("H" if motion == "H" else hold, echo))
        if motion == "K" and service and service[3]:
            go("motion enabled", motion="E", hold="F", count=0)
        go("THE COMPUTER DIES", lock="X", service=None, down=None, to_service=None, to_lock=None, dead=True, command=False)
    if up:                                                  # also what was still on its way when the computer died
        flag, ready, after = up
        new = {"up": None, "echo": after}
        if motion == "E" and ready:
            new["count"] = min(3, count + 1) if flag else 0
            new["hold"] = "C" if new["count"] == 3 else hold if flag else "F"
        elif motion == "E" and hold == "C":
            new["motion"] = "H"
        elif motion == "E":
            new.update(motion="K", hold="F", count=0, wheel=False)
        go("PMU hears the heartbeat", **new)
    if motion == "E" and hold == "C":
        go("heartbeat stale: HOLDING", motion="H")
    if motion != "K":
        go("PMU locks", motion="K", hold="F", count=0, wheel=False)
    return out


def search(fault):
    """(states, how it went wrong or None, states with a living computer from which the robot never drives again)."""
    seen, todo = {START: None}, deque([START])
    while todo:
        state = todo.popleft()
        if state[1] and (state[8] == "C" or state[7] == "H"):
            way = []
            while seen[state]:
                what, state = seen[state]
                way.append(what)
            return len(seen), " > ".join(reversed(way)), 0
        for what, new in steps(state, fault):
            if new not in seen:
                seen[new] = (what, state)
                todo.append(new)
    before = {}
    for state in seen:
        for _, new in steps(state, fault):
            before.setdefault(new, []).append(state)
    drives = {state for state in seen if state[0] == "M" and state[1]}
    todo = deque(drives)
    while todo:
        for state in before.get(todo.popleft(), ()):
            if state not in drives:
                drives.add(state)
                todo.append(state)
    return len(seen), None, sum(1 for state in seen if not state[11] and state not in drives)


def main():
    kinds = ["", *FAULTS]
    with ProcessPoolExecutor(4) as pool:
        results = dict(zip(kinds, pool.map(search, kinds)))
    states, way, stuck = results[""]
    errors = bool(way) + (stuck > 0)
    print(f"{states} states, " + (f"A WHEEL TURNS WHILE COVERED OR HOLDING: {way}" if way else
                                  f"never a wheel turning while COVERED or HOLDING, stuck for good: {stuck}"))
    for kind, text in FAULTS.items():
        found = results[kind][1]
        errors += not found
        print(f"planted fault, {text}: " + (f"found after {found.count('>') + 1} steps" if found else "NOT FOUND"))
    print(f"{errors} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
