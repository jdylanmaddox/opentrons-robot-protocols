from opentrons import protocol_api
import csv
from io import StringIO
from textwrap import dedent

# metadata
metadata = {
    'protocolName': 'Pooling Protocol with Dynamic Tip Positioning',
    'author': 'Your Name',
    'source': 'Opentrons',
    'apiLevel': '2.13'
}

def run(ctx):
    # Turn on lights
    ctx.set_rail_lights(True)

    # Load labware
    plate_type = 'PLATE_TYPE_VARIABLE'
    source_plates = [ctx.load_labware(plate_type, str(slot), f'Source Plate {i+1}') for i, slot in enumerate(range(1, 7))]

    # Destination rack and tube mapping are generated from input volumes.
    destination_rack = ctx.load_labware('opentrons_24_tuberack_eppendorf_2ml_safelock_snapcap', 7)
    destination_tube_wells = TUBE_WELLS_VARIABLE
    print(f"Using 2 mL pooling tubes in slot 7 wells: {destination_tube_wells}")

    # Load tip racks
    tiprack_20_slots = TIPRACK_20_SLOTS_VARIABLE  # Slots for P20 tip racks
    tiprack_300_slots = TIPRACK_300_SLOTS_VARIABLE  # Slots for P300 tip racks

    tiprack_20_type = 'TIPRACK_20_TYPE_VARIABLE'
    tiprack_300_type = 'TIPRACK_300_TYPE_VARIABLE'

    tipracks_20 = [ctx.load_labware(tiprack_20_type, str(slot)) for slot in tiprack_20_slots]
    tipracks_300 = [ctx.load_labware(tiprack_300_type, str(slot)) for slot in tiprack_300_slots]

    # Load pipettes
    p20 = ctx.load_instrument('p20_single_gen2', 'right', tip_racks=tipracks_20)
    p300 = ctx.load_instrument('p300_single_gen2', 'left', tip_racks=tipracks_300)

    # Example pooling data (replace with actual data or import dynamically)
    data = dedent("""
POOLING_DATA
""").strip()
    reader = csv.DictReader(StringIO(data), delimiter='\t')
    pooling_data = []
    for raw_row in reader:
        row = {k.strip(): v.strip() for k, v in raw_row.items()}
        row['plate_num'] = int(row['plate_num'])
        row['concentration'] = float(row['concentration'])
        row['sample_vol'] = float(row['sample_vol'])
        pooling_data.append(row)

    # Track available tips
    def check_and_replace_tips(pipette, tip_type):
        if not pipette.has_tip:
            try:
                pipette.pick_up_tip()
            except protocol_api.labware.OutOfTipsError:
                ctx.pause(f"Replace {tip_type} tips in the appropriate slots and press Resume.")
                pipette.reset_tipracks()
                pipette.pick_up_tip()

    # Pooling process

    for row in pooling_data:
        if row['sample_vol'] == 0:
            continue  # Skip wells with 0 µL
        plate_num = row['plate_num']
        source_plate_idx = plate_num - 1  # Adjust for 0-based indexing
        source_well = row['plate_well'].upper()  # Ensure uppercase well name
        volume = row['sample_vol']
        destination_tube_name = row['destination_tube']
        destination_tube = destination_rack.wells_by_name()[destination_tube_name]

        source = source_plates[source_plate_idx].wells_by_name()[source_well]
        pipette = p20 if volume <= 20 else p300

        check_and_replace_tips(pipette, "P20" if volume <= 20 else "P300")
        pipette.aspirate(volume, source)
        pipette.dispense(volume, destination_tube.bottom(3))
        pipette.drop_tip()
