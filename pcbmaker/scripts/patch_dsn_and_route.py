"""Export DSN, patch netclasses, run FreeRouting, pour F.Cu/B.Cu GND, and add collision-checked stitching vias.

Example:
  kicad_python.exe patch_dsn_and_route.py --pcb hardware/kicad/board.kicad_pcb --config route_cfg.json
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
from preflight import discover_tools


def dist_pt_seg(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def patch_dsn(raw_dsn, out_dsn, classes_cfg, default_width_um=250, clearance_um=200):
    with open(raw_dsn, encoding="utf-8") as f:
        dsn = f.read()

    pat = re.compile(r'(\s*\(class\s+kicad_default\s+""[\s\S]*?\n\s*\)\s*\n)(?=\s*\)\s*\n\s*\(wiring)')
    m = pat.search(dsn)
    if not m:
        raise RuntimeError("Could not locate (class kicad_default ...) inside (network ...)")

    old_cls = m.group(1)
    head_part = old_cls.split("(circuit", 1)[0]
    tokens = re.findall(r'"[^"]+"|\S+', head_part)[3:]

    assigned = set()
    extra_blocks = []
    for cname, spec in classes_cfg.items():
        nets = spec.get("nets", [])
        w = int(spec.get("width_um", default_width_um))
        clr = int(spec.get("clearance_um", clearance_um))
        via = spec.get("via", "Via[0-1]_600:300_um")
        assigned.update(n.strip('"') for n in nets)
        extra_blocks.append(
            f'    (class {cname} "" ' + " ".join(nets) + "\n"
            f'      (circuit\n        (use_via {via})\n      )\n'
            f'      (rule\n        (width {w})\n        (clearance {clr})\n      )\n'
            f'    )\n'
        )

    rem_tokens = [t for t in tokens if t.strip('"') not in assigned]
    def_block = (
        '    (class kicad_default "" ' + " ".join(rem_tokens) + "\n"
        '      (circuit\n        (use_via Via[0-1]_600:300_um)\n      )\n'
        f'      (rule\n        (width {int(default_width_um)})\n        (clearance {int(clearance_um)})\n      )\n'
        '    )\n'
    )
    patched = dsn[:m.start(1)] + def_block + "".join(extra_blocks) + dsn[m.end(1):]
    with open(out_dsn, "w", encoding="utf-8") as f:
        f.write(patched)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pcb", required=True)
    ap.add_argument("--config", help="Optional JSON defining netclasses, via_count, keepout_boxes_kicad")
    ap.add_argument("--jar", default=None, help="Path to freerouting*.jar (auto-discovered if omitted)")
    ap.add_argument("--passes", type=int, default=30)
    ap.add_argument("--vias", type=int, default=24)
    args = ap.parse_args()
    jar_path = args.jar or discover_tools().get("freerouting_jar")
    if not jar_path or not os.path.isfile(jar_path):
        raise SystemExit("FreeRouting JAR not found; pass --jar <path/to/freerouting.jar>")

    cfg = {}
    if args.config:
        with open(args.config, encoding="utf-8") as f:
            cfg = json.load(f)

    pcb_path = os.path.abspath(args.pcb)
    work = tempfile.mkdtemp(prefix="pcbmaker_")
    raw_dsn = os.path.join(work, "board.dsn")
    patched_dsn = os.path.join(work, "board_patched.dsn")
    ses_path = os.path.join(work, "board.ses")

    board = pcbnew.LoadBoard(pcb_path)
    if not pcbnew.ExportSpecctraDSN(board, raw_dsn):
        raise RuntimeError("ExportSpecctraDSN failed")

    patch_dsn(
        raw_dsn,
        patched_dsn,
        cfg.get("classes", {}),
        cfg.get("default_width_um", 250),
        cfg.get("clearance_um", 200),
    )

    res = subprocess.run(
        ["java", "-jar", jar_path, "-de", patched_dsn, "-do", ses_path,
         f"--router.autorouter.max_passes={args.passes}", "--gui.enabled=false"],
        capture_output=True, text=True, timeout=240,
    )
    if res.returncode != 0 or not os.path.exists(ses_path):
        raise RuntimeError(f"FreeRouting failed ({res.returncode}):\n{res.stdout[-1200:]}\n{res.stderr[-1200:]}")

    board = pcbnew.LoadBoard(pcb_path)
    pcbnew.ImportSpecctraSES(board, ses_path)

    # Bounding box from Edge.Cuts for full F.Cu + B.Cu GND copper pours
    bb = board.GetBoardEdgesBoundingBox()
    x0, y0 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())
    x1, y1 = pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())

    gnd_net = board.FindNet(cfg.get("gnd_net", "GND"))
    if gnd_net is not None:
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            z = pcbnew.ZONE(board)
            z.SetNet(gnd_net)
            z.SetLayer(layer)
            z.SetIsRuleArea(False)
            z.SetLocalClearance(pcbnew.FromMM(0.25))
            z.SetMinThickness(pcbnew.FromMM(0.25))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetThermalReliefGap(pcbnew.FromMM(0.30))
            z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.50))
            poly = z.Outline()
            poly.NewOutline()
            for px, py in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
                poly.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
            board.Add(z)

        # Collision-checked GND stitching vias
        obstacles = []
        for fp in board.Footprints():
            for pad in fp.Pads():
                p = pad.GetPosition()
                r = max(pcbnew.ToMM(pad.GetSize().x), pcbnew.ToMM(pad.GetSize().y), pcbnew.ToMM(pad.GetDrillSize().x)) * 0.5
                obstacles.append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), r))
        segs = []
        for tr in board.GetTracks():
            if tr.Type() == pcbnew.PCB_VIA_T:
                p = tr.GetPosition()
                obstacles.append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), pcbnew.ToMM(tr.GetWidth()) * 0.5))
            else:
                s, e = tr.GetStart(), tr.GetEnd()
                segs.append((pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y), pcbnew.ToMM(tr.GetWidth()) * 0.5))

        rule_boxes = []
        for z in board.Zones():
            if z.GetIsRuleArea() and (z.GetDoNotAllowVias() or z.GetDoNotAllowTracks() or z.GetDoNotAllowCopperPour()):
                zb = z.GetBoundingBox()
                rule_boxes.append((
                    pcbnew.ToMM(zb.GetLeft()) - 0.6, pcbnew.ToMM(zb.GetTop()) - 0.6,
                    pcbnew.ToMM(zb.GetRight()) + 0.6, pcbnew.ToMM(zb.GetBottom()) + 0.6,
                ))

        def clear_via(vx, vy):
            if not (x0 + 1.5 <= vx <= x1 - 1.5 and y0 + 1.5 <= vy <= y1 - 1.5):
                return False
            for rx0, ry0, rx1, ry1 in rule_boxes:
                if rx0 <= vx <= rx1 and ry0 <= vy <= ry1:
                    return False
            for ox, oy, r in obstacles:
                if math.hypot(vx - ox, vy - oy) < (r + 0.30 + 0.65):
                    return False
            for sx1, sy1, sx2, sy2, hw in segs:
                if dist_pt_seg(vx, vy, sx1, sy1, sx2, sy2) < (hw + 0.30 + 0.65):
                    return False
            return True

        target_vias = cfg.get("stitch_vias", args.vias)
        added = 0
        step = 6.0
        yy = y0 + 3.0
        while yy <= y1 - 3.0 and added < target_vias:
            xx = x0 + 3.0
            while xx <= x1 - 3.0 and added < target_vias:
                if clear_via(xx, yy):
                    v = pcbnew.PCB_VIA(board)
                    v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(xx), pcbnew.FromMM(yy)))
                    v.SetDrill(pcbnew.FromMM(0.30))
                    v.SetWidth(pcbnew.FromMM(0.60))
                    v.SetNet(gnd_net)
                    board.Add(v)
                    obstacles.append((xx, yy, 0.30))
                    added += 1
                xx += step
            yy += step
        print(f"Stitching vias added: {added}")

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(pcb_path)
    print(f"Routed & poured PCB saved: {pcb_path}")


if __name__ == "__main__":
    main()
