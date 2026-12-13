from pathlib import Path
import subprocess
import sys

from build123d import Box, Cylinder, Pos, export_step, export_stl

root = Path.cwd()
runs = root / "runs" / "case-audit-baseline"
for name, floor, wall, post_height, post_radius in (
    ("nominal", 3, 2, 4, 2.45),
    ("thin-floor", 1.5, 2, 4, 2.45),
    ("thick-wall", 3, 3, 4, 2.45),
    ("short-post", 3, 2, 3.5, 2.45),
    ("narrow-post", 3, 2, 4, 1.7),
):
    solid = Pos(0, 0, 9) * Box(46.5, 33, 18)
    solid -= Pos(0, 0, floor + 9) * Box(46.5 - 2 * wall, 33 - 2 * wall, 18)
    for x in (-18.75, 18.75):
        for y in (-12, 12):
            height = post_height if x > 0 and y > 0 else 4
            radius = post_radius if x > 0 and y > 0 else 2.45
            solid += Pos(x, y, floor + (height - 1) / 2) * Cylinder(radius, height + 1)
            solid -= Pos(x, y, floor + height - 1) * Cylinder(0.9, 4)
    directory = runs / name / "t3b_case"
    directory.mkdir(parents=True, exist_ok=True)
    export_step(solid, directory / "t3b_case.step")
    export_stl(solid, directory / "t3b_case.stl")
    result = subprocess.run([sys.executable, "-X", "utf8", "-I", "evals/grade.py",
                             str(directory.parent), "t3b_case"], capture_output=True, text=True, encoding="utf8")
    print(f"{name}: exit {result.returncode}\n{result.stdout}{result.stderr}", flush=True)
