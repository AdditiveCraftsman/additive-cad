from pathlib import Path
import subprocess
import sys
from build123d import Align, Box, Cone, Pos, export_step, export_stl

align = (Align.CENTER, Align.CENTER, Align.MIN)
funnel = Cone(7.24, 22.24, 30, align=align) - Cone(5, 20, 30, align=align)
fixtures = {
    "nominal": funnel,
    "outer-recess": funnel - Pos(15.05, 0, 15) * Box(1.6, 2, 0.8),
    "inner-baffle": funnel + Pos(11, 0, 18) * Box(8, 3, 0.8),
}
for name, solid in fixtures.items():
    directory = Path("runs/funnel-baseline") / name / "t6a_funnel"
    directory.mkdir(parents=True, exist_ok=True)
    export_step(solid, directory / "t6a_funnel.step")
    export_stl(solid, directory / "t6a_funnel.stl")
    run = subprocess.run([sys.executable, "-X", "utf8", "-I", "evals/grade.py",
                          str(directory.parent), "t6a_funnel"], capture_output=True, text=True, encoding="utf8")
    print(f"{name}: exit {run.returncode}, body volume {solid.volume:.5f} mm³\n{run.stdout}{run.stderr}", flush=True)
