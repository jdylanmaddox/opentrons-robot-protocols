from datetime import datetime


def build_output_name(base_name):
    base_name = str(base_name)
    return base_name if base_name.endswith("_output") else f"{base_name}_output"


def build_output_dir_name(base_name, date_stamp=None):
    base_name = str(base_name)
    if base_name.endswith("_output"):
        base_name = base_name[: -len("_output")]
    if date_stamp is None:
        date_stamp = datetime.now().strftime("%Y-%m-%d")
    return f"{base_name}-{date_stamp}_output"
