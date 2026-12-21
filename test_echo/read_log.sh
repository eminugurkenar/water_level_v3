#!/bin/bash
# Streams the ESP32's USB serial output to the terminal and to a log file,
# reconnecting whenever the port disappears (reset, re-flash, deep sleep).
# Usage: ./read_log.sh [logfile]       (default: echo_test.log)
# Ctrl-C to stop. Stop it before uploading: only one program may open the port.

LOG="${1:-echo_test.log}"
echo "Logging to $LOG (Ctrl-C to stop)"

while true; do
  PORT=$(ls /dev/cu.usbmodem* 2>/dev/null | head -1)
  if [ -n "$PORT" ]; then
    echo "--- $PORT up $(date +%T) ---" | tee -a "$LOG"
    stty -f "$PORT" 115200 raw 2>/dev/null
    cat "$PORT" | tee -a "$LOG"
    echo "--- $PORT down $(date +%T) ---" | tee -a "$LOG"
  fi
  sleep 0.2
done
