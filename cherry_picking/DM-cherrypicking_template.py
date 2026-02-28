from opentrons import protocol_api
import pandas as pd
from io import StringIO
from textwrap import dedent

metadata = {
    "protocolName": "CHERRYPICK_PROTOCOL_NAME",
    "author": "Dylan Maddox",
    "source": "Opentrons",
    "apiLevel": "2.13",
}


def run(ctx):
    ctx.set_rail_lights(True)

    source_plate_type = "SOURCE_PLATE_TYPE_VARIABLE"
    dest_plate_type = "DEST_PLATE_TYPE_VARIABLE"

    source_plate_slots = SOURCE_PLATE_SLOTS_VARIABLE
    source_plates = [
        ctx.load_labware(source_plate_type, str(slot), f"Source Slot {slot}")
        for slot in source_plate_slots
    ]
    source_by_slot = {slot: plate for slot, plate in zip(source_plate_slots, source_plates)}

    destination_plate_slots = DESTINATION_PLATE_SLOTS_VARIABLE
    destination_plates = [
        ctx.load_labware(dest_plate_type, str(slot), f"Destination Plate {i + 1}")
        for i, slot in enumerate(destination_plate_slots)
    ]

    tiprack_type = "TIPRACK_TYPE_VARIABLE"
    tip_slots = TIPRACK_SLOTS_VARIABLE
    tipracks = [ctx.load_labware(tiprack_type, str(slot)) for slot in tip_slots]

    pipette = ctx.load_instrument("PIPETTE_TYPE_VARIABLE", "PIPETTE_MOUNT_VARIABLE", tip_racks=tipracks)

    data = dedent(
        """
CHERRY_DATA
"""
    ).strip()
    cherrypicked = pd.read_csv(StringIO(data), sep="\t")
    cherrypicked.columns = cherrypicked.columns.str.strip()

    max_stage = int(cherrypicked["source_stage"].max())
    current_stage = 1
    if max_stage > 1:
        ctx.pause(
            "Load source plates for stage 1 in the listed source slots before starting. "
            "The protocol will pause between stages for plate swaps."
        )

    for row in cherrypicked.itertuples(index=False):
        row_stage = int(getattr(row, "source_stage"))
        if row_stage != current_stage:
            ctx.pause(
                f"Replace source plates for stage {row_stage} in source slots {source_plate_slots}, then Resume."
            )
            current_stage = row_stage

        source_slot = int(getattr(row, "source_slot"))
        dest_plate_idx = int(getattr(row, "cherry_plate_num")) - 1

        source_well = str(getattr(row, "plate_well")).upper()
        dest_well = str(getattr(row, "cherry_well")).upper()
        volume = float(getattr(row, "sample_vol"))

        source = source_by_slot[source_slot].wells_by_name()[source_well]
        destination = destination_plates[dest_plate_idx].wells_by_name()[dest_well]

        pipette.pick_up_tip()
        pipette.aspirate(volume, source.bottom(0.5))
        pipette.dispense(volume, destination.bottom(1))
        pipette.blow_out(destination.bottom(2))
        pipette.drop_tip()
