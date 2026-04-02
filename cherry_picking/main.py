import argparse

from cli_utils import create_parser
from labware_options import NEST_96_WELLPLATE, resolve_plate_type
from .create_cherrypicking_protocol import create_cherrypicking_protocol


def parse_args():
    parser = create_parser(
        "Create an Opentrons cherry-picking protocol from source CSVs or one Excel workbook."
    )
    parser.add_argument("--base-name", default="cherrypick_run", metavar="NAME", help="Base name for output files")
    parser.add_argument("--sample-vol", type=float, default=5.0, help="Transfer volume per sample (uL)")
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--excel-workbook",
        metavar="FILE",
        help=(
            "Excel workbook to read from cherry_picking/input_files/source_excel/ by filename, "
            "or an explicit path to a workbook."
        ),
    )
    input_group.add_argument(
        "--csv-dir",
        metavar="DIR",
        help=(
            "Directory containing cherry-picking CSV files. Use a name inside "
            "cherry_picking/input_files/ or pass an explicit directory path."
        ),
    )
    parser.add_argument(
        "--plate-type",
        metavar="PLATE",
        default=None,
        help=(
            "Shortcut to set both source and destination plate labware. "
            "Use 'nest' or 'fmnh', or pass the full load name."
        ),
    )
    parser.add_argument(
        "--source-plate-type",
        "--input-plate-type",
        dest="input_plate_type",
        metavar="PLATE",
        default="nest",
        help=(
            "Input plate labware. Use 'nest' or 'fmnh', or pass the full load name. "
            f"Default: nest -> {NEST_96_WELLPLATE}"
        ),
    )
    parser.add_argument(
        "--dest-plate-type",
        "--output-plate-type",
        dest="output_plate_type",
        metavar="PLATE",
        default="nest",
        help=(
            "Output plate labware. Use 'nest' or 'fmnh', or pass the full load name. "
            f"Default: nest -> {NEST_96_WELLPLATE}"
        ),
    )
    parser.add_argument(
        "--tip-type",
        choices=["filtered", "not_filtered"],
        default="filtered",
        help="Tip rack type",
    )
    parser.add_argument(
        "--write-readme",
        choices=["yes", "no"],
        default="yes",
        help="Write output README summary file",
    )
    parser.add_argument(
        "--simulate-run",
        choices=["yes", "no"],
        default="no",
        help="Always save a simulation txt file; use 'yes' to also print the runlog to the terminal",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    if args.plate_type is not None:
        shared_plate_type = resolve_plate_type(args.plate_type, "cherry-picking plate type")
        source_plate_type = shared_plate_type
        dest_plate_type = shared_plate_type
    else:
        source_plate_type = resolve_plate_type(
            args.input_plate_type, "cherry-picking input plate type"
        )
        dest_plate_type = resolve_plate_type(
            args.output_plate_type, "cherry-picking output plate type"
        )
    create_cherrypicking_protocol(
        base_name=args.base_name,
        sample_vol=args.sample_vol,
        source_plate_type=source_plate_type,
        dest_plate_type=dest_plate_type,
        tip_type=args.tip_type,
        excel_workbook=args.excel_workbook,
        csv_dir=args.csv_dir,
        simulate_run=args.simulate_run,
        write_readme=args.write_readme,
    )


if __name__ == "__main__":
    main()
