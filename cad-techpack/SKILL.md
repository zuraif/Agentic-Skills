---
name: cad-techpack
description: >-
  Deterministic Code-as-CAD + ISO 128 / ISO 2768-m Vector Engineering Drawing
  pipeline. Use whenever the user wants parametric 3D B-Rep CAD (.step/.stl),
  kerf-compensated laser-cutting DXFs, shaded VTK isometric renders, or a
  multi-sheet A3 ISO technical drawing PDF package (orthographic multi-view,
  hatched B-Rep cross-sections, exploded isometric + BOM + IQC sign-off). Do NOT
  use for general CAD/GD&T Q&A, organic or sculptural mesh modeling (e.g., Blender),
  or single-formula tolerance lookups.
---

# CAD-TECHPACK — Code-as-CAD & ISO 128 Technical Drawing Workflow

High-signal runbook for building deterministic, manufacturing-ready 3D CAD, laser-cut DXFs, and multi-sheet ISO 128 vector PDF drawing packages driven by a single `params.json` Single Source of Truth.

---

## Phase 0 — Repository Audit & Single Source of Truth (`params.json`)

Before generating any 3D CAD or drawings, run `python scripts/preflight.py` to verify Python packages and external binaries. Never invent, guess, or hardcode dimensions, hole coordinates, port cutouts, or tolerances:
1. **Audit Existing Sources:** Inspect all existing project CAD/PCB/spec files (`.kicad_pcb`, `.step`, `.stl`, `.dxf`, `.scad`, `*.json`, `README.md`, `MECHANICAL_SPEC.md`, `HARDWARE_DESIGN.md`).
2. **Programmatic Extraction:** Extract bounding boxes, wall thicknesses, corner radii, hole coordinates, port profiles, Z-stackups, and PCB component placements programmatically.
3. **Reconcile & Lock:** Write all verified geometry into `params.json` with `_source` citations for every parameter. If revisions conflict or required manufacturing tolerances (kerf, drop-in clearance, wall minimum) are missing, **stop and confirm** with the user before generating exports.
4. **Datum Discipline:** Define one explicit Datum Origin `(0.00, 0.00, 0.00)` (e.g., PCB bottom-left projected onto front exterior bezel face `Z = 0.00`, `+Z` toward rear) and reference all CAD, DXF, and drawing dimensions from it.

---

## Phase 1 — Parametric B-Rep 3D CAD (`CadQuery` + `trimesh`)

Build true watertight B-Rep solids first, then derive meshes and projections from them:
1. **Single Valid Solid Construction:**
   - Construct walls, corner bosses, and tangent corner webs as fused B-Rep solids (`zero` air gaps, `zero` non-manifold edges).
   - Model perimeter cutouts (connector ports, switch apertures, mounting slots) as true orthogonal rounded-slot extrusions—never Z-sliced stair-stepping.
   - Use `edges("|Z").fillet(r)` (or `sketch().rect().vertices().fillet(r)`) cleanly in CadQuery 2.8+.
   - When aligning a KiCad `.step` PCB whose `+Z` points opposite to the enclosure datum, apply `OCP.BRepBuilderAPI.BRepBuilderAPI_GTransform` with a `Z -> -Z` reflection matrix rather than tessellating.
2. **Mandatory Manifold & Bounds Gate:**
   - Assert `0` open edges, `0` non-manifold edges, positive watertight volume (`brep_volume ≈ stl_volume`), and exact bounding-box extents matching `params.json` within `0.01 mm`.
   - Export individual `.step` + high-res `.stl` files plus a colored assembly `.step`.

---

## Phase 2 — Kerf-Compensated Laser DXFs (`ezdxf`) *(Conditional)*

*Run only when the assembly includes flat laser- or waterjet-cut plates:*

1. **R12 Metric Profiles:** Export AutoCAD R12 DXFs separated into `CUT` and `ENGRAVE_ALIGN` layers.
2. **Kerf Compensation:** Apply radial kerf (`±kerf/2`, e.g. `±0.075 mm` for `0.15 mm` beam width): expand outer plate dimensions by `+kerf/2` (`+kerf` total width/height) and shrink internal hole radii by `-kerf/2` (`-kerf` diameter).
3. **Verify:** Parse back the saved `.dxf` and assert exact outer bounding box and `CUT` / `ENGRAVE_ALIGN` entity counts.

---

## Phase 3 — Pure Vector ISO 128 Drawing Package (`SVG` + `Typst` + `VTK`)

Never use Matplotlib or low-resolution raster plots for engineering linework. Generate pure `.svg` sheets using [svg_iso.py](./scripts/svg_iso.py) (`OCP.HLRBRep_Algo` exact hidden-line removal + B-Rep cut-face hatching) and compile to PDF with `typst`:

1. **ISO 128 Drafting Standards:**
   - **Line Weights:** Visible outlines `0.50 mm` (`#000000`), thin visible details `0.32 mm`, hidden dashed edges `0.25 mm` (`#444444`), dimension/extension/leader/hatch lines `0.18 mm`, dash-dot centerlines `0.18 mm`, cutting-plane ends `0.70 mm`.
   - **Title Block & Frame:** A3 landscape (`420 × 297 mm`), alphanumeric zone border (`1–6`, `A–D`), 3rd-angle projection symbol, `ISO 2768-m` tolerance block, scale, material, and sheet numbering (`1 OF N`).
2. **Multi-Sheet Composition:**
   - Include aligned 3rd-angle orthographic elevations dimensioned from the datum, shaded 3D isometric VTK renders, B-Rep half-space cross-sections with distinct material hatch patterns, exploded isometric views with numbered leader balloons (`①`..`N`), auto-centered Detail views (`proj_pt`), BOM, and IQC sign-off tables as required by the assembly.
   - For a concrete 3-sheet layered electronics enclosure layout (`chassis, acrylic, PCB, brass, steel, magnets, keycaps`), see [enclosure_3sheet_template.md](./references/enclosure_3sheet_template.md).

---

## Phase 4 — Typst Compilation & Mandatory Visual QA Gate

Before declaring any drawing package complete:
1. **Compile PDF:** Run `typst.compile(..., font_paths=[...])` (using relative `#image("...")` paths from the `.typ` file).
2. **Render 200 DPI PNGs:** Convert every PDF page to `200 DPI` PNGs using `pypdfium2` (or `pdftoppm`).
3. **Visual Inspection Loop (Primary Gate):** Read **every** rendered PNG and verify:
   - **Zero overlapping** text labels, dimension lines, leaders, or balloons.
   - **Zero clipped** titles, zone borders, or overflowing table cells.
   - **Clean leader routing:** Orient `dim_leader(..., text_side=...)` so the diagonal leader leaves the outer shelf tip away from the text, and place crisp white backdrops behind labels sitting over hatched areas.
   - **Exact cutaway targets:** Compute Detail view leader endpoints using the exact `(x0, y0)` returned by auto-centering rather than guessed screen coordinates.
   Fix any visual defect in SVG layout, re-run the full build, and re-inspect until all sheets pass cleanly.
4. **Programmatic SVG Fallback (Non-Vision Agents):** If running in a text-only CLI without image inspection, run `python scripts/check_svg.py --svg <sheet.svg>` on every generated SVG to catch out-of-bounds or overlapping text labels before compiling.

---

## Bundled Helpers & References

- Dependency & binary preflight checker: [preflight.py](./scripts/preflight.py)
  - `python scripts/preflight.py [--require-all]`
- Programmatic SVG bounds & label-overlap sanity checker: [check_svg.py](./scripts/check_svg.py)
  - `python scripts/check_svg.py --svg <sheet.svg> [--width 420] [--height 297] [--strict-frame]`
- Reusable ISO 128 SVG drafting, `HLRBRep_Algo` projector, and B-Rep cut-face hatcher: [svg_iso.py](./scripts/svg_iso.py)
  - Library module imported by drawing scripts: `from scripts.svg_iso import SvgCanvas, draw_a3_iso_frame, render_hlr_view`
- Technical pitfalls (CadQuery B-Rep/GTransform, VTK handedness/alpha, Typst SVG occlusion): [cad_and_typst_pitfalls.md](./references/cad_and_typst_pitfalls.md)
- Example 3-sheet electronics enclosure drawing blueprint: [enclosure_3sheet_template.md](./references/enclosure_3sheet_template.md)
