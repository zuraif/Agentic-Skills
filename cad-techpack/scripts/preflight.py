"""Cross-platform preflight check for cad-techpack dependencies.

Verifies Python packages (cadquery, trimesh, ezdxf, typst, pypdfium2, vtk, OCP,
numpy) and optional external binaries (typst CLI, pdftoppm), outputs JSON, and
prints exact pip/system install commands for anything missing.

Usage:
  python scripts/preflight.py [--require-all]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import sys

REQUIRED_PACKAGES = {
    "cadquery": "cadquery",
    "OCP": "cadquery-ocp",
    "trimesh": "trimesh",
    "ezdxf": "ezdxf",
    "typst": "typst",
    "pypdfium2": "pypdfium2",
    "vtk": "vtk",
    "numpy": "numpy",
}


def check_packages() -> dict[str, bool]:
    return {mod: importlib.util.find_spec(mod) is not None for mod in REQUIRED_PACKAGES}


def check_binaries() -> dict[str, str | None]:
    return {
        "typst": shutil.which("typst"),
        "pdftoppm": shutil.which("pdftoppm"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="cad-techpack dependency preflight check")
    ap.add_argument(
        "--require-all",
        action="store_true",
        help="Also exit non-zero if optional external binaries (pdftoppm) are missing",
    )
    args = ap.parse_args()

    packages = check_packages()
    binaries = check_binaries()

    missing_pkgs = [REQUIRED_PACKAGES[m] for m, ok in packages.items() if not ok]
    missing_bins = [b for b, path in binaries.items() if path is None]

    install_commands: list[str] = []
    if missing_pkgs:
        install_commands.append(f"{sys.executable} -m pip install " + " ".join(missing_pkgs))
    if "pdftoppm" in missing_bins and not packages.get("pypdfium2", False):
        sys_name = platform.system()
        if sys_name == "Windows":
            install_commands.append("winget install oschwartz10612.Poppler")
        elif sys_name == "Darwin":
            install_commands.append("brew install poppler")
        else:
            install_commands.append("sudo apt-get install -y poppler-utils")

    report = {
        "platform": platform.system(),
        "python": sys.executable,
        "python_packages": packages,
        "binaries": binaries,
        "missing": missing_pkgs + missing_bins,
        "install_commands": install_commands,
        "ready": len(missing_pkgs) == 0 and (not args.require_all or len(missing_bins) == 0),
    }
    print(json.dumps(report, indent=2))
    if install_commands:
        print("\nInstall missing dependencies with:", file=sys.stderr)
        for cmd in install_commands:
            print(f"  {cmd}", file=sys.stderr)
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
