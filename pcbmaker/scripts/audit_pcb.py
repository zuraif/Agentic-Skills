"""Verify KiCad schematic ERC, PCB DRC + parity, net widths, and optional STEP/Gerber exports.

Run with KiCad's Python interpreter:
  kicad_python.exe audit_pcb.py --sch board.kicad_sch --pcb board.kicad_pcb [--export-dir exports] [--step-name board.step]
"""
import argparse
import collections
import os
import subprocess
import sys
import tempfile
from pathlib import Path
import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
from preflight import discover_tools


def default_cli() -> str:
    return discover_tools().get("kicad_cli") or "kicad-cli"


def run_cli(cli, args):
    res = subprocess.run([cli] + args, capture_output=True, text=True)
    if res.stdout:
        print(res.stdout.strip())
    if res.stderr:
        print(res.stderr.strip())
    return res.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sch", required=True)
    ap.add_argument("--pcb", required=True)
    ap.add_argument("--cli", default=None, help="Path to kicad-cli binary (auto-discovered if omitted)")
    ap.add_argument("--export-dir")
    ap.add_argument("--step-name", default="board.step")
    args = ap.parse_args()
    cli = args.cli or default_cli()

    tmp = tempfile.mkdtemp(prefix="pcb_audit_")
    erc_rpt = os.path.join(tmp, "erc.rpt")
    drc_rpt = os.path.join(tmp, "drc.rpt")

    rc_erc = run_cli(cli, ["sch", "erc", "--exit-code-violations", "-o", erc_rpt, args.sch])
    rc_drc = run_cli(cli, ["pcb", "drc", "--schematic-parity", "--exit-code-violations", "-o", drc_rpt, args.pcb])

    b = pcbnew.LoadBoard(os.path.abspath(args.pcb))
    widths = collections.Counter()
    vias = 0
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            vias += 1
        else:
            widths[(t.GetNetname(), round(pcbnew.ToMM(t.GetWidth()), 2))] += 1
    print(f"Vias: {vias} | Footprints: {len(list(b.Footprints()))}")
    for (net, w), cnt in sorted(widths.items()):
        print(f"  {net}: {w:.2f} mm ({cnt} segs)")
    for z in b.Zones():
        if not z.GetIsRuleArea():
            print(f"  Zone {b.GetLayerName(z.GetLayer())} net={z.GetNetname()} filled={z.IsFilled()}")

    if rc_erc != 0 or rc_drc != 0:
        raise SystemExit(f"AUDIT FAILED (ERC={rc_erc}, DRC={rc_drc})")

    if args.export_dir:
        exp = os.path.abspath(args.export_dir)
        gerb = os.path.join(exp, "gerbers")
        os.makedirs(gerb, exist_ok=True)
        assert run_cli(cli, ["pcb", "export", "step", "--subst-models", "--force", "-o", os.path.join(exp, args.step_name), args.pcb]) == 0
        assert run_cli(cli, ["pcb", "export", "gerbers", "-o", gerb + os.sep, args.pcb]) == 0
        assert run_cli(cli, ["pcb", "export", "drill", "-o", gerb + os.sep, args.pcb]) == 0
        assert run_cli(cli, ["pcb", "export", "pos", "--units", "mm", "-o", os.path.join(exp, "positions.csv"), args.pcb]) == 0

    print("ALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
