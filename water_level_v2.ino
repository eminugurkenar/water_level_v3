// Battery-powered water level sensor: measures the distance to the water surface
// with an HC-SR04, reports it over Zigbee, then deep sleeps. Every wake runs
// setup() from the top; loop() is never reached.

#include "Zigbee.h"

#define ZIGBEE_WATER_LEVEL_ENDPOINT 9
ZigbeeAnalog zbWaterLevel = ZigbeeAnalog(ZIGBEE_WATER_LEVEL_ENDPOINT);

// pwrPin drives a low-side MOSFET that switches the sensor's power, so it draws
// nothing while the ESP32 sleeps.
// Pins (v2 PCB): three adjacent pins on the header row facing the TPS63020
// module, chosen so the PCB tracks don't cross and none of them is a
// strapping pin (GPIO8/9/15), a USB pin (GPIO12/13) or an onboard LED.
const int pwrPin = 20;   // MOSFET gate (through R1)
const int echoPin = 19;
const int trigPin = 18;

// Speed of sound in cm per microsecond.
#define SOUND_SPEED 0.034

// The HC-SR04's specified measuring range.
#define MIN_DISTANCE_CM 2
#define MAX_DISTANCE_CM 400

// A reading is the median of REQUIRED_PINGS valid pings. Pinging stops as soon
// as that many have returned an echo, or after MAX_PINGS attempts. The gap
// between pings must be long enough for the previous ping's echoes to die out.
// The HC-SR04 datasheet asks for 60 ms, but this module holds ECHO high for
// about 71 ms when no echo returns, so a shorter gap would let one missed ping
// spoil the next.
#define REQUIRED_PINGS 3
#define MAX_PINGS 5
#define PING_INTERVAL_MS 100

// Reported in place of a distance when a reading fails, so a failed reading is
// visible in Zigbee2MQTT instead of silently keeping the previous value. It lies
// well outside the sensor's range, so it can't be mistaken for a real distance.
#define INVALID_READING_CM 999

// Override at compile time (-DSLEEP_SECONDS=5) for quick tests.
#ifndef SLEEP_SECONDS
#define SLEEP_SECONDS 300  // 5 minutes
#endif

// How long to wait for the network before giving up until the next wake. Every
// boot uses it: timer wakes with a 10 s timeout and at most 1 s for the report
// acknowledgement never reached Zigbee2MQTT, while reset boots did. It is also
// long enough for a first pairing, which waits for the user to enable joining.
#define CONNECT_TIMEOUT_MS 120000

// The HC-SR04 doesn't respond right after power-up: this module ignores pings
// for about 400 ms (measured with test_echo). The sensor is powered at the start
// of setup() and warms up while Zigbee joins, so this only costs extra awake
// time if the join finishes sooner.
#define SENSOR_SETTLE_MS 600

// How long to stay awake after queuing the report. A timer wake sleeps as soon
// as the coordinator acknowledges the report and only waits this long if no
// acknowledgement arrives. A power-on or reset boot always stays this long, so a
// newly paired device can finish the Zigbee2MQTT interview.
#define STAY_AWAKE_MS 60000

// Set from the Zigbee task when the coordinator answers our report with a ZCL
// Default Response (the report requests one).
volatile bool reportAnswered = false;

void onDefaultResponse(zb_cmd_type_t command, ezb_zcl_status_t status) {
  if (command == ZB_CMD_REPORT_ATTRIBUTE) {
    reportAnswered = true;
  }
}

// The sensor is switched on the low side, so once off it floats up to battery
// voltage; a TRIG pin still driven LOW would leak current through it, so
// release TRIG as well.
void sensorOff() {
  digitalWrite(pwrPin, LOW);
  pinMode(trigPin, INPUT);
}

void goToSleep() {
  sensorOff();
  esp_sleep_enable_timer_wakeup(SLEEP_SECONDS * 1000000ULL);
  esp_deep_sleep_start();
}

// Returns the distance in cm, or 0 if no echo arrived.
float pingCm() {
  // A 10+ µs pulse on TRIG starts a measurement; ECHO then stays high for the
  // round-trip time of the sound, so halve it to get the one-way distance.
  digitalWrite(trigPin, LOW);
  delayMicroseconds(10);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(20);
  digitalWrite(trigPin, LOW);

  // Time out after 30 ms (about 5 m round trip) instead of the default 1 s, so a
  // missed echo doesn't keep the device awake. pulseIn returns 0 on timeout.
  long duration = pulseIn(echoPin, HIGH, 30000);
  return duration * SOUND_SPEED / 2;
}

// Sorts values in place and returns the median.
float median(float values[], int count) {
  for (int i = 1; i < count; i++) {
    float v = values[i];
    int j = i - 1;
    while (j >= 0 && values[j] > v) {
      values[j + 1] = values[j];
      j--;
    }
    values[j + 1] = v;
  }
  if (count % 2 == 1) {
    return values[count / 2];
  }
  return (values[count / 2 - 1] + values[count / 2]) / 2;
}

// Takes a reading from the (already settled) sensor and returns the distance in
// cm, or INVALID_READING_CM if too few pings returned an echo.
float readDistanceCm() {
  // A single ping can be thrown off by ripples or a stray echo, so take several
  // and use the median, which ignores one outlier among three. Pings outside the
  // 2-400 cm range are dropped (a missed echo reads as 0 cm, which would look
  // like a full tank) and another ping is taken in their place.
  float pings[REQUIRED_PINGS];
  int validPings = 0;
  for (int i = 0; i < MAX_PINGS && validPings < REQUIRED_PINGS; i++) {
    if (i > 0) {
      delay(PING_INTERVAL_MS);
    }
    float cm = pingCm();
    if (cm >= MIN_DISTANCE_CM && cm <= MAX_DISTANCE_CM) {
      pings[validPings++] = cm;
    }
  }

  if (validPings < REQUIRED_PINGS) {
    return INVALID_READING_CM;
  }
  return median(pings, validPings);
}

void setup() {
  bool timerWake = esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_TIMER;

  // Power the sensor first so it warms up while Zigbee joins.
  pinMode(pwrPin, OUTPUT);
  pinMode(trigPin, OUTPUT);
  pinMode(echoPin, INPUT);
  digitalWrite(trigPin, LOW);
  digitalWrite(pwrPin, HIGH);
  unsigned long sensorOnMs = millis();

  // Since Arduino core 4.0.0, the stack must be initialised with a role before
  // any endpoint is configured; without it begin() fails straight away.
  if (!Zigbee.role(ZIGBEE_END_DEVICE)) {
    goToSleep();
  }

  zbWaterLevel.setManufacturerAndModel("Custom", "DistanceSensor");
  zbWaterLevel.addAnalogInput();
  zbWaterLevel.onDefaultResponse(onDefaultResponse);
  Zigbee.addEndpoint(&zbWaterLevel);

  // Network credentials are kept in flash, so after the first pairing this
  // rejoins the existing network instead of registering as a new device.
  // On failure, sleep and retry on the next wake rather than restarting at once,
  // which would loop at full power if the failure persists.
  if (!Zigbee.begin()) {
    goToSleep();
  }

  // Zigbee2MQTT reads these attributes while interviewing a newly paired device:
  // the description becomes the entity name, min/max and resolution define the
  // value range and precision. They must be set before the interview starts.
  zbWaterLevel.setAnalogInputDescription("Water Level");
  zbWaterLevel.setAnalogInputResolution(0.1);
  zbWaterLevel.setAnalogInputMinMax(0, INVALID_READING_CM);

  // If the coordinator is down or out of range, don't drain the battery waiting.
  unsigned long start = millis();
  while (!Zigbee.connected()) {
    if (millis() - start > CONNECT_TIMEOUT_MS) {
      goToSleep();
    }
    delay(100);
  }

  // If joining took less than the settle time, wait out the rest.
  unsigned long sensorOnFor = millis() - sensorOnMs;
  if (sensorOnFor < SENSOR_SETTLE_MS) {
    delay(SENSOR_SETTLE_MS - sensorOnFor);
  }
  float distanceCm = readDistanceCm();
  sensorOff();

  // Zigbee2MQTT configures automatic reporting during pairing, which makes the
  // stack send its own report as soon as the value changes, duplicating the
  // manual report below. Disable it: a max interval of 0xFFFF turns off periodic
  // reports, and a delta far beyond the sensor's range never triggers on change.
  // This is reapplied every boot because Zigbee2MQTT can reconfigure it.
  zbWaterLevel.setAnalogInputReporting(0, 0xFFFF, 100000);

  zbWaterLevel.setAnalogInput(distanceCm);
  bool reportQueued = zbWaterLevel.reportAnalogInput();
  unsigned long reportStart = millis();
  while (millis() - reportStart < STAY_AWAKE_MS &&
         !(timerWake && reportQueued && reportAnswered)) {
    delay(10);
  }

  goToSleep();
}

void loop() {
}
