import argparse

from cli_utils import create_parser
from labware_options import NEST_96_WELLPLATE, resolve_plate_type
from .create_normalization_protocol import create_normalization_protocol


def parse_args():
    parser = create_parser(
        "Create an Opentrons DNA normalization protocol from concentration CSV input."
    )
    parser.add_argument(
        "--dna-file",
        required=True,
        metavar="FILE",
        help="Input CSV filename in normalization/input_files/",
    )
    parser.add_argument(
        "--data-format",
        choices=["dna_column", "plate_reader"],
        default="dna_column",
        help="Input data format",
    )
    parser.add_argument("--base-name", default="normalization_run", metavar="NAME", help="Base name for output files")
    parser.add_argument("--sample-min", type=float, default=2.0, help="Minimum DNA uL transfer")
    parser.add_argument("--total-vol-min", type=float, default=25.0, help="Minimum normalized final volume (uL)")
    parser.add_argument("--final-con", type=float, default=5.0, help="Target final concentration (ng/uL)")
    parser.add_argument(
        "--plate-type",
        metavar="PLATE",
        default=None,
        help=(
            "Shortcut to set both input and output plate labware. "
            "Use 'nest' or 'fmnh', or pass the full load name."
        ),
    )
    parser.add_argument(
        "--input-plate-type",
        metavar="PLATE",
        default="nest",
        help=(
            "Input plate labware. Use 'nest' or 'fmnh', or pass the full load name. "
            f"Default: nest -> {NEST_96_WELLPLATE}"
        ),
    )
    parser.add_argument(
        "--output-plate-type",
        metavar="PLATE",
        default="nest",
        help=(
            "Output plate labware. Use 'nest' or 'fmnh', or pass the full load name. "
            f"Default: nest -> {NEST_96_WELLPLATE}"
        ),
    )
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
        help="Always save a simulation txt file; use 'yes' to also print the runlog to the terminal",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    if args.plate_type is not None:
        shared_plate_type = resolve_plate_type(args.plate_type, "normalization plate type")
        input_plate_type = shared_plate_type
        output_plate_type = shared_plate_type
    else:
        input_plate_type = resolve_plate_type(
            args.input_plate_type, "normalization input plate type"
        )
        output_plate_type = resolve_plate_type(
            args.output_plate_type, "normalization output plate type"
        )
    create_normalization_protocol(
        dna_file=args.dna_file,
        data_format=args.data_format,
        base_name=args.base_name,
        sample_min=args.sample_min,
        total_vol_min=args.total_vol_min,
        final_con=args.final_con,
        input_plate_type=input_plate_type,
        output_plate_type=output_plate_type,
        low_con_add=args.low_con_add,
        tip_type=args.tip_type,
        simulate_run=args.simulate_run,
    )


if __name__ == "__main__":
    main()
