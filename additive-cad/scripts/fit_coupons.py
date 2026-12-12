"""Fit-coupon generator: small prints that turn clearance GUESSES into MEASURED per-printer numbers.
Usage:  python fit_coupons.py OUTDIR            (writes STL+STEP per coupon + measurements_template.csv)
Needs calipers (0.01 mm). One set per printer x material x nozzle. Protocol: references/fit_coupons.md
"""
import sys, os, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build123d import *
from threads import make_external_thread, make_internal_thread

HOLE_D = [2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0]
PIN_D = [3.0, 4.0, 5.0, 6.0, 8.0, 10.0]
CLEAR = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
NUT_C = [0.2, 0.3, 0.4, 0.5, 0.6]
T = 3.0  # plate thickness


def _label(txt, x, y, z, size=3.0, depth=0.4):
    """Engraved text on a top face at z (cut later)."""
    with BuildPart() as p:
        with BuildSketch(Plane.XY.offset(z)):
            with Locations((x, y)):
                Text(txt, font_size=size)
        extrude(amount=-depth)
    return p.part


def _plate(w, h, t):
    with BuildPart() as p:
        Box(w, h, t, align=(Align.MIN, Align.MIN, Align.MIN))
    return p.part


def hole_ladder():
    """Plate with through holes of known nominal diameters. Measure actual hole ø (caliper inside jaws)."""
    pitch = 16.0
    w = pitch * len(HOLE_D) + 4
    plate = _plate(w, 22, T)
    for i, d in enumerate(HOLE_D):
        x = 2 + pitch * (i + 0.5)
        plate = plate - Pos(x, 8, 0) * Cylinder(d / 2, T * 3, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        plate = plate - _label(f"{d:g}", x - 3, 16, T)
    return plate


def pin_ladder():
    """Base with pins of known nominal diameters. Measure actual pin ø (caliper outside jaws)."""
    pitch = 16.0
    w = pitch * len(PIN_D) + 4
    part = _plate(w, 22, 2.0)
    for i, d in enumerate(PIN_D):
        x = 2 + pitch * (i + 0.5)
        part = part + Pos(x, 8, 2.0) * Cylinder(d / 2, 8, align=(Align.CENTER, Align.CENTER, Align.MIN))
        part = part - _label(f"{d:g}", x - 3, 17, 2.0)
    return part


def clearance_ladder():
    """Plate of holes (6 + c) and a separate 6.0 mm peg. Try the peg in each hole: tight/press/slip/loose."""
    pitch = 14.0
    w = pitch * len(CLEAR) + 4
    plate = _plate(w, 20, T)
    for i, c in enumerate(CLEAR):
        x = 2 + pitch * (i + 0.5)
        plate = plate - Pos(x, 8, 0) * Cylinder((6.0 + c) / 2, T * 3, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        plate = plate - _label(f"{c:g}", x - 3, 15, T, size=3.0)
    return plate


def peg():
    with BuildPart() as p:
        Cylinder(3.0, 14, align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations((0, 0, 14)):
            Cylinder(5, 3, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return p.part


def thread_set():
    """M6x1 stud (nominal) + nuts at several groove clearances. Find the loosest-free / tightest-smooth nut."""
    return make_external_thread(6.0, 1.0, 20, clearance=0.0)


def nut(c):
    return make_internal_thread(6.0, 1.0, 6, clearance=c, wall=3.0)


def slot_ladder():
    """Rect tab (10 x 3) and a plate with slots 10+c x 3+c."""
    pitch = 18.0
    cs = [0.1, 0.2, 0.3, 0.4, 0.5]
    w = pitch * len(cs) + 4
    plate = _plate(w, 20, T)
    for i, c in enumerate(cs):
        x = 2 + pitch * (i + 0.5)
        plate = plate - Pos(x, 8, 0) * Box(10 + c, 3 + c, T * 3)
        plate = plate - _label(f"{c:g}", x - 3, 15, T)
    return plate


def tab():
    return Box(10, 3, 10, align=(Align.CENTER, Align.CENTER, Align.MIN))


def build_all():
    parts = {
        "hole_ladder": hole_ladder(), "pin_ladder": pin_ladder(),
        "clearance_ladder": clearance_ladder(), "peg_6mm": peg(),
        "slot_ladder": slot_ladder(), "tab_10x3": tab(),
        "m6_stud": thread_set(),
    }
    for c in NUT_C:
        parts[f"m6_nut_c{c:g}"] = nut(c)
    return parts


def template_rows():
    rows = []
    for d in HOLE_D: rows.append(("hole", f"{d:g}", "measured_mm"))
    for d in PIN_D: rows.append(("pin", f"{d:g}", "measured_mm"))
    for c in CLEAR: rows.append(("peg_in_hole", f"{c:g}", "fit"))
    for c in [0.1, 0.2, 0.3, 0.4, 0.5]: rows.append(("tab_in_slot", f"{c:g}", "fit"))
    for c in NUT_C: rows.append(("m6_nut", f"{c:g}", "fit"))
    return rows


FITS = "no_fit | press | snug | slip | loose   (press=needs force, snug=hand push, slip=moves freely, loose=rattles; nut: no_fit|stiff|smooth|loose)"


def main(out):
    os.makedirs(out, exist_ok=True)
    parts = build_all()
    for name, shape in parts.items():
        export_stl(shape, os.path.join(out, name + ".stl"))
        export_step(shape, os.path.join(out, name + ".step"))
    with open(os.path.join(out, "measurements_template.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["kind", "nominal_or_clearance_mm", "type", "value", "notes"])
        for k, n, t in template_rows():
            w.writerow([k, n, t, "", ""])
        w.writerow([])
        w.writerow(["# printer:", "", "", "", ""])
        w.writerow(["# material:", "", "", "", ""])
        w.writerow(["# nozzle/layer:", "", "", "", ""])
        w.writerow(["# fit values: " + FITS, "", "", "", ""])
    print("wrote", len(parts), "coupons to", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fit_coupons_out")
