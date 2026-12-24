#!/bin/sh
# Stands in for ffmpeg so tests never turn on a real camera.
case "$*" in
  *-list_devices*)
    echo "[AVFoundation indev @ 0x1] AVFoundation video devices:" >&2
    echo "[AVFoundation indev @ 0x1] [0] MacBook Camera" >&2
    [ -z "$NO_HEAD_CAMERA" ] && echo "[AVFoundation indev @ 0x1] [1] SlimFit Camera" >&2
    echo "[AVFoundation indev @ 0x1] AVFoundation audio devices:" >&2
    echo "[AVFoundation indev @ 0x1] [0] SlimFit Mic" >&2
    exit 1 ;;
  *"SlimFit Camera:none"*) printf '\377\330fake jpeg' ;;
  *) echo "unexpected: $*" >&2; exit 1 ;;
esac
