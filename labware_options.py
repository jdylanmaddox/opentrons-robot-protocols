from pathlib import Path


NEST_96_WELLPLATE = "nest_96_wellplate_100ul_pcr_full_skirt"
FMNH_96_WELLPLATE = "fmnh_96_wellplate_200ul"

PLATE_TYPE_ALIASES = {
    "nest": NEST_96_WELLPLATE,
    NEST_96_WELLPLATE: NEST_96_WELLPLATE,
    "fmnh": FMNH_96_WELLPLATE,
    FMNH_96_WELLPLATE: FMNH_96_WELLPLATE,
}

SUPPORTED_PLATE_TYPES = ", ".join(
    [
        "nest",
        "fmnh",
        NEST_96_WELLPLATE,
        FMNH_96_WELLPLATE,
    ]
)


def resolve_plate_type(value, arg_name="plate type"):
    normalized = str(value).strip()
    if normalized in PLATE_TYPE_ALIASES:
        return PLATE_TYPE_ALIASES[normalized]

    raise ValueError(
        f"Unsupported {arg_name}: {value}. Use one of: {SUPPORTED_PLATE_TYPES}"
    )


def simulation_custom_labware_paths():
    custom_labware_dir = Path(__file__).resolve().parent / "custom_labware"
    if custom_labware_dir.exists():
        return [str(custom_labware_dir)]
    return None
