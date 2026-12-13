"""Independent, prompt-derived geometric controls for the lower eval tiers."""
from pathlib import Path
from build123d import Box, Cylinder, Pos, Rot, export_step, export_stl

out = Path("runs/case-control-retry")
def save(name, solid):
    d = out / name
    d.mkdir(parents=True, exist_ok=True)
    export_step(solid, str(d / (name + ".step")))
    export_stl(solid, str(d / (name + ".stl")))

def pattern(x, y):
    return [(i, j) for i in (-x, x) for j in (-y, y)]

case = Pos(0, 0, 9) * Box(46.5, 33, 18) - Pos(0, 0, 12) * Box(42.5, 29, 18)
for x, y in pattern(18.75, 12):
    case += Pos(x, y, 4.5) * Cylinder(2.5, 5)
    # Bridge the tangent post to both adjacent walls while retaining its centre.
    case += Pos(x + (1.8 if x > 0 else -1.8), y, 4.5) * Box(2, 2, 5)
    case += Pos(x, y + (1.8 if y > 0 else -1.8), 4.5) * Box(2, 2, 5)
    case -= Pos(x, y, 6) * Cylinder(0.9, 4)
save("t3b_case", case)
