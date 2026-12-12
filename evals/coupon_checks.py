"""Independent measurements of the working parts paired with the fit ladders."""
from pathlib import Path

import numpy as np
import trimesh

from gates import _chain, helical_profile
from specs2 import _bolt_radii, _nut_radii


def check_mating_coupons(directory):
    for name, width, depth, heights in (
        ("peg_6mm", 6, 6, (0.25, 7, 13.75)),
        ("tab_10x3", 10, 3, (0.25, 5, 9.75)),
    ):
        mesh = trimesh.load_mesh(Path(directory) / (name + ".stl"))
        for height in heights:
            plane = (0, 0, mesh.bounds[0, 2] + height)
            segments = trimesh.intersections.mesh_plane(mesh, (0, 0, 1), plane)
            loops = _chain(segments[:, :, :2])
            if len(loops) != 1 or not np.allclose(np.ptp(loops[0], axis=0), (width, depth), atol=0.03):
                raise ValueError(f"{name}: wrong working section at {height} mm")
            loop = loops[0]
            area = abs(np.sum(loop[:, 0] * np.roll(loop[:, 1], -1) - loop[:, 1] * np.roll(loop[:, 0], -1))) / 2
            nominal_area = np.pi * 3**2 if name == "peg_6mm" else width * depth
            if abs(area - nominal_area) > 0.005 * nominal_area:
                raise ValueError(f"{name}: wrong working profile at {height} mm")

    stud = trimesh.load_mesh(Path(directory) / "m6_stud.stl")
    stud.apply_translation((-stud.bounds.mean(axis=0)[0], -stud.bounds.mean(axis=0)[1], 0))
    root, crest = _bolt_radii(stud)
    if (abs(stud.extents[2] - 20) > 0.05 or abs(root - 2.3866) > 0.05
            or abs(crest - 3) > 0.05 or not helical_profile(stud)):
        raise ValueError("m6_stud: expected a 20 mm M6 x 1 threaded working profile")


def check_nut_coupon(path, clearance):
    mesh = trimesh.load_mesh(path)
    floor, groove = _nut_radii(mesh)
    if abs(2 * floor - 4.9175) >= 0.06 or abs(2 * groove - (6 + clearance)) >= 0.06:
        raise ValueError(f"{path.name}: bore or groove diameter outside tolerance")
    if not helical_profile(mesh, pitch=1.0):
        raise ValueError(f"{path.name}: expected a right-hand single-start 1 mm lead")
