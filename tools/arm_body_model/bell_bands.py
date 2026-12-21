"""1 cm bands of the narrowed bell for hardware/arm-body-model/homemy.yaml.

The bell must not be wider, at any height, than straight lines through LIMIT (docs/knowledge/robot-geometry.md).
Each band takes the widest value of that line inside the band. The depth in x comes from STEP V2, +5 mm.
Prints YAML lines for the `koerper` list.

    python3 tools/arm_body_model/bell_bands.py
"""
# height above the floor, half-width in y, metres
LIMIT = [(0.24, 0.2500), (0.28, 0.2415), (0.32, 0.2229), (0.36, 0.2009), (0.40, 0.1825), (0.44, 0.1750), (0.52, 0.1750)]
# from this height on: x from .. to (STEP V2 in 4 cm slices, +5 mm)
DEPTH = [(0.24, -0.205, 0.205), (0.28, -0.210, 0.200), (0.32, -0.206, 0.190), (0.36, -0.195, 0.180),
         (0.40, -0.181, 0.165), (0.44, -0.170, 0.155)]
STEP = 0.01


def half_width(z):
    for (z0, w0), (z1, w1) in zip(LIMIT, LIMIT[1:]):
        if z0 - 1e-9 <= z <= z1 + 1e-9:
            return w0 + (w1 - w0) * (z - z0) / (z1 - z0)
    raise ValueError(f'{z} m lies outside the bell')


def bands():
    n = round((LIMIT[-1][0] - LIMIT[0][0]) / STEP)
    for i in range(n):
        low, high = LIMIT[0][0] + i * STEP, LIMIT[0][0] + (i + 1) * STEP
        points = [low, high] + [z for z, _ in LIMIT if low < z < high]
        x0, x1 = [(a, b) for z, a, b in DEPTH if z <= low + 1e-9][-1]
        yield i + 1, x0, x1, max(half_width(z) for z in points), low, high


if __name__ == '__main__':
    for i, x0, x1, w, low, high in bands():
        print(f'  - {{name: glocke_{i:02d}, von: [{x0:.3f}, {-w:.4f}, {low:.2f}], bis: [{x1:.3f}, {w:.4f}, {high:.2f}]}}')
