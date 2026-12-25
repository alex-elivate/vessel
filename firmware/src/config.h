// Vessel head: pins, mechanics and safety limits.
// Safety limits live here and only here. The bridge cannot change them.
#pragma once
#include <stdint.h>

// ---------------- pins (ESP32-S3 Super Mini) ----------------
// GPIO 0, 3, 45 and 46 are strapping pins and are not used.
constexpr int PIN_PAN_STEP = 4;
constexpr int PIN_PAN_DIR = 5;
constexpr int PIN_TILT_STEP = 6;
constexpr int PIN_TILT_DIR = 7;
constexpr int PIN_ENABLE = 8;        // both drivers, active low
constexpr int PIN_TMC_TX = 9;        // through 1 kOhm to the shared PDN_UART line
constexpr int PIN_TMC_RX = 10;       // straight to the PDN_UART line
constexpr int PIN_PAN_SWITCH = 11;   // switch NC contact to GND, internal pull-up
constexpr int PIN_TILT_SWITCH = 12;

// Switches are wired normally closed: the input reads LOW at rest and HIGH
// when pressed or when a wire breaks. A broken wire then stops homing
// instead of letting it run past the end.
constexpr bool SWITCH_PRESSED_LEVEL = 1;

// ---------------- drivers (BTT TMC2209, UART mode) ----------------
constexpr float R_SENSE = 0.11f;
constexpr uint8_t PAN_ADDR = 0;      // MS1 low, MS2 low
constexpr uint8_t TILT_ADDR = 1;     // MS1 high, MS2 low
constexpr uint16_t MICROSTEPS = 16;
constexpr uint16_t PAN_CURRENT_MA = 800;    // Creality 42-40 (MOONS C17HD2024-01N), rating not confirmed, one listing says 1 A
constexpr uint16_t TILT_CURRENT_MA = 600;   // 17HS12-1204S is rated 1.2 A
constexpr float HOLD_FRACTION = 0.5f;

// ---------------- mechanics ----------------
// 1.8 degree motors, GT2 20T on the motor, printed 80T (pan) and 60T (tilt).
constexpr float PAN_RATIO = 80.0f / 20.0f;
constexpr float TILT_RATIO = 60.0f / 20.0f;
constexpr float PAN_STEPS_PER_DEG = 200.0f * MICROSTEPS * PAN_RATIO / 360.0f;    // 35.56
constexpr float TILT_STEPS_PER_DEG = 200.0f * MICROSTEPS * TILT_RATIO / 360.0f;  // 26.67
// Flip if an axis turns the wrong way on the bench.
constexpr bool PAN_DIR_INVERT = false;
constexpr bool TILT_DIR_INVERT = false;

// ---------------- safety limits ----------------
// CAD clears pan to +/-150 (cable loop) and tilt to +/-45.
constexpr float PAN_MIN_DEG = -145.0f, PAN_MAX_DEG = 145.0f;
constexpr float TILT_MIN_DEG = -40.0f, TILT_MAX_DEG = 40.0f;
constexpr float PAN_MAX_SPEED_DPS = 90.0f;    // output degrees per second
constexpr float TILT_MAX_SPEED_DPS = 90.0f;
constexpr float PAN_ACCEL_DPS2 = 360.0f;
constexpr float TILT_ACCEL_DPS2 = 360.0f;
constexpr uint32_t HEARTBEAT_TIMEOUT_MS = 1500;   // stop if the bridge goes quiet

// ---------------- homing ----------------
// Each axis homes toward its negative end. The switch angle is where the
// switch trips, set on the bench by sliding the switch mount.
constexpr float PAN_HOME_DEG = -150.0f;
constexpr float TILT_HOME_DEG = -45.0f;
constexpr float HOME_FAST_DPS = 15.0f;
constexpr float HOME_SLOW_DPS = 3.0f;
constexpr float HOME_BACKOFF_DEG = 4.0f;
constexpr float PAN_HOME_SEARCH_DEG = 320.0f;   // give up after this much travel
constexpr float TILT_HOME_SEARCH_DEG = 110.0f;
