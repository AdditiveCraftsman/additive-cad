# Thread Generation Reference

## FDM Thread Guidance

**Printed threads work best at M6 and above on FDM.** For M2–M4:

1. **Heat-set inserts** — best for repeated assembly (see pocket dimensions in hardware.md)
2. **Nut traps** — hex pocket captures a standard nut (see trap dimensions in hardware.md)
3. **Self-tapping** — undersized hole, screw cuts its own thread
4. **Printed threads** — only if explicitly requested; expect loose tolerances

When printed threads ARE requested, use the helical sweep templates below.

---

## Metric Thread Specifications (ISO 261)

| Size | Major Ø | Pitch | Minor Ø (ext) | Thread depth |
|------|---------|-------|---------------|-------------|
| M2   | 2.0mm   | 0.4mm | 1.567mm       | 0.217mm     |
| M2.5 | 2.5mm   | 0.45mm| 2.013mm       | 0.244mm     |
| M3   | 3.0mm   | 0.5mm | 2.459mm       | 0.271mm     |
| M4   | 4.0mm   | 0.7mm | 3.242mm       | 0.379mm     |
| M5   | 5.0mm   | 0.8mm | 4.134mm       | 0.433mm     |
| M6   | 6.0mm   | 1.0mm | 4.917mm       | 0.541mm     |
| M8   | 8.0mm   | 1.25mm| 6.647mm       | 0.677mm     |

---

## Thread Templates (verified)

Verified on build123d 0.11 and 0.13 (dimensions, volume, single watertight body, and a
coaxial mating test: clearance pair = 0.00 mm3 interference, oversize control = collision).
Do NOT trust `volume > 0` as a check for threads; the previous templates passed it while
being geometrically wrong.

Rules baked into the code (each one caused a real failure):
- `Helix` must be built OUTSIDE `BuildPart` (0.12+ raises RuntimeError inside it).
- Profile plane needs explicit `x_dir=(1,0,0)` (radial) so the trapezoid sits on the radius.
- `sweep(..., is_frenet=True)`.
- Profile is embedded 25% of its depth into the core so the union fuses (no slivers).
- External thread: helix stops 1 pitch short of each end (`length - 2*pitch`) so the thread runs out inside the body.
- Internal thread: the groove must exit through BOTH faces (build 2 pitches longer each end, then trim with `&`). A groove that stops short leaves unthreaded end rings that block the bolt (a screw-in test found 4 mm3 of interference at every rotation).
- ISO radii: external minor = D/2 - 0.6134P; internal minor = (D - 1.0825P)/2.
- **Splitting clearance for a printed bolt+nut pair:** keep the bolt at nominal (`clearance=0`, so it also fits metal hardware) and put the whole 0.3-0.5 mm on the nut (`clearance=0.4`). Say which split you used. Verified by a screw-in test (nut turned and advanced one pitch per revolution): 0 mm3 interference.
- `clearance` is diametral: external tip shrinks, internal groove grows. Start at 0.3-0.4 for FDM.

```python
import sys; sys.path.insert(0, "/mnt/skills/user/additive-cad/scripts")
from build123d import *
from threads import make_external_thread, make_internal_thread   # code lives in scripts/threads.py

# M6x1 stud 20 long (nominal), and a nut 8 long with 0.4 mm FDM clearance on the groove
export_stl(make_external_thread(6.0, 1.0, 20), "m6_stud.stl")
export_stl(make_internal_thread(6.0, 1.0, 8, clearance=0.4, wall=3.0), "m6_nut.stl")   # wall=3 -> 12 mm OD
```

Signatures: `make_external_thread(major_d, pitch, length, clearance=0.0)` and
`make_internal_thread(major_d, pitch, length, clearance=0.0, wall=2.0)`. Do not copy the code out;
import it so fixes reach every part.

After building, always check: bbox diameter ~ major_d, length ~ length, and
one material body in the exported STL using `analyze_printability` (SKILL.md §5).

---

## Nut Trap Template

Hex pocket that captures a standard nut. More reliable than printed threads on FDM.

```python
def make_nut_trap(screw_size="M3", depth=None):
    """
    Create a hex nut trap pocket.
    Returns a Part to boolean-subtract from your design.
    
    screw_size: "M2", "M2.5", "M3", "M4"
    depth: trap depth (defaults to nut height + 0.1mm)
    """
    NUT_SPECS = {
        "M2":   {"af": 4.0,  "height": 1.6},
        "M2.5": {"af": 5.0,  "height": 2.0},
        "M3":   {"af": 5.5,  "height": 2.4},
        "M4":   {"af": 7.0,  "height": 3.2},
    }
    spec = NUT_SPECS[screw_size]
    af = spec["af"] + 0.5      # across-flats + clearance
    trap_depth = depth or (spec["height"] + 0.1)
    
    # Hex profile
    with BuildPart() as trap:
        with BuildSketch():
            RegularPolygon(radius=af / (3**0.5), side_count=6)  # circumradius from AF
        extrude(amount=trap_depth)
    
    return trap.part

# Usage: subtract from your part
# my_part = my_part - Pos(x, y, z) * make_nut_trap("M3")
```

---

## Heat-Set Insert Pocket Template

```python
def make_insert_pocket(screw_size="M3", style="ruthex"):
    """
    Create a heat-set insert pocket.
    Returns a Part to boolean-subtract from your design.
    
    style: "ruthex" (standard) or "voron" (wider)
    """
    INSERT_SPECS = {
        "M2":   {"ruthex_d": 3.2, "depth": 3.5},
        "M2.5": {"ruthex_d": 3.6, "depth": 4.0},
        "M3":   {"ruthex_d": 4.0, "voron_d": 4.7, "depth": 5.8},
        "M4":   {"ruthex_d": 5.6, "depth": 6.5},
    }
    spec = INSERT_SPECS[screw_size]
    d = spec.get(f"{style}_d", spec["ruthex_d"])
    
    with BuildPart() as pocket:
        Cylinder(radius=d/2, height=spec["depth"])
    
    return pocket.part
```

---

## Captive Nut Slot Template

A slot that allows a nut to slide in from the side — useful when the nut trap can't be accessed from above.

```python
def make_captive_nut_slot(screw_size="M3", slot_length=10):
    """
    Hex pocket with a slot extension for sliding a nut in.
    """
    NUT_SPECS = {
        "M3": {"af": 5.5, "height": 2.4},
        "M4": {"af": 7.0, "height": 3.2},
    }
    spec = NUT_SPECS[screw_size]
    af = spec["af"] + 0.5
    depth = spec["height"] + 0.2
    
    with BuildPart() as slot:
        # Hex pocket
        with BuildSketch():
            RegularPolygon(radius=af / (3**0.5), side_count=6)
        extrude(amount=depth)
        # Slide-in slot
        with BuildSketch():
            with Locations((slot_length/2, 0)):
                Rectangle(slot_length, af)
        extrude(amount=depth)
    
    return slot.part
```
