// Bench test: repeats water_level_v2.ino's reading sequence in a loop, with no Zigbee
// and no deep sleep. Each cycle powers the sensor on, waits SETTLE_MS, takes
// PING_COUNT pings PING_INTERVAL_MS apart, powers it off, and computes the median
// exactly like the firmware. Then it stays off for OFF_MS and repeats.
//
// Per-ping lines:
//   rose=0             ECHO never went high: sensor not firing (power/TRIG/wiring)
//   highUs ~71000      sensor fired but heard no echo (weak supply, aim, obstruction)
//   OK                 valid distance in the 2-400 cm range
// Per-reading lines: what water_level_v2.ino would report (a distance, or 999 cm).

// Pins (v2 PCB): three adjacent pins on the header row facing the TPS63020
// module, chosen so the PCB tracks don't cross and none of them is a
// strapping pin (GPIO8/9/15), a USB pin (GPIO12/13) or an onboard LED.
const int pwrPin = 20;   // MOSFET gate (through R1)
const int echoPin = 19;
const int trigPin = 18;

// Same values as water_level_v2.ino, except PING_COUNT (the firmware takes 5).
#define SOUND_SPEED 0.034
#define MIN_DISTANCE_CM 2
#define MAX_DISTANCE_CM 400
#ifndef PING_COUNT
#define PING_COUNT 10
#endif
#define PING_INTERVAL_MS 100
#define MIN_VALID_PINGS 3
#define INVALID_READING_CM 999
#define SETTLE_MS 600

// How long the sensor stays unpowered between readings. The firmware sleeps
// minutes; a few seconds is enough to fully power the module down.
// Override at compile time (-DOFF_MS=0) for a reading about every second.
#ifndef OFF_MS
#define OFF_MS 10000
#endif

unsigned long readings = 0, goodReadings = 0;

// Returns the distance in cm, or 0 if no echo arrived, and logs the raw timing.
float pingCm(int index) {
  int echoBefore = digitalRead(echoPin);
  digitalWrite(trigPin, LOW);
  delayMicroseconds(10);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(20);
  digitalWrite(trigPin, LOW);

  unsigned long tTrig = micros();
  while (digitalRead(echoPin) == LOW && micros() - tTrig < 50000) {}
  unsigned long rise = micros() - tTrig;
  bool rose = rise < 50000;
  unsigned long high = 0;
  if (rose) {
    unsigned long tRise = micros();
    while (digitalRead(echoPin) == HIGH && micros() - tRise < 100000) {}
    high = micros() - tRise;
  }

  // The firmware's pulseIn times out after 30 ms, so treat longer pulses as no echo.
  float cm = (rose && high < 30000) ? high * SOUND_SPEED / 2 : 0;
  bool valid = cm >= MIN_DISTANCE_CM && cm <= MAX_DISTANCE_CM;
  Serial.printf("  ping%d echoBefore=%d rose=%d riseUs=%lu highUs=%lu cm=%.1f %s\n",
                index, echoBefore, rose, rise, high, cm, valid ? "OK" : "BAD");
  return cm;
}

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

void setup() {
  Serial.begin(115200);
  pinMode(pwrPin, OUTPUT);
  digitalWrite(pwrPin, LOW);
  pinMode(trigPin, INPUT);
  pinMode(echoPin, INPUT);
  delay(2000);
  Serial.printf("\n=== test_echo: power-cycled readings, settle %d ms, off %d ms ===\n",
                SETTLE_MS, OFF_MS);
}

void loop() {
  // Same order as water_level_v2.ino's setup().
  pinMode(trigPin, OUTPUT);
  digitalWrite(pwrPin, HIGH);
  delay(SETTLE_MS);

  float pings[PING_COUNT];
  int validPings = 0;
  for (int i = 0; i < PING_COUNT; i++) {
    if (i > 0) {
      delay(PING_INTERVAL_MS);
    }
    float cm = pingCm(i + 1);
    if (cm >= MIN_DISTANCE_CM && cm <= MAX_DISTANCE_CM) {
      pings[validPings++] = cm;
    }
  }

  digitalWrite(pwrPin, LOW);
  pinMode(trigPin, INPUT);

  bool validReading = validPings >= MIN_VALID_PINGS;
  float distanceCm = validReading ? median(pings, validPings) : INVALID_READING_CM;
  readings++;
  if (validReading) goodReadings++;
  Serial.printf("#%lu reading valid=%d/%d cm=%.1f %s  (ok %lu/%lu)\n",
                readings, validPings, PING_COUNT, distanceCm,
                validReading ? "OK" : "FAIL", goodReadings, readings);

  delay(OFF_MS);
}
