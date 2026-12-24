"""Bridge settings, all from environment variables.

There are no safety limits here. Those live in firmware/src/config.h.
"""
import os

PORT = os.environ.get("VESSEL_PORT")                      # default: find the one Espressif port
CAMERA = os.environ.get("VESSEL_CAMERA", "SlimFit")       # part of the camera's name
CAMERA_SIZE = os.environ.get("VESSEL_CAMERA_SIZE", "1920x1080")
CAMERA_FPS = os.environ.get("VESSEL_CAMERA_FPS", "30")
IMAGE_WIDTH = int(os.environ.get("VESSEL_IMAGE_WIDTH", "1280"))
FFMPEG = os.environ.get("VESSEL_FFMPEG", "ffmpeg")

# Used by look_at only. Both are guesses until measured on the bench.
HFOV_DEG = float(os.environ.get("VESSEL_HFOV", "70"))
# +1 if positive pan turns the view right, -1 if left.
PAN_SIGN = float(os.environ.get("VESSEL_PAN_SIGN", "1"))
# +1 if positive tilt turns the view up, -1 if down.
TILT_SIGN = float(os.environ.get("VESSEL_TILT_SIGN", "1"))
