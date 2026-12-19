# Bridge

An MCP server on the host computer that exposes Vessel's body as tools.

## Tools (milestone 1)

| Tool | What it does |
|---|---|
| `look` | Returns a frame from the head webcam (read with ffmpeg) as an image. |
| `move` | Moves a joint (`pan` or `tilt`) to an angle. Firmware clamps it. |
| `look_at` | Moves pan and tilt together, then returns a frame. |
| `status` | Returns joint positions and any faults. |
| `stop` | Stops all motion. |

The bridge forwards commands to firmware over serial and sends a heartbeat. It does not enforce safety limits itself. Firmware does.
