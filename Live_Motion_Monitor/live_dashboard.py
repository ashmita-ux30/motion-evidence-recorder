
import time
import queue
import threading
from datetime import datetime
from pathlib import Path

import pandas as pd
import serial
import streamlit as st
from streamlit_autorefresh import st_autorefresh


st.set_page_config(
    page_title="Motion Evidence Live Monitor",
    page_icon="📈",
    layout="wide"
)

st.title("Mobile Device Motion Evidence Recorder")
st.caption("Live MPU6050 monitoring over USB • ESP32-S3 • 100 Hz")


# SESSION STATE
defaults = {
    "messages": queue.Queue(),
    "worker": None,
    "stop_event": None,
    "samples": [],
    "status": "Disconnected",
    "last_line": "",
    "saved_file": "",
    "event_text": "No unusual motion flagged"
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# SERIAL WORKER
def serial_worker(port, baud, save_enabled, save_folder, messages, stop_event):

    ser = None
    output = None
    sync_sent = 0.0
    started = False

    try:
        ser = serial.Serial(port, baud, timeout=0.1)

        time.sleep(2)

        messages.put(("status", f"Connected to {port}; waiting for sensor data"))

        while not stop_event.is_set():

            if not started and time.time() - sync_sent >= 1.0:
                ser.write(f"T{int(time.time())}\n".encode("ascii"))
                sync_sent = time.time()

            raw = ser.readline()

            if not raw:
                continue

            line = raw.decode("utf-8", errors="replace").strip()

            if not line or line.startswith("!"):
                continue

            if line.startswith("#device,"):

                started = True

                if save_enabled:
                    folder = Path(save_folder).expanduser()
                    folder.mkdir(parents=True, exist_ok=True)

                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    output_path = folder / f"SESS_{stamp}.csv"

                    output = open(
                        output_path,
                        "w",
                        encoding="utf-8",
                        newline="\n"
                    )

                    messages.put(("saved_file", str(output_path)))

            # Preserve the original ESP32 records in the CSV.
            if output:
                output.write(line + "\n")
                output.flush()

            messages.put(("line", line))

            if line.startswith("#end,"):

                if output:
                    output.close()
                    output = None

                messages.put(("session_end", line))
                break

    except serial.SerialException as exc:
        messages.put(("error", f"Serial error: {exc}"))

    except Exception as exc:
        messages.put(("error", f"Unexpected error: {exc}"))

    finally:

        if output:
            output.close()

        if ser and ser.is_open:
            ser.close()

        messages.put(("disconnected", "Serial connection closed"))


# START CONNECTION
def start_worker(port, baud, save_enabled, save_folder):

    if st.session_state.worker and st.session_state.worker.is_alive():
        return

    st.session_state.samples = []
    st.session_state.saved_file = ""
    st.session_state.last_line = ""
    st.session_state.event_text = "Waiting for sensor data"

    stop_event = threading.Event()
    st.session_state.stop_event = stop_event

    worker = threading.Thread(
        target=serial_worker,
        args=(
            port,
            baud,
            save_enabled,
            save_folder,
            st.session_state.messages,
            stop_event
        ),
        daemon=True
    )

    st.session_state.worker = worker
    st.session_state.status = "Connecting..."
    worker.start()


# SIDEBAR
with st.sidebar:

    st.header("Connection")

    port = st.text_input(
        "ESP32 serial port",
        value="COM10"
    )

    baud = st.selectbox(
        "Baud rate",
        [115200, 460800],
        index=0
    )

    st.divider()

    st.header("Evidence storage")

    save_enabled = st.toggle(
        "Save this session",
        value=False
    )

    save_folder = st.text_input(
        "Save folder",
        value="",
        placeholder=r"Example: C:\MNF_Assignment\dataset"
    )

    st.caption(
        "For Google Drive, choose a folder inside your "
        "Google Drive for desktop location."
    )

    col1, col2 = st.columns(2)

    with col1:

        if st.button(
            "Connect",
            type="primary",
            use_container_width=True
        ):

            if save_enabled and not save_folder.strip():
                st.error("Enter a save folder, or turn saving off.")

            else:
                start_worker(
                    port.strip(),
                    int(baud),
                    save_enabled,
                    save_folder.strip() or "."
                )

    with col2:

        if st.button(
            "Disconnect",
            use_container_width=True
        ):

            if st.session_state.stop_event:
                st.session_state.stop_event.set()

            st.session_state.status = "Stopping..."

    # RESET BUTTON
    if st.button("Reset for next test", use_container_width=True):

        worker = st.session_state.worker

        if worker and worker.is_alive():

            st.warning(
                "The serial session is still closing. Wait until "
                "the recording has ended, then reset."
            )

        else:

            while True:
                try:
                    st.session_state.messages.get_nowait()
                except queue.Empty:
                    break

            st.session_state.samples = []
            st.session_state.last_line = ""
            st.session_state.saved_file = ""
            st.session_state.event_text = "No unusual motion flagged"
            st.session_state.worker = None
            st.session_state.stop_event = None
            st.session_state.status = "Ready for next test"

            st.success(
                "Dashboard cleared. Click Connect to start the next test."
            )


# PROCESS SERIAL MESSAGES
while True:

    try:
        kind, value = st.session_state.messages.get_nowait()

    except queue.Empty:
        break

    if kind == "status":
        st.session_state.status = value

    elif kind == "error":
        st.session_state.status = value

    elif kind == "saved_file":
        st.session_state.saved_file = value

    elif kind == "disconnected":

        if st.session_state.status != "Session ended by ESP32":
            st.session_state.status = value

    elif kind == "session_end":
        st.session_state.status = "Session ended by ESP32"

    elif kind == "line":

        st.session_state.last_line = value
        fields = value.split(",")

        if len(fields) == 8 and not value.startswith(("#", "H,")):

            try:

                sample = {
                    "sample_no": int(fields[0]),
                    "t_ms": int(fields[1]),
                    "ax": float(fields[2]),
                    "ay": float(fields[3]),
                    "az": float(fields[4]),
                    "gx": float(fields[5]),
                    "gy": float(fields[6]),
                    "gz": float(fields[7])
                }

                sample["accel_mag"] = (
                    sample["ax"] ** 2
                    + sample["ay"] ** 2
                    + sample["az"] ** 2
                ) ** 0.5

                sample["gyro_mag"] = (
                    sample["gx"] ** 2
                    + sample["gy"] ** 2
                    + sample["gz"] ** 2
                ) ** 0.5

                st.session_state.samples.append(sample)

                st.session_state.samples = (
                    st.session_state.samples[-1200:]
                )

                if (
                    sample["accel_mag"] > 2.0
                    or sample["gyro_mag"] > 180.0
                ):

                    st.session_state.event_text = (
                        f"Possible high-motion event near "
                        f"{sample['t_ms'] / 1000:.2f} s "
                        "(preliminary threshold alert, not a confirmed drop)"
                    )

            except (ValueError, IndexError):
                pass


# REFRESH DASHBOARD
st_autorefresh(
    interval=1000,
    key="motion_refresh"
)


# SESSION INFORMATION
samples = st.session_state.samples

col1, col2, col3 = st.columns(3)

col1.metric(
    "Connection / session",
    st.session_state.status
)

col2.metric(
    "Samples received",
    len(samples)
)

col3.metric(
    "Latest sample time",
    f"{samples[-1]['t_ms'] / 1000:.2f} s" if samples else "—"
)


# EVIDENCE STORAGE STATUS
if st.session_state.saved_file:

    st.success(
        f"Evidence file: {st.session_state.saved_file}"
    )

elif save_enabled:

    st.info(
        "Saving is enabled; the CSV will be created "
        "when the board sends its session header."
    )

else:

    st.info(
        "Live-only mode: recent readings are held in RAM. "
        "No recording file is created."
    )


# LIVE MOTION STATUS
st.subheader("Live motion status")
st.write(st.session_state.event_text)


# LIVE GRAPHS
if samples:

    df = pd.DataFrame(samples)
    df["time_s"] = df["t_ms"] / 1000.0

    plot_df = df.iloc[::5].copy()

    if plot_df.index[-1] != df.index[-1]:
        plot_df = pd.concat([
            plot_df,
            df.iloc[[-1]]
        ])

    left, right = st.columns(2)

    with left:

        st.markdown("**Accelerometer (g)**")

        st.line_chart(
            plot_df.set_index("time_s")[["ax", "ay", "az"]],
            height=280
        )

        st.markdown("**Acceleration magnitude (g)**")

        st.line_chart(
            plot_df.set_index("time_s")[["accel_mag"]],
            height=180
        )

    with right:

        st.markdown("**Gyroscope (degrees/second)**")

        st.line_chart(
            plot_df.set_index("time_s")[["gx", "gy", "gz"]],
            height=280
        )

        st.markdown("**Gyroscope magnitude (degrees/second)**")

        st.line_chart(
            plot_df.set_index("time_s")[["gyro_mag"]],
            height=180
        )

else:

    st.warning(
        "No numeric samples yet. Close Arduino Serial Monitor, "
        "connect the board, and wait for the session to begin."
    )


# TROUBLESHOOTING
with st.expander("Latest serial record / troubleshooting"):

    st.code(
        st.session_state.last_line or "No serial records received yet."
    )

    st.caption(
        "Only one program can use the COM port at a time. "
        "Close Arduino Serial Monitor before connecting."
    )


# FOOTER
st.caption(
    "Alerts are preliminary threshold flags. Validate them "
    "with controlled tests; they do not prove a drop or "
    "identify who moved the device."
)
