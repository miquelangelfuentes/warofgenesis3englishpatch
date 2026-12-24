"""User-owned CD-DA track preparation and reversible Direct-WinMM staging.

No sound recordings, original disc images, or third-party DLLs are bundled.
Do not run the game during install or uninstall. These operations do not
touch CDRoot, the native English install journal, or any installed .pak file.
The external x86 Direct-WinMM winmm.dll is supplied separately by the user.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import tempfile
import wave

SCHEMA = "genesis3-cdda-local-stage-v1"
OFFICIAL_DLL = "b7201ef409552f144e8362d90808fe5c061abaa4a4bbe439bf9ed72a4a28d4a8"
PATCHED_DLL = "c54f9ed9c2fc142339fab3fc20cd441908c9cfe772e03814f3e0cfebcdb5f461"
OFFICIAL_ALPHA_SIZE = 1269760
UNIFIED_TRACK_ORDER = (8, 7, 6, 9, 10, 11, 12, 13, 14, 15, 26, 29)
# (output_track_num, source_disc_index, source_track_num, bgm_id_or_None_for_leadout)
UNIFIED_DISC_MAP = (
    (2, 2, 2, 8),
    (3, 1, 3, 7),
    (4, 1, 2, 6),
    (5, 2, 3, 9),
    (6, 3, 2, 10),
    (7, 3, 3, 11),
    (8, 1, 4, 12),
    (9, 1, 5, 13),
    (10, 1, 6, 14),
    (11, 0, 2, 15),
    (12, 3, 6, 26),
    (13, 0, 3, 29),
    (14, 1, 7, None),  # 4-second silent MCI lead-out tail
)
UNIFIED_TRACKS_INI_CONTENT = (
    "-1\r\n" + ("8 7 6 9 10 11 12 13 14 15 26 29 -1\r\n" * 5)
).encode("ascii")
AUDIO_EXT = {".wav", ".flac", ".ogg", ".mp3"}
SECTOR_BYTES = 2352


class CDAudioError(ValueError):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def is_supported_alpha(path: Path) -> bool:
    if sha256(path) in {OFFICIAL_DLL, PATCHED_DLL}:
        return True
    if path.stat().st_size != OFFICIAL_ALPHA_SIZE:
        return False
    data = path.read_bytes()
    return (
        data[:2] == b"MZ"
        and b"PE\0\0" in data[:0x200]
        and b"G3MainWnd\0" in data
        and b"Tracks.ini\0" in data
        and b"The War of Genesis III" in data
    )


def linked(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def safe_parent_chain(path: Path, root: Path) -> None:
    if path != root and root not in path.parents:
        raise CDAudioError("Staged path escapes game directory")
    p = root
    if linked(p):
        raise CDAudioError(f"Refusing linked directory or file: {p}")
    for component in path.relative_to(root).parts:
        p = p / component
        if linked(p):
            raise CDAudioError(f"Refusing linked directory or file: {p}")


def separate(game: Path, tracks: Path | None, wrapper: Path | None, state: Path) -> tuple:
    for p in (game, state, tracks, wrapper):
        if p is not None and linked(p):
            raise CDAudioError(f"Linked install path not allowed: {p}")
    game, state = game.resolve(), state.resolve()
    if not game.is_dir():
        raise CDAudioError("Game directory must exist")
    if game == state or game in state.parents or state in game.parents:
        raise CDAudioError("State directory must be external to the game")
    if tracks is not None:
        tracks = tracks.resolve()
        if not tracks.is_dir():
            raise CDAudioError("Track directory must exist")
        if game == tracks or game in tracks.parents or tracks in game.parents:
            raise CDAudioError("Audio source folder must be separate from the game")
        if tracks == state or tracks in state.parents or state in tracks.parents:
            raise CDAudioError("Audio source folder must be separate from the state")
    if wrapper is not None:
        wrapper = wrapper.resolve()
        if not wrapper.is_file() or game in wrapper.parents or state in wrapper.parents:
            raise CDAudioError("Wrapper must be an external regular DLL")
    return game, tracks, wrapper, state


def verify_pe32_winmm(wrapper: Path) -> dict:
    if linked(wrapper) or not wrapper.is_file() or wrapper.name.casefold() != "winmm.dll":
        raise CDAudioError("Provide an x86 winmm.dll obtained separately from its upstream source")
    with wrapper.open("rb") as f:
        header = f.read(64)
        if len(header) != 64 or header[:2] != b"MZ":
            raise CDAudioError("Wrapper is not a PE DLL")
        offset = struct.unpack_from("<I", header, 0x3C)[0]
        if not 64 <= offset <= 1024 * 1024:
            raise CDAudioError("Invalid DLL PE header offset")
        f.seek(offset)
        pe = f.read(26)
    if len(pe) != 26 or pe[:4] != b"PE\0\0":
        raise CDAudioError("Invalid PE signature")
    machine = struct.unpack_from("<H", pe, 4)[0]
    characteristic = struct.unpack_from("<H", pe, 22)[0]
    optional_magic = struct.unpack_from("<H", pe, 24)[0]
    if machine != 0x14C or optional_magic != 0x10B or not characteristic & 0x2000:
        raise CDAudioError("Game is 32-bit: provide an x86 (not x64) winmm.dll")
    return {"sha256": sha256(wrapper), "architecture": "x86 PE32 DLL"}


def scan_tracks(folder: Path) -> list[dict]:
    if linked(folder) or not folder.is_dir():
        raise CDAudioError("Track folder is missing or linked")
    tracks = {}
    for item in folder.iterdir():
        if linked(item):
            raise CDAudioError(f"Linked audio source not accepted: {item}")
        if not item.is_file():
            continue
        match = re.fullmatch(r"Track([0-9]{2})\.(wav|flac|ogg|mp3)", item.name, re.I)
        if not match:
            continue
        number = int(match.group(1))
        if number < 2 or number > 99 or number in tracks:
            raise CDAudioError(f"Invalid or duplicate CD track number: {item.name}")
        size = item.stat().st_size
        if size < 32:
            raise CDAudioError(f"Truncated or empty audio track: {item.name}")
        with item.open("rb") as f:
            signature = f.read(12)
        ext = item.suffix.lower()
        ok = (
            ext == ".wav" and signature[:4] == b"RIFF" and signature[8:12] == b"WAVE"
            or ext == ".flac" and signature[:4] == b"fLaC"
            or ext == ".ogg" and signature[:4] == b"OggS"
            or ext == ".mp3" and (signature[:3] == b"ID3" or signature[:2] == b"\xff\xfb"
                                  or signature[:2] == b"\xff\xf3" or signature[:2] == b"\xff\xf2")
        )
        if not ok:
            raise CDAudioError(f"Audio file magic does not match extension: {item.name}")
        tracks[number] = {"number": number, "name": f"Track{number:02}{ext}",
                          "source": item, "sha256": sha256(item), "size": size}
    if 2 not in tracks:
        raise CDAudioError(
            "No Track02 found. Inspect the original mixed-mode disc track numbering first."
        )
    if len(tracks) > 98:
        raise CDAudioError("Excessive track count")
    return [tracks[n] for n in sorted(tracks)]


def time_sector(value: str) -> int:
    parts = value.split(":")
    if len(parts) != 3 or any(not s.isdigit() for s in parts):
        raise CDAudioError(f"Invalid CUE position: {value}")
    minute, second, frame = map(int, parts)
    if second >= 60 or frame >= 75:
        raise CDAudioError(f"Invalid CUE MSF: {value}")
    return (minute * 60 + second) * 75 + frame


def cue_filename(cue: Path, name: str) -> Path:
    normalized = name.replace("\\", "/")
    if (not normalized or normalized.startswith("/") or ":" in normalized
            or any(v in ("", ".", "..") for v in normalized.split("/"))):
        raise CDAudioError(f"Unsafe CUE file reference: {name!r}")
    file = cue.parent
    for part in normalized.split("/"):
        file = file / part
        if linked(file):
            raise CDAudioError(f"Linked CUE image path is not allowed: {name}")
    if not file.is_file():
        raise CDAudioError(f"CUE image source is missing: {name}")
    if file.suffix.lower() != ".bin":
        raise CDAudioError(f"Only raw 2352-byte BINARY .bin sources supported: {name}")
    return file


def cue_plan(cue: Path) -> list[dict]:
    if linked(cue) or not cue.is_file() or cue.suffix.lower() != ".cue":
        raise CDAudioError("Expected a regular .cue file")
    raw = cue.read_bytes()
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = raw.decode("cp949")
    current_file = None
    current_track = None
    tracks = []
    for line_number, raw_line in enumerate(content.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.upper().startswith(("REM ", "TITLE ", "PERFORMER ", "SONGWRITER ", "CATALOG ", "FLAGS ", "ISRC ", "PREGAP ", "POSTGAP ")):
            continue
        file_match = re.fullmatch(r'FILE\s+(?:"([^"]+)"|(\S+))\s+BINARY', line, re.I)
        if file_match:
            current_file = cue_filename(cue, file_match.group(1) or file_match.group(2))
            current_track = None
            continue
        track_match = re.fullmatch(r"TRACK\s+(\d{1,2})\s+(\S+)", line, re.I)
        if track_match:
            if current_file is None:
                raise CDAudioError("TRACK before FILE in CUE")
            number = int(track_match.group(1))
            if number < 1 or number > 99 or (tracks and number <= tracks[-1]["number"]):
                raise CDAudioError("CUE track numbers must increase without duplicates")
            current_track = {"number": number, "type": track_match.group(2).upper(),
                             "image": current_file, "index00": None, "index01": None}
            tracks.append(current_track)
            continue
        index_match = re.fullmatch(r"INDEX\s+(00|01)\s+(\d+:\d{2}:\d{2})", line, re.I)
        if index_match and current_track:
            key = "index" + index_match.group(1)
            if current_track[key] is not None:
                raise CDAudioError("Duplicate track index")
            current_track[key] = time_sector(index_match.group(2))
            continue
        raise CDAudioError(f"Unsupported CUE entry at line {line_number}: {line[:70]}")
    if not tracks or any(t["index01"] is None for t in tracks):
        raise CDAudioError("CUE has missing INDEX 01 positions")
    images = {}
    for track in tracks:
        image = track["image"]
        if image not in images:
            length = image.stat().st_size
            if length % SECTOR_BYTES:
                raise CDAudioError(f"Raw BIN is not divisible into 2352-byte sectors: {image.name}")
            images[image] = length // SECTOR_BYTES
        if not 0 <= track["index01"] < images[image]:
            raise CDAudioError("CUE track starts beyond its BIN")
        if track["index00"] is not None and track["index00"] > track["index01"]:
            raise CDAudioError("INDEX 00 must not follow INDEX 01")
    plan = []
    for i, t in enumerate(tracks):
        if t["type"] != "AUDIO":
            continue
        if t["number"] < 2:
            raise CDAudioError("Unexpected audio track 01: confirm CUE track ordering")
        end = images[t["image"]]
        for following in tracks[i+1:]:
            if following["image"] == t["image"]:
                end = following["index00"] if following["index00"] is not None else following["index01"]
                break
        start = t["index01"]
        if end <= start or end > images[t["image"]]:
            raise CDAudioError(f"CUE audio track {t['number']:02} has invalid sector range")
        plan.append({"number": t["number"], "image": t["image"],
                     "start_sector": start, "end_sector": end,
                     "pcm_bytes": (end-start) * SECTOR_BYTES,
                     "name": f"Track{t['number']:02}.wav"})
    if not plan or plan[0]["number"] != 2:
        raise CDAudioError("CUE must identify playable audio Track02")
    if [p["number"] for p in plan] != list(range(2, plan[-1]["number"]+1)):
        raise CDAudioError("CUE audio tracks must be contiguous starting at Track02")
    return plan


def extract_cue(cue: Path, output: Path) -> dict:
    plan = cue_plan(cue)
    if output.exists() or linked(output):
        raise CDAudioError("Refusing to overwrite existing private audio extraction folder")
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=".genesis-cdda-extract-", dir=output.parent))
    try:
        report = []
        for t in plan:
            destination = temp / t["name"]
            with t["image"].open("rb") as source, wave.open(str(destination), "wb") as writer:
                writer.setnchannels(2)
                writer.setsampwidth(2)
                writer.setframerate(44100)
                source.seek(t["start_sector"] * SECTOR_BYTES)
                remaining = t["pcm_bytes"]
                while remaining:
                    chunk = source.read(min(1024*1024, remaining))
                    if not chunk:
                        raise CDAudioError(f"Truncated audio BIN while reading Track{t['number']:02}")
                    writer.writeframesraw(chunk)
                    remaining -= len(chunk)
            report.append({"track": t["number"], "filename": t["name"],
                           "bytes": destination.stat().st_size, "sha256": sha256(destination)})
        (temp / "audio-extraction-manifest.json").write_text(json.dumps({
            "kind": "private-user-owned-raw-cd-audio",
            "cue_sha256": sha256(cue),
            "tracks": report,
            "note": "Private, copyrighted audio. Never commit or distribute."
        }, indent=2) + "\n", encoding="utf-8")
        if output.exists():
            raise CDAudioError("Output directory appeared while extracting")
        temp.rename(output)
        return {"status": "extracted", "tracks": len(report), "output": str(output),
                "private_audio_do_not_upload": True}
    finally:
        if temp.exists():
            shutil.rmtree(temp)


def merge_discs(disc_dirs: dict[int, Path], output: Path) -> dict:
    """Merge the 12 unique CD-DA tracks + silent lead-out from Discs 0..3 into Track02..Track14."""
    if linked(output) or output.exists():
        raise CDAudioError("Refusing to overwrite existing unified audio folder")
    scanned: dict[int, dict[int, dict]] = {}
    for disc in (0, 1, 2, 3):
        folder = disc_dirs.get(disc)
        if folder is None or linked(folder) or not folder.is_dir():
            raise CDAudioError(f"Missing or linked Disc {disc} audio directory")
        tracks = scan_tracks(folder)
        scanned[disc] = {t["number"]: t for t in tracks}
    for out_num, src_disc, src_num, _ in UNIFIED_DISC_MAP:
        if src_num not in scanned[src_disc]:
            raise CDAudioError(
                f"Disc {src_disc} is missing required source Track{src_num:02} for unified Track{out_num:02}"
            )

    output.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=".genesis-cdda-merge-", dir=output.parent))
    try:
        report = []
        for out_num, src_disc, src_num, bgm_id in UNIFIED_DISC_MAP:
            entry = scanned[src_disc][src_num]
            ext = Path(entry["name"]).suffix.lower()
            out_name = f"Track{out_num:02}{ext}"
            dst = temp / out_name
            atomic_copy(entry["source"], dst, entry["sha256"])
            report.append({
                "output_track": out_num,
                "filename": out_name,
                "source_disc": src_disc,
                "source_track": src_num,
                "bgm_id": bgm_id,
                "bytes": entry["size"],
                "sha256": entry["sha256"],
            })
        (temp / "audio-merge-manifest.json").write_text(
            json.dumps({
                "kind": "private-user-owned-unified-cd-audio",
                "bgm_ids": list(UNIFIED_TRACK_ORDER),
                "tracks": report,
                "note": "Private, copyrighted audio. Never commit or distribute.",
            }, indent=2) + "\n",
            encoding="utf-8",
        )
        if output.exists():
            raise CDAudioError("Output directory appeared while merging")
        temp.rename(output)
        return {
            "status": "merged",
            "tracks": len(report),
            "bgm_ids": list(UNIFIED_TRACK_ORDER),
            "output": str(output),
            "private_audio_do_not_upload": True,
        }
    finally:
        if temp.exists():
            shutil.rmtree(temp)


def atomic_copy(src: Path, dst: Path, expected_sha: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".genesis-cdda-", dir=dst.parent)
    os.close(fd)
    tmp = Path(name)
    try:
        shutil.copy2(src, tmp)
        if sha256(tmp) != expected_sha:
            raise CDAudioError(f"Source track changed during copy: {src.name}")
        if dst.exists() or linked(dst):
            raise CDAudioError(f"Refusing to overwrite: {dst.name}")
        os.replace(tmp, dst)
    finally:
        if tmp.exists():
            tmp.unlink()


def write_state(state: Path, data: dict) -> None:
    state.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".genesis-cdda-state-", dir=state)
    os.close(fd)
    tmp = Path(name)
    try:
        tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, state / "manifest.json")
    finally:
        if tmp.exists():
            tmp.unlink()


def read_state(game: Path, state: Path) -> dict:
    if linked(state) or not state.is_dir():
        raise CDAudioError("No regular CD-DA state directory")
    if game == state or game in state.parents or state in game.parents:
        raise CDAudioError("Unsafe CD audio state path")
    file = state / "manifest.json"
    if linked(file) or not file.is_file():
        raise CDAudioError("Missing CD audio install journal")
    data = json.loads(file.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA or data.get("game") != str(game):
        raise CDAudioError("Invalid CD audio state or target game mismatch")
    if data.get("phase") not in ("installing", "installed", "uninstalling"):
        raise CDAudioError("Unknown CD audio journal phase")
    files = data.get("files")
    if not isinstance(files, list) or len(files) < 2:
        raise CDAudioError("CD audio state has no verified track files")
    seen = set()
    for row in files:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str):
            raise CDAudioError("Invalid audio state record")
        name = row["name"]
        if name != "winmm.dll" and not re.fullmatch(r"Music/Track\d{2}\.(wav|flac|ogg|mp3)", name):
            raise CDAudioError("Invalid or unsafe installed audio file path")
        if name.casefold() in seen or not re.fullmatch(r"[0-9a-f]{64}", str(row.get("sha256"))):
            raise CDAudioError("Duplicate or invalid installed audio digest")
        seen.add(name.casefold())
        if row.get("bytes", 0) <= 0 or not isinstance(row.get("bytes"), int):
            raise CDAudioError("Invalid audio file size in state")
        safe_parent_chain(game / Path(*name.split("/")), game)
    if "winmm.dll" not in seen:
        raise CDAudioError("Missing wrapper entry in state")
    if not isinstance(data.get("created_music_folder"), bool):
        raise CDAudioError("State is missing folder ownership information")
    tracks_ini = data.get("tracks_ini")
    if tracks_ini is not None:
        if not isinstance(tracks_ini, dict):
            raise CDAudioError("Invalid tracks_ini record in state")
        for key in ("original_sha256", "installed_sha256"):
            if not re.fullmatch(r"[0-9a-f]{64}", str(tracks_ini.get(key))):
                raise CDAudioError(f"Invalid tracks_ini {key} in state")
        for key in ("original_bytes", "installed_bytes"):
            if not isinstance(tracks_ini.get(key), int) or tracks_ini.get(key, 0) <= 0:
                raise CDAudioError(f"Invalid tracks_ini {key} in state")
        safe_parent_chain(game / "Tracks.ini", game)
    return data


def install(
    game: Path, tracks_dir: Path, wrapper: Path, state: Path,
    *, unified_tracks_ini: bool = False,
) -> dict:
    game, tracks_dir, wrapper, state = separate(game, tracks_dir, wrapper, state)
    if state.exists() or linked(state):
        raise CDAudioError("An audio state already exists: verify or uninstall instead")
    for required in ("alpha.dll", "G3Launch.exe"):
        path = game / required
        safe_parent_chain(path, game)
        if not path.is_file():
            raise CDAudioError(f"Expected installed game file: {required}")
    if not is_supported_alpha(game / "alpha.dll"):
        raise CDAudioError("Unsupported game alpha.dll; audio test supports 1.04a only")
    info = verify_pe32_winmm(wrapper)
    tracks = scan_tracks(tracks_dir)
    tracks_ini_record = None
    tracks_ini_path = game / "Tracks.ini"
    if unified_tracks_ini:
        if not set(range(2, 15)).issubset({t["number"] for t in tracks}):
            raise CDAudioError("Unified Tracks.ini requires Track02 through Track14")
        safe_parent_chain(tracks_ini_path, game)
        if not tracks_ini_path.is_file():
            raise CDAudioError("Expected existing Tracks.ini for unified multi-disc audio")
        tracks_ini_record = {
            "original_sha256": sha256(tracks_ini_path),
            "original_bytes": tracks_ini_path.stat().st_size,
            "installed_sha256": hashlib.sha256(UNIFIED_TRACKS_INI_CONTENT).hexdigest(),
            "installed_bytes": len(UNIFIED_TRACKS_INI_CONTENT),
        }
    names = ["winmm.dll"] + [f"Music/{r['name']}" for r in tracks]
    for label in names:
        path = game / Path(*label.split("/"))
        safe_parent_chain(path, game)
        if path.exists() or linked(path):
            raise CDAudioError(f"Existing file conflicts with audio stage: {label}")
    music_dir = game / "Music"
    created_music_folder = not music_dir.exists()
    if music_dir.exists() and not music_dir.is_dir():
        raise CDAudioError("Music is not an ordinary directory")
    if music_dir.is_dir():
        expected_numbers = {record["number"] for record in tracks}
        for existing in music_dir.iterdir():
            if linked(existing):
                raise CDAudioError("Linked content in Music directory is not allowed")
            match = re.fullmatch(r"Track([0-9]{2})\.(?:wav|flac|ogg|mp3)", existing.name, re.I)
            if match and int(match.group(1)) in expected_numbers:
                raise CDAudioError(
                    f"A different audio file already owns Track{int(match.group(1)):02}; refusing overlap"
                )
    manifest = {
        "schema": SCHEMA, "phase": "installing", "game": str(game),
        "created_music_folder": created_music_folder,
        "files": [{"name": "winmm.dll", "sha256": info["sha256"], "bytes": wrapper.stat().st_size}]
        + [{"name": f"Music/{t['name']}", "sha256": t["sha256"], "bytes": t["size"]}
           for t in tracks],
        "origin": "User-owned CD audio and separately obtained x86 Direct-WinMM",
        "warning": "Private game music must not be committed or redistributed"
    }
    if tracks_ini_record is not None:
        manifest["tracks_ini"] = tracks_ini_record
    state.parent.mkdir(parents=True, exist_ok=True)
    state.mkdir()
    try:
        write_state(state, manifest)
        if tracks_ini_record is not None:
            backup_path = state / "Tracks.ini.bak"
            atomic_copy(tracks_ini_path, backup_path, tracks_ini_record["original_sha256"])
            fd, tmp_name = tempfile.mkstemp(prefix=".genesis-tracks-", dir=game)
            os.close(fd)
            tmp_tracks = Path(tmp_name)
            try:
                tmp_tracks.write_bytes(UNIFIED_TRACKS_INI_CONTENT)
                os.replace(tmp_tracks, tracks_ini_path)
            finally:
                if tmp_tracks.exists():
                    tmp_tracks.unlink()
        atomic_copy(wrapper, game / "winmm.dll", info["sha256"])
        for track in tracks:
            dst = game / "Music" / track["name"]
            atomic_copy(track["source"], dst, track["sha256"])
        manifest["phase"] = "installed"
        write_state(state, manifest)
        return verify(game, state)
    except Exception as exc:
        try:
            uninstall(game, state)
        except Exception as rollback:
            raise CDAudioError(
                f"Audio install failed ({exc}), rollback incomplete ({rollback}). "
                f"Preserve {state} and inspect before retrying."
            ) from exc
        raise CDAudioError(f"Audio installation failed; staged files rolled back: {exc}") from exc


def verify(game: Path, state: Path) -> dict:
    game, _, _, state = separate(game, None, None, state)
    record = read_state(game, state)
    if record["phase"] != "installed":
        raise CDAudioError("Audio installation incomplete; uninstall to recover")
    for row in record["files"]:
        path = game / Path(*row["name"].split("/"))
        safe_parent_chain(path, game)
        if not path.is_file() or path.stat().st_size != row["bytes"] or sha256(path) != row["sha256"]:
            raise CDAudioError(f"Changed, missing or corrupted staged audio file: {row['name']}")
    tracks_ini = record.get("tracks_ini")
    if tracks_ini is not None:
        tpath = game / "Tracks.ini"
        bpath = state / "Tracks.ini.bak"
        safe_parent_chain(tpath, game)
        if (not tpath.is_file() or tpath.stat().st_size != tracks_ini["installed_bytes"]
                or sha256(tpath) != tracks_ini["installed_sha256"]):
            raise CDAudioError("Changed, missing or corrupted unified Tracks.ini")
        if (linked(bpath) or not bpath.is_file() or bpath.stat().st_size != tracks_ini["original_bytes"]
                or sha256(bpath) != tracks_ini["original_sha256"]):
            raise CDAudioError("Changed, missing or corrupted Tracks.ini backup")
    return {
        "status": "audio-stage-verified", "tracks": len(record["files"]) - 1,
        "wrapper_architecture": "x86", "files_verified": len(record["files"]),
        "unified_tracks_ini": tracks_ini is not None,
        "game": str(game), "audio_playback_in_game_confirmed": False
    }


def uninstall(game: Path, state: Path) -> dict:
    game, _, _, state = separate(game, None, None, state)
    record = read_state(game, state)
    tracks_ini = record.get("tracks_ini")
    allowed_state_files = {"manifest.json", "Tracks.ini.bak"} if tracks_ini is not None else {"manifest.json"}
    actual_state_files = {p.name for p in state.iterdir()}
    if not actual_state_files.issubset(allowed_state_files) or "manifest.json" not in actual_state_files:
        raise CDAudioError("Unexpected content in state directory; refuse cleanup")
    for row in record["files"]:
        path = game / Path(*row["name"].split("/"))
        safe_parent_chain(path, game)
        if path.exists():
            if not path.is_file() or path.stat().st_size != row["bytes"] or sha256(path) != row["sha256"]:
                raise CDAudioError(f"Refusing to delete edited audio file: {row['name']}")
        elif record["phase"] == "installed":
            raise CDAudioError(f"Installed CD audio file missing: {row['name']}")
    if tracks_ini is not None:
        bpath = state / "Tracks.ini.bak"
        tpath = game / "Tracks.ini"
        safe_parent_chain(tpath, game)
        if linked(bpath) or not bpath.is_file() or sha256(bpath) != tracks_ini["original_sha256"]:
            raise CDAudioError("Missing or corrupted Tracks.ini backup")
        valid_hashes = {tracks_ini["installed_sha256"]}
        if record["phase"] != "installed":
            valid_hashes.add(tracks_ini["original_sha256"])
        if not tpath.is_file() or sha256(tpath) not in valid_hashes:
            raise CDAudioError("Refusing to overwrite edited Tracks.ini")
    record["phase"] = "uninstalling"
    write_state(state, record)
    if tracks_ini is not None:
        bpath = state / "Tracks.ini.bak"
        tpath = game / "Tracks.ini"
        fd, tmp_name = tempfile.mkstemp(prefix=".genesis-tracks-restore-", dir=game)
        os.close(fd)
        tmp_restore = Path(tmp_name)
        try:
            shutil.copy2(bpath, tmp_restore)
            if sha256(tmp_restore) != tracks_ini["original_sha256"]:
                raise CDAudioError("Tracks.ini restore hash mismatch")
            os.replace(tmp_restore, tpath)
        finally:
            if tmp_restore.exists():
                tmp_restore.unlink()
        bpath.unlink()
    for row in reversed(record["files"]):
        path = game / Path(*row["name"].split("/"))
        if path.exists():
            path.unlink()
    if record["created_music_folder"]:
        music = game / "Music"
        if music.is_dir() and not any(music.iterdir()):
            music.rmdir()
    (state / "manifest.json").unlink()
    state.rmdir()
    return {"status": "audio-stage-uninstalled", "game": str(game),
            "files_removed": len(record["files"])}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    plan = sub.add_parser("cue-plan", help="Inspect Red Book track sectors in local raw BIN/CUE")
    plan.add_argument("--cue", required=True, type=Path)
    extract = sub.add_parser("extract-cue", help="Extract owned CD-DA AUDIO sectors into private WAV tracks")
    extract.add_argument("--cue", required=True, type=Path)
    extract.add_argument("--output", required=True, type=Path)
    scan = sub.add_parser("inspect", help="Audit local audio track file names and formats")
    scan.add_argument("--tracks", required=True, type=Path)
    merge = sub.add_parser("merge-discs", help="Merge unique CD-DA tracks from Discs 0..3 into unified Track02..Track14")
    merge.add_argument("--disc0", required=True, type=Path)
    merge.add_argument("--disc1", required=True, type=Path)
    merge.add_argument("--disc2", required=True, type=Path)
    merge.add_argument("--disc3", required=True, type=Path)
    merge.add_argument("--output", required=True, type=Path)
    add = sub.add_parser("install", help="Opt-in reversible x86 winmm wrapper and owned tracks")
    add.add_argument("--game", required=True, type=Path)
    add.add_argument("--tracks", required=True, type=Path)
    add.add_argument("--wrapper", required=True, type=Path)
    add.add_argument("--state", required=True, type=Path)
    add.add_argument(
        "--unified-tracks-ini", action="store_true",
        help="Back up and update Tracks.ini to the unified 12-track layout (requires Track02..Track14)",
    )
    for name in ("verify", "uninstall"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--game", required=True, type=Path)
        cmd.add_argument("--state", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.action == "cue-plan":
            tracks = cue_plan(args.cue)
            result = {"status": "cue-audited", "audio_tracks": [
                {k: v for k, v in row.items() if k != "image"} for row in tracks],
                "private_audio": True}
        elif args.action == "extract-cue":
            result = extract_cue(args.cue, args.output)
        elif args.action == "inspect":
            result = {"status": "owned-audio-tracks-audited",
                      "tracks": [{k: v for k, v in t.items() if k != "source"}
                                 for t in scan_tracks(args.tracks)]}
        elif args.action == "merge-discs":
            result = merge_discs({
                0: args.disc0, 1: args.disc1, 2: args.disc2, 3: args.disc3,
            }, args.output)
        elif args.action == "install":
            result = install(
                args.game, args.tracks, args.wrapper, args.state,
                unified_tracks_ini=args.unified_tracks_ini,
            )
        elif args.action == "verify":
            result = verify(args.game, args.state)
        else:
            result = uninstall(args.game, args.state)
    except (CDAudioError, OSError, ValueError, wave.Error) as exc:
        parser.exit(2, f"CD audio stage failed: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
