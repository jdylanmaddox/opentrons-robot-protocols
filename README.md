# Robot Protocols (Pixi)

This project generates Opentrons pooling, normalization, and cherry-picking protocols.

## Quickstart

```bash
pixi install
pixi run pooling --csv-file pooling_example_input.csv --base-name my_pool --simulate-run no
pixi run normalization --dna-file normalization_example_dna_column.csv --data-format dna_column --base-name my_norm --simulate-run no
pixi run cherry-picking --base-name my_cherry --sample-vol 9 --csv-dir source_csvs --simulate-run no --write-readme yes
```

Example tasks:

```bash
pixi run example-pooling
pixi run example-normalization-dna
pixi run example-normalization-plate-reader
pixi run example-cherry-csv
pixi run example-cherry-excel
```

## Project structure

Main robot functions are organized in subdirectories:

```text
pooling/
  main.py
  input_files/
  example_output/
  output_files/
normalization/
  main.py
  input_files/
  example_output/
  output_files/
cherry_picking/
  main.py
  input_files/
    source_csvs/
    source_excel/
  example_output/
  output_files/
```

## 1. Install Pixi
Install Pixi from the official guide: <https://pixi.sh/latest/installation/>

## 2. Install the project environment
From this folder:

```bash
pixi install
```

Pixi will create the project environment under `.pixi/` in this repository.

## 3. Add your input CSV
Put pooling CSVs into `pooling/input_files/`.
Put normalization CSVs into `normalization/input_files/`.
Cherry-picking input modes:
- CSV mode: put plate CSVs into `cherry_picking/input_files/source_csvs/` and use `--csv-dir source_csvs`
- Excel mode: put a workbook into `cherry_picking/input_files/source_excel/` and use `--excel-workbook YOUR_FILE.xlsx`

Required columns:
- `plate_num`
- `plate_well`
- `concentration`
- `sample_name`

## 4. Run

Supported plate shortcuts:
- `nest` -> `nest_96_wellplate_100ul_pcr_full_skirt`
- `fmnh` -> `fmnh_96_wellplate_200ul`

If you use `fmnh`, that custom labware must already be added in the Opentrons App on the robot/control computer.

Multiline shell commands:
- If you use `\` to continue onto the next line, it must be the very last character on the line.
- No spaces are allowed after the `\`.

### Pooling

```bash
pixi run pooling \
  --csv-file pooling_example_input.csv \
  --base-name my_run \
  --ng-sample 150 \
  --max-liquid 20 \
  --low-con-add 0 \
  --sample-min 1.5 \
  --input-plate-type nest \
  --tip-type filtered \
  --simulate-run no
```

The command runs preflight validation first and stops with a clear error if the CSV is invalid.

### Normalization

```bash
pixi run normalization \
  --dna-file normalization_example_dna_column.csv \
  --data-format dna_column \
  --base-name norm_run \
  --sample-min 2 \
  --total-vol-min 30 \
  --final-con 5 \
  --input-plate-type nest \
  --output-plate-type nest \
  --low-con-add 10 \
  --tip-type filtered \
  --simulate-run no
```

### Cherry Picking

```bash
pixi run cherry-picking \
  --base-name cherry_run \
  --sample-vol 9 \
  --csv-dir source_csvs \
  --input-plate-type nest \
  --output-plate-type nest \
  --tip-type filtered \
  --simulate-run no \
  --write-readme yes
```

Excel example:

```bash
pixi run cherry-picking \
  --base-name cherry_run \
  --sample-vol 9 \
  --excel-workbook cherry_picking_example.xlsx \
  --input-plate-type nest \
  --output-plate-type nest \
  --tip-type filtered \
  --simulate-run no \
  --write-readme yes
```

Cherry-picking behavior:
- Automatically assigns source slots (1-7), destination slots (8 and 9), and tip slots from remaining deck space.
- Supports staged source loading automatically when source CSV count exceeds available source slots.
- Supports staged destination plate swaps automatically when selected samples exceed two 96-well destination plates.
- Writes `<base-name>_rejected_rows.csv` when bad rows are detected.
- Writes `<base-name>_README.md` run summary when `--write-readme yes`.

Example files included:
- `pooling/input_files/pooling_example_input.csv`
- `normalization/input_files/normalization_example_dna_column.csv`
- `normalization/input_files/normalization_example_plate_reader.csv`
- `cherry_picking/input_files/source_csvs/1_cherry_picking_example.csv`
- `cherry_picking/input_files/source_csvs/2_cherry_picking_example.csv`
- `cherry_picking/input_files/source_excel/cherry_picking_example.xlsx`

Committed example outputs:
- `pooling/example_output/`
- `normalization/example_output/`
- `cherry_picking/example_output/`

You can also list all available Pixi tasks with:

```bash
pixi task list
```

## 5. Output
Generated run folders appear in:
- `pooling/output_files/`
- `normalization/output_files/`
- `cherry_picking/output_files/`

Each run now gets its own folder:
- `pooling/output_files/<base-name>-YYYY-MM-DD_output/`
- `normalization/output_files/<base-name>-YYYY-MM-DD_output/`
- `cherry_picking/output_files/<base-name>-YYYY-MM-DD_output/`

Tracked example outputs generated from the bundled example inputs live in:
- `pooling/example_output/<example-base-name>_output/`
- `normalization/example_output/<example-base-name>_output/`
- `cherry_picking/example_output/<example-base-name>_output/`

Pooling outputs:
- `<base-name>_pooling_data.csv`
- `<base-name>_pooling_protocol.py`

Normalization outputs:
- `<base-name>_normalization.csv`
- `<base-name>_overages.csv`
- `<base-name>_too_low.csv`
- `<base-name>_normalization_protocol.py`

Cherry-picking outputs:
- `<base-name>_cherrypicked.csv`
- `<base-name>_cherrypicking_protocol.py`
- `<base-name>_rejected_rows.csv` (if invalid rows are found)
- `<base-name>_README.md` (if enabled)

## Optional simulation
Every run writes `<base-name>_simulation.txt` into that run's output folder.
Set `--simulate-run yes` if you also want the simulation runlog printed in the terminal.

## Printed run summary
The script prints:
- Total pooled volume
- Estimated final tube concentration (ng/uL)
- Number of 2 mL tubes required and exact destination tube wells (slot 7)
- Source plate slot positions
- Tip counts and tip rack slot positions

## Share with lab users
Clone or download this repository, install Pixi, and run the workflow commands above.

## Acknowledgments
This toolkit was developed by the Field Museum Pritzker DNA Lab with assistance from OpenAI Codex.
