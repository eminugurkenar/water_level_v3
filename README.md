# Zigbee water level sensor (v2)

v2 of [water_level](https://github.com/eminugurkenar/water_level). The
Zigbee2MQTT converter and the firmware logic are unchanged; the hardware is
new and the three sensor pins moved:

- The Pololu #2563 (U1V10F3) step-up is replaced by a **Boardoza TPS63020**
  buck-boost module.
- The IRFZ44N is replaced by a logic-level **IRLZ44NPBF** (same TO-220 G-D-S
  footprint).
- The PCB is redrawn: 60 x 40 mm, the size of the TPS63020 module. The module
  is mounted on the back (on M2 standoffs); only its VOUT and GND pads come
  through two holes. The ESP32-C6, MOSFET, resistors and HC-SR04 header are on
  the front. The battery solders to the module's own VIN/GND pads.
- Sensor pins moved to **GPIO20 (power), GPIO19 (ECHO), GPIO18 (TRIG)**: three
  adjacent pins that route cleanly on the new PCB. v1 used GPIO9 for TRIG,
  which is the C6's BOOT strapping pin.

A battery-powered sensor that measures the distance to the water surface in a
tank and reports it to Home Assistant (or anything else) through Zigbee2MQTT.

An ESP32-C6 wakes every 5 minutes, powers an HC-SR04 ultrasonic sensor
through a MOSFET, takes a reading, sends it over Zigbee and goes back to deep
sleep.

| File | What it is |
|---|---|
| `water_level_v2.ino` | Firmware (Arduino, ESP32 core 4.0.0) |
| `water_level_converter.js` | Zigbee2MQTT external converter |
| `schematic.md` | Wiring diagram, connections, hardware suggestions |
| `kicad/` | KiCad schematic and single-sided PCB; print/CNC outputs in `kicad/fab/`; `gen_pcb.py` rebuilds the PCB, `export_pdfs.sh` the print PDFs |
| `study.md` | Study notes on the MOSFET switch, R1/R2 and voltage dividers |
| `test_echo/` | Bench sketch and scripts for testing the HC-SR04 on its own |
| `CLAUDE.md` | Detailed project notes: timings, build flags, Zigbee behaviour |

## Hardware

- **Board:** ESP32-C6 Super Mini
- **Sensor:** HC-SR04 (3.3 V variant), powered through a low-side logic-level
  N-MOSFET (IRLZ44NPBF) so it draws nothing while the board sleeps
- **Power:** 3 x NiMH AA cells (GP ReCyko 2600 mAh, ~2.7-4.2 V) into a
  Boardoza TPS63020 buck-boost module set to 3.3 V (1.8-5.5 V in). v1 used
  2 cells with the Pololu. Jumpers: **JP2 only** (3.3 V), **J2 EN-HIGH**,
  **J3 PS/SYNC-LOW** (power-save mode). Remove the module's power LED (R2 or
  D1_PWR); see "Removing the power LED" in `schematic.md`

| Signal | GPIO | v1 |
|---|---|---|
| Sensor power (MOSFET gate) | 20 | 18 |
| ECHO | 19 | 14 |
| TRIG | 18 | 9 |

The pins match the v2 PCB; don't move them without re-routing it. None of them
is a strapping pin (GPIO8/9/15), a USB pin (GPIO12/13) or an onboard LED pin
(GPIO8/15). See `schematic.md` for the full wiring.

## How it works

Each wake runs `setup()` from the top:

1. Power the sensor so it warms up while Zigbee connects.
2. Rejoin the Zigbee network using the credentials stored in flash.
3. Take up to 5 pings, 100 ms apart, and report the median of the first 3 that
   return an echo. If fewer than 3 return, report 999 cm, the "invalid
   reading" marker.
4. Send the reading. A timer wake sleeps as soon as the coordinator
   acknowledges it (ZCL Default Response), or after 60 s without one. Then
   deep sleep for `SLEEP_SECONDS` (300 s).

Every boot waits up to 2 minutes to join. A power-on or RST boot always stays
awake 60 s after the report, for the Zigbee2MQTT interview of a newly paired
device. Timer wakes used to wait only 10 s to connect and at most 1 s for the
acknowledgement; with those, timer-wake reports never reached Zigbee2MQTT
(`last_seen` didn't change) while RST boots did. Why hasn't been confirmed
with logs yet.

### Wake duration

A timer wake takes about 1 s to boot, settle the sensor (`SENSOR_SETTLE_MS`,
600 ms) and ping, then waits for the acknowledgement. If it arrives quickly the
wake lasts about **1-2 s**; if it never arrives the wake lasts the full
`STAY_AWAKE_MS`, about **61-62 s**. The radio is on for the whole wake, so
which of the two happens decides the battery life. Not measured yet.

### Battery life estimate

Estimated for GP ReCyko 2600 mAh cells and the 5 min interval. Currents are at
the battery, assuming ~80-100 mA while awake. Only the v1 runtime is measured
(at a 10 min interval); the rest is worked out, not measured.

| | v2, ack arrives (1-2 s wakes) | v2, no ack (61-62 s wakes) | v1 Pololu (2 cells, 10 min) |
|---|---|---|---|
| Wakes (averaged) | ~0.4-0.8 mA | ~13.5-17 mA | ~0.3-0.6 mA |
| Sleep (power LED removed) | ~0.03-0.06 mA | ~0.03-0.06 mA | ~2.1-2.4 mA |
| **Average current** | **~0.43-0.86 mA** | **~13.5-17 mA** | **~2.7 mA** |
| Theoretical runtime (2600 mAh) | ~125-250 days | ~6-8 days | ~40 days |
| Realistic runtime | **~4-8 months** | **~1 week** | **40 days (measured)** |

- Which v2 column applies depends on whether Zigbee2MQTT acknowledges the
  report quickly. Check it: if `last_seen` updates every 5 min, reports
  arrive; a debug build over USB that logs each step shows whether the wake
  ends on the acknowledgement or on the 60 s timeout.
- With the module's power LED still fitted, sleep adds ~0.14 mA: about 3.5-6
  months in the first case, no visible change in the second. Remove it (see
  "Removing the power LED" in `schematic.md`).
- At the old 10 min interval (`-DSLEEP_SECONDS=600`) the first case is about
  6-12 months and the second about 10-13 days.
- The v1 sleep figure is what's left of the measured average (2600 mAh / 40
  days ≈ 2.7 mA) after the wakes. That is more than the Pololu's ~1 mA spec.
- "Realistic" allows for ~90 % usable capacity and the ReCyko's low
  self-discharge.
- To narrow the ranges, measure the wake current with a multimeter in series
  with the battery.

## Build and flash

Use ESP32 Arduino core **4.0.0**. Arduino needs the sketch folder to have the
same name as the sketch, so keep the repo cloned as `water_level_v2/`.

```sh
FQBN="esp32:esp32:esp32c6:ZigbeeMode=ed,PartitionScheme=zigbee,CDCOnBoot=cdc"
arduino-cli compile -b "$FQBN" .
arduino-cli upload  -b "$FQBN" -p /dev/cu.usbmodem1101 .
```

The USB port disappears while the board sleeps. To flash it, hold BOOT, tap
RST, release BOOT, then upload. Don't power it from USB and the battery at the
same time. More details, including debug builds, are in `CLAUDE.md`.

## Zigbee2MQTT setup

1. Copy `water_level_converter.js` into Zigbee2MQTT's
   `data/external_converters/` and restart Zigbee2MQTT. Set `TANK_HEIGHT_MM`
   in the converter to the distance from the sensor to the tank bottom.
2. Enable **Permit join** in Zigbee2MQTT, then press RST on the board.
3. When the interview finishes, the device shows `distance` and `water_level`
   (both in mm).

If only `last_seen`/`linkquality` show up and no distance, the report binding
is missing. Press RST on the board, then click **Reconfigure** on the device in
Zigbee2MQTT within 60 s.

A failed reading shows as `distance: 9990` and a negative `water_level`. This
is intentional, so monitoring can spot failures.

## Known issue: no reconnect after the battery has been dead for hours

**Symptom:** if the battery runs flat and the device can't report for a long
time (seen after 7-8 hours), it doesn't reconnect after the battery is
replaced. It only works again after removing it from Zigbee2MQTT and pairing
it again.

### Likely cause

This hasn't been confirmed with logs yet. The code points to the following
chain:

1. **The parent forgets the device after 64 minutes.** A sleeping end device
   isn't connected to the coordinator directly but to a *parent* (the
   coordinator or a mains-powered router). When it joins, it asks the parent to
   keep it in its child table for a timeout. The Arduino Zigbee library's
   default is 64 minutes (`ed_timeout = EZB_NWK_ED_TIMEOUT_64MIN` in
   `ZigbeeCore.h`). Waking every 5 minutes keeps it well inside that, but a
   dead battery for 7-8 hours doesn't. The parent drops the device.
2. **The device doesn't know it was dropped.** On a power-on boot with saved
   network credentials, the Arduino core reports `Zigbee.connected() == true`
   straight away. It doesn't check that the parent still knows about the
   device. So the firmware's 2-minute "wait for the network" doesn't really
   wait, and the device sends its report to a parent that no longer recognises
   it.
3. **The network tells it to leave, and it wipes itself.** A parent that gets
   a frame from an unknown child usually answers with a *Leave* command. If
   that Leave asks the device not to rejoin, the core calls
   `Zigbee.factoryReset()`, which erases the pairing. The device then searches
   for a network to join, but Zigbee2MQTT doesn't allow joining by default,
   so it never gets back in. If the coordinator also refuses the device's
   attempt to rejoin with its old keys, the result is the same.

Other possible contributors: as the cells die, repeated brownout resets could
corrupt the Zigbee data in flash, or the coordinator may refuse the rejoin for
its own reasons (check the Zigbee2MQTT log at debug level).

### How to confirm

Build with `ZigbeeMode=ed_debug,DebugLevel=verbose` and keep the serial
monitor open. Leave the battery out for more than 64 minutes, then power it
up. Look for:

- `Leave without rejoin, factory reset the device`: cause 3 is confirmed.
- `Leave with rejoin, only reboot the device`: the network asks it to rejoin;
  check whether the rejoin then succeeds.
- `Network steering was not successful`, repeating: the device was wiped and
  is looking for an open network.

To reproduce it in minutes instead of an hour, make a test build that asks for
a 2-minute timeout (`EZB_NWK_ED_TIMEOUT_2MIN`, see the first solution below)
and leave the battery out for 5 minutes.

### Possible solutions

None of these are implemented yet.

1. **Ask the parent for a much longer timeout (simplest).** Pass a custom
   config to `Zigbee.role()` with the longest timeout, about 11 days:

   ```cpp
   esp_zigbee_device_config_t cfg = ZIGBEE_DEFAULT_ED_CONFIG();
   cfg.zed_config.ed_timeout = EZB_NWK_ED_TIMEOUT_16384MIN;
   Zigbee.role(&cfg);  // instead of Zigbee.role(ZIGBEE_END_DEVICE)
   ```

   The parent then keeps the device through a battery swap or a
   coordinator outage of up to ~11 days. Some routers cap the timeout they
   accept, so confirm it with the reproduction above.
2. **Check that the device is really connected on a power-on boot.** On a
   power-on boot, treat a missing acknowledgement of the first report as "not
   really joined". Then trigger a real rejoin (network steering) instead of
   going straight back to sleep. Combined with solution 1, this covers parents
   that ignore the requested timeout.
3. **Re-pair without deleting the device.** If the device has wiped itself,
   it can usually join again under the same address. Enable **Permit join** in
   Zigbee2MQTT, press RST, then click **Reconfigure** within 60 s. Zigbee2MQTT
   normally keeps the same device entry (name, history). Try this before
   removing the device. This is a recovery step, not a fix.
4. **Don't let the battery go flat.** Report the battery voltage (see
   "Improvements") and replace the cells before they die. When swapping
   cells, put the new ones in within about an hour.

## Improvements

Ideas for later, roughly in order of usefulness. `schematic.md` has more
detail on the hardware items.

### Reliability

- **Fix the reconnect issue** above (longer end-device timeout, real
  connection check on power-on).
- **Check that timer wakes end on the acknowledgement.** If Zigbee2MQTT
  never answers the report, every wake waits the full 60 s and the battery
  lasts about a week. A debug build over USB that logs each step shows which.
- **Add a 100-470 uF low-ESR capacitor** across 3V3/GND near the ESP32, to
  carry the sensor ping and Zigbee transmit bursts as the cells age.

### Battery life

- **Report the battery voltage.** The 3-cell pack (up to ~4.2 V) is above
  the ADC range, so read it on a free ADC pin (GPIO0-5) through a resistor
  divider that halves it (e.g. 2 x 1 M with 100 nF across the lower one,
  ~2 uA; 2 x 100 k would drain ~20 uA, a large share of the sleep current)
  and report it
  with a Zigbee Power Configuration cluster. Zigbee2MQTT would then show a
  battery level, and the firmware could sleep longer when the cells are low.
- **Measure the sleep current** with a multimeter in series with the battery.
  With the module's power LED removed and PS/SYNC low, the TPS63020 should
  draw tens of uA instead of the Pololu's up to ~1 mA. This hasn't been
  measured yet.
- **Protect the NiMH cells from over-discharge.** The TPS63020 runs down to
  1.8 V in, which with 3 cells is only 0.6 V per cell, low enough to drive the
  weakest cell into reverse. Recharge when the readings stop, or, with voltage
  monitoring, have the firmware stop reporting and sleep below about 3.0 V
  (1.0 V per cell).

### Accuracy

- **Temperature-compensate the speed of sound.** The firmware uses a fixed
  0.034 cm/us. Sound speed changes by about 0.17 % per °C, so a reading at
  2 m can drift by roughly 1 cm over a 30 °C swing. A cheap temperature
  sensor, or a temperature from Home Assistant, could correct it.

### Hardware and safety

- **Reverse-polarity protection** for the battery (a P-MOSFET or a holder
  that only fits one way). The TPS63020 module has none.
- **Moisture protection:** an enclosure with only the transducers poking out,
  conformal coating, and a drain hole.
- **Never connect the NiMH pack to the board's BAT pad.** It feeds the LiPo
  charger, which charges to 4.2 V.

### Software

- **Make `TANK_HEIGHT_MM` a Zigbee2MQTT device option** instead of a constant
  in the converter, so it can be changed without editing the file.
- **OTA updates over Zigbee**, so the firmware can be updated without opening
  the enclosure and using BOOT/RST.
