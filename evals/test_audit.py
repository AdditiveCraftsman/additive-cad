"""Behavioral oracles for the additive-cad engineering audit. Run with python -I.

All geometry is in millimetres. Red tests indicate a disagreement with the
stated contract. No fixtures or printer profiles are written to the checkout.
"""
import contextlib
import io
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from build123d import Box, Compound, Cylinder, Pos, Rot, export_step, export_stl
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "additive-cad" / "scripts"))
sys.path.insert(0, str(ROOT / "evals"))
import gates
import fit_calibrate
from specs import CASES


def box(extents, center=(0, 0, 0)):
    mesh = trimesh.creation.box(extents=extents)
    mesh.apply_translation(center)
    return mesh


class AuditTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.path = self.tmp / "part.stl"
        self.bed = self.tmp / "bed.json"
        self.set_bed((100, 100, 100))
        env = patch.dict(os.environ, {
            "ADDITIVE_CAD_PRINTERS": str(self.bed),
            "ADDITIVE_CAD_ROOT": str(ROOT / "additive-cad"),
        })
        env.start()
        self.addCleanup(env.stop)

    def set_bed(self, dimensions):
        self.bed.write_text(json.dumps({"fixture": dimensions}), encoding="utf-8")

    def mesh(self, *pieces):
        trimesh.util.concatenate(pieces).export(self.path)

    def solid(self, part):
        export_stl(part, str(self.path))

    def verdict(self, expected, function, *args):
        transcript = io.StringIO()
        with contextlib.redirect_stdout(transcript):
            actual = function(str(self.path), *args)
        self.assertEqual(actual, expected, transcript.getvalue())
        return transcript.getvalue()

    def test_hole_requirement_needs_a_count_or_positions(self):
        self.mesh(box((12, 12, 12)))
        for hole in ({"d": 4}, {"d": 4, "at": []}):
            with self.subTest(hole=hole):
                text = self.verdict(False, gates.assert_spec, {"holes": [hole]})
                self.assertIn("count or at least one position", text)
        self.verdict(True, gates.assert_spec, {"holes": [{"d": 4, "count": 0}]})

    def test_equal_area_hexagon_is_not_a_round_bore(self):
        import math
        from build123d import RegularPolygon, extrude
        radius = 2.25 * math.sqrt(math.pi / (1.5 * math.sqrt(3)))
        self.solid(Box(20, 20, 8) - Pos(0, 0, -5) * extrude(RegularPolygon(radius, 6), amount=10))
        self.verdict(False, gates.assert_spec, {"holes": [{"d": 4.5, "count": 1}]})
        self.solid(Box(20, 20, 8) - Cylinder(2.25, 10))
        self.verdict(True, gates.assert_spec, {"holes": [{"d": 4.5, "count": 1}]})

    def test_round_faceting_must_still_allow_requested_diameter(self):
        import math
        from build123d import RegularPolygon, extrude
        sides = 16
        radius = 2.25 * math.sqrt(2 * math.pi / (sides * math.sin(2 * math.pi / sides)))
        polygon = extrude(RegularPolygon(radius, sides), amount=10)
        self.solid(Box(20, 20, 8) - Pos(0, 0, -5) * polygon)
        for tolerance, expected in ((0.15, True), (0.01, False)):
            self.verdict(expected, gates.assert_spec, {"holes": [{"d": 4.5, "count": 1, "tol": tolerance}]})

    def test_loaded_clearances_reject_invalid_values_and_preserve_null(self):
        path = self.tmp / "profile.json"
        for key in ("slip", "snug", "press", "tab_slip", "nut"):
            for value in (-0.4, True, "smooth", "0.2", [], {}, 10**400):
                path.write_text(json.dumps({key: value}))
                with self.assertRaises(ValueError):
                    fit_calibrate.load_profile(path)
        path.write_text('{"slip":null,"snug":0,"nut":0.4}')
        profile = fit_calibrate.load_profile(path)
        self.assertEqual((profile.slip, profile.snug, profile.nut), (None, 0, 0.4))

    def test_calibration_nut_rejects_unthreaded_stepped_ring(self):
        from coupon_checks import check_nut_coupon

        for clearance in (0.2, 0.3, 0.4, 0.5, 0.6):
            with self.subTest(clearance=clearance):
                # Both bore diameters match the coupon. An annular shoulder
                # changes the radius with height without advancing around the axis.
                ring = Cylinder(6, 6) - Cylinder(4.9175 / 2, 8)
                ring -= Pos(0, 0, 2) * Cylinder((6 + clearance) / 2, 4)
                self.solid(ring)
                with self.assertRaisesRegex(ValueError, "right-hand single-start 1 mm lead"):
                    check_nut_coupon(self.path, clearance)

    def test_wrong_mating_coupon_dimensions_fail(self):
        from coupon_checks import check_mating_coupons
        for diameter in (5, 6):
            self.solid(Cylinder(diameter / 2, 14))
            self.path.replace(self.tmp / "peg_6mm.stl")
            self.solid(Box(9, 3, 10))
            self.path.replace(self.tmp / "tab_10x3.stl")
            with self.assertRaisesRegex(ValueError, "peg_6mm" if diameter == 5 else "tab_10x3"):
                check_mating_coupons(self.tmp)
        self.solid(Box(10, 3, 10))
        self.path.replace(self.tmp / "tab_10x3.stl")
        self.solid(Cylinder(3, 20))
        self.path.replace(self.tmp / "m6_stud.stl")
        with self.assertRaisesRegex(ValueError, "m6_stud"):
            check_mating_coupons(self.tmp)

    def test_sealed_void_cannot_satisfy_either_opening_type(self):
        cavity = trimesh.creation.cylinder(radius=2, height=4, sections=64)
        cavity.invert()
        self.mesh(box((20, 20, 10)), cavity)
        self.verdict(False, gates.assert_spec, {"holes": [{"d": 4, "count": 1, "through": None}]})

    def test_invalid_specification_cannot_pass(self):
        self.mesh(box((10, 10, 10)))
        for spec in ({"bbx": [1, 2, 3]}, {"bbox": [10]}, {"tol": float("inf")},
                     {"holes": [{"d": 3, "counts": 1}]}, {"holes": [{"d": 3, "at": ""}]},
                     {"holes": [{"d": 3, "through": "false"}]}, {"sections": [{"at": 1}]},
                     {"volume": (100, 1)}, {"bodies": True}):
            with self.subTest(spec=spec):
                self.assertIn("invalid specification", self.verdict(False, gates.assert_spec, spec))

    def test_explicit_missing_or_invalid_printer_fails(self):
        self.mesh(box((10, 10, 10)))
        self.bed.unlink()
        self.assertIn("printer configuration", self.verdict(False, gates.analyze_printability))
        for invalid in ((20, 20, float("inf")), (20, True, 20), (20, 0, 20)):
            self.set_bed(invalid)
            self.assertIn("printer configuration", self.verdict(False, gates.analyze_printability))

    def test_overhang_area_and_first_material_exit(self):
        # Identical flat boxes at both heights. Each exposed underside is 100 mm².
        self.mesh(box((10, 10, 1)), box((10, 10, 1), (0, 0, 5)))
        text = self.verdict(True, gates.analyze_printability, 2)
        self.assertIn("100.00 mm² (20.8%", text)
        self.assertIn("first-exit samples", text)
        self.assertIn("min=1.00 median=1.00mm", text)

    def test_calibration_preserves_recorded_setup(self):
        path = self.tmp / "measurements.csv"
        path.write_text("# printer:,My printer\n# material:,PLA\n# nozzle/layer:,0.4/0.2\n")
        profile = fit_calibrate.calibrate(path)
        self.assertEqual(profile["setup"], {"printer": "My printer", "material": "PLA", "nozzle/layer": "0.4/0.2"})
        with self.assertWarns(RuntimeWarning):
            self.assertEqual(fit_calibrate.Profile(profile).hole(4), 4)

    def test_calibration_rejects_unknown_coupon_and_invalid_fit(self):
        path = self.tmp / "measurements.csv"
        for row in ("m6_nut,0.4,fit,slip", "peg_typo,0.1,fit,slip", "hole_typo,3,measured_mm,3"):
            with self.subTest(row=row):
                path.write_text(row)
                with self.assertRaisesRegex(ValueError, "CSV line 1"):
                    fit_calibrate.calibrate(path)

    def test_thread_templates_reject_invalid_dimensions(self):
        from threads import make_external_thread, make_internal_thread
        for generate, args in ((make_external_thread, (6, 1, 2)), (make_external_thread, (6, 1, 10, 1.3)),
                               (make_internal_thread, (6, 1, 10, 2, 1)),
                               (make_internal_thread, (float("nan"), 1, 10))):
            with self.subTest(args=args), self.assertRaises(ValueError):
                generate(*args)

    def test_control_single_cube(self):
        self.mesh(box((10, 10, 10)))
        self.verdict(True, gates.analyze_printability)
        self.verdict(True, gates.assert_spec, {"bodies": 1})

    def test_body_print_gate_disconnected_half_mm_cube(self):
        self.mesh(box((10, 10, 10)), box((0.5, 0.5, 0.5), (8, 0, 0)))
        self.verdict(False, gates.analyze_printability)

    def test_body_spec_counts_two_closed_solids(self):
        self.mesh(box((10, 10, 10)), box((0.5, 0.5, 0.5), (8, 0, 0)))
        self.verdict(True, gates.assert_spec, {"bodies": 2})

    def test_body_single_unit_cube(self):
        self.mesh(box((1, 1, 1)))
        self.verdict(True, gates.analyze_printability)

    def test_body_inverted_detached_shell(self):
        component = box((3, 3, 3), (8, 0, 0))
        component.invert()
        self.mesh(box((10, 10, 10)), component)
        self.verdict(False, gates.assert_spec, {"bodies": 1})

    def test_body_enclosed_cavity_and_nested_island(self):
        outer = box((12, 12, 12))
        cavity = box((8, 8, 8))
        island = box((7, 7, 7))
        island_void = box((2, 2, 2))
        cavity.invert()
        island_void.invert()
        self.mesh(island_void, island, cavity, outer)
        self.verdict(True, gates.assert_spec, {"bodies": 2, "min_gap": (0.5, 0.5)})
        bodies, ignored = gates.material_bodies(trimesh.load(self.path))
        self.assertEqual(ignored, 0)
        self.assertEqual(sorted(b.volume for b in bodies), [335, 1216])

    def test_body_cavity_under_one_cubic_mm(self):
        cavity = box((0.5, 0.5, 0.5))
        cavity.invert()
        self.mesh(box((4, 4, 4)), cavity)
        self.verdict(True, gates.analyze_printability)
        self.verdict(True, gates.assert_spec, {"bodies": 1, "volume": (63.875, 63.875)})

    def test_body_rejects_inward_shell_crossing_concavity(self):
        # All eight cavity corners are in material, but its middle spans a notch.
        self.solid(Box(12, 12, 12) - Pos(0, 4, 0) * Box(2, 10, 14))
        outer = trimesh.load(self.path)
        cavity = box((6, 2, 2), (0, 2, 0))
        cavity.invert()
        self.mesh(outer, cavity)
        self.verdict(False, gates.assert_spec, {"bodies": 1})

    def test_body_rejects_overlapping_cavities(self):
        void_a = box((4, 4, 4))
        void_b = box((2, 2, 2), (2, 0, 0))
        void_a.invert()
        void_b.invert()
        self.mesh(box((12, 12, 12)), void_b, void_a)
        self.verdict(False, gates.assert_spec, {"bodies": 1})

    def test_body_zero_area_debris_and_open_surface(self):
        triangle = trimesh.Trimesh(vertices=[(5, 0, 0), (6, 0, 0), (7, 0, 0)],
                                   faces=[(0, 1, 2)], process=False)
        self.mesh(box((2, 2, 2)), triangle)
        raw = trimesh.load(self.path)
        bodies, ignored = gates.material_bodies(raw)
        self.assertEqual((len(bodies), ignored), (1, 1))
        self.assertFalse(raw.is_watertight)
        self.verdict(False, gates.analyze_printability)
        triangle.vertices[2] = (7, 1, 0)
        self.mesh(box((2, 2, 2)), triangle)
        self.verdict(False, gates.assert_spec, {"bodies": 1, "watertight": False})

    def test_body_hinge_grader_rejects_tiny_third_body(self):
        from specs2 import hinge_gap

        self.mesh(box((85, 29, 2)), box((84, 30, 2), (0, 0, 2.4)),
                  box((0.1, 0.1, 0.1), (0, 0, 1.2)))
        ok, detail = hinge_gap({"hinge": self.path})
        self.assertFalse(ok, detail)
        self.assertIn("3 bodies", detail)

    def test_strict_detects_submillimetre_bores_and_distinct_nearby_centres(self):
        part = Box(3, 3, 2) - Cylinder(0.2, 3)
        for x in (-0.1, 0.1):
            part -= Pos(x, 1, 0) * Cylinder(0.05, 3)
        self.solid(part)
        self.verdict(False, gates.assert_spec, {"strict_holes": True})
        self.verdict(True, gates.assert_spec, {"strict_holes": True, "holes": [
            {"d": 0.4, "tol": 0.02, "count": 1}, {"d": 0.1, "tol": 0.02, "count": 2}]})

    def test_thin_web_between_planes_on_tall_part(self):
        height, web = 100, 0.005
        cut = (height - web) / 2
        part = Box(8, 8, height)
        for sign in (-1, 1):
            part -= Pos(0, 0, sign * (height - cut) / 2) * Cylinder(2, cut)
        self.solid(part)
        self.verdict(False, gates.assert_spec, {"holes": [{"d": 4, "count": 1, "through": True}]})
        self.verdict(True, gates.assert_spec, {"holes": [{"d": 4, "count": 2, "through": False}]})

    def test_control_blind_top(self):
        self.solid(Box(20, 20, 10) - Pos(0, 0, 4) * Cylinder(2, 4))
        hole = {"d": 4, "through": False, "open": "+", "depth": 3, "count": 1}
        self.verdict(True, gates.assert_spec, {"holes": [hole]})
        self.verdict(False, gates.assert_spec, {"holes": [dict(hole, open="-")]})

    def opposed_pockets(self):
        # The two cuts occupy z=[2,5] and [-5,-2], with a 4 mm solid web.
        self.solid(Box(20, 20, 10) - Pos(0, 0, 4) * Cylinder(2, 4)
                   - Pos(0, 0, -4) * Cylinder(2, 4))

    def test_blind_web_blocks_through_path(self):
        self.opposed_pockets()
        self.verdict(False, gates.assert_spec, {"holes": [{"d": 4, "count": 1}]})

    def test_blind_list_distinguishes_opposite_pockets(self):
        self.opposed_pockets()
        holes = gates.list_holes(str(self.path))
        self.assertEqual(sorted(h["opens"] for h in holes), ["+", "-"], holes)
        for hole in holes:
            self.assertAlmostEqual(hole["depth"], 3, delta=0.25)

    def test_blind_subslice_web(self):
        # Both caps fall between adjacent sampling planes.
        block = Box(20, 20, 10)
        for z in (-2.51, 2.51):
            block -= Pos(0, 0, z) * Cylinder(2, 5)
        self.solid(block)
        self.verdict(False, gates.assert_spec, {"holes": [{"d": 4, "count": 1}]})
        self.verdict(True, gates.assert_spec,
                     {"holes": [{"d": 4, "through": False, "count": 2}]})

    def test_blind_depth_survives_one_missed_outline(self):
        self.solid(Box(20, 20, 10) - Pos(0, 0, 4) * Cylinder(2, 4))
        mesh_plane = trimesh.intersections.mesh_plane

        def miss_one_slice(mesh, normal, origin, *args, **kwargs):
            segments = mesh_plane(mesh, normal, origin, *args, **kwargs)
            return segments[:0] if 3.0 < origin[2] < 3.25 else segments

        with patch.object(trimesh.intersections, "mesh_plane", side_effect=miss_one_slice):
            self.verdict(True, gates.assert_spec, {"holes": [
                {"d": 4, "open": "+", "depth": 3, "count": 1},
            ]})

    def test_blind_requirement_rejects_through_bore(self):
        self.solid(Box(20, 20, 10) - Cylinder(2, 14))
        hole = {"d": 4, "depth": 10, "count": 1}
        self.verdict(False, gates.assert_spec, {"holes": [dict(hole, through=False)]})
        self.verdict(True, gates.assert_spec, {"holes": [dict(hole, through=None)]})

    def test_blind_end_unavailable_fails_even_with_expected_count_zero(self):
        self.solid(Box(20, 20, 10) - Cylinder(2, 14))
        mesh = trimesh.load(self.path)
        with patch.object(type(mesh.ray), "intersects_location", side_effect=RuntimeError("test failure")):
            self.verdict(False, gates.assert_spec,
                         {"holes": [{"d": 4, "count": 0}], "strict_holes": True})
            with self.assertRaisesRegex(RuntimeError, "cannot classify Z hole openings"):
                gates.list_holes(self.path)

    def test_sampled_shelf_blocks_through_pin(self):
        block = Box(20, 20, 8) - Cylinder(2.25, 10)
        spec = {"holes": [{"d": 4.5, "count": 1, "at": [(0, 0)]}], "strict_holes": True}
        self.solid(block)
        self.verdict(True, gates.assert_spec, spec)
        # A sampled plane cuts the shelf at Z=0.1375, away from the centre ray.
        for inner_edge, expected in ((1.6, False), (2.15, True)):
            shelf = Pos(inner_edge + 0.5, 0, 0.1375) * Box(1, 0.9, 0.2)
            self.solid(block + shelf)
            self.verdict(expected, gates.assert_spec, spec)

    def test_integral_pillar_blocks_blind_pocket_pin(self):
        pocket = Box(20, 20, 10) - Pos(0, 0, 2) * Cylinder(2.25, 8)
        pillar = Pos(0.8, 0.8, 1) * Cylinder(0.3, 6.4)
        spec = {"holes": [{"d": 4.5, "count": 1, "at": [(0, 0)], "open": "+", "depth": 7}],
                "strict_holes": True}
        for part, expected in ((pocket, True), (pocket + pillar, False)):
            self.solid(part)
            self.verdict(expected, gates.assert_spec, spec)

    def lofted_bore(self, bottom_d, top_d, bottom_x, top_x, tol, expected):
        from build123d import Circle, loft
        cutter = loft([Pos(bottom_x, 0, -4.01) * Circle(bottom_d / 2),
                       Pos(top_x, 0, 4.01) * Circle(top_d / 2)])
        self.solid(Box(20, 20, 8) - cutter)
        spec = {"holes": [{"d": 4.5, "count": 1, "at": [(0, 0)], "pos_tol": 0.3,
                           "axis": "Z", "tol": tol}], "strict_holes": True}
        return self.verdict(expected, gates.assert_spec, spec)

    def test_straight_nominal_pin_axis(self):
        self.lofted_bore(4.5, 4.5, 0, 0, 0.15, True)

    def test_straight_offset_pin_axis_within_position_tolerance(self):
        self.lofted_bore(4.5, 4.5, 0.27, 0.27, 0.15, True)
        # An off-centre witness fits near the narrow end, even though the
        # mean section centre does not clear the lower section edges.
        self.lofted_bore(4.37, 4.64, 0, 0.12, 0.15, True)

    def test_drifting_bore_needs_a_common_pin_axis(self):
        for drift, expected in [(0.09, True), (0.29, False), (0.42, False)]:
            with self.subTest(drift=drift):
                text = self.lofted_bore(4.5, 4.5, -drift/2, drift/2, 0.15, expected)
                if not expected:
                    self.assertIn("common pin axis", text)

    def test_taper_cannot_exceed_upper_diameter(self):
        for end in (4.63, 4.85):
            with self.subTest(end=end):
                self.assertIn("largest sampled diameter", self.lofted_bore(4.5, end, 0, 0, 0.03, False))

    def test_reversed_taper_cannot_exceed_upper_diameter(self):
        self.assertIn("largest sampled diameter", self.lofted_bore(4.63, 4.5, 0, 0, 0.03, False))

    def test_blind_counterbore_around_wide_through_bore(self):
        self.solid(Box(20, 20, 10) - Cylinder(2.5, 14) - Pos(0, 0, 4) * Cylinder(3, 4))
        self.verdict(True, gates.assert_spec, {"holes": [
            {"d": 5, "through": True, "depth": 7, "count": 1},
            {"d": 6, "open": "+", "depth": 3, "count": 1},
        ]})

    def test_blind_control_through_one_wall_into_cavity(self):
        self.solid(Box(24, 24, 24) - Box(20, 20, 20)
                   - Pos(11, 0, 0) * Rot(Y=90) * Cylinder(2, 6))
        self.verdict(True, gates.assert_spec, {"holes": [
            {"d": 4, "axis": "X", "through": True, "depth": 2, "count": 1},
        ]})

    def test_t2b_rejects_pockets_open_on_bottom(self):
        block = Box(40, 40, 10)
        for x in (-15, 15):
            for y in (-15, 15):
                block -= Pos(x, y, -2.2) * Cylinder(2, 6)  # bottom up to z=0.8
        self.solid(block)
        case = next(c for c in CASES if c["id"] == "t2b_inserts")
        self.verdict(False, gates.assert_spec, case["spec"])

    def test_control_extra_z_hole_detected(self):
        self.solid(Box(24, 24, 10) - Cylinder(2, 15) - Pos(7, 0, 0) * Cylinder(1, 15))
        self.verdict(False, gates.assert_spec,
                     {"holes": [{"d": 4, "count": 1}], "strict_holes": True})

    def test_strict_empty_list(self):
        self.solid(Box(20, 20, 10) - Cylinder(2, 15))
        self.verdict(False, gates.assert_spec, {"holes": [], "strict_holes": True})

    def cross_axis_holes(self):
        self.solid(Box(24, 24, 12) - Pos(0, -6, 0) * Cylinder(2, 16)
                   - Pos(0, 6, 0) * Rot(Y=90) * Cylinder(1.5, 30))

    def test_strict_unlisted_x_axis(self):
        self.cross_axis_holes()
        self.verdict(False, gates.assert_spec,
                     {"holes": [{"d": 4, "count": 1}], "strict_holes": True})

    def test_strict_axis_local_indices(self):
        self.cross_axis_holes()
        # Explicitly inspect X with a negative spec. Both axes have cluster 0.
        holes = [{"d": 4, "count": 1}, {"axis": "X", "d": 8, "count": 0}]
        self.verdict(False, gates.assert_spec, {"holes": holes, "strict_holes": True})

    def test_two_location_tolerances_cannot_reuse_one_hole(self):
        self.solid(Box(24, 20, 10) - Cylinder(1, 15) - Pos(8, 0, 0) * Cylinder(1, 15))
        # Both requested holes can physically coexist. Only one observed hole
        # falls in their intersecting position tolerances; the other is 8 mm away.
        hole = {"d": 2, "count": 2, "at": [(-1.5, 0), (1.5, 0)], "pos_tol": 1.6}
        self.verdict(False, gates.assert_spec, {"holes": [hole], "strict_holes": True})

    def test_strict_requires_no_y_bore_with_omitted_holes(self):
        self.solid(Box(20, 20, 10) - Rot(X=90) * Cylinder(2, 25))
        self.verdict(False, gates.assert_spec, {"strict_holes": True})

    def test_strict_accepts_declared_bores_on_distinct_axes(self):
        self.cross_axis_holes()
        holes = [{"d": 4, "count": 1}, {"axis": "X", "d": 3, "count": 1}]
        self.verdict(True, gates.assert_spec, {"holes": holes, "strict_holes": True})

    def test_strict_assigns_flexible_request_to_cover_through_bore(self):
        self.solid(Box(24, 24, 10) - Pos(-5, 0, 4) * Cylinder(2, 4)
                   - Pos(5, 0, 0) * Cylinder(2, 15))
        hole = {"d": 4, "through": None, "at": [(0, 0)], "pos_tol": 5.1}
        self.verdict(True, gates.assert_spec, {"holes": [hole], "strict_holes": True})
        self.verdict(True, gates.assert_spec, {"holes": [{"d": 4, "count": 1}], "strict_holes": True})

    def test_hole_assignment_handles_competing_tolerances_across_entries(self):
        self.solid(Box(20, 20, 10) - Cylinder(1, 15) - Pos(4, 0, 0) * Cylinder(1, 15))
        flexible = {"d": 2, "at": [(1, 0)], "pos_tol": 3.1}
        constrained = {"d": 2, "at": [(0, 0)]}
        for sequence in ([flexible, constrained], [constrained, flexible]):
            with self.subTest(sequence=sequence):
                self.verdict(True, gates.assert_spec, {"holes": sequence, "strict_holes": True})

    def test_hole_assignment_prevents_reuse_by_count_only_entry(self):
        self.solid(Box(20, 20, 10) - Cylinder(2, 15))
        holes = [{"d": 4, "count": 1}, {"d": 4, "at": [(0, 0)]}]
        self.verdict(False, gates.assert_spec, {"holes": holes})

    def test_hole_explicit_count_remains_exact_without_strict_mode(self):
        self.solid(Box(20, 20, 10) - Cylinder(1, 15) - Pos(4, 0, 0) * Cylinder(1, 15))
        self.verdict(False, gates.assert_spec, {"holes": [{"d": 2, "count": 1, "at": [(0, 0)]}]})
        self.verdict(True, gates.assert_spec, {"holes": [{"d": 2, "count": 2, "at": [(0, 0)]}]})

    def test_control_bed_allows_yaw(self):
        self.set_bed((8, 20, 4))
        self.mesh(box((20, 8, 4), (50, -30, 70)))
        output = self.verdict(True, gates.analyze_printability)
        self.assertIn("fixture: OK (rotate 90° about Z)", output)

    def test_control_strict_unperforated_block(self):
        self.solid(Box(20, 20, 10))
        self.verdict(True, gates.assert_spec, {"holes": [], "strict_holes": True})

    def test_bed_preserves_exported_z(self):
        self.set_bed((10, 10, 25))
        self.mesh(box((20, 8, 4)))
        self.verdict(False, gates.analyze_printability)

    def test_bed_accepts_flat_part(self):
        self.set_bed((25, 10, 5))
        self.mesh(box((20, 8, 4)))
        output = self.verdict(True, gates.analyze_printability)
        self.assertIn("fixture: OK (as exported)", output)

    def test_bed_rejects_tall_part_even_if_it_could_be_tipped(self):
        self.set_bed((25, 10, 5))
        self.mesh(box((4, 8, 20)))
        output = self.verdict(False, gates.analyze_printability)
        self.assertIn("fixture: TOO TALL (20 mm > 5 mm of build Z)", output)

    def test_bed_passes_when_only_one_printer_fits(self):
        self.bed.write_text(json.dumps({"too short": [20, 8, 3], "turn": [8, 20, 4],
                                        "too narrow": [7, 20, 25]}), encoding="utf-8")
        self.mesh(box((20, 8, 4)))
        output = self.verdict(True, gates.analyze_printability)
        self.assertIn("too short: TOO TALL", output)
        self.assertIn("turn: OK (rotate 90° about Z)", output)
        self.assertIn("too narrow: XY footprint does not fit", output)

    def gap(self, expected):
        self.verdict(expected, gates.assert_spec, {"bodies": 2, "min_gap": (0.25, 0.8)})

    def test_control_aligned_gap(self):
        for gap, expected in [(0.4, True), (0.01, False)]:
            with self.subTest(gap=gap):
                self.mesh(box((3, 2, 1)), box((3, 2, 1), (0, 0, 1 + gap)))
                self.gap(expected)

    def crossing_bars(self, length, gap):
        self.mesh(box((length, 2, 1)), box((2, length, 1), (0, 0, 1 + gap)))

    def test_gap_excludes_thin_clearance(self):
        self.crossing_bars(3, 0.01)
        self.gap(False)

    def test_gap_accepts_known_clearance(self):
        self.crossing_bars(10, 0.4)
        self.gap(True)

    def test_gap_excludes_intersection(self):
        self.crossing_bars(3, -0.1)
        self.gap(False)

    def test_gap_contact_requires_zero_lower_bound(self):
        self.crossing_bars(3, 0)
        self.verdict(True, gates.assert_spec, {"bodies": 2, "min_gap": (0, 0)})
        self.gap(False)
        self.crossing_bars(3, -0.1)
        self.verdict(False, gates.assert_spec, {"bodies": 2, "min_gap": (0, 0.8)})

    def test_gap_excludes_containment_in_multibody_assembly(self):
        self.mesh(box((3, 3, 3), (0, 0, 6.5)), box((10, 10, 10)), box((2, 2, 2)))
        self.verdict(False, gates.assert_spec, {"bodies": 3, "min_gap": (0, 1)})

    def test_gap_limits_apply_to_global_minimum(self):
        # Binary-exact 0.5 mm gap between the last two solids.
        self.mesh(box((2, 2, 2)), box((2, 2, 2), (20, 0, 0)),
                  box((2, 2, 2), (22.5, 0, 0)))
        self.verdict(True, gates.assert_spec, {"bodies": 3, "min_gap": (0.5, 0.5)})
        self.verdict(False, gates.assert_spec, {"bodies": 3, "min_gap": (0.1, 0.49)})

    def test_hinge_grader_crossed_bars(self):
        from specs2 import hinge_gap

        # Respect the grader's envelope so clearance alone determines the verdict.
        for gap, expected in [(0.4, True), (0.01, False), (-0.1, False)]:
            with self.subTest(gap=gap):
                self.mesh(box((85, 29, 2)), box((84, 30, 2), (0, 0, 2 + gap)))
                actual, detail = hinge_gap({"hinge": self.path})
                self.assertEqual(actual, expected, detail)

    def motion_hinge_fixture(self, *, upper=False, lower=False):
        def cylinder(radius, start, end):
            return Pos(0, (start + end) / 2, 4) * Rot(X=90) * Cylinder(radius, end - start)

        pin_leaf = cylinder(4, 0, 10) + cylinder(4, 20, 30) + cylinder(2, 0, 30)
        pin_leaf += Pos(-22, 5, 1.5) * Box(44, 10, 3) + Pos(-22, 25, 1.5) * Box(44, 10, 3)
        pin_leaf += Pos(-28, 15, 1.5) * Box(32, 30, 3)
        knuckle_leaf = cylinder(4, 10.4, 19.6) + Pos(22, 15, 1.5) * Box(44, 9.2, 3)
        knuckle_leaf += Pos(28, 15, 1.5) * Box(32, 30, 3)
        knuckle_leaf -= cylinder(2.4, 10.4, 19.6)
        if upper:
            pin_leaf += Pos(3, 9, 6) * Box(10, 1.5, 1) + Pos(6.5, 10.1, 6) * Box(3, 2.4, 1)
        if lower:
            pin_leaf += Pos(3, 9, -0.15) * Box(10, 1.5, 1.1)
            pin_leaf += Pos(6.5, 10.1, -0.65) * Box(3, 2.4, 0.5)
        return pin_leaf, knuckle_leaf

    def test_hinge_spec_checks_both_tangent_to_tip_lengths(self):
        fixed, moving = self.motion_hinge_fixture()
        self.solid(Pos(17, -26, 11) * Compound([moving, fixed]))
        spec = {"bodies": 2, "hinge": {"barrel_d": 8, "lengths": [40, 40]}}
        self.verdict(True, gates.assert_spec, spec)
        mesh = trimesh.load_mesh(self.path)
        x = mesh.vertices[:, 0]
        left, right = x < 17 - 43.9, x > 17 + 43.9
        x[left] -= 0.8
        x[right] += 0.8
        mesh.export(self.path)
        self.assertIn("40.80, 40.80", self.verdict(False, gates.assert_spec, spec))
        mesh.vertices[left, 0] += 1.6  # Correct total span, unequal leaves.
        mesh.export(self.path)
        self.assertIn("39.20, 40.80", self.verdict(False, gates.assert_spec, spec))
        spec["hinge"]["lengths"] = [39.2, 40.8]
        self.verdict(True, gates.assert_spec, spec)

    def check_offset_bore(self, right_length, expected):
        import numpy as np

        self.solid(Compound(self.motion_hinge_fixture()))
        mesh = trimesh.load_mesh(self.path)
        x, _, z = mesh.vertices.T.copy()
        bore = np.isclose(np.hypot(x, z - 4), 2.4, atol=0.0001)
        self.assertTrue(bore.any())
        mesh.vertices[bore, 0] += 0.09  # Move only the bore, leaving the pin at X=0.
        mesh.vertices[x > 43.99, 0] = 4 + right_length
        mesh.export(self.path)
        spec = {"bodies": 2, "min_gap": (0.25, 0.8),
                "hinge": {"barrel_d": 8, "lengths": [40, 40]}}
        result = self.verdict(expected, gates.assert_spec, spec)
        self.assertIn("PASS  min gap", result)
        self.assertIn(f"40.00, {right_length:.2f}", result)

    def test_hinge_spec_offset_bore_cannot_hide_long_leaf(self):
        self.check_offset_bore(40.36, False)

    def test_hinge_spec_offset_bore_accepts_in_tolerance_leaf(self):
        self.check_offset_bore(39.75, True)

    def test_hinge_spec_requires_a_measurable_axis_and_valid_dimensions(self):
        self.mesh(box((40, 30, 3), (-24, 0, 0)), box((40, 30, 3), (24, 0, 0)))
        hinge = {"barrel_d": 8, "lengths": [40, 40]}
        spec = {"bodies": 2, "hinge": hinge}
        self.assertIn("pin inside", self.verdict(False, gates.assert_spec, spec))
        for change in ({"barrel_d": 0}, {"lengths": [40]}, {"lengths": [0, 40]},
                       {"tol": -1}, {"tol": float("nan")}, {"axis": "Z"}):
            with self.subTest(change=change):
                spec["hinge"] = {**hinge, **change}
                self.assertIn("invalid specification", self.verdict(False, gates.assert_spec, spec))

    def test_hinge_rejects_thin_and_thick_plate_away_from_barrel(self):
        from specs2 import hinge_motion
        fixed, moving = self.motion_hinge_fixture()
        removal = Pos(-26, 15, 3) * Box(36, 32, 4)
        addition = Pos(30, 15, 3) * Box(16, 20, 2)
        for leaves in ([fixed - removal, moving], [fixed, moving + addition]):
            self.solid(Compound(leaves))
            passed, detail = hinge_motion({"hinge": self.path})
            self.assertFalse(passed, detail)
            self.assertIn("leaf thickness", detail)

    def test_unequal_hinge_leaves_preserve_span_but_fail_individual_lengths(self):
        from specs2 import hinge_gap, hinge_motion

        self.solid(Compound(self.motion_hinge_fixture()))
        mesh = trimesh.load_mesh(self.path)
        outer_edges = abs(mesh.vertices[:, 0]) > 43.9
        mesh.vertices[outer_edges, 0] += 16
        mesh.export(self.path)
        self.assertTrue(hinge_gap({"hinge": self.path})[0])
        passed, detail = hinge_motion({"hinge": self.path})
        self.assertFalse(passed, detail)
        self.assertIn("24.00, 56.00", detail)

    def test_hinge_motion_accepts_one_direction_with_translated_axis(self):
        from specs2 import hinge_motion

        # A lower stop blocks +Y rotation. The other direction is free.
        fixed, moving = self.motion_hinge_fixture(lower=True)
        self.solid(Pos(17, -26, 11) * Compound([moving, fixed]))
        valid, detail = hinge_motion({"hinge": self.path})
        self.assertTrue(valid, detail)
        self.assertIn("-90° travel", detail)

    def test_hinge_motion_rejects_intermediate_jams_despite_clear_endpoints(self):
        from specs2 import CASES2, hinge_gap, hinge_motion

        case = next(candidate for candidate in CASES2 if candidate["id"] == "t5a_hinge")
        self.assertIn(hinge_motion, case["extra"])
        fixed, moving = self.motion_hinge_fixture(upper=True, lower=True)
        self.solid(Compound([fixed, moving]))
        valid, detail = hinge_gap({"hinge": self.path})
        self.assertTrue(valid, detail)
        fixed_body, moving_body = gates.material_bodies(trimesh.load_mesh(self.path))[0]
        still, turn = (gates._manifold(body).translate((0, 0, -4)) for body in (fixed_body, moving_body))
        for angle in (-90, 0, 90):
            self.assertAlmostEqual((still ^ turn.rotate((0, angle, 0))).volume(), 0, places=6)
        for angle in (-30, 10):
            self.assertGreater((still ^ turn.rotate((0, angle, 0))).volume(), 1.0)
        valid, detail = hinge_motion({"hinge": self.path})
        self.assertFalse(valid, detail)
        self.assertIn("90° in either direction", detail)
        self.assertIn("gap", detail)

    def test_hinge_motion_rejects_clear_parts_without_pin_axis(self):
        from specs2 import hinge_gap, hinge_motion

        self.mesh(box((85, 29, 2)), box((84, 30, 2), (0, 0, 2.4)))
        self.assertTrue(hinge_gap({"hinge": self.path})[0])
        valid, detail = hinge_motion({"hinge": self.path})
        self.assertFalse(valid, detail)
        self.assertIn("no matching Ø4 pin and bore", detail)

    def thread_pair(self, stud_clearance=0, nut_clearance=0.4, nut_pitch=1.0):
        from threads import make_external_thread, make_internal_thread

        stud = make_external_thread(6, 1, 20, clearance=stud_clearance)
        nut = make_internal_thread(6, nut_pitch, 8, clearance=nut_clearance, wall=3)
        return stud, nut

    def thread_meshes(self, stud, nut):
        paths = {"bolt": self.tmp / "bolt.stl", "nut": self.tmp / "nut.stl"}
        for name, solid in (("bolt", stud), ("nut", nut)):
            export_stl(solid, str(paths[name]))
        return paths, trimesh.load_mesh(paths["bolt"]), trimesh.load_mesh(paths["nut"])

    def test_thread_mating_accepts_independent_export_azimuth_and_position(self):
        stud, nut = self.thread_pair()
        paths, _, _ = self.thread_meshes(stud, Pos(11, -7, 4) * Rot(Z=23) * nut)
        from specs2 import thread_mate, thread_profiles
        valid, detail = thread_profiles(paths)
        self.assertTrue(valid, detail)
        valid, detail = thread_mate(paths)
        self.assertTrue(valid, detail)
        self.assertIn("241 poses", detail)

    def test_unthreaded_steps_fail_thread_profile(self):
        from specs2 import thread_profiles
        stud = Pos(0, 0, 10) * Cylinder(2.4, 20) + Pos(0, 0, 2.75) * Cylinder(2.95, 5.5)
        nut = Pos(0, 0, 4) * (Cylinder(6, 8) - Cylinder(2.6, 10)) - Pos(0, 0, 3) * Cylinder(3.15, 6)
        real_stud, real_nut = self.thread_pair()
        for bolt, ring, expected in ((stud, real_nut, "bolt"), (real_stud, nut, "nut")):
            paths, bolt_mesh, ring_mesh = self.thread_meshes(bolt, ring)
            self.assertFalse(gates.check_thread_mating(bolt_mesh, ring_mesh, 1.0)[0])
            ok, detail = thread_profiles(paths)
            self.assertFalse(ok, detail)
            self.assertIn(expected + " lacks", detail)

    def test_thread_mating_rejects_wrong_pitch(self):
        _, stud, nut = self.thread_meshes(*self.thread_pair(nut_pitch=0.8))
        valid, detail = gates.check_thread_mating(stud, nut, pitch=1.0)
        self.assertFalse(valid, detail)

    def test_thread_mating_rejects_wrong_handedness(self):
        _, stud, nut = self.thread_meshes(*self.thread_pair())
        nut.apply_transform([[-1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
        valid, detail = gates.check_thread_mating(stud, nut, pitch=1.0)
        self.assertFalse(valid, detail)

    def test_thread_mating_rejects_mouth_interference(self):
        stud, nut = self.thread_pair()
        ring = Cylinder(3.5, 0.2) - Cylinder(2.35, 0.5)
        _, stud, nut = self.thread_meshes(stud, nut + Pos(0, 0, 0.2) * ring)
        self.assertTrue(nut.is_volume)
        valid, detail = gates.check_thread_mating(stud, nut, pitch=1.0)
        self.assertFalse(valid, detail)
        self.assertIn("overlap", detail)

    def test_thread_profile_rejects_doubled_diametral_clearance(self):
        from specs2 import thread_profiles

        paths, _, _ = self.thread_meshes(*self.thread_pair(stud_clearance=0.4))
        valid, detail = thread_profiles(paths)
        self.assertFalse(valid, detail)
        self.assertIn("clearance 0.800", detail)
        paths, _, _ = self.thread_meshes(*self.thread_pair(stud_clearance=0.2, nut_clearance=0.2))
        valid, detail = thread_profiles(paths)
        self.assertTrue(valid, detail)

    def insert_template(self):
        reference = ROOT / "additive-cad" / "references" / "threads.md"
        blocks = re.findall(r"```python\n(.*?)```", reference.read_text(encoding="utf-8"), re.S)
        block, = [block for block in blocks if "def make_insert_pocket(" in block]
        scope = {}
        exec("from build123d import *", scope)
        exec(block, scope)
        return scope["make_insert_pocket"]

    def test_insert_cutters_match_rx_datasheet(self):
        make_pocket = self.insert_template()
        # Ruthex RX-series datasheet d3 and minimum drilling depth L + 1.
        expected = {
            ("M2", "ruthex"): (3.2, 5.0),
            ("M2.5", "ruthex"): (4.0, 6.7),
            ("M3", "ruthex"): (4.0, 6.7),
            ("M3", "ruthex_short"): (4.0, 5.0),
            ("M3", "voron"): (4.4, 5.0),
            ("M4", "ruthex"): (5.6, 9.1),
            ("M4", "ruthex_short"): (5.6, 5.0),
        }
        for params, (diameter, depth) in expected.items():
            with self.subTest(params=params):
                cutter = make_pocket(*params)
                bounds = cutter.bounding_box()
                for actual, wanted in zip(bounds.size, (diameter, diameter, depth)):
                    self.assertAlmostEqual(actual, wanted)
                self.assertAlmostEqual(bounds.min.Z, -depth / 2)
                self.assertAlmostEqual(bounds.max.Z, depth / 2)

    def test_insert_cutters_reject_unsupported_variants(self):
        make_pocket = self.insert_template()
        for params in (("M4", "voron"), ("M4", "typo"), ("M2", "ruthex_short"), ("M5", "ruthex")):
            with self.subTest(params=params), self.assertRaisesRegex(ValueError, "unsupported insert"):
                make_pocket(*params)

    def test_insert_standard_m4_creates_top_opening_and_leaves_floor(self):
        cutter = self.insert_template()("M4")
        part = Box(20, 20, 14) - Pos(0, 0, 7 - 9.1 / 2) * cutter
        self.assertFalse(part.is_inside((0, 0, -2.09)))
        self.assertTrue(part.is_inside((0, 0, -2.11)))
        self.assertTrue(part.is_inside((2.81, 0, 0)))
        self.solid(part)
        self.verdict(True, gates.assert_spec, {
            "holes": [{"d": 5.6, "depth": 9.1, "open": "+", "count": 1}],
        })

    def snap_generator(self):
        reference = ROOT / "additive-cad" / "references" / "snapfit.md"
        blocks = re.findall(r"```python\n(.*?)```", reference.read_text(encoding="utf-8"), re.S)
        generator, = [block for block in blocks if "def generate_snap_lid(" in block]
        namespace = {"__name__": "audit_snap_template"}
        exec(generator, namespace)
        return namespace["generate_snap_lid"]

    def test_snap_box_changes_when_lip_projection_changes(self):
        build = self.snap_generator()
        pla, _ = build(60, 45, 30, material="PLA")
        petg, _ = build(60, 45, 30, material="PETG")
        self.assertGreater(petg.volume, pla.volume + 1e-5,
                           f"PLA {pla.volume:.6f}, PETG {petg.volume:.6f} mm3")

    def test_snap_hooks_project_into_catches_on_all_four_sides(self):
        box, lid = self.snap_generator()(60, 45, 30, snap_count=4, material="PETG")
        seated = Pos(0, 0, 16) * lid
        for side, rim in (("x", 28), ("y", 20.5)):
            for sign in (-1, 1):
                with self.subTest(side=side, sign=sign):
                    def point(inward, height, sideways=0):
                        radial = sign * (rim - inward)
                        return (radial, sideways, height) if side == "x" else (sideways, radial, height)

                    self.assertTrue(box.is_inside(point(0.66, 13.9)))
                    self.assertFalse(box.is_inside(point(0.74, 13.9)))
                    self.assertFalse(seated.is_inside(point(0.66, 13.9)))
                    self.assertTrue(seated.is_inside(point(1.1, 13.9)))
                    self.assertTrue(box.is_inside(point(-0.7, 10)))
                    self.assertFalse(box.is_inside(point(-0.7, 10, sideways=3.15)))
                    self.assertFalse(box.is_inside(point(-1.9, 10)))
                    self.assertTrue(box.is_inside(point(-0.7, 4.6, sideways=3.15)))

    def test_snap_pair_seats_and_resists_rigid_lift(self):
        build = self.snap_generator()
        for dimensions, options in [
            ((60, 45, 30), {"snap_count": 2, "material": "PLA"}),
            ((72, 52, 36), {"snap_count": 4, "material": "PETG", "lid_t": 2.5,
                            "wall": 2.4, "clearance": 0.35, "beam_l": 12, "lip_h": 1.4}),
        ]:
            with self.subTest(dimensions=dimensions, options=options):
                box, lid = build(*dimensions, **options)
                seat = (dimensions[2] + options.get("lid_t", 2)) / 2
                seated = box & (Pos(0, 0, seat) * lid)
                self.assertAlmostEqual(getattr(seated, "volume", 0), 0, places=6)
                lifted = box & (Pos(0, 0, seat + 0.95) * lid)
                self.assertGreater(getattr(lifted, "volume", 0), 0.05)

                for part in (box, Rot(X=180) * lid):
                    self.solid(part)
                    self.verdict(True, gates.analyze_printability)

    def test_snap_rejects_impossible_engagement_or_root(self):
        build = self.snap_generator()
        for options, message in [({"clearance": 0.5}, "below hook projection"),
                                 ({"beam_l": 35}, "too short"),
                                 ({"beam_w": 30}, "too small"),
                                 ({"wall": 1}, "thickness within the wall")]:
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, message):
                build(60, 45, 30, **options)

    def test_calibration_rejects_nonfinite_measurements(self):
        measurements = self.tmp / "measurements.csv"
        measurements.write_text("kind,nominal_or_clearance_mm,type,value\n"
                                "hole,3,measured_mm,2.75\n"
                                "hole,4,measured_mm,nan\n"
                                "hole,5,measured_mm,4.75\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "CSV line 3: measured diameter must be finite"):
            fit_calibrate.calibrate(measurements)

    def test_calibration_checks_numeric_domains_and_accepts_zero_clearance(self):
        measurements = self.tmp / "measurements.csv"
        for row, field in [("hole,0,measured_mm,1", "nominal diameter"),
                           ("pin,inf,measured_mm,4", "nominal diameter"),
                           ("hole,3,measured_mm,-1", "measured diameter"),
                           ("pin,3,measured_mm,0", "measured diameter"),
                           ("peg_in_hole,1e999,fit,slip", "clearance"),
                           ("peg_in_hole,-0.1,fit,slip", "clearance")]:
            with self.subTest(row=row):
                measurements.write_text(row + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, f"CSV line 1: {field}"):
                    fit_calibrate.calibrate(measurements)
        measurements.write_text("peg_in_hole,0,fit,slip\nhole,5,measured_mm,\n", encoding="utf-8-sig")
        self.assertEqual(fit_calibrate.calibrate(measurements)["slip"], 0)

    def test_calibration_counts_distinct_eligible_sizes(self):
        measurements = self.tmp / "measurements.csv"
        partial = ("hole,2,measured_mm,1.9\nhole,3,measured_mm,2.8\n"
                   "hole,3,measured_mm,2.6\nhole,4,measured_mm,3.6\n")
        measurements.write_text(partial, encoding="utf-8")
        profile = fit_calibrate.calibrate(measurements)
        self.assertIsNone(profile["hole"])
        self.assertIn("distinct nominal sizes", profile["warnings"][0])
        measurements.write_text(partial + "hole,5,measured_mm,4.99\n", encoding="utf-8")
        hole = fit_calibrate.calibrate(measurements)["hole"]
        self.assertEqual(hole["n"], 3)
        self.assertEqual(hole["offset"], -0.3)
        self.assertEqual(hole["by_size"], {"2": -0.1, "3": -0.3, "4": -0.4, "5": -0.01})

    def test_calibration_invalid_csv_preserves_existing_output(self):
        measurements = self.tmp / "measurements.csv"
        output = self.tmp / "profile.json"
        output.write_bytes(b'{"name":"existing"}')
        measurements.write_text("pin,3,measured_mm,inf\n", encoding="utf-8")
        result = subprocess.run([sys.executable, "-I",
                                 str(ROOT / "additive-cad" / "scripts" / "fit_calibrate.py"),
                                 str(measurements), str(output)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("CSV line 1", result.stderr)
        self.assertEqual(output.read_bytes(), b'{"name":"existing"}')

    def test_calibration_rejects_nonfinite_profiles_and_invalid_compensation(self):
        profile = self.tmp / "profile.json"
        for number in ("NaN", "Infinity", "-Infinity", "1e999"):
            with self.subTest(number=number):
                profile.write_text('{"hole":{"offset":' + number + '}}', encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "profile contains a nonfinite number"):
                    fit_calibrate.load_profile(profile)
        profile.write_text('{"pin":{"offset":0.08}}', encoding="utf-8")
        loaded = fit_calibrate.load_profile(profile)
        self.assertEqual(loaded.pin(4), 3.92)
        with self.assertRaisesRegex(ValueError, "compensated pin diameter"):
            loaded.pin(0.08)

    def enclosure_fixture(self, shift_y=0, floor_pocket=False, bore_sides=(1,)):
        body = Box(80, 50, 30) - Pos(0, shift_y, 2) * Box(76, 46, 30)
        for side in bore_sides:
            body -= Pos(side * 39, 0, 0) * Rot(Y=90) * Cylinder(3, 8)
        if floor_pocket:
            # Remove 80 mm³ locally, within the original broad volume band.
            body -= Pos(0, 0, -13) * Box(10, 10, 1.6)
        return body

    def test_enclosure_grader_accepts_either_end_wall_and_world_translation(self):
        from specs import enclosure_solid, enclosure_thickness

        requirements = next(case["spec"] for case in CASES if case["id"] == "t1a_box")
        for side in (-1, 1):
            with self.subTest(side=side):
                self.solid(Pos(17, -31, 6) * self.enclosure_fixture(bore_sides=(side,)))
                self.verdict(True, gates.assert_spec, requirements)
                valid, detail = enclosure_thickness(self.path)
                self.assertTrue(valid, detail)
                valid, detail = enclosure_solid(self.path)
                self.assertTrue(valid, detail)

    def test_enclosure_grader_rejects_shifted_cavity_and_local_thin_floor(self):
        from specs import enclosure_thickness

        case = next(candidate for candidate in CASES if candidate["id"] == "t1a_box")
        self.assertIn(enclosure_thickness, case["extra"])
        for options, expected in [({"shift_y": 1}, "Y-min wall"),
                                  ({"floor_pocket": True}, "floor")]:
            with self.subTest(options=options):
                self.solid(self.enclosure_fixture(**options))
                self.verdict(True, gates.assert_spec, case["spec"])
                valid, detail = enclosure_thickness(self.path)
                self.assertFalse(valid, detail)
                self.assertIn(expected, detail)

    def test_enclosure_grader_rejects_small_floor_pocket_between_probes(self):
        case = self.tmp / "t1a_box"
        case.mkdir()
        # The 1 × 1 mm pocket lies between the floor probe lines. Its base
        # is Z=-13.8 mm, leaving 1.2 mm of material above the exterior base.
        part = self.enclosure_fixture() - Pos(-14.5, -7.5, -13) * Box(1, 1, 1.6)
        export_stl(part, str(case / "t1a_box.stl"))
        export_step(part, str(case / "t1a_box.step"))

        from specs import enclosure_thickness
        sampled, detail = enclosure_thickness(case / "t1a_box.stl")
        self.assertTrue(sampled, detail)  # The defect remains between the probes.
        result = self.grade("t1a_box")
        row, = self.grade_rows()
        self.assertTrue(row["delivered"] and row["valid"], result.stdout + result.stderr)
        self.assertFalse(row["spec"], result.stdout)
        self.assertIn("missing required material: 0.55 mm³", row["detail"])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_enclosure_solid_allows_local_variations_inside_tolerance(self):
        from specs import enclosure_solid

        body = self.enclosure_fixture()
        recess = Pos(-14.5, -7.5, -13) * Box(1, 1, 0.4)
        bump = Pos(14.5, 7.5, -13) * Box(1, 1, 0.4)
        self.solid((body - recess) + bump)
        passed, detail = enclosure_solid(self.path)
        self.assertTrue(passed, detail)

    def test_enclosure_solid_respects_allowed_bore_position_and_diameter(self):
        from specs import enclosure_solid

        shell = self.enclosure_fixture(bore_sides=())
        bore = Pos(39, 0.2, 0.2) * Rot(Y=90) * Cylinder(3.05, 8)
        self.solid(shell - bore)
        case = next(candidate for candidate in CASES if candidate["id"] == "t1a_box")
        self.verdict(True, gates.assert_spec, case["spec"])
        passed, detail = enclosure_solid(self.path)
        self.assertTrue(passed, detail)

    def test_enclosure_solid_rejects_extra_material_between_probes(self):
        from specs import enclosure_solid

        bump = Pos(14.5, 7.5, -13) * Box(1, 1, 1.6)
        self.solid(self.enclosure_fixture() + bump)
        passed, detail = enclosure_solid(self.path)
        self.assertFalse(passed, detail)
        self.assertIn("extra material: 0.55 mm³", detail)

    def test_enclosure_grader_rejects_bores_in_both_end_walls(self):
        case = next(candidate for candidate in CASES if candidate["id"] == "t1a_box")
        self.solid(self.enclosure_fixture(bore_sides=(-1, 1)))
        detail = self.verdict(False, gates.assert_spec, case["spec"])
        self.assertIn("found 2 expected 1", detail)

    def lid_fixture(self, plate=2.0, shift=0.0, hollow=False):
        lip_height = 4 - plate
        lip = Pos(shift, 0, lip_height / 2) * Box(75.4, 45.4, lip_height)
        if hollow:
            lip -= Pos(shift, 0, lip_height / 2) * Box(71.4, 41.4, 2 * lip_height)
        return lip + Pos(0, 0, 4 - plate / 2) * Box(80, 50, plate)

    def test_lid_grader_accepts_solid_and_hollow_lips(self):
        from specs import lid_fit

        for plate, hollow in ((2.0, False), (2.0, True), (1.75, True), (2.25, True)):
            with self.subTest(plate=plate, hollow=hollow):
                self.solid(Pos(5, -8, 12) * self.lid_fixture(plate=plate, hollow=hollow))
                valid, detail = lid_fit(self.path)
                self.assertTrue(valid, detail)

    def test_lid_grader_rejects_wrong_plate_height_and_off_center_lip(self):
        from specs import lid_fit

        case = next(candidate for candidate in CASES if candidate["id"] == "t1b_lid")
        self.assertIn(lid_fit, case["extra"])
        for options, reason in [({"plate": 1}, "missing plate material"),
                                ({"plate": 2.7}, "outside the plate/lip envelope"),
                                ({"shift": 1}, "outside its centred footprint tolerance")]:
            with self.subTest(options=options):
                self.solid(self.lid_fixture(**options))
                self.verdict(True, gates.assert_spec, case["spec"])
                valid, detail = lid_fit(self.path)
                self.assertFalse(valid, detail)
                self.assertIn(reason, detail)

    def test_lid_grader_rejects_lip_protrusion_between_sections(self):
        from specs import lid_fit

        self.solid(self.lid_fixture() + Pos(37.9, 6, 0.9) * Box(0.6, 0.8, 0.2))
        valid, detail = lid_fit(self.path)
        self.assertFalse(valid, detail)
        self.assertIn("outside the plate/lip envelope", detail)
        self.assertNotIn("lip section at Z=", detail)

    def pi_standoff_fixture(self, heights=(5,) * 4, diameters=(6,) * 4):
        plate = Pos(0, 0, 1.5) * Box(70, 60, 3)
        points = [(29, 24.5), (-29, 24.5), (29, -24.5), (-29, -24.5)]
        for (x, y), height, diameter in zip(points, heights, diameters):
            plate += Pos(x, y, 2.5 + (height + 0.5) / 2) * Cylinder(diameter / 2, height + 0.5)
            plate -= Pos(x, y, 4) * Cylinder(1.35, 12)
        return plate

    def test_pi_standoff_grader_accepts_nominal_and_in_tolerance_posts(self):
        from specs import pi_standoffs

        for part in (self.pi_standoff_fixture(), self.pi_standoff_fixture(
                heights=(5, 4.8, 5.2, 5), diameters=(6, 5.8, 6.2, 6))):
            self.solid(Pos(11, -7, 4) * part)
            passed, detail = pi_standoffs(self.path)
            self.assertTrue(passed, detail)

    def test_pi_standoff_grader_rejects_individual_short_and_wrong_diameter_posts(self):
        from specs import pi_standoffs

        case = next(candidate for candidate in CASES if candidate["id"] == "t3a_pi")
        self.assertIn(pi_standoffs, case["extra"])
        for options, point, finding in [
            ({"heights": (5, 3, 5, 5)}, "(-29, 24.5)", "missing required material"),
            ({"diameters": (6, 6, 4.5, 6)}, "(29, -24.5)", "missing required material"),
            ({"diameters": (6, 6, 6, 6.6)}, "(-29, -24.5)", "outside the permitted envelope"),
        ]:
            with self.subTest(options=options):
                self.solid(self.pi_standoff_fixture(**options))
                self.verdict(True, gates.assert_spec, case["spec"])
                passed, detail = pi_standoffs(self.path)
                self.assertFalse(passed, detail)
                self.assertIn(f"standoff {point}: {finding}", detail)

    def test_pi_standoff_grader_rejects_material_between_posts(self):
        from specs import pi_standoffs

        self.solid(self.pi_standoff_fixture() + Pos(0, 0, 3) * Box(2, 2, 2))
        passed, detail = pi_standoffs(self.path)
        self.assertFalse(passed, detail)
        self.assertIn("material outside the four standoffs", detail)

    def circuit_board_fixture(self, floor=3, wall=2, post_height=4, post_radius=2.45, one_post=False):
        shape = Pos(0, 0, 9) * Box(46.5, 33, 18)
        shape -= Pos(0, 0, floor + 9) * Box(46.5 - 2 * wall, 33 - 2 * wall, 18)
        for sx in (-1, 1):
            for sy in (-1, 1):
                changed = not one_post or sx == sy == 1
                height = post_height if changed else 4
                radius = post_radius if changed else 2.45
                # Keep the pilot pattern when reproducing incorrect walls.
                shift = wall - 2 if abs(wall - 2) < 0.2 else 0
                x, y = sx * (18.75 - shift), sy * (12 - shift)
                shape += Pos(x, y, floor + (height - 1) / 2) * Cylinder(radius, height + 1)
                shape -= Pos(x, y, floor + height - 1) * Cylinder(0.9, 4)
        return shape

    def test_circuit_board_case_accepts_nominal_and_translated_in_tolerance_parts(self):
        from specs import circuit_board_case

        for part in (self.circuit_board_fixture(),
                     Pos(11, -7, 6) * self.circuit_board_fixture(
                         floor=3.2, wall=2.1, post_height=4.15, post_radius=2.4),
                     self.circuit_board_fixture(
                         floor=2.75, wall=2.125, post_height=3.75, post_radius=2.375),
                     self.circuit_board_fixture(floor=3.25, post_height=4.25, post_radius=2.625)):
            self.solid(part)
            passed, detail = circuit_board_case(self.path)
            self.assertTrue(passed, detail)

    def test_circuit_board_case_rejects_bad_dimensions_that_keep_pilots(self):
        from specs import circuit_board_case

        case = next(entry for entry in CASES if entry["id"] == "t3b_case")
        self.assertIn(circuit_board_case, case["extra"])
        for changes, reason in (
            ({"floor": 1.5}, "floor"),
            ({"wall": 3}, "cavity span"),
            ({"post_height": 3.5, "one_post": True}, "post (18.75, 12)"),
            ({"post_radius": 1.7, "one_post": True}, "post (18.75, 12)"),
            ({"post_height": 4.6, "one_post": True}, "extra material"),
        ):
            with self.subTest(changes=changes):
                self.solid(self.circuit_board_fixture(**changes))
                self.verdict(True, gates.assert_spec, case["spec"])
                passed, detail = circuit_board_case(self.path)
                self.assertFalse(passed, detail)
                self.assertIn(reason, detail)

    def test_circuit_board_case_rejects_local_floor_and_wall_defects(self):
        from specs import circuit_board_case

        nominal = self.circuit_board_fixture()
        floor_pocket = Pos(7, 8, 3) * Box(2, 2, 1.4)
        wall_pocket = Pos(21.25, 8, 12) * Box(1.4, 2, 2)
        misplaced_rib = Pos(21, 8, 12) * Box(1.6, 2, 2)
        for part, reason in (
            (nominal - floor_pocket, "missing required wall or floor material"),
            (nominal - wall_pocket, "missing required wall or floor material"),
            (nominal + misplaced_rib, "extra material outside the case"),
        ):
            with self.subTest(reason=reason):
                self.solid(part)
                passed, detail = circuit_board_case(self.path)
                self.assertFalse(passed, detail)
                self.assertIn(reason, detail)

    def bezel_fixture(self, radius=6, depth=2, window_y=4):
        from build123d import Axis, Box, Cylinder, Pos, fillet
        plate = Pos(0, 0, 1.5) * Box(120, 80, 3)
        plate = fillet(plate.edges().filter_by(Axis.Z), radius)
        plate -= Pos(0, 0, (depth - 1) / 2) * Box(100, 60, depth + 1)
        plate -= Pos(0, window_y, 1.5) * Box(84, 44, 5)
        for x in (-54, 54):
            for y in (-34, 34):
                plate -= Pos(x, y, 1.5) * Cylinder(2.25, 5)
        return plate

    def test_bezel_accepts_translation_and_tolerance_boundaries(self):
        from specs2 import CASES2, bezel_profile

        case = next(entry for entry in CASES2 if entry["id"] == "t7a_bezel")
        self.assertIn(bezel_profile, case["extra"])
        for radius, depth, offset in ((6, 2, 4), (5.75, 1.75, 3.7), (6.25, 2.25, 4.3)):
            with self.subTest(radius=radius, depth=depth):
                self.solid(Pos(17, -12, 5) * self.bezel_fixture(radius, depth, offset))
                self.verdict(True, gates.assert_spec, case["specs"]["bezel"])
                passed, detail = bezel_profile({"bezel": self.path})
                self.assertTrue(passed, detail)

    def test_bezel_rejects_wrong_corner_radius_and_shifted_window(self):
        from specs2 import bezel_profile

        for changes, message in (
            ({"radius": 4}, "extra bezel material"), ({"radius": 8}, "missing bezel material"),
            ({"window_y": 4.8}, "extra bezel material"),
        ):
            with self.subTest(changes=changes):
                self.solid(self.bezel_fixture(**changes))
                passed, detail = bezel_profile({"bezel": self.path})
                self.assertFalse(passed, detail)
                self.assertIn(message, detail)

    def test_bezel_rejects_local_recess_depth_errors_between_sections(self):
        from specs2 import bezel_profile

        nominal = self.bezel_fixture()
        spot = Pos(46, 13, 2) * Box(2, 2, 0.90)
        for part, reason in ((nominal - spot, "missing bezel material"),
                             (nominal + spot, "extra bezel material")):
            with self.subTest(reason=reason):
                self.solid(part)
                passed, detail = bezel_profile({"bezel": self.path})
                self.assertFalse(passed, detail)
                self.assertIn(reason, detail)

    def elbow_fixture(self, inner=8, outer=10, radius=30, inlet=15, outlet=15):
        from math import sqrt
        from build123d import BuildLine, BuildPart, BuildSketch, Circle, Line, Mode, Plane, ThreePointArc, sweep

        with BuildLine() as path:
            Line((0, 0, 0), (0, 0, inlet))
            ThreePointArc((0, 0, inlet), (radius * (1 - 1 / sqrt(2)), 0, inlet + radius / sqrt(2)),
                          (radius, 0, inlet + radius))
            Line((radius, 0, inlet + radius), (radius + outlet, 0, inlet + radius))
        with BuildPart() as part:
            with BuildSketch(Plane.XY):
                Circle(outer)
                Circle(inner, mode=Mode.SUBTRACT)
            sweep(path=path.wire())
        return part.part

    def test_elbow_profile_accepts_translated_and_in_tolerance_parts(self):
        from specs2 import CASES2, elbow_profile

        case = next(entry for entry in CASES2 if entry["id"] == "t6b_elbow")
        self.assertIn(elbow_profile, case["extra"])
        for inner, outer in ((8, 10), (7.85, 10.15), (8.15, 9.85)):
            with self.subTest(inner=inner, outer=outer):
                self.solid(Pos(19, -7, 4) * self.elbow_fixture(inner=inner, outer=outer))
                self.verdict(True, gates.assert_spec, case["specs"]["elbow"])
                passed, detail = elbow_profile({"elbow": self.path})
                self.assertTrue(passed, detail)

    def test_elbow_profile_rejects_local_obstruction_and_wall_loss(self):
        from specs2 import elbow_profile

        part = self.elbow_fixture()
        diaphragm = Pos(4.019237886, 0, 30) * Rot(Y=30) * Cylinder(8.7, 0.55)
        recess = Pos(4.019237886, 10, 30) * Box(2, 1.6, 2)
        for mutant, reason in (
            (part + diaphragm, "extra material in the bore"),
            (part - recess, "missing elbow wall material"),
        ):
            with self.subTest(reason=reason):
                self.solid(mutant)
                passed, detail = elbow_profile({"elbow": self.path})
                self.assertFalse(passed, detail)
                self.assertIn(reason, detail)

    def test_elbow_profile_rejects_wrong_bend_with_matching_mouths(self):
        from specs2 import elbow_profile

        # Both mouth centres and end directions match the requested elbow.
        self.solid(self.elbow_fixture(radius=27, inlet=18, outlet=18))
        passed, detail = elbow_profile({"elbow": self.path})
        self.assertFalse(passed, detail)
        self.assertIn("missing elbow wall material", detail)

    def funnel_fixture(self, wall=2, bottom=5, top=20, height=30):
        from build123d import Align, Cone
        from math import hypot

        align = (Align.CENTER, Align.CENTER, Align.MIN)
        radial = wall * hypot(1, (top - bottom) / height)
        return Cone(bottom + radial, top + radial, height, align=align) - Cone(
            bottom, top, height, align=align)

    def test_funnel_profile_accepts_translated_and_wall_tolerance_limits(self):
        from specs2 import funnel_profile

        for wall in (1.75, 2.0, 2.25):
            with self.subTest(wall=wall):
                self.solid(Pos(17, -9, 4) * self.funnel_fixture(wall=wall))
                passed, detail = funnel_profile({"funnel": self.path})
                self.assertTrue(passed, detail)

    def test_funnel_profile_rejects_local_wall_recess_and_internal_baffle(self):
        from specs2 import CASES2, funnel_profile

        case = next(entry for entry in CASES2 if entry["id"] == "t6a_funnel")
        self.assertIn(funnel_profile, case["extra"])
        nominal = self.funnel_fixture()
        for part, reason in (
            (nominal - Pos(15.05, 0, 15) * Box(1.6, 2, 0.8), "missing cone wall material"),
            (nominal + Pos(11, 0, 18) * Box(8, 3, 0.8), "extra material inside the passage"),
            (nominal + Pos(0, 0, 24) * Cylinder(18, 0.4), "extra material inside the passage"),
        ):
            with self.subTest(reason=reason):
                self.solid(part)
                passed, detail = funnel_profile({"funnel": self.path})
                self.assertFalse(passed, detail)
                self.assertIn(reason, detail)

    def test_funnel_profile_rejects_wrong_opening_height_and_wall_thickness(self):
        from specs2 import funnel_profile

        for changes, reason in (
            ({"bottom": 4.4}, "opening diameters"),
            ({"height": 29.2}, "funnel height"),
            ({"wall": 1.4}, "missing cone wall material"),
            ({"wall": 2.6}, "outside the cone wall"),
        ):
            with self.subTest(changes=changes):
                self.solid(self.funnel_fixture(**changes))
                passed, detail = funnel_profile({"funnel": self.path})
                self.assertFalse(passed, detail)
                self.assertIn(reason, detail)

    def test_step_edit_fixture_contains_original_holes_and_existing_relief(self):
        from build123d import import_step
        from edit_fixture import MOUNT_POINTS, SOURCE_STEP, requested_edit
        from math import pi

        source = import_step(SOURCE_STEP)
        self.solid(source)
        self.verdict(True, gates.assert_spec, {
            "bbox": (65, 56, 8),
            "holes": [{"d": 2.8, "count": 4, "at": MOUNT_POINTS}],
            "strict_holes": True,
        })
        self.assertFalse(source.is_inside((-19, 12, 1.2)))
        self.assertTrue(source.is_inside((30, 0, 0)))
        edited = requested_edit(source)
        self.assertAlmostEqual(source.volume - edited.volume,
                               4 * pi * (1.6 ** 2 - 1.4 ** 2) * 8 + 4 * 10 * 3, places=4)

    def test_step_edit_rejects_unrelated_removal_and_filled_source_relief(self):
        from build123d import import_step
        from edit_fixture import SOURCE_STEP, requested_edit, verify_edit_step

        expected = requested_edit(import_step(SOURCE_STEP))
        step = self.tmp / "edit.step"
        export_step(expected, step)
        valid, detail = verify_edit_step({"edit": step})
        self.assertTrue(valid, detail)
        for mutant, reason in [
            (expected - Pos(-11, 17, 1.5) * Box(2, 2, 0.8), "unrequested removal"),
            (expected + Pos(-19, 12, 1.15) * Box(3.2, 2.2, 0.7), "extra or uncut material"),
        ]:
            with self.subTest(reason=reason):
                export_step(mutant, step)
                valid, detail = verify_edit_step({"edit": step})
                self.assertFalse(valid, detail)
                self.assertIn(reason, detail)

    def test_step_edit_grader_rejects_unrequested_change_that_passes_stl_probes(self):
        from build123d import import_step
        from edit_fixture import SOURCE_STEP, requested_edit
        from specs2 import CASES2, edit_probes

        case = self.tmp / "t7b_edit"
        case.mkdir()
        part = requested_edit(import_step(SOURCE_STEP)) - Pos(-11, 17, 1.5) * Box(2, 2, 0.8)
        stl = case / "t7b_edit.stl"
        export_stl(part, stl)
        export_step(part, case / "t7b_edit.step")
        # A supplied copy cannot redefine the grader's trusted input.
        export_step(import_step(SOURCE_STEP) - Pos(-11, 17, 1.5) * Box(2, 2, 0.8), case / SOURCE_STEP.name)
        requirements = next(entry["specs"]["edit"] for entry in CASES2 if entry["id"] == "t7b_edit")
        self.path = stl
        self.verdict(True, gates.assert_spec, requirements)
        valid, detail = edit_probes({"edit": stl})
        self.assertTrue(valid, detail)
        result = self.grade("t7b_edit")
        row, = self.grade_rows()
        self.assertTrue(row["valid"], result.stdout + result.stderr)
        self.assertFalse(row["spec"], result.stdout)
        self.assertIn("unrequested removal: 1.6 mm³", row["detail"])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def grade(self, *cases):
        return subprocess.run([sys.executable, "-X", "utf8", "-I", str(ROOT / "evals" / "grade.py"),
                               str(self.tmp), *cases], capture_output=True, text=True, encoding="utf-8")

    def grade_rows(self):
        return json.loads((self.tmp / "grades.json").read_text(encoding="utf-8"))

    def plate_delivery(self, shift=0):
        case = self.tmp / "t0a_plate"
        case.mkdir(exist_ok=True)
        plate = Box(60, 40, 8)
        for x in (-24, 24):
            for y in (-14, 14):
                plate -= Pos(x + shift, y, 0) * Cylinder(2.25, 12)
        return case / "t0a_plate.stl", case / "t0a_plate.step", plate

    def test_grader_accounts_for_missing_selected_case(self):
        result = self.grade("t0a_plate")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        row, = self.grade_rows()
        self.assertEqual(row["id"], "t0a_plate")
        self.assertFalse(row["delivered"])
        self.assertEqual(row["report"], "missing")
        self.assertIn("delivered 0/1", result.stdout)

    def test_grader_accounts_for_all_missing_cases(self):
        from specs2 import CASES2

        result = self.grade()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        rows = self.grade_rows()
        self.assertEqual([row["id"] for row in rows], [case["id"] for case in CASES + CASES2])
        self.assertFalse(any(row["delivered"] for row in rows))

    def test_grader_rejects_unknown_case_id(self):
        result = self.grade("typo")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown case IDs: typo", result.stderr)
        self.assertFalse((self.tmp / "grades.json").exists())

    def test_grader_rejects_invalid_step(self):
        stl, step, plate = self.plate_delivery()
        export_stl(plate, str(stl))
        for content in (b"", b"this is not a STEP file"):
            with self.subTest(content=content):
                step.write_bytes(content)
                result = self.grade("t0a_plate")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                row, = self.grade_rows()
                self.assertTrue(row["delivered"])
                self.assertFalse(row["valid"])
                self.assertIn(".step:", row["detail"])

    def test_grader_rejects_different_step_with_equal_bounds_and_volume(self):
        stl, step, plate = self.plate_delivery()
        _, _, shifted = self.plate_delivery(shift=1)
        export_stl(plate, str(stl))
        export_step(shifted, str(step))
        result = self.grade("t0a_plate")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        row, = self.grade_rows()
        self.assertFalse(row["valid"])
        self.assertIn("STEP/STL sampled surfaces differ", row["detail"])

    def test_grader_rejects_stl_that_cannot_be_parsed(self):
        stl, step, plate = self.plate_delivery()
        export_step(plate, str(step))
        stl.write_bytes(b"this is not a mesh")
        result = self.grade("t0a_plate")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        row, = self.grade_rows()
        self.assertFalse(row["valid"])
        self.assertIn(".stl:", row["detail"])

    def test_grader_reports_failed_spec_and_preserves_printability_verdict(self):
        stl, step, shifted = self.plate_delivery(shift=1)
        export_stl(shifted, str(stl))
        export_step(shifted, str(step))
        (stl.parent / "report.json").write_text("[]", encoding="utf-8")
        result = self.grade("t0a_plate")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        row, = self.grade_rows()
        self.assertTrue(row["valid"] and row["printable"])
        self.assertFalse(row["spec"])
        self.assertEqual(row["report"], "invalid")
        self.assertIn("printable 0/1", result.stdout)

    def test_grader_accepts_matching_geometry_and_reads_report(self):
        stl, step, plate = self.plate_delivery()
        export_stl(plate, str(stl))
        export_step(plate, str(step))
        (stl.parent / "report.json").write_text('{"attempts": 2}', encoding="utf-8")
        result = self.grade("t0a_plate")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        row, = self.grade_rows()
        self.assertTrue(all(row[name] for name in ("delivered", "valid", "spec", "printable")))
        self.assertEqual((row["report"], row["attempts"]), ("present", 2))


if __name__ == "__main__":
    unittest.main(verbosity=2)
