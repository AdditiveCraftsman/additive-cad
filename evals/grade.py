"""Grade delivered STL/STEP pairs against the hidden specifications."""
import argparse
from contextlib import redirect_stdout
import io
import json
import math
import os
from pathlib import Path
import sys

import numpy as np
import trimesh
from build123d import import_step

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("ADDITIVE_CAD_ROOT", HERE.parent / "additive-cad"))
sys.path[:0] = [str(HERE), str(ROOT / "scripts")]

import gates
from specs import CASES
from specs2 import CASES2


BOUNDS_TOL_MM = 0.10
SURFACE_TOL_MM = 0.10
VOLUME_REL_TOL = 0.01
SURFACE_SAMPLES = 2048


def _sample_surface(mesh):
    """Sample vertices and triangle interiors reproducibly."""
    groups = (mesh.vertices, mesh.triangles_center)
    return np.vstack([points[np.linspace(0, len(points) - 1,
                                         min(len(points), SURFACE_SAMPLES), dtype=int)]
                      for points in groups])


def _validate_pair(stl_path, step_path, count):
    try:
        mesh = trimesh.load_mesh(stl_path)
        if not mesh.is_watertight:
            return f"{stl_path.name}: mesh is not watertight"
        bodies, _ = gates.material_bodies(mesh)
        if len(bodies) != count:
            return f"{stl_path.name}: {len(bodies)} material bodies, expected {count}"
    except Exception as error:
        return f"{stl_path.name}: cannot validate STL ({error})"

    try:
        if step_path.stat().st_size == 0:
            return f"{step_path.name}: STEP file is empty"
        shape = import_step(str(step_path))
        solids = shape.solids()
        if not shape.is_valid or len(solids) != count or any(solid.volume <= 0 for solid in solids):
            return f"{step_path.name}: expected {count} valid positive-volume STEP solids, found {len(solids)}"
        bounds = shape.bounding_box()
        if not np.allclose([tuple(bounds.min), tuple(bounds.max)], mesh.bounds, atol=BOUNDS_TOL_MM, rtol=0):
            return f"{step_path.name}: STEP/STL bounds differ by more than {BOUNDS_TOL_MM:g} mm"
        if not math.isclose(shape.volume, mesh.volume, rel_tol=VOLUME_REL_TOL):
            return f"{step_path.name}: STEP/STL volumes differ ({shape.volume:.3f} vs {mesh.volume:.3f} mm³)"
        vertices, faces = shape.tessellate(tolerance=0.01)
        step_mesh = trimesh.Trimesh(vertices=[tuple(v) for v in vertices], faces=faces)
        if not len(step_mesh.faces):
            return f"{step_path.name}: empty STEP tessellation"
        for source, target in ((mesh, step_mesh), (step_mesh, mesh)):
            _, distances, _ = trimesh.proximity.closest_point(target, _sample_surface(source))
            if not np.all(np.isfinite(distances) & (distances <= SURFACE_TOL_MM)):
                return (f"{step_path.name}: STEP/STL sampled surfaces differ by more than "
                        f"{SURFACE_TOL_MM:g} mm (measured {distances.max():.4g} mm)")
    except Exception as error:
        return f"{step_path.name}: cannot validate STEP ({error})"
    return None


def _read_report(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return "missing", "?"
    except (ValueError, OSError):
        return "invalid", "?"
    if not isinstance(data, dict):
        return "invalid", "?"
    return "present", data.get("attempts", "?")


def _run_gate(gate, *args):
    output = io.StringIO()
    try:
        with redirect_stdout(output):
            passed = bool(gate(*args))
    except Exception as error:
        return False, [f"{gate.__name__}: {error}"]
    failures = [line.strip() for line in output.getvalue().splitlines()
                if line.startswith("FAIL ") or "*** FAIL:" in line]
    return passed, failures


def _grade_case(run, case):
    case_id = case["id"]
    directory = run / case_id
    names = case.get("files") or [None]
    specs = case.get("specs") or {None: case["spec"]}
    stems = {name: case_id if len(names) == 1 else f"{case_id}_{name}" for name in names}
    paths = {name: directory / f"{stem}.stl" for name, stem in stems.items()}
    steps = {name: directory / f"{stem}.step" for name, stem in stems.items()}
    missing = [path.name for path in [*paths.values(), *steps.values()] if not path.is_file()]
    report, attempts = _read_report(directory / "report.json")
    row = dict(id=case_id, tier=case["tier"], delivered=not missing,
               valid=False, spec=False, printable=False, report=report, attempts=attempts)
    if missing:
        row["detail"] = "missing " + ", ".join(missing)
        return row

    issues = []
    for name in names:
        error = _validate_pair(paths[name], steps[name], specs[name].get("bodies", 1))
        if error:
            issues.append(error)
    if issues:
        row["detail"] = " | ".join(issues)
        return row
    row["valid"] = True

    spec_pass, print_pass = True, True
    for name in names:
        path = paths[name]
        requirements = specs[name]
        spec_ok, spec_failures = _run_gate(gates.assert_spec, str(path), requirements)
        print_ok, print_failures = _run_gate(
            gates.analyze_printability, str(path), requirements.get("bodies", 1))
        spec_pass &= spec_ok
        print_pass &= print_ok
        issues.extend(f"{path.name}: {failure}" for failure in spec_failures + print_failures)
    checks = [(check, paths if case.get("files") else str(paths[None])) for check in case.get("extra", [])]
    checks.extend((check, steps) for check in case.get("step_checks", []))
    for check, inputs in checks:
        try:
            passed, message = check(inputs)
        except Exception as error:
            passed, message = False, f"{check.__name__}: {error}"
        spec_pass &= bool(passed)
        if not passed:
            issues.append(message)

    row.update(spec=spec_pass, printable=print_pass, detail=" | ".join(issues))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="existing evaluation output directory")
    parser.add_argument("cases", nargs="*", help="case IDs to grade, or all cases if omitted")
    args = parser.parse_args()
    cases = {case["id"]: case for case in CASES + CASES2}
    unknown = sorted(set(args.cases) - cases.keys())
    if unknown:
        parser.error("unknown case IDs: " + ", ".join(unknown))
    if not args.run.is_dir():
        parser.error(f"run directory does not exist: {args.run}")
    selected = set(args.cases) or cases.keys()
    rows = [_grade_case(args.run, case) for case_id, case in cases.items() if case_id in selected]

    print(f"{'case':16} {'T':>2} {'deliv':>5} {'valid':>5} {'spec':>5} {'print':>5} {'report':>7} {'att':>4}  detail")
    stages = ("delivered", "valid", "spec", "printable")
    for row in rows:
        flags = " ".join(f"{'Y' if row[stage] else 'n':>5}" for stage in stages)
        print(f"{row['id']:16} {row['tier']:>2} {flags} {row['report']:>7} "
              f"{str(row['attempts']):>4}  {row['detail']}")

    cumulative = rows
    totals = []
    for stage in stages:
        cumulative = [row for row in cumulative if row[stage]]
        label = "spec-pass" if stage == "spec" else stage
        totals.append(f"{label} {len(cumulative)}/{len(rows)}")
    print("\nfunnel: " + ", ".join(totals))
    (args.run / "grades.json").write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    return 0 if len(cumulative) == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
