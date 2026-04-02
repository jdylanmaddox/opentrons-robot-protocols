from labware_options import simulation_custom_labware_paths


def write_simulation_runlog(protocol_path, simulation_path, print_to_screen=False, header_lines=None):
    from opentrons.simulate import format_runlog, simulate

    with open(protocol_path, "r") as protocol_file:
        runlog, _bundle = simulate(
            protocol_file,
            custom_labware_paths=simulation_custom_labware_paths(),
        )

    runlog_text = format_runlog(runlog)
    if header_lines:
        text_to_write = "\n".join(header_lines) + "\n\n" + runlog_text
    else:
        text_to_write = runlog_text

    with open(simulation_path, "w") as simulation_file:
        simulation_file.write(text_to_write)

    if print_to_screen:
        print(runlog_text)
        print(f"Simulation runlog saved to: {simulation_path}")

    return runlog_text
