from opentrons import protocol_api
import csv
from io import StringIO
from textwrap import dedent


metadata = {
    "protocolName": "NORMALIZATION_PROTOCOL_NAME",
    "author": "Modified from Opentrons by Dylan Maddox",
    "source": "Opentrons",
    "apiLevel": "2.13",
}


def run(ctx):
    source_type = "SOURCE_PLATE_TYPE_VARIABLE"
    dest_type = "DEST_PLATE_TYPE_VARIABLE"
    reservoir_type = "opentrons_6_tuberack_nest_50ml_conical"

    source_plate = ctx.load_labware(source_type, "8", "source plate")
    destination_plate = ctx.load_labware(dest_type, "9", "destination plate")
    water = ctx.load_labware(reservoir_type, "6")

    tip_type = "TIP_TYPE_VARIABLE"
    if tip_type == "not_filtered":
        tiprack20 = [ctx.load_labware("opentrons_96_tiprack_20ul", slot) for slot in ["11", "5"]]
        tiprack300 = [ctx.load_labware("opentrons_96_tiprack_300ul", slot) for slot in ["10"]]
    else:
        tiprack20 = [ctx.load_labware("opentrons_96_filtertiprack_20ul", slot) for slot in ["11", "5"]]
        tiprack300 = [ctx.load_labware("opentrons_96_filtertiprack_200ul", slot) for slot in ["10"]]

    p20 = ctx.load_instrument("p20_single_gen2", "right", tip_racks=tiprack20)
    p300 = ctx.load_instrument("p300_single_gen2", "left", tip_racks=tiprack300)

    data = dedent(
        """
NORMALIZATION_DATA
"""
    ).strip()
    reader = csv.DictReader(StringIO(data), delimiter="\t")
    norm_data = [{k.strip(): v.strip() for k, v in raw_row.items()} for raw_row in reader]

    reservoir_water_vol = float("RESERVOIR_WATER_VOLUME_UL")
    ctx.pause(
        f"Add {reservoir_water_vol:.2f} µL water to slot 6 well A1 before resuming."
    )

    def pick_pipette(volume):
        return p20 if volume <= 20 else p300

    # Add water first. One tip per pipette for the whole stage: the water tip only
    # ever touches clean reservoir water and destination wells that hold nothing but
    # water, so there is no sample to carry over. At most two tips total here, the
    # p20 for volumes <= 20 uL and the p300 for anything larger.
    water_pipettes_with_tip = []
    for row in norm_data:
        vol_w = float(row["water_ul"])
        if vol_w <= 0:
            continue
        dest = destination_plate.wells_by_name()[row["destination_well"]]
        pip = pick_pipette(vol_w)
        if pip not in water_pipettes_with_tip:
            pip.pick_up_tip()
            water_pipettes_with_tip.append(pip)
        pip.transfer(vol_w, water["A1"].bottom(2), dest.bottom(2), new_tip="never")
        pip.blow_out(dest.top(-2))

    for pip in water_pipettes_with_tip:
        pip.drop_tip()

    # Add DNA sample.
    for row in norm_data:
        vol_s = float(row["dna_ul"])
        if vol_s <= 0:
            continue
        src = source_plate.wells_by_name()[row["source_well"]]
        dest = destination_plate.wells_by_name()[row["destination_well"]]
        pip = pick_pipette(vol_s)
        pip.pick_up_tip()
        pip.transfer(vol_s, src, dest.bottom(2), new_tip="never")
        pip.blow_out(dest.top(-2))
        pip.drop_tip()
