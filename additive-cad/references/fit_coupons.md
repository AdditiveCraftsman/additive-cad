# Fit Coupons — measured tolerances instead of guessed ones

Default clearances in this skill (0.2-0.4 mm) are starting guesses. Every printer/material/nozzle differs.
Coupons print in ~1 hour total, need **calipers (0.01 mm)**, and give numbers you can design with.
NOTHING in the generator has been printed by the author; the geometry is gate-verified (watertight, one body,
hole diameters correct, nut/stud screw-in test), the calibration math is verified on synthetic data only.

## 1. Generate
```
python -I "$ADDITIVE_CAD_ROOT/scripts/fit_coupons.py" ./coupons
```
(or `venv/bin/python` — needs build123d). Writes STL + STEP for 12 parts and `measurements_template.csv`.

## 2. Print (same settings you use for real parts: nozzle, layer height, material, speed, cooling)
Minimum useful set, 2 prints: `hole_ladder` + `clearance_ladder` (+ `peg_6mm`). Add `pin_ladder` for
outside dimensions. `slot_ladder` + `tab_10x3` for rectangular slip fits. `m6_stud` + `m6_nut_c*` only if you print threads.
Orientation: flat on the bed, as modelled (holes vertical, the usual case). One set per printer x material.
Do not change slicer hole-compensation between coupons and parts; calibrate with it OFF and keep it OFF.

## 3. Measure and fill the CSV
- `hole` rows: caliper inside jaws, value = actual diameter in mm (average two perpendicular readings).
- `pin` rows: caliper outside jaws, actual diameter.
- `peg_in_hole` rows: push `peg_6mm` through each hole of `clearance_ladder`; write one of
  `no_fit | press | snug | slip | loose` (press = needs force, snug = hand push, slip = moves freely, loose = rattles).
- `tab_in_slot`: same words with `tab_10x3` and `slot_ladder`.
- `m6_nut`: `no_fit | stiff | smooth | loose` for each nut on `m6_stud`.
Fill the `value` column; put printer/material in the `#` lines.

## 4. Calibrate
```
python -I "$ADDITIVE_CAD_ROOT/scripts/fit_calibrate.py" measurements.csv profile_myprinter_pla.json --name MyPrinter-PLA
```
Output: hole/pin offset (printed minus modelled, judged on features >= 3 mm), `slip`, `snug`, `press`, `tab_slip`, `nut`
clearances, plus warnings (offset varies by size, no clearance qualified).
Loaded profile fit clearances must be finite nonnegative JSON numbers or null for an unqualified fit.
A filled-in diameter must be finite and positive. A filled-in fit row needs a finite, nonnegative clearance.
Blank values are optional measurements. Invalid numeric data reports its CSV line and leaves the output profile
untouched. An offset requires at least three distinct nominal sizes of 3 mm or more. Repeats at the same size
contribute their median offset to the final median.

## 5. Use
```python
import os, sys; sys.path.insert(0, os.path.join(os.environ["ADDITIVE_CAD_ROOT"], "scripts"))
from fit_calibrate import load_profile
P = load_profile("profile_myprinter_pla.json")
hole = P.hole(5.0)    # model this so the printed hole measures 5.0
shaft = P.pin(5.0)
gap = P.slip          # diametral clearance for sliding fits (None if never qualified)
```
State in the reply which profile was used. If no profile exists for that printer/material, use the skill defaults and
say they are unmeasured.

## Limits
- The median offset uses sizes of at least 3 mm. When an offset is available, `by_size` includes recorded smaller sizes.
- Holes vs pins differ in sign: holes print small, pins print big. Never use one number for both.
- Vertical-axis only. Horizontal holes (axis along X/Y) print differently (sag); not covered.
- Fit words are human judgement; two people may disagree by one step. Re-run the ladder if a part fits wrong.

Fill the value cells beside the printer, material and nozzle/layer labels in the CSV. The profile records them in its setup field. Applying a missing hole or pin offset returns the nominal diameter with a runtime warning.
