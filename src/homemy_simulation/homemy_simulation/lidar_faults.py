"""What a real LiDAR measures wrong, besides its noise.

The simulated STL-27L measured too cleanly: every beam came back, and the one beside an edge hit either the edge or what stands behind it. The
spot of a real one often covers both and answers with a distance in between, a point in the air, and some beams bring nothing back. A rule for
people beside the robot raised 397 false alarms in 12 000 scans with this, and none without it (L2 session, 2026-12-27).

How often both happen is assumed, not measured: nobody has counted it on the real sensor yet.
"""

import numpy as np

EDGES, LOST = 0.5, 0.05


def with_faults(ranges: np.ndarray, maximum: float, rng: np.random.Generator, edges: float = EDGES, lost: float = LOST) -> np.ndarray:
    """edges: so often a beam within two beams of an edge ends somewhere between the edge and what stands behind it. lost: so many of all beams
    bring nothing back (``maximum``). ``ranges`` in the order of the angles; the first beam and the last are no neighbours."""

    true = np.asarray(ranges, dtype=float)
    padded = np.pad(np.where(true < maximum, true, np.nan), 2, constant_values=np.nan)
    apart = np.nan_to_num(np.stack([padded[:-4], padded[1:-3], padded[3:-1], padded[4:]]) - true)      # no neighbour, or none that came back: 0
    edge = np.take_along_axis(apart, np.abs(apart).argmax(axis=0)[None], axis=0)[0]
    seen = np.where((true < maximum) & (rng.random(len(true)) < edges), true + rng.random(len(true)) * edge, true)
    return np.where(rng.random(len(true)) < lost, maximum, seen)
