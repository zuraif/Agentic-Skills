# Agentic Skills

Reusable, cross-platform engineering skills for AI coding agents (`SKILL.md` + `scripts/` + `references/` + `examples/`).

## Available Skills

| Skill | Purpose | Outputs | Entry |
| :--- | :--- | :--- | :--- |
| **`pcbmaker`** | End-to-end KiCad 8+ PCB engineering & verification | `.kicad_sch`, `.kicad_pcb`, Gerbers, drills, `.step`, `.pos` | [`pcbmaker/SKILL.md`](./pcbmaker/SKILL.md) |
| **`cad-techpack`** | Deterministic Code-as-CAD & ISO 128 technical drawings | Watertight `.step`/`.stl`, kerf `.dxf`, A3 `.svg`/PDF + 200 DPI PNGs | [`cad-techpack/SKILL.md`](./cad-techpack/SKILL.md) |

---

## Installation

Copy or symlink the skill folders into your agent harness's skills directory:

- **Antigravity / Gemini (`.gemini/skills/` or `~/.gemini/config/skills/`):**
  ```bash
  git clone <repo-url> ~/.gemini/config/skills/Agentic-Skills
  # or copy individual skill directories into .gemini/skills/
  cp -r pcbmaker cad-techpack .gemini/skills/
  ```
- **Claude Code (`.claude/skills/`):**
  ```bash
  cp -r pcbmaker cad-techpack ~/.claude/skills/
  ```
- **Cursor (`.cursor/skills/`):**
  ```bash
  cp -r pcbmaker cad-techpack ~/.cursor/skills/
  ```

---

## Quick Start & Verification

### 1. `pcbmaker`
Check KiCad locks, running processes, and auto-discovered tooling (`kicad-cli`, KiCad's bundled Python `pcbnew`, `java`, `freerouting*.jar`):
```bash
python pcbmaker/scripts/preflight.py --project-dir pcbmaker/examples/minimal_board
```
Inspect the minimal fixture footprint using KiCad's bundled Python (`kicad_python` from `preflight.py`):
```bash
<kicad_python> pcbmaker/scripts/inspect_footprints.py pcbmaker/examples/minimal_board Custom:MinimalPad_1x02
```

### 2. `cad-techpack`
Install Python dependencies (`cadquery`, `trimesh`, `ezdxf`, `typst`, `pypdfium2`, `vtk`, `numpy`):
```bash
pip install -r cad-techpack/requirements.txt
python cad-techpack/scripts/preflight.py
```
Use [`cad-techpack/examples/minimal_bracket/params.json`](./cad-techpack/examples/minimal_bracket/params.json) as a single-part L-bracket Single Source of Truth fixture to smoke-test B-Rep generation and ISO 128 SVG drafting (`python cad-techpack/scripts/check_svg.py --svg <sheet.svg>`).
