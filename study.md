# Study notes: the MOSFET switch, R1/R2 and voltage dividers

These notes explain the part of the circuit that switches the sensor's power on
and off: GPIO20, R1, R2 and Q1 (the MOSFET). The full circuit is in
`schematic.md` and `kicad/`.

```
GPIO20
   │
  [R1 100 Ω]
   │
   ●───────────── Gate (Q1)
   │
  [R2 100 kΩ]
   │
  GND

3V3 → HC-SR04 VCC … HC-SR04 GND → Drain (Q1) → Source (Q1) → GND
```

## 1. How does a MOSFET work?

- **The gate is a capacitor:** inside the MOSFET, the gate (G) is separated
  from the source (S) by a thin insulating layer. Gate to source is a small
  capacitor, about 1.7 nF on the IRLZ44N (the calculations below round it to
  1 nF). No steady (DC) current flows into the gate.
- **A MOSFET is switched by voltage, not current:** the MOSFET responds to the
  voltage between gate and source (Vgs).
  - **Vgs above the threshold:** the MOSFET conducts. The IRLZ44N's threshold
    is 1–2 V and its Rds(on) is specified at 4–5 V, so 3.3 V turns it fully on
    (v1's IRFZ44N, with a 2–4 V threshold, was marginal; see `schematic.md`,
    "MOSFET choice"). Current flows from drain to source and the sensor runs
    (~2–15 mA).
  - **Vgs ≈ 0 V:** the MOSFET is off. No current flows and the sensor is off.
- **The sensor's current doesn't come from GPIO20:** when the MOSFET is on, the
  sensor's current comes from the 3.3 V rail: 3V3 → HC-SR04 → Drain → Source →
  GND. GPIO20 only decides whether the MOSFET is on or off.

## 2. Inside a GPIO pin

Each ESP32 output pin has two transistors inside:

```
        3.3 V
          │
    [upper transistor]
          │
          ├──────── GPIO20 pin ──[R1]── Gate
          │
    [lower transistor]
          │
         GND
```

| State | Upper | Lower | Pin |
|---|---|---|---|
| **HIGH** (`digitalWrite(pwrPin, HIGH)`) | on | off | connected to 3.3 V |
| **LOW** (`digitalWrite(pwrPin, LOW)`) | off | on | connected to GND |
| **Idle** (input, deep sleep, reset) | off | off | not connected to anything |

An idle pin is also called **floating**. It then looks like a resistance of a
few MΩ up to GΩ, and only nA-level leakage current flows.

The pin floats at these times:

- **Deep sleep:** in deep sleep the ESP32-C6 doesn't keep its pins LOW or HIGH
  unless `gpio_hold` is used. This firmware doesn't use `gpio_hold`.
- **When the battery is inserted or RST is pressed:** every pin is an input
  until the program runs `pinMode(pwrPin, OUTPUT)`.

## 3. Why is R2 there?

**Without R2:** when GPIO20 starts floating, the charge on the gate capacitor
has nowhere to go. The current through the gate is at the nA level, so the
charge stays put. The voltage may stay at 3.3 V, or drift to a random value
with noise. Then:

- The MOSFET stays on or half on.
- The sensor draws mA for the whole sleep and drains the battery for nothing.
- At power-up the sensor may switch on and off at random.

**With R2:** R2 is a 100 kΩ resistor between the gate and GND. It gives the
gate capacitor a discharge path to GND. Whenever GPIO20 isn't driving it, R2
pulls the gate to 0 V and keeps the MOSFET off. A resistor that does this is
called a **pull-down resistor**.

## 4. GPIO20 HIGH: which way does the current flow?

| Path | Current | When |
|---|---|---|
| GPIO20 → R1 → R2 → GND | ~33 µA | as long as GPIO20 is HIGH |
| GPIO20 → R1 → Gate | a charging current for a few µs, then 0 | only at switch-on |
| 3V3 → Sensor → Drain → Source → GND | ~2–15 mA | while the MOSFET is on |

- **The current through R2:** I = 3.3 V / (100 Ω + 100 kΩ) ≈ 33 µA. This
  current doesn't go into the gate; it flows through R2 to GND.
- **The gate's charging current:** the moment GPIO20 goes HIGH, a very short
  current flows into the gate to charge its capacitance. Once the capacitor
  is charged, this current drops to zero.
- **The gate voltage:** the point where R1 and R2 meet is a voltage divider
  (section 9). Vg = 3.3 V × 100 kΩ / (100 kΩ + 100 Ω) ≈ 3.297 V. The source is
  at GND, so Vgs ≈ 3.3 V, above the threshold, and the MOSFET is on.

## 5. What happens when GPIO20 is switched off? (`sensorOff()`, then deep sleep)

The firmware first sets GPIO20 LOW (`sensorOff()`), then goes into deep sleep.

### Step 1: GPIO20 = LOW

The lower transistor turns on and connects the pin to GND.

- **The charge drains two ways:** the gate capacitor was charged to 3.3 V.
  - **R1 → GPIO20 → GND:** a small resistance, so it drains fast. τ = 100 Ω ×
    1 nF = 0.1 µs.
  - **R2 → GND:** the resistance is large, so its share is very small.
- **The current drops to zero:** in under a microsecond the gate is at 0 V.
  Both ends of R1 and of R2 are at 0 V, so no current flows through either.
- **The MOSFET turns off:** Vgs = 0 V. Drain to source is like an open circuit.
- **The sensor stops:** the sensor's GND connection is broken, so its current
  loop can't close. The sensor current is ~0; only nA-level leakage remains.

While awake and with GPIO20 driven LOW, R2 isn't needed: the charge already
drains through GPIO20.

### Step 2: deep sleep, GPIO20 floating

- **The gate is already at 0 V:** it was discharged in step 1.
- **R2 uses no current:** both its ends are at 0 V, so no current flows through
  it during sleep.
- **If noise arrives:** over hours of sleep, leakage or noise may put a little
  charge on the gate. That charge flows through R2 to GND (τ = 100 kΩ × 1 nF =
  0.1 ms), so the gate can't rise.
- **Result:** the MOSFET stays off for the whole sleep and the sensor draws no
  current.

| Moment | GPIO20 | Gate | Current through R2 | MOSFET | Sensor |
|---|---|---|---|---|---|
| During a reading | HIGH (3.3 V) | 3.3 V | 33 µA | on | running |
| `sensorOff()` | LOW (GND) | drops to 0 V within µs | none | off | stopped |
| Deep sleep | floating | stays at 0 V (held by R2) | none* | off | off |

\* If noise puts charge on the gate, a very small current briefly flows
through R2 to GND, then drops back to zero.

## 6. Going straight to sleep without `sensorOff()` (with R2)

GPIO20 goes straight from HIGH to floating, without ever going LOW. With no
path through R1, the gate's charge can only drain through R2.

- **Time constant:** τ = R2 × C = 100 kΩ × 1 nF = 0.1 ms.
- **Initial current:** I = 3.3 V / 100 kΩ = 33 µA. The current falls as the
  voltage falls.

| Time | Gate voltage | MOSFET | Sensor |
|---|---|---|---|
| 0 ms | 3.3 V | on | running |
| ~0.1 ms | ~1.2 V | turning off (near the 1–2 V threshold) | current falling |
| ~0.2 ms | ~0.45 V | off | stopped |
| ~0.5 ms | ~0 V | off | off |
| rest of the sleep | 0 V (held by R2) | off | off |

| | LOW first, then sleep | Straight to sleep (with R2) |
|---|---|---|
| Discharge path | R1 → GPIO20 → GND (100 Ω) | R2 → GND (100 kΩ) |
| Turn-off time | ~0.5 µs | ~0.5 ms |
| Result in sleep | MOSFET off | MOSFET off |

The difference is half a millisecond; the energy used in that time is
negligible. With R2 fitted, the circuit turns off safely even if
`sensorOff()` isn't called. `sensorOff()` is still useful in the firmware,
because it makes the TRIG pin an input and so stops current leaking through
TRIG while the sensor is off.

An extra safeguard in firmware is possible too: calling
`gpio_hold_en(GPIO_NUM_20)` before sleeping makes the ESP32 hold the pin LOW
during sleep. R2, on the other hand, is a hardware guarantee: it also covers
the moment of reset and doesn't depend on the program.

## 7. How is R2's value chosen?

R2 is chosen between two limits.

### Lower limit 1: enough voltage must reach the gate

While GPIO20 is on, R1 and R2 form a voltage divider:
Vg = 3.3 V × R2 / (R1 + R2).

| R2 | Gate voltage | Result |
|---|---|---|
| 100 Ω | 3.3 × 100/200 = 1.65 V | ❌ Inside the 1–2 V threshold range; the MOSFET barely turns on |
| 1 kΩ | 3.3 × 1000/1100 = 3.0 V | ⚠️ Works, but wastes current for nothing |
| 10 kΩ | 3.27 V | ✅ |
| 100 kΩ | 3.297 V | ✅ |

Rule: R2 must be much larger than R1 (at least 10 times, preferably 100 times
or more).

### Lower limit 2: wasted current

As long as GPIO20 is on, I ≈ 3.3 V / R2 flows through R1 + R2.

| R2 | Wasted current | Comment |
|---|---|---|
| 1 kΩ | 3.3 mA | acceptable for a GPIO, but unnecessary |
| 10 kΩ | 330 µA | good |
| 100 kΩ | 33 µA | very good |

An ESP32-C6 GPIO can supply from a few mA up to ~20 mA; a very small R2 loads
the GPIO for no reason. The sensor is only on for ~1 second per wake, so the
difference barely changes battery life, but less is still better.

### Upper limit: it must hold the gate at 0 V while off

While GPIO20 floats, leakage current may reach the gate (the GPIO's own
leakage, moisture, noise). That current flows through R2 to GND and creates a
voltage on the gate: **Vg = I_leak × R2**. For example, with 1 µA of leakage:

| R2 | Gate voltage | Result |
|---|---|---|
| 100 kΩ | 1 µA × 100 kΩ = 0.1 V | ✅ Far below the threshold |
| 1 MΩ | 1 V | ❌ Reaches the IRLZ44N's minimum threshold (1 V) |
| 10 MΩ | 10 V (in practice it stays at 3.3 V) | ❌ The MOSFET can turn on |

Rule: I_leak × R2 must be much smaller than the MOSFET's threshold (1 V
minimum on the IRLZ44N). A logic-level MOSFET turns on at a lower gate
voltage, so this limit matters more than it did with v1's IRFZ44N (2 V
minimum). Turn-off speed also depends on R2 (τ = R2 × C_gate: 0.1 ms at
100 kΩ, 10 ms at 10 MΩ), but for this device the real limit is set by leakage.

### Turn-on speed hardly depends on R2

The current that charges the gate comes through GPIO20 → R1. Turn-on speed is
set by R1 and by how much current the GPIO can supply; R2 only diverts a very
small part of that current to GND.

### Conclusion

| Criterion | Wants | Limit |
|---|---|---|
| Gate voltage | R2 ≫ R1 | R2 ≥ ~1 kΩ (for R1 = 100 Ω) |
| Wasted current | R2 large | R2 ≥ ~10 kΩ |
| Safety while off | R2 small | R2 ≤ ~100 kΩ (well below 1 MΩ with a logic-level MOSFET) |

In practice the **10 kΩ – 100 kΩ** range is used:

- **10 kΩ:** more robust while off, suppresses noise better. Uses 330 µA while
  on.
- **100 kΩ:** battery friendly, uses 33 µA while on. Still safe enough while
  off.

For this battery-powered circuit 100 kΩ is a good choice. If the MOSFET is seen
turning on by itself in a damp or noisy environment, it can be lowered to
10 kΩ.

## 8. What does R1 do?

Because the gate behaves like a capacitor, GPIO20 charges it with a brief
burst of high current at first. R1 (100 Ω) limits and softens that surge. Its
value is tiny compared with R2, so almost all of the 3.3 V reaches the gate
(99.9 %).

## 9. Voltage dividers

A voltage divider is two resistors in series, with a lower voltage taken from
the point between them.

```
Vin (e.g. 3.3 V)
   │
  [R1]
   │
   ●──── Vout (the middle point)
   │
  [R2]
   │
  GND (0 V)
```

### Current

R1 and R2 are on a single path. As long as no current leaves through the
middle point, all the current through R1 also flows through R2. The total
resistance is R1 + R2, and by Ohm's law (I = V / R):

**I = Vin / (R1 + R2)**

### Voltage

When current flows through a resistor, a voltage appears across it: V = I × R.

- Voltage across R1: V_R1 = I × R1
- Voltage across R2: V_R2 = I × R2

The two add up to the input voltage. The voltage is shared between the two
resistors in proportion to their values; the larger resistor gets the larger
share.

The bottom end of R2 is at GND (0 V), so the voltage at the middle point equals
the voltage across R2:

**Vout = I × R2 = Vin × R2 / (R1 + R2)**

### Examples (Vin = 3.3 V)

| R1 | R2 | Current | Across R1 | Across R2 = Vout |
|---|---|---|---|---|
| 1 kΩ | 1 kΩ | 1.65 mA | 1.65 V | 1.65 V (half) |
| 1 kΩ | 2 kΩ | 1.1 mA | 1.1 V | 2.2 V (two thirds) |
| 2 kΩ | 1 kΩ | 1.1 mA | 2.2 V | 1.1 V (one third) |
| **100 Ω** | **100 kΩ** | **33 µA** | **0.003 V** | **3.297 V** (almost all of it) |

The last row is our circuit. R2 is 1000 times larger than R1, so almost all of
the voltage appears across R2, that is, on the gate. Only 3 mV is lost across
R1.

### Another example: bringing 5 V down to 3.3 V

The ECHO output of a 5 V HC-SR04 would damage the ESP32. A divider brings it
down to a safe level (not used in this circuit, because the sensor here is the
3.3 V variant):

```
ECHO (5 V)
   │
  [R1 1 kΩ]
   │
   ●──── GPIO19:  5 × 2000 / (1000 + 2000) = 3.33 V
   │
  [R2 2 kΩ]
   │
  GND
```

### Important condition: no current may be drawn from the middle point

The formula holds when whatever is connected to the middle point draws no
current. If something that draws current is connected, that current becomes a
second path next to R2 and the output voltage drops.

- **Our circuit:** the MOSFET's gate is at the middle point. The gate draws no
  steady current (only a short charging current at switch-on), so the formula
  holds exactly.
- **ESP32 inputs:** an input such as GPIO19 also draws almost no current.

That's why a voltage divider is suitable for giving something **voltage
information**: a gate, an ADC, an input pin. It can't be used to **power** a
motor or a sensor, because those draw current.

### Summary

- **Series resistors:** the same current flows through both, I = Vin / (R1 +
  R2).
- **Voltage share:** the voltage is shared in proportion to the resistors; the
  larger resistor gets the larger share.
- **Output:** Vout = Vin × R2 / (R1 + R2).
- **In our circuit:** the goal isn't to lower the voltage, but for R2 to pull
  the gate to 0 V while the MOSFET is off. While it's on, R2 is so large that
  almost all of the 3.3 V reaches the gate.
