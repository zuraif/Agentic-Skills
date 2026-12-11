# KiCad 8 `pcbnew` & Automation Pitfalls Reference

Battle-tested rules discovered while automating KiCad 8 (`pcbnew` + `kicad-cli` + FreeRouting) schematics, footprints, routing, and 3D exports.

---

## 1. Coordinate Conversion (`Board BL` ↔ `KiCad PCB` ↔ `.pos`)

- **KiCad PCB sheet:** `+X` Right, **`+Y` Down**. Place top-left corner at `(OX, OY)` (e.g., `(100.0, 50.0)`).
- **Mechanical `Board BL (0, 0)`:** `+X` Right, **`+Y` Up**. For board size `(W, H)`:
  - `X_kicad = OX + X_BL`
  - `Y_kicad = OY + (H - Y_BL)`
- **Drill/Place `.pos` (when `useauxorigin` is `no`):**
  - `X_pos = X_kicad`
  - `Y_pos = -Y_kicad`

---

## 2. `pcbnew` Placement, Rotation & Back-Side Flip Order

1. **Add Before Transforming:** Always call `board.Add(fp)` **before** setting transforms or flipping; flipping an unattached footprint can lose layer/pad transform state.
2. **Set Rotation Before Flip:** Call `fp.SetPosition(pos)` → `fp.SetOrientationDegrees(rot)` → `fp.Flip(pos, True)`.
3. **Flip Horizontal vs Vertical:** `fp.Flip(pos, True)` mirrors across the vertical axis `X = pos.x` (so `(dx, dy)` relative to `pos` becomes `(-dx, dy)` — true `B.Cu` X-mirror). Passing `False` flips vertically (`(dx, -dy)`), placing bottom-layer modules upside down!
4. **KiCad Rotation Sign (`F.Cu`):** Because `+Y` points Down, positive `rot` rotates CCW on screen:
   - `+90°` maps `(+X, 0) → (0, -X)` (Up / `+Y_BL`).
   - `270°` (`-90°`) maps `(+X, 0) → (0, +X)` (Down / `-Y_BL`).
5. **Stock THT Origins:** Standard KiCad footprints (`SW_PUSH_6mm`, `PinHeader_1x02`, `LED_D5.0mm`, `Buzzer_*`, `R_Axial_*`, `D_DO-41_*`, `JST_PH_*`, `CP_Radial_*`, `C_Disc_*`, `TO-92_*`) anchor `(0, 0)` at **Pin 1**, not the body center. Offset `SetPosition` so pin midpoints or bodies align with target coordinates, then `assert` actual pad coordinates via `pad.GetPosition()`.

---

## 3. Custom Footprint (`.kicad_mod`) & Symbol (`.kicad_sym`) Rules

- **3D VRML Y-Sign:** In `.kicad_mod`, `+Y` is Down; in KiCad's `.wrl` 3D shapes, `+Y` is Up. Therefore `(offset (xyz x_mm y_vrml 0))` uses **`y_vrml = -y_pad`**.
- **`1×N` Horizontal Female PinSockets:** `PinSocket_1x04_P2.54mm_Vertical.wrl` steps pins along `-Y` from `(0,0)` by default. Rotate `(rotate (xyz 0 0 -90))` anchored at Pin 1 (`x_min, -y_pad`) so pins step `+X` cleanly onto horizontal pads.
- **Socket Cavity Components:** For elevated headers (`ESP32-DevKitC`, Uno shields) where passives sit inside the center Z-cavity underneath the module, define `F.CrtYd` rectangles around the **header strips only**, leaving the center open on `F.CrtYd` (keep the overall module outline on `F.Fab`).
- **Silkscreen Edge/Drill Clearance:** Keep `SilkS` outlines inset from `Edge.Cuts`, NPTH drills, and pads (`>= 0.80 mm` text height); keep physical PCB boundaries on `F.Fab` / `B.Fab`.
- **PCB Outline Arcs:** Build closed `Edge.Cuts` contours from tangent `pcbnew.PCB_SHAPE` segments (`SHAPE_T_SEGMENT` & `SHAPE_T_ARC` via `SetArcGeometry(start, mid, end)`, `0.05 mm` stroke) with exact shared endpoint coordinates.

---

## 4. RF Keep-Outs (`rule_area`) & Specctra `.dsn` Patching

- **`rule_area` Pad Flag:** Set `zone.SetDoNotAllowPads(False)` and `zone.SetDoNotAllowFootprints(False)` whenever mounting pads or connector pads sit near an antenna keep-out; set `SetDoNotAllowCopperPour(True)` (for antenna clearance) OR `False` (for solid `GND` counterpoise under a ceramic GPS patch while blocking tracks & vias).
- **Never Global-Replace `.dsn` Nets:** KiCad's `ExportSpecctraDSN` writes `(network (net "<name>" ...))` before `(class kicad_default ...)`. Always locate and rewrite **only** the `(class kicad_default ... (circuit ...))` block inside `(network ...)`.
- **Class Units:** Check `(resolution um 10)` / `(unit um)` at the top of `.dsn` — width `800` = `0.80 mm`, `600` = `0.60 mm`, `250` = `0.25 mm`, `200` = `0.20 mm` clearance.
- **Power Routing Feasibility:** Verify pad spacing before demanding ultra-wide traces between dense `2.54 mm` pins (`1.70 mm` pads leave only `0.84 mm` gap — a `0.80 mm` trace cannot squeeze between two adjacent pins, it must exit perpendicularly into open channel space).

---

## 5. FreeRouting Headless CLI

```powershell
java -jar freerouting-2.6.0.jar -de input.dsn -do output.ses --router.autorouter.max_passes=30 --gui.enabled=false
```

Always check that `.ses` exists and run `pcbnew.ImportSpecctraSES(board, ses_path)`, add `F.Cu` & `B.Cu` `GND` zones, place collision-checked stitching vias, call `pcbnew.ZONE_FILLER(board).Fill(board.Zones())`, and verify via `kicad-cli pcb drc --schematic-parity --exit-code-violations`.
