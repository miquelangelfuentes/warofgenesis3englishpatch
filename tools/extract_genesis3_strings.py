from __future__ import annotations

import csv
import json
import re
import struct
from pathlib import Path

import argparse
parser = argparse.ArgumentParser(description="Extract candidate text from your installed game")
parser.add_argument("--game-directory", type=Path, required=True)
parser.add_argument("--output", type=Path, default=Path("build/extract"))
args = parser.parse_args()
ROOT = args.game_directory.resolve()
OUT = args.output.resolve()
OUT.mkdir(parents=True, exist_ok=True)


FIXED_RECORDS = {
    "Dats/Item.dat": {"record_size": 204, "min_text_len": 3},
    "Dats/Job.dat": {"record_size": 100, "min_text_len": 3},
    "Dats/Attack.dat": {"record_size": 94, "min_text_len": 4},
    "Dats/Abi.dat": {"record_size": 39, "min_text_len": 2},
}

VARIABLE_FILES = {
    "Eps/episode.eps": {"min_text_len": 4},
    "Eps/episode.elg": {"min_text_len": 4},
}


def tokenise(data: bytes) -> str:
    out: list[str] = []
    for b in data:
        if b == 0xDF:
            out.append("<SP>")
        elif b in (0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7):
            out.append(f"<P{b:02X}>")
        elif 0x20 <= b <= 0x7E:
            out.append(f"{b:02X}")
        else:
            out.append(f"{b:02X}")
    return " ".join(out)


def provisional_decode(data: bytes) -> str:
    out: list[str] = []
    decoded_chars = 0
    for b in data:
        if b == 0xDF:
            out.append(" ")
        elif 0x80 <= b <= 0xFE:
            c = 0xFF - b
            if 0x20 <= c <= 0x7E:
                out.append(chr(c))
                decoded_chars += 1
            else:
                out.append(f"<{b:02X}>")
        elif b in (0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7):
            out.append(f"<P{b:02X}>")
        elif 0x20 <= b <= 0x7E:
            out.append(f"<G{b:02X}>")
        else:
            out.append(f"<{b:02X}>")
    decoded = "".join(out).strip()
    return decoded if decoded_chars >= max(2, len(data) // 2) else ""


def hex_bytes(data: bytes) -> str:
    return " ".join(f"{b:02X}" for b in data)


def looks_like_text_run(data: bytes, min_len: int) -> bool:
    if len(data) < min_len:
        return False
    if data.count(0x00) > 0:
        return False
    if all(b < 0x20 for b in data):
        return False
    if len(set(data)) == 1 and data[0] in (0x10, 0x20, 0x5B):
        return False
    high_or_sep = sum(1 for b in data if b >= 0x80 or b == 0xDF or 0x21 <= b <= 0x7E)
    return high_or_sep / len(data) >= 0.75


def candidate_runs_in_window(data: bytes, base_offset: int, min_len: int, limit: int | None = None) -> list[dict]:
    limit = len(data) if limit is None else min(limit, len(data))
    rows: list[dict] = []
    i = 0
    while i < limit:
        while i < limit and data[i] in (0x00, 0xFF):
            i += 1
        start = i
        while i < limit and data[i] not in (0x00, 0xFF):
            i += 1
        run = data[start:i]
        pad = 0
        j = i
        while j < limit and data[j] == 0xFF:
            pad += 1
            j += 1
        if looks_like_text_run(run, min_len):
            rows.append(
                {
                    "offset": base_offset + start,
                    "record_offset": start,
                    "byte_length": len(run),
                    "available_bytes": len(run) + pad,
                    "padding_after": pad,
                    "raw_hex": hex_bytes(run),
                    "tokenized": tokenise(run),
                }
            )
        i = max(i + 1, j)
    return rows


def extract_fixed(rel: str, config: dict) -> list[dict]:
    path = ROOT / rel
    data = path.read_bytes()
    count = struct.unpack_from("<H", data, 0)[0]
    record_size = config["record_size"]
    expected_end = 2 + count * record_size
    rows: list[dict] = []
    for rec_no in range(count):
        rec_start = 2 + rec_no * record_size
        rec = data[rec_start : rec_start + record_size]
        for idx, run in enumerate(candidate_runs_in_window(rec, rec_start, config["min_text_len"])):
            rows.append(
                {
                    "source_file": rel,
                    "source_type": "fixed-record",
                    "record_number": rec_no + 1,
                    "field_id": f"run_{idx + 1:02d}",
                    "file_offset_hex": f"0x{run['offset']:X}",
                    "file_offset_dec": run["offset"],
                    "record_offset_hex": f"0x{run['record_offset']:X}",
                    "byte_length": run["byte_length"],
                    "available_bytes": run["available_bytes"],
                    "padding_after": run["padding_after"],
                    "raw_hex": run["raw_hex"],
                    "tokenized_source": run["tokenized"],
                    "decoded_source": provisional_decode(bytes.fromhex(run["raw_hex"])),
                    "english_translation": "",
                    "translated_hex": "",
                    "status": "Decoded" if provisional_decode(bytes.fromhex(run["raw_hex"])) else "Needs glyph map",
                    "notes": f"Record size {record_size}; count {count}; trailer starts at 0x{expected_end:X}.",
                }
            )
    return rows


def extract_variable(rel: str, config: dict) -> list[dict]:
    path = ROOT / rel
    data = path.read_bytes()
    rows: list[dict] = []
    # These episode files have small control headers before each padded text run.
    for idx, run in enumerate(candidate_runs_in_window(data, 0, config["min_text_len"])):
        rows.append(
            {
                "source_file": rel,
                "source_type": "variable/control-record",
                "record_number": "",
                "field_id": f"run_{idx + 1:03d}",
                "file_offset_hex": f"0x{run['offset']:X}",
                "file_offset_dec": run["offset"],
                "record_offset_hex": "",
                "byte_length": run["byte_length"],
                "available_bytes": run["available_bytes"],
                "padding_after": run["padding_after"],
                "raw_hex": run["raw_hex"],
                "tokenized_source": run["tokenized"],
                "decoded_source": provisional_decode(bytes.fromhex(run["raw_hex"])),
                "english_translation": "",
                "translated_hex": "",
                "status": "Decoded" if provisional_decode(bytes.fromhex(run["raw_hex"])) else "Needs glyph map",
                "notes": "Episode/control file; preserve nearby control bytes and padded field size.",
            }
        )
    return rows


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for rel, config in FIXED_RECORDS.items():
        rows.extend(extract_fixed(rel, config))
    for rel, config in VARIABLE_FILES.items():
        rows.extend(extract_variable(rel, config))

    headers = [
        "source_file",
        "source_type",
        "record_number",
        "field_id",
        "file_offset_hex",
        "file_offset_dec",
        "record_offset_hex",
        "byte_length",
        "available_bytes",
        "padding_after",
        "raw_hex",
        "tokenized_source",
        "decoded_source",
        "english_translation",
        "translated_hex",
        "status",
        "notes",
    ]
    csv_path = OUT / "genesis3_first_string_extract.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["source_file"]] = counts.get(row["source_file"], 0) + 1
    summary = {"rows": len(rows), "counts": counts, "csv": str(csv_path)}
    (OUT / "genesis3_first_string_extract_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
