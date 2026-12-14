"""Cross-platform preflight check for KiCad 8+ PCB automation.

Checks for open KiCad lock files (~*.lck), running KiCad processes, and
auto-discovers kicad-cli, KiCad's bundled Python (pcbnew), Java, FreeRouting JAR,
and standard KiCad footprint libraries across Windows, macOS, and Linux.

Usage:
  python scripts/preflight.py --project-dir <path> [--require-routing]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def find_locks(project_dir: Path) -> list[str]:
    """Find KiCad lock files (~*.lck) recursively under project_dir."""
    if not project_dir.exists():
        return []
    return sorted(str(p) for p in project_dir.rglob("~*.lck"))


def find_running_processes() -> list[str]:
    """Detect running kicad, pcbnew, or eeschema processes cross-platform."""
    system = platform.system()
    targets = ("kicad", "pcbnew", "eeschema")
    found: list[str] = []

    if system == "Windows":
        try:
            res = subprocess.run(
                ["tasklist", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            for line in res.stdout.splitlines():
                proc = line.split(",")[0].strip('"').lower()
                for t in targets:
                    if proc in (f"{t}.exe", t):
                        found.append(proc)
        except Exception:
            pass
    else:
        for t in targets:
            try:
                res = subprocess.run(
                    ["pgrep", "-x", t],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if res.returncode == 0 and res.stdout.strip():
                    found.append(t)
            except Exception:
                pass
    return sorted(set(found))


def _first_existing(candidates: list[Path]) -> str | None:
    for p in candidates:
        if p.is_file():
            return str(p)
    return None


def _first_existing_dir(candidates: list[Path]) -> str | None:
    for p in candidates:
        if p.is_dir():
            return str(p)
    return None


def discover_tools() -> dict[str, str | None]:
    """Auto-discover KiCad CLI, KiCad Python, Java, FreeRouting JAR, and footprints."""
    system = platform.system()
    home = Path.home()

    # 1. kicad-cli
    kicad_cli = shutil.which("kicad-cli")
    if not kicad_cli:
        cli_candidates: list[Path] = []
        if system == "Windows":
            for ver in ("9.0", "8.0", "7.0"):
                cli_candidates.extend([
                    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "KiCad" / ver / "bin" / "kicad-cli.exe",
                    Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "KiCad" / ver / "bin" / "kicad-cli.exe",
                ])
        elif system == "Darwin":
            cli_candidates.append(Path("/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"))
        else:
            cli_candidates.extend([Path("/usr/bin/kicad-cli"), Path("/usr/local/bin/kicad-cli")])
        kicad_cli = _first_existing(cli_candidates)

    # 2. KiCad bundled Python (has pcbnew)
    kicad_python: str | None = None
    py_candidates: list[Path] = []
    if system == "Windows":
        for ver in ("9.0", "8.0", "7.0"):
            py_candidates.extend([
                Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "KiCad" / ver / "bin" / "python.exe",
                Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "KiCad" / ver / "bin" / "python.exe",
            ])
        kicad_python = _first_existing(py_candidates)
    elif system == "Darwin":
        py_candidates.append(
            Path("/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3")
        )
        kicad_python = _first_existing(py_candidates)
    else:
        for exe in ("python3", "python"):
            p = shutil.which(exe)
            if p:
                try:
                    chk = subprocess.run([p, "-c", "import pcbnew"], capture_output=True, timeout=5)
                    if chk.returncode == 0:
                        kicad_python = p
                        break
                except Exception:
                    pass

    # 3. Java
    java_bin = shutil.which("java")
    if not java_bin and system == "Windows":
        for base in (os.environ.get("ProgramFiles", ""), os.environ.get("LOCALAPPDATA", "")):
            if base:
                for match in glob.glob(str(Path(base) / "**" / "bin" / "java.exe"), recursive=False):
                    java_bin = match
                    break

    # 4. FreeRouting JAR
    jar_candidates: list[Path] = []
    if system == "Windows":
        for docs in (home / "Documents", home / "OneDrive" / "Documents"):
            for ver in ("9.0", "8.0", "7.0"):
                jar_candidates.extend(
                    sorted(docs.glob(f"KiCad/{ver}/3rdparty/plugins/**/freerouting*.jar"), reverse=True)
                )
    elif system == "Darwin":
        for ver in ("9.0", "8.0", "7.0"):
            jar_candidates.extend(
                sorted(
                    (home / "Documents" / "KiCad" / ver / "3rdparty" / "plugins").glob("**/freerouting*.jar"),
                    reverse=True,
                )
            )
    else:
        for base in (home / ".local" / "share" / "kicad", home / "Documents" / "KiCad"):
            jar_candidates.extend(sorted(base.glob("**/freerouting*.jar"), reverse=True))
    freerouting_jar = _first_existing(jar_candidates)

    # 5. Standard footprints directory
    fp_candidates: list[Path] = []
    for env_key in ("KICAD9_FOOTPRINT_DIR", "KICAD8_FOOTPRINT_DIR", "KICAD_FOOTPRINT_DIR"):
        if os.environ.get(env_key):
            fp_candidates.append(Path(os.environ[env_key]))
    if system == "Windows":
        for ver in ("9.0", "8.0", "7.0"):
            fp_candidates.extend([
                Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "KiCad" / ver / "share" / "kicad" / "footprints",
                Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "KiCad" / ver / "share" / "kicad" / "footprints",
            ])
    elif system == "Darwin":
        fp_candidates.append(Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"))
    else:
        fp_candidates.extend([
            Path("/usr/share/kicad/footprints"),
            Path("/usr/local/share/kicad/footprints"),
        ])
    footprints_dir = _first_existing_dir(fp_candidates)

    return {
        "kicad_cli": kicad_cli,
        "kicad_python": kicad_python,
        "java": java_bin,
        "freerouting_jar": freerouting_jar,
        "footprints_dir": footprints_dir,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="KiCad PCB automation preflight check")
    ap.add_argument("--project-dir", default=".", help="KiCad project directory to scan for ~*.lck files")
    ap.add_argument(
        "--require-routing",
        action="store_true",
        help="Treat java and freerouting_jar as required tools (exit non-zero if missing)",
    )
    args = ap.parse_args()

    project_dir = Path(args.project_dir).resolve()
    locks = find_locks(project_dir)
    running_processes = find_running_processes()
    tools = discover_tools()

    required = ["kicad_cli", "kicad_python"]
    if args.require_routing:
        required.extend(["java", "freerouting_jar"])

    missing = [name for name, val in tools.items() if val is None]
    blocked_by_tools = [name for name in required if tools.get(name) is None]

    report = {
        "platform": platform.system(),
        "project_dir": str(project_dir),
        "locks": locks,
        "running_processes": running_processes,
        "tools": tools,
        "missing": missing,
        "ready": not locks and not running_processes and not blocked_by_tools,
    }
    print(json.dumps(report, indent=2))
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
