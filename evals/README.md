# additive-cad eval pack

Not part of the skill on purpose: generating agents must never see the specs.

## Files
- `specs.py`   hidden specs, tiers 0-3. `specs2.py` tiers 4-7 (thread pair, print-in-place hinge, funnel, elbow, bezel, STEP edit). One entry per case: prompt + spec (+ optional extra checks).
- `grade.py`   independent grader for all tiers. `python grade.py <run_dir> [case_id ...]`; files run_dir/<case_id>/<case_id>.stl|.step (multi-part cases: <case_id>_<part>.stl) + report.json.
- `make_truth.py` reference solutions for all 15 cases. Run it and grade the output FIRST: a spec that rejects a known-good part is a spec bug (this caught 5 bad specs/probes and a nut-thread defect).
- `regress.py` library-drift regression: extracts the skill's code blocks and runs them. `python -I regress.py <outdir>` (exit code 1 on any failure).

## Run the ladder
1. For each case in `specs.py` and `specs2.py`, start a FRESH agent with only the skill and the case `prompt` (verbatim), output dir run_dir/<id>/,
   deliverables <id>.stl, <id>.step, report.json {"attempts", "gates_run", "notes"}. Do not show it the spec.
2. `python -I grade.py run_dir` (uses `../additive-cad` from this repo; set `ADDITIVE_CAD_ROOT` to grade against an installed copy)
3. Read the per-case verdicts and cumulative totals in the console, or use `grades.json` for the case rows.
4. Every failure becomes a skill fix or a new gate; add a regression test for it in regress.py.

## Grader results

Pass case IDs after the existing run directory to grade a subset. With no case IDs, every case in both spec files
appears in the results, including missing deliveries. Each row records whether the geometry files are present,
whether the pair is valid, and the spec and printability verdicts for valid pairs. The funnel counts a case
at a stage only if it passed all preceding stages. Report metadata is marked `present`, `missing` or `invalid`.
Reference geometry can pass without report metadata.

A valid pair has a watertight STL, the expected material-body count and an importable STEP with the expected
number of valid solids. The grader compares world bounds to 0.10 mm, volumes to 1%, and sampled surface distances
in both directions to 0.10 mm. It tessellates the STEP with 0.01 mm linear deflection and samples up to 2,048
vertices and 2,048 triangle centroids per mesh. This comparison can miss discrepancies between sampled points.

The command exits 0 if every selected case passes, 1 if any case fails, and 2 for invalid CLI arguments.

### Kiosk bezel evaluation

T7a centres XY on the exported plate and measures depth from the back face. Two solids bound the
material around the R6 corners, the centred rear recess and the window offset 4 mm toward +Y.
The corner-radius and recess-depth allowances are ±0.25 mm. The rounded outline also allows
0.02 mm for STL faceting. Each window and recess edge allows ±0.30 mm relative to its specified
position. The existing checks still measure the overall size, both section spans and the four holes.

### Pipe elbow evaluation

T6b uses the flat inlet as the origin and preserves the exported axis directions. It compares the STL
to minimum and maximum annular solids along the two 15 mm legs and the 90° bend of 30 mm centreline radius.
The existing ±0.60 mm end-section diameter tolerance supplies the ±0.30 mm radial allowance. The
whole-solid comparison adds 0.02 mm radially for mesh faceting and allows ±0.30 mm axially at the outlet.
The bounding box and both end sections are also checked.

### Funnel evaluation

T6a fits a straight bore taper from radial measurements taken 1 mm inboard of each lip.
The height tolerance is ±0.30 mm. The fitted opening diameters are 10 and 40 mm
with ±0.50 mm tolerance. The grader compares the complete mesh to two conical shells. The inner
surface may deviate from the line by 0.10 mm radially, and the outside must lie within a band
corresponding to a 2.00 ± 0.25 mm normal offset from that line. The comparisons allow 0.02 mm radially
for mesh faceting and fitting. Material blocking the passage or missing from the wall can fail at any
height or angle when it crosses these bounds.

### Circuit-board case

T3b compares the exported mesh against minimum and maximum solid envelopes for the 2 mm walls,
3 mm floor and four Ø5 × 4 mm posts. These dimensions have a ±0.25 mm allowance. The 42.5 × 29 mm
cavity span is checked along both midlines at 10 mm above the exterior bottom, also within ±0.25 mm.
The post centres are measured from their cavity-facing perimeter and must be 2.50 ± 0.25 mm in from
each adjoining wall. The radial comparisons allow an additional 0.01 mm for STL faceting and circle-fit error. The existing pilot-hole requirements still apply.

### STEP edit input and verification

Before running T7b, copy `fixtures/t7b_edit/pi3b_mount_fixed.step` to the generating agent's work directory.
It is a synthetic source fixture created for this audit. It includes a shallow off-centre relief that the edit
must preserve. To recreate the fixture in a separate directory, run
`python -I edit_fixture.py <output_dir>/pi3b_mount_fixed.step` from `evals/`.

The grader applies the four bore expansions and edge notch to its own copy of that STEP. It subtracts
the delivered STEP from the expected solid and vice versa. A difference over 0.0001 mm³ fails. The ordinary
STL/STEP agreement and STL feature checks still apply. Equivalent exported geometry can pass regardless of
how it was authored. STEP comparison cannot establish the modeller's edit history.

### Hinge evaluation

T5a requires 90° of motion from flat in at least one direction. The grader finds the Y axis using matching
pin and bore sections. For each leaf it measures the outward X reach from the nominal barrel edge
(4 mm from that axis) to the outer tip and requires 40 ± 0.3 mm on opposite sides. It then checks
the flat plate beyond 16 mm from the pin axis. A full-width region inset 0.3 mm from the free edges
must contain the 2.7 mm minimum plate and stay within 3.3 mm total thickness. Its underside must sit
within 0.3 mm of the nominal bed plane. The grader then checks the relative rotation of the two rigid bodies. It requires at least 0.25 mm
clearance at rest and throughout the qualifying sweep. Between poses, it bounds the maximum possible change in
clearance from the rotation angle and the moving part's radius. An interval that still cannot be verified at
0.05° resolution fails. The evaluation applies to the exported geometry. It does not measure printed motion,
fusing, compliance, or the effect of loads.

## Local software qualification

Generate all controls with the isolated interpreter, then grade the same directory. The table includes report metadata separately. Geometry-only reference deliveries have no agent attempt history.

```sh
python -X utf8 -I evals/make_truth.py runs/reference
python -X utf8 -I evals/grade.py runs/reference
python -X utf8 -I evals/regress.py runs/regression
python -X utf8 -I evals/test_audit.py
```

For a local browser smoke test, install the test-only packages in a disposable directory and use an installed Microsoft Edge browser. The checker bundles the JSX from the shipped reference, verifies non-background model pixels, rotates the model and switches between two asymmetric parts.

```sh
npm install --prefix runs/viewer-check --no-audit --no-fund react@18 react-dom@18 three@0.128.0 esbuild playwright-core
node evals/check_viewer.cjs runs/viewer-check
```

## When to re-run
After any skill edit, and after a build123d / trimesh version bump (run regress.py in a venv per version).

## Known limits
Tiers 0-3 passed (one geometry failure). Tiers 4-7: 5/6 passed first grade; the print-in-place hinge had a 0.01 mm "clearance" that its own agent reported as 0.4 mm. Fit coupons exist (`additive-cad/scripts/fit_coupons.py`) but no printed results are in this repo yet. Not yet built: assemblies with moving fits beyond the hinge, real-world replacement-part cases.
One run per case; same model family as the author; specs sat on disk where an agent could in principle read them.
