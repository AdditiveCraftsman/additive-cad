# additive-cad

A Claude skill for designing functional FDM 3D-printable parts (enclosures, brackets, mounts, jigs, fixtures, threaded parts) from a plain-language description. Claude writes [build123d](https://github.com/gumyr/build123d) code, exports **STL + STEP**, and runs hard checks before handing a file over.

The point of this skill is not "Claude can write CAD code". It is that the part Claude delivers has been **checked**:

- **Spec first.** Before modelling, Claude writes down what the part must measure (bounding box, hole diameters and positions, through/blind, wall sections). After export, `assert_spec` measures the actual mesh against that spec. A part that misses the spec is not delivered.
- **Printability gate.** One connected body, watertight, fits your printer, overhang and wall-thickness report, filament estimate.
- **Verified templates.** ISO metric threads that pass a helical screw-in test (bolt and nut actually turn together without interference), snap-fit lids, heat-set insert pockets, nut traps.
- **Measured tolerances.** Printable fit coupons plus a calibrator turn caliper readings into a per-printer profile (hole/pin offset, slip/press/thread clearance), so clearances are measured instead of guessed.

## Install

**claude.ai / Claude app:** get `additive-cad.skill` from [Releases](../../releases) (or build it, below) and upload it in Claude's Skills settings (code execution must be enabled).

**Claude Code:** copy the `additive-cad/` folder to `~/.claude/skills/additive-cad/` (all projects) or `<project>/.claude/skills/additive-cad/` (one project).

**Build the `.skill` yourself:** `zip -r additive-cad.skill additive-cad`

Python dependencies (Claude installs them on first use; on your own PC, use a venv):

```
pip install "build123d>=0.11,<0.14" "trimesh>=4.12,<6" manifold3d matplotlib rtree fast-simplification
```

## Set up your printers

```
cp additive-cad/printers.example.json additive-cad/printers.json
```

Edit it to list your printers' **usable** build volumes in mm. The bed-fit check uses it. `printers.json` is git-ignored.

## Calibrate fits (optional, needs calipers)

```
python -I additive-cad/scripts/fit_coupons.py coupons/      # STL+STEP coupons + measurements_template.csv
# print, measure, fill in the CSV
python -I additive-cad/scripts/fit_calibrate.py measurements.csv profile_myprinter_pla.json --name MyPrinter-PLA
```

Protocol and limits: [`additive-cad/references/fit_coupons.md`](additive-cad/references/fit_coupons.md). One profile per printer × material × nozzle.

## Use

Ask Claude for a part, with dimensions:

> Design a mounting plate for a Raspberry Pi 3B: 3 mm thick, M2.5 standoffs 6 mm tall, four corner holes for M3 screws into the wall.

Claude writes the spec, builds, exports, runs the gates, and only then delivers the STL/STEP with a printability report.

The gate tools also work on their own, on any STL:

```
python -I additive-cad/scripts/gates.py part.stl          # exit code 0 = pass
```

## Repo layout

```
additive-cad/            the skill (this folder is what gets installed)
  SKILL.md               instructions Claude follows
  printers.example.json  build volumes; copy to printers.json
  references/            hardware dims, threads, snap-fits, spec assertions, fit coupons, 3D viewer
  scripts/               gates.py, threads.py, fit_coupons.py, fit_calibrate.py
evals/                   NOT installed: hidden-spec eval ladder, grader, reference parts, regression tests
```

## How it was tested

- `evals/regress.py`: 29 regression tests. These run the skill's real code, including the screw-in test, gate self-tests, mutation checks and a fit-calibration round trip. They pass on build123d 0.11 and 0.13.
- `evals/`: an 8-tier ladder, from a simple plate up to thread pairs, a print-in-place hinge, swept elbows and edits to existing STEP files. Each case was run by a fresh agent that saw only the skill and the request. A separate grader then checked the result against specs written before generation. Reference solutions confirm that each spec accepts a correct part. See [`evals/README.md`](evals/README.md).

```
python -I evals/regress.py /tmp/reg        # exit code 1 on any failure
```

## Limits (read before trusting a part)

- The fit coupons are geometry-checked only. No printed calibration results are included yet, so measure your own.
- Each eval case was run once, by the same model family that wrote the skill.
- The hinge check measures clearance, not motion.
- Fit calibration only covers holes along Z. Horizontal holes sag differently.
- Hardware dimensions in `references/hardware.md` come from datasheets. Clone boards vary, so verify anything critical.

## License

MIT. build123d is Apache-2.0 and trimesh is MIT. Both are installed as dependencies; no code from either is vendored here.
