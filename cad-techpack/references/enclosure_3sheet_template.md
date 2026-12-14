# 3-Sheet Electronics Enclosure Drawing Template

Example 3-sheet A3 ISO 128 drawing package blueprint for a layered electronics enclosure assembly (chassis, acrylic, PCB, brass, steel, magnets, keycaps).

---

## Sheet 1 — Master Assembly & Multi-View

- **Left side:** Aligned 3rd-angle orthographic elevations (`Front`, `Top`, `Bottom`, `Left`, `Right`) dimensioned from datum `(0, 0)`.
- **Right side:** High-contrast shaded 3D isometric VTK assembly render + General Manufacturing Notes + Title Block.

---

## Sheet 2 — Cross-Sectional Mechanical Stackup

- **Top:** `Section A-A` and `Section B-B` sliced via B-Rep half-space booleans with distinct 45°/135°/cross-hatch patterns per material (`chassis`, `acrylic`, `PCB`, `brass`, `steel`, `magnets`, `keycaps`).
- **Bottom-left:** Aligned `XY` Plan View with labeled cutting planes (`A–A`, `B–B`, `C–C`).
- **Middle-right:** Longitudinal `Section C-C` + Material Hatch Legend.

---

## Sheet 3 — Exploded Isometric, Cutaways & BOM

- **Exploded Isometric:** Monochrome exploded isometric along dash-dot axes with numbered leader balloons (`①`..`N`).
- **Detail Views:** Auto-centered local cutaway detail views (`Detail A`, `Detail B`) with exact projected callout targets (`proj_pt`).
- **Tables:** Structured BOM table + First Article / Incoming QC (`IQC`) sign-off table.
