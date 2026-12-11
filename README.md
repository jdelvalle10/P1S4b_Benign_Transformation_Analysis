# P1S4b Transformation Analysis (steps 11c and 11d)

Benign and content-altering transformation analysis of the Distance-vs-Accuracy experiment (protocol v4.5,
steps 11c and 11d, Analysis P2), on **all 2,000 originals**. (The repository keeps its first name, "Benign
Transformation Analysis", from version 1.0.0, which wrote step 11c only.)

**Step 11c, benign transformations.** For every original and every one of the 24 benign cells, and for each of
the four hashes (pHash, aHash, wHash, dHash), it lists:

- the benign copy's hash;
- its Hamming distance to its original;
- its Hamming distance to the pinned reference photograph of step 3b.

**Step 11d, content-altering transformations** (since 1.1.0). The same for each of the 15 editing cells (splice,
removal and copy-move at 1, 2, 5, 10 and 20% of the image), plus the edited copy's **measured mask share**, the
area the protocol's analysis uses. An editing copy that the protocol could not make (a removal without an object
of the right size, a copy-move without room) shows **n/a**.

There is one table per hash and per stratum, with one row per original. The tables show whether a copy stays as
far from an unrelated photograph as its original does. They are descriptive only: they enter no error rate,
threshold or test.

It reads exactly **two inputs**:
- the output folder of step 3 (`P1S3_Hash_Distances`): `hashes.csv`, `distances.csv`, `cell_counts.csv`;
- the output folder of step 3b (`P1S3b_Pinned_Reference`): `pinned_reference.csv`.

It uses **only the Python standard library**: no package to install, and no package version to pin.

## Where this script sits in the experiment

The 21 steps of the experiment protocol (version 4.9, 11 December 2026; design approved 29 October 2026). Each script reads only the output of the scripts before it.

![Steps of the experiment](docs/step_diagram.png)

**This repository (P1S4b):** protocol steps 11c and 11d. **Other scripts** (P1S1 · P1S1_COCO_Dataset_Retriever, step 3; P1S2 · P1S2_Copy_Generator, steps 4–7; P1S3 · P1S3_Hash_Distances, steps 8–10; P1S3b · P1S3b_Pinned_Reference, step 9b; P1S4 · P1S4_Analysis_P1_Error_curves, steps 11a, 11b and 12–15; P1S5 · P1S5_Analysis_P2_Hash_Comparison, steps 17, 17b, 19 and 20). Step 4 (grouping for splice donors) is not drawn; it takes no part in any result. Steps 16 (not used) and 18 (dropped in protocol v4.2) are not drawn. Each box names the step by what it does; the script codes are in this list. **Teal:** built and run. **Dashed grey:** not started yet.

## What it does

1. **Checks both inputs**, and writes nothing if any check fails:
   - the three step-3 files and step 3b's `pinned_reference.csv` must match the SHA-256 their steps recorded;
   - step 3's sanity checks and step 3b's checks must be recorded as passed;
   - step 3b must have used this step 3's `hashes.csv`;
   - the hashes in `pinned_reference.csv` must equal those in step 3b's `run_metadata.json`;
   - the benign and editing copies in `hashes.csv` must match `cell_counts.csv` and `distances.csv` copy for copy;
   - every editing copy must have one mask share in (0, 1], the same for all four hashes.
2. **Builds the eight tables** (four hashes × two strata). For every copy it recomputes the distance to the
   original from the two hashes; that distance must equal the one step 3 recorded in `distances.csv`. The
   distance to the pinned photograph is computed from the copy's hash and the photograph's hash.
3. **Writes** the eight CSV tables, the two Excel workbooks and `run_metadata.json`.

## Output

| File | Contents |
| --- | --- |
| `benign_transformation_analysis_<hash>.csv` | One per hash (`phash`, `ahash`, `whash`, `dhash`). One row per original: `image_id`, `original_<hash>`, `original_d_reference`, then for each benign cell `<cell>_<hash>`, `<cell>_d_original`, `<cell>_d_reference` (75 columns) |
| `benign_transformation_analysis.xlsx` | The same four tables, one sheet per hash (pHash, aHash, wHash, dHash), with a two-row header naming each benign transformation. Hashes are stored as text, so leading zeros are kept |
| `altering_transformation_analysis_<hash>.csv` | Step 11d. One per hash. One row per original: `image_id`, `original_<hash>`, `original_d_reference`, then for each editing cell `<cell>_<hash>`, `<cell>_mask_share`, `<cell>_d_original`, `<cell>_d_reference` (63 columns). `n/a` in the four columns of a copy that was not made |
| `altering_transformation_analysis.xlsx` | The same four tables, one sheet per hash, headed "Splice 1%" … "Copy-move 20%". The mask share is a number shown as a percentage; `n/a` is text, so Excel's averages skip it |
| `run_metadata.json` | Settings, Python version, SHA-256 of the inputs, of this script and of every output; counts per stratum and per cell; mean distances per hash and stratum |

Each workbook is written with `zipfile`, so it is byte-identical on every run in the same environment.
Across machines, only its compression can differ (different zlib versions), not its content.

## Usage

    python3 benign_transformation_analysis.py --in ~/DVA_hashes --pinned ~/DVA_pinned --out ~/DVA_transformations
    python3 -m unittest discover -s tests -v             # self-test, no network, synthetic data

- `--out` must be a new or empty folder outside both inputs.
- `--allow-unpinned`: accept inputs whose steps ran with package versions other than the protocol pins. For tests only.

`tests/make_sample.py OUT [originals] [seed]` writes `OUT/step3` and `OUT/pinned` in the layouts of steps 3 and 3b,
filled with **synthetic** hashes.

## Reproducibility

- The output depends only on the two input folders. The script keeps no state and uses no randomness.
- On the 1 December 2026 full run (2,000 originals, 48,000 benign copies), every value was also recomputed
  independently, and all agreed.
- Version 1.1.0 on the same data: the five step-11c files are byte-identical to those of 1.0.0. Step 11d covers
  24,933 editing copies (5,067 not made: 4,427 removals, 640 copy-moves); every value, including the 99,732
  distances to the original recorded by step 3 and every mask share, was recomputed independently, and all agreed.

## Licence

MIT License. Copyright (c) 2026 Jose Luis del Valle.
