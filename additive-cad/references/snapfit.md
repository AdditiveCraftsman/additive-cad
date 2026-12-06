# Snap-Fit Lid & Enclosure Reference

Parametric generator for tool-free removable lids on rectangular enclosures.
Verified: generates single-body fused parts for 2-snap PLA and 4-snap PETG configs.

## Design Rules (FDM)

### Cantilever snap-fit geometry
| Parameter | Value | Why |
|-----------|-------|-----|
| Beam thickness | 1.2–1.6mm | 3–4 perimeters at 0.4mm nozzle |
| Beam length | 8–12mm | <6mm is too stiff, cracks instead of flexing |
| Deflection (lip depth) | 0.4–0.6mm PLA / 0.6–0.8mm PETG | PETG flexes further before yielding |
| Lip height | 1.0–1.5mm | The catching hook |
| Entry chamfer | 30–45° | Lets the lid press on without forcing |
| Clearance | 0.3mm per side | Between lid skirt and box inner wall |
| Min snap count | 2, opposite sides | Even retention; 4 for larger lids |

### Orientation — the rule that matters most
**Put the snap beams on the BOX, not the lid.** Printed upright, beams on the box wall
run vertically with zero overhang. Beams on the lid underside print as overhangs and
delaminate along layer lines — they snap off on first use.

Beams parallel to layer lines = strong. Perpendicular = breaks.

### Practical
- Add a thumb tab or pull notch near a snap point for release
- Test-print a single snap strip before committing to the full enclosure
- Avoid beams thicker than 2mm in PLA — they won't deflect, they'll fracture

---

## Generator

```python
from build123d import *
import trimesh

MATERIAL_DEFLECTION = {"PLA": 0.5, "PETG": 0.7, "ABS": 0.6, "ASA": 0.6}

def generate_snap_lid(box_w, box_d, box_h, wall=2.0, lid_t=2.0, clearance=0.3,
                      snap_count=2, beam_t=1.4, beam_l=10.0, beam_w=6.0,
                      lip_h=1.2, material="PLA"):
    """Returns (box_with_snaps, lid). Snap beams live on BOX walls (no overhang)."""
    if snap_count not in (2, 4):
        raise ValueError("snap_count must be 2 or 4")
    lip_d = MATERIAL_DEFLECTION.get(material, 0.5)
    if beam_t < 1.2 or beam_t > 2.0:
        raise ValueError(f"beam_t {beam_t} outside safe 1.2-2.0mm")
    if beam_l < 6.0:
        raise ValueError(f"beam_l {beam_l} too short (<6mm cracks instead of flexing)")
    inner_w, inner_d = box_w - 2*wall, box_d - 2*wall
    if beam_w > min(inner_w, inner_d) * 0.5:
        raise ValueError("beam_w too wide for box")

    # --- BOX with snap beams ---
    with BuildPart() as bp:
        Box(box_w, box_d, box_h)
        offset(amount=-wall, openings=bp.faces().sort_by(Axis.Z)[-1])
    box = bp.part

    # beam+lip as one solid, embedded 1.5mm into wall (per skill 2b)
    EMBED = 1.5
    def make_beam():
        b = Box(beam_w, beam_t + EMBED, beam_l)
        lip = Box(beam_w, beam_t + lip_d, lip_h)
        lip = Pos(0, (beam_t + EMBED)/2 - (beam_t + lip_d)/2, -beam_l/2 + lip_h/2) * lip
        return b + lip

    z = box_h/2 - beam_l/2 - 0.5
    positions = [(0, -inner_d/2 - beam_t/2 + EMBED/2, z, 0),
                 (0,  inner_d/2 + beam_t/2 - EMBED/2, z, 180)]
    if snap_count == 4:
        positions += [(-inner_w/2 - beam_t/2 + EMBED/2, 0, z, 90),
                      ( inner_w/2 + beam_t/2 - EMBED/2, 0, z, 270)]
    for x, y, zz, rot in positions:
        box = box + Pos(x, y, zz) * Rot(0, 0, rot) * make_beam()

    # --- LID with catch grooves ---
    with BuildPart() as lp:
        Box(box_w, box_d, lid_t)
        with BuildSketch(Plane.XY.offset(-lid_t/2)):
            Rectangle(inner_w - 2*clearance, inner_d - 2*clearance)
        extrude(amount=-(beam_l - lip_h))
    lid = lp.part
    for x, y, _, rot in positions:
        gy = y * 0.92
        groove = Box(beam_w + 2*clearance, beam_t + lip_d + clearance, lip_h + 2*clearance)
        lid = lid - Pos(x, gy, -lid_t/2 - (beam_l - lip_h) + lip_h/2) * Rot(0,0,rot) * groove
    return box, lid

if __name__ == "__main__":
    for mat, sc in [("PLA", 2), ("PETG", 4)]:
        box, lid = generate_snap_lid(60, 45, 30, material=mat, snap_count=sc)
        bp_, lp_ = f"/home/claude/snap_box_{mat}.stl", f"/home/claude/snap_lid_{mat}.stl"
        export_stl(box, bp_); export_stl(lid, lp_)
        for nm, p in [("box", bp_), ("lid", lp_)]:
            m = trimesh.load(p)
            real = [b for b in m.split(only_watertight=False) if b.volume > 1.0]
            print(f"{mat} sc={sc} {nm}: solids={len(box.solids() if nm=='box' else lid.solids())} "
                  f"real_bodies={len(real)} vol={m.volume:.0f} "
                  f"{'OK' if len(real)==1 else '** SPLIT **'}")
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

## Validation built in

The generator raises `ValueError` on geometrically unsafe input:
- `snap_count` not 2 or 4
- `beam_t` outside 1.2–2.0mm
- `beam_l` under 6mm
- `beam_w` more than half the box's shorter inner dimension

Beams are embedded 1.5mm into the wall per skill §2b, so unions fuse rather than merely
touching. Always still run the §5 body-connectivity gate on the exported STLs.
