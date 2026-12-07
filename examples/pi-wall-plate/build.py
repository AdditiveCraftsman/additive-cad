"""Example: Raspberry Pi 3B wall plate, built from the README's example request.
Run from the repo root:  python -I examples/pi-wall-plate/build.py   (exit code 0 = all gates pass)
"""
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "additive-cad", "scripts"))
from build123d import *
from gates import assert_spec, analyze_printability
HERE = os.path.dirname(os.path.abspath(__file__))

# ---- Part 1: Raspberry Pi 3B wall plate (the README's own example request) ----
# Spec from the request: 3 mm plate, M2.5 standoffs 6 mm tall, 4 corner M3 wall holes.
W, D, T = 90.0, 66.0, 3.0
SO_H, SO_OD, SO_HOLE = 6.0, 6.0, 2.7       # standoff height above plate, OD, M2.5 clearance
M3 = 3.4
PI = [(x, y) for x in (-29, 29) for y in (-24.5, 24.5)]
WALL = [(x, y) for x in (-39, 39) for y in (-27, 27)]

plate = fillet(Box(W, D, T, align=(Align.CENTER, Align.CENTER, Align.MIN)).edges().filter_by(Axis.Z), radius=4)
body = plate
for x, y in PI:   # standoffs embedded 1.5 mm into the plate (rule: never face-to-face)
    body += Pos(x, y, T - 1.5) * Cylinder(SO_OD/2, SO_H + 1.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
for x, y in PI:   # cuts LAST, through everything
    body -= Pos(x, y, -1) * Cylinder(SO_HOLE/2, T + SO_H + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
for x, y in WALL:
    body -= Pos(x, y, -1) * Cylinder(M3/2, T + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
export_stl(body, os.path.join(HERE, "pi_plate.stl"), tolerance=0.02, angular_tolerance=0.1)
export_step(body, os.path.join(HERE, "pi_plate.step"))


# ---- Gates: spec written from the request above, checked against the exported mesh ----
stl = os.path.join(HERE, "pi_plate.stl")
ok_spec = assert_spec(stl, {"bbox": (90, 66, 9), "tol": 0.3,
    "holes": [{"d": 2.7, "axis": "Z", "count": 4, "at": PI},
              {"d": 3.4, "axis": "Z", "count": 4, "at": WALL}], "strict_holes": True})
ok_print = analyze_printability(stl)
sys.exit(0 if (ok_spec and ok_print) else 1)
