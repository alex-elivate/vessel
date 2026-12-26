# Vessel

A physical body for Claude.

Vessel is a small robot that Claude can see through and move, controlled as a set of tools over MCP.
The goal is to start with the smallest body that can perceive and act, then add to it.

## Architecture

```
Claude  <-- MCP -->  bridge/  <-- USB serial -->  firmware/  <-->  motors, sensors
(decides)            (tools on the host)          (microcontroller)  (hardware/)
```

- **bridge/**: an MCP server on the host computer. It exposes the body as tools (`look`, `move`, `look_at`, `status`, `stop`) and talks to the microcontroller.
- **firmware/**: code on the microcontroller. It drives the motors and reads the sensors, and it enforces all safety limits.
- **hardware/**: parts list, wiring, and CAD.
- **docs/**: pointers to the project records.

Safety rule: joint limits, speed limits, and the stop behavior live in firmware. The bridge and Claude can request motion but cannot override those limits.

## Milestones

1. **Head.** A pan-tilt camera on two NEMA 17 steppers. Claude can look around and see. This is the smallest useful body.
2. **Reach.** Add an arm or a gripper so Claude can touch and move objects.
3. **Move.** Add a base so Claude can change location.

Each milestone should work end to end (Claude calls a tool, hardware moves, Claude sees the result) before the next one starts.

## Status

Milestone 1 (the head) is printed and waiting for the last bought parts. Firmware is written and builds. The bridge is written and passes its tests against a simulated head. Neither has run on real hardware yet.

![Head v1](hardware/cad/head/vessel-head-v1.png)

Printed parts are in `hardware/cad/head/`. They are modeled in Python with build123d. Rebuild them from `hardware/cad` with `uv run python -m head.build`.

## Records

Design decisions, inventory and budget are kept in the owner's private notes, not in this repo.

## License

MIT. See [LICENSE](LICENSE).
