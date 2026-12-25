# Firmware

Code on the ESP32-S3 Super Mini. PlatformIO with the Arduino framework, FastAccelStepper for step pulses, TMCStepper for the TMC2209 drivers, ArduinoJson for the protocol.

```bash
pio run              # build
pio run -t upload    # flash over USB
pio device monitor   # talk to it by hand
```

Pins, gear ratios, currents and all safety limits are in `src/config.h`. The bridge cannot change them.

## Wiring

| ESP32-S3 pin | Goes to |
|---|---|
| GPIO 4, 5 | Pan driver STEP, DIR |
| GPIO 6, 7 | Tilt driver STEP, DIR |
| GPIO 8 | EN on both drivers (low = on) |
| GPIO 9 (TX) | 1 kOhm resistor, then the shared PDN_UART line of both drivers |
| GPIO 10 (RX) | The shared PDN_UART line directly |
| GPIO 11 | Pan home switch, NC contact (other side to GND) |
| GPIO 12 | Tilt home switch, NC contact (other side to GND) |
| 3V3, GND | Driver VIO and logic ground |

Driver UART addresses: pan MS1 low, MS2 low (address 0). Tilt MS1 high, MS2 low (address 1).

On the BigTreeTech TMC2209 V1.3 boards used here, PDN_UART is the pin labelled RX. The pin labelled TX is not connected unless R10 is bridged, so leave it empty. CLK is pulled low on the board, leave it empty. EN is pulled up to VIO, so a driver stays off until the ESP32 pulls EN low.

On a breadboard, put the EN to DIR row in row e and the VM to GND row in row h. The two extra pins (INDEX and DIAG) then sit over the center gap. In row d, INDEX would connect to EN.

Switches use the normally closed contact, so a broken wire reads as pressed and stops the axis instead of letting it run on.

Motor power is the 24 V brick, through the hardware e-stop switch, to VM on both drivers with a 47 uF capacitor at each. Join the 24 V ground to the ESP32 ground.

## Behavior

- Drivers stay off at power-up. Nothing moves until the bridge sends `home`.
- `home` homes tilt, then pan. Each axis runs toward its negative end, touches the switch fast, backs off, touches it again slowly, then goes to 0.
- `move` is refused until both axes are homed. Every target is clamped to the limits in `config.h`.
- If no line arrives for 1.5 s while anything is moving, motion stops with fault `heartbeat`. The next command clears it.
- These faults stop all motion and need a new `home`: `motor_power` (24 V lost, for example the e-stop), `driver_uart_*`, `driver_reset_*`, `overtemp_*`, `short_*`, `switch_*` (a switch pressed outside homing), `home_not_found_*`, `switch_stuck_*`.

## Serial protocol

One JSON object per line, 115200 baud over native USB. Any request may carry an `id`, which the reply echoes.

| Request | Reply |
|---|---|
| `{"cmd":"ping"}` | `{"ok":true}` |
| `{"cmd":"home"}` | `{"ok":true,"homing":true}`, then the event `{"event":"homed"}` |
| `{"cmd":"move","pan":30,"tilt":-10,"speed":0.5}` | `{"ok":true,"clamped":false,"targets":{"tilt":-10,"pan":30}}` |
| `{"cmd":"move","joint":"pan","deg":30}` | Same as above, one joint |
| `{"cmd":"stop"}` | `{"ok":true}`. Stopping during homing cancels the home. |
| `{"cmd":"release"}` | `{"ok":true}`. Drivers off. Needs a new `home`. |
| `{"cmd":"status"}` | `{"ok":true,"homed":true,"homing":false,"moving":false,"enabled":true,"fault":null,"joints":{...},"targets":{...},"switches":{"tilt":false,"pan":false},"limits":{"tilt":[-40,40],"pan":[-145,145]}}` |
| `{"cmd":"drivers"}` | `{"ok":true,"drivers":{"tilt":{"found":false},"pan":{"found":true,"en_pin":true,...}}}`. Bench check over UART. Reads only, and is refused while anything moves. |

`speed` is a fraction of the axis maximum, 0.01 to 1. The default is 0.5.

Unprompted events: `{"event":"ready"}` at boot, `{"event":"homed"}`, `{"event":"fault","detail":"..."}`.

## Bench setup

1. Flash, open the monitor, and check that `status` answers with `"enabled":false`. No 24 V needed. Press each home switch by hand and check that `switches` shows it. An unwired switch reads `true`.
2. With the belts off, send `home` and check each motor turns toward its switch. Flip `PAN_DIR_INVERT` or `TILT_DIR_INVERT` if not.
3. With the belts on, slide each switch mount so the switch trips at the angle in `PAN_HOME_DEG` (-150) and `TILT_HOME_DEG` (-45).
4. Send moves to the limits and check nothing touches.
