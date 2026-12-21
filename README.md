# Mobile Device Motion Evidence Recorder

A tamper-evident motion recorder built on an **ESP32-S3** and an **MPU6050** accelerometer/gyroscope. It streams 100 Hz motion data to a laptop over USB, saves it as a hash-chained CSV, and lets you check whether the file was altered afterwards.

## Overview

Motion data from a device (a drop, a jerk, someone walking away with it) can act as digital evidence, but only if it can be shown to be genuine. This project records that data, protects it with a SHA-256 hash chain, and verifies it later.

## Features

- 100 Hz recording of 3-axis acceleration (g) and 3-axis angular velocity (degrees/second), in 30-second sessions
- Hash-chained evidence file: every 100 rows are hashed with the previous block's hash, ending with a final `#end` record
- Integrity checker that reports `INTACT`, `INCOMPLETE` or `TAMPERED`
- Two ways to collect data: a command-line logger and a live Streamlit dashboard
- Live graphs of acceleration, gyroscope and their magnitudes, with a preliminary high-motion alert
- Analysis script with statistics and saved graphs
- Laptop clock sent to the board for timestamps, and stored calibration values recorded in each file's header

## Technologies Used

| Area | Tools |
|---|---|
| Hardware | ESP32-S3, MPU6050 (±4 g, ±500 °/s), USB connection |
| Firmware | Arduino (C++), `recorder.ino` |
| Software | Python 3 |
| Libraries | pyserial, pandas, matplotlib, Streamlit, streamlit-autorefresh |
| Integrity | SHA-256 (`hashlib`) |

## Repository Structure

```
MNF_Assignment/
├── README.md
├── logger.py                 # command-line recorder
├── verify.py                 # integrity checker
├── analyze.py                # statistics and graphs
├── dataset/                  # recorded sessions and test CSVs
├── analysis_results/         # generated graph images (PNG)
├── firmware/recorder.ino     # ESP32-S3 sketch
└── Live_Motion_Monitor/
    ├── live_dashboard.py     # Streamlit live monitor
    ├── requirements.txt
    ├── README.txt            # dashboard quick-start
    └── Dataset/              # sessions saved from the dashboard
```

## Installation

1. Upload the firmware (`recorder.ino`) to the ESP32-S3 using the Arduino IDE.
2. Connect the MPU6050 to the board and plug it into the laptop by USB.
3. Install the Python libraries from the main folder:

```bash
pip install -r Live_Motion_Monitor/requirements.txt
pip install matplotlib
```

Note the board's COM port (the examples use `COM10`).

## Execution

Close Arduino Serial Monitor before running anything, because only one program can use the COM port at a time.

### Step 1: Collect data (choose one)

**Option A: Logger**

```bash
py logger.py COM10
```

The session is saved to `dataset/SESS_<date>_<time>.csv` and ends when the board sends the `#end` record.

**Option B: Live motion monitor**

```bash
cd Live_Motion_Monitor
py -m streamlit run live_dashboard.py
```

Set the port and baud rate (`115200`) in the sidebar and click **Connect**. Turn on **Save this session** and enter a folder to keep a CSV, or leave it off for live-only mode (the latest 1,200 samples stay in memory, and no file is written). Click **Reset for next test** between runs.

### Step 2: Verify the recording

```bash
py verify.py dataset/Walking_Test.csv
```

| Result | Meaning |
|---|---|
| `INTACT` | Hash chain and final record match |
| `INTACT WITH WARNINGS` | Valid, but sample gaps or non-increasing timestamps found |
| `INCOMPLETE` | Session did not finish properly |
| `TAMPERED` | Data was changed or the file is malformed |

### Step 3: Analyse and plot

```bash
py analyze.py                          # latest file in dataset/
py analyze.py dataset/Jerk_test.csv    # a specific file
```

Statistics print to the terminal, and the graphs are saved in `analysis_results/` as `<name>_acceleration.png` and `<name>_gyroscope.png`.

## Work Completed

- Designed the system around USB serial streaming, with the laptop saving the file and providing the clock
- Built the ESP32-S3 firmware with calibration and the hash-chained output format
- Wrote the logger, verifier and analysis scripts
- Built the live Streamlit dashboard with optional saving
- Recorded controlled tests and verified them (all `INTACT`, 3000 rows and 30 hash blocks each):

| File | Test |
|---|---|
| `Stationary_Baseline_Test.csv` | Device at rest (baseline) |
| `Walking_Test.csv` | Carried while walking |
| `Jerk_test.csv` | Sudden jerk |
| `Pickup_handelling_Test.csv` | Picking up and handling |
| `Walking_Test_Tampered.csv` | Walking test deliberately edited; `verify.py` reports `TAMPERED` |

- Generated acceleration and gyroscope graphs for the recordings in `analysis_results/`

## Important Notes

- The dashboard's motion alert is a preliminary threshold (acceleration above 2 g or rotation above 180 °/s). It does not prove a drop or identify who moved the device.
- A recording stopped early (for example with Ctrl+C) will fail verification, which is intended.
- Verification detects changes to the data, but it cannot prove who made the recording or that the sensor was placed honestly.
- Timestamps come from the laptop clock, so an incorrect laptop time gives incorrect start times.

## Learning Objectives

- Understand how motion sensors (accelerometer and gyroscope) capture device activity
- Apply digital forensics principles: evidence integrity, chain of custody and tamper detection
- Use hash chaining (SHA-256) to make a recording tamper-evident
- Stream and process serial data between an embedded board and a laptop
- Validate a detection method with controlled tests and recognise its limits

## Project Information

- **Project:** Mobile Device Motion Evidence Recorder
- **Course activity:** Mobile Network Forensics (MNF), December 2026
- **Author:** Ashmita Roy
