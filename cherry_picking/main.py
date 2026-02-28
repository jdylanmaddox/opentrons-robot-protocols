import argparse

from .create_cherrypicking_protocol import create_cherrypicking_protocol


def parse_args():
    parser = argparse.ArgumentParser(
        description="Create an Opentrons cherry-picking protocol from source CSVs or one Excel workbook."
    )
    parser.add_argument("--base-name", default="cherrypick_run", help="Base name for output files")
    parser.add_argument("--sample-vol", type=float, default=5.0, help="Transfer volume per sample (uL)")
    parser.add_argument(
        "--source-plate-type",
        default="nest_96_wellplate_100ul_pcr_full_skirt",
        help="Source plate labware definition",
    )
    parser.add_argument(
        "--dest-plate-type",
        default="nest_96_wellplate_100ul_pcr_full_skirt",
        help="Destination plate labware definition",
    )
    parser.add_argument(
        "--tip-type",
        choices=["filtered", "not_filtered"],
        default="filtered",
        help="Tip rack type",
    )
    parser.add_argument(
        "--excel-file",
        choices=["yes", "no"],
        default="no",
        help="If yes, convert one workbook from cherry_picking/input_files/source_excel/",
    )
    parser.add_argument(
        "--simulate-run",
        choices=["yes", "no"],
        default="no",
        help="Simulate generated protocol with opentrons.simulate",
    )
    parser.add_argument(
        "--write-readme",
        choices=["yes", "no"],
        default="yes",
        help="Write output README summary file",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    create_cherrypicking_protocol(
        base_name=args.base_name,
        sample_vol=args.sample_vol,
        source_plate_type=args.source_plate_type,
        dest_plate_type=args.dest_plate_type,
        tip_type=args.tip_type,
        excel_file=args.excel_file,
        simulate_run=args.simulate_run,
        write_readme=args.write_readme,
    )


if __name__ == "__main__":
    main()
