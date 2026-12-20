"""Turn the filled-in measurements CSV into a per-printer fit profile (JSON).
Usage:  python fit_calibrate.py measurements.csv profile_myprinter_pla.json [--name MyPrinter-PLA]
In a design script:
    import os, sys; sys.path.insert(0, os.path.join(os.environ["ADDITIVE_CAD_ROOT"], "scripts"))
    from fit_calibrate import load_profile
    P = load_profile("profile_myprinter_pla.json")
    hole_d = P.hole(5.0)          # diameter to MODEL so the printed hole measures 5.0
    pin_d  = P.pin(5.0)
    slip   = P.slip               # diametral clearance for sliding fits
"""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics as st
import sys


def _number(value, field, *, allow_zero=False):
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a number") from error
    if not math.isfinite(number) or number < 0 or (number == 0 and not allow_zero):
        domain = "nonnegative" if allow_zero else "positive"
        raise ValueError(f"{field} must be finite and {domain}")
    return number


def _rows(path):
    out = []
    setup = {}
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        for row in reader:
            if not row or not any(cell.strip() for cell in row):
                continue
            kind = row[0].strip()
            if kind.startswith("#"):
                key = kind[1:].strip().rstrip(":").lower()
                if key in ("printer", "material", "nozzle/layer"):
                    value = " ".join(cell.strip() for cell in row[1:] if cell.strip())
                    if value:
                        setup[key] = value
                continue
            if kind == "kind":
                continue
            field = f"CSV line {reader.line_num}"
            if len(row) < 4:
                raise ValueError(f"{field}: expected kind, nominal or clearance, type and value")
            kind, nominal, measurement, value = [cell.strip() for cell in row[:4]]
            if not value:
                continue
            if measurement == "measured_mm":
                if kind not in ("hole", "pin"):
                    raise ValueError(f"{field}: unknown diameter coupon {kind!r}")
                nominal = _number(nominal, f"{field}: nominal diameter")
                value = _number(value, f"{field}: measured diameter")
            elif measurement == "fit":
                fits = {"no_fit", "press", "snug", "slip", "loose"}
                if kind == "m6_nut":
                    fits = {"no_fit", "stiff", "smooth", "loose"}
                elif kind not in ("peg_in_hole", "tab_in_slot"):
                    raise ValueError(f"{field}: unknown fit coupon {kind!r}")
                if value not in fits:
                    raise ValueError(f"{field}: invalid {kind} fit result {value!r}")
                nominal = _number(nominal, f"{field}: clearance", allow_zero=True)
            else:
                raise ValueError(f"{field}: unknown measurement type {measurement!r}")
            out.append((kind, nominal, measurement, value))
    return out, setup


def _offset(rows, kind):
    by_nominal = {}
    for coupon, nominal, measurement, value in rows:
        if coupon == kind and measurement == "measured_mm":
            by_nominal.setdefault(nominal, []).append(value - nominal)
    by_size = {nominal: st.median(offsets) for nominal, offsets in by_nominal.items()}
    eligible = [offset for nominal, offset in by_size.items() if nominal >= 3.0]
    if len(eligible) < 3:
        return None
    offset = st.median(eligible)
    spread = max(eligible) - min(eligible)
    if not all(math.isfinite(value) for value in [offset, spread, *by_size.values()]):
        raise ValueError(f"{kind}: computed offsets exceed the supported numeric range")
    return {"offset": round(offset, 3), "spread": round(spread, 3), "n": len(eligible),
            "by_size": {f"{nominal:.15g}": round(value, 3) for nominal, value in by_size.items()}}


def _first(rows, kind, accept):
    cands = sorted((c, v) for k, c, t, v in rows if k == kind and t == "fit")
    for c, v in cands:
        if v in accept:
            return c
    return None


def calibrate(csv_path, name=""):
    rows, setup = _rows(csv_path)
    prof = {"name": name, "setup": setup, "warnings": []}
    for kind in ("hole", "pin"):
        o = _offset(rows, kind)
        prof[kind] = o
        if o is None:
            prof["warnings"].append(f"{kind}: fewer than 3 distinct nominal sizes at least 3 mm; offset not computed")
        elif o["spread"] > 0.15:
            prof["warnings"].append(f"{kind}: offset varies {o['spread']} mm across sizes; single-number compensation is weak, use by_size")
    prof["snug"] = _first(rows, "peg_in_hole", {"snug", "slip"})
    prof["slip"] = _first(rows, "peg_in_hole", {"slip"})
    prof["press"] = _first(rows, "peg_in_hole", {"press", "snug"})
    prof["tab_slip"] = _first(rows, "tab_in_slot", {"slip"})
    prof["nut"] = _first(rows, "m6_nut", {"smooth"})
    for k in ("slip", "nut"):
        if prof[k] is None:
            prof["warnings"].append(f"{k}: no tested clearance qualified; extend the ladder upward or recheck printing")
    return prof


class Profile:
    def __init__(self, d): self.d = d
    @property
    def slip(self): return self.d.get("slip")
    @property
    def snug(self): return self.d.get("snug")
    @property
    def nut(self): return self.d.get("nut")
    def _diameter(self, kind, nominal):
        nominal = _number(nominal, "nominal diameter")
        calibration = self.d.get(kind) or {}
        if "offset" not in calibration:
            import warnings
            warnings.warn(f"missing {kind} calibration; using nominal diameter", RuntimeWarning, stacklevel=3)
        offset = calibration.get("offset", 0.0)
        return _number(round(nominal - offset, 3), f"compensated {kind} diameter")

    def hole(self, nominal):
        return self._diameter("hole", nominal)

    def pin(self, nominal):
        return self._diameter("pin", nominal)


def _profile_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"profile contains a nonfinite number: {value}")
    return number


def load_profile(path):
    with open(path, encoding="utf-8-sig") as stream:
        data = json.load(stream, parse_float=_profile_float, parse_constant=_profile_float)
    if not isinstance(data, dict):
        raise ValueError("profile must contain a JSON object")
    for key in ("slip", "snug", "press", "tab_slip", "nut"):
        value = data.get(key)
        if value is not None and (type(value) not in (int, float) or not 0 <= value <= sys.float_info.max):
            raise ValueError(f"{key}: clearance must be a finite nonnegative number or null")
    return Profile(data)


def main():
    parser = argparse.ArgumentParser(description="Build a fit profile from coupon measurements.")
    parser.add_argument("measurements", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--name", default="")
    args = parser.parse_args()
    try:
        profile = calibrate(args.measurements, args.name)
        text = json.dumps(profile, indent=2, allow_nan=False)
        args.profile.write_text(text + "\n", encoding="utf-8")
    except (ValueError, OSError, csv.Error) as error:
        parser.exit(1, f"Calibration failed: {error}\n")
    print(text)


if __name__ == "__main__":
    main()
