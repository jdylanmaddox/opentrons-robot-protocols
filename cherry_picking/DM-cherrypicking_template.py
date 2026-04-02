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
    destination_by_slot = {
        slot: plate for slot, plate in zip(destination_plate_slots, destination_plates)
    }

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

    def check_and_replace_tips():
        if not pipette.has_tip:
            try:
                pipette.pick_up_tip()
            except protocol_api.labware.OutOfTipsError:
                ctx.pause(
                    f"Replace {tiprack_type} tip racks in slots {tip_slots}, then Resume."
                )
                pipette.reset_tipracks()
                pipette.pick_up_tip()

    max_source_stage = int(cherrypicked["input_stage"].max())
    max_destination_stage = int(cherrypicked["output_stage"].max())
    current_source_stage = 1
    current_destination_stage = 1
    if max_source_stage > 1 or max_destination_stage > 1:
        ctx.pause(
            "Load source plates for stage 1 and destination plates for stage 1 before starting. "
            "The protocol will pause between stages for plate swaps."
        )

    for row in cherrypicked.itertuples(index=False):
        row_source_stage = int(getattr(row, "input_stage"))
        row_destination_stage = int(getattr(row, "output_stage"))
        if (
            row_source_stage != current_source_stage
            or row_destination_stage != current_destination_stage
        ):
            pause_parts = []
            if row_source_stage != current_source_stage:
                pause_parts.append(
                    f"replace source plates for stage {row_source_stage} in source slots {source_plate_slots}"
                )
                current_source_stage = row_source_stage
            if row_destination_stage != current_destination_stage:
                pause_parts.append(
                    f"replace destination plates for stage {row_destination_stage} in destination slots {destination_plate_slots}"
                )
                current_destination_stage = row_destination_stage
            ctx.pause(f"Please {' and '.join(pause_parts)}, then Resume.")

        source_slot = int(getattr(row, "input_slot"))
        destination_slot = int(getattr(row, "output_slot"))

        source_well = str(getattr(row, "input_well")).upper()
        dest_well = str(getattr(row, "output_well")).upper()
        volume = float(getattr(row, "transfer_volume_ul"))

        source = source_by_slot[source_slot].wells_by_name()[source_well]
        destination = destination_by_slot[destination_slot].wells_by_name()[dest_well]

        check_and_replace_tips()
        pipette.aspirate(volume, source.bottom(0.5))
        pipette.dispense(volume, destination.bottom(1))
        pipette.blow_out(destination.bottom(2))
        pipette.drop_tip()
