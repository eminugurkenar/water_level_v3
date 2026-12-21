#!/bin/sh
# Regenerate the print PDFs in kicad/fab/ from kicad/water_level.kicad_pcb.
# Run after gen_pcb.py (and DRC) whenever the PCB changes.
#
#   copper_bottom_toner.pdf          B.Cu + outline, black copper on white
#                                    (toner transfer)
#   copper_bottom_dryfilm_negative.pdf  the same, inverted: copper clear,
#                                    everything else black (negative-acting
#                                    dry film photoresist, printed on transparency)
#   component_placement.pdf          front silkscreen + fab layer + outline
#                                    (where each part goes, seen from the top)
#
# All are plotted 1:1 and not mirrored, i.e. seen from the component side, so
# the B.Cu text reads backwards on the page. That is the right way round when
# the printed side faces the copper (toner paper face down, transparency
# toner side down onto the film).
set -e
K="${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}"
cd "$(dirname "$0")"
PCB=water_level.kicad_pcb

"$K" pcb export pdf --mode-single --black-and-white \
    -l B.Cu,Edge.Cuts -o fab/copper_bottom_toner.pdf "$PCB"
"$K" pcb export pdf --mode-single --black-and-white --negative \
    -l B.Cu,Edge.Cuts -o fab/copper_bottom_dryfilm_negative.pdf "$PCB"
"$K" pcb export pdf --mode-single --black-and-white \
    -l F.Silkscreen,F.Fab,Edge.Cuts -o fab/component_placement.pdf "$PCB"
