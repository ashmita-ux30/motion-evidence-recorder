
"""
Save a recording session streamed by recorder.ino.

Windows usage:
    py logger.py
    py logger.py COM10

Keep the Arduino Serial Monitor CLOSED.
Press the board's button to start and stop.
"""

import os
import sys
import time
from datetime import datetime

import serial

# Windows COM port
PORT = sys.argv[1] if len(sys.argv) > 1 else "COM10"
BAUD = 115200

# Create dataset folder
os.makedirs("dataset", exist_ok=True)

# Connect to ESP32
ser = serial.Serial(PORT, BAUD, timeout=0.2)

# Create CSV filename
fname = datetime.now().strftime(
    "dataset/SESS_%Y%m%d_%H%M%S.csv"
)

print(f"Connected on {PORT}.")
print("Wait for the LED to blink, then press the button to start.")

f = None
last_sync = 0

try:
    while True:

        # Send laptop time until recording starts
        if f is None and time.time() - last_sync > 1:
            ser.write(("T%d\n" % int(time.time())).encode())
            last_sync = time.time()

        line = ser.readline().decode(
            errors="ignore"
        ).strip()

        if not line:
            continue

        if line.startswith("!"):
            print(line)
            continue

        if f is None:
            f = open(fname, "w", newline="\n")
            print("Recording ->", fname)

        f.write(line + "\n")
        f.flush()

        if line.startswith("#end"):
            print("Session closed by the board.")
            print("Saved:", fname)
            break

except KeyboardInterrupt:
    print("Stopped early: this file will fail the end-of-session check.")

except serial.SerialException as e:
    print("Serial connection error:", e)

finally:
    if f:
        f.close()

    ser.close()
    print("Logger closed.")
