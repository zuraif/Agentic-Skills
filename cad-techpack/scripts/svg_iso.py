"""ISO 128 SVG vector drafting helpers & OCP B-Rep HLR/Section projection engine.

Provides exact millimeter-scale A3 zoned sheet borders, ISO 128 line weights,
filled 15-degree arrowheads, dimensioning primitives, 3rd-angle projection symbol,
title blocks, OCP HLRBRep_Algo exact hidden-line removal, and B-Rep cut-face
hatch polygon extraction.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from html import escape
from typing import Iterable, Sequence

import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepTools import BRepTools
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.TopAbs import TopAbs_EDGE, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Shape

# ISO 128 line weights (mm)
LW_VISIBLE = 0.50
LW_VISIBLE_THIN = 0.28
LW_HIDDEN = 0.25
LW_DIM = 0.18
LW_CENTER = 0.18
LW_BORDER_OUTER = 0.35
LW_BORDER_INNER = 0.50
LW_CUT_THICK = 0.70

FONT_STACK = "Bahnschrift, Arial, DejaVu Sans, sans-serif"


@dataclass
class SvgCanvas:
    """Pure vector SVG builder operating directly in A3 landscape millimeters (420 x 297)."""

    width_mm: float = 420.0
    height_mm: float = 297.0
    defs: list[str] = field(default_factory=list)
    layers: dict[str, list[str]] = field(
        default_factory=lambda: {
            "background": [],
            "hidden": [],
            "hatches": [],
            "visible_thin": [],
            "visible": [],
            "center": [],
            "overlay_img": [],
            "dims": [],
            "annotations": [],
            "frame": [],
        }
    )

    def add_def(self, snippet: str) -> None:
        self.defs.append(snippet)

    def add(self, layer: str, snippet: str) -> None:
        self.layers[layer].append(snippet)

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        layer: str = "dims",
        stroke: str = "#000000",
        sw: float = LW_DIM,
        dasharray: str | None = None,
        linecap: str = "round",
    ) -> None:
        da = f' stroke-dasharray="{dasharray}"' if dasharray else ""
        self.add(
            layer,
            f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" '
            f'stroke="{stroke}" stroke-width="{sw:.2f}" stroke-linecap="{linecap}"{da}/>',
        )

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        layer: str = "frame",
        stroke: str = "#000000",
        sw: float = LW_DIM,
        fill: str = "none",
        rx: float = 0.0,
        dasharray: str | None = None,
    ) -> None:
        r_attr = f' rx="{rx:.3f}" ry="{rx:.3f}"' if rx > 0 else ""
        da = f' stroke-dasharray="{dasharray}"' if dasharray else ""
        self.add(
            layer,
            f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw:.2f}"{r_attr}{da}/>',
        )

    def circle(
        self,
        cx: float,
        cy: float,
        r: float,
        *,
        layer: str = "annotations",
        stroke: str = "#000000",
        sw: float = LW_DIM,
        fill: str = "none",
        dasharray: str | None = None,
    ) -> None:
        da = f' stroke-dasharray="{dasharray}"' if dasharray else ""
        self.add(
            layer,
            f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{r:.3f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw:.2f}"{da}/>',
        )

    def path(
        self,
        d: str,
        *,
        layer: str = "visible",
        stroke: str = "#000000",
        sw: float = LW_VISIBLE,
        fill: str = "none",
        fill_rule: str | None = None,
        dasharray: str | None = None,
    ) -> None:
        fr = f' fill-rule="{fill_rule}"' if fill_rule else ""
        da = f' stroke-dasharray="{dasharray}"' if dasharray else ""
        self.add(
            layer,
            f'<path d="{d}" fill="{fill}"{fr} stroke="{stroke}" stroke-width="{sw:.2f}" '
            f'stroke-linecap="round" stroke-linejoin="round"{da}/>',
        )

    def polygon(
        self,
        pts: Sequence[tuple[float, float]],
        *,
        layer: str = "dims",
        fill: str = "#000000",
        stroke: str = "none",
        sw: float = 0.0,
    ) -> None:
        pts_str = " ".join(f"{x:.3f},{y:.3f}" for x, y in pts)
        st = f' stroke="{stroke}" stroke-width="{sw:.2f}"' if stroke != "none" else ' stroke="none"'
        self.add(layer, f'<polygon points="{pts_str}" fill="{fill}"{st}/>')

    def text(
        self,
        x: float,
        y: float,
        content: str,
        *,
        layer: str = "annotations",
        size: float = 2.8,
        anchor: str = "middle",
        weight: str = "normal",
        fill: str = "#000000",
        rotate: float = 0.0,
        baseline: str = "auto",
        halo: bool = False,
        font_family: str = FONT_STACK,
        letter_spacing: float = 0.0,
    ) -> None:
        tf = f' transform="rotate({rotate:.2f} {x:.3f} {y:.3f})"' if abs(rotate) > 1e-4 else ""
        bl = f' dominant-baseline="{baseline}"' if baseline != "auto" else ""
        ls = f' letter-spacing="{letter_spacing:.2f}"' if abs(letter_spacing) > 1e-4 else ""
        fw = f' font-weight="{weight}"' if weight != "normal" else ""
        halo_attr = (
            ' paint-order="stroke" stroke="#ffffff" stroke-width="0.90" stroke-linejoin="round"'
            if halo
            else ""
        )
        self.add(
            layer,
            f'<text x="{x:.3f}" y="{y:.3f}" font-family="{font_family}" font-size="{size:.2f}" '
            f'text-anchor="{anchor}"{fw}{bl}{ls} fill="{fill}"{halo_attr}{tf}>{escape(content)}</text>',
        )

    def to_svg(self) -> str:
        defs_block = "\n  ".join(self.defs)
        body_parts: list[str] = []
        for lname, items in self.layers.items():
            if items:
                joined = "\n    ".join(items)
                body_parts.append(f'  <g id="{lname}">\n    {joined}\n  </g>')
        body = "\n".join(body_parts)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{self.width_mm}mm" height="{self.height_mm}mm" '
            f'viewBox="0 0 {self.width_mm} {self.height_mm}">\n'
            f"  <defs>\n  {defs_block}\n  </defs>\n"
            f"{body}\n"
            f"</svg>\n"
        )

    def check_layout(self, *, strict_frame: bool = False) -> dict:
        """Run programmatic bounds and label-overlap sanity checks on the SVG."""
        from check_svg import check_svg_layout

        return check_svg_layout(
            self.to_svg(),
            width_mm=self.width_mm,
            height_mm=self.height_mm,
            strict_frame=strict_frame,
        )


def register_iso_hatch_patterns(svg: SvgCanvas) -> None:
    """Register distinct ISO 128 section hatch patterns for each physical material."""
    # 1. Chassis Midframe (PETG/PLA+): 45 deg single hatch (2.2 mm pitch)
    svg.add_def(
        '<pattern id="hatch_chassis" width="2.2" height="2.2" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">'
        '<line x1="0" y1="0" x2="0" y2="2.2" stroke="#000000" stroke-width="0.18"/>'
        "</pattern>"
    )
    # 2. Front & Rear Acrylic: 135 deg single hatch (2.6 mm pitch, lighter #222222)
    svg.add_def(
        '<pattern id="hatch_acrylic" width="2.6" height="2.6" patternTransform="rotate(135 0 0)" patternUnits="userSpaceOnUse">'
        '<line x1="0" y1="0" x2="0" y2="2.6" stroke="#222222" stroke-width="0.18"/>'
        "</pattern>"
    )
    # 3. PCB FR-4: tight 45 deg cross-hatch (1.3 mm pitch)
    svg.add_def(
        '<pattern id="hatch_pcb" width="1.3" height="1.3" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">'
        '<line x1="0" y1="0" x2="0" y2="1.3" stroke="#000000" stroke-width="0.18"/>'
        '<line x1="0" y1="0" x2="1.3" y2="0" stroke="#000000" stroke-width="0.18"/>'
        "</pattern>"
    )
    # 4. Brass Standoffs & SMA Bulkhead: paired ANSI/ISO brass double line 135 deg
    svg.add_def(
        '<pattern id="hatch_brass" width="2.4" height="2.4" patternTransform="rotate(135 0 0)" patternUnits="userSpaceOnUse">'
        '<line x1="0" y1="0" x2="0" y2="2.4" stroke="#000000" stroke-width="0.18"/>'
        '<line x1="0.7" y1="0" x2="0.7" y2="2.4" stroke="#000000" stroke-width="0.18" stroke-dasharray="1.1,0.5"/>'
        "</pattern>"
    )
    # 5. Carbon-Steel Screws & N52 Magnets: dense 30/120 deg hatch
    svg.add_def(
        '<pattern id="hatch_steel" width="1.4" height="1.4" patternTransform="rotate(30 0 0)" patternUnits="userSpaceOnUse">'
        '<line x1="0" y1="0" x2="0" y2="1.4" stroke="#000000" stroke-width="0.22"/>'
        "</pattern>"
    )
    svg.add_def(
        '<pattern id="hatch_magnet" width="1.1" height="1.1" patternTransform="rotate(60 0 0)" patternUnits="userSpaceOnUse">'
        '<line x1="0" y1="0" x2="0" y2="1.1" stroke="#000000" stroke-width="0.18"/>'
        '<line x1="0" y1="0" x2="1.1" y2="0" stroke="#000000" stroke-width="0.18"/>'
        "</pattern>"
    )
    # 6. Button Keycap: tight 135 deg 1.4 mm hatch
    svg.add_def(
        '<pattern id="hatch_keycap" width="1.4" height="1.4" patternTransform="rotate(135 0 0)" patternUnits="userSpaceOnUse">'
        '<line x1="0" y1="0" x2="0" y2="1.4" stroke="#000000" stroke-width="0.18"/>'
        "</pattern>"
    )
    # 7. Electronic Modules / LiPo: 60 deg light hatch
    svg.add_def(
        '<pattern id="hatch_module" width="2.8" height="2.8" patternTransform="rotate(60 0 0)" patternUnits="userSpaceOnUse">'
        '<line x1="0" y1="0" x2="0" y2="2.8" stroke="#555555" stroke-width="0.16"/>'
        "</pattern>"
    )
    # 8. Sheet 3 Cutaway Face Hatch: 45 deg crisp 1.8 mm pitch
    svg.add_def(
        '<pattern id="hatch_cutaway" width="1.8" height="1.8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">'
        '<line x1="0" y1="0" x2="0" y2="1.8" stroke="#000000" stroke-width="0.18"/>'
        "</pattern>"
    )


def draw_arrowhead(
    svg: SvgCanvas,
    x_from: float,
    y_from: float,
    x_tip: float,
    y_tip: float,
    *,
    length: float = 2.6,
    half_angle_deg: float = 7.5,
    layer: str = "dims",
) -> None:
    """Draw a filled ISO 15-degree closed arrowhead pointing to (x_tip, y_tip)."""
    dx = x_tip - x_from
    dy = y_tip - y_from
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux
    hw = length * math.tan(math.radians(half_angle_deg))
    bx = x_tip - length * ux
    by = y_tip - length * uy
    svg.polygon(
        [(x_tip, y_tip), (bx + hw * px, by + hw * py), (bx - hw * px, by - hw * py)],
        layer=layer,
        fill="#000000",
    )


def dim_h(
    svg: SvgCanvas,
    x1: float,
    x2: float,
    y_ref1: float,
    y_ref2: float,
    y_dim: float,
    label: str,
    *,
    text_offset_x: float = 0.0,
    text_above: bool = True,
    font_size: float = 2.6,
    halo: bool = False,
) -> None:
    """Draw an ISO horizontal linear dimension with extension lines and 15-deg arrowheads."""
    if x1 > x2:
        x1, x2 = x2, x1
        y_ref1, y_ref2 = y_ref2, y_ref1
    span = x2 - x1

    # Extension lines with 1.0 mm gap from object and 1.6 mm overshoot past dim line
    for xr, yr in ((x1, y_ref1), (x2, y_ref2)):
        if abs(y_dim - yr) > 1.2:
            s = 1.0 if y_dim > yr else -1.0
            svg.line(xr, yr + 1.0 * s, xr, y_dim + 1.6 * s, layer="dims", sw=LW_DIM)
        else:
            svg.line(xr, yr - 1.6, xr, yr + 1.6, layer="dims", sw=LW_DIM)

    outside = span < 7.5
    if outside:
        stub = 4.5
        svg.line(x1 - stub, y_dim, x1, y_dim, layer="dims", sw=LW_DIM)
        svg.line(x2, y_dim, x2 + stub, y_dim, layer="dims", sw=LW_DIM)
        svg.line(x1, y_dim, x2, y_dim, layer="dims", sw=LW_DIM)
        draw_arrowhead(svg, x1 - stub, y_dim, x1, y_dim)
        draw_arrowhead(svg, x2 + stub, y_dim, x2, y_dim)
    else:
        svg.line(x1, y_dim, x2, y_dim, layer="dims", sw=LW_DIM)
        draw_arrowhead(svg, x2, y_dim, x1, y_dim)
        draw_arrowhead(svg, x1, y_dim, x2, y_dim)

    tx = 0.5 * (x1 + x2) + text_offset_x
    ty = y_dim - 0.9 if text_above else y_dim + font_size + 0.5
    if outside and abs(text_offset_x) < 1e-3:
        tx = x2 + 5.2
        svg.line(x2 + 4.5, y_dim, tx + len(label) * font_size * 0.52, y_dim, layer="dims", sw=LW_DIM)
        svg.text(tx + 0.5, y_dim - 0.8, label, layer="dims", size=font_size, anchor="start", halo=halo)
    else:
        svg.text(tx, ty, label, layer="dims", size=font_size, anchor="middle", halo=halo)


def dim_v(
    svg: SvgCanvas,
    y1: float,
    y2: float,
    x_ref1: float,
    x_ref2: float,
    x_dim: float,
    label: str,
    *,
    text_offset_y: float = 0.0,
    text_left: bool = True,
    font_size: float = 2.6,
    halo: bool = False,
) -> None:
    """Draw an ISO vertical linear dimension with rotated text readable from the right."""
    if y1 > y2:
        y1, y2 = y2, y1
        x_ref1, x_ref2 = x_ref2, x_ref1
    span = y2 - y1

    for xr, yr in ((x_ref1, y1), (x_ref2, y2)):
        if abs(x_dim - xr) > 1.2:
            s = 1.0 if x_dim > xr else -1.0
            svg.line(xr + 1.0 * s, yr, x_dim + 1.6 * s, yr, layer="dims", sw=LW_DIM)
        else:
            svg.line(xr - 1.6, yr, xr + 1.6, yr, layer="dims", sw=LW_DIM)

    outside = span < 7.5
    if outside:
        stub = 4.5
        svg.line(x_dim, y1 - stub, x_dim, y1, layer="dims", sw=LW_DIM)
        svg.line(x_dim, y2, x_dim, y2 + stub, layer="dims", sw=LW_DIM)
        svg.line(x_dim, y1, x_dim, y2, layer="dims", sw=LW_DIM)
        draw_arrowhead(svg, x_dim, y1 - stub, x_dim, y1)
        draw_arrowhead(svg, x_dim, y2 + stub, x_dim, y2)
    else:
        svg.line(x_dim, y1, x_dim, y2, layer="dims", sw=LW_DIM)
        draw_arrowhead(svg, x_dim, y2, x_dim, y1)
        draw_arrowhead(svg, x_dim, y1, x_dim, y2)

    ty = 0.5 * (y1 + y2) + text_offset_y
    if outside and abs(text_offset_y) < 1e-3:
        ty = y1 - 8.5
        svg.line(x_dim, y1 - 4.5, x_dim, y1 - 13.0, layer="dims", sw=LW_DIM)
    tx = x_dim - 0.9 if text_left else x_dim + font_size + 0.5
    svg.text(tx, ty, label, layer="dims", size=font_size, anchor="middle", rotate=-90.0, halo=halo)


def dim_leader(
    svg: SvgCanvas,
    px: float,
    py: float,
    kx: float,
    ky: float,
    text: str,
    *,
    shelf_len: float = 12.0,
    font_size: float = 2.6,
    subtext: str | None = None,
    dot_tip: bool = False,
    text_side: str = "auto",
) -> None:
    """Draw an angled leader from (px, py) to knee (kx, ky) plus horizontal landing shelf."""
    svg.line(px, py, kx, ky, layer="dims", sw=LW_DIM)
    if dot_tip:
        svg.circle(px, py, 0.55, layer="dims", fill="#000000", stroke="none")
    else:
        draw_arrowhead(svg, kx, ky, px, py)

    if text_side == "right":
        go_right = True
    elif text_side == "left":
        go_right = False
    else:
        go_right = kx >= px
    sx = kx + shelf_len if go_right else kx - shelf_len
    svg.line(kx, ky, sx, ky, layer="dims", sw=LW_DIM)
    anchor = "start" if go_right else "end"
    tx = kx + 1.2 if go_right else kx - 1.2
    svg.text(tx, ky - 0.9, text, layer="dims", size=font_size, anchor=anchor)
    if subtext:
        svg.text(tx, ky + font_size + 0.4, subtext, layer="dims", size=font_size * 0.88, anchor=anchor, fill="#222222")


def draw_balloon(
    svg: SvgCanvas,
    px: float,
    py: float,
    bx: float,
    by: float,
    num: int,
    *,
    radius: float = 3.2,
    dot_tip: bool = False,
) -> None:
    """Draw a numbered circular ISO leader balloon pointing to (px, py)."""
    dx, dy = bx - px, by - py
    dist = math.hypot(dx, dy)
    if dist > radius:
        ux, uy = dx / dist, dy / dist
        ex, ey = bx - radius * ux, by - radius * uy
    else:
        ex, ey = bx, by
    svg.line(px, py, ex, ey, layer="dims", sw=LW_DIM)
    if dot_tip:
        svg.circle(px, py, 0.55, layer="dims", fill="#000000", stroke="none")
    else:
        draw_arrowhead(svg, ex, ey, px, py, length=2.4)
    svg.circle(bx, by, radius, layer="annotations", fill="#ffffff", stroke="#000000", sw=0.35)
    svg.text(bx, by + 0.95, str(num), layer="annotations", size=3.1, anchor="middle", weight="bold")


def draw_centerline_cross(svg: SvgCanvas, cx: float, cy: float, half_len: float) -> None:
    """Draw an orthogonal dash-dot centerline crosshair at (cx, cy)."""
    da = "4.0,1.0,0.8,1.0"
    svg.line(cx - half_len, cy, cx + half_len, cy, layer="center", sw=LW_CENTER, dasharray=da)
    svg.line(cx, cy - half_len, cx, cy + half_len, layer="center", sw=LW_CENTER, dasharray=da)


def draw_3rd_angle_symbol(svg: SvgCanvas, cx: float, cy: float, scale: float = 1.0) -> None:
    """Draw the standard ISO 128 Third-Angle Projection symbol centered at (cx, cy)."""
    r1 = 2.0 * scale
    r2 = 3.8 * scale
    cone_x1 = cx - 9.0 * scale
    cone_x2 = cx - 3.5 * scale
    circ_x = cx + 4.8 * scale
    # Centerlines
    svg.line(cone_x1 - 1.5 * scale, cy, circ_x + r2 + 1.5 * scale, cy, layer="frame", sw=0.16, dasharray="3.0,0.8,0.6,0.8")
    svg.line(circ_x, cy - r2 - 1.5 * scale, circ_x, cy + r2 + 1.5 * scale, layer="frame", sw=0.16, dasharray="3.0,0.8,0.6,0.8")
    # Cone (small end left, large end right for 3rd angle!)
    svg.polygon(
        [(cone_x1, cy - r1), (cone_x2, cy - r2), (cone_x2, cy + r2), (cone_x1, cy + r1)],
        layer="frame",
        fill="none",
        stroke="#000000",
        sw=0.28,
    )
    # Concentric circles
    svg.circle(circ_x, cy, r1, layer="frame", stroke="#000000", sw=0.28)
    svg.circle(circ_x, cy, r2, layer="frame", stroke="#000000", sw=0.28)


def draw_a3_iso_frame(
    svg: SvgCanvas,
    *,
    sheet_num: int,
    total_sheets: int,
    dwg_title: str,
    subtitle: str,
    scale_text: str,
    material_text: str,
    dwg_no: str = "DWG-001",
) -> None:
    """Draw the A3 landscape zoned border (1-6, A-D) and bottom-right ISO Title Block."""
    svg.rect(0, 0, 420.0, 297.0, layer="background", stroke="none", fill="#ffffff")

    # Outer and inner borders
    x0, y0, x1, y1 = 8.0, 8.0, 412.0, 289.0
    ix0, iy0, ix1, iy1 = 14.0, 14.0, 406.0, 283.0
    svg.rect(x0, y0, x1 - x0, y1 - y0, layer="frame", sw=LW_BORDER_OUTER)
    svg.rect(ix0, iy0, ix1 - ix0, iy1 - iy0, layer="frame", sw=LW_BORDER_INNER)

    # Horizontal zones 1..6
    cols = 6
    cw = (ix1 - ix0) / cols
    for c in range(cols):
        zx = ix0 + c * cw
        if c > 0:
            svg.line(zx, y0, zx, iy0, layer="frame", sw=0.25)
            svg.line(zx, iy1, zx, y1, layer="frame", sw=0.25)
        svg.text(zx + cw / 2.0, 12.1, str(c + 1), layer="frame", size=3.1, weight="bold")
        svg.text(zx + cw / 2.0, 287.1, str(c + 1), layer="frame", size=3.1, weight="bold")

    # Vertical zones A..D
    rows = 4
    rh = (iy1 - iy0) / rows
    for r, letter in enumerate(("A", "B", "C", "D")):
        zy = iy0 + r * rh
        if r > 0:
            svg.line(x0, zy, ix0, zy, layer="frame", sw=0.25)
            svg.line(ix1, zy, x1, zy, layer="frame", sw=0.25)
        svg.text(11.0, zy + rh / 2.0 + 1.0, letter, layer="frame", size=3.1, weight="bold")
        svg.text(409.0, zy + rh / 2.0 + 1.0, letter, layer="frame", size=3.1, weight="bold")

    # Formal Bottom-Right Title Block (x = 196..406, y = 247..283, 210 x 36 mm)
    tx0, ty0, tx1, ty1 = 196.0, 247.0, 406.0, 283.0
    svg.rect(tx0, ty0, tx1 - tx0, ty1 - ty0, layer="frame", fill="#ffffff", sw=LW_BORDER_INNER)

    # Left sign-off grid: x = 196..278 (width 82 mm)
    sx1 = 278.0
    svg.line(sx1, ty0, sx1, ty1, layer="frame", sw=0.35)
    col_x = [196.0, 214.0, 240.0, 261.0, 278.0]
    for cx in col_x[1:-1]:
        svg.line(cx, ty0, cx, ty1, layer="frame", sw=0.20)
    row_h = 6.0
    for r in range(1, 6):
        ry = ty0 + r * row_h
        svg.line(tx0, ry, sx1, ry, layer="frame", sw=0.20)
    headers = ["", "NAME", "FUNCTION", "DATE"]
    for i, h in enumerate(headers):
        if h:
            svg.text(0.5 * (col_x[i] + col_x[i + 1]), ty0 + 4.2, h, layer="frame", size=2.1, weight="bold")
    sign_rows = [
        ("DRAWN", "CAD Pipeline", "SSOT REV 1.0", "2026-12-14"),
        ("CHK'D", "B-Rep Verify", "0 Open Edge", "2026-12-14"),
        ("MFG", "3D Print/Laser", "PETG + PMMA", "REV 5.0"),
        ("APPV'D", "PROJECT Eng", "ISO 128", "LOCKED"),
        ("Q.A.", "IQC Gate", "ISO 2768-m", "PASS"),
    ]
    for idx, (r_lbl, c1, c2, c3) in enumerate(sign_rows, 1):
        ry = ty0 + idx * row_h + 4.2
        svg.text(col_x[0] + 1.5, ry, r_lbl, layer="frame", size=2.0, anchor="start", weight="bold")
        svg.text(0.5 * (col_x[1] + col_x[2]), ry, c1, layer="frame", size=2.0)
        svg.text(0.5 * (col_x[2] + col_x[3]), ry, c2, layer="frame", size=2.0)
        svg.text(0.5 * (col_x[3] + col_x[4]), ry, c3, layer="frame", size=2.0)

    # Right main title block: x = 278..406 (width 128 mm)
    mx1 = 382.0  # Reserve 382..406 (24x36 mm) for emblem/logo + sheet box
    svg.line(mx1, ty0, mx1, ty1, layer="frame", sw=0.35)
    svg.line(sx1, ty0 + 14.0, mx1, ty0 + 14.0, layer="frame", sw=0.30)
    svg.line(sx1, ty0 + 25.0, mx1, ty0 + 25.0, layer="frame", sw=0.25)

    # Sub-columns in bottom two rows
    mid_x = 328.0
    svg.line(mid_x, ty0 + 14.0, mid_x, ty1, layer="frame", sw=0.25)

    # Top row: DWG NO & TITLE
    svg.text(sx1 + 2.0, ty0 + 3.6, "DWG NO:", layer="frame", size=2.0, anchor="start", fill="#444444")
    svg.text(sx1 + 19.0, ty0 + 3.8, dwg_no, layer="frame", size=2.6, anchor="start", weight="bold")
    svg.text(sx1 + 2.0, ty0 + 8.6, dwg_title, layer="frame", size=3.4, anchor="start", weight="bold")
    svg.text(sx1 + 2.0, ty0 + 12.4, subtitle, layer="frame", size=2.3, anchor="start", fill="#333333")

    # Middle row: MATERIAL | TOLERANCE
    svg.text(sx1 + 2.0, ty0 + 17.5, "MATERIAL:", layer="frame", size=1.9, anchor="start", fill="#444444")
    svg.text(sx1 + 2.0, ty0 + 22.0, material_text, layer="frame", size=2.3, anchor="start", weight="bold")
    svg.text(mid_x + 2.0, ty0 + 17.5, "TOLERANCE:", layer="frame", size=1.9, anchor="start", fill="#444444")
    svg.text(mid_x + 2.0, ty0 + 22.0, "ISO 2768-m", layer="frame", size=2.5, anchor="start", weight="bold")

    # Bottom row: SCALE & PROJECTION | UNITS & SHEET
    svg.text(sx1 + 2.0, ty0 + 28.5, f"SCALE: {scale_text}", layer="frame", size=2.3, anchor="start", weight="bold")
    draw_3rd_angle_symbol(svg, sx1 + 36.0, ty0 + 31.5, scale=0.85)
    svg.text(sx1 + 2.0, ty0 + 34.0, "PROJECTION: 3RD ANGLE", layer="frame", size=1.9, anchor="start", fill="#333333")

    svg.text(mid_x + 2.0, ty0 + 28.5, "UNITS: MM", layer="frame", size=2.3, anchor="start", weight="bold")
    svg.text(mid_x + 2.0, ty0 + 33.6, f"SHEET {sheet_num} OF {total_sheets}  |  A3", layer="frame", size=2.3, anchor="start", weight="bold")

    # Rightmost emblem box (382..406, 24 x 36 mm)
    ex = 394.0
    ey = ty0 + 15.0
    svg.rect(mx1 + 3.5, ty0 + 3.5, 17.0, 21.0, layer="frame", rx=2.2, sw=0.45, fill="#1D1C20")
    svg.rect(mx1 + 5.2, ty0 + 5.2, 13.6, 17.6, layer="frame", rx=1.4, sw=0.25, stroke="#EDBD2E", fill="none")
    svg.text(ex, ty0 + 12.6, "LL", layer="frame", size=5.2, weight="bold", fill="#ffffff")
    svg.text(ex, ty0 + 17.2, "REV 1.0", layer="frame", size=2.8, weight="bold", fill="#EDBD2E")
    svg.text(ex, ty0 + 21.2, "ISO 128", layer="frame", size=1.7, weight="bold", fill="#cccccc")
    svg.text(ex, ty0 + 29.6, "PROJECT", layer="frame", size=2.2, weight="bold")
    svg.text(ex, ty0 + 33.5, "REV 5.0", layer="frame", size=2.0, fill="#333333")


def _compound_to_svg_paths(shape: TopoDS_Shape, deflection: float = 0.025) -> list[str]:
    """Convert an OCP 2D projected compound into deduplicated SVG path strings."""
    if shape is None or shape.IsNull():
        return []
    paths: list[str] = []
    seen: set[tuple[float, float, float, float, int]] = set()
    exp = TopExp_Explorer(shape, TopAbs_EDGE)
    while exp.More():
        edge = TopoDS.Edge_s(exp.Current())
        adaptor = BRepAdaptor_Curve(edge)
        algo = GCPnts_QuasiUniformDeflection(adaptor, deflection)
        if algo.IsDone() and algo.NbPoints() >= 2:
            pts = [(algo.Value(i).X(), algo.Value(i).Y()) for i in range(1, algo.NbPoints() + 1)]
            # Deduplicate identical forward/backward segments
            p0, p1 = pts[0], pts[-1]
            if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) > 1e-4 or len(pts) > 2:
                k_fwd = (round(p0[0], 3), round(p0[1], 3), round(p1[0], 3), round(p1[1], 3), len(pts))
                k_rev = (round(p1[0], 3), round(p1[1], 3), round(p0[0], 3), round(p0[1], 3), len(pts))
                if k_fwd not in seen and k_rev not in seen:
                    seen.add(k_fwd)
                    cmds = [f"M {pts[0][0]:.3f} {pts[0][1]:.3f}"] + [
                        f"L {x:.3f} {y:.3f}" for x, y in pts[1:]
                    ]
                    paths.append(" ".join(cmds))
        exp.Next()
    return paths


def project_hlr_paths(
    shapes: Sequence[cq.Shape],
    view_normal: tuple[float, float, float],
    view_x: tuple[float, float, float],
    *,
    include_hidden: bool = True,
    include_smooth: bool = False,
    deflection: float = 0.025,
) -> tuple[list[str], list[str]]:
    """Run exact OCP HLRBRep_Algo on B-Rep shapes and return (visible_paths, hidden_paths)."""
    hlr = HLRBRep_Algo()
    for s in shapes:
        hlr.Add(s.wrapped if hasattr(s, "wrapped") else s)
    ax = gp_Ax2(gp_Pnt(0.0, 0.0, 0.0), gp_Dir(*view_normal), gp_Dir(*view_x))
    hlr.Projector(HLRAlgo_Projector(ax))
    hlr.Update()
    hlr.Hide()
    res = HLRBRep_HLRToShape(hlr)

    vis: list[str] = []
    vis.extend(_compound_to_svg_paths(res.VCompound(), deflection))
    vis.extend(_compound_to_svg_paths(res.OutLineVCompound(), deflection))
    if include_smooth:
        vis.extend(_compound_to_svg_paths(res.Rg1LineVCompound(), deflection))

    hid: list[str] = []
    if include_hidden:
        hid.extend(_compound_to_svg_paths(res.HCompound(), deflection))
        hid.extend(_compound_to_svg_paths(res.OutLineHCompound(), deflection))
    return vis, hid


def transform_svg_path(d: str, x0: float, y0: float, scale: float = 1.0, flip_y: bool = False) -> str:
    """Map projected (u, v) SVG path coordinates to page coordinates (x0 + s*u, y0 +/- s*v)."""
    tokens = d.split()
    out: list[str] = []
    i = 0
    sy = -scale if flip_y else scale
    while i < len(tokens):
        cmd = tokens[i]
        u = float(tokens[i + 1])
        v = float(tokens[i + 2])
        out.append(f"{cmd} {x0 + scale * u:.3f} {y0 + sy * v:.3f}")
        i += 3
    return " ".join(out)


def compute_paths_bbox(paths: Sequence[str]) -> tuple[float, float, float, float]:
    """Compute (min_u, min_v, max_u, max_v) across raw projected SVG path strings."""
    us: list[float] = []
    vs: list[float] = []
    for d in paths:
        toks = d.split()
        i = 0
        while i < len(toks):
            us.append(float(toks[i + 1]))
            vs.append(float(toks[i + 2]))
            i += 3
    if not us:
        return (0.0, 0.0, 0.0, 0.0)
    return (min(us), min(vs), max(us), max(vs))


def render_hlr_view(
    svg: SvgCanvas,
    shapes: Sequence[cq.Shape],
    view_normal: tuple[float, float, float],
    view_x: tuple[float, float, float],
    x0: float,
    y0: float,
    *,
    scale: float = 1.0,
    include_hidden: bool = True,
    sw_visible: float = LW_VISIBLE,
    sw_hidden: float = LW_HIDDEN,
    layer_visible: str = "visible",
    layer_hidden: str = "hidden",
) -> None:
    """Project B-Rep shapes via OCP HLR and draw crisp visible/hidden paths onto SvgCanvas."""
    vis, hid = project_hlr_paths(shapes, view_normal, view_x, include_hidden=include_hidden)
    for d in hid:
        svg.path(
            transform_svg_path(d, x0, y0, scale=scale),
            layer=layer_hidden,
            stroke="#444444",
            sw=sw_hidden,
            dasharray="2.2,1.2",
        )
    for d in vis:
        svg.path(
            transform_svg_path(d, x0, y0, scale=scale),
            layer=layer_visible,
            stroke="#000000",
            sw=sw_visible,
        )


def extract_cut_face_svg_paths(
    solid: cq.Shape,
    axis: str,
    coord: float,
    x0: float,
    y0: float,
    scale: float,
    *,
    uv_mode: str,
    keep_positive: bool = True,
) -> tuple[cq.Shape | None, list[str]]:
    """Slice a B-Rep solid on a half-space plane and return (cut_solid, SVG paths with even-odd loops)."""
    bb_orig = solid.BoundingBox()
    s_min = bb_orig.ymin if axis == "Y" else bb_orig.xmin
    s_max = bb_orig.ymax if axis == "Y" else bb_orig.xmax
    if keep_positive:
        if s_max < coord - 1e-3:
            return None, []
        if s_min > coord + 1e-3:
            return solid, []
    else:
        if s_min > coord + 1e-3:
            return None, []
        if s_max < coord - 1e-3:
            return solid, []

    sign = 1.0 if keep_positive else -1.0
    if axis == "Y":
        half_box = (
            cq.Workplane("XY")
            .workplane(offset=-50.0)
            .center(32.5, coord + sign * 150.0)
            .rect(200.0, 300.0)
            .extrude(200.0)
            .val()
        )
    elif axis == "X":
        half_box = (
            cq.Workplane("XY")
            .workplane(offset=-50.0)
            .center(coord + sign * 150.0, 59.0)
            .rect(300.0, 240.0)
            .extrude(200.0)
            .val()
        )
    else:
        raise ValueError(f"Unsupported cut axis {axis}")

    cut_solid = solid.intersect(half_box)
    if cut_solid is None or cut_solid.Volume() < 1e-6:
        return None, []
    paths: list[str] = []
    for face in cut_solid.Faces():
        bb = face.BoundingBox()
        on_plane = (
            (axis == "Y" and abs(bb.ymin - coord) < 1e-3 and abs(bb.ymax - coord) < 1e-3)
            or (axis == "X" and abs(bb.xmin - coord) < 1e-3 and abs(bb.xmax - coord) < 1e-3)
        )
        if not on_plane:
            continue
        subpaths: list[str] = []
        exp_w = TopExp_Explorer(face.wrapped, TopAbs_WIRE)
        while exp_w.More():
            wire = TopoDS.Wire_s(exp_w.Current())
            wire_pts: list[tuple[float, float]] = []
            cq_wire = cq.Wire(wire)
            for edge in cq_wire.Edges():
                adaptor = BRepAdaptor_Curve(edge.wrapped)
                algo = GCPnts_QuasiUniformDeflection(adaptor, 0.02)
                if algo.IsDone() and algo.NbPoints() >= 2:
                    e_pts = []
                    for i in range(1, algo.NbPoints() + 1):
                        pt = algo.Value(i)
                        u, v = (pt.X(), pt.Z()) if uv_mode == "XZ" else (pt.Y(), pt.Z())
                        e_pts.append((x0 + scale * u, y0 + scale * v))
                    if not wire_pts:
                        wire_pts.extend(e_pts)
                    else:
                        if math.hypot(e_pts[0][0] - wire_pts[-1][0], e_pts[0][1] - wire_pts[-1][1]) <= math.hypot(
                            e_pts[-1][0] - wire_pts[-1][0], e_pts[-1][1] - wire_pts[-1][1]
                        ):
                            wire_pts.extend(e_pts[1:])
                        else:
                            e_pts.reverse()
                            wire_pts.extend(e_pts[1:])
            if len(wire_pts) >= 3:
                cmds = [f"M {wire_pts[0][0]:.3f} {wire_pts[0][1]:.3f}"] + [
                    f"L {px:.3f} {py:.3f}" for px, py in wire_pts[1:]
                ] + ["Z"]
                subpaths.append(" ".join(cmds))
            exp_w.Next()
        if subpaths:
            paths.append(" ".join(subpaths))
    return cut_solid, paths


def project_faces_to_svg_paths(
    faces: Sequence[cq.Face],
    view_normal: tuple[float, float, float],
    view_x: tuple[float, float, float],
    x0: float,
    y0: float,
    scale: float,
) -> list[str]:
    """Project 3D B-Rep faces onto the exact HLR gp_Ax2 plane as closed even-odd SVG paths."""
    n_len = math.sqrt(sum(v * v for v in view_normal))
    n = tuple(v / n_len for v in view_normal)
    dot_vx_n = sum(a * b for a, b in zip(view_x, n))
    vx_raw = tuple(a - dot_vx_n * b for a, b in zip(view_x, n))
    vx_len = math.sqrt(sum(v * v for v in vx_raw))
    vx = tuple(v / vx_len for v in vx_raw)
    vy = (
        n[1] * vx[2] - n[2] * vx[1],
        n[2] * vx[0] - n[0] * vx[2],
        n[0] * vx[1] - n[1] * vx[0],
    )

    paths: list[str] = []
    for face in faces:
        subpaths: list[str] = []
        exp_w = TopExp_Explorer(face.wrapped, TopAbs_WIRE)
        while exp_w.More():
            wire = cq.Wire(TopoDS.Wire_s(exp_w.Current()))
            wire_pts: list[tuple[float, float]] = []
            for edge in wire.Edges():
                adaptor = BRepAdaptor_Curve(edge.wrapped)
                algo = GCPnts_QuasiUniformDeflection(adaptor, 0.02)
                if algo.IsDone() and algo.NbPoints() >= 2:
                    e_pts = []
                    for i in range(1, algo.NbPoints() + 1):
                        pt = algo.Value(i)
                        px, py, pz = pt.X(), pt.Y(), pt.Z()
                        u = px * vx[0] + py * vx[1] + pz * vx[2]
                        v = px * vy[0] + py * vy[1] + pz * vy[2]
                        e_pts.append((x0 + scale * u, y0 + scale * v))
                    if not wire_pts:
                        wire_pts.extend(e_pts)
                    else:
                        if math.hypot(e_pts[0][0] - wire_pts[-1][0], e_pts[0][1] - wire_pts[-1][1]) <= math.hypot(
                            e_pts[-1][0] - wire_pts[-1][0], e_pts[-1][1] - wire_pts[-1][1]
                        ):
                            wire_pts.extend(e_pts[1:])
                        else:
                            e_pts.reverse()
                            wire_pts.extend(e_pts[1:])
            if len(wire_pts) >= 3:
                cmds = [f"M {wire_pts[0][0]:.3f} {wire_pts[0][1]:.3f}"] + [
                    f"L {px:.3f} {py:.3f}" for px, py in wire_pts[1:]
                ] + ["Z"]
                subpaths.append(" ".join(cmds))
            exp_w.Next()
        if subpaths:
            paths.append(" ".join(subpaths))
    return paths
