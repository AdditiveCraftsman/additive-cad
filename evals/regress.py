"""Regression harness: extracts the REAL function blocks from the installed
additive-cad skill and runs them. Usage: python regress.py <outdir>"""
import re, sys, pathlib, traceback, os
repo = pathlib.Path(__file__).resolve().parents[1]
root = pathlib.Path(os.environ.get("ADDITIVE_CAD_ROOT", repo / "additive-cad")).resolve()

out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
os.chdir(out)

text = ''.join(p.read_text(encoding="utf-8") for p in [root/'SKILL.md', *sorted((root/'references').glob('*.md'))])
blocks = re.findall(r"```python\n(.*?)```", text, re.S)
def block_with(name):  # for code that still lives in markdown
    for b in blocks:
        if re.search(rf"^def {name}\(", b, re.M):
            return b
    raise KeyError(name)

import build123d, trimesh
print(f"build123d {build123d.__version__ if hasattr(build123d,'__version__') else '?'} | trimesh {trimesh.__version__}")
results = []
def test(name, *, observation=False):
    def deco(fn):
        try:
            note = fn()
            results.append((name, "OBS" if observation else "PASS", note or ""))
        except Exception as e:
            tb = traceback.extract_tb(e.__traceback__)[-1]
            results.append((name, "FAIL", f"{type(e).__name__}: {str(e)[:110]} @ {tb.name}:{tb.lineno}"))
        return fn
    return deco

from build123d import *

def real_bodies(path):
    m = trimesh.load(path)
    bodies, ignored = gates.material_bodies(m)
    return len(bodies), ignored, m

# ---- 1. API claims in the gotcha table --------------------------------
@test("gotcha: shell() still undefined / offset() works")
def _():
    assert 'shell' not in dir(build123d)
    with BuildPart() as bp:
        Box(40,30,20); offset(amount=-2, openings=bp.faces().sort_by(Axis.Z)[-1])
    assert bp.part.is_valid and abs(bp.part.volume - 7152) < 1e-4
    return f"shell in namespace={'shell' in dir(build123d)}; vol={bp.part.volume:.0f}"

@test("gotcha: is_valid is a property")
def _():
    assert isinstance(Box(1,1,1).is_valid, bool)

@test("gotcha: RectangleRounded(radius=0) crash status", observation=True)
def _():
    try:
        with BuildSketch(): RectangleRounded(10,10,radius=0)
        return "NO LONGER CRASHES (gotcha obsolete)"
    except Exception as e:
        return f"still raises {type(e).__name__}"

@test("gotcha: max_fillet exists?", observation=True)
def _():
    return f"max_fillet in namespace={'max_fillet' in dir(build123d)}"

@test("gotcha: SlotOverall width<=height", observation=True)
def _():
    try:
        with BuildSketch(): SlotOverall(4, 20)
        return "NO LONGER RAISES"
    except ValueError: return "still raises ValueError"

@test("export: STL / STEP / BREP")
def _():
    b = Box(10,10,10)
    export_stl(b,"t.stl"); export_step(b,"t.step"); export_brep(b,"t.brep")
    assert all(os.path.getsize("t." + ext) > 0 for ext in ("stl", "step", "brep"))

@test("export: class-based SVG/DXF/3MF (Mesher)")
def _():
    b = Box(10,10,10)
    s = ExportSVG(); s.add_shape(b); s.write("t.svg")
    with BuildSketch() as sk: Rectangle(30,20); Circle(5, mode=Mode.SUBTRACT)
    d = ExportDXF(); d.add_shape(sk.sketch); d.write("t.dxf")
    m = Mesher(); m.add_shape(b); m.write("t.3mf")
    assert all(os.path.getsize("t." + ext) > 0 for ext in ("svg", "dxf", "3mf"))

@test("export: export_gltf size sanity (old bug: ~241B degenerate)")
def _():
    with BuildPart() as p:
        Box(40,30,20); offset(amount=-2, openings=p.faces().sort_by(Axis.Z)[-1])
    export_gltf(p.part, "t.glb", binary=True)
    model = trimesh.load("t.glb", force="mesh")
    assert len(model.faces) > 0 and model.area > 0
    return f"{os.path.getsize('t.glb')} bytes"

@test("API: import_stl returns?", observation=True)
def _():
    f = import_stl("t.stl"); return type(f).__name__

@test("API: deprecated add() vs insert() present", observation=True)
def _():
    return f"insert={'insert' in dir(build123d)} add={'add' in dir(build123d)}"

# ---- 2. skill workflow example (SKILL.md §8-style) ---------------------
@test("workflow: hollow box with counterbores and slots")
def _():
    with BuildPart() as p:
        Box(80,60,30)
        top = p.faces().sort_by(Axis.Z)[-1]
        offset(amount=-2.5, openings=top)
        with Locations((30,20),(-30,20),(30,-20),(-30,-20)):
            CounterBoreHole(radius=1.6, counter_bore_radius=3.1, counter_bore_depth=2, depth=5)
        with BuildSketch(top):
            with GridLocations(8,0,5,1): SlotOverall(width=20, height=2)
        extrude(amount=-2.5, mode=Mode.SUBTRACT)
    export_stl(p.part, "wf.stl"); return f"vol={p.part.volume:.0f}"

# ---- 3. functions lifted verbatim from skill docs ----------------------
ns = {"__name__": "skill_ns"}
exec("from build123d import *\nimport trimesh, numpy as np\n", ns)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(root / "scripts"))
import gates
ns["analyze_printability"] = gates.analyze_printability
ns["assert_spec"] = gates.assert_spec

@test("skill fn: generate_snap_lid PLA/2 + PETG/4 fuse to 1 body")
def _():
    exec(block_with("generate_snap_lid"), ns)
    msgs = []
    for mat, sc in (("PLA",2),("PETG",4)):
        box, lid = ns["generate_snap_lid"](60,45,30, material=mat, snap_count=sc)
        for nm, part in (("box",box),("lid",lid)):
            p = f"snap_{nm}_{mat}.stl"; export_stl(part,p)
            n, sl, _m = real_bodies(p)
            assert n == 1, f"{mat} {nm}: {n} real bodies"
            msgs.append(f"{nm}:{n}b/{sl}s")
    return " ".join(msgs)

@test("skill fn: analyze_printability (trimesh API compat)")
def _():
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ok = ns["analyze_printability"]("wf.stl")
    assert ok and "first-exit samples" in buf.getvalue(), buf.getvalue()
    return f"verdict_ok={ok}; wall-thickness line present={'Wall thickness' in buf.getvalue()}"

@test("skill fn: analyze_printability catches a disconnected part")
def _():
    a = trimesh.creation.box(extents=[20,20,20])
    b = trimesh.creation.box(extents=[10,10,10]); b.apply_translation([40,0,0])
    trimesh.util.concatenate([a,b]).export("split.stl")
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        ok = ns["analyze_printability"]("split.stl")
    assert ok is False, "gate failed to flag a 2-body part"
    return "gate correctly returned FAIL"

@test("viewer: full indexed mesh preserves a small detached body")
def _():
    import base64
    import numpy as np
    exec(block_with("mesh_to_indexed_b64"), ns)
    sph = trimesh.creation.icosphere(subdivisions=4)
    tab = trimesh.creation.box(extents=(0.1, 0.2, 0.3))
    tab.apply_translation((3, 4, 5))
    trimesh.util.concatenate([sph, tab]).export("big.stl")
    source = trimesh.load_mesh("big.stl")
    data = ns["mesh_to_indexed_b64"]("big.stl")
    verts = np.frombuffer(base64.b64decode(data["v"]), "<f4").reshape(-1, 3)
    faces = np.frombuffer(base64.b64decode(data["f"]), "<u2" if data["ft"] == "u16" else "<u4").reshape(-1, 3)
    assert np.array_equal(verts[faces], source.triangles)
    assert data["nf"] == len(source.faces)


@test("skill fn: render_preview (matplotlib + trimesh)")
def _():
    import matplotlib; matplotlib.use("Agg")
    exec("import numpy as np\n" + block_with("render_preview"), ns)
    ns["render_preview"]("wf.stl", "pv.png"); assert os.path.getsize("pv.png") > 1000

for fn in ("make_external_thread","make_internal_thread","make_nut_trap",
           "make_insert_pocket","make_captive_nut_slot"):
    @test(f"threads.md: {fn}")
    def _(fn=fn):
        if fn in ("make_external_thread", "make_internal_thread"):
            import threads; ns[fn] = getattr(threads, fn)   # code lives in scripts/threads.py
        else:
            exec(block_with(fn), ns)
        f = ns[fn]
        if fn == "make_external_thread": r = f(6.0, 1.0, 20)
        elif fn == "make_internal_thread": r = f(6.0, 1.0, 15)
        else: r = f("M3")
        assert r.volume > 0; return f"vol={r.volume:.1f}"

@test("skill fn: assert_spec passes a correct part and fails a wrong one")
def _():
    import io, contextlib
    b = Box(40,30,10) - Pos(10,5,0)*Cylinder(2,30)
    export_stl(b, "spec_ok.stl")
    good = {"bbox":(40,30,10),"holes":[{"d":4,"axis":"Z","count":1,"at":[(10,5)]}],"strict_holes":True}
    bad  = {"bbox":(40,30,10),"holes":[{"d":4,"axis":"Z","count":1,"at":[(-10,5)]}]}
    with contextlib.redirect_stdout(io.StringIO()):
        assert ns["assert_spec"]("spec_ok.stl", good) is True, "false FAIL on correct part"
        assert ns["assert_spec"]("spec_ok.stl", bad) is False, "failed to catch misplaced hole"
    return "pass+fail both correct"

@test("gotcha: tangent post is non-watertight, 0.05 shift fixes it")
def _():
    def mk(shift):
        with BuildPart() as p:
            Box(46.5,33,18, align=(Align.CENTER,Align.CENTER,Align.MIN))
            with BuildSketch(Plane.XY.offset(3)): Rectangle(42.5,29)
            extrude(amount=20, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XY.offset(2.9)):
                with Locations((18.75+shift, 12+shift), (-18.75-shift, 12+shift), (18.75+shift, -12-shift), (-18.75-shift, -12-shift)): Circle(2.5)
            extrude(amount=4.1)
        export_stl(p.part, "tg.stl"); return trimesh.load("tg.stl").is_watertight
    a, b = mk(0.0), mk(0.05)
    assert (not a) and b, f"tangent watertight={a}, shifted={b}"
    return "tangent non-watertight, shifted watertight"

@test("gates: min_gap catches a 0.01 mm 'clearance', passes 0.4")
def _():
    import io, contextlib
    res = []
    for gap in (0.4, 0.01):
        a = Box(10,10,10); b = Pos(10+gap,0,0)*Box(10,10,10)
        export_stl(Compound([a,b]), "gap.stl")
        with contextlib.redirect_stdout(io.StringIO()):
            res.append(ns["assert_spec"]("gap.stl", {"bodies":2, "min_gap":(0.25,0.8)}))
    assert res == [True, False], res
    return "0.4 pass, 0.01 fail"

@test("gates: sections inner (cavity) and list_holes")
def _():
    import io, contextlib
    with BuildPart() as p:
        Box(40,30,20); offset(amount=-2, openings=p.faces().sort_by(Axis.Z)[-1])
        with Locations((0,0,-5)): Hole(radius=1.5, depth=30)
    export_stl(p.part, "cav.stl")
    with contextlib.redirect_stdout(io.StringIO()):
        good = gates.assert_spec("cav.stl", {"sections":[{"axis":"Z","at":10,"inner":(36,26)}]})
        bad = gates.assert_spec("cav.stl", {"sections":[{"axis":"Z","at":10,"inner":(30,20)}]})
        hs = gates.list_holes("cav.stl", "Z")
    assert good and not bad, (good, bad)
    assert len(hs) == 1 and abs(hs[0]["diameter"]-3.0) < 0.15, hs
    return "inner ok; list_holes found d=%.2f" % hs[0]["diameter"]

@test("threads: printed bolt+nut pair screws together (helical screw-in test)")
def _():
    import threads
    bolt = threads.make_external_thread(6.0, 1.0, 20)
    nut = threads.make_internal_thread(6.0, 1.0, 8, clearance=0.4, wall=3.0)
    export_stl(bolt, "pb.stl")
    export_stl(nut, "pn.stl")
    passed, detail = gates.check_thread_mating(trimesh.load_mesh("pb.stl"),
                                             trimesh.load_mesh("pn.stl"), pitch=1.0)
    assert passed, detail
    return detail

@test("gotcha: BuildLine(Plane.XZ) with 2D tuples stays in XY", observation=True)
def _():
    with BuildLine(Plane.XZ) as pth:
        Line((0, 0), (0, 15))
    z = pth.wire().end_point().Z
    return f"end z={z:.1f} (gotcha {'still true' if abs(z) < 1e-6 else 'OBSOLETE'})"

# ---- 4. sliver behaviour (did fillet tessellation noise change?) --------
@test("behaviour: filleted union sliver count")
def _():
    body = Box(40,30,20)
    tab = fillet(Box(8,3,10).edges(), radius=0.6)
    u = body + Pos(0, 16.5, 0) * tab
    export_stl(u, "sl.stl"); n, sl, _m = real_bodies("sl.stl")
    assert n == 1, f"{n} material bodies"
    return f"bodies={n} ignored zero-area faces={sl} solids()={len(u.solids())}"

@test("fit_coupons: build, bodies, calibrate round trip")
def _():
    import subprocess, csv, json
    import tempfile
    o = tempfile.mkdtemp(prefix="fc_reg_", dir=pathlib.Path.cwd())
    subprocess.run([sys.executable, "-I", str(root/"scripts/fit_coupons.py"), o], check=True, capture_output=True)
    from grade import _validate_pair
    from coupon_checks import check_mating_coupons
    coupon_dir = pathlib.Path(o)
    check_mating_coupons(coupon_dir)
    expected = {"hole_ladder", "pin_ladder", "clearance_ladder", "peg_6mm", "slot_ladder", "tab_10x3",
                "m6_stud", *(f"m6_nut_c{c}" for c in ("0.2", "0.3", "0.4", "0.5", "0.6"))}
    for ext in ("*.stl", "*.step"):
        assert {p.stem for p in coupon_dir.glob(ext)} == expected
    for n in sorted(expected):
        error = _validate_pair(coupon_dir / (n + ".stl"), coupon_dir / (n + ".step"), 1)
        assert error is None, (n, error)
        k, sl, _m = real_bodies(f"{o}/{n}.stl"); assert k == 1, (n, k, sl)
    with open(f"{o}/measurements_template.csv", newline="") as stream:
        rows = list(csv.reader(stream))
    series = {"hole": (2, 3, 4, 5, 6, 8, 10), "pin": (3, 4, 5, 6, 8, 10),
              "peg_in_hole": (0, .1, .2, .3, .4, .5, .6), "tab_in_slot": (.1, .2, .3, .4, .5),
              "m6_nut": (.2, .3, .4, .5, .6)}
    for kind, values in series.items():
        measurement = "measured_mm" if kind in ("hole", "pin") else "fit"
        assert [(float(row[1]), row[2]) for row in rows if row and row[0] == kind] == [
            (value, measurement) for value in values], kind
    # Section the exported ladders at the working feature, away from engraved labels.
    import numpy as np
    for kind, name, z, pitch in (("hole", "hole_ladder", 1, 16), ("pin", "pin_ladder", 5, 16),
                                 ("peg_in_hole", "clearance_ladder", 1, 14),
                                 ("tab_in_slot", "slot_ladder", 1, 18)):
        mesh = trimesh.load_mesh(coupon_dir / (name + ".stl"))
        segments = trimesh.intersections.mesh_plane(mesh, (0, 0, 1), (0, 0, z))
        loops = gates._chain(segments[:, :, :2])
        for i, nominal in enumerate(series[kind]):
            centre = (2 + pitch * (i + 0.5), 8)
            nearby = [loop for loop in loops if np.allclose(
                (loop.min(axis=0) + loop.max(axis=0)) / 2, centre, atol=0.03)]
            assert len(nearby) == 1, (kind, nominal, centre)
            size = np.ptp(nearby[0], axis=0)
            expected_size = (10 + nominal, 3 + nominal) if kind == "tab_in_slot" else (
                6 + nominal if kind == "peg_in_hole" else nominal)
            assert np.allclose(size, expected_size, atol=0.03), (kind, nominal, size)
    from specs2 import _nut_radii
    for clearance in series["m6_nut"]:
        mesh = trimesh.load_mesh(coupon_dir / f"m6_nut_c{clearance:g}.stl")
        floor_radius, groove_radius = _nut_radii(mesh)
        assert abs(2 * floor_radius - 4.9175) < 0.06, (clearance, floor_radius)
        assert abs(2 * groove_radius - 6 - clearance) < 0.06, (clearance, groove_radius)
    for r in rows:   # fake printer: holes 0.25 small, pins 0.08 big, slip from c=0.4
        if len(r) >= 3 and r[2] == "measured_mm": r[3] = str(round(float(r[1]) - (0.25 if r[0] == "hole" else -0.08), 2))
        elif len(r) >= 3 and r[2] == "fit":
            qualified = "smooth" if r[0] == "m6_nut" else "slip"
            r[3] = qualified if float(r[1]) >= 0.4 else "no_fit"
    csv.writer(open(f"{o}/m.csv", "w", newline="")).writerows(rows)
    subprocess.run([sys.executable, "-I", str(root/"scripts/fit_calibrate.py"), f"{o}/m.csv", f"{o}/p.json"], check=True, capture_output=True)
    p = json.load(open(f"{o}/p.json"))
    assert abs(p["hole"]["offset"] + 0.25) < 1e-6 and abs(p["pin"]["offset"] - 0.08) < 1e-6 and p["slip"] == p["nut"] == 0.4, p
    return f"hole off {p['hole']['offset']} pin off {p['pin']['offset']} slip {p['slip']}"

@test("example: checked-in Pi wall plate STEP/STL and four 6 mm bosses")
def _():
    from grade import _validate_pair
    from specs import pi_standoffs
    stem = repo / "examples/pi-wall-plate/pi_plate"
    error = _validate_pair(stem.with_suffix(".stl"), stem.with_suffix(".step"), 1)
    assert error is None, error
    passed, detail = pi_standoffs(stem.with_suffix(".stl"), post_height=6)
    assert passed, detail
    return detail


# ---- report -----------------------------------------------------------
w = max(len(r[0]) for r in results)
fails = 0
for name, st, note in results:
    fails += st == "FAIL"
    print(f"{st:5} {name:<{w}}  {note}")
checks = sum(st != "OBS" for _, st, _ in results)
print(f"\n{checks-fails}/{checks} checks passed; {len(results)-checks} observations")
sys.exit(1 if fails else 0)
