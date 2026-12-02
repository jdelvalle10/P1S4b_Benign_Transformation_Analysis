# P1S4b Benign Transformation Analysis (step 11c)

Benign transformation analysis of the Distance-vs-Accuracy experiment (protocol v4.1, step 11c, Analysis P2), on
**all 2,000 originals**. For every original and every one of the 24 benign cells, and for each of the four hashes
(pHash, aHash, wHash, dHash), it lists:

- the benign copy's hash;
- its Hamming distance to its original;
- its Hamming distance to the pinned reference photograph of step 3b.

There is one table per hash and one row per original. The table shows whether a benign copy stays as far from
an unrelated photograph as its original does. It is descriptive only: it enters no error rate, threshold or
test.

It reads exactly **two inputs**:
- the output folder of step 3 (`P1S3_Hash_Distances`): `hashes.csv`, `distances.csv`, `cell_counts.csv`;
- the output folder of step 3b (`P1S3b_Pinned_Reference`): `pinned_reference.csv`.

It uses **only the Python standard library**: no package to install, and no package version to pin.

## Where this script sits in the experiment

The 21 steps of the experiment protocol (version 4.1, 2 December 2026; design approved 29 October 2026). Each script reads only the output of the scripts before it.

```mermaid
flowchart TB
  subgraph A["A. Fix the protocol before any data exists"]
    direction LR
    S1["1. Criteria table from the literature<br/><i>document</i>"]
    S2["2. Pre-register the protocol<br/><i>document</i>"]
    S1 --> S2
  end
  subgraph B["B. Build the dataset"]
    direction LR
    S3["3. Select 2,000 originals<br/>from COCO train + val<br/><b>P1S1</b>"]
    S4["4. Partition 1,000 / 1,000<br/><i>keeps splice donors and<br/>reference pairs within a group</i><br/><b>P1S2</b>"]
    S5["5. Catalogues<br/>24 benign + 15 altering cells<br/><b>P1S2</b>"]
    S6["6. Generate and store<br/>every copy<br/><b>P1S2</b>"]
    S7["7. Visual QA<br/>contact sheets<br/><b>P1S2</b><br/><i>sheets made by P1S2;<br/>inspection by the researcher</i>"]
    S3 --> S4 --> S5 --> S6 --> S7
  end
  subgraph C["C. Hash and measure"]
    direction LR
    S8["8. Hash: aHash, dHash,<br/>pHash, wHash<br/><b>P1S3</b>"]
    S9["9. Distances to the original<br/>and unrelated pairs<br/><b>P1S3</b>"]
    S10["10. Sanity checks<br/>and counts per cell<br/><b>P1S3</b>"]
    S9b["9b. Pinned photograph:<br/>distance to every original<br/><b>P1S3b</b>"]
    S8 --> S9 --> S10 --> S9b
  end
  subgraph D["D. Analysis P1: axis ceiling, all 2,000 originals"]
    direction LR
    S11["11a. Axis ceiling: unrelated pairs,<br/>pinned photograph, 32 bits<br/><b>P1S4</b>"]
  end
  subgraph E["E. Analysis P2: error curves and hash comparison, all 2,000 originals"]
    direction LR
    S11b["11b. Describe the<br/>copy distances<br/><b>P1S4</b>"]
    S11c["11c. Benign transformations<br/>per original: hashes, distance<br/>to original and to reference<br/><b>P1S4b</b>"]
    S12["12. Separation P0<br/>Wilcoxon, AUC<br/><b>P1S4</b>"]
    S13["13. Error curves<br/>FPR, FNR, BER<br/>and reference points<br/><b>P1S4</b>"]
    S14["14. Uncertainty<br/>bootstrap, beta-binomial<br/><b>P1S4</b>"]
    S15["15. Cell check<br/><b>P1S4</b>"]
    S16["16. Held-out validation<br/><i>not used for now</i>"]
    S17["17. Sweep 2,145<br/>threshold pairs"]
    S18["18. Map: heatmaps,<br/>trade-off front"]
    S19["19. Break down by edit,<br/>area and cell"]
    S20["20. Compare hashes"]
    S11b --> S11c --> S12 --> S13 --> S14 --> S15 --> S16 --> S17 --> S18 --> S19 --> S20
  end
  subgraph F["F. Report"]
    direction LR
    S21["21. Report per hash"]
  end
  A --> B --> C --> D --> E --> F
  classDef this fill:#0b5cad,stroke:#0b5cad,color:#ffffff,stroke-width:3px
  classDef other fill:#cfe3f7,stroke:#0b5cad,color:#0b2a4a
  classDef manual fill:#eeeeee,stroke:#888888,color:#333333
  classDef pending fill:#ffffff,stroke:#999999,color:#555555,stroke-dasharray:4 3
  class S11c this
  class S3,S4,S5,S6,S7,S8,S9,S10,S9b,S11,S11b,S12,S13,S14,S15 other
  class S1,S2 manual
  class S16,S17,S18,S19,S20,S21 pending
```

**Dark blue:** this repository (P1S4b), protocol step 11c. **Light blue:** the other finished scripts (P1S1 · P1S1_COCO_Dataset_Retriever, step 3; P1S2 · P1S2_Copy_Generator, steps 4–7; P1S3 · P1S3_Hash_Distances, steps 8–10; P1S3b · P1S3b_Pinned_Reference, step 9b; P1S4 · P1S4_Analysis_P1_Error_curves, steps 11a–15). **Grey:** protocol documents, not scripts. **Dashed:** scripts not written yet, or steps not used for now.

## What it does

1. **Checks both inputs**, and writes nothing if any check fails:
   - the three step-3 files and step 3b's `pinned_reference.csv` must match the SHA-256 their steps recorded;
   - step 3's sanity checks and step 3b's checks must be recorded as passed;
   - step 3b must have used this step 3's `hashes.csv`;
   - the hashes in `pinned_reference.csv` must equal those in step 3b's `run_metadata.json`;
   - the benign copies in `hashes.csv` must match `cell_counts.csv` and `distances.csv` copy for copy.
2. **Builds the four tables.** For every benign copy it recomputes the distance to the original from the two
   hashes; that distance must equal the one step 3 recorded in `distances.csv`. The distance to the pinned
   photograph is computed from the copy's hash and the photograph's hash.
3. **Writes** the four CSV tables, the Excel workbook and `run_metadata.json`.

## Output

| File | Contents |
| --- | --- |
| `benign_transformation_analysis_<hash>.csv` | One per hash (`phash`, `ahash`, `whash`, `dhash`). One row per original: `image_id`, `original_<hash>`, `original_d_reference`, then for each benign cell `<cell>_<hash>`, `<cell>_d_original`, `<cell>_d_reference` (75 columns) |
| `benign_transformation_analysis.xlsx` | The same four tables, one sheet per hash (pHash, aHash, wHash, dHash), with a two-row header naming each benign transformation. Hashes are stored as text, so leading zeros are kept |
| `run_metadata.json` | Settings, Python version, SHA-256 of the inputs, of this script and of every output; counts; mean distances per hash |

The workbook is written with `zipfile`, so it is byte-identical on every run in the same environment.
Across machines, only its compression can differ (different zlib versions), not its content.

## Usage

    python3 benign_transformation_analysis.py --in ~/DVA_hashes --pinned ~/DVA_pinned --out ~/DVA_benign
    python3 -m unittest discover -s tests -v             # self-test, no network, synthetic data

- `--out` must be a new or empty folder outside both inputs.
- `--allow-unpinned`: accept inputs whose steps ran with package versions other than the protocol pins. For tests only.

`tests/make_sample.py OUT [originals] [seed]` writes `OUT/step3` and `OUT/pinned` in the layouts of steps 3 and 3b,
filled with **synthetic** hashes.

## Reproducibility

- The output depends only on the two input folders. The script keeps no state and uses no randomness.
- On the 1 December 2026 full run (2,000 originals, 48,000 benign copies), every value was also recomputed
  independently, and all agreed.

## Licence

MIT License. Copyright (c) 2026 Jose Luis del Valle.
