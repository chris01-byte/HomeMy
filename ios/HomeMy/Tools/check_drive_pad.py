#!/usr/bin/env python3
"""What did the mock hear while DrivePadUITests pressed the direction pad on a simulated iPhone?

    python3 Tools/check_drive_pad.py http://127.0.0.1:9091/events

The mock writes down every change of the pad (``drive_pad``). The test holds "ahead" for 1.5 s, holds it again and drags to
"left", and presses "right" once on the map page.
"""

import json
import sys
import urllib.request

STANDS, AHEAD, LEFT, RIGHT = (0, 0), (1, 0), (0, 1), (0, -1)


def presses(events):
    """From lift to lift: what was pressed one after the other, and how long that took."""

    runs, now, began = [], [], None
    for event in events:
        if event['kind'] != 'drive_pad':
            continue
        way = event['payload']['drive'], event['payload']['turn']
        if way != STANDS:
            began = began or event['time']
            now.append(way)
        elif now:
            runs.append((now, event['time'] - began))
            now, began = [], None
    return runs, now


def complaints(events):
    runs, held = presses(events)
    if any(event['kind'] == 'drive_pad_refused' for event in events):
        yield 'the mock refused a message'
    if held:
        yield f'the finger was never lifted: {held}'
    if len(runs) != 3:
        yield f'three presses expected, heard {runs}'
        return
    (ahead, ahead_s), (dragged, _), (right, _) = runs
    if ahead != [AHEAD] or not 1.2 <= ahead_s <= 2.5:
        yield f'first press: ahead for 1.5 s expected, heard {ahead} for {ahead_s:.2f} s'
    if dragged[0] != AHEAD or dragged[-1] != LEFT:
        yield f'second press: from ahead to left expected, heard {dragged}'
    if right != [RIGHT]:
        yield f'third press: right expected, heard {right}'


def main():
    with urllib.request.urlopen(sys.argv[1], timeout=10) as answer:
        events = json.load(answer)
    print('presses:', presses(events)[0])
    found = list(complaints(events))
    print('\n'.join(found) or 'The direction pad does what the finger does.')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
