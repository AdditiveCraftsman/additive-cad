# Changelog

## v1.1.0 — 2026-12-13

The v1.0.0 `.skill` was built before the engineering audit. Upgrade: v1.0.0 accepts several defective parts that v1.1.0 rejects.

**Gate fixes (`scripts/gates.py`)**: these defects now fail where v1.0.0 passed them:
- A shelf or pillar inside a bore. A Ø pin must clear every sampled section along one axis.
- Bore drift and taper beyond the tolerance.
- An equal-area hexagon accepted as a round hole. There is now a roundness check and a minimum inscribed diameter.
- A sealed internal void counted as a hole, and hole entries with no count or position.
- A stepped (unthreaded) stud or nut that passed the screw-in test. The thread lead is now measured.
- Disconnected or overlapping bodies hidden by a volume cutoff.
- Bed fit now respects the part's build Z orientation.

**Templates:** free snap beams with matching lid catches; heat-set pockets sized from Ruthex insert models; thread lead verified on all five calibration nuts.

**Calibration:** `fit_calibrate.py` rejects invalid CSV data and invalid profile values.

**Evals:** 15 reference cases with stricter graders (enclosure walls and floor, standoffs, lid fit, hinge rotation sweep, funnel, elbow, bezel, STEP edit), and a 127-test adversarial suite (`evals/test_audit.py`).

**Repo:**
- Added CI, which runs the regression, adversarial and reference suites on build123d 0.11.1, 0.12.0 and 0.13.0.
- SKILL.md install instructions now give separate steps for the claude.ai sandbox and for a local venv.
- The audit log moved to `docs/audit/`.

Limits are unchanged. Nothing has been printed yet, so fit and thread clearances still need physical coupons.

## v1.0.0 — 2026-12-06

First public release: skill, gates, threads, fit coupons, and the tier 0-7 eval ladder.
