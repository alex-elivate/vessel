# Head v1

![Head v1](vessel-head-v1.png)

- `vessel-head-v1.py`: the Fusion script that builds every part.
- `vessel-head-v1.f3d`: all parts in assembly position.
- `vessel-head-v1.step`: the same assembly in an open format, for any other CAD program.
- `*.stl`: one file per printed part, in assembly position.
- `temp-pins.py`, `temp-pins.stl`: printed stand-ins for the 8 mm steel pins, laid out for printing. Plain Python, no Fusion.

Print orientations, hardware, belts and print status live in the LLM-Wiki vault: `wiki/projects/personal/vessel/head-v1.md`.
- `check-hardware.py`: collision check with the motors, pulleys, screw heads and gaskets modeled. Run it in Fusion after any change to `vessel-head-v1.py`.
