# Robot Protocols (Conda)

This project generates Opentrons pooling, normalization, and cherry-picking protocols.

## Quickstart

```bash
conda env create -f environment.yml
conda activate robot-protocols
python -m pooling.main --csv-file pooling_example_input.csv --base-name my_pool --simulate-run no
python -m normalization.main --dna-file normalization_example_dna_column.csv --data-format dna_column --base-name my_norm --simulate-run no
python -m cherry_picking.main --base-name my_cherry --sample-vol 9 --excel-file no --simulate-run no --write-readme yes
```

## Project structure

Main robot functions are organized in subdirectories:

```text
pooling/
  main.py
  input_files/
  output_files/
normalization/
  main.py
  input_files/
  output_files/
cherry_picking/
  main.py
  input_files/
    source_csvs/
    source_excel/
  output_files/
```

## 1. Install Conda
Use Miniconda or Anaconda.

## 2. Create the environment
From this folder:

```bash
conda env create -f environment.yml
conda activate robot-protocols
```

## 3. Add your input CSV
Put pooling CSVs into `pooling/input_files/`.
Put normalization CSVs into `normalization/input_files/`.
Put cherry-picking CSVs into `cherry_picking/input_files/source_csvs/`.
Put one cherry-picking Excel workbook into `cherry_picking/input_files/source_excel/` when using `--excel-file yes`.

Required columns:
- `plate_num`
- `plate_well`
- `concentration`
- `sample_name`

## 4. Run

### Pooling

```bash
python -m pooling.main \
  --csv-file pooling_example_input.csv \
  --base-name my_run \
  --ng-sample 150 \
  --max-liquid 20 \
  --low-con-add 0 \
  --sample-min 1.5 \
  --plate-type nest_96_wellplate_100ul_pcr_full_skirt \
  --tip-type filtered \
  --simulate-run no
```

The command runs preflight validation first and stops with a clear error if the CSV is invalid.

### Normalization

```bash
python -m normalization.main \
  --dna-file normalization_example_dna_column.csv \
  --data-format dna_column \
  --base-name norm_run \
  --sample-min 2 \
  --total-vol-min 30 \
  --final-con 5 \
  --low-con-add 10 \
  --tip-type filtered \
  --simulate-run no
```

### Cherry Picking

```bash
python -m cherry_picking.main \
  --base-name cherry_run \
  --sample-vol 9 \
  --source-plate-type nest_96_wellplate_100ul_pcr_full_skirt \
  --dest-plate-type nest_96_wellplate_100ul_pcr_full_skirt \
  --tip-type filtered \
  --excel-file no \
  --simulate-run no \
  --write-readme yes
```

Cherry-picking behavior:
- Automatically assigns source slots (1-7), destination slots (8 then 9), and tip slots from remaining deck space.
- Supports staged source loading automatically when source CSV count exceeds available source slots.
- Writes `<base-name>_rejected_rows.csv` when bad rows are detected.
- Writes `<base-name>_README.md` run summary when `--write-readme yes`.

Example files included:
- `pooling/input_files/pooling_example_input.csv`
- `normalization/input_files/normalization_example_dna_column.csv`
- `normalization/input_files/normalization_example_plate_reader.csv`
- `cherry_picking/input_files/source_csvs/1_cherry_picking_example.csv`
- `cherry_picking/input_files/source_csvs/2_cherry_picking_example.csv`
- `cherry_picking/input_files/source_excel/cherry_picking_example.xlsx`

## 5. Output
Generated files appear in:
- `pooling/output_files/`
- `normalization/output_files/`
- `cherry_picking/output_files/`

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
Set `--simulate-run yes` to run local simulation using the Opentrons Python package.

## Printed run summary
The script prints:
- Total pooled volume
- Estimated final tube concentration (ng/uL)
- Number of 2 mL tubes required and exact destination tube wells (slot 7)
- Source plate slot positions
- Tip counts and tip rack slot positions

## Share with lab users
Zip this whole folder and distribute it. Lab users only need Conda plus this folder.
