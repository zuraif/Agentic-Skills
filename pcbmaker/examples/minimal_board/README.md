# Minimal Board Smoke-Test Fixture

Use this fixture to verify `preflight.py` and `inspect_footprints.py`:

```bash
python pcbmaker/scripts/preflight.py --project-dir pcbmaker/examples/minimal_board
```

With KiCad's bundled Python (`kicad_python` from `preflight.py` output):

```bash
<kicad_python> pcbmaker/scripts/inspect_footprints.py pcbmaker/examples/minimal_board Custom:MinimalPad_1x02
```
