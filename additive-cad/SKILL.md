---
name: additive-cad
description: >
  Parametric 3D CAD engine for functional parts using build123d and trimesh. Generates STL/STEP files with printability analysis. Use for ANY task involving: designing 3D-printable parts, enclosures, cases, brackets, mounts, jigs, fixtures, standoffs, parametric models, mesh analysis/repair, filament estimation, board mounting (Pi, ESP32, Arduino, SKR), fastener holes (M2-M4, counterbores, heat-set inserts). Trigger on: "design", "model", "CAD", "enclosure", "case", "bracket", "mount", "3D print", "STL", "STEP", "parametric", or when user provides dimensions for a housing or mechanical part. Also trigger for iterating on previously generated parts. Do NOT use for slicer profiles, G-code, Marlin config, or Klipper — those belong to printer-specific skills.
---

# Additive CAD — Parametric 3D Design Skill

Design functional 3D-printable parts from natural language descriptions. Generate downloadable STL and STEP files. Analyze meshes for printability.

**Stack:** build123d 0.11-0.13 (parametric CAD) + trimesh (mesh analysis) + matplotlib (preview rendering)

---

## Quick Start — Every Part Generation Follows This Flow

```
1. INSTALL deps (if not already installed this session)
1b. WRITE THE SPEC from the user's request BEFORE building (size, hole count/diameter/position,
    depths). Do not derive it from the finished model. (references/spec_assert.md)
2. DESIGN the part using build123d
   - fillet primitives BEFORE booleans, cuts LAST (§2b)
   - embed sub-features >=1.5mm, never face-to-face (§2b)
3. EXPORT to STL + STEP (always both)
4. VERIFY connectivity — mesh body count is a HARD GATE (§5)
   Do not proceed to delivery if the part is disconnected.
4b. SPEC CHECK — assert_spec(stl, spec) from scripts/gates.py (usage: references/spec_assert.md). HARD GATE:
   a FAIL means the part is not what was asked for (missing/wrong holes, wrong size).
5. ANALYZE printability — import scripts/gates.py (§5); never re-implement inline
6. PREVIEW PNG for the user; open it yourself for curved/organic parts (numbers are gated by 4b)
7. PRESENT files. State every assumption you made for dimensions the request left open
   (e.g. "lip wall 1.2 mm assumed").
```

---

## 1. Installation

Axes: STL/world X right, Y away (plan view "top" = +Y), Z up; "toward the top" on a flat plate = +Y.

Run once per session. Check first with a quick import test.

```python
try:
    from build123d import *
    import trimesh
except ImportError:
    import subprocess
    subprocess.run(["pip", "install", "build123d>=0.11,<0.14", "trimesh>=4.12,<6", "numpy-stl",
                    "manifold3d", "fast-simplification", "embreex", "rtree",
                    "matplotlib", "--break-system-packages", "-q"])
```

**Running locally (Claude Code on your own PC):**
- Make a dedicated venv (`python -m venv .venv-cad`) and install the packages above into it; don't
  use the global Python. A venv stores its own path: if you move it, recreate it.
- Everything here works unchanged on build123d 0.11 through 0.13.
- **Name clash:** run scripts with `python -I` so a stray file in the script's folder (e.g. a scratch
  `bisect.py`) cannot replace a standard-library module.
- **Paths:** code below uses `/mnt/skills/user/additive-cad` (where claude.ai installs skills). In
  Claude Code the skill is usually at `~/.claude/skills/additive-cad` or `<project>/.claude/skills/additive-cad`;
  substitute that path.
- **Your printers:** copy `printers.example.json` to `printers.json` and list your build volumes;
  the bed-fit gate uses it.

---

## 2. build123d API Reference (v0.11-0.13)

Tested range: build123d 0.11-0.13, trimesh 4.12-5.1. Note: `add()` is deprecated in favor of `insert()` (0.12+); `Helix` must be created outside `BuildPart` (0.12+).

### Critical Gotchas — Read Before Every Build

| Gotcha | Wrong | Right |
|--------|-------|-------|
| Rounded rect radius=0 | `RectangleRounded(w,h,radius=0)` CRASH | `Rectangle(w,h)` |
| Shell / hollow | `shell(...)` NameError | `offset(amount=-wall, openings=face)` |
| Validity check | `part.is_valid()` TypeError | `part.is_valid` (property) |
| Slot dimensions | `SlotOverall(width=4, height=20)` ValueError | width must be > height |
| SVG export | `export_svg(part)` ImportError | `ExportSVG()` class-based |
| DXF export | `export_dxf(sk)` ImportError | `ExportDXF()` class-based |
| 3MF export | `export_3mf(part)` ImportError | `Mesher()` class-based |
| Fillet too large | radius >= half edge → crash | No max_fillet() in 0.11 |
| **Fillet AFTER boolean** | `body = (a+b); fillet(body.edges())` → `ChFi3d_Builder:only 2 faces` or `BRep_API: command not done` | Fillet each primitive BEFORE combining. See §2b |
| **Sliver artifacts** | Filleted unions export 5–9 phantom near-zero-volume bodies in STL | Filter by `volume > 1.0` after `mesh.split()`. See §2b |
| **Extrude direction on a face** | Sketch on the BOTTOM face, `extrude(amount=-5)` goes INTO the part: posts fill holes and stick out the top | `amount` > 0 follows the face normal (down for a bottom face). Check the bbox |
| **Cut before add** | `Hole(...)` then `extrude()` posts through it: the posts refill the hole, no error | Add all solids first, cut holes LAST, through everything (`depth` > part height) |
| **BuildLine on a plane** | On build123d 0.13, `BuildLine(Plane.XZ)` with 2D tuples still produced a path in the XY plane (end at z=0) and `sweep` then raised `Null TopoDS_Shape` (0.11 honors the plane) | Use 3D points: `Line((0,0,0),(0,0,15))`, `ThreePointArc(p0, p_mid, p1)` |
| **Scratch file names** | A helper named `inspect.py`, `bisect.py` etc. shadows the stdlib and breaks the build123d import | Name scratch files `build_<part>.py`; keep `python -I` for anything that reads untrusted files |
| **Tangent contact** | Feature whose edge just touches a wall (post dia 5 centered 2.5 from the wall) exports a NON-WATERTIGHT mesh; `is_valid` and `solids()` don't notice | Overlap: shift >=0.05 mm, or keep the stated center and union a bridge rectangle from the feature into the wall (verified watertight) |
| `is_valid` false confidence | Returns True on compounds AND on sliver-laden meshes | Never rely on it alone — run the §5 mesh-level body check |

### Primitives

```python
from build123d import *
Box(width, depth, height)
Cylinder(radius, height)
Sphere(radius)
Cone(bottom_radius, top_radius, height)
Torus(major_radius, minor_radius)
Wedge(xsize, ysize, zsize, xmin, xmax, zmin, zmax)
```

### Booleans

```python
result = part_a + part_b    # union
result = part_a - part_b    # subtract
result = part_a & part_b    # intersect
```

### Positioning

```python
Pos(x, y, z) * part        # translate
Rot(rx, ry, rz) * part     # rotate (degrees)
```

### BuildPart Context

```python
with BuildPart() as p:
    Box(80, 60, 10)
    top = p.faces().sort_by(Axis.Z)[-1]
    offset(amount=-2, openings=top)       # hollow
    with Locations((x1,y1), (x2,y2)):
        Hole(radius=r, depth=d)
        CounterBoreHole(radius, cb_radius, cb_depth, depth)
        CounterSinkHole(radius, cs_radius, depth)
result = p.part
```

### 2D Sketches → 3D

```python
with BuildPart() as p:
    with BuildSketch():
        Rectangle(20, 10)                # or Circle(r), Text("X", font_size=12)
    extrude(amount=5)

# Custom profile
with BuildSketch():
    with BuildLine():
        Line((0,0), (30,0))
        Line((30,0), (30,10))
        Line((30,10), (0,0))
    make_face()
extrude(amount=15)

# Spline
with BuildLine():
    Spline((0,0), (10,15), (20,5), (30,0))
```

### Operations

```python
extrude(amount=h)
revolve(axis=Axis.Z)
sweep(path=helix_or_edge)
loft()                                   # between stacked sketches
fillet(edges, radius=r)
chamfer(edges, length=l)
offset(amount=-t, openings=face)         # shell/hollow
mirror(about=Plane.YZ)
split(part, bisect_by=Plane.XY)
```

### Patterns

```python
with Locations((x1,y1), (x2,y2)):       # explicit
with GridLocations(xs, ys, xc, yc):     # grid
with PolarLocations(radius, count):      # circular
```

### Text

```python
with BuildSketch(face):
    Text("LABEL", font_size=10, align=(Align.CENTER, Align.CENTER))
extrude(amount=1)     # emboss
extrude(amount=-0.5)  # deboss
```

### Export (always STL + STEP)

```python
export_stl(part, path)
export_step(part, path)
export_gltf(part, path)           # for 3D preview
export_brep(part, path)
# Class-based (0.11):
ExportSVG().add_shape(part).write(path)    # 2D projection (add_shape returns None — chain won't work, call separately)
# Correct:
svg = ExportSVG(); svg.add_shape(part); svg.write(path)
dxf = ExportDXF(); dxf.add_shape(sketch); dxf.write(path)
m = Mesher(); m.add_shape(part); m.write(path)   # 3MF
```

### Import

```python
from build123d import import_step, import_stl
part = import_step("file.step")   # Compound — full boolean/modify support
face = import_stl("file.stl")    # Face — limited; use trimesh for STL work
```

### Editing an existing part (STEP in, STEP out)

Edit, don't rebuild: `part = import_step("in.step")` (a Solid or Compound), read it first with
`list_holes("in.stl")` (export it to STL for the reading), then apply only the requested cuts/fills and
re-run the gates. Write the spec from the request (new hole sizes) plus "everything else unchanged"
(`bbox`, and a `volume` range computed from the request arithmetic).

### Assemblies

```python
assembly = Compound(children=[part_a, Pos(0,25,0)*part_b])
export_step(assembly, "assembly.step")
export_stl(part_a, "a.stl")      # individual STLs for printing
export_stl(part_b, "b.stl")
```

---

---

## 2b. Fillet Ordering & Fusion Verification

**This section exists because a delivered part shipped with physically disconnected
mounting tabs that passed every check in place at the time. Do not skip it.**

### Problem 1 — Fillet crashes after boolean ops

Filleting AFTER union/subtract fails on real multi-feature parts with
`ChFi3d_Builder:only 2 faces` or `BRep_API: command not done`. Causes:

- Coplanar/tangent seams where a sub-feature meets the main body create degenerate
  topology OCCT's fillet builder can't blend across.
- Naive edge filters (`length > N`) sweep in cavity rims and internal edges alongside
  the intended outer edges, producing self-intersecting fillets.

**Fix — fillet clean primitives first, union second, cuts last:**

```python
# WRONG — fillet after assembly
body = outer_box - inner_cavity
body = body + tab
body = fillet(body.edges(), radius=1.0)      # <-- likely to fail

# RIGHT — fillet while each solid is still simple
outer = fillet(Box(w, d, h).edges(), radius=1.0)
tab   = fillet(Box(tw, tt, th).edges(), radius=0.6)   # own, smaller radius
tab   = Pos(x, y, z) * tab
body  = outer + tab                                    # union AFTER fillets
body  = body - inner_cavity - holes - slots            # ALL cuts last
```

**Radius selection:** scale the radius to the thinnest dimension of the *specific solid
being filleted*, not the overall part. A 3mm tab wants ~0.5–0.6mm; a 15mm body wants
1.0mm+. One global radius across both is a common `command not done` trigger.

**If it still fails:** halve the radius, retry once. If it fails again, skip the fillet
on that sub-feature. Cosmetic fillets are not worth blocking delivery.

### Problem 2 — Sub-features that touch but don't fuse

Filleting a sub-feature rounds its mating face, which can prevent true volumetric
overlap with the body. A union of merely-touching solids can yield geometry that looks
correct in OCCT but exports as disconnected pieces.

**Rules — all four are mandatory when adding tabs, bosses, or mounts:**

1. **Embed sub-features ≥1.5mm into the main body** before union. Never place them
   face-to-face with zero overlap.
2. **Do not fillet the mating face.** Fillet only the exposed edges of the sub-feature.
3. **Assert `len(part.solids()) == 1`** after every union. Cheap, but see the caveat below.
4. **Run the mesh-level body check on the exported STL** (§5). This is the check that
   actually catches the failure.

### Caveat — what each check is worth

Verified empirically in this environment:

| Check | Catches disconnection? | Notes |
|-------|----------------------|-------|
| `part.is_valid` | **No** | Returns True on compounds and on sliver-laden meshes |
| `len(part.solids()) == 1` | **Not reliably** | Returned 1 even on touching-only filleted unions in minimal tests |
| STL `split()` + volume filter | **Yes** | The check that found the original bug — treat as authoritative |

Run all three. Only the third is trusted.

### Sliver artifacts — expected, must be filtered

Every filleted union produces phantom near-zero-volume bodies from mesh tessellation.
Measured: a plain union exports 1 body; the same union with filleted parts exports
**5–9 bodies**, of which only 1 has real volume.

Always filter by volume before counting:

```python
bodies = mesh.split(only_watertight=False)
real = [b for b in bodies if b.volume > 1.0]     # discard slivers
assert len(real) == 1, f"PART IS DISCONNECTED — {len(real)} separate bodies"
```

Raw `len(bodies)` is meaningless on filleted parts. Never assert on it directly.

## 3. Thread Generation

Read `references/threads.md` for parameterized M2-M4 thread templates.

**FDM priority order (recommend in this order):**
1. Heat-set inserts (best for repeated assembly)
2. Nut traps (hex pocket captures a nut)
3. Self-tapping into undersized holes
4. Printed threads (only if explicitly requested — work best M6+)

---

## 4. Hardware Reference

Read `references/hardware.md` for board dimensions, mounting holes, fasteners, FDM rules, printer beds.

**Always consult when designing enclosures, mounts, or parts with fastener features.**

---

## 5. Printability Analysis

Run after EVERY part. Not optional. **Check 1 is a hard gate — if it fails, do not
deliver the file.**

```python
import sys; sys.path.insert(0, "/mnt/skills/user/additive-cad/scripts")
from gates import analyze_printability, assert_spec
ok = analyze_printability("part.stl")            # multi-body: expect_bodies=2
```

Or from a shell: `python /mnt/skills/user/additive-cad/scripts/gates.py part.stl`
(exit code 0 = pass). The code lives in `scripts/gates.py`: import it, do NOT re-implement
the checks inline and do NOT copy them out of markdown.

Checks, in order: (1) body connectivity, hard gate, volume-filtered; (2) watertight, hard gate;
(3) bed fit against the printers in `printers.json` (else `printers.example.json`); (4) overhangs >45 deg, excluding the
bed-contact face; (5) volume and PLA filament estimate; (6) sampled wall thickness (advisory;
meaningless for solid blocks).

For multi-body parts (a lid + box exported together), pass `expect_bodies=2` etc.
Never disable the check — adjust the expectation.

---

## 6. Preview Rendering

Always render a matplotlib PNG preview and show inline via `view`.

```python
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import trimesh, numpy as np

def render_preview(stl_path, png_path, title=None):
    mesh = trimesh.load(stl_path)
    fig = plt.figure(figsize=(10,8))
    ax = fig.add_subplot(111, projection='3d')
    tris = mesh.triangles
    if len(tris)>5000:
        tris = tris[np.random.choice(len(tris),5000,replace=False)]
    ax.add_collection3d(Poly3DCollection(tris, alpha=0.7,
        facecolor='steelblue', edgecolor='#444', linewidth=0.05))
    c, s = mesh.centroid, max(mesh.extents)*0.6
    ax.set_xlim(c[0]-s,c[0]+s); ax.set_ylim(c[1]-s,c[1]+s); ax.set_zlim(c[2]-s,c[2]+s)
    ax.set_xlabel('X'); ax.set_ylabel('Y'); ax.set_zlabel('Z')
    ax.view_init(30,45)
    ax.set_title(title or f'{len(mesh.faces)} faces, {mesh.volume:.0f}mm³')
    plt.tight_layout(); plt.savefig(png_path, dpi=150, bbox_inches='tight'); plt.close()
```

### Interactive 3D Viewer (React Artifact)

Read `references/viewer_template.md` for the full component and multi-part pattern.

**Do NOT use GLTFLoader / GLB export.** `import("three/examples/jsm/loaders/GLTFLoader.js")`
silently fails in the artifact sandbox — grid and axes render, camera orbit works, but the
model never appears and **no error is thrown**. This cost real debugging time before the
cause was found. Separately, `build123d.export_gltf()` produces degenerate near-empty GLB
files (~241 bytes) on some parts — a second, independent reason to avoid the GLB path.

**Use raw `THREE.BufferGeometry`** — decode indexed vertex/face data from base64, no
GLTF/GLB pipeline at all:

```python
import trimesh, fast_simplification, numpy as np, base64

def mesh_to_indexed_b64(stl_path, target_reduction=0.95, agg=10):
    mesh = trimesh.load(stl_path)
    # Drop fillet-tessellation slivers, keep only real geometry (see §2b/§5)
    bodies = mesh.split(only_watertight=False)
    real = [b for b in bodies if b.volume > 1.0]
    if real:
        mesh = real[0] if len(real) == 1 else trimesh.util.concatenate(real)

    if len(mesh.faces) > 1000:
        v, f = fast_simplification.simplify(
            mesh.vertices.astype(np.float32), mesh.faces.astype(np.int32),
            target_reduction=target_reduction, agg=agg)
        mesh = trimesh.Trimesh(vertices=v, faces=f)

    verts = mesh.vertices.astype(np.float32)
    faces = mesh.faces.astype(np.uint16 if mesh.faces.max() < 65536 else np.uint32)
    return {
        "v":  base64.b64encode(verts.tobytes()).decode(),
        "f":  base64.b64encode(faces.tobytes()).decode(),
        "ft": "u16" if faces.dtype == np.uint16 else "u32",
    }
```

**Key constraints:**
- Indexed geometry (`setIndex()`) is ~5–6x smaller than flat per-face vertices.
  Measured: 685KB flat vs 114KB indexed on the same part. Always index.
- Always call `geo.computeVertexNormals()` after setting position, or the model
  renders solid black.
- `fast_simplification` floors around 20–25% of original face count on fillet-heavy
  meshes regardless of `target_reduction`. Expected — don't loop trying to force lower.
- Max total embedding: ~200KB base64 across all parts in one viewer.
- THREE.OrbitControls NOT available in r128 — use manual mouse/touch orbit.
- THREE.CapsuleGeometry NOT available (r142+) — use Cylinder+Sphere.
- Touch events required for the mobile Claude app.
- Multi-part: keyed `MESHES` object + `useState` active key + tab buttons.

---

## 7. FDM Design Rules (Quick Ref)

| Rule | Value |
|------|-------|
| Nozzle | 0.4mm |
| Min wall (2-line) | 0.8mm |
| Recommended wall | 1.2mm |
| Structural wall | 1.6mm |
| Press fit clearance | 0.1mm/side |
| Slip fit clearance | 0.3mm/side |
| Lid clearance | 0.3mm/side |
| Max bridge | 10mm |
| Safe overhang | 45° from vertical |
| Min practical hole | 2.0mm diameter |
| Hole compensation | OFF by default: model the nominal size the user gave. Offer +0.1mm radius once in the reply; apply only if asked |
| Print-in-place gap | 0.3-0.5mm in EVERY direction (radial AND axial, incl. around knuckle ends); gate it with `min_gap` |
| Wall on a taper/cone | State whether 2 mm is horizontal or perpendicular to the surface; default perpendicular, say so |
| Roof over a recess/window | Bridges over the bed side are fine up to the Max bridge value; check the span |
| Clearances | Defaults here are unmeasured guesses. If the user has a fit profile (references/fit_coupons.md) use it and say so; else say they are unmeasured |
| Emboss min height | 0.6mm |
| Deboss min depth | 0.4mm |

---

## 7b. Snap-Fit Lids & Enclosures

For enclosures needing a tool-free removable lid, use the parametric generator in
`references/snapfit.md` rather than designing from scratch.

**Core FDM rules (full detail + generator in the reference file):**
- Beam thickness 1.2–1.6mm (3–4 perimeters)
- Beam length 8–12mm — shorter is stiffer and cracks instead of flexing
- Deflection 0.4–0.6mm PLA, 0.6–0.8mm PETG
- Lip height 1.0–1.5mm, entry chamfer 30–45°
- Clearance 0.3mm per side
- **Snap beams belong on the BOX walls, not the lid** — they print vertically with
  no overhang when the box is printed upright
- Minimum 2 snaps on opposite sides; add a thumb tab for release
- Always test-print a single snap strip before committing to the full enclosure

---

## References

| File | When to read |
|------|-------------|
| `references/hardware.md` | Every enclosure/mount/bracket/fastener design |
| `references/threads.md` | Thread, nut trap, or heat-set insert requests |
| `references/spec_assert.md` | EVERY part: write the spec before building, run assert_spec after export |
| `references/fit_coupons.md` | Press/slip fits, hinges, threads, or when the user has calipers and wants measured (not guessed) clearances |
| `references/snapfit.md` | Snap-fit lids, tool-free enclosures, cantilever clips |
| `references/viewer_template.md` | Interactive 3D viewer artifact |
