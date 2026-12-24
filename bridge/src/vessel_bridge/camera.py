"""One frame from the head camera, through ffmpeg. Nothing is written to disk."""
import re
import subprocess

from . import config


class CameraError(Exception):
    pass


def list_cameras() -> list[str]:
    """Names of video devices. Does not turn any camera on."""
    try:
        out = subprocess.run(
            [config.FFMPEG, "-hide_banner", "-f", "avfoundation", "-list_devices", "true", "-i", ""],
            capture_output=True, text=True, timeout=10).stderr
    except FileNotFoundError as e:
        raise CameraError("ffmpeg is not installed") from e
    except subprocess.TimeoutExpired as e:
        raise CameraError("listing cameras timed out") from e
    video = out.split("audio devices")[0]
    return re.findall(r"\] \[\d+\] (.+)", video)


def find_camera() -> str:
    """The head camera only. Never falls back to another camera, such as the Mac's own."""
    names = list_cameras()
    hits = [n for n in names if config.CAMERA.lower() in n.lower()]
    if len(hits) != 1:
        raise CameraError(f"expected one camera matching '{config.CAMERA}', found "
                          f"{hits or 'none'} among {names}")
    return hits[0]


def capture() -> bytes:
    """A JPEG taken about a second after the camera starts, once exposure settles."""
    cmd = [config.FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "avfoundation",
           "-framerate", config.CAMERA_FPS, "-video_size", config.CAMERA_SIZE,
           "-i", f"{find_camera()}:none", "-ss", "1", "-frames:v", "1",
           "-vf", f"scale={config.IMAGE_WIDTH}:-2", "-q:v", "4",
           "-c:v", "mjpeg", "-f", "image2pipe", "pipe:1"]
    try:
        p = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=15)
    except subprocess.TimeoutExpired as e:
        raise CameraError("the camera did not answer. Check that macOS lets this app use it") from e
    if p.returncode or not p.stdout.startswith(b"\xff\xd8"):
        raise CameraError(f"capture failed: {p.stderr.decode(errors='replace').strip()[-400:]}")
    return p.stdout
