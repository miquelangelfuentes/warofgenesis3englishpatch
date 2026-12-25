"""Zero-setup.exe installer/extractor for The War of Genesis III: Part 1 (Korean v1.04a).

Extracts the base game directly from a user's four original discs
(.BIN/.CUE, .ISO, or extracted G3Part1Disk0..3 folders) plus the official
G3104a patch (folder, .zip, or ZIP-SFX .exe) without running 16-bit Setup.exe,
touching the Windows registry, requiring admin privileges, or calling external tools.

Also optionally extracts and merges all four discs' CD-DA audio tracks into
Music/Track02.wav..Track14.wav with a unified Tracks.ini, and stages
G3Portable.exe + genesis3.ini + DDrawCompat.

Does not bundle or redistribute any copyrighted game files, audio, or patches.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import struct
import sys
import tempfile
from typing import Iterator
from uuid import uuid4
import zipfile
import zlib

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import native_cd_audio  # type: ignore[import-not-found]
else:
    from . import native_cd_audio

IS5_SIGNATURE = 0x28635349
ISO_SECTOR_SIZE = 2048
RAW_SECTOR_SIZE = 2352
IS5_FLAG_COMPRESSED = 0x0004
OFFICIAL_ALPHA_SHA256 = native_cd_audio.OFFICIAL_DLL

SETUP_ASSET_DIRS = {
    "bgrs": "BGRs",
    "btls": "Btls",
    "chars": "Chars",
    "chps": "Chps",
    "dats": "Dats",
    "flds": "Flds",
    "obss": "Obss",
    "obts": "Obts",
    "snd": "Snd",
}
SETUP_TOP_FILES = {"alpha.dll", "g3_icon.ico"}

PATCH_ASSET_DIRS = {
    "btls": "Btls",
    "chars": "Chars",
    "chps": "Chps",
    "dats": "Dats",
    "flds": "Flds",
    "obss": "Obss",
}

DISC0_STAGE_FILES = {"g3cd_0": "G3CD_0", "g3.pak": "G3.pak"}
DISC_N_STAGE_DIRS = {
    "bgms": "Bgms",
    "obts": "Obts",
    "snd": "Snd",
}


class ExtractError(ValueError):
    """Raised when disc images, archives, or patch inputs are invalid or unsafe."""


@dataclass(frozen=True)
class DiscEntry:
    rel_path: str
    size: int
    extent_lba: int = 0
    src_path: Path | None = None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_rel_path(raw: str) -> tuple[str, ...]:
    norm = raw.replace("\\", "/")
    if not norm or norm.startswith("/") or ":" in norm or "\x00" in norm:
        raise ExtractError(f"Unsafe relative path: {raw!r}")
    parts = tuple(p for p in norm.split("/") if p != "")
    if not parts or any(p in (".", "..") for p in parts):
        raise ExtractError(f"Unsafe relative path components: {raw!r}")
    return parts


def safe_dest(root: Path, parts: tuple[str, ...]) -> Path:
    root_res = root.resolve()
    dest = root_res.joinpath(*parts)
    if dest != root_res and root_res not in dest.parents:
        raise ExtractError(f"Extracted path escapes output directory: {'/'.join(parts)}")
    return dest


class IsoImageReader:
    """Minimal pure-Python ISO-9660 reader supporting ISO-2048 and raw 2352-byte BINs."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._fp = path.open("rb")
        try:
            self.sector_size, self.user_offset = self._detect_layout()
            self.root_lba, self.root_size, self.joliet = self._read_volume_descriptors()
        except BaseException:
            self._fp.close()
            raise

    def close(self) -> None:
        self._fp.close()

    def __enter__(self) -> IsoImageReader:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _detect_layout(self) -> tuple[int, int]:
        candidates = (
            (ISO_SECTOR_SIZE, 0),
            (RAW_SECTOR_SIZE, 16),
            (RAW_SECTOR_SIZE, 24),
        )
        for sec_sz, user_off in candidates:
            self._fp.seek(16 * sec_sz + user_off)
            head = self._fp.read(6)
            if len(head) == 6 and head[1:6] == b"CD001":
                return sec_sz, user_off
        raise ExtractError(f"No ISO-9660 CD001 volume descriptor found in {self.path.name}")

    def _read_sector(self, lba: int) -> bytes:
        self._fp.seek(lba * self.sector_size + self.user_offset)
        data = self._fp.read(ISO_SECTOR_SIZE)
        if len(data) != ISO_SECTOR_SIZE:
            raise ExtractError(f"Truncated image {self.path.name} at LBA {lba}")
        return data

    def _read_extent(self, lba: int, size: int) -> bytes:
        if size == 0:
            return b""
        n_sectors = (size + ISO_SECTOR_SIZE - 1) // ISO_SECTOR_SIZE
        out = bytearray()
        for i in range(n_sectors):
            out.extend(self._read_sector(lba + i))
        return bytes(out[:size])

    def _read_volume_descriptors(self) -> tuple[int, int, bool]:
        pvd_root: tuple[int, int] | None = None
        svd_root: tuple[int, int] | None = None
        lba = 16
        while lba < 64:
            sec = self._read_sector(lba)
            vd_type = sec[0]
            if sec[1:6] != b"CD001":
                break
            if vd_type == 255:
                break
            if vd_type == 1:
                lba_val = struct.unpack_from("<I", sec, 156 + 2)[0]
                sz_val = struct.unpack_from("<I", sec, 156 + 10)[0]
                pvd_root = (lba_val, sz_val)
            elif vd_type == 2:
                esc = sec[88:120]
                if any(seq in esc for seq in (b"%/@", b"%/C", b"%/E")):
                    lba_val = struct.unpack_from("<I", sec, 156 + 2)[0]
                    sz_val = struct.unpack_from("<I", sec, 156 + 10)[0]
                    svd_root = (lba_val, sz_val)
            lba += 1
        if svd_root is not None:
            return svd_root[0], svd_root[1], True
        if pvd_root is not None:
            return pvd_root[0], pvd_root[1], False
        raise ExtractError(f"No primary or Joliet volume descriptor in {self.path.name}")

    def _decode_name(self, raw: bytes) -> str:
        if self.joliet:
            if len(raw) % 2 == 1:
                raw = raw[:-1]
            name = raw.decode("utf-16-be", errors="replace")
        else:
            name = raw.decode("cp949", errors="replace")
        if ";" in name:
            name = name.split(";", 1)[0]
        if name.endswith(".") and name not in (".", ".."):
            name = name[:-1]
        return name

    def _walk_dir(self, lba: int, size: int, prefix: tuple[str, ...]) -> Iterator[DiscEntry]:
        data = self._read_extent(lba, size)
        pos = 0
        total = len(data)
        while pos < total:
            rec_len = data[pos]
            if rec_len == 0:
                next_sec = ((pos // ISO_SECTOR_SIZE) + 1) * ISO_SECTOR_SIZE
                if next_sec <= pos:
                    break
                pos = next_sec
                continue
            if rec_len < 34 or pos + rec_len > total:
                raise ExtractError(f"Malformed ISO directory record in {self.path.name}")
            child_lba = struct.unpack_from("<I", data, pos + 2)[0]
            child_sz = struct.unpack_from("<I", data, pos + 10)[0]
            flags = data[pos + 25]
            name_len = data[pos + 32]
            raw_name = data[pos + 33: pos + 33 + name_len]
            pos += rec_len

            if raw_name in (b"\x00", b"\x01"):
                continue
            name = self._decode_name(raw_name)
            parts = validate_rel_path(name)
            if len(parts) != 1:
                raise ExtractError(f"Invalid ISO entry name: {name!r}")
            child_prefix = prefix + parts
            if flags & 0x02:
                yield from self._walk_dir(child_lba, child_sz, child_prefix)
            else:
                yield DiscEntry(
                    rel_path="/".join(child_prefix),
                    size=child_sz,
                    extent_lba=child_lba,
                )

    def iter_files(self) -> Iterator[DiscEntry]:
        yield from self._walk_dir(self.root_lba, self.root_size, ())

    def read_bytes(self, entry: DiscEntry) -> bytes:
        return self._read_extent(entry.extent_lba, entry.size)

    def extract_file(self, entry: DiscEntry, dest: Path) -> str:
        dest.parent.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256()
        remaining = entry.size
        lba = entry.extent_lba
        with dest.open("wb") as out:
            while remaining > 0:
                chunk = self._read_sector(lba)
                take = min(ISO_SECTOR_SIZE, remaining)
                piece = chunk[:take]
                out.write(piece)
                h.update(piece)
                remaining -= take
                lba += 1
        return h.hexdigest()


class FolderDiscReader:
    """Adapter presenting an extracted disc folder with the same interface as IsoImageReader."""

    def __init__(self, root: Path) -> None:
        if not root.is_dir():
            raise ExtractError(f"Disc folder not found: {root}")
        self.root = root

    def close(self) -> None:
        pass

    def __enter__(self) -> FolderDiscReader:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def iter_files(self) -> Iterator[DiscEntry]:
        for path in sorted(self.root.rglob("*")):
            if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
                raise ExtractError(f"Refusing symlink/junction in disc folder: {path}")
            if not path.is_file():
                continue
            rel = path.relative_to(self.root).as_posix()
            validate_rel_path(rel)
            yield DiscEntry(rel_path=rel, size=path.stat().st_size, src_path=path)

    def read_bytes(self, entry: DiscEntry) -> bytes:
        assert entry.src_path is not None
        return entry.src_path.read_bytes()

    def extract_file(self, entry: DiscEntry, dest: Path) -> str:
        assert entry.src_path is not None
        dest.parent.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256()
        with entry.src_path.open("rb") as src, dest.open("wb") as out:
            while chunk := src.read(1024 * 1024):
                out.write(chunk)
                h.update(chunk)
        return h.hexdigest()


def open_disc_source(path: Path) -> IsoImageReader | FolderDiscReader:
    if path.is_dir():
        return FolderDiscReader(path)
    if path.is_file() and path.suffix.lower() in (".bin", ".iso"):
        return IsoImageReader(path)
    raise ExtractError(f"Unsupported disc source: {path}")


def _resolve_cue_image(cue_path: Path) -> Path:
    text = cue_path.read_bytes().decode("utf-8-sig", errors="replace")
    m = re.search(r'^\s*FILE\s+(?:"([^"]+)"|(\S+))\s+BINARY\s*$', text, re.I | re.M)
    if not m:
        raise ExtractError(f"No BINARY FILE entry found in {cue_path.name}")
    ref = m.group(1) or m.group(2)
    return native_cd_audio.cue_filename(cue_path, ref)


def discover_four_discs(discs_dir: Path) -> tuple[list[Path], list[Path] | None]:
    if not discs_dir.is_dir():
        raise ExtractError(f"Discs directory not found: {discs_dir}")
    entries = {p.name.casefold(): p for p in discs_dir.iterdir()}

    # 1. GENESIS3_0..3.CUE
    cue_candidates = [entries.get(f"genesis3_{i}.cue") for i in range(4)]
    if all(p is not None and p.is_file() for p in cue_candidates):
        cues = [p for p in cue_candidates if p is not None]
        bins = [_resolve_cue_image(c) for c in cues]
        return bins, cues

    # 2. GENESIS3_0..3.BIN or .ISO
    for prefix, ext in (("genesis3_", ".bin"), ("genesis3_", ".iso")):
        cands = [entries.get(f"{prefix}{i}{ext}") for i in range(4)]
        if all(p is not None and p.is_file() for p in cands):
            return [p for p in cands if p is not None], None

    # 3. G3Part1Disk0..3 or Disk0..3 folders
    for prefix in ("g3part1disk", "disk"):
        cands = [entries.get(f"{prefix}{i}") for i in range(4)]
        if all(p is not None and p.is_dir() for p in cands):
            return [p for p in cands if p is not None], None

    raise ExtractError(
        f"Could not find 4 Genesis III discs in {discs_dir}. "
        "Expected GENESIS3_0..3.CUE/.BIN/.ISO or G3Part1Disk0..3."
    )


def resolve_explicit_discs(paths: list[Path]) -> tuple[list[Path], list[Path] | None]:
    if len(paths) != 4:
        raise ExtractError("Exactly 4 disc inputs are required")
    bins: list[Path] = []
    cues: list[Path] = []
    all_cues = True
    for p in paths:
        if p.is_file() and p.suffix.lower() == ".cue":
            cues.append(p)
            bins.append(_resolve_cue_image(p))
        else:
            all_cues = False
            bins.append(p)
    return bins, (cues if all_cues else None)


def _read_cstr_cp949(buf: bytes, offset: int) -> str:
    end = buf.find(b"\x00", offset)
    if end < 0:
        raise ExtractError("Unterminated string in InstallShield 5 header")
    return buf[offset:end].decode("cp949", errors="replace")


def _is5_inflate_chunks(cab_data: bytes, offset: int, cmp_sz: int) -> bytes:
    pos = offset
    end = offset + cmp_sz
    if end > len(cab_data):
        raise ExtractError("InstallShield 5 compressed data exceeds cabinet size")
    out = bytearray()
    while pos < end:
        if pos + 2 > end:
            raise ExtractError("Truncated InstallShield 5 deflate chunk header")
        blk_len = struct.unpack_from("<H", cab_data, pos)[0]
        pos += 2
        if blk_len == 0:
            break
        if pos + blk_len > end:
            raise ExtractError("Truncated InstallShield 5 deflate chunk payload")
        out.extend(zlib.decompress(cab_data[pos: pos + blk_len], -15))
        pos += blk_len
    return bytes(out)


def extract_is5_cab(
    hdr_bytes: bytes,
    cab_bytes: bytes,
    output_dir: Path,
) -> list[dict]:
    """Extract all files from an InstallShield 5.5 data1.hdr + data1.cab pair."""
    if len(hdr_bytes) < 0x30:
        raise ExtractError("InstallShield 5 header is too short")
    sig, _ver, _vol_info, cab_off, _cab_sz = struct.unpack_from("<IIIII", hdr_bytes, 0)
    if sig != IS5_SIGNATURE:
        raise ExtractError(f"Unsupported InstallShield signature: 0x{sig:08x}")
    if cab_off + 0x30 > len(hdr_bytes):
        raise ExtractError("Invalid InstallShield 5 cabinet descriptor offset")

    ft_off, _, _, _, dir_cnt, _, _, file_cnt = struct.unpack_from("<IIIIIIII", hdr_bytes, cab_off + 0x0C)
    ft_base = cab_off + ft_off
    if ft_base + (dir_cnt + file_cnt) * 4 > len(hdr_bytes):
        raise ExtractError("Invalid InstallShield 5 file table bounds")

    dir_names: list[tuple[str, ...]] = []
    for i in range(dir_cnt):
        rel = struct.unpack_from("<I", hdr_bytes, ft_base + i * 4)[0]
        raw_dir = _read_cstr_cp949(hdr_bytes, ft_base + rel)
        dir_names.append(() if raw_dir == "" else validate_rel_path(raw_dir))

    extracted: list[dict] = []
    for i in range(file_cnt):
        rel = struct.unpack_from("<I", hdr_bytes, ft_base + (dir_cnt + i) * 4)[0]
        p = ft_base + rel
        if p + 42 > len(hdr_bytes):
            raise ExtractError(f"Truncated InstallShield 5 file descriptor {i}")
        name_off, dir_idx, flags, exp_sz, cmp_sz = struct.unpack_from("<IIHII", hdr_bytes, p)
        data_off = struct.unpack_from("<I", hdr_bytes, p + 38)[0]
        if dir_idx >= dir_cnt:
            raise ExtractError(f"Invalid directory index {dir_idx} in IS5 descriptor {i}")
        fname = _read_cstr_cp949(hdr_bytes, ft_base + name_off)
        fname_parts = validate_rel_path(fname)
        rel_parts = dir_names[dir_idx] + fname_parts

        if flags & IS5_FLAG_COMPRESSED:
            raw = _is5_inflate_chunks(cab_bytes, data_off, cmp_sz)
        else:
            if data_off + exp_sz > len(cab_bytes):
                raise ExtractError(f"Uncompressed IS5 file exceeds cab bounds: {fname}")
            raw = cab_bytes[data_off: data_off + exp_sz]
        if len(raw) != exp_sz:
            raise ExtractError(f"IS5 extracted size mismatch for {fname}: got {len(raw)} expected {exp_sz}")

        dest = safe_dest(output_dir, rel_parts)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        extracted.append({
            "path": "/".join(rel_parts),
            "size": len(raw),
            "sha256": sha256_bytes(raw),
        })
    return extracted


def _apply_patch_104a(patch_source: Path, output_dir: Path) -> int:
    count = 0
    if patch_source.is_dir():
        for src in sorted(patch_source.rglob("*")):
            if not src.is_file():
                continue
            rel = src.relative_to(patch_source)
            parts = validate_rel_path(rel.as_posix())
            if len(parts) == 1:
                if parts[0].casefold() == "alpha.dll":
                    dest = safe_dest(output_dir, ("alpha.dll",))
                else:
                    continue
            else:
                top_cf = parts[0].casefold()
                if top_cf not in PATCH_ASSET_DIRS:
                    continue
                norm_parts = (PATCH_ASSET_DIRS[top_cf],) + parts[1:]
                dest = safe_dest(output_dir, norm_parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            count += 1
    elif patch_source.is_file() and zipfile.is_zipfile(patch_source):
        with zipfile.ZipFile(patch_source, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                parts = validate_rel_path(info.filename)
                # Strip single leading wrapper folder if present (e.g. G3104a/alpha.dll)
                if len(parts) >= 2 and parts[0].casefold() not in PATCH_ASSET_DIRS and parts[0].casefold() != "alpha.dll":
                    if parts[1].casefold() == "alpha.dll" or parts[1].casefold() in PATCH_ASSET_DIRS:
                        parts = parts[1:]
                if len(parts) == 1:
                    if parts[0].casefold() == "alpha.dll":
                        dest = safe_dest(output_dir, ("alpha.dll",))
                    else:
                        continue
                else:
                    top_cf = parts[0].casefold()
                    if top_cf not in PATCH_ASSET_DIRS:
                        continue
                    norm_parts = (PATCH_ASSET_DIRS[top_cf],) + parts[1:]
                    dest = safe_dest(output_dir, norm_parts)
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src_f, dest.open("wb") as out_f:
                    shutil.copyfileobj(src_f, out_f)
                count += 1
    else:
        raise ExtractError(f"Unsupported G3104a patch source (expected folder or zip/SFX): {patch_source}")
    return count


def _normalize_setup_parts(parts: tuple[str, ...]) -> tuple[str, ...] | None:
    if len(parts) < 2 or parts[0].casefold() != "setup":
        return None
    inner = parts[1:]
    if len(inner) == 1:
        low = inner[0].casefold()
        if low in SETUP_TOP_FILES:
            return ("alpha.dll",) if low == "alpha.dll" else ("g3_icon.ico",)
        return None
    top_cf = inner[0].casefold()
    if top_cf in SETUP_ASSET_DIRS:
        return (SETUP_ASSET_DIRS[top_cf],) + inner[1:]
    return None


def _normalize_stage_parts(disc_index: int, parts: tuple[str, ...]) -> tuple[str, ...] | None:
    if disc_index == 0:
        if len(parts) == 1:
            return DISC0_STAGE_FILES.get(parts[0].casefold()) and (DISC0_STAGE_FILES[parts[0].casefold()],)
        return None
    if len(parts) >= 2:
        top_cf = parts[0].casefold()
        if top_cf in DISC_N_STAGE_DIRS:
            return (DISC_N_STAGE_DIRS[top_cf],) + parts[1:]
    return None


def _check_no_overlap(output: Path, inputs: list[Path]) -> None:
    out_res = output.resolve()
    for src in inputs:
        src_res = src.resolve()
        if out_res == src_res or out_res in src_res.parents or src_res in out_res.parents:
            raise ExtractError(f"Output directory overlaps input source: {src}")


def build_portable_install(
    disc_sources: list[Path],
    output_dir: Path,
    *,
    cue_paths: list[Path] | None = None,
    patch_104a: Path | None = None,
    verify_alpha_hash: bool = True,
    with_cdda: bool = True,
    stage_portable: bool = False,
    launcher_exe: Path | None = None,
    repo_root: Path | None = None,
    force: bool = False,
) -> dict:
    if len(disc_sources) != 4:
        raise ExtractError("Exactly 4 disc sources are required")
    if stage_portable and len({path.resolve() for path in disc_sources}) != 4:
        raise ExtractError("Portable staging requires four distinct disc sources")
    root = repo_root or Path(__file__).resolve().parent.parent
    inputs = list(disc_sources) + ([patch_104a] if patch_104a else []) + (cue_paths or [])
    components = {}
    if stage_portable:
        components = {
            "G3Portable.exe": launcher_exe or root / "build/launcher/G3Portable.exe",
            "genesis3.ini": root / "launcher/genesis3.ini.example",
            "ddraw.dll": root / "patch/DDrawCompat/ddraw.dll",
            "DDrawCompat.ini": root / "patch/DDrawCompat/DDrawCompat.ini",
        }
        inputs.extend(components.values())
    _check_no_overlap(output_dir, inputs)
    if output_dir.is_symlink() or (hasattr(output_dir, "is_junction") and output_dir.is_junction()):
        raise ExtractError("Output must not be a link or junction")
    output_dir = output_dir.resolve()
    if output_dir == output_dir.parent or output_dir in (Path.cwd(), *Path.cwd().parents):
        raise ExtractError("Cannot replace a filesystem root or the current working tree")
    if output_dir.exists() and not output_dir.is_dir():
        raise ExtractError(f"Output is not a directory: {output_dir}")
    if output_dir.exists() and any(output_dir.iterdir()) and not force:
        raise ExtractError(f"Output directory already exists and is not empty: {output_dir}")
    for src in components.values():
        if not src.is_file() or not src.stat().st_size:
            raise ExtractError(f"Missing or empty portable component: {src}")

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    # Only the disposable staging tree is ever recursively removed.
    with tempfile.TemporaryDirectory(prefix=".g3-stage-", dir=output_dir.parent) as tmp:
        staged = Path(tmp) / "game"
        staged.mkdir()
        result = _extract_into(disc_sources, staged, cue_paths, patch_104a,
                               verify_alpha_hash, with_cdda, components)
        result["output"] = str(output_dir)
        result["backup"] = _publish(staged, output_dir, force)
        return result


def _publish(staged: Path, output: Path, force: bool) -> str | None:
    backup = None
    if output.exists():
        if not force:
            output.rmdir()  # Fails safely if another process added files.
        else:
            # Keep the backup outside TemporaryDirectory even if rollback fails.
            backup = output.with_name(f"{output.name}.backup-{uuid4().hex[:12]}")
            if backup.exists():
                raise ExtractError(f"Backup already exists: {backup}")
            output.rename(backup)
    try:
        staged.rename(output)
    except BaseException:
        if backup is not None:
            try:
                backup.rename(output)
            except OSError as exc:
                raise ExtractError(f"Restore previous installation manually from {backup}") from exc
        raise
    return str(backup) if backup else None


def _extract_into(disc_sources: list[Path], output_dir: Path, cue_paths: list[Path] | None,
                  patch_104a: Path | None, verify_alpha_hash: bool, with_cdda: bool,
                  components: dict[str, Path]) -> dict:
    contributing_discs = set()
    setup_loose_count = 0
    cab_files: list[dict] = []
    local_cd_dir = output_dir / "G3Part1LocalCD"
    staged_hashes: dict[str, tuple[str, int]] = {}
    dedup_count = 0

    for disc_idx, disc_path in enumerate(disc_sources):
        with open_disc_source(disc_path) as reader:
            hdr_entry: DiscEntry | None = None
            cab_entry: DiscEntry | None = None

            for entry in reader.iter_files():
                parts = validate_rel_path(entry.rel_path)

                if disc_idx == 0:
                    if len(parts) == 2 and parts[0].casefold() == "setup":
                        nm = parts[1].casefold()
                        if nm == "data1.hdr":
                            hdr_entry = entry
                            continue
                        if nm == "data1.cab":
                            cab_entry = entry
                            continue
                    setup_dest_parts = _normalize_setup_parts(parts)
                    if setup_dest_parts is not None:
                        dest = safe_dest(output_dir, setup_dest_parts)
                        reader.extract_file(entry, dest)
                        setup_loose_count += 1

                stage_parts = _normalize_stage_parts(disc_idx, parts)
                if stage_parts is not None:
                    if entry.size > 0:
                        contributing_discs.add(disc_idx)
                    key = PurePosixPath(*stage_parts).as_posix().casefold()
                    dest = safe_dest(local_cd_dir, stage_parts)
                    if key in staged_hashes:
                        raw_hash = sha256_bytes(reader.read_bytes(entry))
                        prev_hash, prev_disc = staged_hashes[key]
                        if raw_hash != prev_hash:
                            raise ExtractError(
                                f"Conflicting file across discs {prev_disc} and {disc_idx}: "
                                f"{'/'.join(stage_parts)}"
                            )
                        dedup_count += 1
                    else:
                        digest = reader.extract_file(entry, dest)
                        staged_hashes[key] = (digest, disc_idx)

            if disc_idx == 0:
                if hdr_entry is None or cab_entry is None:
                    raise ExtractError("Disc 0 is missing Setup/data1.hdr or Setup/data1.cab")
                hdr_bytes = reader.read_bytes(hdr_entry)
                cab_bytes = reader.read_bytes(cab_entry)
                cab_files = extract_is5_cab(hdr_bytes, cab_bytes, output_dir)

    patch_count = 0
    if patch_104a is not None:
        patch_count = _apply_patch_104a(patch_104a, output_dir)

    alpha_path = output_dir / "alpha.dll"
    alpha_sha = sha256_file(alpha_path) if alpha_path.is_file() else None
    if (patch_104a is not None or components) and verify_alpha_hash:
        if alpha_sha != OFFICIAL_ALPHA_SHA256:
            raise ExtractError(
                f"Patched alpha.dll SHA-256 mismatch: got {alpha_sha}, "
                f"expected official v1.04a {OFFICIAL_ALPHA_SHA256}"
            )

    cdda_tracks = 0
    if with_cdda and cue_paths is not None and len(cue_paths) == 4:
        with tempfile.TemporaryDirectory(prefix="g3-cdda-build-") as tmp_root_s:
            tmp_root = Path(tmp_root_s)
            disc_dirs: dict[int, Path] = {}
            for i, cue in enumerate(cue_paths):
                out_d = tmp_root / f"disc{i}"
                native_cd_audio.extract_cue(cue, out_d)
                disc_dirs[i] = out_d
            merged_dir = tmp_root / "merged"
            merge_info = native_cd_audio.merge_discs(disc_dirs, merged_dir)
            cdda_tracks = int(merge_info["tracks"])
            music_dir = output_dir / "Music"
            music_dir.mkdir(parents=True, exist_ok=True)
            for item in sorted(merged_dir.iterdir()):
                if item.is_file() and item.suffix.lower() in native_cd_audio.AUDIO_EXT:
                    shutil.copy2(item, music_dir / item.name)
            (output_dir / "Tracks.ini").write_bytes(native_cd_audio.UNIFIED_TRACKS_INI_CONTENT)

    if components:
        if not alpha_path.is_file() or not alpha_path.stat().st_size:
            raise ExtractError("Missing or empty alpha.dll")
        if not (local_cd_dir / "G3CD_0").is_file():
            raise ExtractError("Missing Disc 0 marker G3CD_0")
        media = local_cd_dir / "G3.pak"
        if not media.is_file() or not media.stat().st_size:
            raise ExtractError("Missing or empty Disc 0 G3.pak")
        for idx in range(1, 4):
            if idx not in contributing_discs:
                raise ExtractError(f"Disc {idx} supplied no usable Bgms, Obts or Snd files")
        for name, src in components.items():
            shutil.copy2(src, output_dir / name)

    return {
        "status": "ok",
        "output": str(output_dir.resolve()),
        "setup_loose_files": setup_loose_count,
        "cab_files": len(cab_files),
        "patch_files_applied": patch_count,
        "alpha_sha256": alpha_sha,
        "local_cd_files": len(staged_hashes),
        "local_cd_duplicates_removed": dedup_count,
        "cdda_tracks": cdda_tracks,
        "portable_staged": bool(components),
        "cdda_status": "extracted" if cdda_tracks else ("disabled" if not with_cdda else "unavailable"),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    src_group = parser.add_mutually_exclusive_group(required=True)
    src_group.add_argument(
        "--discs-dir",
        type=Path,
        help="Folder containing GENESIS3_0..3.CUE/.BIN/.ISO or G3Part1Disk0..3",
    )
    src_group.add_argument(
        "--disc0",
        type=Path,
        help="Explicit Disc 0 source (.cue, .bin, .iso, or folder); use with --disc1..3",
    )
    parser.add_argument("--disc1", type=Path)
    parser.add_argument("--disc2", type=Path)
    parser.add_argument("--disc3", type=Path)
    parser.add_argument("--patch-104a", type=Path, help="Official G3104a folder, .zip, or ZIP-SFX .exe")
    parser.add_argument("--output", type=Path, required=True, help="Target install directory")
    parser.add_argument("--no-cdda", action="store_true", help="Skip extracting/merging CD-DA WAV tracks")
    parser.add_argument("--stage-portable", action="store_true", help="Copy G3Portable.exe, genesis3.ini, and DDrawCompat")
    parser.add_argument("--launcher-exe", type=Path, help="Override path to G3Portable.exe")
    parser.add_argument("--force", action="store_true", help="Replace output after validation and retain the previous folder as a sibling backup")
    args = parser.parse_args(argv)

    try:
        if args.discs_dir is not None:
            disc_sources, cue_paths = discover_four_discs(args.discs_dir)
        else:
            if not (args.disc1 and args.disc2 and args.disc3):
                parser.error("--disc0 requires --disc1, --disc2, and --disc3")
            disc_sources, cue_paths = resolve_explicit_discs(
                [args.disc0, args.disc1, args.disc2, args.disc3]
            )
        summary = build_portable_install(
            disc_sources,
            args.output,
            cue_paths=cue_paths,
            patch_104a=args.patch_104a,
            with_cdda=not args.no_cdda,
            stage_portable=args.stage_portable,
            launcher_exe=args.launcher_exe,
            force=args.force,
        )
    except (ExtractError, native_cd_audio.CDAudioError, OSError, zipfile.BadZipFile, zlib.error) as exc:
        parser.exit(2, f"Extraction failed: {exc}\n")

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
