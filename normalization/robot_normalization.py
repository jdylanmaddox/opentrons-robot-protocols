import argparse

from .create_normalization_protocol import create_normalization_protocol


def parse_args():
    parser = argparse.ArgumentParser(
        description="Create an Opentrons DNA normalization protocol from concentration CSV input."
    )
    parser.add_argument(
        "--dna-file",
        required=True,
        help="Input CSV filename in normalization/input_files/",
    )
    parser.add_argument(
        "--data-format",
        choices=["dna_column", "plate_reader"],
        default="dna_column",
        help="Input data format",
    )
    parser.add_argument("--base-name", default="normalization_run", help="Base name for output files")
    parser.add_argument("--sample-min", type=float, default=2.0, help="Minimum DNA uL transfer")
    parser.add_argument("--total-vol-min", type=float, default=25.0, help="Minimum normalized final volume (uL)")
    parser.add_argument("--final-con", type=float, default=5.0, help="Target final concentration (ng/uL)")
    parser.add_argument(
        "--low-con-add",
        type=float,
        default=0.0,
        help="DNA uL to add when concentration is below final concentration",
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
    create_normalization_protocol(
        dna_file=args.dna_file,
        data_format=args.data_format,
        base_name=args.base_name,
        sample_min=args.sample_min,
        total_vol_min=args.total_vol_min,
        final_con=args.final_con,
        low_con_add=args.low_con_add,
        tip_type=args.tip_type,
        simulate_run=args.simulate_run,
    )


if __name__ == "__main__":
    main()
