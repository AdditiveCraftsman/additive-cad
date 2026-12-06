# additive-cad eval pack

Not part of the skill on purpose: generating agents must never see the specs.

## Files
- `specs.py`   hidden specs, tiers 0-3. `specs2.py` tiers 4-7 (thread pair, print-in-place hinge, funnel, elbow, bezel, STEP edit). One entry per case: prompt + spec (+ optional extra checks).
- `grade.py`   independent grader for all tiers. `python grade.py <run_dir> [case_id ...]`; files run_dir/<case_id>/<case_id>.stl|.step (multi-part cases: <case_id>_<part>.stl) + report.json.
- `make_truth.py` reference solutions for tiers 4-7. Run it and grade the output FIRST: a spec that rejects a known-good part is a spec bug (this caught 5 bad specs/probes and a nut-thread defect).
- `regress.py` library-drift regression: extracts the skill's code blocks and runs them. `python -I regress.py <outdir>` (exit code 1 on any failure).

## Run the ladder
1. For each case in `specs.py`, start a FRESH agent with only the skill and the case `prompt` (verbatim), output dir run_dir/<id>/,
   deliverables <id>.stl, <id>.step, report.json {"attempts", "gates_run", "notes"}. Do not show it the spec.
2. `python -I grade.py run_dir` (uses `../additive-cad` from this repo; set `ADDITIVE_CAD_ROOT` to grade against an installed copy)
3. Read the funnel: delivered -> valid -> spec-pass -> printable, plus attempts and the agents' notes.
4. Every failure becomes a skill fix or a new gate; add a regression test for it in regress.py.

## When to re-run
After any skill edit, and after a build123d / trimesh version bump (run regress.py in a venv per version).

## Known limits
Tiers 0-3 passed (one geometry failure). Tiers 4-7: 5/6 passed first grade; the print-in-place hinge had a 0.01 mm "clearance" that its own agent reported as 0.4 mm. Fit coupons exist (`additive-cad/scripts/fit_coupons.py`) but no printed results are in this repo yet. Not yet built: assemblies with moving fits beyond the hinge, real-world replacement-part cases.
One run per case; same model family as the author; specs sat on disk where an agent could in principle read them.
