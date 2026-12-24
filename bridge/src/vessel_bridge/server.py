"""MCP server: look, home, move, look_at, status, stop, release.

The status poll in _wait doubles as the firmware heartbeat. If this process
dies or a call is cancelled mid-move, polling ends and the head stops itself.
"""
import asyncio
import math
import time

from mcp.server.fastmcp import FastMCP, Image
from mcp.server.fastmcp.exceptions import ToolError

from . import camera, config
from .camera import CameraError
from .link import HeadError, HeadLink

POLL_S = 0.25           # well inside the firmware's 1.5 s heartbeat
MOVE_TIMEOUT_S = 60     # covers all but the slowest long moves
HOME_TIMEOUT_S = 120

mcp = FastMCP("vessel", instructions=(
    "Vessel is Claude's body: a pan-tilt camera head on a desk. "
    "Angles are in degrees and 0, 0 is straight ahead. "
    "Call home once after power-up before moving. home sweeps both axes, so make sure "
    "the owner knows the head is about to move. "
    "If a fault is reported, tell the owner before homing again."))
link = HeadLink()
motion = asyncio.Lock()       # one motion at a time. stop and status do not take it.


async def _ask(cmd, **fields) -> dict:
    try:
        return await asyncio.to_thread(link.request, cmd, **fields)
    except HeadError as e:
        raise ToolError(str(e)) from e


async def _wait(done, timeout: float) -> dict:
    """Poll until done(status). Stops the head on timeout or cancel."""
    end = time.monotonic() + timeout
    try:
        while True:
            s = await _ask("status")
            if s["fault"]:
                raise ToolError(f"head stopped with fault: {s['fault']}")
            if done(s):
                return s
            if time.monotonic() > end:
                raise ToolError("motion took too long, so I stopped it")
            await asyncio.sleep(POLL_S)
    except BaseException:
        try:
            await asyncio.shield(asyncio.to_thread(link.request, "stop"))
        except (HeadError, asyncio.CancelledError):
            pass              # the firmware heartbeat covers this
        raise


def _arrived(s) -> bool:
    return not s["moving"] and not s["homing"]


async def _move(pan, tilt, speed) -> dict:
    fields = {k: v for k, v in (("pan", pan), ("tilt", tilt)) if v is not None}
    if not fields:
        raise ToolError("give pan, tilt or both")
    if not all(math.isfinite(v) for v in (*fields.values(), speed)):
        raise ToolError("angles and speed must be finite numbers")
    async with motion:
        r = await _ask("move", speed=speed, **fields)
        s = await _wait(_arrived, MOVE_TIMEOUT_S)
    reached = all(abs(s["joints"][j] - r["targets"][j]) < 0.2 for j in fields)
    return {"pose": s["joints"], "clamped": r["clamped"], "reached": reached}


async def _photo() -> Image:
    try:
        return Image(data=await asyncio.to_thread(camera.capture), format="jpeg")
    except CameraError as e:
        raise ToolError(str(e)) from e


@mcp.tool()
async def look() -> list:
    """Take one photo through the head camera. Does not move the head."""
    photo = await _photo()
    try:
        s = await asyncio.to_thread(link.request, "status")
        pose = s["joints"] if s["homed"] else "unknown, not homed"
    except HeadError as e:
        pose = f"unknown, {e}"
    return [photo, f"pose: {pose}"]


@mcp.tool()
async def home() -> dict:
    """Find the zero position of both axes. Needed once after power-up and after a fault.

    The head sweeps to its end switches and back to 0, 0. This can take a minute.
    """
    async with motion:
        await _ask("home")
        s = await _wait(_arrived, HOME_TIMEOUT_S)
    if not s["homed"]:
        raise ToolError("homing was stopped before it finished")
    return {"homed": True, "pose": s["joints"]}


@mcp.tool()
async def move(pan: float | None = None, tilt: float | None = None, speed: float = 0.5) -> dict:
    """Turn the head to an absolute angle in degrees and wait until it gets there.

    speed is a fraction of the maximum, 0.01 to 1. The firmware clamps angles to its
    limits and reports clamped when it does. reached is false if a stop cut the move short.
    """
    return await _move(pan, tilt, speed)


@mcp.tool()
async def look_at(x: float, y: float, speed: float = 0.5) -> list:
    """Center a point from the last photo, then take a new photo.

    x runs 0 (left) to 1 (right) and y runs 0 (top) to 1 (bottom). Only correct if the
    head has not moved since that photo.
    """
    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise ToolError("x and y must be between 0 and 1")
    s = await _ask("status")
    if not s["homed"]:
        raise ToolError("not homed: call home first")
    dpan, dtilt = angles_to(x, y)
    r = await _move(s["joints"]["pan"] + dpan, s["joints"]["tilt"] + dtilt, speed)
    return [await _photo(), f"pose: {r['pose']}, clamped: {r['clamped']}, reached: {r['reached']}"]


def angles_to(x: float, y: float) -> tuple[float, float]:
    """Pan and tilt change that centers image point x, y."""
    w, h = (int(v) for v in config.CAMERA_SIZE.split("x"))
    half = math.tan(math.radians(config.HFOV_DEG / 2))
    right = math.degrees(math.atan((2 * x - 1) * half))
    up = math.degrees(math.atan((1 - 2 * y) * half * h / w))
    return config.PAN_SIGN * right, config.TILT_SIGN * up


@mcp.tool()
async def status() -> dict:
    """Report the head's pose, homing, faults and limits, and whether the camera is plugged in."""
    out = {}
    try:
        r = await asyncio.to_thread(link.request, "status")
        out["head"] = {k: v for k, v in r.items() if k not in ("ok", "id")}
    except HeadError as e:
        out["head"] = str(e)
    try:
        out["camera"] = await asyncio.to_thread(camera.find_camera)
    except CameraError as e:
        out["camera"] = str(e)
    out["recent_events"] = list(link.events)
    return out


@mcp.tool()
async def stop() -> str:
    """Stop all motion now. The motors keep holding position."""
    await _ask("stop")
    return "stopped"


@mcp.tool()
async def release() -> str:
    """Turn the motors off so the head can be moved by hand. Needs home before the next move."""
    await _ask("release")
    return "motors off"


def main():
    mcp.run()


if __name__ == "__main__":
    main()
