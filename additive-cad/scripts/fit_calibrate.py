"""Turn the filled-in measurements CSV into a per-printer fit profile (JSON).
Usage:  python fit_calibrate.py measurements.csv profile_myprinter_pla.json [--name MyPrinter-PLA]
In a design script:
    import sys; sys.path.insert(0, "/mnt/skills/user/additive-cad/scripts")
    from fit_calibrate import load_profile
    P = load_profile("profile_myprinter_pla.json")
    hole_d = P.hole(5.0)          # diameter to MODEL so the printed hole measures 5.0
    pin_d  = P.pin(5.0)
    slip   = P.slip               # diametral clearance for sliding fits
"""
import csv, json, sys, statistics as st

RANK = {"no_fit": 0, "press": 1, "stiff": 1, "snug": 2, "smooth": 3, "slip": 3, "loose": 4}


def _rows(path):
    out = []
    with open(path, newline="") as f:
        for r in csv.reader(f):
            if not r or r[0].startswith("#") or r[0] == "kind" or len(r) < 4 or not r[3].strip():
                continue
            out.append((r[0].strip(), float(r[1]), r[2].strip(), r[3].strip()))
    return out


def _offset(rows, kind):
    pts = [(n, float(v)) for k, n, t, v in rows if k == kind and t == "measured_mm"]
    if len(pts) < 3:
        return None
    big = [(n, m) for n, m in pts if n >= 3.0] or pts      # tiny features distort; judge on >=3 mm
    off = st.median(m - n for n, m in big)
    spread = max(m - n for n, m in big) - min(m - n for n, m in big)
    return {"offset": round(off, 3), "spread": round(spread, 3), "n": len(big),
            "by_size": {f"{n:g}": round(m - n, 3) for n, m in pts}}


def _first(rows, kind, accept):
    cands = sorted((c, v) for k, c, t, v in rows if k == kind and t == "fit")
    for c, v in cands:
        if v in accept:
            return c
    return None


def calibrate(csv_path, name=""):
    rows = _rows(csv_path)
    prof = {"name": name, "warnings": []}
    for kind in ("hole", "pin"):
        o = _offset(rows, kind)
        prof[kind] = o
        if o is None:
            prof["warnings"].append(f"{kind}: fewer than 3 measurements; offset not computed")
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
    def hole(self, nominal):
        o = (self.d.get("hole") or {}).get("offset", 0.0)
        return round(nominal - o, 3)
    def pin(self, nominal):
        o = (self.d.get("pin") or {}).get("offset", 0.0)
        return round(nominal - o, 3)


def load_profile(path):
    return Profile(json.load(open(path)))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    name = a[a.index("--name") + 1] if "--name" in a else ""
    p = calibrate(a[0], name)
    json.dump(p, open(a[1], "w"), indent=2)
    print(json.dumps(p, indent=2))
