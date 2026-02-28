from pathlib import Path
import re

import pandas as pd


REQUIRED_COLUMNS = ["plate_num", "plate_well", "concentration", "sample_name"]
WELL_PATTERN = re.compile(r"^[A-H](?:[1-9]|1[0-2])$")


def validate_input_csv(csv_path):
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(f"Input file not found: {csv_path}")

    data = pd.read_csv(csv_path)

    missing = [c for c in REQUIRED_COLUMNS if c not in data.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    if data.empty:
        raise ValueError("Input CSV is empty.")

    plate_num = pd.to_numeric(data["plate_num"], errors="coerce")
    if plate_num.isna().any():
        raise ValueError("Column 'plate_num' must contain numeric values.")
    if (plate_num % 1 != 0).any():
        raise ValueError("Column 'plate_num' must contain whole numbers.")
    if ((plate_num < 1) | (plate_num > 6)).any():
        raise ValueError("Column 'plate_num' must be between 1 and 6 (deck slots 1-6).")

    wells = data["plate_well"].astype(str).str.upper().str.strip()
    invalid_wells = wells[~wells.str.match(WELL_PATTERN)]
    if not invalid_wells.empty:
        raise ValueError(
            "Column 'plate_well' contains invalid wells (expected A1-H12). "
            f"Examples: {invalid_wells.head(5).tolist()}"
        )

    concentration = pd.to_numeric(data["concentration"], errors="coerce")
    if concentration.isna().any():
        raise ValueError("Column 'concentration' must contain numeric values.")
    if (concentration < 0).any():
        raise ValueError("Column 'concentration' cannot contain negative values.")

    sample_name = data["sample_name"].astype(str).str.strip()
    if (sample_name == "").any():
        raise ValueError("Column 'sample_name' cannot contain blank values.")

    # Normalize fields before downstream use.
    data["plate_num"] = plate_num.astype(int)
    data["plate_well"] = wells
    data["concentration"] = concentration.astype(float)
    data["sample_name"] = sample_name

    return data
