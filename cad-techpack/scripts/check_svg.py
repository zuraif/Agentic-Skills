"""Programmatic SVG layout sanity check for non-vision CLI agents.

Parses an A3 SVG sheet (default 420 x 297 mm, inner frame 14..406 x 14..283 mm),
estimates text bounding boxes, and flags:
  1. Text elements outside the A3 sheet or inner drawing frame.
  2. Overlapping text labels (excluding title-block/frame boilerplate if desired).

Usage:
  python scripts/check_svg.py --svg sheet1.svg [--width 420] [--height 297] [--strict-frame]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _estimate_text_bbox(elem: ET.Element) -> tuple[float, float, float, float, str] | None:
    text = "".join(elem.itertext()).strip()
    if not text:
        return None
    try:
        x = float(elem.attrib.get("x", "0"))
        y = float(elem.attrib.get("y", "0"))
        size = float(elem.attrib.get("font-size", "2.8"))
    except ValueError:
        return None

    anchor = elem.attrib.get("text-anchor", "start")
    est_w = max(size * 0.6, len(text) * size * 0.56)
    est_h = size * 1.1

    tf = elem.attrib.get("transform", "")
    is_rotated_90 = bool(re.search(r"rotate\(\s*-?90", tf))

    if is_rotated_90:
        w, h = est_h, est_w
        if anchor == "middle":
            x0, x1 = x - w * 0.5, x + w * 0.5
            y0, y1 = y - h * 0.5, y + h * 0.5
        elif anchor == "end":
            x0, x1 = x - w, x
            y0, y1 = y, y + h
        else:
            x0, x1 = x, x + w
            y0, y1 = y - h, y
    else:
        w, h = est_w, est_h
        if anchor == "middle":
            x0, x1 = x - w * 0.5, x + w * 0.5
        elif anchor == "end":
            x0, x1 = x - w, x
        else:
            x0, x1 = x, x + w
        y0, y1 = y - h * 0.85, y + h * 0.15

    return (x0, y0, x1, y1, text)


def _boxes_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float], pad: float = 0.0) -> bool:
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def check_svg_layout(
    svg_text: str,
    *,
    width_mm: float = 420.0,
    height_mm: float = 297.0,
    strict_frame: bool = False,
) -> dict:
    """Inspect SVG text bounding boxes for out-of-bounds and overlap defects."""
    root = ET.fromstring(svg_text)
    margin = 14.0 if strict_frame else 0.0
    min_x, min_y = margin, margin
    max_x, max_y = width_mm - margin, height_mm - margin

    out_of_bounds: list[dict] = []
    boxes: list[tuple[float, float, float, float, str, str]] = []

    def walk(node: ET.Element, layer_id: str) -> None:
        tag = _strip_ns(node.tag)
        cur_layer = node.attrib.get("id", layer_id) if tag == "g" else layer_id
        if tag == "text":
            bb = _estimate_text_bbox(node)
            if bb is not None:
                x0, y0, x1, y1, txt = bb
                if x0 < min_x or y0 < min_y or x1 > max_x or y1 > max_y:
                    out_of_bounds.append({
                        "layer": cur_layer,
                        "text": txt,
                        "bbox": [round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)],
                    })
                if cur_layer != "frame":
                    boxes.append((x0, y0, x1, y1, txt, cur_layer))
        for child in node:
            walk(child, cur_layer)

    walk(root, "root")

    overlaps: list[dict] = []
    for i in range(len(boxes)):
        a = boxes[i]
        for j in range(i + 1, len(boxes)):
            b = boxes[j]
            if _boxes_overlap(a[:4], b[:4]):
                overlaps.append({
                    "a": {"layer": a[5], "text": a[4], "bbox": [round(v, 2) for v in a[:4]]},
                    "b": {"layer": b[5], "text": b[4], "bbox": [round(v, 2) for v in b[:4]]},
                })

    return {
        "width_mm": width_mm,
        "height_mm": height_mm,
        "text_count": len(boxes),
        "out_of_bounds": out_of_bounds,
        "overlaps": overlaps,
        "ok": len(out_of_bounds) == 0 and len(overlaps) == 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Programmatic SVG bounds & label-overlap sanity check")
    ap.add_argument("--svg", required=True, help="Path to SVG file to check")
    ap.add_argument("--width", type=float, default=420.0, help="Sheet width in mm (default 420.0)")
    ap.add_argument("--height", type=float, default=297.0, help="Sheet height in mm (default 297.0)")
    ap.add_argument("--strict-frame", action="store_true", help="Check against 14 mm inner frame instead of sheet edge")
    args = ap.parse_args()

    svg_text = Path(args.svg).read_text(encoding="utf-8")
    report = check_svg_layout(
        svg_text,
        width_mm=args.width,
        height_mm=args.height,
        strict_frame=args.strict_frame,
    )
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
