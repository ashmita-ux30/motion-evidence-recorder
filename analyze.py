import csv
import sys
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

# Column names from the ESP32-S3 recording format
COLUMNS = [
    "sample_no", "t_ms",
    "ax", "ay", "az",
    "gx", "gy", "gz"
]

DATASET_DIR = Path("dataset")
OUTPUT_DIR = Path("analysis_results")


def find_csv():
    """Find the latest CSV recording."""
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        if not path.exists():
            raise FileNotFoundError(f"CSV file not found: {path}")
        return path

    files = list(DATASET_DIR.glob("SESS_*.csv"))

    if not files:
        raise FileNotFoundError(
            "No recording CSV found in the dataset folder."
        )

    return max(files, key=lambda file: file.stat().st_mtime)


def load_recording(path):
    """Read valid sensor rows and ignore metadata/hash records."""
    rows = []

    with open(path, "r", newline="", encoding="utf-8") as file:
        reader = csv.reader(file)

        for row in reader:
            if len(row) != len(COLUMNS):
                continue

            try:
                values = [float(value.strip()) for value in row]
                rows.append(values)
            except ValueError:
                continue

    if not rows:
        raise ValueError("No valid sensor readings found in the CSV.")

    df = pd.DataFrame(rows, columns=COLUMNS)

    return df


def analyze(df):
    """Calculate basic motion statistics."""
    # Convert milliseconds to seconds
    df["time_s"] = df["t_ms"] / 1000.0

    # Calculate acceleration and gyroscope magnitudes
    df["accel_magnitude"] = (
        df["ax"]**2 + df["ay"]**2 + df["az"]**2
    ) ** 0.5

    df["gyro_magnitude"] = (
        df["gx"]**2 + df["gy"]**2 + df["gz"]**2
    ) ** 0.5

    print("\n========== MOTION ANALYSIS ==========")
    print(f"Total samples: {len(df)}")
    print(f"Recording duration: {df['time_s'].max():.2f} seconds")

    print("\nAcceleration statistics (g):")
    print(df[["ax", "ay", "az", "accel_magnitude"]].describe())

    print("\nGyroscope statistics (degrees/second):")
    print(df[["gx", "gy", "gz", "gyro_magnitude"]].describe())

    return df


def create_graphs(df, filename):
    """Generate and save sensor graphs."""
    OUTPUT_DIR.mkdir(exist_ok=True)

    # Acceleration graph
    plt.figure(figsize=(12, 5))
    plt.plot(df["time_s"], df["ax"], label="X")
    plt.plot(df["time_s"], df["ay"], label="Y")
    plt.plot(df["time_s"], df["az"], label="Z")
    plt.title("MPU6050 Accelerometer Readings")
    plt.xlabel("Time (seconds)")
    plt.ylabel("Acceleration (g)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    accel_file = OUTPUT_DIR / f"{filename}_acceleration.png"
    plt.savefig(accel_file)
    plt.close()

    # Gyroscope graph
    plt.figure(figsize=(12, 5))
    plt.plot(df["time_s"], df["gx"], label="X")
    plt.plot(df["time_s"], df["gy"], label="Y")
    plt.plot(df["time_s"], df["gz"], label="Z")
    plt.title("MPU6050 Gyroscope Readings")
    plt.xlabel("Time (seconds)")
    plt.ylabel("Angular velocity (degrees/second)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    gyro_file = OUTPUT_DIR / f"{filename}_gyroscope.png"
    plt.savefig(gyro_file)
    plt.close()

    print("\nGraphs saved:")
    print(accel_file)
    print(gyro_file)


def main():
    try:
        csv_path = find_csv()
        print(f"Analyzing recording: {csv_path}")

        df = load_recording(csv_path)
        df = analyze(df)

        create_graphs(df, csv_path.stem)

        print("\nAnalysis completed successfully.")

    except Exception as error:
        print(f"\nERROR: {error}")


if __name__ == "__main__":
    main()