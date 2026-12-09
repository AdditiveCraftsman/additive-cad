"""Reference solutions for tiers 4-7, used ONLY to validate the specs/graders (a spec that rejects a correct part is a spec bug)."""
import sys, re, pathlib, os
from build123d import *
out = pathlib.Path(sys.argv[1]); 
def save(case, name, part):
    d = out / case; d.mkdir(parents=True, exist_ok=True)
    stem = case if name is None else f"{case}_{name}"
    export_stl(part, str(d / f"{stem}.stl")); export_step(part, str(d / f"{stem}.step"))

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
