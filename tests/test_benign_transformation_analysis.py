# Copyright (c) 2026 Jose Luis del Valle <joseluisdelvalle@gmail.com>
# Released under the MIT License (see LICENSE).
"""Offline tests of step 11c (benign transformation analysis; protocol v4.1). SYNTHETIC data only: no network,
no images, no real data, no package beyond the standard library.

    python -m unittest discover -s tests -v
"""
import contextlib
import csv
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import benign_transformation_analysis as bt  # noqa: E402
from make_sample import BENIGN, HASHES, make_sample  # noqa: E402

N = 40


def rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def run(src, pin, out, *extra):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = bt.main(["--in", str(src), "--pinned", str(pin), "--out", str(out), *extra])
    assert code == 0
    return buf.getvalue()


def pc(a, b):
    return bin(int(a, 16) ^ int(b, 16)).count("1")


class PureFunctions(unittest.TestCase):
    def test_hamming(self):
        self.assertEqual(bt.hamming_hex("0000000000000000", "ffffffffffffffff"), 64)
        self.assertEqual(bt.hamming_hex("00000000000000f0", "0000000000000010"), 3)

    def test_hex_check_and_columns(self):
        self.assertTrue(bt.is_hex64("003c3cfcf0f00070"))
        for bad in ("003C3CFCF0F00070", "003c3cfcf0f0007", "g03c3cfcf0f00070", None):
            self.assertFalse(bt.is_hex64(bad))
        self.assertEqual([bt._col(j) for j in (0, 25, 26, 74)], ["A", "Z", "AA", "BW"])

    def test_every_catalogue_cell_has_a_label(self):
        self.assertEqual(set(bt.CELL_LABELS), set(BENIGN))

    def test_fields(self):
        f = bt.table_fields("phash", ["jpeg_q90", "rotate_5"])
        self.assertEqual(f, ["image_id", "original_phash", "original_d_reference", "jpeg_q90_phash",
                             "jpeg_q90_d_original", "jpeg_q90_d_reference", "rotate_5_phash", "rotate_5_d_original",
                             "rotate_5_d_reference"])


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="p1s4b_test_"))
        cls.src, cls.pin = make_sample(cls.tmp / "a", N, seed=3)
        cls.out = cls.tmp / "out"
        cls.printed = run(cls.src, cls.pin, cls.out, "--allow-unpinned")
        cls.meta = json.loads((cls.out / "run_metadata.json").read_text())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def fresh(self, name):
        path = self.tmp / name
        shutil.rmtree(path, ignore_errors=True)
        return path

    def test_outputs_and_their_checksums(self):
        listed = self.meta["outputs_sha256"]
        on_disk = {p.name for p in self.out.iterdir()} - {"run_metadata.json"}
        self.assertEqual(set(listed), on_disk)
        self.assertEqual(set(listed), {f"benign_transformation_analysis_{h}.csv" for h in HASHES}
                         | {"benign_transformation_analysis.xlsx"})
        for name, digest in listed.items():
            self.assertEqual(hashlib.sha256((self.out / name).read_bytes()).hexdigest(), digest)
        self.assertFalse(list(self.out.glob("*.part")))

    def test_run_metadata(self):
        m = self.meta
        self.assertEqual(m["script_sha256"], bt.sha256_file(HERE.parent / "benign_transformation_analysis.py"))
        self.assertEqual(m["counts"]["originals"], N)
        self.assertEqual(m["counts"]["benign_cells"], 24)
        self.assertEqual(m["counts"]["cells"], BENIGN)
        self.assertEqual(m["counts"]["benign_copies"], N * 24)
        self.assertEqual(m["counts"]["distances_checked"], N * 24 * 4)
        for name in bt.STEP3_FILES:
            self.assertEqual(m["inputs"]["step3"]["verified_sha256"][name], bt.sha256_file(self.src / name))
        self.assertEqual(m["inputs"]["step3b"]["verified_sha256"]["pinned_reference.csv"],
                         bt.sha256_file(self.pin / "pinned_reference.csv"))
        self.assertEqual(m["inputs"]["reference"]["image_id"], "999999")

    def test_tables_recomputed_independently(self):
        hashes = rows(self.src / "hashes.csv")
        orig = {r["image_id"]: r for r in hashes if r["item"] == "original"}
        copies = {(r["image_id"], r["item"]): r for r in hashes if r["item"] in BENIGN}
        ref = rows(self.pin / "pinned_reference.csv")[0]
        for h in HASHES:
            t = rows(self.out / f"benign_transformation_analysis_{h}.csv")
            self.assertEqual(list(t[0]), bt.table_fields(h, BENIGN))
            self.assertEqual(len(t[0]), 3 + 3 * 24)
            self.assertEqual([r["image_id"] for r in t], sorted(orig, key=int))
            for r in t:
                o = orig[r["image_id"]][h]
                self.assertEqual(r[f"original_{h}"], o)
                self.assertEqual(int(r["original_d_reference"]), pc(o, ref[h]))
                for c in BENIGN:
                    cp = copies[(r["image_id"], c)][h]
                    self.assertEqual(r[f"{c}_{h}"], cp)
                    self.assertEqual(int(r[f"{c}_d_original"]), pc(cp, o))
                    self.assertEqual(int(r[f"{c}_d_reference"]), pc(cp, ref[h]))

    def test_workbook(self):
        path = self.out / "benign_transformation_analysis.xlsx"
        with zipfile.ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            wb = z.read("xl/workbook.xml").decode()
            self.assertEqual(re.findall(r'<sheet name="([^"]+)"', wb), ["pHash", "aHash", "wHash", "dHash"])
            for i, h in enumerate(("phash", "ahash", "whash", "dhash"), 1):
                sheet = z.read(f"xl/worksheets/sheet{i}.xml").decode()
                t = rows(self.out / f"benign_transformation_analysis_{h}.csv")
                self.assertEqual(len(re.findall(r"<row ", sheet)), len(t) + 2)
                self.assertIn("JPEG q90", sheet)
                self.assertIn("Rotation 5°", sheet)
                fields = bt.table_fields(h, BENIGN)
                for k, r in enumerate(t, 3):
                    row = re.search(rf'<row r="{k}">(.*?)</row>', sheet).group(1)
                    texts = re.findall(r"<t>([^<]*)</t>", row)
                    nums = re.findall(r"<v>([^<]*)</v>", row)
                    self.assertEqual(texts, [r[f] for f in fields if f.endswith(h)])
                    self.assertEqual(nums, [r[f] for f in fields if not f.endswith(h)])
        try:
            import openpyxl
        except ImportError:
            return                            # not needed by the script; the checks above suffice
        wbk = openpyxl.load_workbook(path)
        self.assertEqual(wbk.sheetnames, ["pHash", "aHash", "wHash", "dHash"])
        ws = wbk["pHash"]
        self.assertEqual((ws.max_row, ws.max_column), (N + 2, 75))
        first = rows(self.out / "benign_transformation_analysis_phash.csv")[0]
        self.assertEqual(ws["B3"].value, first["original_phash"])
        self.assertTrue(isinstance(ws["E3"].value, int))

    def test_leading_zeros_are_kept(self):
        t = rows(self.out / "benign_transformation_analysis_phash.csv")
        self.assertTrue(any(r["original_phash"].startswith("00") for r in t))
        self.assertTrue(all(len(r["original_phash"]) == 16 for r in t))

    def test_same_input_gives_the_same_files(self):
        again = self.fresh("again")
        run(self.src, self.pin, again, "--allow-unpinned")
        self.assertEqual(json.loads((again / "run_metadata.json").read_text())["outputs_sha256"],
                         self.meta["outputs_sha256"])

    def test_a_missing_benign_copy_leaves_blank_cells(self):
        src, pin = make_sample(self.fresh("miss"), N, seed=3, missing=[(5, "rotate_5")])
        out = self.fresh("miss_out")
        run(src, pin, out, "--allow-unpinned")
        meta = json.loads((out / "run_metadata.json").read_text())
        self.assertEqual(meta["counts"]["missing_copies"], 1)
        blank = [r for r in rows(out / "benign_transformation_analysis_ahash.csv") if r["rotate_5_ahash"] == ""]
        self.assertEqual(len(blank), 1)
        self.assertEqual((blank[0]["rotate_5_d_original"], blank[0]["rotate_5_d_reference"]), ("", ""))

    # ---- refusals: nothing is written
    def refused(self, src, pin, name, *extra):
        out = self.fresh(name)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm:
            bt.main(["--in", str(src), "--pinned", str(pin), "--out", str(out), "--allow-unpinned", *extra])
        self.assertFalse(out.exists() and any(out.iterdir()))
        return str(cm.exception)

    def copy_of(self, path, name):
        dest = self.fresh(name)
        shutil.copytree(path, dest)
        return dest

    def test_stops_if_an_input_file_changed(self):
        for name in bt.STEP3_FILES:
            src = self.copy_of(self.src, "tampered")
            with open(src / name, "a") as f:
                f.write("\n")
            self.assertIn("SHA-256", self.refused(src, self.pin, "tampered_out"))
        pin = self.copy_of(self.pin, "tampered_pin")
        with open(pin / "pinned_reference.csv", "a") as f:
            f.write("\n")
        self.assertIn("SHA-256", self.refused(self.src, pin, "tampered_pin_out"))

    def test_stops_if_step3b_used_another_step3_run(self):
        _, other_pin = make_sample(self.fresh("other"), N, seed=4)
        self.assertIn("another step-3 run", self.refused(self.src, other_pin, "other_out"))

    def test_stops_if_a_recorded_distance_disagrees_with_the_hashes(self):
        src = self.copy_of(self.src, "wrong_d")
        d = rows(src / "distances.csv")
        target = next(r for r in d if r["cell"] == "jpeg_q70" and r["hash"] == "dhash")
        target["distance_bits"] = str(int(target["distance_bits"]) + 1)
        with open(src / "distances.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(d[0]))
            w.writeheader()
            w.writerows(d)
        meta = json.loads((src / "run_metadata.json").read_text())
        meta["outputs_sha256"]["distances.csv"] = bt.sha256_file(src / "distances.csv")
        (src / "run_metadata.json").write_text(json.dumps(meta))
        self.assertIn("differs from distances.csv", self.refused(src, self.pin, "wrong_d_out"))

    def test_stops_if_the_reference_hashes_disagree_with_step3b_record(self):
        pin = self.copy_of(self.pin, "ref_meta")
        meta = json.loads((pin / "run_metadata.json").read_text())
        meta["pinned"]["hashes"]["phash"] = "0" * 16
        (pin / "run_metadata.json").write_text(json.dumps(meta))
        self.assertIn("different hashes", self.refused(self.src, pin, "ref_meta_out"))

    def test_stops_if_a_check_failed_or_an_input_is_missing(self):
        pin = self.copy_of(self.pin, "failed_pin")
        meta = json.loads((pin / "run_metadata.json").read_text())
        meta["checks"]["hash_twice_identical"] = False
        (pin / "run_metadata.json").write_text(json.dumps(meta))
        self.assertIn("checks", self.refused(self.src, pin, "failed_out"))
        src = self.copy_of(self.src, "insane")
        meta = json.loads((src / "run_metadata.json").read_text())
        meta["sanity"]["hash_twice_identical"]["passed"] = False
        (src / "run_metadata.json").write_text(json.dumps(meta))
        self.assertIn("sanity", self.refused(src, self.pin, "insane_out"))
        src = self.copy_of(self.src, "missing")
        (src / "distances.csv").unlink()
        self.assertIn("missing", self.refused(src, self.pin, "missing_out"))

    def test_unpinned_inputs_are_refused_unless_allowed(self):
        src = self.copy_of(self.src, "unpinned")
        meta = json.loads((src / "run_metadata.json").read_text())
        meta["unpinned_packages"] = [dict(package="ImageHash", pinned="4.3.2", found="4.3.1")]
        (src / "run_metadata.json").write_text(json.dumps(meta))
        bt.load_step3(src, allow_unpinned=True)
        with self.assertRaises(bt.IntegrityError):
            bt.load_step3(src, allow_unpinned=False)

    def test_refuses_a_folder_with_results_and_a_folder_inside_an_input(self):
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm:
            bt.main(["--in", str(self.src), "--pinned", str(self.pin), "--out", str(self.out)])
        self.assertIn("not empty", str(cm.exception))
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm:
            bt.main(["--in", str(self.src), "--pinned", str(self.pin), "--out", str(self.src / "x")])
        self.assertIn("inside an input", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
