// Vessel head firmware: two-axis pan-tilt on TMC2209 drivers.
// Line-delimited JSON over USB serial. See ../README.md for the protocol.
// All safety limits are enforced here, from config.h.

#include <Arduino.h>
#include <ArduinoJson.h>
#include <FastAccelStepper.h>
#include <TMCStepper.h>
#include "config.h"

FastAccelStepperEngine engine;
TMC2209Stepper panDrv(&Serial1, R_SENSE, PAN_ADDR);
TMC2209Stepper tiltDrv(&Serial1, R_SENSE, TILT_ADDR);

enum class Home { Idle, BackoffFirst, SeekFast, Backoff, SeekSlow, ToZero };

struct Axis {
  const char *name;
  FastAccelStepper *st;
  TMC2209Stepper *drv;
  uint16_t currentMa;
  int switchPin;
  float stepsPerDeg, minDeg, maxDeg, maxDps, accelDps2, homeDeg, searchDeg;
  bool homed;
  Home home;
  int32_t seekStart;
  uint8_t switchCount;   // debounce counter
};

Axis pan{"pan", nullptr, &panDrv, PAN_CURRENT_MA, PIN_PAN_SWITCH, PAN_STEPS_PER_DEG,
         PAN_MIN_DEG, PAN_MAX_DEG, PAN_MAX_SPEED_DPS, PAN_ACCEL_DPS2, PAN_HOME_DEG,
         PAN_HOME_SEARCH_DEG, false, Home::Idle, 0, 0};
Axis tilt{"tilt", nullptr, &tiltDrv, TILT_CURRENT_MA, PIN_TILT_SWITCH, TILT_STEPS_PER_DEG,
          TILT_MIN_DEG, TILT_MAX_DEG, TILT_MAX_SPEED_DPS, TILT_ACCEL_DPS2, TILT_HOME_DEG,
          TILT_HOME_SEARCH_DEG, false, Home::Idle, 0, 0};
Axis *axes[] = {&tilt, &pan};   // homing order: tilt first, then pan

// fault: empty means none. "heartbeat" is soft and clears on the next command.
// Every other fault stops all motion and needs a new home.
String fault;
bool homingActive = false;
uint8_t homingIndex = 0;
uint32_t lastCommandMs = 0;
uint32_t lastDriverPollMs = 0;
bool driversEnabled = false;

void enableDrivers(bool on) {
  driversEnabled = on;
  digitalWrite(PIN_ENABLE, on ? LOW : HIGH);
}

// ---------------- helpers ----------------
int32_t toSteps(const Axis &a, float deg) { return lroundf(deg * a.stepsPerDeg); }
float toDeg(const Axis &a, int32_t steps) { return steps / a.stepsPerDeg; }

void setSpeed(Axis &a, float dps) {
  uint32_t hz = (uint32_t)max(1.0f, dps * a.stepsPerDeg);
  a.st->setSpeedInHz(hz);
  a.st->setAcceleration((int32_t)(a.accelDps2 * a.stepsPerDeg));
}

bool switchPressed(const Axis &a) { return digitalRead(a.switchPin) == SWITCH_PRESSED_LEVEL; }

void send(JsonDocument &doc) {
  serializeJson(doc, Serial);
  Serial.println();
}

void sendEvent(const char *event, const char *detail = nullptr) {
  JsonDocument doc;
  doc["event"] = event;
  if (detail) doc["detail"] = detail;
  send(doc);
}

void stopAll() {
  for (Axis *a : axes) {
    a->st->stopMove();
    a->home = Home::Idle;
  }
  homingActive = false;
}

void raiseFault(const String &f) {
  if (fault.length() && fault != "heartbeat") return;   // keep the first hard fault
  bool hard = f != "heartbeat";
  if (hard) {
    for (Axis *a : axes) a->st->forceStop();
    for (Axis *a : axes) { a->home = Home::Idle; a->homed = false; }
    homingActive = false;
  } else {
    stopAll();
  }
  fault = f;
  sendEvent("fault", f.c_str());
}

bool hardFault() { return fault.length() && fault != "heartbeat"; }
bool allHomed() { return pan.homed && tilt.homed; }

void configureDriver(Axis &a) {
  TMC2209Stepper &d = *a.drv;
  d.begin();
  d.pdn_disable(true);         // UART on PDN pin
  d.I_scale_analog(false);     // current from register, not VREF
  d.mstep_reg_select(true);    // microsteps from register
  d.toff(4);
  d.blank_time(24);
  d.rms_current(a.currentMa, HOLD_FRACTION);
  d.microsteps(MICROSTEPS);
  d.intpol(true);
  d.pwm_autoscale(true);
  d.en_spreadCycle(false);     // stealthChop: quiet at these speeds
  d.GSTAT(0b111);              // clear reset and undervoltage flags
}

// ---------------- homing ----------------
void beginSeek(Axis &a, float dps) {
  setSpeed(a, dps);
  a.seekStart = a.st->getCurrentPosition();
  a.st->runBackward();
}

void startAxisHome(Axis &a) {
  a.homed = false;
  if (switchPressed(a)) {
    setSpeed(a, HOME_FAST_DPS);
    a.st->move(toSteps(a, HOME_BACKOFF_DEG * 2));
    a.home = Home::BackoffFirst;
  } else {
    beginSeek(a, HOME_FAST_DPS);
    a.home = Home::SeekFast;
  }
}

void startHoming() {
  fault = "";
  enableDrivers(true);
  for (Axis *a : axes) configureDriver(*a);
  for (Axis *a : axes) { a->homed = false; a->switchCount = 0; }
  homingActive = true;
  homingIndex = 0;
  startAxisHome(*axes[0]);
}

void updateAxisHome(Axis &a) {
  bool hit = switchPressed(a);
  float travelled = fabsf(toDeg(a, a.st->getCurrentPosition() - a.seekStart));
  switch (a.home) {
    case Home::BackoffFirst:
      if (!a.st->isRunning()) {
        if (hit) { raiseFault(String("switch_stuck_") + a.name); return; }
        beginSeek(a, HOME_FAST_DPS);
        a.home = Home::SeekFast;
      }
      break;
    case Home::SeekFast:
    case Home::SeekSlow:
      if (hit) {
        a.st->forceStopAndNewPosition(toSteps(a, a.homeDeg));
        if (a.home == Home::SeekFast) {
          setSpeed(a, HOME_FAST_DPS);
          a.st->move(toSteps(a, HOME_BACKOFF_DEG));
          a.home = Home::Backoff;
        } else {
          a.homed = true;
          setSpeed(a, a.maxDps * 0.5f);
          a.st->moveTo(0);
          a.home = Home::ToZero;
        }
      } else if (travelled > a.searchDeg) {
        raiseFault(String("home_not_found_") + a.name);
      }
      break;
    case Home::Backoff:
      if (!a.st->isRunning()) {
        if (hit) { raiseFault(String("switch_stuck_") + a.name); return; }
        beginSeek(a, HOME_SLOW_DPS);
        a.home = Home::SeekSlow;
      }
      break;
    case Home::ToZero:
      if (!a.st->isRunning()) a.home = Home::Idle;
      break;
    case Home::Idle:
      break;
  }
}

void updateHoming() {
  if (!homingActive) return;
  Axis &a = *axes[homingIndex];
  updateAxisHome(a);
  if (!homingActive) return;   // a fault ended it
  if (a.home == Home::Idle && a.homed) {
    homingIndex++;
    if (homingIndex < sizeof(axes) / sizeof(axes[0])) {
      startAxisHome(*axes[homingIndex]);
    } else {
      homingActive = false;
      sendEvent("homed");
    }
  }
}

// ---------------- safety checks ----------------
void checkSwitches() {
  // Outside homing, a pressed switch means the axis is past its soft limit
  // or the switch wiring is broken. Either way, stop.
  for (Axis *a : axes) {
    if (a->home != Home::Idle) { a->switchCount = 0; continue; }
    if (!a->homed) continue;
    a->switchCount = switchPressed(*a) ? a->switchCount + 1 : 0;
    if (a->switchCount >= 5) raiseFault(String("switch_") + a->name);
  }
}

void pollDrivers() {
  if (millis() - lastDriverPollMs < 250) return;
  lastDriverPollMs = millis();
  if (!driversEnabled) return;   // released, nothing to watch
  for (Axis *a : axes) {
    TMC2209Stepper &d = *a->drv;
    if (d.test_connection() != 0) { raiseFault(String("driver_uart_") + a->name); return; }
    uint8_t gstat = d.GSTAT();
    if (gstat & 0b100) {          // uv_cp: motor supply dropped (e-stop or brick off)
      d.GSTAT(0b100);
      raiseFault("motor_power");
      return;
    }
    if (gstat & 0b001) {          // driver reset: its settings are gone
      raiseFault(String("driver_reset_") + a->name);
      return;
    }
    if (d.ot()) { raiseFault(String("overtemp_") + a->name); return; }
    if (d.s2ga() || d.s2gb()) { raiseFault(String("short_") + a->name); return; }
  }
}

void checkHeartbeat() {
  if (millis() - lastCommandMs < HEARTBEAT_TIMEOUT_MS) return;
  bool active = homingActive;
  for (Axis *a : axes) active |= a->st->isRunning();
  if (!active) return;
  if (homingActive) {
    for (Axis *a : axes) { a->homed = false; a->home = Home::Idle; }
    homingActive = false;
  }
  raiseFault("heartbeat");
}

// ---------------- commands ----------------
void addJoints(JsonObject o, bool targets) {
  for (Axis *a : axes) {
    int32_t s = targets ? a->st->targetPos() : a->st->getCurrentPosition();
    o[a->name] = roundf(toDeg(*a, s) * 100) / 100;
  }
}

void cmdStatus(JsonDocument &r) {
  r["ok"] = true;
  r["homed"] = allHomed();
  r["homing"] = homingActive;
  bool moving = false;
  for (Axis *a : axes) moving |= a->st->isRunning();
  r["moving"] = moving;
  r["enabled"] = driversEnabled;
  if (fault.length()) r["fault"] = fault; else r["fault"] = nullptr;
  addJoints(r["joints"].to<JsonObject>(), false);
  addJoints(r["targets"].to<JsonObject>(), true);
  JsonObject sw = r["switches"].to<JsonObject>();   // true: pressed, or a broken wire
  for (Axis *a : axes) sw[a->name] = switchPressed(*a);
  JsonObject lim = r["limits"].to<JsonObject>();
  for (Axis *a : axes) {
    JsonArray l = lim[a->name].to<JsonArray>();
    l.add(a->minDeg);
    l.add(a->maxDeg);
  }
}

// Bench check: ask each driver to identify itself. Reads only, never enables
// a driver or moves an axis. Slow when a driver does not answer, so it is
// refused while anything runs.
void cmdDrivers(JsonDocument &r) {
  bool busy = homingActive;
  for (Axis *a : axes) busy |= a->st->isRunning();
  if (busy) { r["ok"] = false; r["error"] = "busy"; return; }
  r["ok"] = true;
  for (Axis *a : axes) {
    TMC2209Stepper &d = *a->drv;
    JsonObject o = r["drivers"][a->name].to<JsonObject>();
    uint32_t in = d.IOIN();
    bool found = !d.CRCerror && (in >> 24) == 0x21;   // 0x21: TMC2209
    o["found"] = found;
    if (!found) continue;
    o["en_pin"] = bool(in & 1);          // true: held off
    o["ms1"] = bool(in & (1 << 2));
    o["ms2"] = bool(in & (1 << 3));
    o["step_pin"] = bool(in & (1 << 7));
    o["dir_pin"] = bool(in & (1 << 9));
    o["writes"] = d.IFCNT();             // counts settings the driver accepted
    o["gstat"] = d.GSTAT();
  }
}

void cmdMove(JsonDocument &in, JsonDocument &r) {
  if (hardFault()) { r["ok"] = false; r["error"] = "fault"; r["fault"] = fault; return; }
  if (homingActive) { r["ok"] = false; r["error"] = "homing"; return; }
  if (!allHomed()) { r["ok"] = false; r["error"] = "not homed"; return; }

  float speed = in["speed"] | 0.5f;
  if (!(speed > 0)) speed = 0.5f;            // also catches NaN
  speed = constrain(speed, 0.01f, 1.0f);

  // Accept {"joint": "pan", "deg": 30} or {"pan": 30, "tilt": -10}.
  float req[2];
  bool has[2] = {false, false};
  for (int i = 0; i < 2; i++) {
    Axis &a = *axes[i];
    if (in[a.name].is<float>()) { req[i] = in[a.name].as<float>(); has[i] = true; }
    const char *j = in["joint"] | "";
    if (strcmp(j, a.name) == 0 && in["deg"].is<float>()) { req[i] = in["deg"].as<float>(); has[i] = true; }
  }
  if (!has[0] && !has[1]) { r["ok"] = false; r["error"] = "no joint given"; return; }

  bool clamped = false;
  for (int i = 0; i < 2; i++) {
    if (!has[i]) continue;
    Axis &a = *axes[i];
    float d = req[i];
    if (isnan(d)) { r["ok"] = false; r["error"] = "bad angle"; return; }
    float c = constrain(d, a.minDeg, a.maxDeg);
    if (c != d) clamped = true;
    setSpeed(a, a.maxDps * speed);
    a.st->moveTo(toSteps(a, c));
  }
  r["ok"] = true;
  r["clamped"] = clamped;
  addJoints(r["targets"].to<JsonObject>(), true);
}

void handleLine(const char *line) {
  JsonDocument in, r;
  DeserializationError err = deserializeJson(in, line);
  if (err) {
    r["ok"] = false;
    r["error"] = "bad json";
    send(r);
    return;
  }
  lastCommandMs = millis();
  if (fault == "heartbeat") fault = "";
  const char *cmd = in["cmd"] | "";
  if (!in["id"].isNull()) r["id"] = in["id"];

  if (!strcmp(cmd, "ping")) {
    r["ok"] = true;
  } else if (!strcmp(cmd, "status")) {
    cmdStatus(r);
  } else if (!strcmp(cmd, "drivers")) {
    cmdDrivers(r);
  } else if (!strcmp(cmd, "move")) {
    cmdMove(in, r);
  } else if (!strcmp(cmd, "stop")) {
    if (homingActive) for (Axis *a : axes) a->homed = false;
    stopAll();
    r["ok"] = true;
  } else if (!strcmp(cmd, "home")) {
    startHoming();
    r["ok"] = true;
    r["homing"] = true;
  } else if (!strcmp(cmd, "release")) {
    for (Axis *a : axes) a->st->forceStop();
    stopAll();
    enableDrivers(false);
    for (Axis *a : axes) a->homed = false;
    r["ok"] = true;
  } else {
    r["ok"] = false;
    r["error"] = "unknown cmd";
  }
  send(r);
}

void readSerial() {
  static char buf[256];
  static size_t len = 0;
  static bool overflow = false;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      buf[len] = 0;
      if (overflow) {
        Serial.println("{\"ok\":false,\"error\":\"line too long\"}");
      } else if (len) {
        handleLine(buf);
      }
      len = 0;
      overflow = false;
    } else if (len < sizeof(buf) - 1) {
      buf[len++] = c;
    } else {
      overflow = true;
    }
  }
}

// ---------------- setup and loop ----------------
FastAccelStepper *makeStepper(int stepPin, int dirPin, bool invert) {
  FastAccelStepper *s = engine.stepperConnectToPin(stepPin);
  if (!s) return nullptr;
  s->setDirectionPin(dirPin, !invert);
  return s;
}

void setup() {
  pinMode(PIN_ENABLE, OUTPUT);
  digitalWrite(PIN_ENABLE, HIGH);   // drivers off until homing
  pinMode(PIN_PAN_SWITCH, INPUT_PULLUP);
  pinMode(PIN_TILT_SWITCH, INPUT_PULLUP);

  Serial.begin(115200);
  Serial1.begin(115200, SERIAL_8N1, PIN_TMC_RX, PIN_TMC_TX);

  engine.init();
  pan.st = makeStepper(PIN_PAN_STEP, PIN_PAN_DIR, PAN_DIR_INVERT);
  tilt.st = makeStepper(PIN_TILT_STEP, PIN_TILT_DIR, TILT_DIR_INVERT);
  if (!pan.st || !tilt.st) {
    for (;;) { Serial.println("{\"event\":\"fault\",\"detail\":\"stepper_init\"}"); delay(1000); }
  }
  for (Axis *a : axes) configureDriver(*a);

  lastCommandMs = millis();
  sendEvent("ready");
}

void loop() {
  readSerial();
  updateHoming();
  checkSwitches();
  pollDrivers();
  checkHeartbeat();
}
