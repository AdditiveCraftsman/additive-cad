from pathlib import Path
import subprocess, sys
from build123d import Box, Pos, Rot, Cylinder, export_step, export_stl, import_step
part = import_step("runs/funnel-models/t6b_elbow/t6b_elbow.step")
for name, solid in (
    ("nominal", part),
    ("blocked", part + Pos(4.019237886, 0, 30) * Rot(Y=30) * Cylinder(8.7, 0.55)),
    ("recess", part - Pos(4.019237886, 10, 30) * Box(2, 1.6, 2)),
):
    d = Path("runs/elbow-baseline") / name / "t6b_elbow"
    d.mkdir(parents=True, exist_ok=True)
    export_step(solid, d / "t6b_elbow.step")
    export_stl(solid, d / "t6b_elbow.stl")
    r = subprocess.run([sys.executable, "-X","utf8","-I","evals/grade.py", str(d.parent),"t6b_elbow"],
                       capture_output=True, text=True, encoding="utf8")
    print(f"{name}: exit {r.returncode}, volume change {solid.volume-part.volume:.4f} mm³\n{r.stdout}{r.stderr}", flush=True)
