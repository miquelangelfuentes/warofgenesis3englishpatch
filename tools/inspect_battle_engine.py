"""Read-only static examination of the user's owned 1.04a alpha.dll.

Identify cheat words, Korean victory/defeat labels and CANDIDATE x86 code
references. This tool does not disassemble control flow, identify a
proven 'win flag', launch the game, or modify a binary/save/process.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

OFFICIAL = "b7201ef409552f144e8362d90808fe5c061abaa4a4bbe439bf9ed72a4a28d4a8"
NATIVE = "c54f9ed9c2fc142339fab3fc20cd441908c9cfe772e03814f3e0cfebcdb5f461"
LABELS = {
    "cheat_dukja": b"dukja",
    "cheat_igo": b"igo",
    "cheat_salja": b"salja",
    "korean_victory": "승리".encode("cp949"),
    "korean_defeat": "패배".encode("cp949"),
    "korean_objective": "목표".encode("cp949"),
    "korean_conditions": "조건".encode("cp949"),
    "mciSendCommandA": b"mciSendCommandA",
}
DOCUMENTED_DISC_STATE_VA = 0x1011F2F8
MAX_DLL_SIZE = 64 * 1024 * 1024


class AlphaAuditError(ValueError):
    pass


def u16(data: bytes, at: int) -> int:
    return struct.unpack_from("<H", data, at)[0]


def u32(data: bytes, at: int) -> int:
    return struct.unpack_from("<I", data, at)[0]


def parse_pe(data: bytes) -> dict:
    if len(data) < 512 or data[:2] != b"MZ":
        raise AlphaAuditError("Not a valid PE file")
    pe = u32(data, 0x3C)
    if pe < 64 or pe + 248 >= len(data) or data[pe:pe+4] != b"PE\0\0":
        raise AlphaAuditError("Missing PE header")
    if u16(data, pe+4) != 0x14C:
        raise AlphaAuditError("Expected 32-bit x86 PE (official Part 1)")
    count = u16(data, pe+6)
    optional = pe+24
    optsize = u16(data, pe+20)
    if u16(data, optional) != 0x10B or optsize < 96 or count < 1 or count > 40:
        raise AlphaAuditError("Unsupported x86 PE layout")
    image_base = u32(data, optional+28)
    table = optional + optsize
    if table + count*40 > len(data):
        raise AlphaAuditError("Truncated PE section headers")
    sections = []
    for idx in range(count):
        at = table + idx*40
        name = data[at:at+8].split(b"\0",1)[0].decode("ascii", "replace")
        rva = u32(data,at+12)
        size = u32(data,at+16)
        raw = u32(data,at+20)
        flags = u32(data,at+36)
        if raw + size > len(data):
            raise AlphaAuditError(f"Truncated PE section {name}")
        sections.append({"name":name,"rva":rva,"raw":raw,"size":size,
                         "executable":bool(flags & 0x20000000)})
    return {"image_base":image_base,"sections":sections}


def file_to_va(offset: int, pe: dict) -> int | None:
    for sec in pe["sections"]:
        if sec["raw"] <= offset < sec["raw"]+sec["size"]:
            return pe["image_base"] + sec["rva"] + offset-sec["raw"]
    return None


def locations(data: bytes, pattern: bytes, limit: int = 40) -> list[int]:
    hits = []
    at = 0
    while len(hits) < limit:
        at = data.find(pattern, at)
        if at < 0:
            break
        hits.append(at)
        at += 1
    return hits


def inspect(data: bytes) -> dict:
    if len(data) > MAX_DLL_SIZE:
        raise AlphaAuditError("DLL unexpectedly large")
    pe = parse_pe(data)
    digest = hashlib.sha256(data).hexdigest()
    exec_sections = [s for s in pe["sections"] if s["executable"]]
    results = {}
    for key, needle in LABELS.items():
        # Case-insensitive matching for ASCII cheats; exact bytes for CP949 labels.
        lower = data.lower() if needle.isascii() else data
        found = locations(lower, needle.lower() if needle.isascii() else needle)
        entries = []
        for at in found:
            va = file_to_va(at,pe)
            refs = []
            if va is not None:
                address = struct.pack("<I",va)
                for section in exec_sections:
                    blob = data[section["raw"]:section["raw"]+section["size"]]
                    for local in locations(blob,address,12):
                        refs.append({
                            "file_offset":section["raw"]+local,
                            "va":pe["image_base"]+section["rva"]+local,
                            "interpretation":"raw address-byte match; instruction and branch unverified"
                        })
            entries.append({"file_offset":at,"va":va,"candidate_references":refs[:20]})
        results[key] = entries
    disc_references = []
    packed = struct.pack("<I",DOCUMENTED_DISC_STATE_VA)
    for section in exec_sections:
        blob=data[section["raw"]:section["raw"]+section["size"]]
        for index in locations(blob,packed,36):
            disc_references.append({"file_offset":section["raw"]+index,
                                    "va":pe["image_base"]+section["rva"]+index})
    return {
        "status":"read-only-static-alpha-candidate-analysis",
        "file_sha256":digest,
        "baseline": "official_104a" if digest==OFFICIAL else (
            "known_native_static_patch" if digest==NATIVE else "unrecognized_hash"
        ),
        "pe_image_base":hex(pe["image_base"]),
        "sections":len(pe["sections"]),
        "identified_strings":results,
        "documented_disc_index_va":hex(DOCUMENTED_DISC_STATE_VA),
        "disc_index_address_byte_references":disc_references[:36],
        "confirmed_victory_variable":None,
        "confirmed_defeat_variable":None,
        "confirmed_scene_advance_variable":None,
        "notes":[
            "Strings and raw address-byte matches do not prove instruction semantics.",
            "Mission completion can require reaching an exit, surviving turns, a boss trigger, or enemies defeated.",
            "Review genuine control flow and event conditions before any debug patch or save modification.",
            "Game original and patched DLL bytes are never written or redistributed by this audit."
        ]
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dll", type=Path, required=True,
                   help="Path to a personally owned 1.04a alpha.dll")
    p.add_argument("--output", type=Path,
                   help="New JSON report, no binary contents; refuses to overwrite")
    args = p.parse_args()
    try:
        if not args.dll.is_file() or args.dll.is_symlink():
            raise AlphaAuditError("Read-only input must be a normal existing DLL")
        if args.dll.stat().st_size > MAX_DLL_SIZE:
            raise AlphaAuditError("Input DLL unexpectedly large")
        report = inspect(args.dll.read_bytes())
        if args.output:
            if args.output.exists() or args.output.is_symlink():
                raise AlphaAuditError("Refusing to overwrite an existing report")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",
                                   encoding="utf-8")
        print(json.dumps(report,indent=2,ensure_ascii=False))
    except (AlphaAuditError,OSError,ValueError,struct.error) as exc:
        p.exit(2, f"Static battle research blocked: {exc}\n")


if __name__ == "__main__":
    main()
