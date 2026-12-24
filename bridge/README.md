# Bridge

An MCP server on the host computer that exposes Vessel's body as tools. Python, run with [uv](https://docs.astral.sh/uv/). Needs macOS and ffmpeg.

## Tools

| Tool | What it does |
|---|---|
| `look` | Takes one photo with the head camera. Works without the head connected. |
| `home` | Finds the zero position of both axes. Needed after power-up and after a fault. |
| `move` | Turns `pan`, `tilt` or both to an angle and waits for arrival. |
| `look_at` | Centers a point from the last photo (`x`, `y` from 0 to 1), then takes a new one. |
| `status` | Reports pose, faults, limits and whether the camera is plugged in. |
| `stop` | Stops all motion. Interrupts a move or a home. |
| `release` | Turns the motors off. |

Connecting never moves the head. Only `home`, `move` and `look_at` do.

## Safety

The bridge does not enforce limits. Firmware does. While the head moves, the bridge polls `status` every 0.25 s, and that poll is the firmware's heartbeat. If the bridge quits, the head stops within 1.5 s.

Photos go straight to Claude and are not saved to disk. The bridge uses only the camera whose name matches `VESSEL_CAMERA` and gives an error if it is not plugged in.

## Run it

```bash
claude mcp add vessel -- uv run --directory /path/to/vessel/bridge vessel-bridge
```

macOS asks for camera permission for the app that starts the bridge the first time `look` runs.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `VESSEL_PORT` | the one Espressif USB port | Serial port. Set it if several ESP32 boards are plugged in. |
| `VESSEL_CAMERA` | `SlimFit` | Part of the camera's name |
| `VESSEL_CAMERA_SIZE`, `VESSEL_CAMERA_FPS` | `1920x1080`, `30` | Capture mode |
| `VESSEL_IMAGE_WIDTH` | `1280` | Width of the photo Claude gets |
| `VESSEL_HFOV` | `70` | Horizontal field of view in degrees. A guess until measured. |
| `VESSEL_PAN_SIGN`, `VESSEL_TILT_SIGN` | `1`, `1` | Use `-1` if `look_at` turns the wrong way |

## Test

```bash
uv run pytest
```

The tests run the real server against a simulated head and a stand-in for ffmpeg. They never open a real camera or serial device.
