from pathlib import Path
import subprocess, sys
from build123d import Box, Pos, export_step, export_stl
def bezel(radius=6, depth=2, window_y=4):
    from build123d import Axis, Box, Cylinder, Pos, fillet
    plate = Pos(0, 0, 1.5) * Box(120, 80, 3)
    plate = fillet(plate.edges().filter_by(Axis.Z), radius)
    plate -= Pos(0, 0, (depth - 1) / 2) * Box(100, 60, depth + 1)
    plate -= Pos(0, window_y, 1.5) * Box(84, 44, 5)
    for x in (-54, 54):
        for y in (-34, 34):
            plate -= Pos(x, y, 1.5) * Cylinder(2.25, 5)
    return plate

nominal = bezel()
for name, part in (
    ("nominal", nominal), ("radius4", bezel(radius=4)),
    ("deep-spot", nominal - Pos(46, 13, 2.0) * Box(2, 2, 0.90)),
    ("shifted-window", bezel(window_y=4.8)), ("translated", Pos(17,-12,5) * nominal),
):
    d = Path("runs/bezel-baseline") / name / "t7a_bezel"
    d.mkdir(parents=True, exist_ok=True)
    export_step(part, d / "t7a_bezel.step")
    export_stl(part, d / "t7a_bezel.stl")
    r = subprocess.run([sys.executable, "-X","utf8","-I","evals/grade.py", str(d.parent),"t7a_bezel"],
                       capture_output=True, text=True, encoding="utf8")
    print(f"{name}: exit {r.returncode}\n{r.stdout}{r.stderr}", flush=True)
