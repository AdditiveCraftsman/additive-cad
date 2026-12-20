"""Printable ISO metric threads (build123d). Verified: dimensions, single watertight body, screw-in mating test.
Import: import os, sys; sys.path.insert(0, os.path.join(os.environ["ADDITIVE_CAD_ROOT"], "scripts")); from threads import make_external_thread, make_internal_thread
"""
from math import isfinite
from build123d import *


def _dimensions(major_d, pitch, length, clearance):
    if not all(isfinite(v) for v in (major_d, pitch, length, clearance)):
        raise ValueError("thread dimensions must be finite")
    if pitch <= 0 or length <= 0 or clearance < 0 or major_d <= 1.2268 * pitch:
        raise ValueError("expected a positive thread core, pitch, length and nonnegative clearance")


def _profile_pts(pitch, depth, embed):
    wr, wc = 0.875 * pitch, 0.125 * pitch      # root width, crest width
    return [(-embed, -wr/2), (depth, -wc/2), (depth, wc/2), (-embed, wr/2)]

def make_external_thread(major_d, pitch, length, clearance=0.0):
    """Bolt/stud: core cylinder + swept trapezoid. Axis = Z, base at z=0."""
    _dimensions(major_d, pitch, length, clearance)
    if length <= 2 * pitch or clearance >= 1.2268 * pitch:
        raise ValueError("external thread needs positive sweep length and crest depth")
    minor_r = major_d/2 - 0.6134*pitch
    tip_r   = major_d/2 - clearance/2
    depth   = tip_r - minor_r
    embed   = 0.25*depth
    helix = Helix(pitch=pitch, height=length - 2*pitch, radius=minor_r, center=(0, 0, pitch))
    plane = Plane(origin=helix @ 0, x_dir=(1, 0, 0), z_dir=helix % 0)
    with BuildPart() as bolt:
        Cylinder(radius=minor_r, height=length, align=(Align.CENTER, Align.CENTER, Align.MIN))
        with BuildSketch(plane):
            with BuildLine():
                Polyline(*_profile_pts(pitch, depth, embed), close=True)
            make_face()
        sweep(path=helix, is_frenet=True)
    return bolt.part

def make_internal_thread(major_d, pitch, length, clearance=0.0, wall=2.0):
    """Nut/tapped boss: bored cylinder with a helical groove subtracted. Axis = Z, base at z=0."""
    _dimensions(major_d, pitch, length, clearance)
    if not isfinite(wall) or wall <= clearance / 2:
        raise ValueError("outer wall must extend beyond the internal groove")
    minor_r  = (major_d - 1.0825*pitch)/2
    groove_r = major_d/2 + clearance/2
    depth    = groove_r - minor_r
    embed    = 0.25*depth
    # Build 2 pitches long at each end, then trim: the groove then exits through BOTH faces.
    # (A groove that stops short leaves unthreaded end rings that block the bolt.)
    long_len = length + 4*pitch
    helix = Helix(pitch=pitch, height=long_len - 2*pitch, radius=minor_r, center=(0, 0, pitch))
    plane = Plane(origin=helix @ 0, x_dir=(1, 0, 0), z_dir=helix % 0)
    with BuildPart() as nut:
        Cylinder(radius=major_d/2 + wall, height=long_len, align=(Align.CENTER, Align.CENTER, Align.MIN))
        Cylinder(radius=minor_r, height=long_len, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        with BuildSketch(plane):
            with BuildLine():
                Polyline(*_profile_pts(pitch, depth, embed), close=True)
            make_face()
        sweep(path=helix, is_frenet=True, mode=Mode.SUBTRACT)
    trim = Pos(0, 0, 2*pitch) * Box(4*(major_d + wall), 4*(major_d + wall), length,
                                    align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Pos(0, 0, -2*pitch) * (nut.part & trim)
