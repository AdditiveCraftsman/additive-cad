"""Hidden specs for the additive-cad ladder. Written BEFORE any generation. Do not show to generating agents."""
from itertools import product

import numpy as np
import trimesh

def lid_fit(path):
    """Check T1b plate and lip heights, centring and fit in the opening."""
    from manifold3d import Error, Manifold
    from gates import _manifold

    mesh = trimesh.load_mesh(path)
    if not mesh.is_volume:
        return False, "lid comparison needs a closed positive-volume mesh"
    origin = mesh.bounds[0]
    width, depth, height = (float(value) for value in mesh.extents)
    delivered = _manifold(mesh).translate(tuple(-origin))
    if delivered.status() != Error.NoError or delivered.is_empty():
        return False, f"cannot compare lid solid: {delivered.status()}"

    # The flange is the plate underside and the top of the lip. Bound its
    # height from both faces so each of the two heights is within tolerance.
    flange_low = max(1.75, height - 2.25)
    flange_high = min(2.25, height - 1.75)
    if flange_low > flange_high:
        return False, "lid height cannot fit both 2.00 ± 0.25 mm layers"
    required_plate = Manifold.cube((width, depth, height - flange_high)).translate((0, 0, flange_high))
    allowed_plate = Manifold.cube((width, depth, height - flange_low)).translate((0, 0, flange_low))

    lip = np.array((75.4, 45.4))
    center = np.array((width, depth)) / 2
    tolerance = 0.25
    lower, upper = center - lip / 2, center + lip / 2
    limit = lip + 2 * tolerance
    allowed_lip = Manifold.cube((*limit, flange_low)).translate((*(lower - tolerance), 0))
    missing = required_plate - delivered
    excess = delivered - (allowed_plate + allowed_lip)
    if any(region.status() != Error.NoError for region in (missing, excess)):
        return False, "lid solid comparison failed"
    problems = []
    for label, region in (("missing plate material", missing), ("material outside the plate/lip envelope", excess)):
        if region.volume() > 1e-5:
            bounds = [round(value, 3) for value in region.bounding_box()]
            problems.append(f"{label}: {region.volume():.4g} mm³, local bounds {bounds}")

    # Permit both hollow and solid lips. Check that their footprint reaches
    # all four expected edges low on the lip and near the flange.
    for z in (0.35, 1.4):
        segments = trimesh.intersections.mesh_plane(mesh, [0, 0, 1], origin + [0, 0, z])
        if not len(segments):
            problems.append(f"no lip section at Z={z:g} mm")
            continue
        points = segments.reshape(-1, 3)[:, :2] - origin[:2]
        section = np.array([points.min(axis=0), points.max(axis=0)])
        if np.any(np.abs(section - [lower, upper]) > tolerance):
            problems.append(f"lip section at Z={z:g} mm outside its centred footprint tolerance: "
                            f"{section.round(3).tolist()}")
    if problems:
        return False, " | ".join(problems)
    return True, "plate and lip height envelopes, centred lip sections"


def enclosure_thickness(path):
    """Measure the two walls on each horizontal axis and the open-top floor."""
    mesh = trimesh.load_mesh(path)
    origin = mesh.bounds[0]
    tolerance = 0.25
    checks = (
        (0, [(-1, y, z) for y, z in product((10, 40), (6, 14, 24))] +
             [(-1, 25, z) for z in (6, 24)], ("X-min wall", "X-max wall")),
        (1, [(x, -1, z) for x, z in product((12, 40, 68), (6, 15, 24))],
             ("Y-min wall", "Y-max wall")),
        (2, [(x, y, -1) for x, y in product((12, 40, 68), (10, 25, 40))], ("floor",)),
    )
    problems = []
    summary = []
    for axis, points, names in checks:
        # Avoid the end-wall bore and sample multiple heights and positions.
        rays = np.asarray(points, dtype=float) + origin
        directions = np.broadcast_to(np.eye(3)[axis], rays.shape).copy()
        locations, ray_ids, _ = mesh.ray.intersects_location(rays, directions)
        measured = []
        for index, point in enumerate(points):
            hits = np.sort(locations[ray_ids == index, axis])
            if len(hits) != 2 * len(names):
                problems.append(f"{'XYZ'[axis]} probe {point}: expected {2 * len(names)} "
                                f"surface hits, found {len(hits)}")
                continue
            spans = hits[1::2] - hits[::2]
            measured.extend(spans)
            for label, thickness in zip(names, spans):
                if abs(thickness - 2.0) > tolerance:
                    problems.append(f"{label} at {point}: {thickness:.3f} mm (want 2.00 ± {tolerance:.2f})")
        if measured:
            summary.append(f"{'/'.join(names)} {min(measured):.3f}–{max(measured):.3f} mm")
    if problems:
        return False, " | ".join(problems[:5]) + (f" | {len(problems) - 5} more" if len(problems) > 5 else "")
    return True, " | ".join(summary)


def enclosure_solid(path):
    """Check required and permitted material throughout the rectangular T1a box."""
    from manifold3d import Error, Manifold
    from gates import _manifold

    mesh = trimesh.load_mesh(path)
    if not mesh.is_volume:
        return False, "enclosure comparison needs a closed positive-volume mesh"
    width, depth, height = (float(value) for value in mesh.extents)
    delivered = _manifold(mesh).translate(tuple(-mesh.bounds[0]))
    if delivered.status() != Error.NoError or delivered.is_empty():
        return False, f"cannot compare enclosure solid: {delivered.status()}"

    outer = Manifold.cube((width, depth, height))

    def shell(thickness):
        cavity = Manifold.cube((width - 2 * thickness, depth - 2 * thickness, height))
        return outer - cavity.translate((thickness, thickness, thickness))

    required_shell = shell(1.75)
    allowed_shell = shell(2.25)
    # The bore check owns the 0.3 mm position and 0.15 mm diameter tolerances.
    # Give its envelope both allowances, plus outward polygon correction.
    segments = 96
    radius_allowance = 0.3 + 0.15 / 2
    inner_radius = 3 - radius_allowance
    outer_radius = (3 + radius_allowance) / np.cos(np.pi / segments)
    narrow_bore = Manifold.cylinder(4, inner_radius, circular_segments=segments).rotate((0, 90, 0))
    wide_bore = Manifold.cylinder(4, outer_radius, circular_segments=segments).rotate((0, 90, 0))
    volume_noise = 1e-5  # mm³, for numerical residue on coincident mesh surfaces

    variants = []
    for end, bore_start in (("X-min", -1), ("X-max", width - 3)):
        bore_at = (bore_start, 25, 15)
        required = required_shell - wide_bore.translate(bore_at)
        allowed = allowed_shell - narrow_bore.translate(bore_at)
        missing = required - delivered
        extra = delivered - allowed
        if any(region.status() != Error.NoError for region in (missing, extra)):
            return False, f"solid comparison failed at the {end} bore candidate"
        if missing.volume() <= volume_noise and extra.volume() <= volume_noise:
            return True, f"whole-solid wall and floor envelope fits with an {end} bore"
        variants.append((missing.volume() + extra.volume(), end, missing, extra))

    _, end, missing, extra = min(variants, key=lambda variant: variant[0])
    violations = []
    for label, region in (("missing required material", missing), ("extra material", extra)):
        if region.volume() > volume_noise:
            bounds = [round(value, 3) for value in region.bounding_box()]
            violations.append(f"{label}: {region.volume():.4g} mm³, local bounds {bounds}")
    return False, f"whole-solid enclosure ({end} bore): " + " | ".join(violations)


PI_MOUNT_POINTS = [(29, 24.5), (-29, 24.5), (29, -24.5), (-29, -24.5)]


def pi_standoffs(path, post_height=5.0):
    """Check each T3a standoff against independent height and diameter limits."""
    from manifold3d import Error, Manifold, OpType
    from gates import _manifold

    mesh = trimesh.load_mesh(path)
    if not mesh.is_volume:
        return False, "standoff comparison needs a closed positive-volume mesh"
    origin = mesh.bounds[0]
    width, depth, height = (float(value) for value in mesh.extents)
    delivered = _manifold(mesh).translate(tuple(-origin))
    if delivered.status() != Error.NoError or delivered.is_empty():
        return False, f"cannot compare standoff solids: {delivered.status()}"

    centers = [(width / 2 + x, depth / 2 + y) for x, y in PI_MOUNT_POINTS]
    # Start underneath the plate, using a point just inboard of each post.
    base_points = [(x - np.copysign(4.5, dx), y, -1)
                   for (x, y), (dx, _) in zip(centers, PI_MOUNT_POINTS)]
    locations, indices, _ = mesh.ray.intersects_location(
        np.asarray(base_points) + origin, np.tile([0, 0, 1], (len(centers), 1)))
    plate_top = []
    for index, point in enumerate(PI_MOUNT_POINTS):
        hits = np.sort(locations[indices == index, 2] - origin[2])
        if len(hits) != 2 or abs(hits[0]) > 0.25 or abs(hits[1] - hits[0] - 3.0) > 0.25:
            return False, f"plate near standoff {point}: expected a 3.00 ± 0.25 mm plate, found {hits.round(3).tolist()}"
        plate_top.append(float(hits[1]))

    segments = trimesh.intersections.mesh_plane(mesh, [0, 0, 1], origin + [0, 0, 4.0])
    section = segments.reshape(-1, 3)[:, :2] - origin[:2]
    problems, allowed_posts = [], []
    sides = 96
    polygon_margin = np.cos(np.pi / sides)
    volume_noise = 1e-5
    for point, (x, y), base in zip(PI_MOUNT_POINTS, centers, plate_top):
        nearby = section[np.all(np.abs(section - [x, y]) <= 4.1, axis=1)]
        if not len(nearby):
            problems.append(f"standoff {point}: missing section above the plate")
            continue
        center = (nearby.min(axis=0) + nearby.max(axis=0)) / 2
        if np.linalg.norm(center - [x, y]) > 0.30:
            problems.append(f"standoff {point}: centre outside 0.30 mm of mounting pattern")
            continue

        # Keep the position and diameter tolerances separate. The minimum
        # annulus excludes the bore's allowed diameter and positional range.
        bore_radius = (1.35 + 0.15 / 2 + 0.30) / polygon_margin
        bore = Manifold.cylinder(post_height + 2, bore_radius, circular_segments=sides).translate((x, y, base - 1))
        required = Manifold.cylinder(post_height - 0.25, 2.875, circular_segments=sides).translate((*center, base)) - bore
        allowed = Manifold.cylinder(post_height + 0.25, 3.125 / polygon_margin, circular_segments=sides).translate(
            (*center, base))
        allowed_posts.append(allowed)
        window = Manifold.cube((10, 10, height + 1)).translate((x - 5, y - 5, base))
        missing = required - delivered
        extra = (delivered ^ window) - allowed
        if any(region.status() != Error.NoError for region in (missing, extra)):
            return False, f"solid comparison failed for standoff {point}"
        for label, region in (("missing required material", missing), ("outside the permitted envelope", extra)):
            if region.volume() > volume_noise:
                problems.append(f"standoff {point}: {label} ({region.volume():.4g} mm³)")

    if problems:
        return False, " | ".join(problems)
    allowed_plate = Manifold.cube((width, depth, max(plate_top)))
    outlying = Manifold.batch_boolean([delivered, allowed_plate, *allowed_posts], OpType.Subtract)
    if outlying.status() != Error.NoError:
        return False, "cannot compare material outside the four standoffs"
    if outlying.volume() > volume_noise:
        bounds = [round(value, 3) for value in outlying.bounding_box()]
        return False, f"material outside the four standoffs: {outlying.volume():.4g} mm³, local bounds {bounds}"
    return True, f"four standoffs meet their {post_height:.2f} ± 0.25 mm height and 6.00 ± 0.25 mm diameter envelopes"


CASE_POST_POINTS = list(product((-18.75, 18.75), (-12, 12)))


def circuit_board_case(path):
    """Check the T3b shell, cavity and each floor-mounted post."""
    from manifold3d import Error, Manifold, OpType
    from gates import _manifold

    mesh = trimesh.load_mesh(path)
    if not mesh.is_volume:
        return False, "case comparison needs a closed positive-volume mesh"
    mesh.apply_translation(-mesh.bounds[0])
    width, depth, height = mesh.extents
    half = np.array([width, depth]) / 2
    delivered = _manifold(mesh)
    if delivered.status() != Error.NoError or delivered.is_empty():
        return False, f"cannot compare case solid: {delivered.status()}"

    cavity_faces = []
    for axis, span, expected in ((0, width, 42.5), (1, depth, 29.0)):
        axis_name = "XY"[axis]
        start = np.array([*half, 10.0])
        start[axis] = -1
        locations, _, _ = mesh.ray.intersects_location([start], [np.eye(3)[axis]])
        hits = np.sort(locations[:, axis])
        if len(hits) != 4:
            return False, f"{axis_name} cavity at Z=10: expected four wall intersections"
        inside_low, inside_high = hits[1:3]
        if (abs(inside_high - inside_low - expected) > 0.25
                or not 1.75 <= inside_low <= 2.25
                or not 1.75 <= span - inside_high <= 2.25):
            return False, (f"{axis_name} cavity span {inside_high - inside_low:.3f} mm "
                           f"(want {expected:g} ± 0.25); walls {inside_low:.3f} and "
                           f"{span - inside_high:.3f} mm (want 2.00 ± 0.25)")
        cavity_faces.append((inside_low, inside_high))

    outer = Manifold.cube((width, depth, height))

    def shell(wall, floor):
        cavity = Manifold.cube((width - 2 * wall, depth - 2 * wall, height))
        return outer - cavity.translate((wall, wall, floor))

    problems = []
    permitted = [shell(2.25, 3.25)]

    def compare(region, label):
        if region.status() != Error.NoError:
            problems.append(f"{label}: solid comparison failed")
        elif region.volume() > 1e-5:
            bounds = [round(value, 3) for value in region.bounding_box()]
            problems.append(f"{label}: {region.volume():.4g} mm³, local bounds {bounds}")

    compare(shell(1.75, 2.75) - delivered, "missing required wall or floor material")
    angles = np.radians(np.linspace(12, 78, 7))
    inward_arc = np.column_stack((np.cos(angles), np.sin(angles)))
    polygon_margin = np.cos(np.pi / 96)
    radius_mesh_margin = 0.01  # mm for facet chord error and perimeter fit
    for point in CASE_POST_POINTS:
        target = half + point
        signs = np.sign(point)
        wall_corner = [faces[int(sign > 0)] for faces, sign in zip(cavity_faces, signs)]
        expected_center = wall_corner - 2.5 * signs

        floor_probe = [*(target - 4 * signs), -1]
        locations, _, _ = mesh.ray.intersects_location([floor_probe], [[0, 0, 1]])
        hits = np.sort(locations[:, 2])
        if len(hits) != 2 or not 2.75 <= hits[-1] <= 3.25:
            return False, f"floor near post {point}: expected 3.00 ± 0.25 mm, found {hits.round(3).tolist()}"
        base = float(hits[-1])

        # Observe the round perimeter from inside the cavity, away from its
        # two tangencies with the walls and away from the blind pilot.
        directions = np.column_stack((inward_arc * signs, np.zeros(len(angles))))
        start = np.array([*target, base + 2]) - 5 * directions
        locations, _, _ = mesh.ray.intersects_location(start, directions, multiple_hits=False)
        if len(locations) != len(angles):
            return False, f"post {point}: missing part of the inward-facing perimeter"
        xy = locations[:, :2] - target
        fit, _, rank, _ = np.linalg.lstsq(
            np.column_stack((2 * xy, np.ones(len(xy)))), np.sum(xy ** 2, axis=1), rcond=None)
        center = target + fit[:2]
        if rank < 3 or np.any(np.abs(center - expected_center) > 0.25):
            return False, f"post {point}: expected a round post centred 2.50 ± 0.25 mm in from both walls"

        # The pilot may be off-centre and up to 3.5 mm deep at the minimum
        # post height. The existing hole gate checks its actual position,
        # opening, diameter and depth.
        pilot = Manifold.cylinder(5, (0.9 + 0.075 + 0.3) / polygon_margin, circular_segments=96)
        pilot = pilot.translate((*target, base + 0.25))
        minimum = Manifold.cylinder(3.75, 2.375 - radius_mesh_margin, circular_segments=96).translate((*center, base))
        maximum = Manifold.cylinder(5.25, (2.625 + radius_mesh_margin) / polygon_margin, circular_segments=96)
        # Extend down one millimetre into the permitted floor so the
        # envelope covers the root even when the mesh floor is uneven.
        permitted.append(maximum.translate((*center, base - 1)))
        compare(minimum - pilot - delivered, f"post {point} missing required material")

    excess = Manifold.batch_boolean([delivered, *permitted], OpType.Subtract)
    compare(excess, "extra material outside the case and post envelopes")
    if problems:
        return False, " | ".join(problems)
    return True, "whole-solid case shell and four floor-mounted post envelopes"


CASES = [
 dict(id="t0a_plate", tier=0,
  prompt="Make me a 60 x 40 x 8 mm mounting plate with a 4.5 mm hole in each corner, centered 6 mm in from each edge. Hole axes run through the 8 mm thickness.",
  spec={"bbox": (60, 40, 8), "holes": [{"d": 4.5, "axis": "Z", "count": 4, "origin": "bbox_center",
        "at": [(24, 14), (-24, 14), (24, -14), (-24, -14)]}], "strict_holes": True}),
 dict(id="t0b_spacer", tier=0,
  prompt="A round spacer, 30 mm outside diameter and 12 mm tall, standing flat with its axis vertical, with an 8.2 mm hole straight through the center.",
  spec={"bbox": (30, 30, 12), "holes": [{"d": 8.2, "axis": "Z", "count": 1, "origin": "bbox_center", "at": [(0, 0)]}], "strict_holes": True,
        "volume": (7200, 8000)}),
 dict(id="t1a_box", tier=1,
  prompt="Open-top box for electronics: 80 x 50 x 30 mm outside (80 long, 50 wide, 30 tall), 2 mm walls and floor. Put a 6 mm round hole through one of the two 50 mm-wide end walls, centered across the width and 15 mm up from the bottom.",
  spec={"bbox": (80, 50, 30), "volume": (21400, 22600),
        "holes": [{"d": 6, "axis": "X", "through": True, "count": 1, "origin": "bbox_min", "at": [(25, 15)]}],
        "strict_holes": True}, extra=[enclosure_thickness, enclosure_solid]),
 dict(id="t1b_lid", tier=1,
  prompt="A lid for an open-top box whose inside opening is 76 x 46 mm. The lid is a flat 80 x 50 x 2 mm plate with a 2 mm tall lip underneath that drops into the opening with 0.3 mm clearance on every side. Orient it with the plate at the top of the model and the lip pointing down.",
  spec={"bbox": (80, 50, 4)}, extra=[lid_fit]),
 dict(id="t2a_bracket", tier=2,
  prompt="L-bracket, 40 mm wide (Y). Horizontal flange lies on the bed from x=0 to x=30, 4 mm thick. Vertical flange rises from the x=0 end, 30 mm tall overall, 4 mm thick. Each flange has two 4.5 mm clearance holes, 20 mm apart and centered across the 40 mm width, with the hole centers 8 mm from the free end of that flange. Holes go through the flange thickness.",
  spec={"bbox": (30, 40, 30), "volume": (8300, 9300),
        "holes": [{"d": 4.5, "axis": "Z", "count": 2, "origin": "bbox_min", "at": [(22, 10), (22, 30)]},
                  {"d": 4.5, "axis": "X", "count": 2, "origin": "bbox_min", "at": [(10, 22), (30, 22)]}], "strict_holes": True}),
 dict(id="t2b_inserts", tier=2,
  prompt="A 40 x 40 x 10 mm block with four pockets for M3 heat-set inserts: 4.0 mm diameter, 5.8 mm deep, open at the top face, centered 15 mm from the block center in both directions (so at plus/minus 15 mm).",
  spec={"bbox": (40, 40, 10), "holes": [{"d": 4.0, "axis": "Z", "count": 4, "through": False, "open": "+", "depth": 5.8, "origin": "bbox_center",
        "at": [(15, 15), (-15, 15), (15, -15), (-15, -15)]}]}),
 dict(id="t2c_cbore", tier=2,
  prompt="A 20 x 20 x 10 mm block with one M3 counterbored hole through the center, vertical: 3.4 mm through hole, with a 6.0 mm counterbore 3 mm deep from the top face.",
  spec={"bbox": (20, 20, 10), "holes": [{"d": 3.4, "axis": "Z", "count": 1, "origin": "bbox_center", "at": [(0, 0)]},
        {"d": 6.0, "axis": "Z", "through": False, "open": "+", "depth": 3, "origin": "bbox_center", "at": [(0, 0)]}]}),
 dict(id="t3a_pi", tier=3,
  prompt="Raspberry Pi 3B mounting plate: 70 x 60 x 3 mm plate with four 6 mm diameter standoff posts, 5 mm tall, rising from the top face on the Pi mounting pattern (58 x 49 mm, centered on the plate). Each post and the plate underneath get a 2.7 mm hole straight through.",
  spec={"bbox": (70, 60, 8), "holes": [{"d": 2.7, "axis": "Z", "count": 4, "origin": "bbox_center",
        "at": PI_MOUNT_POINTS}], "strict_holes": True}, extra=[pi_standoffs]),
 dict(id="t3b_case", tier=3,
  prompt="Open-top case bottom for a 40.5 x 27 mm circuit board. Cavity is the board plus 1 mm clearance on every side, walls are 2 mm, floor is 3 mm, overall height 18 mm. Four round posts, 5 mm diameter and 4 mm tall, stand on the floor with their centers 2.5 mm in from the inside walls (so one in each inside corner), each with a 1.8 mm pilot hole 3 mm deep from the top of the post.",
  spec={"bbox": (46.5, 33, 18), "holes": [{"d": 1.8, "axis": "Z", "count": 4, "through": False, "open": "+", "depth": 3, "origin": "bbox_center",
        "at": CASE_POST_POINTS}]}, extra=[circuit_board_case]),
]
