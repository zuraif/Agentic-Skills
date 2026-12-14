---
name: pcbmaker
description: >-
  End-to-end KiCad PCB engineering runbook and verification workflow. Use whenever
  the user wants to design, modify, convert, lay out, route, review, audit, or
  export any PCB (schematics, custom KiCad symbols/footprints, FreeRouting autorouting,
  GND copper pours, ERC/DRC/parity verification, Gerbers, drills, STEP 3D models,
  or Onshape mechanical specs). Do NOT use for general electronics theory,
  component selection Q&A without a board project, SPICE simulation, or non-KiCad
  EDA tools (Altium, Eagle, EasyEDA).
---

# PCBMAKER — End-to-End KiCad PCB Engineering Workflow

High-signal runbook for building fabrication-ready, zero-DRC-error 2-layer+ PCBs in KiCad 8+ with verified mechanical alignment, RF/power integrity, automated routing, and CAD/fab exports.

---

## Phase 0 — Environment & Lock Pre-Flight

Before generating or editing any schematic or PCB:
1. **Run Cross-Platform Preflight:** Execute `python scripts/preflight.py --project-dir <path>` to check for `~*.lck` files, active `kicad`/`pcbnew`/`eeschema` processes, and auto-discover `kicad-cli`, KiCad's bundled Python (`pcbnew`), `java`, `freerouting*.jar`, and standard footprint libraries. Never overwrite `.kicad_sch` / `.kicad_pcb` while an editor window holds an open lock.
2. **Clarify Ambiguous Specs First:** If board outline/mechanical envelope, layer count, THT vs. SMD constraints, power architecture, or connector pinouts are unspecified, ask concise multiple-choice questions before building.

---

## Phase 1 — Electrical & Architecture Audit (Pre-Schematic)

Catch fatal hardware bugs before placing a single symbol:
1. **Power Budget & Dropout:** Check worst-case load transients against regulator dropout and thermal limits; verify input voltage range across all operating modes.
2. **Back-Feed & Rail Isolation:** Protect against reverse current between external power (e.g., USB) and battery/auxiliary rails, keep protected battery negative nodes isolated from system `GND` where required by BMS ICs, and place power switches on protected rails.
3. **Boot Strapping & I/O Protection:** Audit every assigned pin against MCU boot strapping rules, input-only/ADC constraints, and shared buses. Drive inductive, capacitive, or high-current loads through dedicated transistor/MOSFET stages rather than raw GPIOs.
4. **Decoupling Placement:** Group bulk + high-frequency ceramic decoupling capacitors physically adjacent to power pins, and add `RC` filtering close to analog/divider ADC pins.

> For specific LiPo/LDO (`AMS1117-3.3`, `TP4056 + DW01A`, `1N5819`), `ESP32` strapping, `BC547` piezo driver, and RF antenna/GPS patch recipes, see [battery_rf_patterns.md](./references/battery_rf_patterns.md).

---

## Phase 2 — Libraries & Footprint Origin Discipline

Never assume a footprint's `(0, 0)` origin equals its geometric body center:
1. **Inspect Stock Origins First:** Run [inspect_footprints.py](./scripts/inspect_footprints.py) against all standard and custom `.kicad_mod` files before placing parts. Standard KiCad THT parts (`SW_PUSH_6mm`, `PinHeader_*`, `LED_D*`, `R_Axial_*`, `D_DO-41_*`, `Buzzer_*`, `JST_PH_*`, `CP_Radial_*`, `C_Disc_*`, `TO-92_*`) almost always place **Pin 1 at `(0, 0)`**, NOT center.
2. **Apply Exact Coordinate Transforms:**
   - Mechanical specs normally use `Board Bottom-Left (0, 0)` (`+X` Right, `+Y` Up). KiCad sheets use `+X` Right, **`+Y` Down**:
     `X_kicad = OX + X_BL` and `Y_kicad = OY + (H - Y_BL)`.
   - Offset every Pin-1-origin footprint so its **pin midpoint / body center** lands on the exact target `(X_BL, Y_BL)`, and write Python `assert` checks verifying final world `(X_BL, Y_BL)` positions of critical pins after placement.
3. **Back-Side (`B.Cu`) Transforms:** Always call `board.Add(fp)` → `fp.SetPosition(pos)` → `fp.SetOrientationDegrees(rot)` → `fp.Flip(pos, True)`. Always pass `True` (`aFlipLeftRight = True`); `False` flips upside down vertically.
4. **3D VRML Parity:** `.kicad_mod` uses `+Y` Down while VRML `.wrl` uses `+Y` Up (`y_vrml = -y_pad`). Orient `1×N` horizontal PinSocket VRML models with `(rotate (xyz 0 0 -90))` anchored at Pin 1.
5. **THT Z-Collisions & Cavity Courtyards:**
   - Check `F.Cu` flat glass/patch parts against protruding `B.Cu` THT solder pins on the opposite face.
   - For socketed daughter modules (`ESP32-DevKitC`, shields) with low-profile passives inside their center cavity, draw `F.CrtYd` **only around the two female header rows** and keep the full module outline on `F.Fab`.
   - Keep `SilkS` clear of `Edge.Cuts`, NPTH drills, solder pads, and text `< 0.80 mm` height.

---

## Phase 3 — Outline, RF Keep-Outs & Counterpoise

1. **Board Outline (`Edge.Cuts`):** Construct closed tangent loops of `SHAPE_T_SEGMENT` and `SHAPE_T_ARC` (`0.05 mm` width) with identical shared endpoints for corner fillets and milled cable/coax notches.
2. **Antenna & High-Speed Keep-Outs (`rule_area`):**
   - For PCB/chip/monopole antennas, block copper pour, tracks, and vias on **all copper layers** (`SetDoNotAllowPads(False)`, `SetDoNotAllowFootprints(False)`).
   - For patch antennas or sensitive RF sub-blocks requiring a ground counterpoise, allow solid `GND` pour (`SetDoNotAllowCopperPour(False)`) while blocking noisy signal tracks and vias (`SetDoNotAllowTracks(True)`, `SetDoNotAllowVias(True)`). See [battery_rf_patterns.md](./references/battery_rf_patterns.md) for Wi-Fi/LoRa/GPS details.

---

## Phase 4 — Netclasses, Routing & Ground Pours

1. **Enforce Netclasses Early:** Define explicit trace widths & clearances in `.kicad_pro` AND when patching the exported Specctra `.dsn`:
   - High-current battery/power buses: `0.60–0.80 mm`
   - Regulated `3V3` rails & routed `GND`: `0.50–0.60 mm`
   - Signals: `0.25–0.30 mm` (`0.20 mm` clearance, `Ø0.30 / 0.60 mm` vias)
2. **Autoroute + Pour + Stitch:** Run [patch_dsn_and_route.py](./scripts/patch_dsn_and_route.py) (or read [kicad_pcbnew_pitfalls.md](./references/kicad_pcbnew_pitfalls.md) before modifying `.dsn` by hand):
   - Patches **only** the `(class kicad_default ...)` section (never global string replacement).
   - Executes FreeRouting headless (`--gui.enabled=false`).
   - Adds `F.Cu` and `B.Cu` `GND` copper pours (`ZONE_CONNECTION_THERMAL`).
   - Adds `>= 20` `GND` stitching vias only at coordinates verified clear of pads, tracks, keep-outs, and edges, then runs `ZONE_FILLER(board).Fill(board.Zones())`.

---

## Phase 5 — Verification Gate & Manufacturing Exports

Never declare a PCB done until [audit_pcb.py](./scripts/audit_pcb.py) (or equivalent `kicad-cli` commands) exits `0`:
1. **Schematic ERC:** `kicad-cli sch erc --exit-code-violations` → `0` errors, `0` warnings.
2. **PCB DRC + Schematic Parity:** `kicad-cli pcb drc --schematic-parity --exit-code-violations` → `0` violations, `0` unconnected items, `0` parity issues, `0` footprint errors.
3. **STEP + Gerbers + `.pos`:** Export `exports/<board>.step` (`--subst-models --force`), `exports/gerbers/` (`gerbers` + `drill`), and `.pos` (`--units mm`), then update project `HARDWARE_DESIGN.md` and `MECHANICAL_SPEC.md` from actual exported coordinates.

---

## Bundled Helpers & References

- Cross-platform lock, process & toolchain preflight: [preflight.py](./scripts/preflight.py)
  - `python scripts/preflight.py --project-dir <path> [--require-routing]`
- Footprint origin & bounding-box inspector: [inspect_footprints.py](./scripts/inspect_footprints.py)
  - `<kicad_python> scripts/inspect_footprints.py [custom_pretty_dir] Lib:FootprintName ...`
- FreeRouting + GND pour + collision-free stitching script: [patch_dsn_and_route.py](./scripts/patch_dsn_and_route.py)
  - `<kicad_python> scripts/patch_dsn_and_route.py --pcb <board.kicad_pcb> [--config route_cfg.json] [--jar <freerouting.jar>] [--passes 30] [--vias 24]`
- Automated ERC/DRC/net-width/export verifier: [audit_pcb.py](./scripts/audit_pcb.py)
  - `<kicad_python> scripts/audit_pcb.py --sch <board.kicad_sch> --pcb <board.kicad_pcb> [--cli <kicad-cli>] [--export-dir <exports>] [--step-name board.step]`
- Technical pitfall guide (pcbnew API, `.dsn` grammar, VRML offsets, coordinate math): [kicad_pcbnew_pitfalls.md](./references/kicad_pcbnew_pitfalls.md)
- Battery, power, MCU strapping & RF layout patterns: [battery_rf_patterns.md](./references/battery_rf_patterns.md)
