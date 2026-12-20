# Spec Assertion Reference

`analyze_printability` (SKILL.md §5) answers "can this be printed?". It cannot answer "is this the
part that was asked for?". A part can be watertight, one body, and fit the bed while a hole is
missing, the wrong size, or in the wrong place. `assert_spec` (in `scripts/gates.py`) closes that gap.

**Rule: write the spec from the user's request BEFORE building the part**, then run it on the
exported STL. Never derive the spec from the model's own output, or the check only confirms
what was built. A FAIL blocks delivery, like the body-count gate.

Unknown fields, malformed coordinates and invalid tolerances fail the spec before geometry grading.

## Usage

```python
import os, sys; sys.path.insert(0, os.path.join(os.environ["ADDITIVE_CAD_ROOT"], "scripts"))
from gates import assert_spec
P = [(29, 24.5), (-29, 24.5), (29, -24.5), (-29, -24.5)]
ok = assert_spec("pi_mount.stl", {
    "bbox": (65, 56, 8), "tol": 0.3,                  # overall size, STL axes
    "volume": (9000, 12000),                          # optional mm^3 sanity range
    "bodies": 1, "watertight": True,                  # defaults
    "holes": [
        {"d": 2.8, "axis": "Z", "count": 4, "at": P},                 # through holes
        {"d": 3.2, "axis": "X", "through": False, "depth": 4,         # blind hole, 4 deep
         "at": [(4, 2)], "origin": "bbox_min"},                     # positions from bbox min
    ],
    "strict_holes": True,                             # reject unlisted circular through-holes on X, Y and Z
})
```

- Hole `at` coordinates are in the plane perpendicular to `axis`: Z -> (x, y), X -> (y, z), Y -> (z, x).
- Every `at` position must match a distinct detected bore across all entries for that axis. When there are
  overlapping tolerances, the gate finds an assignment across the whole axis.
- An explicit `count` requires exactly that many bores matching the entry's diameter, depth and opening filters
  on the axis. If fewer positions are listed than the count, the remaining bores may be anywhere on that axis.
  A position-only requirement needs at least one position. Use an explicit count of zero to require absence.
- `strict_holes: True` scans X, Y and Z, including with an empty or omitted hole list. Every detected circular
  through-hole must be assigned to a requirement. Specify blind pockets explicitly when they matter to the design.
- `through: True` requires both ends to open. A bore through one wall into a cavity counts as through.
  `through: False` requires exactly one open end. Use `through: None` in Python (`null` in JSON) when the
  opening type may be either. Existing specs that used `False` as a wildcard need this substitution.
- `open: "+"` or `"-"` requires a single opening on the specified side. Omitting `through` defaults to
  a through-hole unless `open` is set.
- There is no fixed minimum bore diameter. Detection depends on exported polygon detail, five-decimal-place slice endpoint matching, circularity and axial sampling (24–160 planes). A very shallow pocket can lie between planes.
- Roundness uses both vertices and the closest points on the intervening edges. Each sampled radius
  must lie within 2.5% of the area-equivalent radius plus 0.00002 mm for rounded section coordinates.
  Within each detected bore segment, every sampled area-equivalent diameter must meet the upper limit.
  A pin of the minimum accepted diameter must clear every sampled cross-section on one axis parallel to
  the requested direction (0.00004 mm diameter allowance for rounded coordinates). For a positioned
  requirement, both the measured mean bore centre and the fitted pin axis must lie within the position
  tolerance. The fitted pin must clear every material boundary on each sampled plane in the run,
  including internal pillars and shelves on planes where the round outline is interrupted.
  The pilot and recess of a counterbore are evaluated separately. Coarsely faceted exports
  can fail tight fits, and a local obstruction between sample planes can escape this check.
- Depth is estimated from sampled axial sections. Ray intersections separate blocked spans between samples.
  Opening checks use axis-aligned rays and a local end window of 1 mm or one slice interval, whichever
  is larger. Closely spaced cavity walls and complex transitions can require a separate cross-section check.
- `sections`: cross-section checks, for everything the circular-hole detector cannot see (lips, windows, recesses, cavities, bores, tapers).
  `{"axis":"Z","at":10.0,"extent":(80,50),"inner":(76,46),"tol":0.5}`
  - `at` = mm above the bbox minimum along `axis` (default `rel=True`; `rel=False` = world coordinate). Keep `at` >= 0.
  - Width/height order follows the same convention as hole positions: Z -> (x, y), X -> (y, z), Y -> (z, x).
  - `extent` = outer outline of the section. `inner` = outline of the largest void in it (cavity, window, bore, recess).
  - Pick `at` where the feature is clean: a cavity slice at the height of a wall hole merges with the outside and has no inner loop.
  - Examples: box cavity `{"axis":"Z","at":10,"inner":(76,46)}`; funnel bore `{"axis":"Z","at":1,"inner":(11,11)}` and `{"at":29,"inner":(39,39)}`;
    window through a lip `{"axis":"Z","at":2.5,"inner":(84,44)}`; back recess `{"axis":"Z","at":0.5,"inner":(100,60)}`; pipe end `{"axis":"X","at":53,"extent":(20,20),"inner":(16,16)}`.
- `bodies` counts closed, consistently wound material bodies. Each body includes its enclosed cavity walls.
  The count ignores exactly zero-area faces. An open surface or an inward shell without a unique enclosing body fails classification.
- `min_gap=(lo, hi)` checks the closest solid-to-solid distance across the classified bodies.
  Both limits are inclusive. Touching surfaces have zero clearance. Overlapping solids fail even when the lower limit is zero.
  For a print-in-place hinge, use a range such as `(0.25, 0.8)` mm. The measurement applies to the exported pose.
- `origin`: `world` (default), `bbox_min`, or `bbox_center` (offsets added to the listed points).
- `d` tolerance defaults to 0.15 mm (tessellated circles measure slightly small), position to 0.3 mm.
- Output is one PASS/FAIL line per check, with the assigned bore or a reason when the requirement cannot be matched.

## Flat hinge leaf lengths

For a flat two-body hinge with its pin along Y, specify the nominal barrel diameter
and the two tangent-to-tip lengths in −X, +X order. For example, a 10 mm barrel
and leaves of 35 and 45 mm put the tips 40 and 50 mm from the pin axis.

```python
spec = {"bodies": 2, "hinge": {"barrel_d": 10, "lengths": [35, 45], "tol": 0.3}}
```

The gate measures circular pin sections inside the opposite leaf’s bore. It uses
the pin centers for the axis, so bore clearance can be asymmetric. The sampled
centers must agree within 0.05 mm of a common axis. It subtracts
the specified radius from each body's outward reach. The tolerance applies per
leaf and defaults to 0.3 mm. Include a separate check for the actual barrel
diameter, plate profile and motion. A projection beyond a tip counts toward reach.
For other orientations or datums, measure the requested dimensions explicitly
in the appropriate coordinate frame.

## Reading an existing part (before editing it)

```python
from gates import list_holes
list_holes("part.stl", axis="Z")   # prints diameter, position, depth, through/open side for every circular hole
```

## Writing a good spec

- Derive every number from the request, not from your model. Compute volume ranges from the request
  arithmetic or leave `volume` out (one agent wrote a wrong range from bad mental math and had to redo it).
- Prefer `origin="bbox_center"` / `"bbox_min"` so the check doesn't depend on where you put the origin.
- Axis convention for `at`: Z -> (x, y), X -> (y, z), Y -> (z, x).
- Import with `sys.path.insert(...)` as above; `python -I` removes the script folder from the path.

## What it does and does not catch

Catches: wrong overall size, missing/extra/mis-sized/misplaced circular holes, blind vs through,
hole depth, disconnected bodies, non-watertight mesh, volume far from expected (a cut or fuse failed).

Does not catch: anything not in the spec; non-circular features (slots, pockets, text) except via
`sections`/volume; whether the design is a good one. Slot/rectangular cutouts are ignored by the hole
detector (circularity < 0.9). For those, add a `volume` range or check a cross-section by eye.

Validated by mutation test on build123d 0.11 and 0.13: a correct Pi mount passes; no holes, wrong
diameter, 3 of 4 holes, one hole shifted 1 mm, plate 1 mm too thick, and an extra hole all FAIL.
It also fails the pre-fix thread template (bbox 7.3 x 7.3 x 29.5 vs 6 x 6 x 20).
