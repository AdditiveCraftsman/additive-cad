"""Build and verify the synthetic source STEP used by the T7b eval."""
import argparse
from math import isfinite
from pathlib import Path

from build123d import Axis, Box, BuildPart, BuildSketch, Circle, Hole, Locations, Pos
from build123d import export_step, extrude, fillet, import_step

SOURCE_STEP = Path(__file__).resolve().parent / "fixtures" / "t7b_edit" / "pi3b_mount_fixed.step"
MOUNT_POINTS = [(29, 24.5), (-29, 24.5), (29, -24.5), (-29, -24.5)]
NUMERICAL_VOLUME = 1e-4  # mm³ for round-tripped CAD Boolean residue


def source_part():
    """Reconstruct the synthetic input from its documented dimensions."""
    with BuildPart() as plate:
        Box(65, 56, 3)
        fillet(plate.edges().filter_by(Axis.Z), radius=2)
        bottom = plate.faces().sort_by(Axis.Z)[0]
        with BuildSketch(bottom):
            with Locations(*MOUNT_POINTS):
                Circle(3)
        extrude(amount=5)
        with Locations(*MOUNT_POINTS):
            Hole(radius=1.4, depth=20)
    # Shallow asymmetric relief is already present in the supplied input.
    return plate.part - Pos(-19, 12, 1.5) * Box(3, 2, 1.2)


def requested_edit(source):
    """Apply only the two requested cuts in the supplied part's coordinates."""
    from build123d import Cylinder

    bounds = source.bounding_box()
    height = bounds.size.Z + 2
    center_z = (bounds.min.Z + bounds.max.Z) / 2
    bores = [Pos(x, y, center_z) * Cylinder(1.6, height) for x, y in MOUNT_POINTS]
    # The cutter reaches 1 mm past the edge. Its inner face remains exactly 4 mm in.
    notch = Pos(bounds.max.X - 1.5, 0, center_z) * Box(5, 10, height)
    return source.cut(*bores, notch)


def verify_edit_step(paths):
    if not SOURCE_STEP.is_file():
        return False, f"missing trusted STEP input: {SOURCE_STEP.name}"
    source = import_step(SOURCE_STEP)
    actual = import_step(paths["edit"])
    if not source.is_valid or len(source.solids()) != 1:
        return False, "trusted STEP input must be one valid solid"
    if not actual.is_valid or len(actual.solids()) != 1:
        return False, "edited STEP must be one valid solid"
    expected = requested_edit(source)
    if not expected.is_valid or len(expected.solids()) != 1:
        return False, "could not construct the expected edit from the trusted input"

    missing = expected.cut(actual)
    extra = actual.cut(expected)
    problems = []
    for label, remainder in (("unrequested removal", missing), ("extra or uncut material", extra)):
        volume = remainder.volume
        if not remainder.is_valid or not isfinite(volume):
            return False, "STEP solid comparison did not produce a valid difference"
        if volume > NUMERICAL_VOLUME:
            bounds = remainder.bounding_box()
            low = [round(value, 3) for value in bounds.min]
            high = [round(value, 3) for value in bounds.max]
            problems.append(f"{label}: {volume:.5g} mm³, bounds {low} to {high}")
    if problems:
        return False, " | ".join(problems)
    return True, "STEP matches the supplied solid after the four bore and edge-notch cuts"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="path for the regenerated synthetic STEP")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not export_step(source_part(), args.output, timestamp="2026-12-08T00:00:00"):
        parser.exit(1, "could not export the synthetic input STEP\n")
