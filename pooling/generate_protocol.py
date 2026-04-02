import argparse
from pathlib import Path

from cli_utils import create_parser
from labware_options import NEST_96_WELLPLATE, resolve_plate_type
from .create_pool_protocol import create_pool_protocol
from .validate_input import validate_input_csv


def parse_args():
    parser = create_parser(
        "Validate an input CSV and generate an Opentrons pooling protocol."
    )
    parser.add_argument(
        "--csv-file",
        required=True,
        metavar="FILE",
        help="CSV filename placed in pooling/input_files/",
    )
    parser.add_argument("--base-name", default="pooling_protocol", metavar="NAME", help="Base name for output files")
    parser.add_argument("--ng-sample", type=float, default=10.0, help="Target ng DNA per sample")
    parser.add_argument("--max-liquid", type=float, default=25.0, help="Max uL available in each source well")
    parser.add_argument("--low-con-add", type=float, default=5.0, help="Fallback uL for low concentration wells")
    parser.add_argument("--sample-min", type=float, default=2.0, help="Minimum uL transfer threshold")
    parser.add_argument(
        "--plate-type",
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
        "--tip-type",
        choices=["filtered", "not_filtered"],
        default="filtered",
        help="Tip rack type",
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
    project_dir = Path(__file__).resolve().parent
    input_csv_path = project_dir / "input_files" / args.csv_file

    # Block protocol generation if the CSV fails preflight checks.
    validate_input_csv(input_csv_path)
    plate_type = resolve_plate_type(args.input_plate_type, "pooling input plate type")

    create_pool_protocol(
        csv_file=args.csv_file,
        base_name=args.base_name,
        ng_sample=args.ng_sample,
        max_liquid=args.max_liquid,
        low_con_add=args.low_con_add,
        sample_min=args.sample_min,
        plate_type=plate_type,
        tip_type=args.tip_type,
        simulate_run=args.simulate_run,
    )


if __name__ == "__main__":
    main()
