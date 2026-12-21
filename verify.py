
import hashlib
import sys


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify(path):
    with open(path, "r", newline="") as f:
        lines = f.readlines()

    header = []
    i = 0

    # Read the metadata header
    while i < len(lines) and lines[i].startswith("#") and not lines[i].startswith("#end"):
        header.append(lines[i])
        i += 1

    if not header:
        return "TAMPERED", "Missing session header"

    previous_hash = sha256("".join(header))
    block = []
    expected_block = 1
    total_rows = 0
    last_sample = None
    last_time = None
    end_record = None
    warnings = []

    for line in lines[i:]:
        line = line.rstrip("\r\n")

        if not line:
            continue

        if end_record is not None:
            return "TAMPERED", "Unexpected data after final record"

        if line.startswith("H,"):
            parts = line.split(",")

            if len(parts) != 3:
                return "TAMPERED", "Malformed hash record"

            try:
                block_number = int(parts[1])
            except ValueError:
                return "TAMPERED", "Invalid block number"

            calculated = sha256(
                previous_hash + "".join(row + "\n" for row in block)
            )

            if block_number != expected_block or calculated != parts[2]:
                return "TAMPERED", f"Hash mismatch at block {block_number}"

            previous_hash = parts[2]
            block = []
            expected_block += 1

        elif line.startswith("#end,"):
            end_record = line.split(",")

        elif line.startswith("#"):
            return "TAMPERED", "Unexpected metadata inside data section"

        else:
            parts = line.split(",")

            if len(parts) != 8:
                return "TAMPERED", "Malformed sensor data row"

            try:
                sample = int(parts[0])
                timestamp = int(parts[1])
                values = [float(x) for x in parts[2:]]
            except ValueError:
                return "TAMPERED", "Invalid sensor data value"

            if last_sample is not None and sample != last_sample + 1:
                warnings.append(
                    f"Sample gap: {last_sample} -> {sample}"
                )

            if last_time is not None and timestamp <= last_time:
                warnings.append(
                    f"Non-increasing timestamp at sample {sample}"
                )

            last_sample = sample
            last_time = timestamp
            total_rows += 1
            block.append(line)

    if block:
        return "INCOMPLETE", "Unverified rows after last hash block"

    if end_record is None or len(end_record) != 3:
        return "INCOMPLETE", "Missing final #end record"

    try:
        recorded_rows = int(end_record[1])
    except ValueError:
        return "TAMPERED", "Invalid final row count"

    if recorded_rows != total_rows or end_record[2] != previous_hash:
        return "TAMPERED", "Final record does not match"

    if warnings:
        return "INTACT WITH WARNINGS", "; ".join(warnings)

    return "INTACT", f"{total_rows} rows, {expected_block - 1} hash blocks"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: py verify.py dataset/filename.csv")
        sys.exit(1)

    status, message = verify(sys.argv[1])
    print(f"{status}: {message}")

    sys.exit(0 if status == "INTACT" else 1)
