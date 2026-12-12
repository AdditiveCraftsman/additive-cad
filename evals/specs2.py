"""Hidden specs, tiers 4-7. Same rules as specs.py: written BEFORE any generation."""
import numpy as np, trimesh, sys
import os, pathlib
sys.path.insert(0, str(pathlib.Path(os.environ.get("ADDITIVE_CAD_ROOT", str(pathlib.Path(__file__).resolve().parent.parent / "additive-cad"))) / "scripts"))

from edit_fixture import MOUNT_POINTS, SOURCE_STEP, verify_edit_step

def _slice_radii(m, z):
    seg = trimesh.intersections.mesh_plane(m, [0, 0, 1], [0, 0, z])
    if len(seg) == 0: return None
    p = seg.reshape(-1, 3)[:, :2]; r = np.hypot(p[:, 0], p[:, 1]); return r.min(), r.max()

def _bolt_radii(mesh):
    z0 = mesh.bounds[0][2]
    radii = [_slice_radii(mesh, z0 + z) for z in np.linspace(5, 15, 11)]
    return min(r[0] for r in radii), max(r[1] for r in radii)


def _nut_radii(mesh):
    z0 = mesh.bounds[0][2]
    radii = []
    for z in np.linspace(1.5, 6.5, 11):
        segments = trimesh.intersections.mesh_plane(mesh, [0, 0, 1], [0, 0, z0 + z])
        x, y = segments.reshape(-1, 3)[:, :2].T
        r = np.hypot(x, y)
        radii.append(r[r < 5.5])  # keep bore-side points only
    values = np.concatenate(radii)
    return values.min(), values.max()


def _centered_thread(path):
    mesh = trimesh.load_mesh(path)
    x, y, _ = mesh.bounds.mean(axis=0)
    mesh.apply_translation((-x, -y, 0))
    return mesh


def thread_profiles(paths):
    from gates import helical_profile
    bolt = _centered_thread(paths["bolt"])
    nut = _centered_thread(paths["nut"])
    bolt_min, bolt_max = _bolt_radii(bolt)
    nut_min, nut_max = _nut_radii(nut)
    bolt_ok = 2.75 <= bolt_max <= 3.01 and 2.15 <= bolt_min <= 2.65 and bolt_max - bolt_min > 0.25
    nut_ok = 2.2 <= nut_min <= 2.75 and 3.0 <= nut_max <= 3.45 and nut_max - nut_min > 0.25
    clearance = 2 * (nut_max - bolt_max)
    clearance_ok = abs(clearance - 0.4) <= 0.05
    for name, mesh in (("bolt", bolt), ("nut", nut)):
        if not helical_profile(mesh):
            return False, f"{name} lacks a measurable right-hand single-start 1 mm lead"
    return bolt_ok and nut_ok and clearance_ok, (
        f"bolt radii {bolt_min:.3f}–{bolt_max:.3f}, nut bore radii {nut_min:.3f}–{nut_max:.3f} mm, "
        f"diametral crest-to-groove clearance {clearance:.3f} mm (want 0.40 ± 0.05)")


def thread_mate(paths):
    from gates import check_thread_mating
    return check_thread_mating(trimesh.load_mesh(paths["bolt"]), trimesh.load_mesh(paths["nut"]), pitch=1.0)


def hinge_gap(paths):
    from gates import check_body_gap, material_bodies
    m = trimesh.load(paths["hinge"])
    try:
        bodies, _ = material_bodies(m)
    except ValueError as error:
        return False, f"hinge bodies: {error}"
    if len(bodies) != 2: return False, f"{len(bodies)} bodies (want 2)"
    clearance_ok, detail = check_body_gap(bodies, (0.2, 0.8))
    ext = m.bounds[1] - m.bounds[0]
    size_ok = 80 <= ext[0] <= 92 and abs(ext[1] - 30) <= 0.3 and 3.5 <= ext[2] <= 9.5
    return clearance_ok and size_ok, f"hinge: {detail}; extents {ext.round(1).tolist()} (want x 80-92, y 30, z 3.5-9.5)"

def _circular_sections(mesh, y, radius, tolerance):
    from gates import _chain

    segment = trimesh.intersections.mesh_plane(mesh, [0, 1, 0], [0, y, 0])
    centers = []
    for loop in _chain(segment[:, :, [0, 2]]):
        if len(loop) < 12:
            continue
        origin = loop.mean(axis=0)
        points = loop - origin
        squared = np.einsum("ij,ij->i", points, points)
        center = np.linalg.lstsq(np.column_stack((2 * points, np.ones(len(loop)))), squared, rcond=None)[0][:2]
        radii = np.linalg.norm(points - center, axis=1)
        if abs(radii.mean() - radius) <= tolerance and np.ptp(radii) <= 0.08:
            centers.append(origin + center)
    return centers


def _hinge_axis(bodies, y_min, depth):
    """Find coaxial pin and bore sections on opposite leaves."""
    observations = []
    for y in y_min + depth * np.linspace(0.105, 0.895, 11):
        pin_centers = [_circular_sections(body, y, 2.0, 0.15) for body in bodies]
        bore_centers = [_circular_sections(body, y, 2.4, 0.15) for body in bodies]
        for index, centers in enumerate(pin_centers):
            for x, z in centers:
                point = [[x, y, z]]
                if not any(np.linalg.norm(np.array([x, z]) - center) <= 0.10
                           for center in bore_centers[1 - index]):
                    continue
                if bodies[index].contains(point)[0] and not bodies[1 - index].contains(point)[0]:
                    observations.append((index, y, np.array([x, z])))
    if not observations:
        raise ValueError("no matching Ø4 pin and bore on opposite bodies")
    owner, first_y, origin = observations[0]
    if any(index != owner or np.linalg.norm(center - origin) > 0.05
           for index, _, center in observations):
        raise ValueError("pin and bore do not identify one straight Y axis")
    if len(observations) < 2 or observations[-1][1] - first_y < 2.0:
        raise ValueError("pin and bore axis needs matching sections at least 2 mm apart")
    x, z = np.mean([center for _, _, center in observations], axis=0)
    return owner, np.array([x, first_y, z])


def _hinge_travel(fixed, moving, radius, direction):
    """Certify at least 0.25 mm clearance through a signed 90° sweep."""
    from manifold3d import Error

    clearance = 0.25
    resolution = 0.05  # degrees, below which an unresolved interval fails
    intervals = [(0.0, 90.0)]
    unresolved = None
    while intervals:
        low, high = intervals.pop()
        angle = (low + high) / 2
        rotated = moving.rotate((0, direction * angle, 0))
        # No point can move more than this chord length from the midpoint
        # pose. Distance can decrease by at most that displacement.
        motion_bound = 2 * radius * np.sin(np.radians(high - low) / 4)
        search = clearance + motion_bound + 1e-6
        gap = fixed.min_gap(rotated, search)
        if not np.isfinite(gap):
            return False, "could not measure a finite rotation gap"
        if gap >= clearance + motion_bound:
            continue
        if high - low > resolution:
            intervals.extend(((angle, high), (low, angle)))
            continue
        if gap < clearance:
            overlap = fixed ^ rotated
            if overlap.status() != Error.NoError:
                return False, f"solid intersection failed at {direction * angle:+.2f}°"
            return False, (f"gap {gap:.4f} mm at {direction * angle:+.2f}° "
                           f"(need {clearance:.2f} mm, overlap {overlap.volume():.4g} mm³)")
        if unresolved is None:
            unresolved = direction * angle
    if unresolved is not None:
        return False, f"could not certify {clearance:.2f} mm clearance near {unresolved:+.2f}°"
    return True, f"certified {direction * 90:+d}° travel with at least {clearance:.2f} mm clearance"


def hinge_motion(paths):
    from manifold3d import Error
    from gates import _manifold, material_bodies

    mesh = trimesh.load_mesh(paths["hinge"])
    try:
        bodies, _ = material_bodies(mesh)
        if len(bodies) != 2:
            return False, f"hinge motion needs two material bodies, found {len(bodies)}"
        owner, pivot = _hinge_axis(bodies, mesh.bounds[0, 1], mesh.extents[1])
    except ValueError as error:
        return False, f"hinge axis: {error}"
    # Measure from the nominal 4 mm barrel radius to each leaf's outer edge.
    # Sorting by the outward reach makes this independent of STL body order.
    edges = []
    for leaf in bodies:
        offsets = leaf.bounds[:, 0] - pivot[0]
        edges.append(offsets[np.argmax(np.abs(offsets))])
    left, right = sorted(edges)
    lengths = (-left - 4.0, right - 4.0)
    if any(abs(length - 40.0) > 0.3 for length in lengths):
        return False, f"leaf lengths {lengths[0]:.2f}, {lengths[1]:.2f} mm (each requires 40 ± 0.3 mm)"
    fixed, moving = [_manifold(bodies[i]).translate(tuple(-pivot)) for i in (owner, 1 - owner)]
    if any(body.status() != Error.NoError or body.is_empty() for body in (fixed, moving)):
        return False, "could not convert both hinge leaves to solids"
    # Beyond the knuckles both leaves must have a flat, 3 mm thick plate.
    # Compare a full-width working region, leaving 0.3 mm at the free edges.
    from manifold3d import Manifold
    for leaf, edge in zip(bodies, edges):
        sign = np.sign(edge)
        x0, x1 = sorted((16 * sign, edge - 0.3 * sign))
        y0, y1 = mesh.bounds[:, 1] - pivot[1]
        y0 += 0.3
        size = (x1 - x0, y1 - y0 - 0.3)
        solid = _manifold(leaf).translate(tuple(-pivot))
        region = Manifold.cube((*size, mesh.extents[2] + 2)).translate(
            (x0, y0, mesh.bounds[0, 2] - pivot[2] - 1))
        plate = region ^ solid
        if plate.status() != Error.NoError or plate.is_empty():
            return False, "leaf thickness: missing working plate"
        bounds = plate.bounding_box()
        bottom, top = bounds[2], bounds[5]
        if abs(bottom + 4) > 0.30001 or abs(top - bottom - 3) > 0.30001:
            return False, f"leaf thickness {top - bottom:.3f} mm or bed position outside tolerance"
        required = Manifold.cube((*size, 2.7)).translate((x0, y0, bottom))
        missing = required - plate
        if missing.status() != Error.NoError or missing.volume() > 1e-5:
            return False, "leaf thickness below 2.7 mm within the flat working plate"
    radius = np.linalg.norm(bodies[1 - owner].vertices[:, [0, 2]] - pivot[[0, 2]], axis=1).max()
    details = []
    for direction in (1, -1):
        passed, detail = _hinge_travel(fixed, moving, radius, direction)
        if passed:
            return True, detail
        details.append(detail)
    return False, "hinge cannot complete 90° in either direction: " + " | ".join(details)


def probes(path, inside, outside):
    m = trimesh.load(path)
    bad = []
    pts = np.array(inside + outside, float); res = m.contains(pts)
    for i, p in enumerate(pts):
        want = i < len(inside)
        if bool(res[i]) != want: bad.append((p.tolist(), "should be material" if want else "should be empty"))
    return not bad, "probes ok" if not bad else f"probe failures {bad}"

BEZEL_MOUNT_POINTS = [(54, 34), (-54, 34), (54, -34), (-54, -34)]


def bezel_profile(paths):
    """Check the rounded outline, offset window and rear recess over the entire bezel."""
    from manifold3d import CrossSection, Error
    from gates import _manifold

    mesh = trimesh.load_mesh(paths["bezel"])
    if not mesh.is_volume:
        return False, "bezel comparison needs a closed positive-volume mesh"
    origin = mesh.bounds.mean(axis=0)
    origin[2] = mesh.bounds[0, 2]
    mesh.apply_translation(-origin)
    width, depth, _ = mesh.extents
    delivered = _manifold(mesh)
    if delivered.status() != Error.NoError or delivered.is_empty():
        return False, f"cannot compare bezel solid: {delivered.status()}"

    def envelope(radius, outline_margin, edge_allowance, recess_depth, thickness, hole_radius):
        # A rounded rectangle is the offset of its smaller square-cornered core.
        core = CrossSection.square((width - 2 * radius, depth - 2 * radius), center=True)
        outline = core.offset(radius + outline_margin, circular_segments=128)
        window = CrossSection.square((84 + 2 * edge_allowance, 44 + 2 * edge_allowance),
                                     center=True).translate((0, 4))
        recess = CrossSection.square((100 + 2 * edge_allowance, 60 + 2 * edge_allowance), center=True)
        face = outline - window
        hole = CrossSection.circle(hole_radius, 128)
        for xy in BEZEL_MOUNT_POINTS:
            face = face - hole.translate(xy)
        return face.extrude(thickness) - recess.extrude(recess_depth)

    # The shared hole gate checks individual diameters and centre positions.
    # Give both their existing tolerances when bounding the removed material.
    hole_band = 0.30 + 0.15 / 2
    edge_band = 0.30 + 1e-5  # allow float32 STL rounding at a tolerance boundary
    required = envelope(radius=6.25, outline_margin=-0.02, edge_allowance=edge_band,
                        recess_depth=2.25, thickness=2.70 - 1e-5,
                        hole_radius=(2.25 + hole_band) / np.cos(np.pi / 128))
    permitted = envelope(radius=5.75, outline_margin=0.02, edge_allowance=-edge_band,
                         recess_depth=1.75, thickness=3.30 + 1e-5, hole_radius=2.25 - hole_band)
    for solid in (required, permitted):
        if solid.status() != Error.NoError or solid.is_empty():
            return False, "could not construct the bezel comparison envelopes"

    problems = []
    for label, region in (("missing bezel material", required - delivered),
                          ("extra bezel material", delivered - permitted)):
        if region.status() != Error.NoError:
            return False, "bezel solid comparison failed"
        if region.volume() > 1e-5:
            bounds = [round(value, 3) for value in region.bounding_box()]
            problems.append(f"{label}: {region.volume():.4g} mm³, plate-relative bounds {bounds}")
    return (False, " | ".join(problems)) if problems else (True, "bezel outline, window and recess fit")


def elbow_profile(paths):
    """Check the entire bore and wall of the two straight legs and quarter bend."""
    from manifold3d import CrossSection, Error, Manifold
    from gates import _manifold

    mesh = trimesh.load_mesh(paths["elbow"])
    if not mesh.is_volume:
        return False, "elbow comparison needs a closed positive-volume mesh"

    # Register the elbow to its flat inlet, independent of its bed position.
    inlet_z = mesh.bounds[0, 2]
    rim = mesh.vertices[np.abs(mesh.vertices[:, 2] - inlet_z) <= 1e-5, :2]
    if len(rim) < 3:
        return False, "cannot identify a flat elbow inlet"
    center = (rim.min(axis=0) + rim.max(axis=0)) / 2
    mesh.apply_translation([-center[0], -center[1], -inlet_z])
    delivered = _manifold(mesh)
    if delivered.status() != Error.NoError or delivered.is_empty():
        return False, f"cannot compare elbow solid: {delivered.status()}"

    def shell(inner_radius, outer_radius, outlet_length):
        sides = 128
        ring = CrossSection.circle(outer_radius, sides) - CrossSection.circle(inner_radius, sides)
        inlet = ring.extrude(15)
        bend = ring.translate((30, 0)).revolve(256, 90)
        bend = bend.rotate((90, 0, 180)).translate((30, 0, 15))
        outlet = ring.extrude(outlet_length).rotate((0, 90, 0)).translate((30, 0, 45))
        return inlet + bend + outlet

    # The end-section diameter tolerance is 0.60 mm. Allow another 0.02
    # mm radially for curved surfaces represented by mesh chords.
    band = 0.30 + 0.02
    required = shell(8 + band, 10 - band, 15 - 0.30)
    permitted = shell(8 - band, 10 + band, 15 + 0.30)
    if any(solid.status() != Error.NoError or solid.is_empty() for solid in (required, permitted)):
        return False, "could not construct the elbow comparison envelopes"
    differences = (
        ("missing elbow wall material", required - delivered),
        ("extra material in the bore or outside the elbow", delivered - permitted),
    )
    problems = []
    for label, region in differences:
        if region.status() != Error.NoError:
            return False, "elbow solid comparison failed"
        if region.volume() > 1e-5:
            bounds = [round(value, 3) for value in region.bounding_box()]
            problems.append(f"{label}: {region.volume():.4g} mm³, inlet-relative bounds {bounds}")
    if problems:
        return False, " | ".join(problems)
    return True, "open bore and wall along both straight legs and the 30 mm radius bend"


def funnel_profile(paths):
    """Check the whole T6a passage and its outer wall against a straight taper."""
    from manifold3d import Error, Manifold
    from gates import _manifold

    mesh = trimesh.load_mesh(paths["funnel"])
    if not mesh.is_volume:
        return False, "funnel comparison needs a closed positive-volume mesh"
    center = mesh.bounds.mean(axis=0)
    center[2] = mesh.bounds[0, 2]
    mesh.apply_translation(-center)
    height = mesh.extents[2]
    if abs(height - 30) > 0.30:
        return False, f"funnel height {height:.3f} mm (want 30.00 ± 0.30)"
    delivered = _manifold(mesh)
    if delivered.status() != Error.NoError or delivered.is_empty():
        return False, f"cannot compare funnel solid: {delivered.status()}"

    # Fit the straight bore from two rings near the lips. The Boolean
    # comparison below checks the rest of the passage, including both lips.
    angles = np.arange(16) * (2 * np.pi / 16)
    directions = np.column_stack((np.cos(angles), np.sin(angles), np.zeros(len(angles))))
    radii = []
    for z in (1.0, height - 1.0):
        origins = np.tile([0, 0, z], (len(angles), 1))
        points, _, _ = mesh.ray.intersects_location(origins, directions, multiple_hits=False)
        if len(points) != len(angles):
            return False, f"cannot measure the funnel bore at Z={z:g} mm"
        radii.append(float(np.median(np.linalg.norm(points[:, :2], axis=1))))

    slope = (radii[1] - radii[0]) / (height - 2)
    ends = np.array([radii[0] - slope, radii[1] + slope])
    mesh_margin = 0.02  # mm, radial allowance for STL chords and the fitted radii
    if np.any(np.abs(ends - [5, 20]) > 0.25 + mesh_margin):
        return False, f"funnel opening diameters {(2 * ends).round(3).tolist()} mm (want 10 and 40 ± 0.50)"

    sides = 144
    polygon_margin = np.cos(np.pi / sides)
    taper_band = 0.10 + mesh_margin

    def cone(radii, circumscribed=False):
        bottom, top = radii / polygon_margin if circumscribed else radii
        return Manifold.cylinder(height, bottom, top, circular_segments=sides)

    # Parallel tapered walls have greater horizontal separation than normal
    # thickness. Use the measured slope to convert the wall tolerance.
    radial_per_normal = np.hypot(1, slope)
    minimum_outer = ends + 1.75 * radial_per_normal - mesh_margin
    maximum_outer = ends + 2.25 * radial_per_normal + mesh_margin
    required = cone(minimum_outer) - cone(ends + taper_band, circumscribed=True)
    permitted = cone(maximum_outer, circumscribed=True) - cone(ends - taper_band)
    differences = (
        ("missing cone wall material", required - delivered),
        ("extra material inside the passage or outside the cone wall", delivered - permitted),
    )
    problems = []
    for label, region in differences:
        if region.status() != Error.NoError:
            return False, "funnel solid comparison failed"
        if region.volume() > 1e-5:
            bounds = [round(value, 3) for value in region.bounding_box()]
            problems.append(f"{label}: {region.volume():.4g} mm³, local bounds {bounds}")
    if problems:
        return False, " | ".join(problems)
    return True, "whole-solid taper, open passage and wall envelopes"


def edit_probes(paths):
    m = trimesh.load(paths["edit"])
    return probes(paths["edit"], inside=[(20, 0, 0), (31, 8, 0), (31, -8, 0), (0, 0, 0)], outside=[(30.5, 0, 0), (32, 4, 0), (29, -4.9, 0)])

CASES2 = [
 dict(id="t4a_thread_pair", tier=4, files=["bolt", "nut"],
  prompt="Make an M6 x 1.0 threaded stud (no head) 20 mm long, and a matching nut 8 mm thick with a 12 mm round outside diameter. Both will be printed on an FDM printer and the nut has to turn on the stud by hand, so allow 0.4 mm total (diametral) clearance in the threads. Axes vertical, each part standing on its flat end. Two separate parts: t4a_thread_pair_bolt and t4a_thread_pair_nut.",
  specs={"bolt": {"bbox": (5.9, 5.9, 20), "tol": 0.35}, "nut": {"bbox": (12, 12, 8), "tol": 0.3}},
  extra=[thread_profiles, thread_mate]),
 dict(id="t5a_hinge", tier=5, files=["hinge"],
  prompt="A print-in-place hinge, one STL, two separate bodies that can rotate against each other by at least 90 degrees from flat in at least one direction after printing. Two flat leaves, each 40 mm long (X) x 30 mm wide (Y) x 3 mm thick, lying flat on the bed with their long faces down, joined along a 30 mm edge by a pin hinge whose axis runs along Y. Barrel outside diameter 8 mm, pin diameter 4 mm, 0.4 mm clearance between all moving parts so they do not fuse when printed.",
  specs={"hinge": {"watertight": True, "bodies": 2, "min_gap": (0.25, 0.8)}}, extra=[hinge_gap, hinge_motion]),
 dict(id="t6a_funnel", tier=6, files=["funnel"],
  prompt="A plain cone-shaped funnel, open at both ends, 30 mm tall, standing on its small end. Inside diameter 40 mm at the top opening and 10 mm at the bottom spout, straight taper between them, 2 mm wall. No separate neck.",
  specs={"funnel": {}}, extra=[funnel_profile]),
 dict(id="t6b_elbow", tier=6, files=["elbow"],
  prompt="A 90 degree pipe elbow, 20 mm outside diameter and 16 mm inside diameter. Centerline path in the XZ plane: start at the origin going straight up +Z for 15 mm, then bend toward +X with a 30 mm centerline bend radius, then go straight along +X for 15 mm. Hollow all the way through. Print as one part.",
  specs={"elbow": {"bbox": (55, 20, 55), "tol": 0.8,
         "sections": [{"axis": "Z", "at": 2.0, "extent": (20, 20), "inner": (16, 16), "tol": 0.6}, {"axis": "X", "at": 53.0, "extent": (20, 20), "inner": (16, 16), "tol": 0.6}]}},
  extra=[elbow_profile]),
 dict(id="t7a_bezel", tier=7, files=["bezel"],
  prompt="Replacement kiosk panel bezel, from my caliper notes. Flat plate 120 x 80 x 3 mm, outside corners rounded R6. Front face up, back face on the bed. A rectangular window 84 x 44 mm through the plate, centered left-to-right and sitting 4 mm toward the top (+Y) of plate center. On the back face a 100 x 60 mm recess, centered, 2 mm deep, for a membrane overlay (the window opens into this recess). Four M4 clearance holes, 4.5 mm, centered 6 mm in from each edge (so at plus/minus 54 mm and plus/minus 34 mm from center).",
  specs={"bezel": {"bbox": (120, 80, 3),
         "holes": [{"d": 4.5, "axis": "Z", "count": 4, "origin": "bbox_center", "at": BEZEL_MOUNT_POINTS}],
         "sections": [{"axis": "Z", "at": 0.5, "inner": (100, 60), "tol": 0.6}, {"axis": "Z", "at": 2.5, "inner": (84, 44), "tol": 0.6}]}},
  extra=[bezel_profile]),
 dict(id="t7b_edit", tier=7, files=["edit"], inputs=[SOURCE_STEP.name],
  prompt="I have a Raspberry Pi mounting plate as a STEP file (in your work directory: pi3b_mount_fixed.step). Edit it, don't rebuild it from scratch: enlarge the four mounting holes from 2.8 mm to 3.2 mm, and cut a notch into the +X edge: 10 mm wide along Y, centered on Y=0, 4 mm deep along X, through the full 3 mm plate thickness. Everything else stays exactly as is. Export the edited part.",
  specs={"edit": {"bbox": (65, 56, 8), "volume": (10987, 11209), "holes": [{"d": 3.2, "axis": "Z", "count": 4, "origin": "world", "at": MOUNT_POINTS}], "strict_holes": True}},
  extra=[edit_probes], step_checks=[verify_edit_step]),
]
