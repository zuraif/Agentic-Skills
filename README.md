# Agentic Skills

Personal collection of reusable Antigravity / AI engineering skills (`~/.gemini/config/skills/`).

## Available Skills

| Skill | Description | Path |
| :--- | :--- | :--- |
| **`pcbmaker`** | End-to-end KiCad PCB engineering runbook (electrical audit, custom footprints/symbols, `pcbnew` placement & origin checks, FreeRouting autorouting, `GND` pours & stitching vias, `kicad-cli` ERC/DRC/parity verification, STEP/Gerber/Onshape exports). | [`pcbmaker/SKILL.md`](./pcbmaker/SKILL.md) |

## Usage

Each folder under the repository root follows the standard Agent Skills layout (`SKILL.md` + optional `scripts/`, `references/`, `examples/`). Cloning or keeping this repository at `~/.gemini/config/skills/` makes every skill globally available across all projects.
