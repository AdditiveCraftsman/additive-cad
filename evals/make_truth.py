"""Reference solutions for tiers 0-7, used ONLY to validate the specs/graders (a spec that rejects a correct part is a spec bug)."""
import sys, re, pathlib, os
from build123d import *
out = pathlib.Path(sys.argv[1]); 
def save(case, name, part):
    d = out / case; d.mkdir(parents=True, exist_ok=True)
    stem = case if name is None else f"{case}_{name}"
    export_stl(part, str(d / f"{stem}.stl")); export_step(part, str(d / f"{stem}.step"))

def pattern(x, y):
    return [(i, j) for i in (-x, x) for j in (-y, y)]

plate = Box(60, 40, 8)
for x, y in pattern(24, 14):
    plate -= Pos(x, y, 0) * Cylinder(2.25, 12)
save("t0a_plate", None, plate)
save("t0b_spacer", None, Cylinder(15, 12) - Cylinder(4.1, 16))

enclosure = Box(80, 50, 30) - Pos(0, 0, 2) * Box(76, 46, 30)
save("t1a_box", None, enclosure - Pos(39, 0, 0) * Rot(Y=90) * Cylinder(3, 8))
lip = Box(75.4, 45.4, 2) - Box(71.4, 41.4, 4)
save("t1b_lid", None, lip + Pos(0, 0, 2) * Box(80, 50, 2))

bracket = Pos(15, 0, 2) * Box(30, 40, 4) + Pos(2, 0, 15) * Box(4, 40, 30)
for y in (-10, 10):
    bracket -= Pos(22, y, 2) * Cylinder(2.25, 10)
    bracket -= Pos(2, y, 22) * Rot(Y=90) * Cylinder(2.25, 10)
save("t2a_bracket", None, bracket)
inserts = Box(40, 40, 10)
for x, y in pattern(15, 15):
    inserts -= Pos(x, y, 2.2) * Cylinder(2, 6)
save("t2b_inserts", None, inserts)
save("t2c_cbore", None, Box(20, 20, 10) - Cylinder(1.7, 12) - Pos(0, 0, 4) * Cylinder(3, 4))

pi = Pos(0, 0, 1.5) * Box(70, 60, 3)
for x, y in pattern(29, 24.5):
    pi += Pos(x, y, 5) * Cylinder(3, 6)
    pi -= Pos(x, y, 4) * Cylinder(1.35, 12)
save("t3a_pi", None, pi)
case = Pos(0, 0, 9) * Box(46.5, 33, 18) - Pos(0, 0, 12) * Box(42.5, 29, 18)
for x, y in pattern(18.75, 12):
    case += Pos(x, y, 4.5) * Cylinder(2.45, 5)
    case -= Pos(x, y, 6) * Cylinder(0.9, 4)
save("t3b_case", None, case)

# t4a: skill's own verified threads
import os
sys.path.insert(0, str(pathlib.Path(os.environ.get("ADDITIVE_CAD_ROOT", str(pathlib.Path(__file__).resolve().parent.parent / "additive-cad"))) / "scripts"))
import threads
ns = {"make_external_thread": threads.make_external_thread, "make_internal_thread": threads.make_internal_thread}
save("t4a_thread_pair", "bolt", ns["make_external_thread"](6, 1, 20))
save("t4a_thread_pair", "nut", ns["make_internal_thread"](6, 1, 8, clearance=0.4, wall=3.0))

# t5a: print-in-place hinge, axis along Y at x=0, z=4
def hinge():
    ax = Rot(X=90)                                  # cylinder axis Y
    def cyl(r, y0, y1): return Pos(0, (y0 + y1) / 2, 4) * (ax * Cylinder(r, y1 - y0))
    A = cyl(4, 0, 10) + cyl(4, 20, 30) + cyl(2, 0, 30)
    A = A + Pos(-22, 5, 1.5) * Box(44, 10, 3) + Pos(-22, 25, 1.5) * Box(44, 10, 3) + Pos(-28, 15, 1.5) * Box(32, 30, 3)
    B = cyl(4, 10.4, 19.6) + Pos(22, 15, 1.5) * Box(44, 9.2, 3) + Pos(28, 15, 1.5) * Box(32, 30, 3)
    B = B - cyl(2.4, 10.4, 19.6)
    return A, B
A, B = hinge()
save("t5a_hinge", None, Compound([A, B]))

# t6a funnel
with BuildPart() as f:
    Cone(5 + 2.24, 20 + 2.24, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))
    Cone(5, 20, 30, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
save("t6a_funnel", None, f.part)

# t6b elbow
import math
with BuildLine() as path:
    Line((0, 0, 0), (0, 0, 15))
    ThreePointArc((0, 0, 15), (30 - 30 * math.cos(math.pi / 4), 0, 15 + 30 * math.sin(math.pi / 4)), (30, 0, 45))
    Line((30, 0, 45), (45, 0, 45))
with BuildPart() as e:
    with BuildSketch(Plane(origin=(0, 0, 0), z_dir=(0, 0, 1))):
        Circle(10); Circle(8, mode=Mode.SUBTRACT)
    sweep(path=path.wire())
save("t6b_elbow", None, e.part)

# t7a bezel
with BuildPart() as bz:
    with BuildSketch(): RectangleRounded(120, 80, 6)
    extrude(amount=3)
    with BuildSketch(Plane.XY.offset(1)):
        with Locations((0, 4)): Rectangle(84, 44)
    extrude(amount=2, mode=Mode.SUBTRACT)
    with BuildSketch(): Rectangle(100, 60)
    extrude(amount=2, mode=Mode.SUBTRACT)
    with Locations((54, 34), (-54, 34), (54, -34), (-54, -34)): Hole(radius=2.25, depth=10)
save("t7a_bezel", None, bz.part)

# t7b edit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from edit_fixture import SOURCE_STEP, requested_edit
save("t7b_edit", None, requested_edit(import_step(SOURCE_STEP)))
