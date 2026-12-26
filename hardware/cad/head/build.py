"""Write the head's STLs and STEP assembly. Run from hardware/cad: uv run python -m head.build"""
from pathlib import Path

from build123d import Compound, export_step, export_stl

from head.model import DECK1, assembly
from solids import move

HERE = Path(__file__).parent

if __name__ == "__main__":
    parts = assembly()
    for name, body in parts.items():
        assert len(body.solids()) == 1 and body.shape.is_valid, name
        export_stl(body.solids()[0], str(HERE / f"{name}.stl"), tolerance=0.01, angular_tolerance=0.1)
        print(f"{name:20s} {body.volume:9.0f} mm3")
    move(parts["switch-mount"], -45, 0, DECK1)      # on the deck, for the assembly only
    shapes = []
    for name, body in parts.items():
        s = body.solids()[0]
        s.label = name
        shapes.append(s)
    export_step(Compound(label="vessel-head-v1", children=shapes), str(HERE / "vessel-head-v1.step"))
