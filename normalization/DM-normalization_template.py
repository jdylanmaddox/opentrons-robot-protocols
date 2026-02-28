from opentrons import protocol_api
import pandas as pd
from io import StringIO
from textwrap import dedent


metadata = {
    "protocolName": "NORMALIZATION_PROTOCOL_NAME",
    "author": "Modified from Opentrons by Dylan Maddox",
    "source": "Opentrons",
    "apiLevel": "2.13",
}


def run(ctx):
    source_type = "nest_96_wellplate_100ul_pcr_full_skirt"
    dest_type = "nest_96_wellplate_100ul_pcr_full_skirt"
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
    norm_data = pd.read_csv(StringIO(data), sep="\t")
    norm_data.columns = norm_data.columns.str.strip()

    reservoir_water_vol = float("RESERVOIR_WATER_VOLUME_UL")
    ctx.pause(
        f"Add {reservoir_water_vol:.2f} µL water to slot 6 well A1 before resuming."
    )

    def pick_pipette(volume):
        return p20 if volume <= 20 else p300

    # Add water first.
    for row in norm_data.itertuples(index=False):
        vol_w = float(getattr(row, "water_ul"))
        if vol_w <= 0:
            continue
        dest = destination_plate.wells_by_name()[getattr(row, "destination_well")]
        pip = pick_pipette(vol_w)
        pip.pick_up_tip()
        pip.transfer(vol_w, water["A1"].bottom(2), dest.bottom(2), new_tip="never")
        pip.blow_out(dest.top(-2))
        pip.drop_tip()

    # Add DNA sample.
    for row in norm_data.itertuples(index=False):
        vol_s = float(getattr(row, "dna_ul"))
        if vol_s <= 0:
            continue
        src = source_plate.wells_by_name()[getattr(row, "source_well")]
        dest = destination_plate.wells_by_name()[getattr(row, "destination_well")]
        pip = pick_pipette(vol_s)
        pip.pick_up_tip()
        pip.transfer(vol_s, src, dest.bottom(2), new_tip="never")
        pip.blow_out(dest.top(-2))
        pip.drop_tip()
