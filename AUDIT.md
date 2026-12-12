# Engineering audit of additive-cad

## Merge qualification · 2026-12-12

At `ca07df0`, strict hole checks accepted a shelf inside an 8 mm through-bore and an integral pillar inside a 7 mm blind pocket. Both controls intersected sampled planes. The pre-fix tests recorded two false passes. [Baseline reproduction](audit-evidence/merge-baseline.txt)

The pin check now measures the distance to every material boundary on each sampled plane spanned by the bore, including planes bridged during round-outline recognition. Crossing parity identifies whether the pin centre is inside material. The same candidate axis must clear the requested radius throughout the run. The regression rejects both obstructions and accepts the unobstructed controls and a shallower shelf that admits an offset axis.

| Windows x64, CPython 3.12.16 | Bore controls | Regression checks | Adversarial tests | Independent counterbore delivery | Rebuilt deliveries |
|---|---|---|---|---|---|
| build123d 0.11.1 / trimesh 4.12.2 | [8/8](audit-evidence/merge-11-focused.txt) | [24/24](audit-evidence/merge-11-reg.txt) | [126/126](audit-evidence/merge-11-audit.txt) | [1/1](audit-evidence/merge-11-counterbore.txt) | [15/15](audit-evidence/merge-11-grade.txt) |
| build123d 0.12.0 / trimesh 4.12.2 | [8/8](audit-evidence/merge-12-focused.txt) | [24/24](audit-evidence/merge-12-reg.txt) | [126/126](audit-evidence/merge-12-audit.txt) | [1/1](audit-evidence/merge-12-counterbore.txt) | [15/15](audit-evidence/merge-12-grade.txt) |
| build123d 0.13.0 / trimesh 5.2.2 | [8/8](audit-evidence/merge-13-focused.txt) | [24/24](audit-evidence/merge-13-reg.txt) | [126/126](audit-evidence/merge-13-audit.txt) | [1/1](audit-evidence/merge-13-counterbore.txt) | [15/15](audit-evidence/merge-13-grade.txt) |

Each regression run also reported six library observations. The Edge viewer smoke test passed. Sampling still limits detection of material entirely between planes, and printed fit requires physical measurements.

**Calibration-nut follow-up completed.** Fresh M6 coupon exports at 0.2, 0.3, 0.4, 0.5 and 0.6 mm clearance all passed the bore and groove diameter checks and the right-hand, single-start 1 mm lead check on build123d 0.11.1, 0.12.0 and 0.13.0. The negative regression rejects an unthreaded stepped ring with matching diameters at each clearance. [Test results](audit-evidence/calibration-nut-lead.txt)

## Bore drift and taper review · 2026-12-11

At `e16a41f`, the Ø4.50 ± 0.15 mm gate accepted an 8 mm through-bore that shifted laterally by 0.29 mm. No straight Ø4.35 mm pin parallel to Z can clear its two ends. A bore widening from Ø4.50 to Ø4.63 mm also passed a Ø4.50 ± 0.03 mm requirement. Reversing that taper produced a different verdict.

The matcher retains the location, polygon edges and area-equivalent diameter of each sampled section. For each continuous bore segment it checks the largest diameter and verifies a single transverse pin centre against all sections. Positioned requirements also constrain the fitted axis. An oversized taper reports its largest sampled diameter and the axial coordinate of that measurement. Distinct pilot and recess segments keep their own size and opening requirements.

The five added regressions cover a straight nominal bore, a straight offset bore, drift, an increasing taper and the reversed taper. Subcases exercise an off-centre feasible axis, small allowable drift, and larger drift and taper. Before the fix the targeted suite failed in the drift and taper cases. The control below also checks an existing 7 mm-deep Ø5 through segment and a 3 mm-deep Ø6 counterbore. Each configuration rebuilt and independently graded the T2c Ø3.4 / Ø6 delivery before grading all 15 cases.

| Windows x64, CPython 3.12.16 | Focused checks | Regression checks | Adversarial tests | T2c counterbore | All rebuilt deliveries |
|---|---|---|---|---|---|
| build123d 0.11.1 / trimesh 4.12.2 | [6/6](audit-evidence/drift-11-focused.txt) | [24/24](audit-evidence/drift-11-reg.txt) | [124/124](audit-evidence/drift-11-audit.txt) | [1/1](audit-evidence/drift-11-counterbore.txt) | [15/15](audit-evidence/drift-11-grade.txt) |
| build123d 0.12.0 / trimesh 4.12.2 | [6/6](audit-evidence/drift-12-focused.txt) | [24/24](audit-evidence/drift-12-reg.txt) | [124/124](audit-evidence/drift-12-audit.txt) | [1/1](audit-evidence/drift-12-counterbore.txt) | [15/15](audit-evidence/drift-12-grade.txt) |
| build123d 0.13.0 / trimesh 5.2.2 | [6/6](audit-evidence/drift-13-focused.txt) | [24/24](audit-evidence/drift-13-reg.txt) | [124/124](audit-evidence/drift-13-audit.txt) | [1/1](audit-evidence/drift-13-counterbore.txt) | [15/15](audit-evidence/drift-13-grade.txt) |

The regression harness also recorded six library observations on each version. The headless Edge viewer passed. The bore check covers sampled axial sections. A local obstruction entirely between sections can still escape detection.

## Second review of PR #1 · 2026-12-10

The following controls address the six findings against `eb1fdf9`.

| Finding | Change and verification |
|---|---|
| An axisymmetric stepped stud and nut passed the screw-in test. | The evaluator and the shared mating gate measure the angular advance of a single-start right-hand radial profile on each part before accepting its clearance. Pairing a stepped stud with a real nut and a stepped nut with a real stud fails. Independently rotated nominal threads still pass. |
| Equal-area hexagons passed as Ø4.5 mm openings. | Section vertices and intervening edges must stay within the documented roundness allowance, and the measured inscribed diameter must meet the requested lower limit. Tests cover an equal-area hexagon, a nominal bore and a 16-sided export with loose and tight diameter tolerances. |
| The hinge grader accepted 1 mm plates. | Each leaf's flat working region must contain the minimum 2.7 mm plate, fit within the maximum 3.3 mm thickness and meet the bed position allowance. Regressions thin one leaf and thicken the other in separate fixtures. |
| Invalid loaded fit clearances reached design scripts. | The JSON loader enforces finite nonnegative numeric values or null for all five fit fields. Tests include negative numbers, Booleans, numeric strings, labels, containers, out-of-range integers, zero and null. |
| The coupon suite accepted a Ø5 mm peg labelled Ø6 mm. | The suite checks peg and tab cross-section dimensions and areas at three working heights, plus stud height, root and crest radii and lead. Undersized peg and tab fixtures and a plain cylindrical stud fail. |
| Copying the README commands could select global Python. | The coupon, calibration, gate, example and regression commands now invoke the interpreter that installed the documented dependencies. This correction was verified by inspection. |

| Windows x64 / CPython 3.12.16 | Regression checks | Adversarial tests | Freshly generated deliveries |
|---|---|---|---|
| build123d 0.11.1 / trimesh 4.12.2 | [24/24](audit-evidence/pr1-r2-11-reg.txt) | [119/119](audit-evidence/pr1-r2-11-audit.txt) | [15/15](audit-evidence/pr1-r2-11-grade.txt) |
| build123d 0.12.0 / trimesh 4.12.2 | [24/24](audit-evidence/pr1-r2-12-reg.txt) | [119/119](audit-evidence/pr1-r2-12-audit.txt) | [15/15](audit-evidence/pr1-r2-12-grade.txt) |
| build123d 0.13.0 / trimesh 5.2.2 | [24/24](audit-evidence/pr1-r2-13-reg.txt) | [119/119](audit-evidence/pr1-r2-13-audit.txt) | [15/15](audit-evidence/pr1-r2-13-grade.txt) |

Each regression run recorded six additional library observations. The headless Edge viewer also passed the rendering, orbit, part-switching and dimension checks. Thread lead, bore shape and mating coupon sections are sampled measurements. Hinge thickness is checked in the flat region beyond the knuckles. Printed engagement and fit still require physical specimens.

## PR #1 review corrections · 2026-12-10

The review found three cases that the previous qualification accepted. A sealed Ø4 × 4 mm cylindrical void inside a 20 × 20 × 10 mm block fulfilled a blind-or-through bore request. A hole entry with neither a count nor a position silently requested zero holes. An empty position list skipped the check altogether. Moving the nominal hinge's tips from −44/+44 mm to −28/+60 mm preserved its span, clearance and travel despite changing the two 40 mm leaves to 24 and 56 mm.

The gate now requires an opening on every matched bore and a count or at least one position on every hole entry. An explicit zero count still checks for absence. T5a measures the two outward leaf lengths independently from opposite edges of the nominal Ø8 mm barrel, using the measured pin axis and a 0.3 mm length tolerance. Three new regression tests cover these findings.

The coupon regression now generates its files in a fresh subdirectory on every invocation. The Pi example resolves from the evaluation checkout, independently of the installed skill path. To exercise both fixes, each matrix run used a separate copy of the skill with no adjacent examples and a stale STEP file in the old coupon directory. Each run generated all 12 STL/STEP pairs in its new directory and checked the repository's Pi example.

| build123d / trimesh | Regression checks | Adversarial tests | Reference deliveries rebuilt and graded |
|---|---|---|---|
| 0.11.1 / 4.12.2 | [24/24](audit-evidence/pr1-11-reg.txt) | [113/113](audit-evidence/pr1-11-audit.txt) | [15/15](audit-evidence/pr1-11-grade.txt) |
| 0.12.0 / 4.12.2 | [24/24](audit-evidence/pr1-12-reg.txt) | [113/113](audit-evidence/pr1-12-audit.txt) | [15/15](audit-evidence/pr1-12-grade.txt) |
| 0.13.0 / 5.2.2 | [24/24](audit-evidence/pr1-13-reg.txt) | [113/113](audit-evidence/pr1-13-audit.txt) | [15/15](audit-evidence/pr1-13-grade.txt) |

All three runs used Windows x64 and CPython 3.12.16. Each regression run also recorded six library observations. The separate headless Edge smoke test rendered 25,754 foreground pixels and passed orbit, part-switching and dimension checks. The software and physical limits recorded below still apply.

## Software closeout · 2026-12-09

The original checkout at `1703e64` passed its existing suite despite accepting intersecting parts and invalid deliveries. The baseline findings and reproductions below are historical. The audit branch now rejects the reproduced counterexamples and accepts all 15 generated nominal deliveries. This closeout covers the shipped software, fixtures and documented contracts on the configurations listed below.

| Windows x64, CPython 3.12.16 | Regression checks | Adversarial tests | Fresh reference deliveries |
|---|---|---|---|
| build123d 0.11.1, trimesh 4.12.2 | [24/24, 6 observations](audit-evidence/qualified-reg-11.txt) | [110/110](audit-evidence/final-audit-11.txt) | [15/15](audit-evidence/final-grade-11.txt) |
| build123d 0.12.0, trimesh 4.12.2 | [24/24, 6 observations](audit-evidence/qualified-reg-12.txt) | [110/110](audit-evidence/final-audit-12.txt) | [15/15](audit-evidence/final-grade-12.txt) |
| build123d 0.13.0, trimesh 5.2.2 | [24/24, 6 observations](audit-evidence/qualified-reg-13.txt) | [110/110](audit-evidence/final-audit-13.txt) | [15/15](audit-evidence/final-grade-13.txt) |

Each delivery passed the delivered, valid, geometry-specification and printability stages. All environments used manifold3d 3.5.5. Dependency checks passed for 56, 66 and 71 installed packages respectively. The six observations describe library behavior and are excluded from the regression pass count. The original 29/29 count used the historical harness.

### Final findings and corrections

| Severity and evidence | Reproduction and outcome |
|---|---|
| High · runtime · geometry | A through-bore with no ray hits could crash the hole checker on trimesh 4.12.2. Normalizing the empty result fixes both ray backends. A fixed section-area cutoff also hid small circular bores. The tests now exercise a Ø0.4 mm bore, two close Ø0.1 mm bores and an intact 0.005 mm web in a 100 mm part. |
| High · runtime · validation inputs | An invalid explicit printer path could select other printers, and unsupported spec keys could yield a passing verdict. Explicit printer configuration and spec fields now undergo validation. Misspelled fields, malformed sizes and nonfinite values have negative controls. |
| Medium · runtime and source inspection · print advice | Triangle counts biased the overhang estimate toward finely tessellated regions. The gate uses surface area and all three vertices for the bed exclusion. The wall advisory samples by area with a fixed seed. Counting the launch face as the exit produced a spurious near-zero thickness on the accelerated ray backend. The advisory now selects the nearest outgoing hit and reports when measurement is unavailable. |
| Medium · runtime · preview and exports | The preview could omit triangles and show inconsistent display axes. The shared encoder preserves all indexed faces. A headless Edge test rendered 25,754 foreground pixels, changed the view by orbiting, switched parts and verified their dimensions. An export check also exposed JSON written with a GLB filename. The harness now requests binary GLB and reopens the mesh. [Browser result](audit-evidence/closeout-viewer.txt) |
| Medium · runtime · calibration and controls | The regression now checks all 12 coupon STL/STEP pairs, nominal geometry against CSV labels, the calibration round trip and four individual bosses on the shipped example. Invalid fit labels and coupon names are rejected. Supplied printer, material and nozzle/layer provenance survive calibration. The complete reference set can be rebuilt from tracked inputs. |
| Medium · source inspection and targeted tests · documentation and setup | A shared dependency manifest replaces conflicting install snippets. Thread templates reject infeasible parameters. The thread reference corrects the minor-diameter label. The hardware reference identifies revision-specific evidence and dimensions that still require verification. |

To reproduce, create a fresh isolated environment as described in the [README](README.md), select one of the version pairs above and follow the [qualification commands](evals/README.md#local-software-qualification). The tests create their own defect fixtures. The source inventory, individual fixes, geometry counterexamples and original failures follow below. Linked transcripts are portable copies with local paths normalized. The historical hash table identifies the original local bytes.

### Remaining limits

- **Geometry resolution.** Hole recognition covers circular features on the three Cartesian axes. Finite slicing and coordinate tolerances bound detection. Generic STEP/STL comparison samples 2,048 surface points per direction. A localized defect between samples can escape it. Several case-specific gates also compare the full solid against tolerance envelopes. Thread engagement remains sampled and hinge motion assumes rigid bodies. The area-sampled wall advisory can miss a small thin region.
- **Evidence scope.** The matrix covers three Windows dependency combinations. Browser evidence covers the shipped JSX in headless Edge. The 15 controls exercise the grader and reference geometry. Historical agent success rates and the unavailable original T7b edit history were not independently reproduced. T7b uses the tracked synthetic source STEP.
- **Physical validation.** Printer-specific fit, thread feel, insert retention, snap fatigue, hinge motion under load, fluid sealing and board fit on exact hardware revisions require specimens or measurements. Software pass counts establish none of these outcomes.

## Historical baseline recommendation

**2026-12-07 · Recommendation: correct the geometry and delivery gates before relying on a PASS for unattended delivery.** The original regression suite passed 29/29. In 26 additional tests, six controls passed and 20 assertions failed against independently specified geometry or delivery requirements. Several assertions exercise the same fault through different entry points. The most consequential failure is a positive clearance verdict on two interpenetrating solids.

## Baseline and execution

| Item | Recorded evidence |
|---|---|
| Source | [AdditiveCraftsman/additive-cad at the audited commit](https://github.com/AdditiveCraftsman/additive-cad/tree/1703e64687f0606de3489d57768c9a91b5863890). Commit `1703e64687f0606de3489d57768c9a91b5863890`, “Add README images, pipeline diagram and Pi plate example”. |
| Git state before tests | Fresh sibling clone. `git switch -c codex/engineering-audit origin/main`; `git status --porcelain=v1 --branch` returned only `## codex/engineering-audit...origin/main`. Local `main`, `origin/main` and audit HEAD pointed to that commit. |
| Isolation | Windows x64, checkout-local CPython 3.12.16, `.venv-audit` with `include-system-site-packages = false`. A bootstrap venv held uv 0.13.13. The managed interpreter and cache live under ignored `runs/`. Install ran via the audit venv interpreter. No global Python install or MCP configuration edit. |
| Resolved stack | build123d 0.13.0, cadquery-ocp-novtk 8.0.1.1.0, trimesh 5.2.2, numpy 2.5.5, manifold3d 3.5.5, matplotlib 3.11.2, rtree 1.4.1, fast-simplification 0.2.0, numpy-stl 4.1.4, embreex 4.4.0.post1. `pip check` returned “No broken requirements found.” [Full local freeze](audit-evidence/packages.txt) |
| Sequence and change scope | The complete existing suite finished before the first new test file was written. The audit adds this report and [evals/test_audit.py](evals/test_audit.py). All original tracked files and example outputs are preserved. Generated data and raw logs are local in ignored `runs/`. No push or PR. |

| Execution | Actual result | Interpretation |
|---|---|---|
| `python -I evals/regress.py runs/baseline` | **29/29**, exit 0. [Transcript](audit-evidence/baseline.txt) | Includes the aligned 0.01/0.4 mm gap test, one displaced-hole mutation, synthetic fit calibration and four zero-overlap thread poses. Some PASS rows lack numerical assertions. |
| `make_truth.py` then `grade.py` | **6/6** delivered, valid, spec-pass and printable; both commands exited 0. [Grades](audit-evidence/grade-truth.txt) | All six supplied reference cases exercised, tiers 4–7. The truth generator reuses skill and grader code for some cases. |
| Nine independent lower-tier fixture builds then `grade.py` | First run **9/9 delivered, 8/9 valid, spec-pass and printable**. The initial `t3b_case` fixture was non-watertight. The revised fixture passed **1/1**. [Initial results](audit-evidence/grade-lower.txt) · [Retry](audit-evidence/grade-case-retry.txt) | A diagonal bridge missed each tangent post-to-wall contact. Two bridges at the actual contacts fixed the fixture. This rejection is a correct gate outcome. These geometry controls exercise all lower-tier graders; they do not measure blind agent generation. [Initial generator](audit-evidence/make_lower_controls.py) · [Revised case](audit-evidence/make_case_control_retry.py) |
| Pi wall plate, rebuilt in a disposable copy | **14 spec checks passed**, printability PASS, exit 0. Tracked and rebuilt STL both watertight, 90 × 66 × 9 mm and 18,142.098917 mm³. Both STEP files imported as one solid, same envelope, 18,142.310133 mm³. Both tracked illustration PNGs verified as 1920 × 1080. [Rebuild output](audit-evidence/example-rebuild.txt) | Independent STEP reimport and STL measurements agree to tessellation precision. No physical fit test. |
| `python -X utf8 -I evals/test_audit.py` | **26 run, 6 passed, 20 assertion failures, 0 errors**, exit 1. [Full failures and gate transcripts](audit-evidence/adversarial-verified.txt) | Tests assert the intended verdict. Failures stay visible for future fixes. Several printability tests also exposed an unclosed printer JSON file (`ResourceWarning`, gates.py:19). |

## Runtime-confirmed findings

A **false pass** accepts a fixture violating its geometry or delivery requirement. A **false rejection** rejects one satisfying it. **High** means an incorrect deliverable or invalid evaluation can receive a hard PASS. **Medium** means incorrect reporting, configuration, or calibration with narrower impact. Dimensions below are in millimetres. Each named test runs independently with `python -X utf8 -I evals/test_audit.py AuditTests.test_NAME`, using the full method name from the test file.

| Severity and source | Reproduction and observed evidence | Proposed correction |
|---|---|---|
| **High — clearance**, `gates.py:213–225`, also `specs2.py::hinge_gap` | Run the three `test_gap_*` methods. Cross a 3 × 2 × 1 bar and a 2 × 3 × 1 bar. Their XY footprints overlap. Set the upper bar’s underside **0.01 above** or **0.10 below** the lower bar’s top. Both return **0.50, PASS** for [0.25, 0.80]. The latter overlaps by 2 × 2 × 0.10 = **0.40 mm³**. With 10 mm long bars and a true 0.40 gap, the result is **4.02, FAIL**. Aligned-box controls decide both clearances correctly. | Detect interpenetration and solid containment first. For disjoint solids compute the global triangle-pair distance, including edge-to-edge minima, with bounding-volume pruning or a validated collision/distance backend. Use the same corrected primitive in the hinge grader and add an independent motion test. |
| **High — connected bodies**, `gates.py:31–42,210–211` | The four `test_body_*` cases cover both gates. A 10 mm cube plus a detached 0.5 mm cube (0.125 mm³) reports **1 real, 1 sliver, PASS**. Asking for the actual two bodies fails. A single 1 mm cube reports **0 real, disconnected**. A detached inverted 3 mm cube (signed volume −27 mm³) disappears even though both shells are closed. | Report shell count, winding, closure, spatial containment and material bodies separately. Preserve positive-volume isolated solids at every size. Recognise cavity shells by containment and verify degeneracy before suppressing actual tessellation debris. Taking absolute volume alone would miscount cavity shells. |
| **High — blind/through classification**, `gates.py:122–179,299–312` | `test_blind_web_blocks_through_path` and `test_blind_list_distinguishes_opposite_pockets`: cut opposed Ø4, 3-deep pockets into a 10-thick block. The **4 mm web** remains. `list_holes` reports one Ø3.999 hole, depth 10, open both ends; a requested through bore passes. A solitary top pocket correctly reports direction with the `open` constraint. | Split axial clusters at discontinuous intervals. Check that the void is connected along the full requested passage. Determine openings at local feature ends, including wall-to-cavity and stepped-hole transitions. Treat unresolved slice/ray resolution as indeterminate. |
| **High — strict holes**, `gates.py:227–245,291–294` | The three `test_strict_*` cases give false passes. Strict mode with an empty list accepts a drilled block. A declared Ø4 Z hole masks an unlisted Ø3 X hole because X is never scanned. Even when X is explicitly scanned using a count-zero Ø8 spec, its extra Ø3 hole is missed: X and Z both use cluster index 0, and the Z match consumes that index globally. A same-axis extra-through-hole control correctly fails. | Define the strict axes, scan them even with an empty expected set, and key feature identities by axis and index. Report every unmatched feature within the documented scope. |
| **High — positional matching**, `gates.py:245–261` | `test_two_location_tolerances_cannot_reuse_one_hole`: two Ø2 holes should centre on x=−1.5 and +1.5, tolerance 1.6. The actual holes are at x=0 and 8. Both positions match the **same** x=0 hole; count 2 consumes both candidates. Even strict mode passes. | Solve a one-to-one assignment across actual holes and required locations. Record assigned feature identities and check counts and strict leftovers on that assignment. |
| **High — printer orientation**, `gates.py:53–63` | `test_bed_preserves_exported_z` and `test_bed_accepts_flat_part`: a 20 × 8 × 4 box **passes** a 10 × 10 × 25 printer as oriented; its 20 mm edge exceeds even the XY bed diagonal. The identical box **fails** a 25 × 10 × 5 printer where it fits directly. `sorted(ext)` assigns the longest part dimension to Z while only the printer’s XY dimensions are sorted. | Preserve the specified build Z and test allowed XY rotations. If tipping is supported, report the actual transform, and recompute bed contact, walls and overhangs in that orientation. The false rejection applies even if arbitrary reorientation is permitted. |
| **High — evaluation completeness and STEP delivery**, `evals/grade.py:12–27,52–58` | `test_grader_accounts_for_missing_selected_case`: an empty run requested for `t0a_plate` yields **0/0** and no row. `test_grader_rejects_invalid_step`: pair a correct four-hole plate STL with a zero-byte STEP. The row reports **delivered, valid, spec and printable all true**, empty detail, unknown attempts. | Retain a row for every requested case. Parse both formats, require a valid nonempty shape and compare units, envelope, material volume and major features. Make a missing report explicit. |
| **High — evaluation accepts flipped inserts**, `evals/specs.py::t2b_inserts` | `test_t2b_rejects_pockets_open_on_bottom`: all four Ø4, 5.8-deep pockets open from the bottom of a 40 × 40 × 10 block. The prompt requires top openings. Every spec line passes. In a separate check a through bore also passes `through=False, depth=10` on a 10-thick plate. | Add `open="+"` to top-facing pockets. Introduce distinct through, blind and unconstrained requirements; preserve/migrate existing specs that intentionally use false as a wildcard. |
| **High — snap hook geometry**, `references/snapfit.md::make_beam` | `test_snap_box_changes_when_lip_projection_changes`: with identical box dimensions and two snaps, changing PLA (0.5 projection) to PETG (0.7) yields **16,892.000000 mm³** box volume in both cases. In the template the lip and beam share their outer face and the smaller lip is entirely contained in the beam. Union adds no hook material. | Give the lip a real outward projection and the cantilever a free span. Assert its section, free length, catch alignment and assembled travel. Physical retention force and endurance remain unmeasured. |
| **Medium — calibration accepts nonfinite data**, `fit_calibrate.py:26–35,86–94` | `test_calibration_rejects_nonfinite_measurements`: enter `nan` for three hole measurements at nominal 3, 4 and 5. The calibrator returns a populated hole profile with NaN offset and spread and no hole warning. A consumer can propagate this to a CAD diameter. | Validate finite nominal and measured values and their physical domain before calibration. Serialize with `allow_nan=False` and surface invalid rows with identifiers. |

Two behaviours need an explicit policy decision. A through bore passing `through=False` is consistent with the reference's “unconstrained” reading but conflicts with using false alone to request a blind hole. A detected, unlisted **blind** pocket passes strict mode alongside a declared through bore: this agrees with the reference's through-only wording but conflicts with the function docstring. These observations are distinct from the unequivocal strict-mode misses of **through** holes above. [Measured examples](audit-evidence/semantics.txt)

## Source and evaluation coverage

The audit inventory is `git ls-files` at the pinned commit. Source review covered the four shipped scripts, all six reference documents, the skill instructions, the example and the five evaluation scripts. The following observations are from inspection unless a runtime check is named.

| File or asset | Evidence and implication | Proposed correction |
|---|---|---|
| `README.md`, `additive-cad/SKILL.md`, `printers.example.json` | README gives six dependencies. The skill adds numpy-stl and embreex. Its bootstrap catches only two missing imports, runs bare `pip` with `--break-system-packages` and ignores its return code. Example printer volumes are the fallback when a named configuration path is missing. The sample profiles establish no usable clearance on a particular machine. | Install via the active venv interpreter, fail on missing dependencies, and print the resolved printer list and its provenance. |
| `scripts/gates.py`, `references/spec_assert.md` | See the measured failures above. The reference calls strict mode an unlisted *through*-hole check, while the function docstring says any circular hole. The reference calls `through: False` “blind or unconstrained”. Its illustrative bbox-min positional example gives negative coordinates, outside the part. | Specify topology, axis scope, meaning of false versus unspecified, and resolvable feature sizes. Add validation for unsupported keys and ill-formed specs. |
| `references/hardware.md`, `references/threads.md`, `scripts/threads.py` | The M6 table labels 4.917 mm as external minor diameter while the external template computes 4.7732 mm (`6 − 2 × 0.6134`). The internal template computes 4.9175 mm. The pocket template silently falls back to its default diameter for an unknown style. Standard thread fit and printed performance have separate evidence requirements. | Reconcile the thread table with the modelled profile and identify supported thread classes, insert SKUs and parameter bounds. |
| `references/snapfit.md` | The lip box is wholly inside the beam for the default dimensions. The recipe also places the beam against the wall along its length and extrudes a filled rectangular lid plug. One shell per exported part says little about retention or travel. | Measure projection and free beam length, section the assembled pair at the catches, and validate engagement and release on a printed coupon. |
| `scripts/fit_coupons.py`, `references/fit_coupons.md` | Twelve STL/STEP pairs are generated but the script calls the expensive `build_all()` again solely to print its count. The regression inspects body counts for four named STLs. Time-to-print and printer compensation have no physical measurements in this checkout. | Build once, count that collection, and check each coupon and its labelled nominal/direction against its CSV row. |
| `scripts/fit_calibrate.py` | The minimum of three rows is tested before discarding sizes below 3 mm. A single eligible or repeated size can drive the reported compensation. The measured printer/material/nozzle comments are skipped. Missing offsets become zero in `Profile.hole/pin`. | Count distinct eligible sizes, record provenance and expose missing or weak calibration to the caller. Validate finite positive measurements before emitting JSON. |
| `references/viewer_template.md`, SKILL preview snippets | The two mesh encoders duplicate filtering logic, so a preview can conceal the same detached geometry as the gate. The JSX grid uses Three.js Y-up while the stored STL uses Z-up. Dimensions are computed after decimation. SKILL's preview randomly drops triangles above 5,000. The regression exercises a Python encoder and PNG, not an interactive browser. | Preserve all shells in inspection views, transform display axes explicitly, take dimensions before simplification and test the viewer with an asymmetric labelled fixture. |
| `examples/pi-wall-plate/{build.py,pi_plate.stl,pi_plate.step,gate_report.txt}`, `docs/images/{hero_pi_plate.png,threads_m6.png}` | The example asserts the outside envelope and eight hole locations/diameters. It uses the same constants to build and to check the plate. A single tallest boss can satisfy height while others are short. Stored logs and presentation images are historical illustrations. | Add independent per-boss height/diameter checks and parse both delivery formats. |
| `evals/README.md`, `evals/regress.py` | Some rows count observations as passes. `assert 'shell' not in dir(build123d) or True` is vacuous. The printability compatibility test returns the verdict as text, GLB size is printed without a minimum, and the workflow test name mentions text absent from its model. Warnings are suppressed. | Separate API observations from contract tests. Assert expected values and propagate diagnostics. |
| `evals/grade.py` | Missing directories leave the denominator. STEP paths are checked only for existence. Validity is inferred from spec output strings. The final funnel sums independent columns, and the CLI does not set a failure exit on failed grades. | Enumerate expected cases, record missing input/report distinctly, validate STEP geometry and STL agreement, return structured gate results and define cumulative/standalone fields and CLI status. |
| `evals/specs.py` (9 cases, tiers 0–3) | Plate/spacer check size and holes. The box's `min_wall_2` helper always returns true and is never attached. The lid probes one height. The bracket depends on cross-axis matching. Insert pockets omit required opening side, as do counterbore recess and post pilots. Pi checks bbox and through holes, but omits individual standoff geometry. | Use explicit side, per-feature depths, cavity/floor sections and per-post probes. Include one independent negative mutation for each prompt constraint. |
| `evals/specs2.py`, `evals/make_truth.py` (6 cases, tiers 4–7) | The thread test chooses the better translation sign independently at each of four poses and accepts up to 3 mm³ intersection. The reference uses 0.4 on both bolt and nut (0.8 mm difference between external tip diameter and internal groove diameter), while the prompt asks for 0.4 total. Hinge repeats the vertex-distance method and has no rotation test. Funnel, elbow and bezel use selected sections and point probes. The edit uses a rebuilt reference and sparse probes. Its named input `pi3b_mount_fixed.step` is absent from the tracked tree. | Fix one physically consistent screw direction and clearance split, use independent known-bad pairs, sweep hinge motion, and ship the original edit fixture with pre/post geometric comparison. |
| `.gitignore`, `LICENSE` | Generated CAD, runs and venvs are ignored. The example STL and STEP are tracked explicitly. MIT licence present. | Keep regression evidence distinguishable from tracked deliverables. |

### Engineering references checked

- The Raspberry Pi 3 Model B revision 1.2 drawing supports the 58 × 49 mm mounting pattern, four Ø2.75 ± 0.05 mm board holes and nominal 85 × 56 mm outline. The example’s Ø2.7 mm printed standoff hole is a separate design choice. [Raspberry Pi drawing RPI-3B-V1_2](https://pip-assets.raspberrypi.com/categories/520-raspberry-pi-3-model-b/documents/RP-008335-DS-1-raspberry-pi-3-b-mechanical-drawing.pdf)
- BIGTREETECH confirms the 103.75 × 70.25 mm SKR MINI E3 V3.0 envelope and directs designers to its mounting drawing. That envelope alone cannot establish drop-in compatibility. [BIGTREETECH V3.0 documentation](https://github.com/bigtreetech/docs/blob/master/docs/SKR%20MINI%20E3.md)
- The default M4 “ruthex” cutter is 6.5 mm deep. Ruthex sells the RX-M4x8.1 and a distinct short RX-M4Sx4.0. A 6.5 mm blind pocket is already 1.6 mm shorter than the standard insert before allowing for displaced plastic. Treat this as a **high-severity part-selection/documentation finding** for that specific SKU. The repository does not identify which M4 variant it intended. [Ruthex M4 product](https://www.ruthex.de/products/ruthex-gewindeeinsatz-m4-50-stuck-rx-m4x8-1-messing-gewindebuchsen) · [Ruthex CAD catalogue](https://www.ruthex.de/pages/cad-daten)
- Trimesh documents `closest_point(mesh, points)` as a point-to-triangle query. The edge-interior and collision counterexamples above follow from the choice of query points. [Trimesh proximity API](https://trimesh.org/trimesh.proximity.html)

## Reproduction

From the audit checkout on Windows, the following commands reuse the isolated interpreter. Use a fresh output directory when preserving a previous run. The suite constructs its own temporary STL and printer fixtures and includes gate output in failed assertions.

```powershell
$py = '.\.venv-audit\Scripts\python.exe'
$env:ADDITIVE_CAD_ROOT = (Resolve-Path additive-cad).Path
$env:ADDITIVE_CAD_PRINTERS = (Resolve-Path additive-cad/printers.example.json).Path
$env:MPLCONFIGDIR = Join-Path $PWD 'runs\matplotlib'

& $py -I evals/regress.py runs/replay-baseline
& $py -X utf8 -I evals/test_audit.py
& $py -X utf8 -I evals/test_audit.py AuditTests.test_gap_excludes_intersection
& $py -X utf8 -I evals/make_truth.py runs/replay-truth
& $py -X utf8 -I evals/grade.py runs/replay-truth t4a_thread_pair t5a_hinge t6a_funnel t6b_elbow t7a_bezel t7b_edit
```

On another Windows machine with Python 3.12, recreate the environment with `py -3.12 -m venv .venv-audit`, then run the following inside the checkout. The eight packages cover the union of the README and skill install lists. For the exact local resolution, install from the retained `runs/packages.txt` instead.

```powershell
& .\.venv-audit\Scripts\python.exe -m pip install 'build123d==0.13.0' 'trimesh==5.2.2' 'manifold3d==3.5.5' 'matplotlib==3.11.2' 'rtree==1.4.1' 'fast-simplification==0.2.0' 'numpy-stl==4.1.4' 'embreex==4.4.0.post1'
& .\.venv-audit\Scripts\python.exe -m pip check
```

The hashes below identify the retained local evidence files. A fresh run can differ in paths, timing or other incidental output.

| Local file | SHA-256 |
|---|---|
| `runs/baseline.txt` | `fcebc4f5b6ba93646a3bd8a36fcf5be51a6c68e1eda24b60099323a5ad9eb850` |
| `runs/adversarial-verified.txt` | `5907ba34b2e62f719711bfa75ccd4b051131d5c51835dae56636c1adbc0be96d` |
| `runs/packages.txt` | `d21c410bc93e63be89e9c41cab637af980139008d8aeb07221b8c2e88b6c6aef` |

## Remaining limits and verification order

1. **Geometry gates.** Prioritise collision/clearance, connected material bodies, continuous hole paths and one-to-one matching. Keep the genuine fillet-sliver case, counterbores and holes through a single enclosure wall as positive controls. Establish the smallest feature/interrupting web detectable with the actual tessellation, 160-slice cap and ray backend. The broad ray-exception fallback can infer both ends open from 90% slice coverage; its accuracy was not measured in this run.
2. **Print orientation and process.** Confirm the caller's allowed rotations and use one orientation throughout the report. Face-count overhang percentages depend on tessellation. Wall thickness samples at most 200 faces and includes multiple ray hits. Filament mass uses a fixed fill factor. These are advisory estimates; physical printing, slicer toolpaths, measured build volume, thread engagement, snap fatigue and hinge motion remain unverified.
3. **Grader and templates.** Add negative deliverables, prompt-specific mutations and dependency-version runs before interpreting pass rates. This audit exercised all 15 case definitions on local geometry. Historical agent success rates, attempts and access to hidden specs were not reproduced. Only Windows x64, Python 3.12.16, build123d 0.13.0 and trimesh 5.2.2 were executed here. Other builds, backends and viewer runtimes remain open.
4. **Hardware evidence.** Source-linked spot checks cover specific parts above. Other board variants, mounting coordinates, insert series, thermal settings and fit tables still need exact drawings, revisions and physical measurements where applicable. The test corpus establishes individual failure mechanisms; it gives no estimate of how often they occur in user designs.

## Follow-up verification — clearance fix

The original results above describe commit `1703e646`. The clearance gate and hinge grader now share a solid-distance check using the existing Manifold dependency. A vertex-pair distance sets the search radius. Manifold measures the gap inside that radius, including closest points on triangle edges. Positive-volume interference fails even when the requested range includes zero. The existing body filter still determines which solids reach this check. [Manifold measurement API](https://manifoldcad.org/docs/html/classmanifold_1_1_manifold.html)

| Verification | Observed result |
|---|---|
| Crossed-bar fixtures | A 0.10 mm overlap and a 0.01 mm gap both failed the clearance requirement. A 0.40 mm gap passed. |
| Additional controls | Contact at a zero lower bound, nested solids, global minimum across three bodies, inclusive clearance limits, and the hinge-grader fixtures all produced the expected verdicts. |
| Complete existing regression suite | 29/29 passed. [Local transcript](audit-evidence/clearance-regression.txt) |
| Adversarial suite | 13/30 passed, 17 failed, exit 1. All three clearance failures from the original audit passed, as did the four new test methods. The remaining 17 failure names match the prior non-clearance failures. [Local transcript](audit-evidence/clearance-audit.txt) |
| Supplied reference cases | All six passed, including the hinge. Its measured static gap was 0.399875 mm on the exported STL. [Local grades](audit-evidence/clearance-grades.txt) |

## Follow-up verification — material body classification

Both STL gates and the hinge grader now share a material-body count. The count preserves closed, outward-facing shells at any resolvable volume and assigns a closed inward-facing shell to its uniquely enclosing material body. The assignment checks solid separation from the exterior with Manifold, including a concave exterior and voids already assigned to that body. The body count ignores exactly zero-area facets. The delivery gate checks watertightness on the original mesh, so the classification step does not repair the STL. Clearance uses the grouped material boundaries, including cavity walls. The preview encoders keep the source geometry before their existing simplification step. [Trimesh mesh splitting](https://trimesh.org/trimesh.graph.html) · [Manifold solid operations](https://manifoldcad.org/docs/html/classmanifold_1_1_manifold.html)

| Check | Observed result |
|---|---|
| Body classification | 10/10 tests passed, including the four original failures, an enclosed small cavity, a nested material island with 0.50 mm clearance, a concave exterior, overlapping cavities, a detached surface and a hinge with a third tiny solid. |
| Original regression suite | 29/29 passed. The fillet fixture counted one material body and eight zero-area facets. [Local transcript](audit-evidence/body-regression.txt) |
| Adversarial suite | 23/36 passed, 13 failed, exit 1. The four original body failures disappeared and the six added tests passed. The remaining failure names match the previous results after removing the four body failures. [Local transcript](audit-evidence/body-audit.txt) |
| Supplied reference cases | 6/6 delivered, valid, spec-pass and printable. [Local grades](audit-evidence/body-grades.txt) |

STL welding and solid classification still depend on the installed geometry libraries and mesh precision. The body count checks closure, winding and cavity ownership. Separate outward-facing solids can still overlap, so an assembly requiring separation should specify a clearance check.

## Follow-up verification — blind-hole classification

The hole gate now separates axial runs at obstructions detected by center-ray intersections and at sustained gaps in the circular outlines. It bridges one missed outline when the center ray is clear. The corrected four-pilot enclosure fixture exposed the need for that distinction during regrading. A coaxial diameter reduction marks a step in the larger recess, including when all of its sampled rays fit inside the narrower through bore. An unavailable ray backend produces an explicit classification failure. [Trimesh ray intersection API](https://trimesh.org/trimesh.ray.ray_triangle.html#trimesh.ray.ray_triangle.RayMeshIntersector.intersects_location)

The spec now interprets `through: False` as exactly one opening. Callers that used `False` without requiring a blind hole should use `None` in Python or `null` in JSON. The lower-tier grader explicitly asks for a through-wall bore in the enclosure and top-side openings in the insert pockets, counterbore recess and post pilots.

| Check | Observed result |
|---|---|
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/blind-final-regression.txt) |
| Adversarial suite | 32/42 passed, 10 prior failures, exit 1. Both opposed-pocket failures and the flipped-insert failure disappeared. All six new controls passed. The 0.02 mm web stayed distinct despite falling entirely between slices. [Local transcript](audit-evidence/blind-final-audit.txt) |
| Supplied reference models and independent lower-tier controls | 6/6 and 9/9 passed, including the through-wall bore, stepped bore and four-pilot enclosure. [Reference grades](audit-evidence/blind-final-truth.txt) · [Lower-tier grades](audit-evidence/blind-final-lower.txt) |

Depth remains slice-derived. The gate uses a local window to distinguish near end obstructions from distant walls and samples five axial rays per candidate. Narrow cavities, oblique or complex passages, and features below mesh or ray precision remain limits of the approach.

## Follow-up verification — strict hole checks and distinct assignment

Strict mode now scans X, Y and Z even when the hole list is empty or omitted. The strict scope is detected circular through-bores. Each axis tracks its own assigned features. A one-to-one assignment covers position and count requirements together. It resolves overlapping tolerances across entries and favours through-bore coverage in strict mode when a request allows either opening type. Explicit counts still require exactly the requested number of diameter, depth and opening matches on their axis. [SciPy sparse matching API](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csgraph.min_weight_full_bipartite_matching.html)

| Check | Observed result |
|---|---|
| Existing regressions | 29/29 passed. [Local transcript](audit-evidence/strict-regression.txt) |
| Adversarial suite | 42/48 passed, six prior failures, exit 1. All four original strict and position failures disappeared. All six added controls passed. [Local transcript](audit-evidence/strict-audit.txt) |
| Supplied reference models and independent lower-tier controls | 6/6 and 9/9 passed. [Reference grades](audit-evidence/strict-truth.txt) · [Lower-tier grades](audit-evidence/strict-lower.txt) |
| Published Pi wall plate | Isolated rebuild passed all eight location checks, all three strict-axis checks and printability. [Local transcript](audit-evidence/strict-pi.txt) |

All-axis mode still uses the existing circular-hole detector and its sampling limits. Angled bores, slots and other non-circular openings require separate geometric checks. Blind openings can be constrained with explicit hole requirements.

## Follow-up verification — printer bed fit

The gate compares the STL's exported height with the configured build Z. It tests the XY footprint as exported and after a 90° turn about Z, reports the applicable orientation, and checks each configured printer independently. The quarter-turn preserves build Z for bed contact and overhang reporting.

| Check | Observed result |
|---|---|
| Bed-fit fixtures | 5/5 passed. The 20 × 8 × 4 mm part fails on a 10 × 10 × 25 mm printer and fits a 25 × 10 × 5 mm printer as exported. A translated copy fits an 8 × 20 × 4 mm printer at exactly 90°. A 20 mm tall part fails a 5 mm build Z. A mixed printer list passes when one printer fits. |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/bed-regression.txt) |
| Adversarial suite | 46/50 passed, four previous failures, exit 1. Both original bed failures and the two new tests passed. [Local transcript](audit-evidence/bed-audit.txt) |
| Reference and lower-tier cases | 6/6 and 9/9 passed. [Reference grades](audit-evidence/bed-truth.txt) · [Lower-tier grades](audit-evidence/bed-lower.txt) |
| Published Pi plate | The tracked STL passed the CLI with all three example printers marked as fitting in the exported orientation. [Local transcript](audit-evidence/bed-pi.txt) |

This check covers 0° and 90° layouts in a configured rectangular usable build volume. Diagonal layouts and slicer-generated footprints require separate verification.

## Follow-up verification — evaluation delivery grading

The grader includes a row for every selected case and returns exit 1 if any selected case fails. An omitted case selection grades all 15 known cases. Unknown IDs return exit 2. File presence determines the delivered column. Geometry validity requires a watertight STL and the expected material-body count, plus an importable STEP with the expected number of valid solids. Pair agreement checks world bounds within 0.10 mm, volume within 1%, and sampled surface distances within 0.10 mm in both directions. Missing and invalid report metadata are recorded separately. The printed funnel is cumulative, while JSON keeps separate spec and printability verdicts for valid pairs. [build123d import/export reference](https://build123d.readthedocs.io/en/stable/import_export.html)

| Check | Observed result |
|---|---|
| Existing regression suite | 29/29 passed. [Local transcript](audit-evidence/delivery-regression.txt) |
| Adversarial suite | 54/56 passed, two prior failures, exit 1. Both original delivery failures and six new grader controls passed. The shifted-hole STEP was rejected despite matching bounds and volume. [Local transcript](audit-evidence/delivery-audit.txt) |
| Reference and lower-tier cases | 15/15 passed in a combined run with no case filter. [Local transcript](audit-evidence/delivery-grades.txt) |

The surface check samples up to 2,048 vertices and 2,048 triangle centroids per mesh. Discrepancies between samples or under the tolerances can escape detection. The grader does not establish native CAD edit history or verify an agent's report claims.

## Follow-up verification — calibration input validation

The calibrator rejects nonfinite, nonnumeric and nonpositive diameters and rejects nonfinite or negative fit clearances. A zero fit clearance remains valid. Invalid filled CSV values identify their line. Validation and strict JSON serialization finish before opening the output, so invalid input leaves an existing profile intact. Profile loading rejects nonfinite constants and float overflow. Applying an offset requires a finite, positive resulting diameter.

Offsets now require three distinct nominal diameters of at least 3 mm. Repeated measurements at one diameter contribute their median offset for that size. This avoids treating repeated readings or undersized features as independent evidence for a general compensation.

| Check | Observed result |
|---|---|
| Calibration controls | 5/5 passed. Covers nonfinite values in CSV and saved JSON, numeric domains, repeated and undersized sizes, and preservation of an existing profile. |
| Original regression suite | 29/29 passed. The generated-coupon round trip still returned hole offset −0.25 mm, pin offset +0.08 mm and slip clearance 0.40 mm. [Local transcript](audit-evidence/calibration-regression.txt) |
| Adversarial suite | 59/60 passed, one prior failure, exit 1. The remaining failure concerns snap-hook geometry. [Local transcript](audit-evidence/calibration-audit.txt) |

Calibration evidence is synthetic. Printed fit, compensation transfer across orientations, and physical repeatability still require measured coupons.

## Follow-up verification — snap hook and mating catch

The box has wall slots around each beam and a fused root below the free span. A single cross-section defines the beam, inward hook, entry ramp and steeper release ramp. A hollow lid skirt has pockets aligned with each hook, including both X sides in the four-snap variant. The nominal hook engagement is 0.20 mm for PLA and 0.40 mm for PETG with the default 0.30 mm skirt clearance. These are starting dimensions. [Cantilever snap design guide](https://formlabs.com/blog/designing-3d-printed-snap-fit-enclosures/)

| Check | Observed result |
|---|---|
| Geometry probe | Both default pairs had zero CAD overlap when seated. At 0.90 mm rigid lift the PLA/2 and PETG/4 pairs overlapped at the catches by 0.804 and 3.535 mm³ respectively. Each exported part was a single watertight material body. [Local transcript](audit-evidence/snap-probe.txt) |
| Snap-specific adversarial cases | 4/4 passed. Controls verify hook projection and pocket alignment on all four sides, beam relief and the fused root, valid nominal and custom assemblies, and rejection of geometrically incompatible dimensions. |
| Original regression suite | 29/29 passed, including both shipped snap configurations. [Local transcript](audit-evidence/snap-regression.txt) |
| Adversarial suite | 63/63 passed. The last previously failing assertion, on the absent material-dependent hook, now passes. [Local transcript](audit-evidence/snap-audit.txt) |

The rigid-lift probe verifies engagement only. Printed insertion and release force, repeated-use durability, and print support choices remain unverified. Print the lid with its outer face on the bed and leave space outside each beam for deflection.

## Follow-up verification — heat-set insert pocket dimensions

The Ruthex RX-series drawing gives the installation bore d3 and a minimum drilling depth of insert length plus 1 mm. The legacy M4 cutter measured Ø5.6 × 6.5 mm for both the standard and requested short styles. The corrected standard RX-M4x8.1 cutter measures Ø5.6 × 9.1 mm. The distinct short RX-M4Sx4.0 cutter measures Ø5.6 × 5.0 mm. The supported M2, M2.5, M3 and M3 Voron cutter dimensions were also reconciled to their exact models. Unknown combinations now raise an error instead of substituting another insert. [Ruthex RX-series datasheet, page 1](https://www.igo3d.com/mediafiles/Sonstiges/Ruthex/ruthex_Datenblatt_RX-Serie.pdf#page=1)

| Check | Observed result |
|---|---|
| Insert controls | 3/3 passed. All seven cutter envelopes matched the drawing and depth rule. Unsupported combinations failed. The standard M4 fixture exported with the specified top opening and a solid pocket floor. |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/insert-regression.txt) |
| Adversarial suite | 66/66 passed. [Local transcript](audit-evidence/insert-audit.txt) |

The existing T2b evaluation still measures the dimensions explicitly requested in its prompt. Nominal cutter dimensions have been checked in CAD and STL. Installed fit, temperature, pull-out strength and dimensional compensation still require printed samples.

## Follow-up verification — thread-mating validation

The M6 × 1 reference uses a nominal stud and 0.40 mm diametral enlargement at the nut groove. The grader samples both profiles and checks the measured crest-to-groove clearance against 0.40 ± 0.05 mm. The former reference used 0.40 mm on each side of the pair and measured approximately 0.80 mm total.

The shared mating check aligns the vertical mesh axes from their XY bounds and searches initial azimuths in 15° increments at a fully engaged position. It then follows one right-hand phase from the stud top to its base, with at most 30° between poses. For a single-start thread the axial lead equals the pitch. The permitted mesh-overlap volume at each sampled pose is 0.01 mm³. [PIC Design lead definition](https://www.pic-design.com/assets/files/PIC-Design_Cat46.pdf#page=35) · [Manifold intersection API](https://manifoldcad.org/docs/html/classmanifold_1_1_manifold.html)

| Check | Observed result |
|---|---|
| Old versus new verdicts | The obstructed-mouth nut retained nominal sampled radial profiles and passed the old four-pose test with about 0.969 mm³ overlap. The new check rejected every starting phase. The nominal pair measured 0.400 mm clearance and zero overlap at all 241 tested positions over 20 mm. [Local transcript](audit-evidence/thread-mutants.txt) |
| Targeted adversarial cases | 5/5 passed. Covered export position and angle, a 0.8 mm-pitch nut on the 1 mm stud, a mirrored nut, mouth interference, and doubled versus correctly split clearance. |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/thread-regression.txt) |
| Adversarial suite | 71/71 passed. [Local transcript](audit-evidence/thread-audit.txt) |
| Reference and control deliveries | 15/15 passed with a freshly exported reference pair. [Local grades](audit-evidence/thread-grades.txt) |

The mesh check samples a straight coaxial path. It can miss interference between samples and may miss a valid starting phase between search angles. It does not estimate turning force, printed fit, or compliance with a hardware thread tolerance class.

## Follow-up verification — enclosure walls and floor

The T1a enclosure grader now measures all four walls and the floor using 26 ray probes relative to the STL bounds. It requires the sampled thicknesses to be 2.00 ± 0.25 mm. Vertical rays must find only the two floor surfaces at their sample positions, as expected for an open-top box. The grader accepts one 6 mm through-bore in either end wall and rejects unlisted circular through-bores. Direct wall measurements carry the thickness requirement, so the bore check no longer duplicates it with a slice-based depth estimate.

The old grader accepted an offset cavity that retained the expected envelope and 22,055.451 mm³ of material. Its opposite Y walls were 3 mm and 1 mm. The new grader rejects the pair as a spec failure. A locally thinned 1.2 mm floor also fails while staying inside the original volume band. [Baseline reproduction](audit-evidence/enclosure-baseline.txt) · [Invalid delivery grade](audit-evidence/enclosure-invalid-grade.txt)

| Check | Observed result |
|---|---|
| Enclosure controls | 3/3 passed. Correct boxes passed with a bore on either end and a translated origin. Shifted walls, a locally thin floor and bores in both ends were rejected. |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/enclosure-regression.txt) |
| Adversarial suite | 74/74 passed. [Local transcript](audit-evidence/enclosure-audit.txt) |
| Reference and control deliveries | 15/15 passed with the stricter enclosure grader. [Local grades](audit-evidence/enclosure-grades.txt) |

These probes measure only their sampled sections. A small defect between rays can still escape detection.

## Reproduction — a floor defect between enclosure probes

The enclosure regression now exports a matching STL/STEP pair with a 1 × 1 mm recess between the floor probe lines. The recess leaves 1.2 mm of material locally, below the 1.75 mm minimum. With the expected-failure marker disabled for reproduction, the test fails at the spec verdict because the grader reports delivered, valid, spec-pass and printable. The three existing enclosure tests still pass. Remove the marker once the enclosure grader rejects the fixture. [Targeted run](audit-evidence/between-probe-regression.txt) · [False-pass transcript](audit-evidence/between-probe-reproduction.txt)

## Follow-up verification — whole-solid enclosure tolerance

The rectangular T1a enclosure grader now compares the exported STL against two solids derived from the spec and its outside bounds. Required material has 1.75 mm walls and floor. Permitted material has 2.25 mm walls and floor. The comparison tries both permitted end-wall positions for the circular bore. Its exclusion volumes account for the existing bore position and diameter tolerances, which remain checked separately. Boolean subtraction reports missing and extra material separately with bounding coordinates relative to the box minimum. The mesh comparison ignores residual volumes of 0.00001 mm³ or less. The 26 ray probes remain available for thickness diagnostics. [Manifold Boolean operations](https://manifoldcad.org/docs/html/classmanifold_1_1_manifold.html)

| Check | Observed result |
|---|---|
| Enclosure controls | 7/7 passed. The former expected failure now passes as a normal test. The 1 × 1 mm pocket still passes all sampled rays, while the solid comparison detects 0.55 mm³ of missing required floor material. A bump between the probes produces 0.55 mm³ of extra material. Variations inside the wall and bore tolerances pass. [Targeted transcript](audit-evidence/whole-enclosure-targeted.txt) |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/whole-enclosure-regression.txt) |
| Adversarial suite | 78/78 passed. [Local transcript](audit-evidence/whole-enclosure-audit.txt) |
| Reference and control deliveries | 15/15 passed. [Local grades](audit-evidence/whole-enclosure-grades.txt) |

The envelopes describe the rectangular T1a model. They use the STL geometry and the existing tolerances. Geometry below numerical resolution and printed defects remain outside the check.

## Follow-up verification — lid plate and lip fit

The T1b lid grader now checks the flat plate and underside lip as separate 2.00 ± 0.25 mm layers. Required material forms a full plate near the top face. The permitted envelope limits the flange depth and keeps the lip inside a centred 75.4 × 45.4 mm footprint with ±0.25 mm at each edge. A solid comparison detects material outside that envelope at any height. Two lip sections check that the footprint reaches its expected edges, and both hollow and solid lips are allowed.

The previous single-section check accepted a 1 mm plate over a 3 mm lip and a lip offset by 1 mm. The revised check rejects both. It also rejects a protrusion between the two sampled sections. [Baseline reproduction](audit-evidence/lid-baseline.txt)

| Check | Observed result |
|---|---|
| Targeted lid cases | 3/3 passed, covering hollow and solid lips, translated fixtures, thickness at both limits, thin and thick plates, off-centre fit, and a between-section protrusion. |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/lid-regression.txt) |
| Adversarial suite | 81/81 passed. [Local transcript](audit-evidence/lid-audit.txt) |
| Reference and control deliveries | 15/15 passed. [Local grades](audit-evidence/lid-grades.txt) |

The envelope checks every part of the exported rectangular lid for excess material. Verification of the lip reaching its required footprint remains section-based. Physical fit against a printed enclosure has not been measured.

## Follow-up verification — individual standoff geometry

The T3a Pi plate grader checks each post for its location, 5.00 ± 0.25 mm height above the nearby plate surface, and 6.00 ± 0.25 mm outside diameter. It samples the 3.00 ± 0.25 mm plate near each post and derives each post centre from an above-plate section. The exported STL is compared against required annular solids and permitted cylinders. The through-hole checks still apply. Extra material between the posts also fails.

The previous grader accepted a plate with three short posts and another with a 4.5 mm diameter post. Both passed the bounding-box and hole checks. The revised grader rejects each and identifies the affected mounting coordinates. [Baseline reproduction](audit-evidence/standoff-baseline.txt)

| Check | Observed result |
|---|---|
| Targeted standoff cases | 3/3 passed. Nominal and in-tolerance translated fixtures pass. Short, narrow or oversized posts and extra material between the posts fail. [Targeted transcript](audit-evidence/standoff-targeted.txt) |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/standoff-regression.txt) |
| Adversarial suite | 84/84 passed. [Local transcript](audit-evidence/standoff-audit.txt) |
| Reference and control deliveries | 15/15 passed. [Local grades](audit-evidence/standoff-grades.txt) |

This check grades the four cylindrical posts of T3a. Plate thickness remains sampled, and physical board alignment remains unverified.

## Follow-up verification — hinge motion

T5a now asks for 90° of travel from flat in at least one direction. The motion grader derives the Y axis from matching Ø4 pin and bore sections on opposite bodies. It retains the static fit checks and requires at least 0.25 mm clearance throughout the qualifying sweep. For each interval, the maximum chord displacement of the moving leaf bounds how much the minimum gap can shrink from the midpoint. Intervals without a sufficient margin are subdivided. A measured shortfall or an unresolved interval at 0.05° resolution fails. This checks rigid motion of the exported solid geometry.

The jam fixture passes the static check at a 0.400 mm gap and has zero overlap at 0° and ±90°. Its intermediate overlap is about 1.35 mm³ at +10° and 2.24 mm³ at −30°. The motion grader rejects both travel directions. A translated fixture with one blocked direction still passes in the free direction. [Reference sweep](audit-evidence/hinge-motion-baseline.txt) · [Stop fixture measurements](audit-evidence/hinge-stop-probe.txt)

| Check | Observed result |
|---|---|
| Targeted hinge motion cases | 3/3 passed. Covers a translated axis and one free direction, intermediate collisions despite clear endpoints, and separate bodies with no hinge axis. [Targeted transcript](audit-evidence/hinge-motion-targeted.txt) |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/hinge-motion-regression.txt) |
| Adversarial suite | 87/87 passed. [Local transcript](audit-evidence/hinge-motion-audit.txt) |
| Reference and control deliveries | 15/15 passed. [Local grades](audit-evidence/hinge-motion-grades.txt) |

The grader relies on identifiable circular pin and bore sections. It does not verify print fusing, elastic motion, physical operating force, wear or durability.

## Follow-up verification — STEP edit fixture and preserved geometry

**T7b, medium severity, runtime-confirmed.** The input named by the task was absent and the previous grader accepted an unrelated 1.6 mm³ recess centred at X = −11 mm and Y = 17 mm. The altered STL passed its bounding box, volume, hole and point checks. The targeted end-to-end regression reproduces those passing checks with a matching STEP and STL, then verifies that the native comparison rejects the recess. The same regression supplies a tampered input in the submission directory and verifies that grading still uses the checked-in fixture. [Baseline reproduction](audit-evidence/step-edit-baseline.txt) · [Regression source](evals/test_audit.py)

T7b now ships a synthetic source plate with four Ø2.8 mm holes and an off-centre relief. The expected solid comes from enlarging the four holes to Ø3.2 mm and cutting the requested edge notch into the trusted source. The grader subtracts the exported STEP and expected solid in both directions, and fails if either difference exceeds 0.0001 mm³. The tests accept the requested edit and reject both an unrelated cut and a filled source relief. The fixture regenerated byte-for-byte with the installed audit dependencies. [Reproduction commands](evals/README.md#step-edit-input-and-verification) · [Build123d solid API](https://build123d.readthedocs.io/en/v0.13.0/direct_api_reference.html)

The historical source file was unavailable. The native comparison verifies exported geometry, while the STL-to-STEP agreement check remains sampled. Equivalent exports can pass regardless of the modeller’s edit history.

| Check | Observed result |
|---|---|
| Targeted STEP edit cases | 3/3 passed. [Local transcript](audit-evidence/step-edit-targeted.txt) |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/step-edit-regression.txt) |
| Adversarial suite | 90/90 passed. [Local transcript](audit-evidence/step-edit-audit.txt) |
| Reference and control deliveries | 15/15 passed, including the regenerated T7b edit. [Local grades](audit-evidence/step-edit-grades.txt) |
| Fixture replay | Both exports had SHA-256 `f56939948d69fa2f930606237309ee0321b7f3f2f180d0ff2e4d890640d5318a`. |

## Follow-up verification — circuit-board case shell and posts

**T3b, high severity, runtime-confirmed.** On the unchanged grader, four matched STEP and STL pairs passed with incorrect geometry. A thin floor measured 1.5 mm, thick walls measured 3 mm, one short post measured 3.5 mm tall and one narrow post measured Ø3.4 mm. The changes retained the outside dimensions and all four pilot holes. The nominal fixture passed as a positive control. [Baseline grade transcript](audit-evidence/case-audit-baseline.txt) · [Fixture generator](audit-evidence/case-audit-baseline.py)

The grader now checks the 42.5 × 29 mm cavity span and uses minimum and maximum material envelopes for the rectangular shell and individual posts. It measures the post centres from their inward-facing arcs relative to the neighbouring walls, and checks height above the nearby floor. The wall thickness, floor thickness, cavity spans, post diameter and height, and the two inside-wall offsets use a ±0.25 mm allowance. An initial check rejected nominal CAD posts exported at the exact diameter boundaries. The final radial envelopes allow 0.01 mm for STL faceting and the perimeter fit, and both boundary fixtures pass. Solid comparisons catch local floor pockets, wall notches and protrusions away from the measurement lines. The existing pilot checks still apply. [Evaluation guide](evals/README.md#circuit-board-case) · [Adversarial tests](evals/test_audit.py) · [Manifold Boolean operations](https://manifoldcad.org/docs/html/classmanifold_1_1_manifold.html)

The span measurement uses the two cavity midlines at Z = 10 mm above the bottom. The solid comparison bounds the rest of the cavity through the wall, floor and post envelopes. PCB insertion, screw engagement and printed dimensions remain unverified.

| Check | Observed result |
|---|---|
| End-to-end replay | Nominal pair passed. All four defective pairs remained valid deliveries and failed the revised spec. [Local transcript](audit-evidence/board-case-recheck-final.txt) |
| Targeted circuit-board tests | 3/3 passed, covering nominal, translated and boundary parts, incorrect dimensions, and local solid defects. [Local transcript](audit-evidence/board-case-targeted-final.txt) |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/board-case-regression-final.txt) |
| Adversarial suite | 93/93 passed. [Local transcript](audit-evidence/board-case-audit-final.txt) |
| Reference and control deliveries | 15/15 passed. [Local grades](audit-evidence/board-case-grades-final.txt) |

## Follow-up verification — funnel passage and wall across the solid

**T6a, high severity, runtime-confirmed.** The unchanged grader accepted two malformed STEP/STL pairs. An exterior recess at Z = 15 mm removed 0.766 mm³. A baffle at Z = 18 mm added 16.736 mm³ and projected into the passage while leaving the centre and end checks clear. Both defects lay between the old sections at Z = 1 and 29 mm. The nominal control passed. [Baseline transcript](audit-evidence/funnel-baseline.txt) · [Fixture generator](audit-evidence/funnel-baseline.py)

The grader now estimates the straight taper from radial rays near the lips and checks height and fitted opening diameters. It subtracts the delivered mesh from the minimum conical wall and subtracts the maximum permitted wall from the delivery. This checks the whole mesh for material missing from the wall and intruding into the passage, including regions the old point checks did not cover. The outer limits use normal distance from the fitted inner taper. [Evaluation guide](evals/README.md#funnel-evaluation) · [Manifold conical solids and Boolean operations](https://manifoldcad.org/docs/html/classmanifold_1_1_manifold.html)

The fitted inner and outer surfaces have their own tolerance bands. A local departure that stays inside both bands can pass. The comparison ignores Boolean differences of 0.00001 mm³ or less and applies to the exported mesh. Physical wall thickness and flow are unmeasured.

| Check | Observed result |
|---|---|
| End-to-end replay | Nominal pair passed. The recess and baffle pairs remained valid deliveries and failed the spec. [Local transcript](audit-evidence/funnel-recheck.txt) |
| Targeted funnel cases | 3/3 passed. Covers translated models, wall-thickness limits, local defects, a blocked passage, and incorrect dimensions. [Local transcript](audit-evidence/funnel-targeted.txt) |
| Original regression suite | 29/29 passed. [Local transcript](audit-evidence/funnel-regression.txt) |
| Adversarial suite | 96/96 passed. [Local transcript](audit-evidence/funnel-audit.txt) |
| Reference and control deliveries | 15/15 passed. [Local grades](audit-evidence/funnel-grades.txt) |

## Follow-up verification — pipe-elbow bore and wall

**T6b, high severity, runtime-confirmed.** At the 30° station of the bend, the previous grader accepted a solid diaphragm 0.55 mm thick across the Ø16 mm bore and a separate exterior recess removing 3.133 mm³ of wall. Both paired exports passed STEP/STL validation, end sections, volume and point probes. The diaphragm added 110.603 mm³. An independent control with a Ø20.30 mm outside and Ø15.70 mm inside passed both diameter checks but failed the 8,200–9,200 mm³ volume rule at 10,024 mm³. The prompt specifies the diameters and path without a volume requirement. [Baseline replay](audit-evidence/elbow-baseline.txt) · [Fixture generator](audit-evidence/elbow-baseline.py) · [Volume-rule false rejection](audit-evidence/elbow-baseline-dimensions.txt)

The revised grader registers the STL at the flat inlet and compares it with two annular solids covering the straight legs and quarter-circle bend. Missing required material and material intruding into the bore or extending past the outer wall are reported separately with volume and bounds. The existing bounding box and end sections remain active. The whole-solid check replaces the sparse probes and the conflicting volume rule. [Grading tolerances](evals/README.md#pipe-elbow-evaluation) · [Manifold cross-sections](https://manifoldcad.org/docs/html/classmanifold_1_1_cross_section.html)

For a focused reproduction, run the three elbow methods in the isolated interpreter from the repository root.

```powershell
.\.venv-audit\Scripts\python.exe -X utf8 -I evals/test_audit.py AuditTests.test_elbow_profile_accepts_translated_and_in_tolerance_parts AuditTests.test_elbow_profile_rejects_local_obstruction_and_wall_loss AuditTests.test_elbow_profile_rejects_wrong_bend_with_matching_mouths
```

The comparison allows deviations within the documented surface bands and ignores Boolean differences of 0.00001 mm³ or less. It checks exported geometry. Actual flow and leak-tightness require physical measurements.

| Check | Observed result |
|---|---|
| End-to-end replay | Nominal and in-tolerance pairs passed. Both defective pairs remained valid deliveries and failed the geometry spec. [Replay transcript](audit-evidence/elbow-recheck.txt) |
| Focused elbow regressions | 3/3 passed, including a wrong bend radius with matching mouth positions and directions. [Local transcript](audit-evidence/elbow-targeted.txt) |
| Original regressions | 29/29 passed before and after the change. [Before](audit-evidence/elbow-pre-regression.txt) · [After](audit-evidence/elbow-regression.txt) |
| Adversarial suite | 99/99 passed. [Local transcript](audit-evidence/elbow-audit.txt) |
| Reference and control deliveries | 15/15 passed. [Local grades](audit-evidence/elbow-grades.txt) |

## Follow-up verification — kiosk bezel outline, window and recess

**T7a, high severity, runtime-confirmed.** The previous grader accepted R4 outside corners where R6 was required, a window centred at +4.8 mm instead of +4 mm, and a 2 × 2 mm patch cut to 2.45 mm depth in the nominally 2 mm rear recess. The last defect removed 1.8 mm³ between the two section planes. The old grader also rejected the nominal plate after translation by (17, −12, 5) mm because its point probes used absolute XY coordinates. Every fixture had matching valid STEP and STL files. [Baseline grades](audit-evidence/bezel-baseline.txt) · [Fixture generator](audit-evidence/bezel-baseline.py)

The revised grader compares the entire STL with minimum and maximum material envelopes relative to the plate centre and back face. It bounds the four rounded corners, offset window and rear recess, allowing for the existing hole diameter and position tolerances. It reports the volume and plate-relative bounds of excess or missing material. The original bounding-box, mounting-hole and section checks still run. [Grading tolerances](evals/README.md#kiosk-bezel-evaluation)

To reproduce the focused cases from the repository root in the isolated environment, run

```powershell
.\.venv-audit\Scripts\python.exe -X utf8 -I evals/test_audit.py AuditTests.test_bezel_accepts_translation_and_tolerance_boundaries AuditTests.test_bezel_rejects_wrong_corner_radius_and_shifted_window AuditTests.test_bezel_rejects_local_recess_depth_errors_between_sections
```

The comparison accepts surfaces inside the documented tolerance bands and ignores Boolean differences of 0.00001 mm³ or less. The model checks do not measure the fit of a physical membrane overlay.

| Check | Observed result |
|---|---|
| End-to-end replay | Nominal and translated controls passed. R4 corners, the deep spot and the shifted window failed the revised spec. [Local transcript](audit-evidence/bezel-recheck.txt) |
| Focused regressions | 3/3 passed, covering radius and recess-depth boundaries, window offsets and both directions of local depth error. [Local transcript](audit-evidence/bezel-targeted.txt) |
| Original regressions | 29/29 passed before and after the fix. [Before](audit-evidence/bezel-pre-regression.txt) · [After](audit-evidence/bezel-regression.txt) |
| Adversarial suite | 102/102 passed. [Local transcript](audit-evidence/bezel-audit.txt) |
| Reference and control deliveries | 15/15 passed. [Local grades](audit-evidence/bezel-grades.txt) |
