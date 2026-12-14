"""Inspect KiCad standard or project footprint pad coordinates and bounding boxes.

Run with KiCad's Python interpreter:
  kicad_python.exe inspect_footprints.py [custom_pretty_dir] Lib:FootprintName ...
"""
import os
import sys
from pathlib import Path
import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
from preflight import discover_tools


def main():
    args = sys.argv[1:]
    custom_dir = None
    if args and os.path.isdir(args[0]):
        custom_dir = os.path.abspath(args.pop(0))

    if not args:
        targets = [
            "MountingHole:MountingHole_2.7mm_M2.5_Pad_Via",
            "Button_Switch_THT:SW_PUSH_6mm",
            "LED_THT:LED_D5.0mm",
            "Buzzer_Beeper:Buzzer_12x9.5RM7.6",
            "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical",
            "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
            "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm",
            "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm",
            "Diode_THT:D_DO-41_SOD81_P7.62mm_Horizontal",
            "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
            "Package_TO_SOT_THT:TO-92_Inline_Wide",
        ]
    else:
        targets = args

    default_fp_dir = discover_tools().get("footprints_dir")
    for item in targets:
        if ":" not in item:
            print(f"SKIP (expected Lib:Name): {item}")
            continue
        lib, name = item.split(":", 1)
        if custom_dir and os.path.exists(os.path.join(custom_dir, f"{name}.kicad_mod")):
            lib_dir = custom_dir
        elif default_fp_dir:
            lib_dir = os.path.join(default_fp_dir, f"{lib}.pretty")
        else:
            print(f"NOT FOUND (no KiCad footprints dir discovered): {item}")
            continue
        fp = pcbnew.FootprintLoad(lib_dir, name)
        if fp is None:
            print(f"NOT FOUND: {item} in {lib_dir}")
            continue
        bb = fp.GetBoundingBox(False, False)
        pads = [
            (p.GetNumber(), round(pcbnew.ToMM(p.GetPosition().x), 3), round(pcbnew.ToMM(p.GetPosition().y), 3))
            for p in fp.Pads()
        ]
        xs = [p[1] for p in pads] or [0.0]
        ys = [p[2] for p in pads] or [0.0]
        cx = round((min(xs) + max(xs)) * 0.5, 3)
        cy = round((min(ys) + max(ys)) * 0.5, 3)
        print(
            f"{item} | pad_center=({cx}, {cy}) | pads={pads[:6]}{'...' if len(pads) > 6 else ''} | "
            f"bbox X=[{pcbnew.ToMM(bb.GetLeft()):.2f},{pcbnew.ToMM(bb.GetRight()):.2f}] "
            f"Y=[{pcbnew.ToMM(bb.GetTop()):.2f},{pcbnew.ToMM(bb.GetBottom()):.2f}]"
        )


if __name__ == "__main__":
    main()
