#!/usr/bin/env python3
"""Verteilt die Entwürfe durch das Los auf die beiden Sätze: von jedem Verfasser vier in Satz A, zwei in Satz B.

    python3 losen.py <Ordner mit entwurf_1 bis entwurf_6>

Das Los ist die Prüfsumme aller Entwürfe. Niemand kann es wählen, und jeder kann es nachrechnen.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np

dateien = sorted(Path(sys.argv[1]).glob("entwurf_*/w?_?.json"))
los = np.random.default_rng(int.from_bytes(hashlib.sha256(b"".join(d.read_bytes() for d in dateien)).digest()[:8], "big"))
for verfasser in sorted({d.parent for d in dateien}):
    meine = [d for d in dateien if d.parent == verfasser]
    versiegelt = set(los.permutation(len(meine))[:2].tolist())
    for i, d in enumerate(meine):
        print("B" if i in versiegelt else "A", d)
