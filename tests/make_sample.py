# Copyright (c) 2026 Jose Luis del Valle <joseluisdelvalle@gmail.com>
# Released under the MIT License (see LICENSE).
"""Build folders in the exact layouts of step 3 (P1S3_Hash_Distances 1.0.0) and step 3b (P1S3b_Pinned_Reference
1.0.0), filled with SYNTHETIC hashes. No image is hashed and no real data is touched; only the standard library.

    python3 tests/make_sample.py OUT_DIR [originals] [seed]     # writes OUT_DIR/step3 and OUT_DIR/pinned
"""
import csv
import hashlib
import json
import random
import sys
from pathlib import Path

HASHES = ("ahash", "dhash", "phash", "whash")
BENIGN = ["jpeg_q90", "jpeg_q70", "jpeg_q50", "webp_q80", "webp_q50", "resize_x0.5", "resize_x0.75", "resize_x1.5",
          "brightness_+15", "brightness_-15", "contrast_+15", "contrast_-15", "gamma_0.8", "gamma_1.2",
          "noise_s2", "noise_s5", "blur_s0.5", "blur_s1.0", "sharpen_100", "rotate_1", "rotate_2", "rotate_5",
          "crop_2", "crop_5"]
ALTERING = [f"{op}_a{a}" for op in ("splice", "removal", "copymove") for a in (1, 2, 5, 10, 20)]
DIST_FIELDS = ["image_id", "half", "cell", "stratum", "family", "op", "level", "target_share", "mask_share",
               "changed_share", "hash", "distance_bits"]
COUNT_FIELDS = ["half", "cell", "stratum", "n_originals", "n_ok", "n_not_applicable"]
REF_FIELDS = ["image_id", "split", "file_name", "width", "height", "license_id", "coco_url", "selection_order",
              "jpg_sha256", "pixels_sha1", "png_sha256"] + list(HASHES)


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def flip(hx, rng, bits):
    v = int(hx, 16)
    for b in rng.sample(range(64), bits):
        v ^= 1 << b
    return f"{v:016x}"


def write(path, fields, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def make_sample(root, n=40, seed=1, missing=(), leading_zero=True):
    """Write root/step3 and root/pinned. missing = [(index of original, cell)] copies left out (status not ok);
    about 30% of the editing copies are left out as well (status not applicable)."""
    root = Path(root)
    s3, s3b = root / "step3", root / "pinned"
    s3.mkdir(parents=True, exist_ok=True)
    s3b.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    halves = {"calibration": [str(500 + 7 * i) for i in range(n // 2)],
              "test": [str(100000 + 3 * i) for i in range(n - n // 2)]}
    missing = {(i, c) for i, c in missing}
    hash_rows, dist_rows, counts = [], [], {}
    k = 0
    for half, ids in halves.items():
        for iid in ids:
            o = {h: f"{rng.getrandbits(64):016x}" for h in HASHES}
            if leading_zero and k == 0:
                o["phash"] = "00" + o["phash"][2:]          # a hash with leading zeros must survive as text
            hash_rows.append(dict(image_id=iid, half=half, item="original", file=f"originals/{iid}.png",
                                  sha256="0" * 64, **o))
            for cell in BENIGN + ALTERING:
                stratum = "benign" if cell in BENIGN else "altering"
                c = counts.setdefault((half, cell, stratum), [0, 0])
                if (k, cell) in missing or (stratum == "altering" and rng.random() < 0.3):
                    c[1] += 1
                    continue
                c[0] += 1
                cp = {h: flip(o[h], rng, rng.choice((0, 0, 1, 2, 4, 9))) for h in HASHES}
                hash_rows.append(dict(image_id=iid, half=half, item=cell, file=f"copies/{iid}/{cell}.png",
                                      sha256="0" * 64, **cp))
                mask = ""
                if stratum == "altering":                   # measured share near the target, without using rng
                    target = int(cell.rsplit("_a", 1)[1]) / 100
                    mask = repr(target * (0.8 + ((7 * k + len(cell)) % 9) / 20))
                for h in HASHES:
                    dist_rows.append(dict(image_id=iid, half=half, cell=cell, stratum=stratum, family="f", op="o",
                                          level="l", target_share="", mask_share=mask, changed_share="", hash=h,
                                          distance_bits=bin(int(cp[h], 16) ^ int(o[h], 16)).count("1")))
            k += 1
    write(s3 / "hashes.csv", ["image_id", "half", "item", "file", "sha256"] + list(HASHES), hash_rows)
    write(s3 / "distances.csv", DIST_FIELDS, dist_rows)
    write(s3 / "cell_counts.csv", COUNT_FIELDS,
          [dict(half=hf, cell=c, stratum=st, n_originals=len(halves[hf]), n_ok=v[0], n_not_applicable=v[1])
           for (hf, c, st), v in counts.items()])
    (s3 / "reference_pairs.csv").write_text("pair_id,half,image_id_a,image_id_b,hash,distance_bits\n")
    meta3 = dict(settings=dict(script_version="synthetic sample", seed=20261029), script_sha256="synthetic sample",
                 unpinned_packages=[],
                 sanity=dict(reference_reread_distance_zero=dict(passed=True), hash_twice_identical=dict(passed=True)),
                 outputs_sha256={n: sha256_file(s3 / n) for n in ("hashes.csv", "distances.csv", "reference_pairs.csv",
                                                                  "cell_counts.csv")},
                 note="SYNTHETIC sample for tests; not experimental data")
    (s3 / "run_metadata.json").write_text(json.dumps(meta3, indent=2))
    ref = {h: f"{rng.getrandbits(64):016x}" for h in HASHES}
    write(s3b / "pinned_reference.csv", REF_FIELDS,
          [dict(image_id="999999", split="train", file_name="000000999999.jpg", width=640, height=480, license_id=1,
                coco_url="synthetic", selection_order=n, jpg_sha256="0" * 64, pixels_sha1="0" * 40,
                png_sha256="0" * 64, **ref)])
    meta3b = dict(settings=dict(script_version="synthetic sample", seed=20261029), script_sha256="synthetic sample",
                  unpinned_packages=[], versions_differing_from_step3=[],
                  inputs=dict(step3=dict(hashes_sha256=sha256_file(s3 / "hashes.csv"))),
                  checks=dict(selection_prefix_matches_full_run=True, originals=n, hash_twice_identical=True),
                  pinned=dict(image_id="999999", hashes=ref),
                  outputs_sha256={"pinned_reference.csv": sha256_file(s3b / "pinned_reference.csv")},
                  note="SYNTHETIC sample for tests; not experimental data")
    (s3b / "run_metadata.json").write_text(json.dumps(meta3b, indent=2))
    return s3, s3b


if __name__ == "__main__":
    make_sample(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40, int(sys.argv[3]) if len(sys.argv) > 3 else 1)
