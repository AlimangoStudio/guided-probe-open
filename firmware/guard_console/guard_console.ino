// Fail-closed ESP32 USB-serial command demonstrator. UNVERIFIED on physical ESP32.
// No analog driver, relay mapping or source/load capability is commissioned.
// Do not wire it to power hardware. No GPIO is asserted by this sketch.
#include <Arduino.h>
#include <math.h>

static char line[193];
static size_t used = 0;
static bool overflowed = false;
static String errorText = "0,No error";
static uint32_t lastLease = 0;
static bool leased = false;
static const uint32_t LEASE_MS = 500;

static void fault(const char *reason) {
  leased = false;
  errorText = String("-221,") + reason;
}

static void execute(char *command) {
  String c(command);
  c.trim();
  c.toUpperCase();
  if (c == "*IDN?") Serial.println("GuidedProbe,GUARD_DEMO,UNCOMMISSIONED,0.1");
  else if (c == "SYST:VERS?") Serial.println("0.1");
  else if (c == "SYST:CAP?") Serial.println("{\"commissioned\":false,\"measure\":[],\"source\":false,\"load\":false,\"discharge\":false}");
  else if (c == "SYST:ERR?") { Serial.println(errorText); errorText = "0,No error"; }
  else if (c == "*RST" || c == "ABOR" || c == "OUTP OFF" || c == "LOAD OFF") {
    fault("Uncommissioned: all energy functions disabled");
    Serial.println("OFF");
  }
  else if (c == "*TST?") Serial.println("1,Hardware not commissioned");
  else if (c == "SYST:STAT?") Serial.println("SAFE_UNCOMMISSIONED");
  else {
    // Includes lease, heartbeat, arbitrary registers and every ON/setpoint.
    // Never acknowledge unsupported functions as if they were implemented.
    fault("Unsupported or uncommissioned command");
    Serial.println("ERROR,-221");
  }
}

void setup() {
  Serial.begin(115200);
  fault("Hardware not commissioned");
}

void loop() {
  // Future hardware driver must implement direct STOP/watchdog/relay supervision.
  // This console provides no such claim and cannot acquire an energy lease.
  if (leased && uint32_t(millis() - lastLease) > LEASE_MS) fault("Lease expired");
  while (Serial.available()) {
    char c = char(Serial.read());
    if (c == '\n') {
      if (overflowed) { fault("Line too long"); Serial.println("ERROR,-102"); }
      else { line[used] = '\0'; execute(line); }
      used = 0; overflowed = false;
    } else if (c != '\r') {
      if (used < sizeof(line)-1 && c >= 32 && c <= 126 && !overflowed) line[used++] = c;
      else overflowed = true;
    }
  }
}
