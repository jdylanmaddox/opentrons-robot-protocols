from math import ceil
from pathlib import Path
import re
import tempfile
from datetime import datetime

import pandas as pd
from run_output_utils import build_output_dir_name, build_output_name
from simulation_utils import write_simulation_runlog


REQUIRED_COLUMNS = ["plate_well", "sample_name", "cherrypick"]
WELL_PATTERN = re.compile(r"^([A-Ha-h])0*([1-9]|1[0-2])$")
VALID_PICK_VALUES = {"", "yes", "no"}


def _destination_wells():
    rows = list("ABCDEFGH")
    cols = list(range(1, 13))
    return [f"{row}{col}" for col in cols for row in rows]


def _assign_destination_positions(sample_count, destination_slots):
    one_plate_wells = _destination_wells()
    destination_plate_num = []
    destination_stage = []
    destination_slot = []
    destination_well = []

    for i in range(sample_count):
        plate_num = (i // 96) + 1
        stage = ((plate_num - 1) // len(destination_slots)) + 1
        slot = destination_slots[(plate_num - 1) % len(destination_slots)]
        well = one_plate_wells[i % 96]

        destination_plate_num.append(plate_num)
        destination_stage.append(stage)
        destination_slot.append(slot)
        destination_well.append(well)

    return destination_plate_num, destination_stage, destination_slot, destination_well


def _convert_excel_workbook_to_csv_dir(workbook_path, source_csv_dir):
    sheets = pd.read_excel(workbook_path, sheet_name=None)
    width = max(2, len(str(len(sheets))))
    for i, (sheet_name, df) in enumerate(sheets.items(), start=1):
        safe_sheet_name = re.sub(r'[\\/:*?"<>|]+', "_", str(sheet_name))
        out_name = f"{i:0{width}d}_{safe_sheet_name}.csv"
        df.to_csv(source_csv_dir / out_name, index=False, encoding="utf-8")


def _resolve_input_path(input_dir, user_value, default_subdir):
    raw_path = Path(user_value).expanduser()
    if raw_path.is_absolute():
        return raw_path

    candidates = [input_dir / user_value]
    if default_subdir:
        candidates.append(input_dir / default_subdir / user_value)

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return candidates[-1]


def _csv_sort_key(path):
    match = re.match(r"^(\d+)_", path.stem)
    if match:
        return (0, int(match.group(1)), path.name.lower())
    return (1, path.name.lower())


def _strip_numeric_prefix(name):
    match = re.match(r"^\d+_(.+)$", str(name))
    return match.group(1) if match else str(name)


def _apply_source_plate_names(df):
    df = df.copy()
    name_map = df[["source_plate_file"]].drop_duplicates().copy()
    name_map["stripped_plate_name"] = name_map["source_plate_file"].map(_strip_numeric_prefix)
    stripped_counts = name_map["stripped_plate_name"].value_counts()
    name_map["plate_name"] = [
        stripped if stripped_counts[stripped] == 1 else raw
        for raw, stripped in zip(name_map["source_plate_file"], name_map["stripped_plate_name"])
    ]
    return df.merge(name_map[["source_plate_file", "plate_name"]], on="source_plate_file", how="left")


def _normalize_source_dataframe(df, source_name, plate_idx, source_slots, rejected_rows):
    normalized_columns = {str(col).strip().lower().replace(" ", "_"): col for col in df.columns}

    if all(col in normalized_columns for col in REQUIRED_COLUMNS):
        well_col = normalized_columns["plate_well"]
        sample_col = normalized_columns["sample_name"]
        pick_col = normalized_columns["cherrypick"]
    elif all(col in normalized_columns for col in ["plate_well", "sample", "worked"]):
        well_col = normalized_columns["plate_well"]
        sample_col = normalized_columns["sample"]
        pick_col = normalized_columns["worked"]
    else:
        rejected_rows.append(
            {
                "file": source_name,
                "row_number": "",
                "plate_well": "",
                "sample_name": "",
                "cherrypick": "",
                "reason": f"Missing required columns: {REQUIRED_COLUMNS}",
            }
        )
        return None

    valid_rows = []
    for row_idx, row in df.iterrows():
        raw_well = str(row[well_col]).strip().upper()
        sample_name = str(row[sample_col]).strip()
        pick_value = str(row[pick_col]).strip().lower()
        if pick_value == "nan":
            pick_value = ""
        if pick_value == "y":
            pick_value = "yes"
        if pick_value == "n":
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
                    "file": source_name,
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
                "source_plate_file": Path(source_name).stem,
                "plate_num": plate_idx,
                "source_stage": ((plate_idx - 1) // len(source_slots)) + 1,
                "source_slot": source_slots[(plate_idx - 1) % len(source_slots)],
                "plate_well": normalized_well,
                "sample_name": sample_name,
                "cherrypick": pick_value == "yes",
            }
        )

    if valid_rows:
        return pd.DataFrame(valid_rows)
    return None


def _load_csv_sources(source_csv_dir, source_slots, rejected_rows):
    csv_files = sorted(source_csv_dir.glob("*.csv"), key=_csv_sort_key)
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

        normalized_df = _normalize_source_dataframe(
            df, csv_path.name, idx, source_slots, rejected_rows
        )
        if normalized_df is not None:
            frames.append(normalized_df)

    if not frames:
        raise ValueError("No valid rows found after input validation.")

    return _apply_source_plate_names(pd.concat(frames, ignore_index=True)), len(csv_files)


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
    lines.append(f"- Source stages: {summary['source_stages']}")
    lines.append(f"- Destination stages: {summary['destination_stages']}")
    lines.append(f"- Estimated total runtime: {summary['estimated_runtime']}")
    lines.append(f"- Input plate type: `{summary['source_plate_type']}`")
    lines.append(f"- Output plate type: `{summary['dest_plate_type']}`")
    lines.append(f"- Pipette: `{summary['pipette_type']}` on `{summary['pipette_mount']}`")
    lines.append("")
    lines.append("## Deck layout")
    lines.append(f"- Source slots (reused by stage): {summary['source_slots']}")
    lines.append(f"- Destination slots: {summary['destination_slots']}")
    lines.append(f"- Tip rack slots: {summary['tip_slots']}")
    lines.append(f"- Tip refills required: {summary['tip_refills']}")
    lines.append("")
    lines.append("## Source stage mapping")
    for stage, mapping in summary["source_stage_map"].items():
        lines.append(f"- Stage {stage}: {mapping}")
    lines.append("")
    lines.append("## Destination stage mapping")
    for stage, mapping in summary["destination_stage_map"].items():
        lines.append(f"- Stage {stage}: {mapping}")

    with open(readme_path, "w") as rf:
        rf.write("\n".join(lines))


def _estimate_runtime_seconds(transfers, using_p20, source_stage_count, destination_stage_count, tip_refills):
    seconds_per_transfer = 7.5 if using_p20 else 9.0
    initial_load_seconds = 60 if (source_stage_count > 1 or destination_stage_count > 1) else 0
    source_swap_seconds = max(0, source_stage_count - 1) * 90
    destination_swap_seconds = max(0, destination_stage_count - 1) * 90
    tip_refill_seconds = tip_refills * 90
    return int(
        round(
            transfers * seconds_per_transfer
            + initial_load_seconds
            + source_swap_seconds
            + destination_swap_seconds
            + tip_refill_seconds
        )
    )


def _format_duration(seconds):
    minutes = int(round(seconds / 60))
    hours, mins = divmod(minutes, 60)
    if hours and mins:
        return f"about {hours} hr {mins} min"
    if hours:
        return f"about {hours} hr"
    return f"about {mins} min"


def create_cherrypicking_protocol(
    base_name="cherrypick_run",
    sample_vol=5.0,
    source_plate_type="nest_96_wellplate_100ul_pcr_full_skirt",
    dest_plate_type="nest_96_wellplate_100ul_pcr_full_skirt",
    tip_type="filtered",
    excel_workbook=None,
    csv_dir=None,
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
    if simulate_run not in {"yes", "no"}:
        raise ValueError("simulate_run must be 'yes' or 'no'.")
    if write_readme not in {"yes", "no"}:
        raise ValueError("write_readme must be 'yes' or 'no'.")
    if (excel_workbook is None) == (csv_dir is None):
        raise ValueError("Provide exactly one of excel_workbook or csv_dir.")

    # Automatic deck layout for cherry-picking.
    source_slots_list = [1, 2, 3, 4, 5, 6, 7]
    destination_slots_list = [8, 9]

    project_dir = Path(__file__).resolve().parent
    input_dir = project_dir / input_directory
    output_root = project_dir / output_directory
    template_path = project_dir / template_file
    output_name = build_output_name(base_name)
    output_dir = output_root / build_output_dir_name(base_name)

    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not template_path.exists():
        raise FileNotFoundError(f"Template file not found: {template_path}")

    rejected_rows = []
    if excel_workbook is not None:
        workbook_path = _resolve_input_path(input_dir, excel_workbook, "source_excel")
        if not workbook_path.exists():
            raise FileNotFoundError(f"Excel workbook not found: {workbook_path}")
        if workbook_path.suffix.lower() != ".xlsx":
            raise ValueError(f"Excel workbook must be a .xlsx file: {workbook_path}")

        with tempfile.TemporaryDirectory(prefix="cherrypick_excel_") as temp_dir:
            temp_csv_dir = Path(temp_dir)
            _convert_excel_workbook_to_csv_dir(workbook_path, temp_csv_dir)
            source_data, total_source_files = _load_csv_sources(
                temp_csv_dir, source_slots_list, rejected_rows
            )
        source_input_label = workbook_path.name
        source_input_type = "Excel workbook"
    else:
        source_csv_dir = _resolve_input_path(input_dir, csv_dir, "source_csvs")
        if not source_csv_dir.exists():
            raise FileNotFoundError(f"CSV directory not found: {source_csv_dir}")
        if not source_csv_dir.is_dir():
            raise NotADirectoryError(f"CSV input is not a directory: {source_csv_dir}")

        source_data, total_source_files = _load_csv_sources(
            source_csv_dir, source_slots_list, rejected_rows
        )
        source_input_label = str(source_csv_dir)
        source_input_type = "CSV directory"

    cherry_samples = source_data[source_data["cherrypick"]].copy()

    if rejected_rows:
        rejected_path = output_dir / f"{base_name}_rejected_rows.csv"
        pd.DataFrame(rejected_rows).to_csv(rejected_path, index=False)
        print(f"---> Validation report written: {rejected_path}")

    if cherry_samples.empty:
        raise ValueError("No rows marked cherrypick='yes' were found after validation.")

    required_dest_plates = ceil(len(cherry_samples) / 96)
    active_destination_slots = destination_slots_list[: min(required_dest_plates, len(destination_slots_list))]
    (
        cherry_plate_num,
        destination_stage,
        destination_slot,
        cherry_wells,
    ) = _assign_destination_positions(len(cherry_samples), destination_slots_list)

    cherry_samples.insert(4, "cherry_plate_num", cherry_plate_num)
    cherry_samples.insert(5, "destination_stage", destination_stage)
    cherry_samples.insert(6, "destination_slot", destination_slot)
    cherry_samples.insert(7, "cherry_well", cherry_wells)
    cherry_samples["sample_vol"] = float(sample_vol)

    source_stage_count = int(cherry_samples["source_stage"].max())
    destination_stage_count = int(cherry_samples["destination_stage"].max())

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
        slot for slot in range(1, 12)
        if slot not in set(source_slots_list) and slot not in set(active_destination_slots)
    ]
    if not available_tip_slots:
        raise ValueError("No available tip slots after automatic source/destination assignment.")
    tip_slots_list = available_tip_slots[: min(tipracks_needed, len(available_tip_slots))]

    tip_refills = max(0, tipracks_needed - len(tip_slots_list))
    estimated_runtime = _format_duration(
        _estimate_runtime_seconds(
            len(cherry_samples),
            using_p20,
            source_stage_count,
            destination_stage_count,
            tip_refills,
        )
    )

    source_stage_map = {}
    for stage in range(1, source_stage_count + 1):
        stage_rows = (
            cherry_samples[cherry_samples["source_stage"] == stage][["plate_name", "source_slot"]]
            .drop_duplicates()
            .sort_values("source_slot")
        )
        pairs = [f"{row.plate_name}->slot {int(row.source_slot)}" for row in stage_rows.itertuples(index=False)]
        source_stage_map[stage] = ", ".join(pairs)

    destination_stage_map = {}
    for stage in range(1, destination_stage_count + 1):
        stage_rows = cherry_samples[cherry_samples["destination_stage"] == stage]
        pairs = []
        for plate_num in sorted(stage_rows["cherry_plate_num"].unique().tolist()):
            slot = int(
                stage_rows[stage_rows["cherry_plate_num"] == plate_num]["destination_slot"].iloc[0]
            )
            pairs.append(f"plate {plate_num}->slot {slot}")
        destination_stage_map[stage] = ", ".join(pairs)

    print(f"---> {len(cherry_samples)} samples selected for cherrypicking")
    print(f"---> {source_input_type}: {source_input_label}")
    print(f"---> Source plate files detected: {total_source_files}")
    print(f"---> Source stages required: {source_stage_count}")
    print(f"---> Destination stages required: {destination_stage_count}")
    print(
        "---> Last destination well used: "
        f"plate {cherry_plate_num[-1]}, slot {destination_slot[-1]}, well {cherry_wells[-1]}"
    )
    print(f"---> Transfer volume per sample: {sample_vol:.2f} uL")
    print(f"---> Estimated total runtime: {estimated_runtime}")

    print("\nDeck layout:")
    print(f"  Source slots (reused by stage) -> {source_slots_list}")
    print(f"  Destination slots (reused by stage) -> {active_destination_slots}")
    print(f"  Tip racks ({'P20' if using_p20 else 'P300'}) -> slots {tip_slots_list}")
    print(f"  Tips needed = {tips_needed} (refills: {tip_refills})")

    print("\nSource stage mapping:")
    for stage, mapping in source_stage_map.items():
        print(f"  Stage {stage}: {mapping}")

    print("\nDestination stage mapping:")
    for stage, mapping in destination_stage_map.items():
        print(f"  Stage {stage}: {mapping}")

    out_csv = output_dir / f"{base_name}_cherrypicked.csv"
    output_plate_name = output_name
    export_df = cherry_samples.rename(
        columns={
            "plate_name": "input_plate_name",
            "plate_num": "input_plate_num",
            "source_stage": "input_stage",
            "source_slot": "input_slot",
            "plate_well": "input_well",
            "cherry_plate_num": "output_plate_num",
            "destination_stage": "output_stage",
            "destination_slot": "output_slot",
            "cherry_well": "output_well",
            "sample_vol": "transfer_volume_ul",
        }
    )
    export_df.insert(6, "output_plate_name", output_plate_name)
    export_df = export_df[
        [
            "sample_name",
            "input_plate_name",
            "input_plate_num",
            "input_stage",
            "input_slot",
            "input_well",
            "output_plate_name",
            "output_plate_num",
            "output_stage",
            "output_slot",
            "output_well",
            "transfer_volume_ul",
        ]
    ]
    export_df.to_csv(out_csv, index=False)

    protocol_data = export_df.to_csv(index=False, sep="\t")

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
        "DESTINATION_PLATE_SLOTS_VARIABLE", str(active_destination_slots)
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
                "source_stages": source_stage_count,
                "destination_stages": destination_stage_count,
                "estimated_runtime": estimated_runtime,
                "source_plate_type": source_plate_type,
                "dest_plate_type": dest_plate_type,
                "pipette_type": pipette_type,
                "pipette_mount": pipette_mount,
                "source_slots": source_slots_list,
                "destination_slots": active_destination_slots,
                "tip_slots": tip_slots_list,
                "tip_refills": tip_refills,
                "source_stage_map": source_stage_map,
                "destination_stage_map": destination_stage_map,
            },
        )

    simulation_path = output_dir / f"{base_name}_simulation.txt"
    write_simulation_runlog(
        protocol_path,
        simulation_path,
        print_to_screen=(simulate_run == "yes"),
        header_lines=[
            f"Estimated total runtime: {estimated_runtime}",
            f"Transfers: {len(cherry_samples)}",
            f"Source stages: {source_stage_count}",
            f"Destination stages: {destination_stage_count}",
            f"Tip refills required: {tip_refills}",
        ],
    )
