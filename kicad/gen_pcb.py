"""Build the v3 single-sided PCB (60 x 40 mm) with KiCad's pcbnew API.

The board is the size of the Boardoza TPS63020 module, which is mounted on the
back (turned over left to right, on M2 standoffs). Only its VOUT and GND pads
come through the board, at the same spot as on the module (mirrored).

Run with KiCad's bundled Python:
  .../KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 gen_pcb.py <kicad_dir> <netlist>
"""
import os
import re
import tempfile
import sys

import pcbnew
from pcbnew import FromMM, VECTOR2I

KDIR, NETLIST = sys.argv[1], sys.argv[2]
LIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
LOCAL = f"{KDIR}/water_level.pretty"

# Parts: ref -> (library dir, footprint name, x, y, rotation, show reference)
# Board is 60 x 40 mm (x 110..170, y 50..90), the outline of the Boardoza module.
# The module's M2 standoff holes are part of the U1 footprint.
X0, Y0, W, H = 110.0, 50.0, 60.0, 40.0
CX, CY = X0 + W / 2, Y0 + H / 2   # module centre = U1 footprint origin
# ESP32-C6 Super Mini socket turned 180 deg: GND/3V3/GPIO20/19/18 (pads 12-16) are
# on its left column, facing the module's VOUT/GND holes. USB-C towards the bottom.
ESP_X, ESP_Y = 135.74, 79.0           # origin = pad 1 (bottom right once turned)
ESP_L = ESP_X - 15.24                 # left pad column
X_R1 = 146.0          # R1 pin 1 (R1 lies along the gate-drive lane)
X_Q = 153.62          # Q1 gate (D = -2.54, S = -5.08, turned 180 deg)
Y_Q = 74.0
X_R2 = 159.0
X_U3, Y_U3 = 165.0, 56.0   # HC-SR04 header, pin 1 (VCC) at the top
PARTS = {
    "U1": (LOCAL, "Boardoza_TPS63020_Out", CX, CY, 0, False),
    "U2": (LOCAL, "ESP32-C6_SuperMini_Socket", ESP_X, ESP_Y, 180, True),
    "R2": (f"{LIB}/Resistor_THT.pretty", "R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal", X_R2, Y_Q, 270, True),
    "R1": (f"{LIB}/Resistor_THT.pretty", "R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal", X_R1, 84.6, 0, True),
    "Q1": (f"{LIB}/Package_TO_SOT_THT.pretty", "TO-220-3_Vertical", X_Q, Y_Q, 180, True),
    "U3": (f"{LIB}/Connector_PinHeader_2.54mm.pretty", "PinHeader_1x04_P2.54mm_Vertical", X_U3, Y_U3, 0, False),
}

def top_level(s):
    """Split the body of a (kicad_pcb ...) file into top-level s-expressions."""
    out, depth, start, instr = [], 0, None, False
    i = s.index("(", 1)
    while i < len(s):
        c = s[i]
        if instr:
            if c == "\\":
                i += 1
            elif c == '"':
                instr = False
        elif c == '"':
            instr = True
        elif c == "(":
            if depth == 0:
                start = i
            depth += 1
        elif c == ")":
            if depth == 0:
                break
            depth -= 1
            if depth == 0:
                out.append(s[start:i + 1])
        i += 1
    return out


# The pcbnew footprint loader isn't usable from standalone Python, so write the
# footprints into a seed board file (keeping the existing setup / design rules).
LIBNICK = {LOCAL: "water_level"}
src = open(f"{KDIR}/water_level.kicad_pcb").read()
keep = [e for e in top_level(src)
        if not e.startswith(("(footprint", "(segment", "(via", "(gr_", "(net ", "(zone", "(embedded_fonts"))]
seed = ["(kicad_pcb"] + keep
for ref, (lib, name, *_rest) in PARTS.items():
    mod = open(f"{lib}/{name}.kicad_mod").read()
    nick = LIBNICK.get(lib, lib.rsplit("/", 1)[1].replace(".pretty", ""))
    mod = re.sub(r'^\(footprint "[^"]+"', f'(footprint "{nick}:{name}"', mod)
    mod = re.sub(r'\(version \d+\)|\(generator "[^"]*"\)|\(generator_version "[^"]*"\)', "", mod)
    mod = re.sub(r'\(property "Reference" "[^"]*"', f'(property "Reference" "{ref}"', mod, count=1)
    mod = mod.replace('(layer "F.Cu")', '(layer "F.Cu") (at 0 0)', 1)
    seed.append(mod)
seed.append(")")
SEED = os.path.join(tempfile.mkdtemp(), "seed.kicad_pcb")
open(SEED, "w").write("\n".join(seed))
board = pcbnew.LoadBoard(SEED)


# ---- nets and component paths from the schematic netlist
t = open(NETLIST).read()
i = t.index("(nets")
pad_net = {}  # (ref, pin) -> net name
for blk in re.split(r"\n\t\t\(net\n", t[i:])[1:]:
    name = re.search(r'\(name "([^"]+)"\)', blk).group(1)
    for ref, pin in re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk):
        pad_net[(ref, pin)] = name
paths = {}
for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)(.*?)\(tstamps "([^"]+)"\)', t[:i], re.S):
    paths[m.group(1)] = m.group(3)
values = dict(re.findall(r'\(comp\s*\(ref "([^"]+)"\)\s*\(value "([^"]+)"\)', t[:i]))

nets = {}
for name in sorted(set(pad_net.values())):
    n = pcbnew.NETINFO_ITEM(board, name)
    board.Add(n)
    nets[name] = n


for ref, (lib, name, x, y, rot, ref_vis) in PARTS.items():
    fp = board.FindFootprintByReference(ref)
    fp.SetValue(values.get(ref, name))
    fp.Reference().SetVisible(ref_vis)
    if ref in ("U1", "U2", "U3", "Q1"):
        fp.Value().SetVisible(False)  # labelled by board text instead; avoids overlaps
    fp.SetPosition(VECTOR2I(FromMM(x), FromMM(y)))
    fp.SetOrientationDegrees(rot)
    if ref in paths:
        fp.SetPath(pcbnew.KIID_PATH("/" + paths[ref]))
    for pad in fp.Pads():
        key = (ref, pad.GetNumber())
        if key in pad_net:
            pad.SetNet(nets[pad_net[key]])
        # Thicker rings (>= 0.5 mm) for hand etching, up to 2.0 mm so pads on 2.54 mm pitch keep 0.5 mm clearance
        d = pcbnew.ToMM(pad.GetDrillSizeX())
        if d and pcbnew.ToMM(pad.GetSizeX()) < 2.0 and d < 1.5:
            want = FromMM(min(d + 1.0, 2.0))
            sz = pad.GetSize()
            pad.SetSize(VECTOR2I(max(sz.x, want), max(sz.y, want)))


def pad_pos(ref, num):
    fp = board.FindFootprintByReference(ref)
    p = fp.FindPadByNumber(num).GetPosition()
    return pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)


def route(net, width, *pts):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(VECTOR2I(FromMM(x1), FromMM(y1)))
        tr.SetEnd(VECTOR2I(FromMM(x2), FromMM(y2)))
        tr.SetWidth(FromMM(width))
        tr.SetLayer(pcbnew.B_Cu)
        tr.SetNet(nets[net])
        board.Add(tr)



P = pad_pos
PWR, SIG = 1.2, 0.8
vout, gnd_out = P("U1", "1"), P("U1", "2")
esp = {n: P("U2", str(n)) for n in range(12, 17)}   # 12 GND, 13 3V3, 14 PWR_EN, 15 ECHO, 16 TRIG

# Bottom lanes under the ESP32 (it is turned, so its GPIO pads face the module):
# the signals drop through the gap between its pad rows at nested x positions and
# run east below it, lowest lane = left-most drop, so nothing crosses.
Y_TRIG, Y_ECHO, Y_EN, Y_GND = 81.4, 83.0, 84.6, 87.0
X_EN_V, X_ECHO_V, X_TRIG_V = 124.5, 126.5, 128.5   # drops in the pad-row gap
X_TRIG_UP, X_ECHO_UP = 141.0, 143.0                # rises on the sensor side
Y_3V3 = vout[1]                                    # 3V3 runs along the top edge
Y_D = 66.0                                         # Q1 drain -> U3 GND jog

# +3V3: VOUT hole -> ESP32 3V3 (down the left side), and along the top edge -> sensor VCC.
route("+3V3", PWR, vout, (116.5, Y_3V3), (116.5, esp[13][1]), esp[13])
route("+3V3", PWR, (116.5, Y_3V3), (X_U3, Y_3V3), P("U3", "1"))
# GND: module GND hole -> down the left edge -> ESP32 GND, on along the bottom edge.
route("GND", PWR, gnd_out, (gnd_out[0], Y_GND), (X_R2, Y_GND), P("R2", "2"))
route("GND", PWR, (gnd_out[0], esp[12][1]), esp[12])
route("GND", PWR, P("Q1", "3"), (P("Q1", "3")[0], Y_GND))
# Gate drive: GPIO20 -> R1 (on the lane) -> gate node (Q1 G, R2 pin 1).
route("/PWR_EN", SIG, esp[14], (X_EN_V, esp[14][1]), (X_EN_V, Y_EN), P("R1", "1"))
route("Net-(Q1-G)", SIG, P("R1", "2"), P("Q1", "1"), P("R2", "1"))
# Q1 drain -> HC-SR04 GND.
route("/SENSOR_GND", SIG, P("Q1", "2"), (P("Q1", "2")[0], Y_D), (X_U3, Y_D), P("U3", "4"))
# Sensor signals.
route("/TRIG", SIG, esp[16], (X_TRIG_V, esp[16][1]), (X_TRIG_V, Y_TRIG), (X_TRIG_UP, Y_TRIG),
      (X_TRIG_UP, P("U3", "2")[1]), P("U3", "2"))
route("/ECHO", SIG, esp[15], (X_ECHO_V, esp[15][1]), (X_ECHO_V, Y_ECHO), (X_ECHO_UP, Y_ECHO),
      (X_ECHO_UP, P("U3", "3")[1]), P("U3", "3"))

# ---- outline and texts

rect = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT)
rect.SetStart(VECTOR2I(FromMM(X0), FromMM(Y0)))
rect.SetEnd(VECTOR2I(FromMM(X0 + W), FromMM(Y0 + H)))
rect.SetLayer(pcbnew.Edge_Cuts)
rect.SetWidth(FromMM(0.15))
board.Add(rect)


def text(s, x, y, layer=pcbnew.F_SilkS, size=1.0, mirror=False, rot=0):
    tx = pcbnew.PCB_TEXT(board)
    tx.SetText(s)
    tx.SetPosition(VECTOR2I(FromMM(x), FromMM(y)))
    tx.SetLayer(layer)
    tx.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
    tx.SetTextThickness(FromMM(size * 0.15))
    tx.SetTextAngleDegrees(rot)
    if mirror:
        tx.SetMirrored(True)
    board.Add(tx)


text("U3 HC-SR04", X_U3 - 2.0, Y_U3 - 3.5, size=0.9)
for label, pin in [("VCC", "1"), ("TRIG", "2"), ("ECHO", "3"), ("GND", "4")]:
    text(label, X_U3 - 3.2, P("U3", pin)[1], size=0.8)
text("G D S", X_Q - 2.54, Y_Q - 3.0, size=0.8)
# Part names and values (silkscreen is on the component side only, so overlap with copper does not matter)
text("ESP32-C6 Super Mini", ESP_X - 7.62, ESP_Y - 12.0, size=0.9, rot=90)
text("IRLZ44NPBF", X_Q - 1.5, Y_Q + 6.0, size=0.9)
text("100R", X_R1 + 3.8, 87.2, size=0.9)
text("100k", X_R2 + 5.6, Y_Q + 3.8, size=0.9, rot=90)
text("Water level sensor v3", CX, Y0 + 1.6, size=0.9)
# Names on the copper too (mirrored, so they read correctly on the etched board); they show in both the toner and the dry-film prints
def cu(s, x, y, rot=0):
    text(s, x, y, layer=pcbnew.B_Cu, size=1.0, mirror=True, rot=rot)
cu("VOUT", 118.5, 51.7)
cu("U2 ESP32-C6", ESP_X - 7.62, ESP_Y - 19.0, rot=90)
cu("Q1 IRLZ44NPBF", 160.0, 69.3)
cu("R2 100k", 165.5, 76.5)
cu("R1 100R", 165.5, 84.0)
cu("U3", 167.8, 52.0)


out = f"{KDIR}/water_level.kicad_pcb"
pcbnew.SaveBoard(out, board)
s = open(out).read()
s = re.sub(r'\(title_block.*?\n\t\)\n', """(title_block
\t\t(title "Water level sensor v3")
\t\t(date "2026-12-21")
\t\t(comment 1 "Single-sided, B.Cu only, THT parts, 60 x 40 mm")
\t\t(comment 2 "Boardoza TPS63020 on the back on M2 standoffs, Q1 IRLZ44NPBF")
\t)
""", s, count=1, flags=re.S)
open(out, "w").write(s)
