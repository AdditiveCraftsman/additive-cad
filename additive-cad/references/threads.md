# Thread Generation Reference

## FDM Thread Guidance

**Printed threads work best at M6 and above on FDM.** For M2–M4:

1. **Heat-set inserts** — best for repeated assembly (see pocket dimensions in hardware.md)
2. **Nut traps** — hex pocket captures a standard nut (see trap dimensions in hardware.md)
3. **Self-tapping** — undersized hole, screw cuts its own thread
4. **Printed threads** — only if explicitly requested; expect loose tolerances

When printed threads ARE requested, use the helical sweep templates below.

---

## Dimensions used by the internal-thread template

| Size | Major Ø | Pitch | Minor Ø (internal) | Radial depth |
|------|---------|-------|---------------|-------------|
| M2   | 2.0mm   | 0.4mm | 1.567mm       | 0.217mm     |
| M2.5 | 2.5mm   | 0.45mm| 2.013mm       | 0.244mm     |
| M3   | 3.0mm   | 0.5mm | 2.459mm       | 0.271mm     |
| M4   | 4.0mm   | 0.7mm | 3.242mm       | 0.379mm     |
| M5   | 5.0mm   | 0.8mm | 4.134mm       | 0.433mm     |
| M6   | 6.0mm   | 1.0mm | 4.917mm       | 0.541mm     |
| M8   | 8.0mm   | 1.25mm| 6.647mm       | 0.677mm     |

---

The M6 × 1 external template has a 4.7732 mm root diameter. The 4.9175 mm internal bore comes from a separate formula. These template dimensions carry no thread-class certification.

## Thread Templates (verified)

The thread gate measures radial profiles at 32 azimuths and eight axial levels per pitch within the
working span. The first angular harmonic must have amplitude of at least 0.06 times pitch and its phase
must follow the specified right-hand lead within an 18° peak-to-peak error. This rejects unthreaded
steps, concentric rings and inconsistent lead before collision testing. It is a sampled mesh check.

The M6 × 1 template is checked with `check_thread_mating` from `scripts/gates.py`. It aligns the
exported vertical axes using the XY bounds, searches starting azimuths at 15° intervals, then keeps a
single phase and a right-hand lead of one pitch per turn. The nut travels from first contact to the
stud base, with no more than 30° between samples. Each sampled pose must stay within 0.01 mm³
of mesh overlap. This is a geometric check on the exported meshes. It can miss interference between
samples and does not measure printed fit or turning force.

Rules baked into the code (each one caused a real failure):
- `Helix` must be built OUTSIDE `BuildPart` (0.12+ raises RuntimeError inside it).
- Profile plane needs explicit `x_dir=(1,0,0)` (radial) so the trapezoid sits on the radius.
- `sweep(..., is_frenet=True)`.
- Profile is embedded 25% of its depth into the core so the union fuses (no slivers).
- External thread: helix stops 1 pitch short of each end (`length - 2*pitch`) so the thread runs out inside the body.
- Internal thread: the groove must exit through BOTH faces (build 2 pitches longer each end, then trim with `&`). A groove that stops short leaves unthreaded end rings that block the bolt (a screw-in test found 4 mm3 of interference at every rotation).
- ISO radii: external minor = D/2 - 0.6134P; internal minor = (D - 1.0825P)/2.
- **Splitting clearance for a printed stud and nut:** add the stud's diametral reduction and the nut's diametral enlargement to get the total. For the M6 × 1 reference use `clearance=0` on the stud and `clearance=0.4` on the nut. The evaluation checks the sampled crest-to-groove diameter difference against 0.40 ± 0.05 mm.
- `clearance` is diametral: external tip shrinks, internal groove grows. Start at 0.3-0.4 for FDM.

```python
import os, sys; sys.path.insert(0, os.path.join(os.environ["ADDITIVE_CAD_ROOT"], "scripts"))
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

Match the insert model on the packaging. The cutter uses the installation bore diameter d3 and the
minimum blind depth of insert length plus 1 mm from the Ruthex drawing. Check the same drawing's minimum
wall thickness and leave a floor below a blind pocket. The cutter is centred at Z = 0. To put its opening on
a top face, place the cutter centre half its depth below that face. [Ruthex RX-series datasheet, page 1](https://www.igo3d.com/mediafiles/Sonstiges/Ruthex/ruthex_Datenblatt_RX-Serie.pdf#page=1)

```python
def make_insert_pocket(screw_size="M3", style="ruthex"):
    """Return a centred blind-pocket cutter for the selected Ruthex insert."""
    # Ruthex model, installation bore d3, insert length L (in mm).
    inserts = {
        ("M2", "ruthex"): ("RX-M2x4", 3.2, 4.0),
        ("M2.5", "ruthex"): ("RX-M2.5x5.7", 4.0, 5.7),
        ("M3", "ruthex"): ("RX-M3x5.7", 4.0, 5.7),
        ("M3", "ruthex_short"): ("RX-M3Sx4.0", 4.0, 4.0),
        ("M3", "voron"): ("RX-M3x5x4", 4.4, 4.0),
        ("M4", "ruthex"): ("RX-M4x8.1", 5.6, 8.1),
        ("M4", "ruthex_short"): ("RX-M4Sx4.0", 5.6, 4.0),
    }
    key = (screw_size, style)
    if key not in inserts:
        choices = ", ".join(model for model, _, _ in inserts.values())
        raise ValueError(f"unsupported insert {screw_size!r} / {style!r}. Supported models: {choices}")
    _, bore, length = inserts[key]
    with BuildPart() as pocket:
        Cylinder(radius=bore / 2, height=length + 1, align=(Align.CENTER, Align.CENTER, Align.CENTER))
    return pocket.part
```

Use `make_insert_pocket("M4", "ruthex_short")` for the 4.0 mm short insert. The `"voron"` style selects the
listed Ruthex M3 model. For another vendor or variant, use its own installation drawing. Printed bore size
and insert fit depend on the printer and material.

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
