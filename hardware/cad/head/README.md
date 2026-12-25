# Head v1

![Head v1](vessel-head-v1.png)

- `vessel-head-v1.py`: the Fusion script that builds every part.
- `vessel-head-v1.f3d`: all parts in assembly position.
- `*.stl`: one file per printed part, in assembly position.

Print orientations, hardware, belts and print status live in the LLM-Wiki vault: `wiki/projects/personal/vessel/head-v1.md`.
- `check-hardware.py`: collision check with the motors, pulleys, screw heads and gaskets modeled. Run it in Fusion after any change to `vessel-head-v1.py`.
- `pan-motor-spacer-3mm.stl`: ABS spacer, same outline as the gasket. Goes between the TPU gasket and the pan motor when its shaft is 26 to 28 mm long, so the tip stays under the turntable. Use M3 x 14 screws.
