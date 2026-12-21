#!/bin/bash
# Summarises a test_echo log: readings as water_level_v2.ino would report them,
# ping results by position after power-on, and resets (brownouts).
# Usage: ./summary.sh [logfile]       (default: echo_test.log)

LOG="${1:-echo_test.log}"
export LC_ALL=C  # "." as decimal separator regardless of locale

echo "Readings (what the firmware would report):"
grep -E '^#[0-9]+ reading' "$LOG" | awk '
  / OK / { ok++; split($4, a, "="); cm=a[2]; sum+=cm; if (min==""||cm<min) min=cm; if (cm>max) max=cm; next }
         { fail++ }
  END {
    printf "  %d readings: %d OK, %d FAIL (would report 999 cm)\n", ok+fail, ok, fail
    if (ok) printf "  OK distances: min %.1f  avg %.1f  max %.1f cm\n", min, sum/ok, max
  }'

echo
echo "Runs of consecutive readings:"
grep -E '^#[0-9]+ reading' "$LOG" | awk '{ print (/ OK /) ? "OK" : "FAIL" }' | uniq -c

echo
echo "Pings by position after power-on (OK / no-echo / no-response):"
grep -E '^ +ping[0-9]' "$LOG" | awk '
  { p=$1; n[p]++ }
  $3=="rose=0" { nr[p]++; next }
  $NF=="OK"    { ok[p]++; next }
               { ne[p]++ }
  END { for (p in n) printf "  %s: %4d / %4d / %4d\n", p, ok[p], ne[p], nr[p] }' | sort -V

echo
echo "Resets: $(grep -c '=== test_echo' "$LOG") starts, $(grep -c 'Brownout' "$LOG") brownouts"
