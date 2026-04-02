from math import ceil
from pathlib import Path

from run_output_utils import build_output_dir_name, build_output_name
from simulation_utils import write_simulation_runlog
from .validate_input import validate_input_csv


def create_pool_protocol(base_name='pooling_protocol',
                         ng_sample=10.0,
                         max_liquid=25.0,
                         low_con_add=5.0,
                         sample_min=2.0,
                         plate_type='nest_96_wellplate_100ul_pcr_full_skirt',
                         tip_type='filtered',
                         csv_file='dna_concentrations.csv',
                         simulate_run='no',
                         input_directory='input_files',
                         output_directory='output_files',
                         template_file='DM-pooling_template.py'):
    # Resolve paths from this file so users can run from any directory.
    project_dir = Path(__file__).resolve().parent
    input_directory = project_dir / input_directory
    output_root = project_dir / output_directory
    template_path = project_dir / template_file
    csv_path = input_directory / csv_file

    # Ensure the file exists
    if not csv_path.exists():
        raise FileNotFoundError(f"Input file {csv_file} not found in {input_directory}.")

    # Read and validate input CSV file.
    concentrations = validate_input_csv(csv_path)

    # Calculate the volume to pool from each well
    def calculate_volume(row, target_ng, max_vol, fallback_vol):
        if row['concentration'] <= 0:
            return 0  # No volume if concentration is zero or negative
        required_volume = target_ng / row['concentration']  # Volume to achieve target ng per sample
        if required_volume > max_vol:
            return fallback_vol  # Fallback volume when required exceeds available liquid
        return required_volume

    concentrations['sample_vol'] = concentrations.apply(
        lambda row: calculate_volume(row, ng_sample, max_liquid, low_con_add), axis=1
    )

    # Filter out volumes below the sample_min threshold
    small_samples = concentrations[concentrations['sample_vol'] < sample_min]
    concentrations.loc[concentrations['sample_vol'] < sample_min, 'sample_vol'] = 0

    # Identify wells where fallback was used
    fallback_wells = concentrations[concentrations['sample_vol'] == low_con_add]
    if not fallback_wells.empty:
        print("The following wells are using the fallback volume due to insufficient DNA concentration:")
        print(fallback_wells[['plate_num', 'plate_well', 'concentration', 'sample_name', 'sample_vol']])

    # Print summary for small samples
    if not small_samples.empty:
        print("\nThe following wells have volumes below the minimum threshold and will not be added:")
        print(small_samples[['plate_num', 'plate_well', 'concentration', 'sample_name', 'sample_vol']])

    # Ensure pooling volumes are within pipetting limits
    if concentrations['sample_vol'].max() > 200:
        raise ValueError("Pooling volume for one or more wells exceeds 200 µL pipetting limit.")

    # Calculate total volume pooled
    total_volume = concentrations['sample_vol'].sum()
    total_mass_ng = (concentrations['sample_vol'] * concentrations['concentration']).sum()
    final_concentration = (total_mass_ng / total_volume) if total_volume > 0 else 0.0

    # Always use 2 mL tubes and split into multiple wells as needed.
    tube_type = "opentrons_24_tuberack_eppendorf_2ml_safelock_snapcap"
    tube_capacity_ul = 1800.0
    tube_wells = [
        "A1", "A2", "A3", "A4", "A5", "A6",
        "B1", "B2", "B3", "B4", "B5", "B6",
        "C1", "C2", "C3", "C4", "C5", "C6",
        "D1", "D2", "D3", "D4", "D5", "D6",
    ]
    required_tubes = max(1, ceil(total_volume / tube_capacity_ul)) if total_volume > 0 else 1
    if required_tubes > len(tube_wells):
        raise ValueError(
            f"Total pooled volume {total_volume:.2f} µL exceeds 24 x 2 mL tube capacity "
            f"({len(tube_wells) * tube_capacity_ul:.0f} µL)."
        )

    # Assign each transfer to a destination tube while preserving input order.
    tube_idx = 0
    tube_fill = 0.0
    destination_tubes = []
    for volume in concentrations['sample_vol'].tolist():
        if volume <= 0:
            destination_tubes.append(tube_wells[tube_idx])
            continue
        if tube_fill + volume > tube_capacity_ul and tube_idx < required_tubes - 1:
            tube_idx += 1
            tube_fill = 0.0
        destination_tubes.append(tube_wells[tube_idx])
        tube_fill += volume
    concentrations['destination_tube'] = destination_tubes

    # Print run summary
    print(f"\nTotal volume pooled into the final tube: {total_volume:.2f} µL")
    print(f"Estimated DNA concentration in final tube: {final_concentration:.2f} ng/µL")
    print(f"Number of 2 mL tubes needed: {required_tubes}")

    # Determine tip rack types
    tiprack_20_type = 'opentrons_96_tiprack_20ul' if tip_type == 'not_filtered' else 'opentrons_96_filtertiprack_20ul'
    tiprack_300_type = 'opentrons_96_tiprack_300ul' if tip_type == 'not_filtered' else 'opentrons_96_filtertiprack_200ul'

    # Calculate tip usage
    total_p20_tips = len(concentrations[concentrations['sample_vol'] <= 20])
    total_p300_tips = len(concentrations[concentrations['sample_vol'] > 20])
    tips_per_rack = 96  # Standard tip rack holds 96 tips

    racks_needed_p20 = ceil(total_p20_tips / tips_per_rack)
    racks_needed_p300 = ceil(total_p300_tips / tips_per_rack)

    # Assign tip racks dynamically
    tip_slots = [8, 9, 10, 11]
    p20_slots = tip_slots[:racks_needed_p20]
    p300_slots = tip_slots[len(p20_slots):len(p20_slots) + racks_needed_p300]

    # Print tip usage
    print(f"\nTotal P20 tips needed: {total_p20_tips}")
    print(f"Total P300 tips needed: {total_p300_tips}")
    print(f"P20 tip racks need to be refilled {max(0, racks_needed_p20 - len(p20_slots))} times.")
    print(f"P300 tip racks need to be refilled {max(0, racks_needed_p300 - len(p300_slots))} times.")

    # Print consolidated deck layout guidance.
    source_plate_slots = sorted(concentrations['plate_num'].unique().tolist())
    print("\nDeck layout:")
    print(f"  Input plates ({plate_type}) -> slots {source_plate_slots}")
    for plate_slot in source_plate_slots:
        print(f"    Plate {plate_slot} -> deck slot {plate_slot}")
    print(f"  Pool tube rack (2 mL) -> slot 7")
    print(f"    Pool tubes -> wells {tube_wells[:required_tubes]}")
    print(f"  P20 tip racks -> slots {p20_slots if p20_slots else 'none'}")
    print(f"  P300 tip racks -> slots {p300_slots if p300_slots else 'none'}")

    output_name = build_output_name(base_name)
    output_directory = output_root / build_output_dir_name(base_name)
    concentrations["output_name"] = output_name

    # Save processed data for protocol generation
    output_directory.mkdir(parents=True, exist_ok=True)
    concentrations.to_csv(output_directory / f'{base_name}_pooling_data.csv', index=False)

    # Format data for protocol
    formatted_data = concentrations[
        [
            'plate_num',
            'plate_well',
            'concentration',
            'sample_name',
            'sample_vol',
            'output_name',
            'destination_tube',
        ]
    ]

    # Generate string representation for protocol
    protocol_data = formatted_data.to_csv(index=False, sep='\t')

    protocol_path = output_directory / f'{base_name}_pooling_protocol.py'

    # Create the protocol file
    with open(protocol_path, 'w') as protocol_file:
        # Read the template
        with open(template_path, 'r') as template:
            template_data = template.read()

        # Replace placeholders in the template
        template_data = template_data.replace('PLATE_TYPE_VARIABLE', plate_type)
        template_data = template_data.replace('TIP_TYPE_VARIABLE', tip_type)
        template_data = template_data.replace('TUBE_TYPE_VARIABLE', tube_type)
        template_data = template_data.replace('TIPRACK_20_TYPE_VARIABLE', tiprack_20_type)
        template_data = template_data.replace('TIPRACK_300_TYPE_VARIABLE', tiprack_300_type)
        template_data = template_data.replace('TIPRACK_20_SLOTS_VARIABLE', str(p20_slots))
        template_data = template_data.replace('TIPRACK_300_SLOTS_VARIABLE', str(p300_slots))
        template_data = template_data.replace('POOLING_DATA', protocol_data)
        template_data = template_data.replace('TUBE_WELLS_VARIABLE', str(tube_wells[:required_tubes]))

        # Write the modified protocol to the output file
        protocol_file.write(template_data)

    simulation_path = output_directory / f'{base_name}_simulation.txt'
    write_simulation_runlog(
        protocol_path,
        simulation_path,
        print_to_screen=(simulate_run == 'yes'),
    )
