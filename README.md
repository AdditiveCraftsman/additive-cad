# additive-cad

[![tests](https://github.com/AdditiveCraftsman/additive-cad/actions/workflows/tests.yml/badge.svg)](https://github.com/AdditiveCraftsman/additive-cad/actions/workflows/tests.yml)

Design functional FDM parts from a plain-language request. This skill for **Codex and Claude** builds parametric models with [build123d](https://github.com/gumyr/build123d), exports STL and STEP files, and checks the exported mesh against the requested dimensions.

![CAD render of a clearance ladder with seven labelled holes and its matching peg](docs/images/clearance_ladder.webp)

**Which hole gives a sliding fit?** The holes increase from 6.0 to 6.6 mm in 0.1 mm steps. Each label gives the nominal diametral clearance around the 6 mm peg. Print the pair on your own machine and record where the peg first slides freely. [Fit coupon protocol](additive-cad/references/fit_coupons.md)

The skill records dimensions before modelling, checks hole positions and depths after export, and reports bed fit, overhangs and wall thickness. Templates cover metric threads, snap-fit lids, heat-set insert pockets and nut traps.

## Install

### Codex

From a fresh clone, copy the complete inner `additive-cad/` folder to `~/.agents/skills/additive-cad/` for your account or `<project>/.agents/skills/additive-cad/` for one project. The destination should contain `SKILL.md`, `agents/`, `assets/`, `scripts/` and `references/` alongside `requirements.txt` and `printers.example.json`.

In a new chat, select **Additive CAD** or type `$additive-cad`. If the skill is missing, restart Codex. [Codex skill discovery](https://developers.openai.com/codex/skills/)

### Claude

- **Claude Code** — Copy the same folder to `~/.claude/skills/additive-cad/` or `<project>/.claude/skills/additive-cad/`. Invoke it with `/additive-cad`.
- **Claude app or claude.ai** — Enable code execution and upload the versioned `.skill` file from the [latest release](../../releases/latest) in Skills settings. For unreleased changes, build from the repository root with `zip -r additive-cad.skill additive-cad -x '*__pycache__*' 'additive-cad/printers.json'`. The hosted skill includes its own sandbox setup instructions.

### Local Python setup

Codex and Claude Code can use the same dedicated Python environment. Run these commands from your project directory, setting `ADDITIVE_CAD_ROOT` to the folder that contains the installed `SKILL.md`. The examples use the Codex user installation.

**Windows PowerShell**

```powershell
$env:ADDITIVE_CAD_ROOT = "$HOME/.agents/skills/additive-cad"
python -m venv .venv-cad
.\.venv-cad\Scripts\python.exe -m pip install -r "$env:ADDITIVE_CAD_ROOT/requirements.txt"
.\.venv-cad\Scripts\python.exe -m pip check
```

**macOS and Linux**

```sh
export ADDITIVE_CAD_ROOT="$HOME/.agents/skills/additive-cad"
python3 -m venv .venv-cad
.venv-cad/bin/python -m pip install -r "$ADDITIVE_CAD_ROOT/requirements.txt"
.venv-cad/bin/python -m pip check
```

Use that interpreter for each CAD command after both pip commands succeed. The examples below use POSIX syntax. In PowerShell, use `.\.venv-cad\Scripts\python.exe` and `$env:ADDITIVE_CAD_ROOT`. Set the variable again in each new shell. For a source checkout, point it at the inner `additive-cad/` directory.

## Set up your printers

Keep your printer profile outside the project. These commands create a copy of the example only if the destination is missing.

**Windows PowerShell**

```powershell
$env:ADDITIVE_CAD_PRINTERS = "$HOME/additive-cad-printers.json"
if (-not (Test-Path -LiteralPath $env:ADDITIVE_CAD_PRINTERS)) {
    Copy-Item -LiteralPath "$env:ADDITIVE_CAD_ROOT/printers.example.json" -Destination $env:ADDITIVE_CAD_PRINTERS
}
```

**macOS and Linux**

```sh
export ADDITIVE_CAD_PRINTERS="$HOME/additive-cad-printers.json"
cp -n "$ADDITIVE_CAD_ROOT/printers.example.json" "$ADDITIVE_CAD_PRINTERS"
```

Edit the copy to list your printers’ **usable** build volumes in millimetres. Set `ADDITIVE_CAD_PRINTERS` in each shell or agent process that runs the gates. Confirm the reported profile path before relying on a bed-fit result.

Without that variable, the gate uses `printers.json` in the skill folder, then falls back to the examples. This repository ignores `additive-cad/printers.json` in the source checkout. If you keep a profile in a project installation, add its path to that project's `.gitignore`, such as `.agents/skills/additive-cad/printers.json` or `.claude/skills/additive-cad/printers.json`.

## Calibrate fits (optional, needs calipers)

```
.venv-cad/bin/python -I "$ADDITIVE_CAD_ROOT/scripts/fit_coupons.py" coupons/      # STL+STEP coupons + measurements_template.csv
# print, measure, fill in the CSV
.venv-cad/bin/python -I "$ADDITIVE_CAD_ROOT/scripts/fit_calibrate.py" measurements.csv profile_myprinter_pla.json --name MyPrinter-PLA
```

Protocol and limits: [`additive-cad/references/fit_coupons.md`](additive-cad/references/fit_coupons.md). One profile per printer × material × nozzle.

## Use

Start with `$additive-cad` in Codex or `/additive-cad` in Claude Code, then describe the part and its dimensions.

> Design a mounting plate for a Raspberry Pi 3B: 3 mm thick, M2.5 standoffs 6 mm tall, four corner holes for M3 screws into the wall.

The skill writes the spec, builds, exports, runs the gates, and only then delivers the STL/STEP with a printability report.

The gate tools also work on their own, on any STL:

```
.venv-cad/bin/python -I "$ADDITIVE_CAD_ROOT/scripts/gates.py" part.stl          # exit code 0 = pass
```

## Repo layout

```
additive-cad/            the skill (this folder is what gets installed)
  SKILL.md               shared instructions for Codex and Claude
  agents/ and assets/    Codex display metadata and icon
  printers.example.json  example build volumes for a private profile
  references/            hardware dims, threads, snap-fits, spec assertions, fit coupons, 3D viewer
  scripts/               gates.py, threads.py, fit_coupons.py, fit_calibrate.py
examples/                worked examples with build scripts and gate output
docs/images/             README images
evals/                   NOT installed: hidden-spec eval ladder, grader, reference parts, regression tests
docs/audit/              engineering audit log and recorded evidence
.github/workflows/       CI: all test suites on build123d 0.11, 0.12, 0.13; builds the .skill
```

## How a part gets delivered

```mermaid
flowchart LR
    A[Plain-language request] --> B[Spec written first:<br/>size, holes, depths]
    B --> C[build123d model]
    C --> D[Export STL + STEP]
    D --> E{One body?<br/>Watertight?}
    E -- no --> C
    E -- yes --> F{assert_spec:<br/>matches the request?}
    F -- no --> C
    F -- yes --> G[Printability report:<br/>bed fit, overhangs, walls, filament]
    G --> H[Deliver files + report]
```

The spec comes from the request, never from the finished model, so the check cannot just confirm whatever was built.

### Worked example — Raspberry Pi 3B wall plate

![CAD render of the Pi wall plate with four raised board standoffs and four corner mounting holes](docs/images/pi_wall_plate.webp)

The board sits on four 6 mm standoffs with 2.7 mm bores. Four 3.4 mm holes near the plate corners accept the wall screws. Rebuild the plate to check both hole patterns against the spec. [Example files](examples/pi-wall-plate/) · [Recorded gate output](examples/pi-wall-plate/gate_report.txt)

```sh
.venv-cad/bin/python -I examples/pi-wall-plate/build.py
```

### M6 thread engagement

<picture>
  <source media="(max-width: 767px)" srcset="docs/images/m6_cutaway_mobile.webp">
  <img src="docs/images/m6_cutaway.webp" alt="M6 stud and nut cutaway with an axial section showing the 1 mm thread pitch.">
</picture>

The section pairs the nominal M6 × 1 stud with the nut coupon designed with 0.4 mm diametral clearance. The arrow spans one pitch. The screw-in regression checks right-hand insertion along a fixed phase in steps of at most 30°. Turning force and printed fit still need a bench test. [Thread geometry](additive-cad/references/threads.md)

### What the bore check catches

![Axial sections of two bores with the same gauge pin. The pin clears the left bore and intersects a thin shelf in the right bore. A magnified detail shows the overlap.](docs/images/bore_comparison.webp)

Both holes have a nominal diameter of 4.50 mm in an 8 mm plate. The 4.35 mm pin represents the smallest acceptable opening for a ±0.15 mm tolerance. On the right, a 0.20 mm thick shelf projects into the pin’s path, even though the entrance looks clear. The magnified detail shows the overlap in red. A defect entirely between sampled sections can still escape detection. [Audit findings and regression results](docs/audit/AUDIT.md)

## How it was tested

- `evals/regress.py`: executable regression checks and separately labelled API observations. It exercises the shipped examples, all twelve coupon pairs, the calibration round trip, exports, previews and geometry gates. See the version matrix in [docs/audit/AUDIT.md](docs/audit/AUDIT.md).
- `evals/`: an 8-tier ladder, from a simple plate up to thread pairs, a print-in-place hinge, swept elbows and edits to existing STEP files. Each case was run by a fresh agent that saw only the skill and the request. A separate grader then checked the result against specs written before generation. Reference solutions confirm that each spec accepts a correct part. See [`evals/README.md`](evals/README.md).

```
.venv-cad/bin/python -I evals/regress.py /tmp/reg        # exit code 1 on any failure
```

## Limits (read before trusting a part)

- The fit coupons are geometry-checked only. No printed calibration results are included yet, so measure your own.
- Individual agent runs can vary. A passing reference solution verifies the grader against that control.
- The hinge evaluation checks a 90° rigid rotation with at least 0.25 mm clearance. Printed motion still needs a physical test.
- Fit calibration only covers holes along Z. Horizontal holes sag differently.
- Hardware dimensions in `references/hardware.md` come from datasheets. Clone boards vary, so verify anything critical.

## License

MIT. build123d is Apache-2.0 and trimesh is MIT. Both are installed as dependencies; no code from either is vendored here.
