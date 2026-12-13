"""Independent, prompt-derived geometric controls for the lower eval tiers."""
from pathlib import Path
from build123d import Box, Cylinder, Pos, Rot, export_step, export_stl

out = Path("runs/lower-controls")
def save(name, solid):
    d = out / name
    d.mkdir(parents=True, exist_ok=True)
    export_step(solid, str(d / (name + ".step")))
    export_stl(solid, str(d / (name + ".stl")))

def pattern(x, y):
    return [(i, j) for i in (-x, x) for j in (-y, y)]

plate = Box(60, 40, 8)
for x, y in pattern(24, 14):
    plate -= Pos(x, y, 0) * Cylinder(2.25, 12)
save("t0a_plate", plate)
save("t0b_spacer", Cylinder(15, 12) - Cylinder(4.1, 16))

enclosure = Box(80, 50, 30) - Pos(0, 0, 2) * Box(76, 46, 30)
save("t1a_box", enclosure - Pos(39, 0, 0) * Rot(Y=90) * Cylinder(3, 8))
lip = Box(75.4, 45.4, 2) - Box(71.4, 41.4, 4)
save("t1b_lid", lip + Pos(0, 0, 2) * Box(80, 50, 2))

bracket = Pos(15, 0, 2) * Box(30, 40, 4) + Pos(2, 0, 15) * Box(4, 40, 30)
for y in (-10, 10):
    bracket -= Pos(22, y, 2) * Cylinder(2.25, 10)
    bracket -= Pos(2, y, 22) * Rot(Y=90) * Cylinder(2.25, 10)
save("t2a_bracket", bracket)
inserts = Box(40, 40, 10)
for x, y in pattern(15, 15):
    inserts -= Pos(x, y, 2.2) * Cylinder(2, 6)
save("t2b_inserts", inserts)
save("t2c_cbore", Box(20, 20, 10) - Cylinder(1.7, 12) - Pos(0, 0, 4) * Cylinder(3, 4))

pi = Pos(0, 0, 1.5) * Box(70, 60, 3)
for x, y in pattern(29, 24.5):
    pi += Pos(x, y, 5) * Cylinder(3, 6)
    pi -= Pos(x, y, 4) * Cylinder(1.35, 12)
save("t3a_pi", pi)
case = Pos(0, 0, 9) * Box(46.5, 33, 18) - Pos(0, 0, 12) * Box(42.5, 29, 18)
for x, y in pattern(18.75, 12):
    case += Pos(x, y, 4.5) * Cylinder(2.5, 5)
    # Bridge the tangent post to both adjacent walls while retaining its centre.
    case += Pos(x + (1.8 if x > 0 else -1.8), y + (1.8 if y > 0 else -1.8), 4.5) * Box(2, 2, 5)
    case -= Pos(x, y, 6) * Cylinder(0.9, 4)
save("t3b_case", case)
