"""Grader for any run dir. Covers specs.py (tiers 0-3) and specs2.py (tiers 4-7). usage: grade2.py <run_dir> [case_id ...]"""
import sys, pathlib, io, contextlib, json, os, warnings
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
root = pathlib.Path(os.environ.get("ADDITIVE_CAD_ROOT", str(pathlib.Path(__file__).resolve().parent.parent / "additive-cad"))); sys.path.insert(0, str(root / "scripts"))
import gates
from specs import CASES
from specs2 import CASES2
run = pathlib.Path(sys.argv[1]); only = set(sys.argv[2:])
rows = []
for c in CASES + CASES2:
    if only and c["id"] not in only: continue
    d = run / c["id"]
    if not d.exists(): continue
    names = c.get("files") or [None]; specs = c.get("specs") or {None: c["spec"]}
    def stem(n): return c["id"] if (n is None or len(names) == 1) else f"{c['id']}_{n}"
    paths = {n: d / f"{stem(n)}.stl" for n in names}; steps = {n: d / f"{stem(n)}.step" for n in names}
    r = dict(id=c["id"], tier=c["tier"], delivered=all(p.exists() for p in paths.values()) and all(p.exists() for p in steps.values()))
    try: r["attempts"] = json.loads((d / "report.json").read_text()).get("attempts", "?")
    except Exception: r["attempts"] = "?"
    if not r["delivered"]:
        r.update(valid=False, spec=False, printable=False, detail="missing " + ",".join(p.name for p in list(paths.values()) + list(steps.values()) if not p.exists())); rows.append(r); continue
    fails, printable, valid, okspec = [], True, True, True
    for n in names:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try: printable &= bool(gates.analyze_printability(str(paths[n]), expect_bodies=2 if c["id"] == "t5a_hinge" else 1))
            except Exception as e: printable = False
        sp = dict(specs[n]);
        if c["id"] == "t5a_hinge": sp["bodies"] = 2
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try: ok = bool(gates.assert_spec(str(paths[n]), sp))
            except Exception as e: ok = False; print("FAIL spec error", repr(e))
        out = buf.getvalue(); okspec &= ok
        valid &= ("watertight=True" in out) and (" FAIL  bodies" not in out) and ("FAIL  bodies" not in out)
        fails += [(f"[{n}] " if n else "") + l[6:] for l in out.splitlines() if l.startswith("FAIL")]
    for fn in c.get("extra", []):
        try:
            ok, msg = fn(paths if c.get("files") else str(paths[None]))
        except Exception as e: ok, msg = False, f"{fn.__name__} crashed: {e!r}"
        okspec &= ok
        if not ok: fails.append(msg)
    r.update(valid=valid, spec=okspec, printable=printable, detail=" | ".join(fails)[:600]); rows.append(r)
print(f"{'case':16}{'T':>2} {'deliv':>5} {'valid':>5} {'spec':>5} {'print':>5} {'att':>4}  detail")
f = lambda v: "Y" if v else "n"
for r in rows: print(f"{r['id']:16}{r['tier']:>2} {f(r['delivered']):>5} {f(r.get('valid')):>5} {f(r.get('spec')):>5} {f(r.get('printable')):>5} {str(r['attempts']):>4}  {r.get('detail','')}")
n = len(rows)
print(f"\nfunnel: delivered {sum(r['delivered'] for r in rows)}/{n}, valid {sum(bool(r.get('valid')) for r in rows)}/{n}, spec-pass {sum(bool(r.get('spec')) for r in rows)}/{n}, printable {sum(bool(r.get('printable')) for r in rows)}/{n}")
json.dump(rows, open(run / "grades.json", "w"), indent=1, default=str)
