from math import ceil
from pathlib import Path
import re
from datetime import datetime

import pandas as pd


REQUIRED_COLUMNS = ["plate_well", "sample_name", "cherrypick"]
WELL_PATTERN = re.compile(r"^([A-Ha-h])0*([1-9]|1[0-2])$")
VALID_PICK_VALUES = {"", "yes", "no"}


def _destination_wells(required_dest_plates):
    rows = list("ABCDEFGH")
    cols = list(range(1, 13))
    one_plate = [f"{row}{col}" for col in cols for row in rows]
    return one_plate * required_dest_plates


def _convert_excel_to_csv(source_excel_dir, source_csv_dir):
    excel_files = sorted(source_excel_dir.glob("*.xlsx"))
    if len(excel_files) != 1:
        raise ValueError(
            f"Expected exactly 1 .xlsx in {source_excel_dir}, found {len(excel_files)}."
        )

    for csv_file in source_csv_dir.glob("*.csv"):
        csv_file.unlink()

    workbook = excel_files[0]
    sheets = pd.read_excel(workbook, sheet_name=None)
    for i, (sheet_name, df) in enumerate(sheets.items(), start=1):
        out_name = f"{i}_{sheet_name}.csv"
        df.to_csv(source_csv_dir / out_name, index=False, encoding="utf-8")


def _load_csv_sources(source_csv_dir, source_slots, rejected_rows):
    csv_files = sorted(source_csv_dir.glob("*.csv"))
    if not csv_files:
        raise ValueError(f"No CSV files found in {source_csv_dir}")

    frames = []
    for idx, csv_path in enumerate(csv_files, start=1):
        try:
            df = pd.read_csv(csv_path)
        except Exception as exc:
            rejected_rows.append(
                {
                    "file": csv_path.name,
                    "row_number": "",
                    "plate_well": "",
                    "sample_name": "",
                    "cherrypick": "",
                    "reason": f"Failed to read CSV: {exc}",
                }
            )
            continue

        missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            rejected_rows.append(
                {
                    "file": csv_path.name,
                    "row_number": "",
                    "plate_well": "",
                    "sample_name": "",
                    "cherrypick": "",
                    "reason": f"Missing required columns: {missing}",
                }
            )
            continue

        valid_rows = []
        for row_idx, row in df.iterrows():
            raw_well = str(row["plate_well"]).strip().upper()
            sample_name = str(row["sample_name"]).strip()
            pick_value = str(row["cherrypick"]).strip().lower()
            if pick_value == "nan":
                pick_value = ""

            reason = None
            match = WELL_PATTERN.match(raw_well)
            if not match:
                reason = "Invalid plate_well (expected A1-H12)."
            elif sample_name == "" or sample_name.lower() == "nan":
                reason = "sample_name is blank."
            elif pick_value not in VALID_PICK_VALUES:
                reason = "cherrypick must be yes, no, or blank."

            if reason:
                rejected_rows.append(
                    {
                        "file": csv_path.name,
                        "row_number": row_idx + 2,
                        "plate_well": raw_well,
                        "sample_name": sample_name,
                        "cherrypick": pick_value,
                        "reason": reason,
                    }
                )
                continue

            normalized_well = f"{match.group(1).upper()}{int(match.group(2))}"
            valid_rows.append(
                {
                    "plate_name": csv_path.stem.split("_", 1)[1] if "_" in csv_path.stem else csv_path.stem,
                    "plate_num": idx,
                    "source_stage": ((idx - 1) // len(source_slots)) + 1,
                    "source_slot": source_slots[(idx - 1) % len(source_slots)],
                    "plate_well": normalized_well,
                    "sample_name": sample_name,
                    "cherrypick": pick_value == "yes",
                }
            )

        if valid_rows:
            frames.append(pd.DataFrame(valid_rows))

    if not frames:
        raise ValueError("No valid rows found after input validation.")

    return pd.concat(frames, ignore_index=True), len(csv_files)


def _write_run_readme(output_dir, base_name, summary):
    readme_path = output_dir / f"{base_name}_README.md"
    lines = []
    lines.append(f"# Cherry-picking run: {base_name}")
    lines.append("")
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append("## Summary")
    lines.append(f"- Transfers: {summary['transfers']}")
    lines.append(f"- Transfer volume: {summary['sample_vol']:.2f} uL")
    lines.append(f"- Total volume: {summary['total_volume']:.2f} uL")
    lines.append(f"- Source stages: {summary['source_stages']}")
    lines.append(f"- Source plate type: `{summary['source_plate_type']}`")
    lines.append(f"- Destination plate type: `{summary['dest_plate_type']}`")
    lines.append(f"- Pipette: `{summary['pipette_type']}` on `{summary['pipette_mount']}`")
    lines.append("")
    lines.append("## Deck layout")
    lines.append(f"- Source slots (reused by stage): {summary['source_slots']}")
    lines.append(f"- Destination slots: {summary['destination_slots']}")
    lines.append(f"- Tip rack slots: {summary['tip_slots']}")
    lines.append(f"- Tip refills required: {summary['tip_refills']}")
    lines.append("")
    lines.append("## Stage mapping")
    for stage, mapping in summary["stage_map"].items():
        lines.append(f"- Stage {stage}: {mapping}")

    with open(readme_path, "w") as rf:
        rf.write("\n".join(lines))


def create_cherrypicking_protocol(
    base_name="cherrypick_run",
    sample_vol=5.0,
    source_plate_type="nest_96_wellplate_100ul_pcr_full_skirt",
    dest_plate_type="nest_96_wellplate_100ul_pcr_full_skirt",
    tip_type="filtered",
    excel_file="no",
    simulate_run="no",
    write_readme="yes",
    input_directory="input_files",
    output_directory="output_files",
    template_file="DM-cherrypicking_template.py",
):
    if sample_vol < 1.0:
        raise ValueError("sample_vol must be >= 1.0 uL (2.0 uL recommended minimum).")
    if tip_type not in {"filtered", "not_filtered"}:
        raise ValueError("tip_type must be 'filtered' or 'not_filtered'.")
    if excel_file not in {"yes", "no"}:
        raise ValueError("excel_file must be 'yes' or 'no'.")
    if simulate_run not in {"yes", "no"}:
        raise ValueError("simulate_run must be 'yes' or 'no'.")
    if write_readme not in {"yes", "no"}:
        raise ValueError("write_readme must be 'yes' or 'no'.")

    # Automatic deck layout for cherry-picking.
    source_slots_list = [1, 2, 3, 4, 5, 6, 7]
    destination_slots_list = [8, 9]

    project_dir = Path(__file__).resolve().parent
    input_dir = project_dir / input_directory
    output_dir = project_dir / output_directory
    template_path = project_dir / template_file

    source_csv_dir = input_dir / "source_csvs"
    source_excel_dir = input_dir / "source_excel"

    source_csv_dir.mkdir(parents=True, exist_ok=True)
    source_excel_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not template_path.exists():
        raise FileNotFoundError(f"Template file not found: {template_path}")

    if excel_file == "yes":
        _convert_excel_to_csv(source_excel_dir, source_csv_dir)

    rejected_rows = []
    source_data, total_source_csvs = _load_csv_sources(source_csv_dir, source_slots_list, rejected_rows)
    cherry_samples = source_data[source_data["cherrypick"]].copy()

    if rejected_rows:
        rejected_path = output_dir / f"{base_name}_rejected_rows.csv"
        pd.DataFrame(rejected_rows).to_csv(rejected_path, index=False)
        print(f"---> Validation report written: {rejected_path}")

    if cherry_samples.empty:
        raise ValueError("No rows marked cherrypick='yes' were found after validation.")

    required_dest_plates = ceil(len(cherry_samples) / 96)
    if required_dest_plates > len(destination_slots_list):
        raise ValueError(
            f"Cherry-picking supports up to 192 selected samples. Found {len(cherry_samples)}."
        )

    cherry_wells = _destination_wells(required_dest_plates)[: len(cherry_samples)]
    cherry_plate_num = [((i // 96) + 1) for i in range(len(cherry_samples))]

    cherry_samples.insert(4, "cherry_plate_num", cherry_plate_num)
    cherry_samples.insert(5, "cherry_well", cherry_wells)
    cherry_samples["sample_vol"] = float(sample_vol)

    stage_count = int(cherry_samples["source_stage"].max())

    using_p20 = sample_vol <= 20
    pipette_type = "p20_single_gen2" if using_p20 else "p300_single_gen2"
    pipette_mount = "right" if using_p20 else "left"
    tiprack_type = (
        "opentrons_96_filtertiprack_20ul" if using_p20 and tip_type == "filtered" else
        "opentrons_96_tiprack_20ul" if using_p20 else
        "opentrons_96_filtertiprack_200ul" if tip_type == "filtered" else
        "opentrons_96_tiprack_300ul"
    )

    tips_needed = len(cherry_samples)
    tipracks_needed = ceil(tips_needed / 96)

    available_tip_slots = [
        slot for slot in range(11, 0, -1)
        if slot not in set(source_slots_list) and slot not in set(destination_slots_list[:required_dest_plates])
    ]
    if not available_tip_slots:
        raise ValueError("No available tip slots after automatic source/destination assignment.")
    tip_slots_list = available_tip_slots[: min(tipracks_needed, len(available_tip_slots))]

    tip_refills = max(0, tipracks_needed - len(tip_slots_list))

    stage_map = {}
    for stage in range(1, stage_count + 1):
        stage_rows = cherry_samples[cherry_samples["source_stage"] == stage]
        pairs = []
        for plate_num in sorted(stage_rows["plate_num"].unique().tolist()):
            slot = int(stage_rows[stage_rows["plate_num"] == plate_num]["source_slot"].iloc[0])
            pairs.append(f"plate {plate_num}->slot {slot}")
        stage_map[stage] = ", ".join(pairs)

    print(f"---> {len(cherry_samples)} samples selected for cherrypicking")
    print(f"---> Source CSV files detected: {total_source_csvs}")
    print(f"---> Source stages required: {stage_count}")
    print(f"---> Last destination well used: plate {cherry_plate_num[-1]}, well {cherry_wells[-1]}")
    print(f"---> Transfer volume per sample: {sample_vol:.2f} uL")

    print("\nDeck layout:")
    print(f"  Source slots (reused by stage) -> {source_slots_list}")
    print(f"  Destination slots -> {destination_slots_list[:required_dest_plates]}")
    print(f"  Tip racks ({'P20' if using_p20 else 'P300'}) -> slots {tip_slots_list}")
    print(f"  Tips needed = {tips_needed} (refills: {tip_refills})")

    print("\nStage mapping:")
    for stage, mapping in stage_map.items():
        print(f"  Stage {stage}: {mapping}")

    out_csv = output_dir / f"{base_name}_cherrypicked.csv"
    cherry_samples.to_csv(out_csv, index=False)

    protocol_data = cherry_samples[
        [
            "plate_num",
            "source_stage",
            "source_slot",
            "plate_well",
            "cherry_plate_num",
            "cherry_well",
            "sample_name",
            "sample_vol",
        ]
    ].to_csv(index=False, sep="\t")

    with open(template_path, "r") as tf:
        template_data = tf.read()

    template_data = template_data.replace("CHERRY_DATA", protocol_data)
    template_data = template_data.replace("CHERRYPICK_PROTOCOL_NAME", f"{base_name} Cherrypicking")
    template_data = template_data.replace("SOURCE_PLATE_TYPE_VARIABLE", source_plate_type)
    template_data = template_data.replace("DEST_PLATE_TYPE_VARIABLE", dest_plate_type)
    template_data = template_data.replace("TIPRACK_TYPE_VARIABLE", tiprack_type)
    template_data = template_data.replace("TIPRACK_SLOTS_VARIABLE", str(tip_slots_list))
    template_data = template_data.replace("PIPETTE_TYPE_VARIABLE", pipette_type)
    template_data = template_data.replace("PIPETTE_MOUNT_VARIABLE", pipette_mount)
    template_data = template_data.replace("SOURCE_PLATE_SLOTS_VARIABLE", str(source_slots_list))
    template_data = template_data.replace(
        "DESTINATION_PLATE_SLOTS_VARIABLE", str(destination_slots_list[:required_dest_plates])
    )

    protocol_path = output_dir / f"{base_name}_cherrypicking_protocol.py"
    with open(protocol_path, "w") as pf:
        pf.write(template_data)

    if write_readme == "yes":
        _write_run_readme(
            output_dir,
            base_name,
            {
                "transfers": len(cherry_samples),
                "sample_vol": float(sample_vol),
                "total_volume": len(cherry_samples) * float(sample_vol),
                "source_stages": stage_count,
                "source_plate_type": source_plate_type,
                "dest_plate_type": dest_plate_type,
                "pipette_type": pipette_type,
                "pipette_mount": pipette_mount,
                "source_slots": source_slots_list,
                "destination_slots": destination_slots_list[:required_dest_plates],
                "tip_slots": tip_slots_list,
                "tip_refills": tip_refills,
                "stage_map": stage_map,
            },
        )

    if simulate_run == "yes":
        from opentrons.simulate import simulate, format_runlog

        with open(protocol_path, "r") as protocol_file:
            runlog, _bundle = simulate(protocol_file)
            print(format_runlog(runlog))
