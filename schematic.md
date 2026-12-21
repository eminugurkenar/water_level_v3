# Wiring schematic (v2)

| Part | Details |
|---|---|
| Board | ESP32-C6 Super Mini (direnc.net "ESP32-C6 Mini", DSTK22805), 18 x 26 mm, BOOT + RST buttons, BAT pad |
| Battery | 2 x NiMH in series: 2.4 V nominal, ~2.8 V full, ~2.0 V empty |
| Supply | Boardoza TPS63020 buck-boost module (U1, 60 x 40 mm): 1.8-5.5 V in, output set by jumper to 3.3 V, EN and PS/SYNC on 3-pin jumper headers |
| Sensor | HC-SR04, 3.3 V variant, ECHO wired directly to the GPIO |
| Switch | IRLZ44NPBF logic-level N-channel MOSFET (Q1, TO-220, G-D-S) on the sensor's GND |
| Pins | GPIO20 PWR, GPIO19 ECHO, GPIO18 TRIG (v1: GPIO18 PWR, GPIO9 TRIG, GPIO14 ECHO) |

R1/R2 are typical values, not confirmed from the build.

## What changed from v1

| | v1 | v2 |
|---|---|---|
| Regulator | Pololu #2563 (U1V10F3) step-up, 0.5-5.5 V in, up to ~1 mA no-load | Boardoza TPS63020 buck-boost, 1.8-5.5 V in, power-save mode |
| Q1 | IRFZ44N (not logic-level, marginal at 3.3 V) | IRLZ44NPBF (logic-level, same TO-220 G-D-S pinout) |
| PCB | 72 x 58 mm | 60 x 40 mm, same size as the TPS63020 module, which is mounted on its back |
| Pins | GPIO18 PWR, GPIO9 TRIG (BOOT pin), GPIO14 ECHO | GPIO20 PWR, GPIO19 ECHO, GPIO18 TRIG |
| Firmware | | pin numbers only |

The firmware only changes its three pin numbers. Q1 is driven the same way
(pwrPin HIGH = sensor on). The new pins are three adjacent header pads (14, 15,
16) on the side facing the module, so the tracks don't cross; none of them is a
strapping, USB or LED pin, so the v1 worry about TRIG sitting on the BOOT pin
(GPIO9) is gone. The TPS63020 just supplies 3.3 V like the
Pololu did; its EN pin is tied high by a jumper, not driven by a GPIO.

## Boardoza TPS63020 module setup

Pinout and design files:
[Boardoza/Boardoza_TPS63020_Buck_Boost_Converter_Evaluation_Board](https://github.com/Boardoza/Boardoza_TPS63020_Buck_Boost_Converter_Evaluation_Board).

| Jumper | Setting | Why |
|---|---|---|
| JP1-JP5 (output voltage) | **JP2 only** (3.3 V) | Short only one of them. Check VOUT with a meter **before** connecting the ESP32. 5 V (JP1) would destroy the ESP32 and the 3.3 V sensor |
| J2 (EN) | **EN-HIGH** | Regulator always on. EN-LOW turns it off |
| J3 (PS/SYNC) | **PS/SYNC-LOW** | Power-save mode, which keeps efficiency up at the uA-mA loads of deep sleep. HIGH forces fixed 2.4 MHz switching and wastes current |

- **Remove the power LED.** D1_PWR with its 10 k resistor (R2 on the module)
  lights whenever VOUT is up. At 3.3 V that's roughly 0.13 mA, all the time,
  far more than the ESP32-C6 in deep sleep. See "Removing the power LED"
  below.
- **Connections.** The module has four solder pads (1.75 mm holes): H1 VIN and
  H4 GND next to its J1 input connector, H3 VOUT and H2 GND next to its J4
  output connector. The PCB only has two holes, for H3 VOUT and H2 GND, the same
  size and spacing as the module's pads (U1 pads 1-2). Join each to its hole
  with a pin-header pin or a piece of stiff wire, soldered on both boards. The
  battery goes to the module's own H1 VIN / H4 GND pads (there is no battery
  header on the PCB). The 2.5 mm Molex connectors J1/J4 are not used.
- **Mounting.** The module is on the **back** of the PCB, the same 60 x 40 mm
  size, turned over left to right so that its VOUT/GND pads line up with the
  PCB holes. The module's components face the PCB. Four M2 holes line up with the
  module's edge notches; use M2 standoffs (about 8-10 mm). The PCB copper is on
  the back too, so keep the standoffs insulated from the tracks
  (or use nylon ones).
- **Input range.** The TPS63020 needs at least 1.8 V in, about 0.9 V per NiMH
  cell. Unlike the Pololu (which ran down to ~0.3 V), it stops before the
  cells are deeply discharged. Below ~2.5 V in, its maximum output current
  drops, but it is still far above what this circuit draws.
- **Quiescent current.** The TPS63020 datasheet gives tens of uA quiescent
  current in power-save mode, plus a few uA through the feedback divider. That
  is much less than the Pololu's up to ~1 mA, but it hasn't been measured on
  this board yet.

### Removing the power LED

The LED (D1_PWR) and its 10 k series resistor (R2 on the module) are both
0603 SMD parts (1.6 x 0.8 mm). They are in series, so removing **either one**
stops the current. Removing **R2 (10 k)** is recommended: a resistor is less
sensitive to heat than an LED and has no polarity to worry about.

**Where they are.** Hold the module with the silkscreen readable, J1 (input)
on the left and J4 / VOUT (output) on the right. Both parts sit along the top
edge, about 2.4 mm from it, towards the VOUT side. From left to right: L1 (the
large inductor), **R2** (about 45 mm from the left edge), **D1_PWR** (about
49 mm), then the VOUT pad. They are labelled "R2" and "D1_PWR" on the
silkscreen. With power applied, D1_PWR is the LED that lights.

**When.** Do it with the module on its own: before it is mounted on the back of the PCB,
and with no power connected. The LED is handy during bring-up, so a good order
is:

1. Set the jumpers (JP2 only, J2 EN-HIGH, J3 PS/SYNC-LOW).
2. Power the module from the cells and check that VOUT reads 3.3 V.
3. Remove R2 or D1_PWR.
4. Mount the module on the PCB.

**Soldering-iron method (simplest, one iron).**

1. Use a fine tip at about 320-350 degC and add a little flux to the part.
2. Load the tip with plenty of fresh solder and make one blob that covers
   **both** ends of the part at once.
3. Keep the tip in the blob so both ends stay molten, and slide the part off
   its pads with the tip (or lift it with tweezers).
4. Clean the leftover solder off the pads with desoldering braid.
5. Check that no solder has bridged to the neighbouring parts (C10, L1).

**Other methods.**

- **Two irons or soldering tweezers:** heat both ends at the same time and lift
  the part.
- **Hot air:** about 300 degC with low airflow, heat briefly and lift with
  tweezers. Keep the airflow low so the small capacitors next to it don't move.
- **No iron (last resort):** cut the thin copper track to one of R2's pads with
  the tip of a craft knife. It is easy to cut the wrong track, so this isn't
  recommended.

**Check afterwards.**

- With power applied, the LED no longer lights.
- VOUT still reads 3.3 V.
- No solder bridges on the neighbouring parts.
- In deep sleep, the battery current drops by about 0.1-0.2 mA (see "Measure
  the sleep current" under "Power consumption").

## PCB

The same circuit is drawn as a KiCad 10 project in `kicad/`: schematic, a
single-sided through-hole PCB and print/CNC outputs in `kicad/fab/`. The PCB is
generated by `kicad/gen_pcb.py` (see `CLAUDE.md`).

- **Size:** 60 x 40 mm, the outline of the Boardoza module, all copper on B.Cu.
  The module's 4 x M2 holes are in the PCB.
- **Module:** the TPS63020 is not drawn as a part. It sits on the back. Only its
  VOUT and GND holes (U1, 2.75 mm pads, 1.75 mm holes) are on the PCB, at the
  upper left. VOUT (top) feeds ESP32 3V3 and the sensor VCC, GND (below) feeds
  ESP32 GND, Q1's source and R2.
- **ESP32-C6:** Super Mini on two 1x10 female headers, turned 180 deg, its
  GPIO20/19/18 column on the left, next to the holes. USB-C faces the bottom edge.
- **Sensor side (right):** Q1 (TO-220 vertical, G-D-S from left to right) with R2
  (100 k) next to it and R1 (100 R) below, and the HC-SR04 header U3 at the right
  edge. U3's pin 1 (VCC) is at the **top**: from top to bottom the pins are VCC,
  TRIG, ECHO, GND, as printed on the silkscreen.

Before etching, measure the Super Mini's row spacing (the PCB assumes
15.24 mm). Check the module's solder pad positions against the PCB with the
module in hand (taken from Boardoza's KiCad file).

### Print files (`kicad/fab/`)

| File | Use |
|---|---|
| `copper_bottom_toner.pdf` | Toner transfer: black copper on white |
| `copper_bottom_dryfilm_negative.pdf` | Dry film: copper clear, everything else black |
| `component_placement.pdf` | Where each part goes, seen from the component side |

Print at **100 %** (no "fit to page") and check that the board outline is
60 x 40 mm. The copper prints are drawn as seen from the component side, so
they look mirrored from the copper side. That is correct when the printed side
faces the copper: toner paper face down, and the transparency toner side down on
the film.

Dry film notes:

- The negative is for **negative-acting** dry film (the common blue/green
  film): UV-exposed areas harden and stay, so the clear areas become copper.
  For positive-acting film or photoresist, print `copper_bottom_toner.pdf`
  on transparency instead.
- Pad centres are black, so a small pit is etched in each pad. It centres
  the drill bit.
- Laser transparencies are often not fully opaque. Print with the darkest
  setting, or stack two aligned prints, and hold the black areas up to a
  light to check.

`kicad/export_pdfs.sh` regenerates all three from `water_level.kicad_pcb`
(run it after `gen_pcb.py`). It runs `kicad-cli pcb export pdf --mode-single
--black-and-white` on these layers:

- Toner: `B.Cu,Edge.Cuts`
- Dry film: the same layers, plus `--negative`
- Placement: `F.Silkscreen,F.Fab,Edge.Cuts`

All three are plotted at scale 1 and not mirrored.

## Board headers

Top view, USB at the top. The order is confirmed from the seller's pinout image.

```
                   +---[ USB-C ]---+
                   | BOOT  BAT RST |
        TX  GPIO16 | o           o | 5V         (not used)
        RX  GPIO17 | o           o | GND   <--- GND (common)
            GPIO0  | o           o | 3V3   <--- TPS63020 VOUT 3.3 V
            GPIO1  | o           o | GPIO20 ---> PWR (MOSFET gate)
            GPIO2  | o           o | GPIO19 <--- ECHO
            GPIO3  | o           o | GPIO18 ---> TRIG
            GPIO4  | o           o | GPIO15     (status LED, strapping)
            GPIO5  | o           o | GPIO14     (not used)
            GPIO6  | o           o | GPIO9      (BOOT button, not used)
            GPIO7  | o           o | GPIO8      (RGB LED)
                   |  inner pads:  |
                   |  12 13 21 22  |
                   |  23 (unused)  |
                   |   [antenna]   |
                   +---------------+
```

The seller labels the 3V3 pin "3V3(OUT)", because the board normally supplies
3.3 V from it. In this build the TPS63020 feeds 3.3 V *into* it, bypassing the
board's own regulator. The 5V pin and the BAT pad are not used.

## Circuit

```
              Boardoza TPS63020 (JP2 = 3.3 V, EN-HIGH, PS/SYNC-LOW)
             +----------------------+
 2xNiMH + ---| VIN (H1)   VOUT (H3) |---+-------------------------> ESP32 3V3
             |                      |   |
 2xNiMH - -+-| GND (H4)    GND (H2) |-+ |      +-----------------------+
           | +----------------------+ | +------| VCC                   |
           |                          |        |                       |
           +--------------------------+        |   HC-SR04 (3.3 V)     |
           |                                   |                       |
           |  GPIO18 (TRIG) -------------------| TRIG                  |
           |                                   |                       |
           |  GPIO19 (ECHO) -------------------| ECHO                  |
           |                                   |                       |
           |                            +------| GND                   |
           |                            |      +-----------------------+
           |                            |
           |                            | D
           |                          |-+
           |  GPIO20 (PWR) --[R1 100R]-+--|  Q1  IRLZ44NPBF N-ch MOSFET
           |                         |  |-+
           |                     R2 100k  | S
           |                         |    |
           +-------------------------+----+-----------------------> ESP32 GND
```

## Connections

| From | To | Notes |
|---|---|---|
| NiMH (+) | TPS63020 VIN (H1) | |
| NiMH (-) | TPS63020 GND (H4) | Input-side ground |
| TPS63020 GND (H2) | ESP32 GND, Q1 source, R2 | Output-side ground. H2 and H4 are joined on the module and on the PCB |
| TPS63020 VOUT (H3) | ESP32 3V3, HC-SR04 VCC | |
| GPIO20 | R1 (100 R) to Q1 gate | HIGH = sensor powered |
| Q1 gate | R2 (100 k) to GND | Keeps Q1 off during reset and deep sleep, when GPIO20 floats |
| GPIO18 | HC-SR04 TRIG | |
| HC-SR04 ECHO | GPIO19 | Direct, 3.3 V logic |
| HC-SR04 GND | Q1 drain | |

## Suggestions

These are suggestions only; none of them has been applied. Pin assignments stay
as they are. Battery-life figures are rough estimates, not measurements.

### Safety

- **Never connect the NiMH pack to the board's BAT pad.** That pad feeds the
  onboard LiPo charger, which charges to about 4.2 V. That would overcharge and
  damage NiMH cells, and the BAT pad would then also bypass the TPS63020.
- **Check battery polarity.** The TPS63020 module has no reverse-polarity protection, so
  a cell inserted backwards can destroy it, and possibly the ESP32 behind it.
  Use a battery holder that only fits one way. A series Schottky diode works too,
  but it drops about 0.3 V from an already low 2.4 V input and costs efficiency.
  A P-MOSFET reverse-polarity switch avoids most of that drop.
- **Don't power from USB and the battery at the same time.** With USB plugged
  in, the board's own regulator and the TPS63020 both drive the 3V3 rail, and
  current may flow back into the TPS63020. Remove a cell or unplug the battery
  connector before flashing.
- **Protect the electronics from moisture.** The board sits above water, where
  condensation is likely. Use an enclosure with only the transducers poking
  out, pointing down. Consider conformal coating on the ESP32 and TPS63020
  boards. Leave a small drain or vent hole so water doesn't collect.
- **Insulate the bare module and MOSFET leads.** Heat shrink or a dab of hot
  glue stops them shorting against each other or the battery holder.

### Power consumption

- **Sleep interval.** `SLEEP_SECONDS` is 300 s (5 min). Each timer wake keeps
  the radio on until the report is acknowledged: about 1-2 s if it is, up to
  about 61 s if it isn't. A shorter interval costs battery life accordingly
  (see the README's battery estimate).
- **Measure the sleep current.** Put a multimeter in series with the battery
  while the board sleeps. With the module's power LED removed and PS/SYNC low,
  expect tens of uA, mostly the TPS63020's quiescent current. If it reads about
  0.1-0.2 mA, the power LED is probably still fitted; if it reads more, check
  that PS/SYNC is LOW.
- **An even lower-quiescent regulator (optional).** Boost converters such as
  TI's TPS61099 draw around 1 uA quiescent. That is only worth it if the
  measured sleep current is dominated by the TPS63020.
- **Look for always-on LEDs.** If any LED on the board stays lit while it
  sleeps, it may draw more than the ESP32 itself. The TPS63020 module's
  D1_PWR is one; remove it (see "Boardoza TPS63020 module setup"). The status LED (GPIO15) and
  RGB LED (GPIO8) are off unless the firmware drives them. The charge LED only
  runs from USB.

### Possible mistakes

- **Brownout resets drain the battery faster.** When NiMH cells are nearly flat,
  a radio transmit can pull the 3V3 rail low enough to trigger a brownout
  reset. A reset boot waits up to 2 min to join and stays awake 60 s, so a
  brownout-reset loop would keep the radio on almost continuously. Recharge
  the cells before they get that low.
- **NiMH over-discharge.** The TPS63020 stops below about 1.8 V input (about
  0.9 V per cell), so the cells are no longer drained to ~0.3 V as with the
  Pololu. That is still at the low end for NiMH; recharge them before they go
  flat.
- **Battery voltage monitoring (optional).** The pack voltage (at most 2.8 V)
  is within the ESP32-C6's ADC range, so it could be read directly on a free
  ADC pin (GPIO0-5) through a ~10 k series resistor, with no divider. This
  would add a pin; the existing pins stay unchanged. The firmware could then
  report the voltage, or sleep longer when the cells run low.
- **MOSFET choice.** v2 fits an IRLZ44NPBF, a logic-level part: Vgs(th) is
  1-2 V and its Rds(on) is specified at 4-5 V gate drive, so 3.3 V from GPIO20
  turns it fully on for the sensor's ~15 mA, also in the cold. v1's IRFZ44N
  (Vgs(th) 2-4 V, Rds(on) specified at 10 V) was marginal. Both are TO-220
  G-D-S, so the footprint didn't change. Check the pinout when fitting: source
  to GND, drain to the sensor's GND.
- **Keep R2 (gate pull-down).** GPIO20 floats during reset and deep sleep.
  Without R2, Q1 can turn partly on, powering the sensor while the board sleeps.
- **Boot with the sensor attached.** v2 no longer uses the BOOT pin (GPIO9)
  for TRIG, so the sensor can't affect boot mode. Still power-cycle the
  finished board a few times on battery and confirm it reports each time.
- **No bulk capacitor on the 3V3 rail.** The sensor's ping and the Zigbee
  transmit both draw short current bursts. As NiMH internal resistance rises
  near the end of discharge, those bursts can sag the rail. If brownouts or 999
  readings show up on batteries, a 100-470 uF low-ESR capacitor across 3V3/GND
  near the ESP32 is the first thing to try.
- **Low-side switch leakage.** When Q1 is off, the sensor's GND floats up to
  3.3 V. The firmware already releases TRIG (`pinMode(trigPin, INPUT)` in
  `sensorOff()`) so it can't sink current through the sensor. Keep that if the
  firmware changes.
- **Antenna placement.** The ceramic antenna is at the end opposite the USB.
  Keep it away from metal, the battery pack and the water surface, or Zigbee
  range drops.

### Sensor power switching

Notes on how the sensor is switched today (Q1 on the sensor's GND, VCC always
at 3.3 V), what can leak through the signal pins, and whether to change the
MOSFET or the topology. None of this has been measured on the board yet.

- **Back-powering through TRIG/ECHO.** With Q1 off, the sensor's GND has no
  path to ground and floats up towards VCC (~3.3 V). The sensor's chips have
  ESD diodes from their GND to each signal pin. If the ESP32 pulls TRIG or ECHO
  low (output LOW or an internal pull-down), that diode conducts and the sensor
  powers itself through the signal pin instead of Q1:
  TPS63020 VOUT -> sensor VCC -> sensor -> sensor GND -> ESD diode -> TRIG/ECHO
  -> ESP32 pin -> GND. That can be several mA, and the sensor's GND then sits
  around 0.6-1 V instead of 3.3 V. If the pins are high or high-impedance, the
  diodes stay reverse-biased and only nA-level leakage flows.
- **Current firmware state.** `sensorOff()` sets TRIG to `INPUT`, and ECHO is
  `INPUT` with no pull-down, so both are high-impedance after a reading. In
  `setup()` TRIG is driven LOW a few microseconds before Q1 turns on, which
  is negligible. Q1's own off-state leakage is tiny at 3.3 V (the IRLZ44N's
  25 uA IDSS limit is specified at 55 V).
- **Unverified: pin state in deep sleep.** GPIO18 (TRIG) and GPIO19 (ECHO) are
  HP-domain pins, not LP GPIOs, and the firmware doesn't configure what they do
  during deep sleep. For the low-side switch the rule is: TRIG and ECHO may be high,
  high-impedance or pulled up while the sensor is off, never LOW or pulled
  down. If firmware ever changes this, keep that rule.
- **How to check for leakage.** While the board deep sleeps, measure the
  voltage from Q1's drain (the sensor's GND) to board GND. About 3.3 V means
  the sensor is fully off. About 0.5-1.5 V means a pin is sinking current and
  the sensor is being back-powered. For a direct figure, put a multimeter on
  its uA range in series with the sensor's VCC; it should read no more than a
  few uA, which is small next to the TPS63020's quiescent current.
- **Ground offset while on.** TRIG and ECHO are referenced to the sensor's GND,
  which sits Q1's drop (15 mA x Rds(on)) above board GND. With the logic-level
  IRLZ44NPBF that is well under 1 mV, negligible for 3.3 V logic.
- **MOSFET alternatives.** The fitted IRLZ44NPBF is fine. Other logic-level
  parts that fit the same TO-220 G-D-S footprint: **IRLB8721** (Rds(on)
  specified at 4.5 V). SMD (SOT-23, would need a PCB change): **AO3400A** or
  **IRLML2502**; SOT-23 pinouts differ between parts. Keep R1 (100 R) and R2
  (100 k gate pull-down) as they are.
- **Should it move to high-side switching?** Probably not. A high-side switch
  would put a P-channel MOSFET (for example a logic-level **AO3401A** or
  **Si2301**, both SOT-23) between TPS63020 VOUT and the sensor's VCC, with the
  sensor's GND tied permanently to board GND. That keeps the sensor's ground
  reference solid, but:
  - It only moves the back-powering problem. With VCC off, a signal pin that
    is *high* feeds the sensor through its ESD diode to VCC. The rule flips to
    "never high while off".
  - The gate needs a pull-up to VOUT instead of R2's pull-down, the logic
    inverts (GPIO20 LOW = sensor on), and both the firmware and the PCB
    change.
  - The current low-side switch already works, and the firmware already keeps
    TRIG released. v2's logic-level N-MOSFET fixed the only known weakness
    (marginal gate drive) without any rewiring.
  Consider high-side only if the leakage measurement above shows a problem
  that firmware pin settings can't fix.

### Reducing leakage further

Zero leakage isn't physically possible: every MOSFET, diode and GPIO leaks at
the nA level. Professional low-power designs aim to keep the total below a few
uA, ideally in the nA range. These are the usual techniques, roughly from
cheapest to most involved. None of them has been applied here.

- **Match signal pins to the switched-off rail.** This is the baseline rule in
  every design: when a block's supply is cut, drive its signal lines to the
  level of the rail that was cut, or leave them high-impedance. With a
  low-side switch (this board) that means high or high-Z. With a high-side
  switch it means low or high-Z. The firmware already follows this, so if it
  holds in deep sleep, the sensor-side leakage is likely already nA-level.
- **Series resistors on TRIG and ECHO.** The cheapest extra safeguard and very
  common. A 1-10 k resistor in series with each signal line limits any
  back-powering current from mA to a few hundred uA or less if a pin ends up in
  the wrong state, and also improves ESD robustness. The pin assignments stay
  the same; only a resistor goes in each line. 1 k does not affect ECHO timing.
- **Isolation buffer with Ioff.** The clean industrial solution. Put a buffer
  or level translator between the ESP32 and the sensor, powered from the
  sensor's switched rail. Parts with "Ioff" / partial power-down support (for
  example 74LVC1G125, SN74LVC1T45, the 74AUP family) put their pins into
  high-Z when their VCC is 0, so no ESD diode path exists and the sensor is
  fully isolated from the ESP32.
- **Load switch IC instead of a discrete MOSFET.** Production boards usually
  use a load switch such as TI's TPS22917 or TPS22860 rather than a single
  MOSFET. They leak only nA when off, switch the high side (so the sensor's GND
  stays solidly tied to board GND), and many include quick output discharge,
  which pulls the switched rail to GND when off so it sits at a defined level.
  Several also add current limiting and soft-start. Use them together with the
  pin rule above (pins low or high-Z while off).
- **Cut power at the system level.** On v1 the main idle drain was the
  Pololu (up to ~1 mA no-load). v2's TPS63020 in power-save mode is far
  lower, but its quiescent current is probably still larger than any likely
  sensor leakage. Ultra-low-power products go further in one of two ways:
  - A regulator with even lower quiescent current, such as one based on the
    TPS61099 (about 1 uA).
  - A nanopower timer such as the TPL5110 or TPL5111 (about 35 nA), which cuts
    power to everything and turns it back on at a fixed interval. The ESP32
    drives the timer's DONE pin when it has finished, and power is removed
    completely. Every wake then looks like a power-on boot, which
    always stays awake 60 s, so the firmware would need to change. The TPS63020
    module's EN pin (J2) could be driven by such a timer.
- **Choose a sensor with its own sleep mode.** Many products don't power-gate
  the sensor at all. They pick a sensor with a shutdown pin or an I2C sleep
  mode that draws well under 1 uA. The HC-SR04 has neither.

Suggested order for this board:

1. Measure first. If, during deep sleep, the voltage from the sensor's GND
   (Q1 drain) to board GND is about 3.3 V, there is practically no leakage on
   the sensor side.
2. Add 1 k series resistors on TRIG and ECHO. Cheap and permanent. (The
   logic-level MOSFET and the lower-quiescent regulator are done in v2.)
3. For further battery-life gains, add a TPL5110 driving the TPS63020's EN.
