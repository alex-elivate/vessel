# Firmware

Code on the ESP32-S3.

## Toolchain

PlatformIO with the Arduino framework, on an ESP32-S3 Super Mini. Libraries: FastAccelStepper for step generation and TMCStepper for driver configuration over UART.

The board's native USB appears on the host as a serial port. Commands and JSON replies use it. The camera is a USB webcam read by the bridge, so firmware does not handle images.

## Responsibilities

- Home both axes at power-up. Refuse `move` until homing succeeds.
- Drive the motors to requested positions.
- Clamp every request to joint limits and speed limits before acting.
- Stop all motion if no command or heartbeat arrives from the bridge within a timeout.
- Report position, load, and fault state.

## Serial protocol (draft)

Line-delimited JSON over USB serial.

```
-> {"cmd": "move", "joint": "pan", "deg": 30, "speed": 0.5}
<- {"ok": true, "joint": "pan", "deg": 30}
-> {"cmd": "status"}
<- {"ok": true, "joints": {"pan": 30, "tilt": 0}, "fault": null}
-> {"cmd": "stop"}
<- {"ok": true}
-> {"cmd": "home"}
<- {"ok": true, "homed": true}
```
