---
name: pcbmaker
description: >-
  End-to-end KiCad PCB engineering runbook and verification workflow. Use whenever
  the user wants to design, modify, convert, lay out, route, review, audit, or
  export any PCB (schematics, custom KiCad symbols/footprints, FreeRouting autorouting,
  GND copper pours, ERC/DRC/parity verification, Gerbers, drills, STEP 3D models,
  or Onshape mechanical specs).
---

# PCBMAKER — End-to-End KiCad PCB Engineering Workflow

High-signal runbook for building fabrication-ready, zero-DRC-error 2-layer+ PCBs in KiCad 8+ with verified mechanical alignment, RF/power integrity, automated routing, and CAD/fab exports.

---

## Phase 0 — Environment & Lock Pre-Flight

Before generating or editing any schematic or PCB:
1. **Check Open KiCad Locks:** Run `Get-Process -Name kicad,pcbnew,eeschema -ErrorAction SilentlyContinue` and check for `~*.lck` files in the KiCad directory. Never overwrite `.kicad_sch` / `.kicad_pcb` while an editor window holds an open lock.
2. **Locate Tooling:** Discover `kicad-cli`, KiCad's bundled Python (`.../KiCad/<ver>/bin/python.exe` which includes `pcbnew`), `java`, and `freerouting-*.jar`.
3. **Clarify Ambiguous Specs First:** If enclosure envelope, DevKit pitch (`22.86 mm` vs `25.40 mm`), THT vs SMD passives, connector types, battery chemistry, or GPIO assignments are unspecified, ask concise multiple-choice questions before building.

---

## Phase 1 — Electrical & Architecture Audit (Pre-Schematic)

Catch fatal hardware bugs before placing a single symbol:
1. **Power Budget & Dropout:** Check worst-case load transients (RF `+20 dBm` TX, motors, GPS lock) against regulator dropout. Never feed a standard `AMS1117-3.3` (`~1.1 V` dropout) directly from a `3.7 V` LiPo (`3.0–4.2 V`) without either a boost/buck-boost stage or an LDO swap (`≤ 250 mV` dropout).
2. **Back-Feed & BMS Isolation:**
   - Isolate MCU USB `5 V` from battery rails with a series Schottky diode (`1N5819`) + optional shunt jumper (`JP`) for bench-safe vs field-efficiency mode.
   - When using TP4056 + DW01A protection modules, **keep `B-` (`/BATT_NEG`) strictly isolated from `GND` (`OUT-`)** so low-side over-discharge MOSFETs remain active.
   - Use keyed connectors (`JST-PH`) for batteries and an accessible power slide/toggle switch on the protected `OUT+` rail.
3. **Strapping Pins & I/O Protection:**
   - Audit every assigned pin against MCU boot strapping rules (e.g., ESP32 `GPIO 0, 2, 12, 15`), input-only ADC pins (`GPIO 34–39`), and shared buses.
   - Drive inductive/capacitive/high-current loads (piezo buzzers, relays) through an NPN/MOSFET driver (`BC547` + base resistor + parallel bleed resistor for passive piezos) rather than directly from `3.3 V` GPIOs.
4. **Decoupling Placement:** Group bulk electrolytic (`100–220 µF`) + high-frequency ceramic (`100 nF`) caps physically adjacent to RF/MCU power pins, and add an `RC` filter (`100 nF`) close to voltage-divider ADC pins.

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
2. **Antenna Keep-Outs (`rule_area`):**
   - **PCB/Chip/Monopole Antennas (Wi-Fi/BLE/LoRa):** Block copper pour, tracks, and vias on **all copper layers** (`SetDoNotAllowPads(False)`, `SetDoNotAllowFootprints(False)`).
   - **Ceramic GPS Patch Antennas:** Pour a **solid, unbroken `GND` counterpoise** on `B.Cu` beneath the patch, while creating a `rule_area` with `SetDoNotAllowCopperPour(False)` and `SetDoNotAllowTracks(True)` / `SetDoNotAllowVias(True)` so no noisy SPI/I2C/PWM traces pass underneath.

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

## Deep Reference & Helpers

- Technical pitfall guide (pcbnew API, `.dsn` grammar, VRML offsets, coordinate math): [kicad_pcbnew_pitfalls.md](./references/kicad_pcbnew_pitfalls.md)
- Footprint origin & bounding-box inspector: [inspect_footprints.py](./scripts/inspect_footprints.py)
- FreeRouting + GND pour + collision-free stitching script: [patch_dsn_and_route.py](./scripts/patch_dsn_and_route.py)
- Automated ERC/DRC/net-width/export verifier: [audit_pcb.py](./scripts/audit_pcb.py)
