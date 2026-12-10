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

The 21 steps of the experiment protocol (version 4.5, 10 December 2026; design approved 29 October 2026). Each script reads only the output of the scripts before it.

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
    S11d["11d. Content-altering<br/>transformations per original:<br/>same, plus mask share<br/><b>P1S4b</b>"]
    S12["12. Separation P0<br/>Wilcoxon, AUC<br/><b>P1S4</b>"]
    S13["13. Error curves<br/>FPR, FNR, BER<br/>and reference points<br/><b>P1S4</b>"]
    S14["14. Uncertainty<br/>bootstrap, beta-binomial<br/><b>P1S4</b>"]
    S15["15. Cell check<br/><b>P1S4</b>"]
    S16["16. Held-out validation<br/><i>not used for now</i>"]
    S17["17. Error rates against t,<br/>four hashes together;<br/>FNR against FPR;<br/>τ_high with and<br/>without rotations<br/><b>P1S5</b>"]
    S17b["17b. FNR against the<br/>false-alarm budget α<br/><b>P1S5</b>"]
    S19["19. Break down by edit,<br/>area and cell<br/><b>P1S5</b><br/><i>Q4 not yet</i>"]
    S20["20. Compare hashes<br/>(paired)<br/><b>P1S5</b>"]
    S11b --> S11c --> S11d --> S12 --> S13 --> S14 --> S15 --> S16 --> S17 --> S17b --> S19 --> S20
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
  class S11c,S11d this
  class S3,S4,S5,S6,S7,S8,S9,S10,S9b,S11,S11b,S12,S13,S14,S15,S17,S17b,S19,S20 other
  class S1,S2 manual
  class S16,S21 pending
```

**Dark blue:** this repository (P1S4b), protocol steps 11c and 11d. **Light blue:** the other finished scripts (P1S1 · P1S1_COCO_Dataset_Retriever, step 3; P1S2 · P1S2_Copy_Generator, steps 4–7; P1S3 · P1S3_Hash_Distances, steps 8–10; P1S3b · P1S3b_Pinned_Reference, step 9b; P1S4 · P1S4_Analysis_P1_Error_curves, steps 11a, 11b and 12–15; P1S5 · P1S5_Analysis_P2_Hash_Comparison, steps 17, 17b, 19 and 20). Step 18 was dropped in protocol v4.2. **Grey:** protocol documents, not scripts. **Dashed:** scripts not written yet, or steps not used for now.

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
