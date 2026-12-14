# CAD, VTK & Typst SVG Technical Pitfalls

Reference notes distilled from production `cad-techpack` builds.

---

## 1. CadQuery & OpenCASCADE (`OCP`)

- **Filleting in CadQuery 2.8+:** Avoid `rect().vertices().fillet(r)` on older workplane chains; extrude first and apply `.edges("|Z").fillet(r)` (or use `cq.Sketch().rect(w, h).vertices().fillet(r)`).
- **Z-Reflection of KiCad `.step` Models:** KiCad exports `+Z` upward from `F.Cu`, whereas front-down enclosures often define `Z = 0` at the front bezel with `+Z` toward the rear. Use `OCP.BRepBuilderAPI.BRepBuilderAPI_GTransform(shape.wrapped, gp_GTrsf(gp_Mat(1,0,0, 0,1,0, 0,0,-1), gp_XYZ(-kx0, ky0, z_pcb_back)), True)` to reflect & translate without tessellating B-Rep topology.
- **Sectioning Performance with WRL-Derived STEP Solids:** Imported KiCad `.step` files with many VRML-derived pin headers/sockets can stall OCP half-space boolean cuts. Build clean parametric B-Rep proxy solids for the PCB + key modules in `build_drawings.py`, and use a bounding-box early-out in `extract_cut_face_svg_paths` before running `BRepAlgoAPI_Cut` on shapes that do not cross the cutting plane.

## 2. VTK Offscreen Shaded Isometric Renders

- **Left-Handed Datum Correction:** If the enclosure datum uses `(+X right, +Y up, +Z into page)`, negate `Z -> -Z` on STL vertices and flip triangle winding (`faces[:, [0, 2, 1]]`) before passing polydata to VTK so front/top/left orientations match 3rd-angle orthographic projections.
- **Translucent Acrylic Without Edge Artifacts:** Do **not** enable `SetUseDepthPeeling(1)` when rendering opaque PCB/chassis actors behind thin translucent acrylic (`opacity ~ 0.18`), as depth peeling can cause green bleed-through or edge seams. Instead, add opaque actors first, translucent acrylic actors last (painter's order), and enable `SetMultiSamples(8)` with smooth shading + subtle specular highlights.

## 3. Typst & ISO 128 SVG Compilation

- **Windows Drive Letters in `.typ`:** `typst.compile()` rejects absolute Windows paths in `#image("C:/...")` with `TypstError: path contains invalid component "C:"`. Always write `.typ` next to the `.svg` files and reference images by relative path (`#image("sheet1_assembly.svg", width: 100%, height: 100%)`).
- **SVG Layer Z-Order Occlusion:** Opaque rectangles (`fill="#ffffff"`) placed on top layers (like `annotations`) will hide everything drawn on earlier layers (`hatches`, `visible`, `dims`). Put opaque backgrounds strictly on `background` and use `fill="none"` for border overlays on `annotations`.
- **Preventing Leader / Text Crossings:** When a leader points toward the right (`px > kx`), set `text_side="left"` so the text extends left from `kx` and the diagonal line exits cleanly from the right elbow without crossing the label or subtext.
- **Detail Cutaway Callout Precision:** Auto-centered detail projections shift the model origin `(0, 0, 0)` to `(x0, y0)`. Always project 3D feature coordinates through the same orthographic projection matrix using the returned `(x0, y0)` so `dot_tip` callouts land squarely on the intended bore, flange, or web.
