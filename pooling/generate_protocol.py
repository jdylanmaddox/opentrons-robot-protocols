import argparse
from pathlib import Path

from .create_pool_protocol import create_pool_protocol
from .validate_input import validate_input_csv


def parse_args():
    parser = argparse.ArgumentParser(
        description="Validate an input CSV and generate an Opentrons pooling protocol."
    )
    parser.add_argument(
        "--csv-file",
        required=True,
        help="CSV filename placed in pooling/input_files/",
    )
    parser.add_argument("--base-name", default="pooling_protocol", help="Base name for output files")
    parser.add_argument("--ng-sample", type=float, default=10.0, help="Target ng DNA per sample")
    parser.add_argument("--max-liquid", type=float, default=25.0, help="Max uL available in each source well")
    parser.add_argument("--low-con-add", type=float, default=5.0, help="Fallback uL for low concentration wells")
    parser.add_argument("--sample-min", type=float, default=2.0, help="Minimum uL transfer threshold")
    parser.add_argument(
        "--plate-type",
        default="nest_96_wellplate_100ul_pcr_full_skirt",
        help="Opentrons source plate labware definition",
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
        help="Simulate generated protocol with opentrons.simulate",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    project_dir = Path(__file__).resolve().parent
    input_csv_path = project_dir / "input_files" / args.csv_file

    # Block protocol generation if the CSV fails preflight checks.
    validate_input_csv(input_csv_path)

    create_pool_protocol(
        csv_file=args.csv_file,
        base_name=args.base_name,
        ng_sample=args.ng_sample,
        max_liquid=args.max_liquid,
        low_con_add=args.low_con_add,
        sample_min=args.sample_min,
        plate_type=args.plate_type,
        tip_type=args.tip_type,
        simulate_run=args.simulate_run,
    )


if __name__ == "__main__":
    main()
