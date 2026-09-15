from math import ceil
from pathlib import Path

import pandas as pd

from run_output_utils import build_output_dir_name, build_output_name
from simulation_utils import write_simulation_runlog


def _well_order_96():
    rows = list("ABCDEFGH")
    cols = list(range(1, 13))
    return [f"{row}{col}" for col in cols for row in rows]


def _load_dna_input(dna_file, data_format):
    if data_format == "plate_reader":
        plate = pd.read_csv(dna_file, index_col=0)
        cols = [str(i) for i in range(1, 13)]
        missing_cols = [c for c in cols if c not in plate.columns]
        if missing_cols:
            raise ValueError(f"plate_reader format must include columns 1-12. Missing: {missing_cols}")
        dna_values = []
        for c in cols:
            dna_values.extend(plate[c].tolist())
        dna_col = pd.Series(dna_values, name="dna_con")
    elif data_format == "dna_column":
        plate = pd.read_csv(dna_file)
        if "dna_con" not in plate.columns:
            raise ValueError("dna_column format requires a 'dna_con' column.")
        dna_col = plate["dna_con"]
    else:
        raise ValueError("data_format must be 'plate_reader' or 'dna_column'.")

    dna_col = pd.to_numeric(dna_col, errors="coerce")
    if dna_col.isna().any():
        raise ValueError("DNA concentrations contain non-numeric values.")
    if (dna_col < 0).any():
        raise ValueError("DNA concentrations cannot be negative.")
    if len(dna_col) > 96:
        raise ValueError("Input contains more than 96 wells; expected max 96.")

    return dna_col.reset_index(drop=True)


def create_normalization_protocol(
    dna_file="dna_column.csv",
    data_format="dna_column",
    base_name="normalization_run",
    sample_min=2.0,
    total_vol_min=25.0,
    final_con=5.0,
    input_plate_type="nest_96_wellplate_100ul_pcr_full_skirt",
    output_plate_type="nest_96_wellplate_100ul_pcr_full_skirt",
    low_con_add=0.0,
    tip_type="filtered",
    simulate_run="no",
    input_directory="input_files",
    output_directory="output_files",
    template_file="DM-normalization_template.py",
):
    if sample_min < 1:
        raise ValueError("sample_min must be >= 1.0 µL.")
    if total_vol_min <= 0:
        raise ValueError("total_vol_min must be > 0.")
    if final_con <= 0:
        raise ValueError("final_con must be > 0.")
    if low_con_add < 0:
        raise ValueError("low_con_add must be >= 0.")
    if tip_type not in {"filtered", "not_filtered"}:
        raise ValueError("tip_type must be 'filtered' or 'not_filtered'.")
    if simulate_run not in {"yes", "no"}:
        raise ValueError("simulate_run must be 'yes' or 'no'.")

    project_dir = Path(__file__).resolve().parent
    input_directory = project_dir / input_directory
    output_root = project_dir / output_directory
    template_path = project_dir / template_file
    dna_path = input_directory / dna_file

    if not dna_path.exists():
        raise FileNotFoundError(f"Input file {dna_file} not found in {input_directory}.")
    if not template_path.exists():
        raise FileNotFoundError(f"Template file not found: {template_path}")

    dna_col = _load_dna_input(dna_path, data_format)
    wells = _well_order_96()[: len(dna_col)]

    plate_con = pd.DataFrame(
        {"source_well": wells, "destination_well": wells, "dna_con": dna_col.astype(float)}
    )

    target_mass_ng = final_con * total_vol_min
    dna_ul = []
    water_ul = []
    flags = []

    for con in plate_con["dna_con"]:
        if con <= 0:
            dna_ul.append(0.0)
            water_ul.append(0.0)
            flags.append("no_signal")
            continue

        if con < final_con:
            dna_ul.append(float(low_con_add))
            water_ul.append(0.0)
            flags.append("too_low")
            continue

        sample_vol = max(sample_min, target_mass_ng / con)
        diluent_vol = (con * sample_vol / final_con) - sample_vol

        # Zero-out physically invalid transfers for a 100 uL PCR plate.
        if sample_vol < 0 or diluent_vol < 0 or sample_vol > 100 or diluent_vol > 100 or (sample_vol + diluent_vol) > 100:
            dna_ul.append(0.0)
            water_ul.append(0.0)
            flags.append("overage")
        else:
            dna_ul.append(sample_vol)
            water_ul.append(diluent_vol)
            flags.append("ok")

    plate_con["dna_ul"] = dna_ul
    plate_con["water_ul"] = water_ul
    plate_con["status"] = flags
    output_plate_name = build_output_name(base_name)
    output_directory = output_root / build_output_dir_name(base_name)
    plate_con["output_plate_name"] = output_plate_name
    plate_con = plate_con.round(2)

    overages = plate_con[plate_con["status"] == "overage"].copy()
    too_low = plate_con[plate_con["status"].isin(["too_low", "no_signal"])].copy()

    reservoir_water_vol = round(plate_con["water_ul"].sum() + 5000, 2)

    print(f"---> Minimum DNA Concentration = {plate_con['dna_con'].min():.2f}")
    print(f"---> Maximum DNA Concentration = {plate_con['dna_con'].max():.2f}")
    print(f"---> Average DNA Concentration = {plate_con['dna_con'].mean():.2f}")
    print(f"---> Total Water Needed for Reservoir = {reservoir_water_vol:.2f} µL")
    print("---> Includes extra 5 mL of water")
    print(f"---> Samples too low for target concentration = {len(too_low)}")
    print(f"---> Samples with overage volumes = {len(overages)}")

    water_rows = plate_con[plate_con["water_ul"] > 0]
    dna_rows = plate_con[plate_con["dna_ul"] > 0]
    # The water stage reuses one tip per pipette, so it costs at most one tip each.
    water_p20_tips = int(bool((water_rows["water_ul"] <= 20).any()))
    water_p300_tips = int(bool((water_rows["water_ul"] > 20).any()))
    total_p20_tips = water_p20_tips + int((dna_rows["dna_ul"] <= 20).sum())
    total_p300_tips = water_p300_tips + int((dna_rows["dna_ul"] > 20).sum())

    p20_slots = [5, 11]
    p300_slots = [10]
    racks_needed_p20 = ceil(total_p20_tips / 96) if total_p20_tips else 0
    racks_needed_p300 = ceil(total_p300_tips / 96) if total_p300_tips else 0

    print("\nDeck layout:")
    print(f"  Input plate ({input_plate_type}) -> slot 8")
    print(f"  Output plate ({output_plate_type}) -> slot 9")
    print("  Water reservoir (50 mL) -> slot 6, well A1")
    print(f"  P20 tip racks -> slots {p20_slots if total_p20_tips else 'none'}")
    print(f"  P300 tip racks -> slots {p300_slots if total_p300_tips else 'none'}")
    print(f"  P20 tips needed = {total_p20_tips} (refills: {max(0, racks_needed_p20 - len(p20_slots))})")
    print(f"  P300 tips needed = {total_p300_tips} (refills: {max(0, racks_needed_p300 - len(p300_slots))})")

    output_directory.mkdir(parents=True, exist_ok=True)
    plate_con.to_csv(output_directory / f"{base_name}_normalization.csv", index=False)
    overages.to_csv(output_directory / f"{base_name}_overages.csv", index=False)
    too_low.to_csv(output_directory / f"{base_name}_too_low.csv", index=False)

    protocol_data = plate_con[
        ["source_well", "destination_well", "output_plate_name", "dna_ul", "water_ul"]
    ].to_csv(
        index=False, sep="\t"
    )

    with open(template_path, "r") as template:
        template_data = template.read()

    template_data = template_data.replace("NORMALIZATION_DATA", protocol_data)
    template_data = template_data.replace("NORMALIZATION_PROTOCOL_NAME", f"{base_name} Normalization")
    template_data = template_data.replace("SOURCE_PLATE_TYPE_VARIABLE", input_plate_type)
    template_data = template_data.replace("DEST_PLATE_TYPE_VARIABLE", output_plate_type)
    template_data = template_data.replace("TIP_TYPE_VARIABLE", tip_type)
    template_data = template_data.replace("RESERVOIR_WATER_VOLUME_UL", str(reservoir_water_vol))

    protocol_path = output_directory / f"{base_name}_normalization_protocol.py"
    with open(protocol_path, "w") as protocol_file:
        protocol_file.write(template_data)

    simulation_path = output_directory / f"{base_name}_simulation.txt"
    write_simulation_runlog(
        protocol_path,
        simulation_path,
        print_to_screen=(simulate_run == "yes"),
    )
