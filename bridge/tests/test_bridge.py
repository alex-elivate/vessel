import asyncio
import base64
import json
import os
import sys
import time
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

sys.path.insert(0, str(Path(__file__).parent))
from fake_head import FakeHead  # noqa: E402

from vessel_bridge import config, server  # noqa: E402


@pytest.fixture
def head():
    h = FakeHead()
    yield h
    h.running = False


def run(head, script, **env):
    """Start the real server as a client would, over stdio, and run script(call, session)."""
    async def go():
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "vessel_bridge.server"],
            env={**os.environ, "VESSEL_PORT": head.port if head else "/dev/none",
                 "VESSEL_CAMERA": "SlimFit",
                 "VESSEL_FFMPEG": str(Path(__file__).parent / "fake_ffmpeg.sh"), **env})
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()

            async def call(name, **args):
                return await s.call_tool(name, args)
            await script(call, s)
    asyncio.run(asyncio.wait_for(go(), 30))


def data(result):
    assert not result.isError, result.content
    return json.loads(result.content[0].text)


def error(result):
    assert result.isError
    return result.content[0].text


def test_tools_and_home_then_move(head):
    async def script(call, s):
        names = {t.name for t in (await s.list_tools()).tools}
        assert names == {"look", "home", "move", "look_at", "status", "stop", "release"}
        assert "home" not in head.seen           # connecting never moves the head
        assert "not homed" in error(await call("move", pan=10))
        assert data(await call("home"))["pose"] == {"tilt": 0, "pan": 0}
        r = data(await call("move", pan=30, tilt=-10, speed=1))
        assert r == {"pose": {"tilt": -10, "pan": 30}, "clamped": False, "reached": True}
        r = data(await call("move", tilt=80, speed=1))
        assert r["clamped"] and r["pose"]["tilt"] == 40
        assert "give pan" in error(await call("move"))
    run(head, script)


def test_long_move_outlives_heartbeat(head):
    async def script(call, s):
        await call("home")
        r = data(await call("move", pan=100, speed=0.4))   # about 2.8 s
        assert r["reached"]
    run(head, script)


def test_stop_interrupts_move(head):
    async def script(call, s):
        await call("home")
        task = asyncio.create_task(call("move", pan=140, speed=0.3))
        await asyncio.sleep(0.8)
        assert not (await call("stop")).isError
        r = data(await task)
        assert not r["reached"] and 5 < r["pose"]["pan"] < 60
    run(head, script)


def test_fault_is_reported(head):
    async def script(call, s):
        await call("home")
        task = asyncio.create_task(call("move", pan=140, speed=0.3))
        await asyncio.sleep(0.5)
        head.raise_fault("motor_power")
        assert "motor_power" in error(await task)
        st = data(await call("status"))
        assert st["head"]["fault"] == "motor_power" and not st["head"]["homed"]
        assert st["recent_events"][-1]["detail"] == "motor_power"
    run(head, script)


def test_head_stops_when_bridge_dies(head):
    async def script(call, s):
        await call("home")
        asyncio.create_task(call("move", pan=140, speed=0.1))
        await asyncio.sleep(0.5)
    run(head, script)
    time.sleep(2)
    assert not head.moving() and head.pos["pan"] < 60


def test_look_and_look_at(head):
    async def script(call, s):
        r = await call("look")
        assert base64.b64decode(r.content[0].data).startswith(b"\xff\xd8")
        assert "not homed" in r.content[1].text
        await call("home")
        r = await call("look_at", x=1, y=0.5, speed=1)
        assert r.content[0].type == "image" and "'pan': 35.0" in r.content[1].text
        assert "between 0 and 1" in error(await call("look_at", x=500, y=2))
    run(head, script)


def test_no_head_and_no_camera():
    async def script(call, s):
        st = data(await call("status"))
        assert "cannot open" in st["head"] and "SlimFit" in st["camera"]
        assert "expected one camera" in error(await call("look"))   # never the Mac's camera
        assert "cannot open" in error(await call("stop"))
    run(None, script, NO_HEAD_CAMERA="1")


def test_cancelled_move_stops_head(head, monkeypatch):
    monkeypatch.setattr(config, "PORT", head.port)

    async def go():
        await server.home()
        t = asyncio.create_task(server.move(pan=140, speed=0.2))
        await asyncio.sleep(0.6)
        t.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t
        await asyncio.sleep(0.3)
    asyncio.run(go())
    server.link.close()
    assert head.seen[-1] == "stop" and not head.moving()


def test_image_angles():
    assert server.angles_to(0.5, 0.5) == (0, 0)
    pan, tilt = server.angles_to(1, 0)
    assert pan == pytest.approx(35) and 20 < tilt < 23
