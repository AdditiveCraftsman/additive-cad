# Snap-Fit Lid & Enclosure Reference

Parametric generator for tool-free removable lids on rectangular enclosures.
The template uses inward hooks on slotted box-wall beams. A hollow lid skirt receives the hooks in matching
pockets. Geometry checks cover the PLA/2 and PETG/4 defaults. Fit and durability depend on the printed parts.

## Design Rules (FDM)

### Cantilever snap-fit geometry
| Parameter | Value | Why |
|-----------|-------|-----|
| Beam thickness | 1.2–1.6mm | 3–4 perimeters at 0.4mm nozzle |
| Free beam length | 8–12 mm starting range | Shorter beams require more force for the same travel |
| Hook projection | 0.5 mm PLA / 0.7 mm PETG | Template defaults for coupon testing |
| Lip height | 1.0–1.5mm | The catching hook |
| Entry ramp | 60% of hook height | Cams the beam outward when the lid is inserted |
| Clearance | 0.3mm per side | Between lid skirt and box inner wall |
| Min snap count | 2, opposite sides | Even retention; 4 for larger lids |

### Orientation and release

The box prints upright. The entry ramp meets the descending skirt and cams the beam outward.
The steeper lower ramp engages the skirt on a straight lift. Keep the outside of each beam clear so it can deflect.
The returned lid is top-up for assembly. Turn it over in the slicer to print with the outside face on the bed.

Test-print a snap sample in the same orientation and material before committing to the full enclosure.
Use the actual print for insertion force, pull-off force and repeated-use checks.
[Cantilever snap design guide](https://formlabs.com/blog/designing-3d-printed-snap-fit-enclosures/)

---

## Generator

```python
from math import isfinite

from build123d import Box, BuildSketch, Plane, Polygon, Pos, Rot, extrude, export_stl

MATERIAL_DEFLECTION = {"PLA": 0.5, "PETG": 0.7, "ABS": 0.6, "ASA": 0.6}


def generate_snap_lid(box_w, box_d, box_h, wall=2.0, lid_t=2.0, clearance=0.3,
                      snap_count=2, beam_t=1.4, beam_l=10.0, beam_w=6.0,
                      lip_h=1.2, material="PLA"):
    """Return separate box and lid solids. All dimensions are in millimetres."""
    dimensions = (box_w, box_d, box_h, wall, lid_t, clearance, beam_t, beam_l, beam_w, lip_h)
    if not all(isfinite(value) and value > 0 for value in dimensions):
        raise ValueError("all dimensions must be finite and positive")
    if snap_count not in (2, 4):
        raise ValueError("snap_count must be 2 or 4")
    lip_d = MATERIAL_DEFLECTION.get(material.upper())
    if lip_d is None:
        raise ValueError(f"unsupported material: {material}")
    if not 1.2 <= beam_t <= min(2.0, wall) or beam_l < 6:
        raise ValueError("beam needs 1.2–2 mm thickness within the wall and at least 6 mm free length")
    if not clearance < lip_d < wall:
        raise ValueError("clearance must be below hook projection, with wall left behind the catch")

    inner_w, inner_d = box_w - 2 * wall, box_d - 2 * wall
    skirt_w, skirt_d = inner_w - 2 * clearance, inner_d - 2 * clearance
    slot_w = beam_w + 2 * clearance
    if min(skirt_w, skirt_d) <= 2 * wall or slot_w > min(skirt_w, skirt_d) / 2:
        raise ValueError("box interior is too small for the hollow skirt and snap slots")

    # Local Y points into the box. Local Z zero is the box rim or lid underside.
    positions = [(0, -inner_d / 2, 0), (0, inner_d / 2, 180)]
    if snap_count == 4:
        positions += [(-inner_w / 2, 0, -90), (inner_w / 2, 0, 90)]

    tip = -clearance
    root = tip - beam_l
    embed = min(wall, 1.5)
    if box_h + root - embed <= wall or beam_l <= lip_h:
        raise ValueError("box is too short for the free beam, root overlap and floor")

    # One profile forms the beam, entry ramp and steeper release ramp.
    # Plane.YZ sketch X is local Y, and sketch Y is local Z.
    with BuildSketch(Plane.YZ.offset(-beam_w / 2)) as profile:
        Polygon((-beam_t, root - embed), (0, root - embed), (0, tip - lip_h),
                (lip_d, tip - 0.75 * lip_h), (lip_d, tip - 0.6 * lip_h),
                (0, tip), (-beam_t, tip), align=None)
    beam = extrude(profile.sketch, amount=beam_w)
    slot = Pos(0, -wall / 2, (root + clearance) / 2) * Box(
        slot_w, wall + 2 * clearance, clearance - root)
    box = Box(box_w, box_d, box_h) - Pos(0, 0, wall) * Box(inner_w, inner_d, box_h)

    # A hollow skirt seats against the rim, with a relief pocket at each hook.
    underside = -lid_t / 2
    catch_depth = lip_h + 2 * clearance
    skirt_drop = catch_depth + wall
    skirt_embed = min(lid_t / 2, 1.5)
    skirt = Pos(0, 0, underside + (skirt_embed - skirt_drop) / 2) * Box(
        skirt_w, skirt_d, skirt_drop + skirt_embed)
    skirt -= Pos(0, 0, underside) * Box(skirt_w - 2 * wall, skirt_d - 2 * wall, 4 * skirt_drop)
    lid = Box(box_w, box_d, lid_t) + skirt
    recess = Pos(0, (lip_d + clearance) / 2, -catch_depth / 2) * Box(
        slot_w, lip_d + clearance, catch_depth)

    for x, y, angle in positions:
        orient = Rot(Z=angle)
        box_frame = Pos(x, y, box_h / 2) * orient
        box = (box - box_frame * slot) + box_frame * beam
        lid -= Pos(x, y, underside) * orient * recess
    return box, lid

if __name__ == "__main__":
    for mat, sc in [("PLA", 2), ("PETG", 4)]:
        box, lid = generate_snap_lid(60, 45, 30, material=mat, snap_count=sc)
        bp_, lp_ = f"/home/claude/snap_box_{mat}.stl", f"/home/claude/snap_lid_{mat}.stl"
        export_stl(box, bp_); export_stl(lid, lp_)
        for nm, p in [("box", bp_), ("lid", lp_)]:
            import sys
            sys.path.insert(0, "/mnt/skills/user/additive-cad/scripts")
            from gates import analyze_printability
            if not analyze_printability(p):
                raise ValueError(f"{mat} {nm} failed printability checks")
```

## Usage

```python
box, lid = generate_snap_lid(
    box_w=60, box_d=45, box_h=30,
    wall=2.0, lid_t=2.0, clearance=0.3,
    snap_count=2,          # 2 (opposite long sides) or 4 (all sides)
    material="PLA",        # PLA | PETG | ABS | ASA — sets deflection
)
export_stl(box, "box.stl"); export_step(box, "box.step")
export_stl(lid, "lid.stl"); export_step(lid, "lid.step")
# Then run analyze_printability() on BOTH — see skill §5
```

## Assembly and checks

Translate the returned lid by `(0, 0, (box_h + lid_t) / 2)` to seat its underside at the box rim.
The nominal radial engagement is the hook projection minus `clearance`. The open wall slots give the beams
side clearance and space behind them, and the hooks fit in pockets cut into the hollow skirt.

The generator checks that there is enough space for the beam roots, skirt and catches. Run the §5
body-connectivity gate on both exported STLs and check their intended print orientations in the slicer.
