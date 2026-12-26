# Head v1

![Head v1](vessel-head-v1.png)

- `model.py`: every part, in build123d (Python).
- `build.py`: writes the STLs and `vessel-head-v1.step`.
- `check.py`: collision check with the motors, pulleys, screw heads and gaskets modeled. Run it after any change to `model.py`.
- `*.stl`: one file per printed part, in assembly position.
- `vessel-head-v1.step`: the whole assembly, for any CAD program.
- `vessel-head-v1.f3d`: the last Fusion version, 2026-12-25. Kept for reference, not updated.
- `temp-pins.py`, `temp-pins.stl`, `temp-pins-small.stl`: printed stand-ins for the 8 mm steel pins, laid out for printing. Four sizes, 7.7 to 8.0 mm.

Run from `hardware/cad`:

```bash
uv run python -m head.build
uv run python -m head.check
```

Print orientations, hardware, belts and print status live in the LLM-Wiki vault: `wiki/projects/personal/vessel/head-v1.md`.
