"""additive-cad gates: printability analysis + spec assertion.

Import in a build script:
    import os, sys; sys.path.insert(0, os.path.join(os.environ["ADDITIVE_CAD_ROOT"], "scripts"))
    from gates import analyze_printability, assert_spec
CLI:  python gates.py part.stl            (printability only)
"""
from typing import NamedTuple

import numpy as np, trimesh
from matplotlib.path import Path as MplPath

def load_printers():
    """Build volumes {name: (x, y, z)} in mm. First found wins: $ADDITIVE_CAD_PRINTERS,
    <skill>/printers.json (local profile), <skill>/printers.example.json."""
    import json, os
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    override = os.environ.get("ADDITIVE_CAD_PRINTERS")
    paths = [override] if override else [os.path.join(here, name) for name in
                                         ("printers.json", "printers.example.json")]
    for path in paths:
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8-sig") as stream:
            data = json.load(stream)
        if not isinstance(data, dict):
            raise ValueError(f"{path}: expected a mapping of printer names to XYZ dimensions")
        printers = {}
        for name, dims in data.items():
            if name.startswith("_"):
                continue
            if (not name.strip() or not isinstance(dims, list) or len(dims) != 3
                    or any(type(x) not in (int, float) or not np.isfinite(x) or x <= 0 for x in dims)):
                raise ValueError(f"{path}: invalid build volume for {name!r}")
            printers[name] = tuple(dims)
        if not printers:
            raise ValueError(f"{path}: no printer profiles")
        print(f"Printer profiles: {path}")
        return printers
    raise FileNotFoundError(f"no printer configuration at {', '.join(paths)}")


def _manifold(mesh):
    from manifold3d import Manifold, Mesh64

    return Manifold(Mesh64(np.array(mesh.vertices, dtype=np.float64),
                           np.array(mesh.faces, dtype=np.uint64)))


def _attach_cavities(outers, cavities):
    """Group inward shells with the material that surrounds them."""
    from manifold3d import Error, Manifold

    walls = [[outer] for outer in outers]
    exterior = {}
    # Assign enclosing cavities first, so a solid island can own a deeper void.
    for cavity in sorted(cavities, key=lambda shell: abs(shell.volume), reverse=True):
        filled = cavity.copy()
        filled.invert()
        void = _manifold(filled)
        if void.status() != Error.NoError or void.is_empty():
            raise ValueError("invalid inward shell")
        owners = []
        for i, outer in enumerate(outers):
            if not (np.all(outer.bounds[0] < cavity.bounds[0]) and
                    np.all(cavity.bounds[1] < outer.bounds[1])):
                continue
            if i not in exterior:
                # Test separation from the actual exterior, including concavities.
                pad = outer.extents
                envelope = Manifold.cube(tuple(3 * pad)).translate(tuple(outer.bounds[0] - pad))
                exterior[i] = envelope - _manifold(outer)
            outside = exterior[i]
            if outside.status() != Error.NoError or outside.is_empty():
                raise ValueError("cannot determine the exterior of a cavity candidate")
            if void.min_gap(outside, float(outer.extents.max())) > 0:
                owners.append(i)
        if len(owners) != 1:
            raise ValueError(f"inward shell has {len(owners)} enclosing material bodies (expected one)")
        owner, = owners
        walls[owner].append(cavity)
        exterior[owner] = exterior[owner] + void

    return [group[0] if len(group) == 1 else trimesh.util.concatenate(group) for group in walls]


def material_bodies(mesh):
    """Return material bodies and the number of exactly zero-area faces ignored.

    The original mesh is preserved for the independent watertightness check.
    Raise ValueError when the surface cannot be classified as oriented solids.
    """
    keep = mesh.area_faces != 0
    ignored = int(np.count_nonzero(~keep))
    if not keep.any():
        raise ValueError("no nondegenerate faces")
    if ignored:
        mesh = mesh.copy()
        mesh.update_faces(keep)
        mesh.remove_unreferenced_vertices()

    outers, cavities = [], []
    for shell in mesh.split(only_watertight=False, repair=False):
        if not shell.is_watertight or not shell.is_winding_consistent:
            raise ValueError("open or inconsistently wound shell")
        volume = shell.volume
        if not np.isfinite(volume) or volume == 0:
            raise ValueError("closed shell has zero or nonfinite signed volume")
        if volume > 0:
            outers.append(shell)
        else:
            cavities.append(shell)
    if cavities:
        outers = _attach_cavities(outers, cavities)
    return outers, ignored


def analyze_printability(stl_path, expect_bodies=1):
    mesh = trimesh.load(stl_path)
    ok = True

    # --- CHECK 1: BODY CONNECTIVITY (hard gate) ---------------------------
    try:
        bodies, ignored = material_bodies(mesh)
    except ValueError as error:
        print(f"Bodies: classification failed ({error})")
        print(f"Watertight: {mesh.is_watertight}")
        print("VERDICT: FAIL — DO NOT DELIVER")
        return False
    print(f"Bodies: {len(bodies)} material ({ignored} zero-area faces ignored)")
    if len(bodies) != expect_bodies:
        ok = False
        print(f"  *** FAIL: expected {expect_bodies} bodies, got {len(bodies)} ***")
        for i, b in enumerate(bodies):
            print(f"    body {i}: vol={b.volume:.6g}mm3 bbox={b.bounding_box.extents.round(3)} "
                  f"centroid={b.centroid.round(3)}")

    # --- CHECK 2: watertight ----------------------------------------------
    print(f"Watertight: {mesh.is_watertight}")
    if not mesh.is_watertight:
        ok = False
        print("  *** FAIL: not watertight — slicer may misbehave ***")

    # --- CHECK 3: bed fit --------------------------------------------------
    ext = mesh.bounding_box.extents
    print(f"Bounding box: {ext[0]:.1f} x {ext[1]:.1f} x {ext[2]:.1f} mm")
    width, depth, height = ext
    fits_any = False
    try:
        printers = load_printers()
    except (OSError, ValueError) as error:
        print(f"  *** FAIL: printer configuration: {error} ***")
        return False
    for name, (bed_x, bed_y, bed_z) in printers.items():
        if height > bed_z:
            print(f"  {name}: TOO TALL ({height:.6g} mm > {bed_z:.6g} mm of build Z)")
        elif width <= bed_x and depth <= bed_y:
            fits_any = True
            print(f"  {name}: OK (as exported)")
        elif depth <= bed_x and width <= bed_y:
            fits_any = True
            print(f"  {name}: OK (rotate 90° about Z)")
        else:
            print(f"  {name}: XY footprint does not fit at 0° or 90°")
    if not fits_any:
        ok = False
        print("  *** FAIL: does not fit any configured printer in the tested orientations ***")

    # --- CHECK 4: overhangs -------------------------------------------------
    # Faces lying flat on the bed (lowest ~0.1 mm) are bed contact, not overhangs.
    down = mesh.face_normals[:,2] < -np.cos(np.radians(45))
    on_bed = mesh.triangles[:, :, 2].max(axis=1) <= mesh.bounds[0, 2] + 0.1
    severe_area = float(mesh.area_faces[down & ~on_bed].sum())
    pct = 100 * severe_area / mesh.area
    print(f"Overhangs >45deg above bed: {severe_area:.2f} mm² ({pct:.1f}% of total surface area)")
    if pct > 15:
        print("  warn: consider supports or reorienting")

    # --- CHECK 5: volume / filament ----------------------------------------
    vol_cm3 = mesh.volume / 1000
    print(f"Volume: {mesh.volume:.1f}mm3, PLA ~20% infill: ~{vol_cm3*1.24*0.45:.1f}g")

    # --- CHECK 6: wall thickness -------------------------------------------
    n = min(200, len(mesh.faces))
    o, idx = trimesh.sample.sample_surface(mesh, n, seed=0)
    d = -mesh.face_normals[idx]
    try:
        locations, rays, triangles = mesh.ray.intersects_location(o, d)
        # At a material exit the oriented surface normal points along the ray.
        # Filtering the originating face also avoids a zero-thickness self-hit.
        outgoing = np.einsum("ij,ij->i", mesh.face_normals[triangles], d[rays]) > 0
        distances = np.full(n, np.inf)
        np.minimum.at(distances, rays[outgoing],
                      np.linalg.norm(np.asarray(locations).reshape(-1, 3)[outgoing] - o[rays[outgoing]], axis=1))
        dists = distances[np.isfinite(distances)]
        if len(dists):
            print(f"Wall thickness: {len(dists)}/{n} first-exit samples, min={np.min(dists):.2f} median={np.median(dists):.2f}mm")
            thin = np.sum(dists < 0.8)
            if thin:
                print(f"  warn: {thin} samples < 0.8mm (2-line min for 0.4mm nozzle)")
        else:
            print("Wall thickness: no exit surface found in sampled rays")
    except Exception as error:
        print(f"Wall thickness: unavailable ({error})")

    print(f"\nVERDICT: {'PASS' if ok else 'FAIL — DO NOT DELIVER'}")
    return ok


_AX = {"X": 0, "Y": 1, "Z": 2}


def _chain(seg):
    """Join (n,2,2) line segments into closed loops (pure numpy/dict; no networkx/shapely)."""
    key = lambda p: (round(float(p[0]), 5), round(float(p[1]), 5))
    nbr = {}
    for a, b in seg:
        ka, kb = key(a), key(b)
        if ka == kb: continue
        nbr.setdefault(ka, []).append(kb); nbr.setdefault(kb, []).append(ka)
    seen, loops = set(), []
    for start in nbr:
        if start in seen: continue
        path, cur, prev = [start], start, None
        seen.add(start)
        while True:
            nxt = [n for n in nbr[cur] if n != prev and n not in seen]
            if not nxt: break
            prev, cur = cur, nxt[0]; seen.add(cur); path.append(cur)
        if len(path) >= 8 and start in nbr[cur]:          # closed
            loops.append(np.array(path))
    return loops

class _MaterialPlane:
    """All material boundaries cut by a plane, including islands inside a bore."""
    def __init__(self, segments):
        delta = segments[:, 1] - segments[:, 0]
        length_sq = np.einsum("ij,ij->i", delta, delta)
        keep = length_sq > 0
        self.start = segments[keep, 0]
        self.delta = delta[keep]
        self.length_sq = length_sq[keep]

    def clearance(self, point):
        """Signed distance to material: positive in air, negative in a solid."""
        if not len(self.start):
            return np.inf
        start = self.start - point
        t = np.clip(-np.einsum("ij,ij->i", start, self.delta) / self.length_sq, 0, 1)
        nearest = start + t[:, None] * self.delta
        distance = np.sqrt(np.einsum("ij,ij->i", nearest, nearest).min())
        # Half-open crossings of the +X ray determine which side is material.
        y = start[:, 1]
        dx, dy = self.delta.T
        straddles = (y > 0) != (y + dy > 0)
        right = (start[:, 0] * dy - y * dx) * dy > 0
        return -distance if np.count_nonzero(straddles & right) % 2 else distance


class _BoreSection(NamedTuple):
    level: float
    center: np.ndarray
    diameter: float
    inradius: float
    normals: np.ndarray
    bounds: np.ndarray


def _slice_holes(m, axis, max_step=0.25):
    """Slice mesh perpendicular to `axis`; return clusters of closed circular inner loops.
    Each cluster = one hole: center (u,v), diameter, levels it was seen at."""
    a = _AX[axis]; u, v = (a + 1) % 3, (a + 2) % 3        # cyclic axes keep handedness
    lo, hi = m.bounds[0][a], m.bounds[1][a]
    n_slices = int(min(160, max(24, np.ceil((hi - lo) / max_step))))
    step = (hi - lo) / n_slices
    clusters = []
    material_at = {}
    for i in range(n_slices):
        z = lo + (i + 0.55) * step  # keep every sample inside its slice interval
        o = np.zeros(3); o[a] = z
        nrm = np.zeros(3); nrm[a] = 1
        seg = trimesh.intersections.mesh_plane(m, nrm, o)
        planar = seg.reshape(-1, 2, 3)[:, :, [u, v]]
        if len(seg) == 0: continue
        material_at[z] = _MaterialPlane(planar)
        loops = _chain(planar)
        info = []
        for l in loops:
            x, y = l[:, 0], l[:, 1]; x1, y1 = np.roll(x, -1), np.roll(y, -1)
            cr = x * y1 - x1 * y; A = cr.sum() / 2
            if A == 0: continue
            cx, cy = ((x + x1) * cr).sum() / (6 * A), ((y + y1) * cr).sum() / (6 * A)
            P = np.hypot(x1 - x, y1 - y).sum()
            info.append((abs(A), P, np.array([cx, cy]), l))
        for i, (A, P, c, l) in enumerate(info):
            # a void = loop nested inside an odd number of other loops
            depth = sum(1 for j, (A2, _, _, l2) in enumerate(info)
                        if j != i and A2 > A and MplPath(l2).contains_point(c))
            if depth % 2 == 0 or P <= 0 or 4 * np.pi * A / P**2 < 0.9: continue
            # Check the actual opening, including the flats between vertices.
            # Area alone lets an equal-area hexagon impersonate a round bore.
            radius = np.sqrt(A / np.pi)
            radial = l - c
            edges = np.roll(l, -1, axis=0) - l
            lengths_sq = np.einsum("ij,ij->i", edges, edges)
            t = np.clip(-np.einsum("ij,ij->i", radial, edges) / lengths_sq, 0, 1)
            inner = np.linalg.norm(radial + t[:, None] * edges, axis=1).min()
            outer = np.linalg.norm(radial, axis=1).max()
            allowance = 0.025 * radius + 0.00002
            if inner < radius - allowance or outer > radius + allowance:
                continue
            d = 2 * radius
            # Each facet supplies a half-plane for a pin centre. Moving its
            # boundary inward by the pin radius keeps the pin inside that edge.
            normals = np.column_stack((edges[:, 1], -edges[:, 0])) / np.sqrt(lengths_sq)[:, None]
            winding = np.sum(radial[:, 0] * edges[:, 1] - radial[:, 1] * edges[:, 0])
            normals *= np.sign(winding)
            bounds = np.einsum("ij,ij->i", normals, l)
            section = _BoreSection(z, c, d, inner, normals, bounds)
            for k in clusters:
                last = k["sections"][-1]
                scale = min(1.0, d, last.diameter)
                if (last.level < z and np.linalg.norm(last.center - c) < 0.3 * scale
                        and abs(last.diameter - d) < 0.15 * scale):
                    k["sections"].append(section)
                    break
            else:
                clusters.append({"c": c, "d": d, "sections": [section]})
    holes = []
    for k in clusters:
        direction = np.eye(3)[a]
        radius = 0.3 * k["d"]
        origins = np.zeros((5, 3))
        origins[:, a] = lo - step
        origins[:, [u, v]] = k["c"] + np.array(
            [(0, 0), (radius, 0), (-radius, 0), (0, radius), (0, -radius)])
        try:
            locations, rays, _ = m.ray.intersects_location(
                origins, np.tile(direction, (len(origins), 1)))
        except Exception as error:
            raise RuntimeError(f"cannot classify {axis} hole openings: {error}") from error

        # Some ray backends return shape (0,) when all rays miss the mesh.
        locations = np.asarray(locations).reshape(-1, 3)
        center_hits = np.sort(locations[rays == 0, a])
        # Bridge one missed outline when the center ray is clear. Longer
        # gaps may be cavities or changes in diameter. A ray hit splits
        # the run even when the obstruction lies between sampled planes.
        levels = np.array([section.level for section in k["sections"]])
        if len(levels) > 1:
            crossing = np.searchsorted(center_hits, levels[1:], side="left") > np.searchsorted(
                center_hits, levels[:-1], side="right")
            breaks = np.flatnonzero((np.diff(levels) > 2.5 * step) | crossing) + 1
        else:
            breaks = []
        hits = locations[:, a]
        for indices in np.split(np.arange(len(levels)), breaks):
            run = levels[indices]
            sections = k["sections"][indices[0]:indices[-1] + 1]
            diameters = np.array([section.diameter for section in sections])
            largest = np.argmax(diameters)
            below, above = run[0] - hits, hits - run[-1]
            # A nearby axial obstruction is a cap or shoulder. A bore can
            # open into a cavity with a more distant wall on the same ray.
            reach = max(1.0, step)
            holes.append(dict(c=np.mean([s.center for s in sections], axis=0), d=np.median(diameters),
                              d_min=diameters.min(), d_max=diameters[largest], max_at=run[largest],
                              sections=sections,
                              planes=[plane for z, plane in material_at.items() if run[0] <= z <= run[-1]],
                              depth=run[-1] - run[0] + step,
                              start=run[0], end=run[-1],
                              open_lo=not np.any((below >= 0) & (below <= reach)),
                              open_hi=not np.any((above >= 0) & (above <= reach))))

    for hole in holes:
        # A coaxial transition to a narrower bore ends this diameter even
        # when the narrower bore is wide enough to contain all five rays.
        for other in holes:
            if (hole["d"] - other["d"] < 0.15 or
                    np.linalg.norm(hole["c"] - other["c"]) >= 0.3):
                continue
            if 0 < hole["start"] - other["end"] <= 1.5 * step:
                hole["open_lo"] = False
            if 0 < other["start"] - hole["end"] <= 1.5 * step:
                hole["open_hi"] = False
        hole["through"] = hole["open_lo"] and hole["open_hi"]
    return holes, (u, v), step


def _pin_centers(leaf, bore):
    """Find solid pin sections inside the opposing bore, in its (Z, X) plane."""
    segments = trimesh.intersections.mesh_plane(leaf, [0, 1, 0], [0, bore.level, 0])
    for loop in _chain(segments.reshape(-1, 2, 3)[:, :, [2, 0]]):
        if np.any(loop @ bore.normals.T > bore.bounds + 1e-5):
            continue
        # Use the section centroid so extra vertices along STL facets do not
        # bias the pin axis. Work locally to avoid cancellation far from zero.
        points = loop - bore.center
        following = np.roll(points, -1, axis=0)
        cross = points[:, 0] * following[:, 1] - points[:, 1] * following[:, 0]
        area2 = cross.sum()
        if area2 == 0:
            continue
        center = ((points + following) * cross[:, None]).sum(axis=0) / (3 * area2)
        radius = np.sqrt(abs(area2) / (2 * np.pi))
        radii = np.linalg.norm(points - center, axis=1)
        if np.max(np.abs(radii - radius)) > 0.025 * radius + 0.00002:
            continue
        z, x = bore.center + center
        yield [x, bore.level, z]


def _check_hinge_leaves(bodies, hinge):
    """Measure flat leaves along X from a nominal barrel around a Y-axis pin."""
    if len(bodies) != 2:
        return False, "hinge needs two material bodies"

    centers = []
    for index, leaf in enumerate(bodies):
        holes, _, _ = _slice_holes(leaf, "Y")
        pin_leaf = bodies[1 - index]
        candidates = [point for hole in holes for section in hole["sections"]
                      for point in _pin_centers(pin_leaf, section)]
        if candidates:
            points = np.asarray(candidates)
            centers.extend(points[pin_leaf.contains(points)])
    if len(centers) < 2 or np.ptp(np.asarray(centers)[:, 1]) == 0:
        return False, "hinge needs a pin inside a circular bore at multiple Y sections"
    axis = np.asarray(centers)[:, [0, 2]]
    pivot = axis.mean(axis=0)
    if np.max(np.linalg.norm(axis - pivot, axis=1)) > 0.05:
        return False, "hinge pin centers do not identify one straight Y axis"

    radius = hinge["barrel_d"] / 2
    tips = []
    for leaf in bodies:
        offsets = leaf.bounds[:, 0] - pivot[0]
        tips.append(max(offsets, key=abs))
    left, right = sorted(tips)
    lengths = np.array([-left - radius, right - radius])
    targets = hinge["lengths"]
    tolerance = hinge.get("tol", 0.3)
    passed = np.all(lengths > 0) and np.all(np.abs(lengths - targets) <= tolerance)
    return passed, (f"hinge leaf lengths (-X, +X) {lengths[0]:.2f}, {lengths[1]:.2f} mm "
                    f"(want {targets[0]}, {targets[1]} +/-{tolerance})")


def check_body_gap(bodies, limits):
    """Check minimum solid clearance (mm) across the supplied STL bodies."""
    from itertools import combinations
    from manifold3d import Error

    if len(bodies) < 2:
        return False, "min_gap needs >= 2 bodies"

    solids = []
    for i, body in enumerate(bodies):
        solid = _manifold(body)
        if solid.status() != Error.NoError or solid.is_empty():
            return False, f"min_gap could not measure body {i + 1}: {solid.status()}"
        solids.append(solid)

    best = float("inf")
    for i, j in combinations(range(len(bodies)), 2):
        # MinGap caps its result at the search distance. A vertex pair gives
        # a genuine upper bound even when the nearest points are on edges.
        vertex_distances, _ = bodies[j].kdtree.query(bodies[i].vertices)
        gap = solids[i].min_gap(solids[j], float(vertex_distances.min()))
        if gap == 0:
            # A zero lower limit permits touching, but never interpenetration.
            intersection = solids[i] ^ solids[j]
            if intersection.status() != Error.NoError:
                return False, f"min_gap could not intersect bodies {i + 1} and {j + 1}"
            if intersection.volume() > 0:
                return False, f"bodies {i + 1} and {j + 1} overlap; clearance 0 mm"
        best = min(best, gap)

    lo, hi = limits
    return lo <= best <= hi, f"min gap between bodies {best:.6g} mm (want {lo}-{hi})"


def helical_profile(mesh, pitch=1.0):
    """Track the phase of a single-start radial profile along its working span."""
    angles = np.arange(32) * (2 * np.pi / 32)
    unit = np.column_stack((np.cos(angles), np.sin(angles), np.zeros(len(angles))))
    low, high = mesh.bounds[:, 2]
    margin = min(2 * pitch, max(0., (high - low - pitch) / 2))
    heights = np.arange(low + margin, high - margin + pitch / 16, pitch / 8)
    if len(heights) < 9:
        return False
    origins = np.repeat([[0., 0., z] for z in heights], len(angles), axis=0)
    center = mesh.bounds.mean(axis=0)[:2]
    origins[:, :2] = center
    directions = np.tile(unit, (len(heights), 1))
    hits, rays, _ = mesh.ray.intersects_location(origins, directions, multiple_hits=False)
    radii = np.full(len(origins), np.nan)
    radii[rays] = np.linalg.norm(hits[:, :2] - center, axis=1)
    if not np.isfinite(radii).all():
        return False
    # A right-hand helix advances its crest by +2π per pitch. The first
    # angular harmonic is independent of export azimuth and rejects rings.
    harmonic = radii.reshape(-1, len(angles)) @ np.exp(1j * angles) / len(angles)
    if np.min(np.abs(harmonic)) < 0.06 * pitch:
        return False
    phases = np.unwrap(np.angle(harmonic))
    expected = 2 * np.pi * (heights - heights[0]) / pitch
    return np.ptp(phases - expected) <= np.radians(18)


def check_thread_mating(stud, nut, pitch):
    """Sample a right-hand, single-start screw-in along the exported Z axes."""
    from manifold3d import Error

    if not np.isfinite(pitch) or pitch <= 0:
        raise ValueError("thread pitch must be finite and positive")
    solids = []
    for label, mesh in (("stud", stud), ("nut", nut)):
        if not mesh.is_volume:
            return False, f"{label} is not a closed positive-volume mesh"
        if not helical_profile(mesh, pitch):
            return False, f"{label} lacks a measurable right-hand single-start {pitch:g} mm lead"
        solid = _manifold(mesh)
        if solid.status() != Error.NoError or solid.is_empty():
            return False, f"cannot validate {label}: {solid.status()}"
        center = mesh.bounds.mean(axis=0)
        solids.append(solid.translate((-center[0], -center[1], -mesh.bounds[0, 2])))
    stud_solid, nut_solid = solids
    height, nut_height = stud.extents[2], nut.extents[2]
    if nut_height > height:
        return False, "nut is longer than the stud"
    engaged_z = (height - nut_height) / 2
    tolerance = 0.01  # mm³ comparison allowance for tessellated surfaces

    def interference(z, phase):
        # On a right-hand thread, positive rotation about +Z implies
        # positive axial travel. Both decrease during insertion from +Z.
        angle = (phase + 360 * (z - engaged_z) / pitch) % 360
        overlap = stud_solid ^ nut_solid.rotate((0, 0, angle)).translate((0, 0, z))
        if overlap.status() != Error.NoError or not np.isfinite(overlap.volume()):
            raise ValueError(f"thread intersection could not be measured at nut base Z={z:.3f} mm")
        return overlap.volume()

    # STL files can be exported with arbitrary azimuth. Choose a phase
    # at full engagement, then keep it fixed for the entire insertion.
    phases = sorted((interference(engaged_z, phase), phase) for phase in range(0, 360, 15))
    steps = int(np.ceil(12 * height / pitch))
    travel = np.linspace(height, 0, steps + 1)
    failure = f"no starting phase at full engagement (least overlap {phases[0][0]:.4g} mm³)"
    for engaged_overlap, phase in phases:
        if engaged_overlap > tolerance:
            break
        worst = engaged_overlap
        for z in travel:
            overlap = interference(z, phase)
            if overlap > tolerance:
                failure = (f"fixed-phase insertion interferes by {overlap:.4g} mm³ "
                           f"at nut base Z={z:.3f} mm (limit {tolerance:g} mm³)")
                break
            worst = max(worst, overlap)
        else:
            return True, (f"right-hand insertion: {len(travel)} poses over {height:.3g} mm, "
                          f"maximum overlap {worst:.4g} mm³")
    return False, failure


def _common_pin_axis(hole, diameter, target=None, pos_tol=0):
    """Find one transverse pin centre that clears every sampled section."""
    from scipy.optimize import minimize

    radius = max(0.0, diameter / 2 - 0.00002)  # section coordinate rounding
    center = hole["c"]
    sections = hole["sections"]
    if target is not None and np.linalg.norm(center - target) > pos_tol:
        return False  # keep the independent bore-position requirement

    def clearances(offset):
        point = center + offset
        return np.array([plane.clearance(point) - radius for plane in hole["planes"]])

    if (all(np.linalg.norm(center - s.center) + radius <= s.inradius for s in sections)
            and np.all(clearances(np.zeros(2)) >= -1e-9)):
        return True

    normals = np.vstack([s.normals for s in sections])
    limits = np.concatenate([s.bounds for s in sections]) - normals @ center - radius
    # Project the requested position (or mean centre) onto the intersection
    # of the eroded sections. Verify the witness even if the solver stops early.
    anchor = np.zeros(2) if target is None else target - center
    if np.all(normals @ anchor <= limits + 1e-9) and np.all(clearances(anchor) >= -1e-9):
        return True
    result = minimize(lambda x: 0.5 * np.dot(x - anchor, x - anchor), anchor,
                      jac=lambda x: x - anchor, method="SLSQP",
                      constraints=[{"type": "ineq", "fun": lambda x: limits - normals @ x,
                                    "jac": lambda x: -normals},
                                   {"type": "ineq", "fun": clearances}], options={"ftol": 1e-12})
    axis = result.x
    return (np.all(normals @ axis <= limits + 1e-9) and np.all(clearances(axis) >= -1e-9)
            and (target is None or np.linalg.norm(axis - anchor) <= pos_tol + 1e-9))


def _hole_matches(hole, requirement, step):
    if not (hole["open_lo"] or hole["open_hi"]):
        return False
    through = requirement.get("through", "open" not in requirement)
    if through is True and not hole["through"]:
        return False
    if through is False and hole["open_lo"] == hole["open_hi"]:
        return False
    opening = requirement.get("open")
    if opening == "+" and not (hole["open_hi"] and not hole["open_lo"]):
        return False
    if opening == "-" and not (hole["open_lo"] and not hole["open_hi"]):
        return False
    depth = requirement.get("depth")
    return depth is None or abs(hole["depth"] - depth) <= max(0.5, 2 * step)


def _assign_holes(checks, holes, strict):
    """Match each requirement to a distinct hole when the constraints permit."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import min_weight_full_bipartite_matching

    rows, cols, costs = [], [], []
    for row, (_, candidates) in enumerate(checks):
        for col in candidates:
            rows.append(row)
            cols.append(col)
            costs.append(2 if strict and not holes[col]["through"] else 1)
        # Private dummy column for an unmatched request. Missing a request
        # costs more than all choices between through and blind holes.
        rows.append(row)
        cols.append(len(holes) + row)
        costs.append(len(checks) + 2)
    graph = csr_matrix((costs, (rows, cols)), shape=(len(checks), len(holes) + len(checks)))
    _, chosen = min_weight_full_bipartite_matching(graph)
    return chosen


def _check_holes(mesh, requirements, strict, report):
    by_axis = {axis: [] for axis in _AX} if strict else {}
    for requirement in requirements:
        by_axis.setdefault(requirement.get("axis", "Z"), []).append(requirement)

    for axis, entries in by_axis.items():
        try:
            holes, (u, v), step = _slice_holes(mesh, axis)
        except RuntimeError as error:
            report(False, str(error))
            continue
        checks = []
        for entry in entries:
            candidates = []
            reasons = []
            low = entry["d"] - entry.get("tol", 0.15)
            high = entry["d"] + entry.get("tol", 0.15)
            for i, hole in enumerate(holes):
                if not _hole_matches(hole, entry, step) or hole["d_min"] > high or hole["d_max"] < low:
                    continue
                if hole["d_max"] > high:
                    reasons.append(f"largest sampled diameter {hole['d_max']:.4f} mm at "
                                   f"{axis}={hole['max_at']:.4f} mm exceeds {high:g} mm")
                elif not _common_pin_axis(hole, low):
                    reasons.append(f"no common pin axis for diameter {low:g} mm")
                else:
                    candidates.append(i)
            label = f"holes d={entry['d']} axis {axis}"
            if reasons:
                label += " (" + " | ".join(reasons) + ")"
            positions = entry.get("at", [])
            origin = entry.get("origin", "world")
            offset = {"world": np.zeros(3), "bbox_min": mesh.bounds[0],
                      "bbox_center": mesh.bounds.mean(0)}[origin][[u, v]]
            for position in positions:
                target = np.asarray(position, dtype=float) + offset
                tolerance = entry.get("pos_tol", 0.3)
                nearby = [i for i in candidates if _common_pin_axis(holes[i], low, target, tolerance)]
                checks.append((f"{label} at {tuple(position)} ({origin})", nearby))

            if "count" in entry or "at" not in entry:
                count = entry.get("count", 0)
                report(len(candidates) == count, f"{label}: found {len(candidates)} expected {count}")
                if len(positions) > count:
                    report(False, f"{label}: {len(positions)} requested positions exceed count {count}")
                elif len(candidates) == count:
                    for index in range(len(positions), count):
                        checks.append((f"{label} instance {index + 1}/{count}", candidates))

        used = set()
        if checks:
            for (label, candidates), index in zip(checks, _assign_holes(checks, holes, strict)):
                if index < len(holes):
                    hole = holes[index]
                    used.add(index)
                    report(True, f"{label} -> {hole['c'].round(3).tolist()} (world), "
                                 f"d={hole['d']:.2f}, depth={hole['depth']:.2f}")
                else:
                    reason = "all matching bores allocated elsewhere" if candidates else "no matching bore"
                    report(False, f"{label}: {reason}")

        if strict:
            extra = [(hole["c"].round(3).tolist(), round(hole["d"], 2))
                     for i, hole in enumerate(holes) if hole["through"] and i not in used]
            report(not extra, f"no unlisted through-holes on {axis}" + (f": {extra}" if extra else ""))


def _validate_spec(spec):
    """Validate the public geometry checks before allowing a passing verdict."""
    def fields(obj, names):
        if not isinstance(obj, dict):
            raise ValueError("requirements must be mappings")
        unknown = set(obj).difference(names.split())
        if unknown:
            raise ValueError(f"unknown requirement fields {sorted(map(str, unknown))}")

    def number(value, label, lower=None):
        from numbers import Real
        if isinstance(value, bool) or not isinstance(value, Real) or not np.isfinite(value):
            raise ValueError(f"{label} requires a finite number")
        if lower is not None and value < lower:
            raise ValueError(f"{label} must be at least {lower}")
        return value

    def vector(value, length, label, lower=None):
        if not isinstance(value, (list, tuple, np.ndarray)) or np.shape(value) != (length,):
            raise ValueError(f"{label} needs {length} coordinates")
        return [number(v, label, lower) for v in value]

    def integer(obj, key, lower):
        from numbers import Integral
        if key in obj and (isinstance(obj[key], bool) or not isinstance(obj[key], Integral) or obj[key] < lower):
            raise ValueError(f"{key} requires an integer of at least {lower}")

    def boolean(obj, key):
        if key in obj and type(obj[key]) is not bool:
            raise ValueError(f"{key} requires a boolean")

    fields(spec, "bbox tol bodies volume watertight holes strict_holes min_gap sections hinge")
    integer(spec, "bodies", 1)
    boolean(spec, "watertight")
    boolean(spec, "strict_holes")
    number(spec.get("tol", 0.3), "tol", 0)
    if "bbox" in spec:
        vector(spec["bbox"], 3, "bbox", 0)
    if "hinge" in spec:
        hinge = spec["hinge"]
        fields(hinge, "barrel_d lengths tol")
        if spec.get("bodies", 1) != 2:
            raise ValueError("hinge requires bodies=2")
        if number(hinge.get("barrel_d"), "barrel_d") <= 0:
            raise ValueError("barrel_d must be positive")
        if min(vector(hinge.get("lengths"), 2, "lengths")) <= 0:
            raise ValueError("hinge lengths must be positive")
        number(hinge.get("tol", 0.3), "hinge tolerance", 0)
    for key in ("min_gap", "volume"):
        if key in spec:
            low, high = vector(spec[key], 2, key, 0)
            if low > high:
                raise ValueError(f"{key} minimum exceeds maximum")
    for key in ("holes", "sections"):
        entries = spec.get(key, [])
        if not isinstance(entries, (list, tuple)):
            raise ValueError(f"{key} requires a sequence")
        for entry in entries:
            if key == "holes":
                fields(entry, "d count axis tol through open depth at pos_tol origin")
                if number(entry.get("d"), "hole diameter") <= 0:
                    raise ValueError("hole diameter must be positive")
                integer(entry, "count", 0)
                if entry.get("through") is not None:
                    boolean(entry, "through")
                if "open" in entry and (entry["open"] not in ("+", "-") or entry.get("through") is True):
                    raise ValueError("invalid blind-hole opening requirement")
                if entry.get("origin", "world") not in ("world", "bbox_center", "bbox_min"):
                    raise ValueError("invalid hole coordinate origin")
                if "depth" in entry and number(entry["depth"], "depth") <= 0:
                    raise ValueError("hole depth must be positive")
                number(entry.get("pos_tol", 0.3), "pos_tol", 0)
                if not isinstance(entry.get("at", []), (list, tuple, np.ndarray)):
                    raise ValueError("hole positions require a sequence of XY pairs")
                if "count" not in entry and len(entry.get("at", [])) == 0:
                    raise ValueError("hole requirement needs a count or at least one position")
                for position in entry.get("at", []):
                    vector(position, 2, "hole position")
            else:
                fields(entry, "axis at extent inner tol rel")
                boolean(entry, "rel")
                number(entry.get("at"), "section position")
                if not {"extent", "inner"}.intersection(entry):
                    raise ValueError("section needs an extent or inner size")
                for dim in ("extent", "inner"):
                    if dim in entry:
                        vector(entry[dim], 2, dim, 0)
            if entry.get("axis", "Z") not in ("X", "Y", "Z"):
                raise ValueError("invalid section or hole axis")
            number(entry.get("tol", 0), "tol", 0)


def assert_spec(path, spec):
    """Check an exported STL against the requested spec. Returns True only if every line passes.
    spec keys (all optional):
      bbox=(x,y,z) tol=0.3        overall size in the STL's axes
      volume=(lo,hi)              mm^3
      bodies=1                    connected material bodies, including their enclosed cavities; default 1
      watertight=True             default True
      holes=[{d, count, axis='Z', tol=0.15, through=True, depth=None,
              at=[(u,v),...], pos_tol=0.3, origin='world'|'bbox_min'|'bbox_center'}]
         axis Z -> (u,v)=(x,y); X -> (y,z); Y -> (z,x). Circular loops only (slots are ignored).
      strict_holes=False          True: fail on unlisted circular through-holes on X, Y or Z
      hinge={barrel_d, lengths, tol=0.3}  flat Y-axis hinge, reaches from barrel tangents toward -X and +X
      min_gap=(lo, hi)            multi-body parts: closest distance between any two bodies, mm
                                  (print-in-place hinges/joints: use (0.25, 0.8); catches gaps that are really ~0)
      holes[].through=True|False|None    both ends open, one end open, or either
      holes[].open='+'|'-'        blind hole must open toward +axis ('+') or -axis ('-') only (top vs bottom)
      sections=[{axis, at, extent:(w,h) and/or inner:(w,h), tol=0.5, rel=True}]
         cross-section perpendicular to `axis` at height `at` (mm from bbox min if rel, else world).
         extent = outer outline; inner = largest void (cavity, window, bore, recess). Use for lips,
         pockets, rectangular/odd features that the circular-hole detector ignores.
    """
    try:
        _validate_spec(spec)
    except (ValueError, TypeError, OverflowError) as error:
        print(f"FAIL  invalid specification: {error}")
        print("SPEC FAIL")
        return False
    m = trimesh.load(path, force="mesh")
    ok, lines = True, []
    def rep(good, msg):
        nonlocal ok; ok &= bool(good); lines.append(f"{'PASS' if good else 'FAIL'}  {msg}")
    tol = spec.get("tol", 0.3)
    ext = m.bounds[1] - m.bounds[0]
    if "bbox" in spec:
        want = np.array(spec["bbox"], float)
        rep(np.all(np.abs(ext - want) <= tol), f"bbox {ext.round(2).tolist()} vs {want.tolist()} (+/-{tol})")
    rep(m.is_watertight == spec.get("watertight", True), f"watertight={m.is_watertight}")
    try:
        bodies, _ = material_bodies(m)
    except ValueError as error:
        rep(False, f"bodies: {error}")
        print("\n".join(lines)); print("SPEC FAIL")
        return False
    rep(len(bodies) == spec.get("bodies", 1), f"bodies={len(bodies)} vs {spec.get('bodies', 1)}")
    if "hinge" in spec:
        rep(*_check_hinge_leaves(bodies, spec["hinge"]))
    if "min_gap" in spec:
        rep(*check_body_gap(bodies, spec["min_gap"]))
    if "volume" in spec:
        lo, hi = spec["volume"]; rep(lo <= m.volume <= hi, f"volume {m.volume:.0f} in [{lo},{hi}]")
    _check_holes(m, spec.get("holes", []), spec.get("strict_holes", False), rep)
    for s in spec.get("sections", []):
        a = _AX[s.get("axis", "Z")]; u, v = (a + 1) % 3, (a + 2) % 3
        z = s["at"] + (m.bounds[0][a] if s.get("rel", True) else 0.0)
        seg = trimesh.intersections.mesh_plane(m, np.eye(3)[a], np.eye(3)[a] * z)
        tag = f"section {s.get('axis','Z')}={z:.2f}"
        if len(seg) == 0:
            rep(False, f"{tag}: empty"); continue
        st = s.get("tol", 0.5)
        if "extent" in s:                                   # outer outline
            pts = seg.reshape(-1, 3); got = (pts[:, u].max() - pts[:, u].min(), pts[:, v].max() - pts[:, v].min())
            rep(abs(got[0] - s["extent"][0]) <= st and abs(got[1] - s["extent"][1]) <= st,
                f"{tag} outline {got[0]:.2f} x {got[1]:.2f} vs {s['extent']} (+/-{st})")
        if "inner" in s:                                    # largest void (cavity / window / bore) outline
            loops = _chain(seg[:, :, [u, v]])
            best = None
            for i, l in enumerate(loops):
                x, y = l[:, 0], l[:, 1]
                A = abs((x * np.roll(y, -1) - np.roll(x, -1) * y).sum() / 2)
                c = np.array([x.mean(), y.mean()])
                depth = sum(1 for j, l2 in enumerate(loops) if j != i and MplPath(l2).contains_point(c)
                            and abs((l2[:, 0] * np.roll(l2[:, 1], -1) - np.roll(l2[:, 0], -1) * l2[:, 1]).sum() / 2) > A)
                if depth % 2 == 1 and (best is None or A > best[0]):
                    best = (A, x.max() - x.min(), y.max() - y.min())
            if best is None:
                rep(False, f"{tag} inner void: none found")
            else:
                rep(abs(best[1] - s["inner"][0]) <= st and abs(best[2] - s["inner"][1]) <= st,
                    f"{tag} inner void {best[1]:.2f} x {best[2]:.2f} vs {s['inner']} (+/-{st})")
    print("\n".join(lines)); print("SPEC", "PASS" if ok else "FAIL")
    return ok


def list_holes(path, axis="Z"):
    """Describe the circular holes found along `axis` (use it to read an imported part before editing it)."""
    m = trimesh.load(path, force="mesh")
    cl, (u, v), step = _slice_holes(m, axis)
    names = "XYZ"
    out = []
    for k in sorted(cl, key=lambda k: (round(k["c"][0], 1), round(k["c"][1], 1))):
        row = dict(center=k["c"].round(3).tolist(), diameter=round(float(k["d"]), 3), depth=round(float(k["depth"]), 2),
                   through=bool(k["through"]), opens=("+" if k["open_hi"] and not k["open_lo"] else "-" if k["open_lo"] and not k["open_hi"] else "both" if k["through"] else "closed"))
        out.append(row)
        print(f"hole d={row['diameter']} at ({names[u]},{names[v]})={row['center']} depth={row['depth']} through={row['through']} opens={row['opens']}")
    if not out: print(f"no circular holes along {axis}")
    return out


if __name__ == "__main__":
    import sys
    sys.exit(0 if analyze_printability(sys.argv[1]) else 1)
