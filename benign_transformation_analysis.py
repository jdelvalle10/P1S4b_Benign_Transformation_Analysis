# Copyright (c) 2026 Jose Luis del Valle <joseluisdelvalle@gmail.com>
# Released under the MIT License (see LICENSE).
"""Step 11c of the Distance-vs-Accuracy experiment (protocol v4.1, Analysis P2): benign transformation analysis.

For every original and every benign cell, and for each of the four hashes: the benign copy's hash, its Hamming
distance to its original, and its Hamming distance to the pinned reference photograph of step 3b. One table per
hash, one row per original. Descriptive only: it enters no error rate, threshold or test.

Reads two inputs, and nothing else:
    --in      the output folder of step 3 (P1S3_Hash_Distances):
                run_metadata.json     sanity checks, SHA-256 of its outputs
                hashes.csv            every stored image's four hashes (originals and copies)
                distances.csv         every copy's distance to its original (used as a cross-check)
                cell_counts.csv       the cells, their stratum and the usable copies per cell
    --pinned  the output folder of step 3b (P1S3b_Pinned_Reference):
                run_metadata.json     its checks, the SHA-256 of step 3's hashes.csv it used
                pinned_reference.csv  the pinned photograph's COCO record and its four hashes
The SHA-256 of every file read is recomputed against the record of the step that wrote it, step 3b must have
used the same step-3 hashes.csv, and every distance to the original recomputed from the two hashes must equal
the one step 3 recorded; the run stops on any mismatch and writes nothing.

Writes to OUT (a new folder; the run refuses to write into a folder that already holds results):
    benign_transformation_analysis_<hash>.csv   one per hash (phash, ahash, whash, dhash): one row per original
                                                 with its hash and its distance to the pinned photograph, then,
                                                 for each benign cell, the copy's hash, its distance to the
                                                 original and its distance to the pinned photograph
    benign_transformation_analysis.xlsx         the same four tables, one sheet per hash (standard library only)
    run_metadata.json                           settings, versions, SHA-256 of inputs, of this script, of each output

    python3 benign_transformation_analysis.py --in ~/DVA_hashes --pinned ~/DVA_pinned --out ~/DVA_benign
"""
import argparse
import csv
import hashlib
import json
import os
import platform
import sys
import time
import zipfile
from pathlib import Path

SCRIPT_VERSION = "1.0.0"
N_BITS = 64
HASH_ORDER = ("phash", "ahash", "whash", "dhash")          # sheet and column order asked for
HASH_NAMES = {"phash": "pHash", "ahash": "aHash", "whash": "wHash", "dhash": "dHash"}
STEP3_FILES = ("hashes.csv", "distances.csv", "cell_counts.csv")
PINNED_FILES = ("pinned_reference.csv",)
XLSX_NAME = "benign_transformation_analysis.xlsx"

# Readable names of the 24 benign cells of the catalogue (protocol section 5); unknown cells keep their id
CELL_LABELS = {
    "jpeg_q90": "JPEG q90", "jpeg_q70": "JPEG q70", "jpeg_q50": "JPEG q50",
    "webp_q80": "WebP q80", "webp_q50": "WebP q50",
    "resize_x0.5": "Resize ×0.5", "resize_x0.75": "Resize ×0.75", "resize_x1.5": "Resize ×1.5",
    "brightness_+15": "Brightness +15%", "brightness_-15": "Brightness −15%",
    "contrast_+15": "Contrast +15%", "contrast_-15": "Contrast −15%",
    "gamma_0.8": "Gamma 0.8", "gamma_1.2": "Gamma 1.2",
    "noise_s2": "Gaussian noise σ2", "noise_s5": "Gaussian noise σ5",
    "blur_s0.5": "Gaussian blur σ0.5", "blur_s1.0": "Gaussian blur σ1",
    "sharpen_100": "Sharpening 100%",
    "rotate_1": "Rotation 1°", "rotate_2": "Rotation 2°", "rotate_5": "Rotation 5°",
    "crop_2": "Border crop 2%", "crop_5": "Border crop 5%",
}

DEFINITIONS = {
    "rows": "one per original, sorted by COCO id",
    "cells": "the benign cells of step 3's cell_counts.csv, in catalogue order",
    "copy_hash": "the benign copy's hash as recorded by step 3 (16 hex digits = 64 bits)",
    "d_original": "Hamming distance in bits between the copy's hash and its original's hash; recomputed from "
                  "hashes.csv and required to equal step 3's distances.csv",
    "d_reference": "Hamming distance in bits between the copy's (or the original's) hash and the pinned "
                   "photograph's hash from step 3b's pinned_reference.csv",
    "purpose": "shows whether a benign copy stays as far from an unrelated photograph as its original does; "
               "descriptive only, it enters no error rate, threshold or test",
    "missing_copy": "a benign copy without status ok leaves its three cells blank (none in the protocol's full run)",
}


class IntegrityError(RuntimeError):
    """An input file or record does not match what the step that wrote it recorded."""


# ---------------------------------------------------------------- helpers
def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def hamming_hex(a, b):
    """Hamming distance in bits between two hashes written as hex digits."""
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def is_hex64(v):
    return isinstance(v, str) and len(v) == N_BITS // 4 and all(ch in "0123456789abcdef" for ch in v)


def _id_key(s):
    return (0, int(s), "") if s.isdigit() else (1, 0, s)


def write_csv(path, fields, rows):
    tmp = path.with_suffix(path.suffix + ".part")
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)


# ---------------------------------------------------------------- reading and checking the two inputs
def load_step3(in_dir, allow_unpinned=False):
    for name in ("run_metadata.json",) + STEP3_FILES:
        if not (in_dir / name).is_file():
            raise IntegrityError(f"{in_dir / name} is missing: --in must be the output folder of step 3.")
    meta = json.loads((in_dir / "run_metadata.json").read_text())
    recorded = meta.get("outputs_sha256") or {}
    sums = {}
    for name in STEP3_FILES:
        sums[name] = sha256_file(in_dir / name)
        if recorded.get(name) != sums[name]:
            raise IntegrityError(f"{name}: SHA-256 differs from the one step 3 recorded in run_metadata.json.")
    sanity = meta.get("sanity") or {}
    for key in ("reference_reread_distance_zero", "hash_twice_identical"):
        if not (sanity.get(key) or {}).get("passed"):
            raise IntegrityError(f"step 3's sanity check '{key}' is not recorded as passed.")
    if meta.get("unpinned_packages") and not allow_unpinned:
        raise IntegrityError("step 3 ran with package versions other than the protocol pins.")
    return meta, sums


def load_pinned(pinned_dir, step3_hashes_sha, allow_unpinned=False):
    for name in ("run_metadata.json",) + PINNED_FILES:
        if not (pinned_dir / name).is_file():
            raise IntegrityError(f"{pinned_dir / name} is missing: --pinned must be the output folder of step 3b.")
    meta = json.loads((pinned_dir / "run_metadata.json").read_text())
    recorded = meta.get("outputs_sha256") or {}
    sums = {}
    for name in PINNED_FILES:
        sums[name] = sha256_file(pinned_dir / name)
        if recorded.get(name) != sums[name]:
            raise IntegrityError(f"{name}: SHA-256 differs from the one step 3b recorded in run_metadata.json.")
    checks = meta.get("checks") or {}
    if not checks or not all(v for k, v in checks.items() if k != "originals"):
        raise IntegrityError("step 3b's checks are not all recorded as passed.")
    if ((meta.get("inputs") or {}).get("step3") or {}).get("hashes_sha256") != step3_hashes_sha:
        raise IntegrityError("step 3b used another step-3 run: the SHA-256 of hashes.csv it recorded differs.")
    if (meta.get("unpinned_packages") or meta.get("versions_differing_from_step3")) and not allow_unpinned:
        raise IntegrityError("step 3b ran with package versions other than the protocol pins or step 3's.")
    return meta, sums


def read_benign_cells(path):
    """Benign cells in catalogue order, with their usable copies in the whole set."""
    cells, ok = [], {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if r["stratum"] != "benign":
                continue
            if r["cell"] not in cells:
                cells.append(r["cell"])
            ok[r["cell"]] = ok.get(r["cell"], 0) + int(r["n_ok"])
    if not cells:
        raise IntegrityError("cell_counts.csv lists no benign cell.")
    return cells, ok


def read_pinned_reference(path, meta):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 1:
        raise IntegrityError(f"pinned_reference.csv must hold exactly one row; it holds {len(rows)}.")
    r = rows[0]
    ref = {h: r.get(h) or "" for h in HASH_ORDER}
    for h, v in ref.items():
        if not is_hex64(v):
            raise IntegrityError(f"pinned_reference.csv: {h} is not {N_BITS // 4} lowercase hex digits.")
    recorded = ((meta.get("pinned") or {}).get("hashes")) or {}
    if recorded and any(recorded.get(h) != ref[h] for h in HASH_ORDER):
        raise IntegrityError("pinned_reference.csv and step 3b's run_metadata.json give different hashes.")
    return r.get("image_id", ""), ref


def read_hashes(path, cells):
    """Originals' hashes {id: {hash: hex}} and benign copies' hashes {(id, cell): {hash: hex}}."""
    cellset = set(cells)
    orig, copies = {}, {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            item, iid = r["item"], r["image_id"]
            if item != "original" and item not in cellset:
                continue
            hx = {h: r[h] for h in HASH_ORDER}
            for h, v in hx.items():
                if not is_hex64(v):
                    raise IntegrityError(f"hashes.csv: {h} of {iid}/{item} is not {N_BITS // 4} lowercase hex digits.")
            target = orig if item == "original" else copies
            key = iid if item == "original" else (iid, item)
            if key in target:
                raise IntegrityError(f"hashes.csv lists {iid}/{item} twice.")
            target[key] = hx
    if not orig:
        raise IntegrityError("hashes.csv lists no original.")
    for iid, cell in copies:
        if iid not in orig:
            raise IntegrityError(f"hashes.csv: copy {iid}/{cell} has no original.")
    return orig, copies


def read_benign_distances(path, cellset):
    """Step 3's recorded distances of the benign copies: {(id, cell, hash): bits}."""
    out = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if r["cell"] not in cellset:
                continue
            key = (r["image_id"], r["cell"], r["hash"])
            if key in out:
                raise IntegrityError(f"distances.csv lists {key} twice.")
            out[key] = int(r["distance_bits"])
    return out


def build_tables(ids, cells, orig, copies, recorded, ref):
    """One table per hash: list of row dicts in the order of ids. Stops if a recomputed distance disagrees."""
    tables = {}
    for h in HASH_ORDER:
        rows = []
        for iid in ids:
            o = orig[iid][h]
            row = {"image_id": iid, f"original_{h}": o, "original_d_reference": hamming_hex(o, ref[h])}
            for c in cells:
                cp = copies.get((iid, c))
                if cp is None:
                    if (iid, c, h) in recorded:
                        raise IntegrityError(f"distances.csv has {iid}/{c}/{h}, but hashes.csv has no such copy.")
                    row.update({f"{c}_{h}": "", f"{c}_d_original": "", f"{c}_d_reference": ""})
                    continue
                d = hamming_hex(cp[h], o)
                if recorded.get((iid, c, h)) != d:
                    raise IntegrityError(f"{iid}/{c}/{h}: distance to the original computed from hashes.csv ({d}) "
                                         f"differs from distances.csv ({recorded.get((iid, c, h))}).")
                row.update({f"{c}_{h}": cp[h], f"{c}_d_original": d, f"{c}_d_reference": hamming_hex(cp[h], ref[h])})
            rows.append(row)
        tables[h] = rows
    return tables


def table_fields(h, cells):
    f = ["image_id", f"original_{h}", "original_d_reference"]
    for c in cells:
        f += [f"{c}_{h}", f"{c}_d_original", f"{c}_d_reference"]
    return f


# ---------------------------------------------------------------- Excel workbook (standard library only)
def _xml(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _col(j):
    """Column letters for a 0-based index."""
    s, j = "", j + 1
    while j:
        j, r = divmod(j - 1, 26)
        s = chr(65 + r) + s
    return s


# style ids (cellXfs below): 0 default, 1 number centred, 2 hex text (Consolas) centred,
# 3/4 header on fill A/B (bold, wrapped), 5 blank on fill A
FILLS = ("FFDDEBF7", "FFE2EFDA")


def _sheet_xml(h, cells, rows, reference_id):
    name = HASH_NAMES[h]
    groups = [(f"Original image ({name})", 0, 2)]
    for k, c in enumerate(cells):
        groups.append((CELL_LABELS.get(c, c), 3 + 3 * k, 5 + 3 * k))
    header = ["Original image ID (COCO)", f"Original {name}",
              f"Original: distance to reference (bits)"]
    for c in cells:
        header += [f"Copy {name}", "Distance to original (bits)", "Distance to reference (bits)"]
    ncol = len(header)
    group_of = {}
    for g, (_, a, b) in enumerate(groups):
        for j in range(a, b + 1):
            group_of[j] = g
    hstyle = [3 + (group_of[j] % 2) for j in range(ncol)]

    def cell(ref, value, style, text):
        if text:
            return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t>{_xml(value)}</t></is></c>'
        return f'<c r="{ref}" s="{style}"><v>{value}</v></c>'

    out = []
    r1 = []
    for j in range(ncol):
        g = group_of[j]
        title = groups[g][0] if groups[g][1] == j else ""
        r1.append(cell(f"{_col(j)}1", title, hstyle[j], True))
    out.append(f'<row r="1">{"".join(r1)}</row>')
    out.append(f'<row r="2" ht="42" customHeight="1">'
               + "".join(cell(f"{_col(j)}2", t, hstyle[j], True) for j, t in enumerate(header)) + "</row>")
    fields = table_fields(h, cells)
    for k, row in enumerate(rows, 3):
        cs = []
        for j, f in enumerate(fields):
            v = row[f]
            ref = f"{_col(j)}{k}"
            if v == "":
                continue
            if f == "image_id":
                cs.append(cell(ref, int(v), 1, False) if str(v).isdigit() else cell(ref, v, 1, True))
            elif isinstance(v, int):
                cs.append(cell(ref, v, 1, False))
            else:
                cs.append(cell(ref, v, 2, True))
        out.append(f'<row r="{k}">{"".join(cs)}</row>')
    last = len(rows) + 2
    widths = [12, 19, 13] + [19, 11, 11] * len(cells)
    cols = "".join(f'<col min="{j + 1}" max="{j + 1}" width="{w}" customWidth="1"/>' for j, w in enumerate(widths))
    merges = "".join(f'<mergeCell ref="{_col(a)}1:{_col(b)}1"/>' for _, a, b in groups if b > a)
    nmerge = sum(1 for _, a, b in groups if b > a)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<dimension ref="A1:{_col(ncol - 1)}{last}"/>'
            '<sheetViews><sheetView workbookViewId="0"><pane xSplit="1" ySplit="2" topLeftCell="B3" '
            'activePane="bottomRight" state="frozen"/></sheetView></sheetViews>'
            f'<cols>{cols}</cols><sheetData>{"".join(out)}</sheetData>'
            f'<autoFilter ref="A2:{_col(ncol - 1)}{last}"/>'
            f'<mergeCells count="{nmerge}">{merges}</mergeCells></worksheet>'), last, ncol


def write_xlsx(path, tables, cells, reference_id):
    """The four tables as one workbook, one sheet per hash, written with zipfile only.

    Hashes are text (leading zeros kept); ids and distances are numbers. For the same tables the file is
    byte-identical on the same machine (fixed timestamps); the compressed bytes may differ between zlib versions."""
    sheets, names = [], []
    for h in HASH_ORDER:
        xml, last, ncol = _sheet_xml(h, cells, tables[h], reference_id)
        sheets.append(xml)
        names.append((HASH_NAMES[h], last, ncol))
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
              '<fonts count="3"><font><sz val="10"/><name val="Arial"/></font>'
              '<font><b/><sz val="10"/><name val="Arial"/></font>'
              '<font><sz val="10"/><name val="Consolas"/></font></fonts>'
              '<fills count="4"><fill><patternFill patternType="none"/></fill>'
              '<fill><patternFill patternType="gray125"/></fill>'
              + "".join(f'<fill><patternFill patternType="solid"><fgColor rgb="{c}"/></patternFill></fill>'
                        for c in FILLS)
              + '</fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="5">'
              '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
              '<xf numFmtId="1" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" '
              'applyAlignment="1"><alignment horizontal="center"/></xf>'
              '<xf numFmtId="49" fontId="2" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" '
              'applyAlignment="1"><alignment horizontal="center"/></xf>'
              + "".join(f'<xf numFmtId="49" fontId="1" fillId="{f}" borderId="0" xfId="0" applyFont="1" '
                        'applyFill="1" applyAlignment="1"><alignment horizontal="center" vertical="center" '
                        'wrapText="1"/></xf>' for f in (2, 3))
              + '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
              '</styleSheet>')
    workbook = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                + "".join(f'<sheet name="{n}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, (n, _, _) in enumerate(names))
                + '</sheets><definedNames>'
                + "".join(f'<definedName name="_xlnm._FilterDatabase" localSheetId="{i}" hidden="1">'
                          f"'{n}'!$A$2:${_col(nc - 1)}${last}</definedName>" for i, (n, last, nc) in enumerate(names))
                + '</definedNames></workbook>')
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rels_wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
               + "".join(f'<Relationship Id="rId{i + 1}" Type="{rel}/worksheet" Target="worksheets/sheet{i + 1}.xml"/>'
                         for i in range(len(sheets)))
               + f'<Relationship Id="rId{len(sheets) + 1}" Type="{rel}/styles" Target="styles.xml"/></Relationships>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    ct = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/>'
             f'<Override PartName="/xl/workbook.xml" ContentType="{ct}.sheet.main+xml"/>'
             + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="{ct}.worksheet+xml"/>'
                       for i in range(len(sheets)))
             + f'<Override PartName="/xl/styles.xml" ContentType="{ct}.styles+xml"/></Types>')
    parts = [("[Content_Types].xml", types), ("_rels/.rels", rels), ("xl/workbook.xml", workbook),
             ("xl/_rels/workbook.xml.rels", rels_wb), ("xl/styles.xml", styles)]
    parts += [(f"xl/worksheets/sheet{i + 1}.xml", s) for i, s in enumerate(sheets)]
    tmp = path.with_suffix(path.suffix + ".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, data in parts:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data.encode("utf-8"))
    os.replace(tmp, path)


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="Step 11c: benign transformation analysis (protocol v4.1, Analysis P2).")
    ap.add_argument("--in", dest="in_dir", required=True, help="step-3 output folder (hashes.csv, distances.csv, ...)")
    ap.add_argument("--pinned", dest="pinned_dir", required=True, help="step-3b output folder (pinned_reference.csv, ...)")
    ap.add_argument("--out", dest="out_dir", required=True, help="new output folder")
    ap.add_argument("--allow-unpinned", action="store_true",
                    help="accept inputs that ran with package versions other than the protocol pins (for tests; recorded)")
    a = ap.parse_args(argv)
    t0 = time.time()
    in_dir, pin_dir, out = (Path(p).expanduser().resolve() for p in (a.in_dir, a.pinned_dir, a.out_dir))
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"Error: {out} is not empty. Use a new output folder.")
    for src in (in_dir, pin_dir):
        if out == src or src in out.parents:
            raise SystemExit("Error: OUT must not be inside an input folder.")

    try:
        step3, sums = load_step3(in_dir, a.allow_unpinned)
        step3b, pin_sums = load_pinned(pin_dir, sums["hashes.csv"], a.allow_unpinned)
        cells, ok = read_benign_cells(in_dir / "cell_counts.csv")
        ref_id, ref = read_pinned_reference(pin_dir / "pinned_reference.csv", step3b)
        orig, copies = read_hashes(in_dir / "hashes.csv", cells)
        recorded = read_benign_distances(in_dir / "distances.csv", set(cells))
        for c in cells:
            n = sum(1 for (_, cc) in copies if cc == c)
            if n != ok[c]:
                raise IntegrityError(f"cell {c}: hashes.csv has {n} copies, cell_counts.csv says {ok[c]}.")
        expected = {(i, c, h) for (i, c) in copies for h in HASH_ORDER}
        if set(recorded) != expected:
            raise IntegrityError("distances.csv and hashes.csv do not cover the same benign copies.")
        ids = sorted(orig, key=_id_key)
        tables = build_tables(ids, cells, orig, copies, recorded, ref)
    except IntegrityError as e:
        raise SystemExit(f"Error: {e} Nothing was written.")

    missing = len(ids) * len(cells) - len(copies)
    print(f"Step 11c (benign transformation analysis): {len(ids)} originals, {len(cells)} benign cells, "
          f"{len(copies)} benign copies ({missing} missing), reference COCO {ref_id} -> {out}")

    out.mkdir(parents=True, exist_ok=True)
    outputs = []
    for h in HASH_ORDER:
        name = f"benign_transformation_analysis_{h}.csv"
        write_csv(out / name, table_fields(h, cells), tables[h])
        outputs.append(name)
    write_xlsx(out / XLSX_NAME, tables, cells, ref_id)
    outputs.append(XLSX_NAME)

    summary = {}
    for h in HASH_ORDER:
        d_o = [r[f"{c}_d_original"] for r in tables[h] for c in cells if r[f"{c}_d_original"] != ""]
        d_r = [r[f"{c}_d_reference"] for r in tables[h] for c in cells if r[f"{c}_d_reference"] != ""]
        o_r = [r["original_d_reference"] for r in tables[h]]
        summary[h] = dict(copies=len(d_o), mean_d_original=round(sum(d_o) / len(d_o), 6),
                          mean_d_reference_copies=round(sum(d_r) / len(d_r), 6),
                          mean_d_reference_originals=round(sum(o_r) / len(o_r), 6))
        print(f"  {h}: mean distance to the original {summary[h]['mean_d_original']:.3f} bits; to the reference "
              f"{summary[h]['mean_d_reference_copies']:.3f} (copies) vs {summary[h]['mean_d_reference_originals']:.3f} (originals)")

    meta = dict(
        settings=dict(script_version=SCRIPT_VERSION, in_dir=str(in_dir), pinned_dir=str(pin_dir), out_dir=str(out),
                      allow_unpinned=a.allow_unpinned, hash_order=list(HASH_ORDER)),
        created=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        script_sha256=sha256_file(Path(__file__)),
        environment=dict(python=sys.version, implementation=platform.python_implementation(),
                         platform=platform.platform(), machine=platform.machine(),
                         packages="none: Python standard library only"),
        inputs=dict(step3=dict(run_metadata_sha256=sha256_file(in_dir / "run_metadata.json"), verified_sha256=sums,
                               script_version=(step3.get("settings") or {}).get("script_version"),
                               script_sha256=step3.get("script_sha256")),
                    step3b=dict(run_metadata_sha256=sha256_file(pin_dir / "run_metadata.json"),
                                verified_sha256=pin_sums,
                                script_version=(step3b.get("settings") or {}).get("script_version"),
                                script_sha256=step3b.get("script_sha256")),
                    check="SHA-256 of each file recomputed against the record of the step that wrote it; step 3b "
                          "used the same step-3 hashes.csv; every distance to the original recomputed from the "
                          "hashes equals step 3's distances.csv",
                    reference=dict(image_id=ref_id, hashes=ref)),
        definitions=DEFINITIONS,
        counts=dict(originals=len(ids), benign_cells=len(cells), cells=cells, benign_copies=len(copies),
                    missing_copies=missing, distances_checked=len(recorded)),
        summary=summary,
        outputs_sha256={name: sha256_file(out / name) for name in outputs},
        seconds=round(time.time() - t0, 1))
    tmp = out / "run_metadata.json.part"
    tmp.write_text(json.dumps(meta, indent=2))
    os.replace(tmp, out / "run_metadata.json")
    print(f"Done: {len(outputs)} files; {meta['seconds']} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
