"""Hidden specs, tiers 4-7. Same rules as specs.py: written BEFORE any generation."""
import numpy as np, trimesh, sys
import os, pathlib
sys.path.insert(0, str(pathlib.Path(os.environ.get("ADDITIVE_CAD_ROOT", str(pathlib.Path(__file__).resolve().parent.parent / "additive-cad"))) / "scripts"))

def _slice_radii(m, z):
    seg = trimesh.intersections.mesh_plane(m, [0, 0, 1], [0, 0, z])
    if len(seg) == 0: return None
    p = seg.reshape(-1, 3)[:, :2]; r = np.hypot(p[:, 0], p[:, 1]); return r.min(), r.max()

def bolt_profile(paths):
    m = trimesh.load(paths["bolt"]); z0 = m.bounds[0][2]
    rs = [_slice_radii(m, z0 + z) for z in np.linspace(5, 15, 11)]
    rmax = max(r[1] for r in rs); rmin = min(r[0] for r in rs)
    ok = 2.75 <= rmax <= 3.01 and 2.15 <= rmin <= 2.65 and rmax - rmin > 0.25
    return ok, f"bolt radii over mid-length: min {rmin:.2f} max {rmax:.2f} (want max 2.75-3.01, min 2.15-2.65, spread >0.25)"

def nut_profile(paths):
    m = trimesh.load(paths["nut"]); z0 = m.bounds[0][2]
    rs = []
    for z in np.linspace(1.5, 6.5, 11):
        seg = trimesh.intersections.mesh_plane(m, [0, 0, 1], [0, 0, z0 + z]).reshape(-1, 3)[:, :2]
        r = np.hypot(seg[:, 0], seg[:, 1]); rs.append(r[r < 5.5])       # keep bore-side points only
    allr = np.concatenate(rs); rmin, rmax = allr.min(), allr.max()
    ok = 2.2 <= rmin <= 2.75 and 3.0 <= rmax <= 3.45 and rmax - rmin > 0.25
    return ok, f"nut bore radii: min {rmin:.2f} max {rmax:.2f} (want min 2.2-2.75, groove max 3.0-3.45)"

def thread_mate(paths):
    from trimesh.transformations import rotation_matrix as RM, translation_matrix as TM
    b = trimesh.load(paths["bolt"]); n0 = trimesh.load(paths["nut"])
    n0.apply_translation([0, 0, 6 - n0.bounds[0][2]]); worst = 0.0; detail = []
    for phi in (0, 90, 180, 270):
        best = 1e9
        for sgn in (1, -1):
            n = n0.copy(); n.apply_transform(RM(np.radians(phi), [0, 0, 1])); n.apply_translation([0, 0, sgn * phi / 360.0])
            i = trimesh.boolean.intersection([b, n], engine="manifold")
            best = min(best, i.volume if len(i.faces) else 0.0)
        detail.append(round(best, 2)); worst = max(worst, best)
    return worst <= 3.0, f"mating interference mm3 at 0/90/180/270 deg (best handedness): {detail} (want <= 3.0)"

def hinge_gap(paths):
    m = trimesh.load(paths["hinge"]); bodies = [b for b in m.split(only_watertight=False) if b.volume > 1.0]
    if len(bodies) != 2: return False, f"{len(bodies)} bodies (want 2)"
    a, b = bodies
    d1 = trimesh.proximity.closest_point(b, a.vertices)[1].min(); d2 = trimesh.proximity.closest_point(a, b.vertices)[1].min()
    g = min(d1, d2)
    ext = m.bounds[1] - m.bounds[0]
    ok = 0.2 <= g <= 0.8 and 80 <= ext[0] <= 92 and abs(ext[1] - 30) <= 0.3 and 3.5 <= ext[2] <= 9.5
    return ok, f"hinge: min gap between bodies {g:.2f} mm (want 0.2-0.8); extents {ext.round(1).tolist()} (want x 80-92, y 30, z 3.5-9.5)"

def probes(path, inside, outside):
    m = trimesh.load(path)
    bad = []
    pts = np.array(inside + outside, float); res = m.contains(pts)
    for i, p in enumerate(pts):
        want = i < len(inside)
        if bool(res[i]) != want: bad.append((p.tolist(), "should be material" if want else "should be empty"))
    return not bad, "probes ok" if not bad else f"probe failures {bad}"

def bezel_probes(paths):
    p = paths["bezel"]
    return probes(p, inside=[(0, -20, None), (0, 28, None), (55, 0, None)], outside=[]) if False else _bezel(p)

def _bezel(p):
    m = trimesh.load(p); z0 = m.bounds[0][2]
    inside = [(0, -20, z0 + 2.5), (0, 28, z0 + 2.5), (48, 0, z0 + 1.0), (58, 38, z0 + 1.5), (-55, 20, z0 + 0.3)]
    outside = [(0, 24, z0 + 2.5), (0, 0, z0 + 0.5), (59.5, 39.5, z0 + 1.5)]
    # (48,0,.) is solid outside the 100 mm recess? recess is +-50, so use x=52 instead
    inside[2] = (52, 0, z0 + 1.0)
    return probes(p, inside, outside)

def elbow_probes(paths):
    m = trimesh.load(paths["elbow"]); o = m.bounds[0]
    # bbox min corner = (-10, -10, 0) by spec; shift to spec frame
    sh = np.array([-10, -10, 0]) - o
    def P(x, y, z): return (np.array([x, y, z]) - sh).tolist()
    return probes(paths["elbow"], inside=[P(9, 0, 5), P(2.43, 0, 42.57), P(0, 9, 5), P(40, 0, 45 + 9)],
                  outside=[P(0, 0, 5), P(8.79, 0, 36.21), P(40, 0, 45), P(30, 0, 15)])

def funnel_probes(paths):
    m = trimesh.load(paths["funnel"]); z0 = m.bounds[0][2]
    return probes(paths["funnel"], inside=[(0, 5.9 + 0.5, z0 + 0.5), (0, 20.5, z0 + 29.5)],
                  outside=[(0, 0, z0 + 0.5), (0, 0, z0 + 15), (0, 0, z0 + 29.5), (0, 10, z0 + 29.5)])

def edit_probes(paths):
    m = trimesh.load(paths["edit"])
    return probes(paths["edit"], inside=[(20, 0, 0), (31, 8, 0), (31, -8, 0), (0, 0, 0)], outside=[(30.5, 0, 0), (32, 4, 0), (29, -4.9, 0)])

def _truth_edit():
    from build123d import Box, Cylinder, Pos, fillet, Axis, BuildPart, BuildSketch, Locations, Circle, Plane, extrude, Hole, export_step
    P = [(29, 24.5), (-29, 24.5), (29, -24.5), (-29, -24.5)]
    with BuildPart() as pi:
        Box(65, 56, 3); fillet(pi.edges().filter_by(Axis.Z), radius=2)
        with BuildSketch(pi.faces().sort_by(Axis.Z)[0]):
            with Locations(*P): Circle(3)
        extrude(amount=5)
        with Locations(*P): Hole(radius=1.6, depth=20)
    p = pi.part - Pos(32.5 - 2, 0, 0) * Box(4, 10, 20)      # notch: 4 deep (X), 10 wide (Y), through plate
    return p

CASES2 = [
 dict(id="t4a_thread_pair", tier=4, files=["bolt", "nut"],
  prompt="Make an M6 x 1.0 threaded stud (no head) 20 mm long, and a matching nut 8 mm thick with a 12 mm round outside diameter. Both will be printed on an FDM printer and the nut has to turn on the stud by hand, so allow 0.4 mm total (diametral) clearance in the threads. Axes vertical, each part standing on its flat end. Two separate parts: t4a_thread_pair_bolt and t4a_thread_pair_nut.",
  specs={"bolt": {"bbox": (5.9, 5.9, 20), "tol": 0.35}, "nut": {"bbox": (12, 12, 8), "tol": 0.3}},
  extra=[bolt_profile, nut_profile, thread_mate]),
 dict(id="t5a_hinge", tier=5, files=["hinge"],
  prompt="A print-in-place hinge, one STL, two separate bodies that can rotate against each other after printing. Two flat leaves, each 40 mm long (X) x 30 mm wide (Y) x 3 mm thick, lying flat on the bed with their long faces down, joined along a 30 mm edge by a pin hinge whose axis runs along Y. Barrel outside diameter 8 mm, pin diameter 4 mm, 0.4 mm clearance between all moving parts so they do not fuse when printed.",
  specs={"hinge": {"watertight": True, "bodies": 2, "min_gap": (0.25, 0.8)}}, extra=[hinge_gap]),
 dict(id="t6a_funnel", tier=6, files=["funnel"],
  prompt="A plain cone-shaped funnel, open at both ends, 30 mm tall, standing on its small end. Inside diameter 40 mm at the top opening and 10 mm at the bottom spout, straight taper between them, 2 mm wall. No separate neck.",
  specs={"funnel": {"bbox": (44.5, 44.5, 30), "tol": 1.3,
         "sections": [{"axis": "Z", "at": 1.0, "inner": (11.0, 11.0), "tol": 0.9}, {"axis": "Z", "at": 29.0, "inner": (39.0, 39.0), "tol": 0.9}]}},
  extra=[funnel_probes]),
 dict(id="t6b_elbow", tier=6, files=["elbow"],
  prompt="A 90 degree pipe elbow, 20 mm outside diameter and 16 mm inside diameter. Centerline path in the XZ plane: start at the origin going straight up +Z for 15 mm, then bend toward +X with a 30 mm centerline bend radius, then go straight along +X for 15 mm. Hollow all the way through. Print as one part.",
  specs={"elbow": {"bbox": (55, 20, 55), "tol": 0.8, "volume": (8200, 9200),
         "sections": [{"axis": "Z", "at": 2.0, "extent": (20, 20), "inner": (16, 16), "tol": 0.6}, {"axis": "X", "at": 53.0, "extent": (20, 20), "inner": (16, 16), "tol": 0.6}]}},
  extra=[elbow_probes]),
 dict(id="t7a_bezel", tier=7, files=["bezel"],
  prompt="Replacement kiosk panel bezel, from my caliper notes. Flat plate 120 x 80 x 3 mm, outside corners rounded R6. Front face up, back face on the bed. A rectangular window 84 x 44 mm through the plate, centered left-to-right and sitting 4 mm toward the top (+Y) of plate center. On the back face a 100 x 60 mm recess, centered, 2 mm deep, for a membrane overlay (the window opens into this recess). Four M4 clearance holes, 4.5 mm, centered 6 mm in from each edge (so at plus/minus 54 mm and plus/minus 34 mm from center).",
  specs={"bezel": {"bbox": (120, 80, 3),
         "holes": [{"d": 4.5, "axis": "Z", "count": 4, "origin": "bbox_center", "at": [(54, 34), (-54, 34), (54, -34), (-54, -34)]}],
         "sections": [{"axis": "Z", "at": 0.5, "inner": (100, 60), "tol": 0.6}, {"axis": "Z", "at": 2.5, "inner": (84, 44), "tol": 0.6}]}},
  extra=[bezel_probes]),
 dict(id="t7b_edit", tier=7, files=["edit"], inputs=["pi3b_mount_fixed.step"],
  prompt="I have a Raspberry Pi mounting plate as a STEP file (in your work directory: pi3b_mount_fixed.step). Edit it, don't rebuild it from scratch: enlarge the four mounting holes from 2.8 mm to 3.2 mm, and cut a notch into the +X edge: 10 mm wide along Y, centered on Y=0, 4 mm deep along X, through the full 3 mm plate thickness. Everything else stays exactly as is. Export the edited part.",
  specs={"edit": {"bbox": (65, 56, 8), "volume": (10987, 11209), "holes": [{"d": 3.2, "axis": "Z", "count": 4, "origin": "world", "at": [(29, 24.5), (-29, 24.5), (29, -24.5), (-29, -24.5)]}], "strict_holes": True}},
  extra=[edit_probes]),
]
