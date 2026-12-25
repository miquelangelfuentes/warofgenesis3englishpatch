from __future__ import annotations

import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import zlib

from tools import extract_game_install as ext


def _iso_dir_record(name: bytes, lba: int, size: int, is_dir: bool) -> bytes:
    flags = 0x02 if is_dir else 0x00
    rec = bytearray()
    rec.append(0)
    rec.append(0)
    rec += struct.pack("<I", lba) + struct.pack(">I", lba)
    rec += struct.pack("<I", size) + struct.pack(">I", size)
    rec += b"\x00" * 7
    rec.append(flags)
    rec += b"\x00\x00"
    rec += struct.pack("<H", 1) + struct.pack(">H", 1)
    rec.append(len(name))
    rec += name
    if len(rec) % 2 == 1:
        rec.append(0)
    rec[0] = len(rec)
    return bytes(rec)


def _build_synthetic_iso(
    files: dict[str, bytes],
    *,
    joliet: bool = False,
    raw_mode2: bool = False,
) -> bytes:
    """Build a minimal valid ISO-9660 (or Joliet / MODE2-2352) image in memory."""
    sectors: dict[int, bytearray] = {}
    root_lba = 20
    sub_lba = 21
    next_lba = 22

    def enc(s: str) -> bytes:
        return s.encode("utf-16-be") if joliet else (s + ";1").encode("ascii")

    def enc_dir(s: str) -> bytes:
        return s.encode("utf-16-be") if joliet else s.encode("ascii")

    top_files = {}
    sub_dirs: dict[str, dict[str, bytes]] = {}
    for rel, content in files.items():
        parts = rel.split("/")
        if len(parts) == 1:
            top_files[parts[0]] = content
        else:
            sub_dirs.setdefault(parts[0], {})[parts[1]] = content

    root_rec = bytearray()
    root_rec += _iso_dir_record(b"\x00", root_lba, 2048, True)
    root_rec += _iso_dir_record(b"\x01", root_lba, 2048, True)

    for name, content in top_files.items():
        lba = next_lba
        n_sec = max(1, (len(content) + 2047) // 2048)
        for i in range(n_sec):
            buf = bytearray(2048)
            chunk = content[i * 2048: (i + 1) * 2048]
            buf[:len(chunk)] = chunk
            sectors[lba + i] = buf
        next_lba += n_sec
        root_rec += _iso_dir_record(enc(name), lba, len(content), False)

    for dname, dfiles in sub_dirs.items():
        dlba = sub_lba
        sub_lba = next_lba
        # Put sub_dir cleanly at next_lba
        dlba = next_lba
        next_lba += 1
        drec = bytearray()
        drec += _iso_dir_record(b"\x00", dlba, 2048, True)
        drec += _iso_dir_record(b"\x01", root_lba, 2048, True)
        for fname, content in dfiles.items():
            lba = next_lba
            n_sec = max(1, (len(content) + 2047) // 2048)
            for i in range(n_sec):
                buf = bytearray(2048)
                chunk = content[i * 2048: (i + 1) * 2048]
                buf[:len(chunk)] = chunk
                sectors[lba + i] = buf
            next_lba += n_sec
            drec += _iso_dir_record(enc(fname), lba, len(content), False)
        dbuf = bytearray(2048)
        dbuf[:len(drec)] = drec
        sectors[dlba] = dbuf
        root_rec += _iso_dir_record(enc_dir(dname), dlba, 2048, True)

    rbuf = bytearray(2048)
    rbuf[:len(root_rec)] = root_rec
    sectors[root_lba] = rbuf

    vd_type = 2 if joliet else 1
    vd = bytearray(2048)
    vd[0] = vd_type
    vd[1:6] = b"CD001"
    vd[6] = 1
    if joliet:
        vd[88:91] = b"%/E"
    vd_root = _iso_dir_record(b"\x00", root_lba, 2048, True)
    vd[156:156 + len(vd_root)] = vd_root
    sectors[16] = vd

    term = bytearray(2048)
    term[0] = 255
    term[1:6] = b"CD001"
    term[6] = 1
    sectors[17] = term

    out = bytearray()
    for lba in range(next_lba):
        user = bytes(sectors.get(lba, bytearray(2048)))
        if raw_mode2:
            out += b"\x00" * 24 + user + b"\x00" * (2352 - 24 - 2048)
        else:
            out += user
    return bytes(out)


def _build_synthetic_is5_cab(entries: list[tuple[str, str, bytes, bool]]) -> tuple[bytes, bytes]:
    """Build a minimal InstallShield 5.5 (data1.hdr, data1.cab) pair.

    entries: list of (dir_name, file_name, content, compress)
    """
    dirs: list[str] = []
    for d, _, _, _ in entries:
        if d not in dirs:
            dirs.append(d)

    cab = bytearray(0x200)
    ft = bytearray()
    dir_cnt = len(dirs)
    file_cnt = len(entries)
    ft_header_sz = (dir_cnt + file_cnt) * 4
    ft += b"\x00" * ft_header_sz

    dir_offs = []
    for d in dirs:
        dir_offs.append(len(ft))
        ft += d.encode("cp949") + b"\x00"

    fd_offs = []
    for d, fn, content, compress in entries:
        name_off = len(ft)
        ft += fn.encode("cp949") + b"\x00"
        data_off = len(cab)
        if compress:
            # Each InstallShield 5 chunk is an independent raw deflate block
            mid = max(1, len(content) // 2)
            def _deflate(b: bytes) -> bytes:
                c = zlib.compressobj(level=6, wbits=-15)
                return c.compress(b) + c.flush(zlib.Z_FINISH)
            c1 = _deflate(content[:mid])
            c2 = _deflate(content[mid:])
            payload = struct.pack("<H", len(c1)) + c1 + struct.pack("<H", len(c2)) + c2
            flags = ext.IS5_FLAG_COMPRESSED
        else:
            payload = content
            flags = 0
        cab += payload
        fd = bytearray(42)
        struct.pack_into("<IIHII", fd, 0, name_off, dirs.index(d), flags, len(content), len(payload))
        struct.pack_into("<I", fd, 38, data_off)
        fd_offs.append(len(ft))
        ft += fd

    for i, off in enumerate(dir_offs):
        struct.pack_into("<I", ft, i * 4, off)
    for i, off in enumerate(fd_offs):
        struct.pack_into("<I", ft, (dir_cnt + i) * 4, off)

    cab_off = 0x40
    ft_off = 0x40
    hdr = bytearray(cab_off + ft_off + len(ft))
    struct.pack_into("<IIIII", hdr, 0, ext.IS5_SIGNATURE, 0x01005201, 0, cab_off, ft_off)
    struct.pack_into("<IIIIIIII", hdr, cab_off + 0x0C, ft_off, 0, len(ft), len(ft), dir_cnt, 0, 0, file_cnt)
    hdr[cab_off + ft_off:] = ft
    return bytes(hdr), bytes(cab)


class TestExtractGameInstall(unittest.TestCase):
    def test_iso_reader_iso2048_and_mode2_joliet(self) -> None:
        files = {
            "G3CD_0.": b"",
            "Setup/Tracks.ini": b"hello-tracks\r\n",
            "Setup/data.bin": bytes(range(256)) * 12,
        }
        with tempfile.TemporaryDirectory() as tmp:
            for label, joliet, mode2 in (("iso2048", False, False), ("mode2_joliet", True, True)):
                img_path = Path(tmp) / f"{label}.bin"
                img_path.write_bytes(_build_synthetic_iso(files, joliet=joliet, raw_mode2=mode2))
                with ext.IsoImageReader(img_path) as reader:
                    got = {e.rel_path: reader.read_bytes(e) for e in reader.iter_files()}
                    self.assertEqual(got["G3CD_0"], b"")
                    self.assertEqual(got["Setup/Tracks.ini"], files["Setup/Tracks.ini"])
                    self.assertEqual(got["Setup/data.bin"], files["Setup/data.bin"])
                    out = Path(tmp) / f"out_{label}.bin"
                    entry = next(e for e in reader.iter_files() if e.rel_path == "Setup/data.bin")
                    digest = reader.extract_file(entry, out)
                    self.assertEqual(digest, hashlib.sha256(files["Setup/data.bin"]).hexdigest())
                    self.assertEqual(out.read_bytes(), files["Setup/data.bin"])

    def test_extract_is5_cab_compressed_and_raw(self) -> None:
        hdr, cab = _build_synthetic_is5_cab([
            ("", "Tracks.ini", b"-1\r\n8 7 -1\r\n", True),
            ("Font", "G3Eng.ttf", b"FONT" * 600, True),
            ("Eps", "episode.eps", b"RAWDATA1234", False),
        ])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            results = ext.extract_is5_cab(hdr, cab, out)
            self.assertEqual(len(results), 3)
            self.assertEqual((out / "Tracks.ini").read_bytes(), b"-1\r\n8 7 -1\r\n")
            self.assertEqual((out / "Font" / "G3Eng.ttf").read_bytes(), b"FONT" * 600)
            self.assertEqual((out / "Eps" / "episode.eps").read_bytes(), b"RAWDATA1234")

    def test_extract_is5_cab_rejects_traversal(self) -> None:
        hdr, cab = _build_synthetic_is5_cab([("..", "evil.txt", b"nope", False)])
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ext.ExtractError):
                ext.extract_is5_cab(hdr, cab, Path(tmp) / "out")

    def test_build_portable_install_folders_and_zip_patch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            discs = [root / f"G3Part1Disk{i}" for i in range(4)]
            for d in discs:
                d.mkdir()
            (discs[0] / "G3CD_0").write_bytes(b"")
            (discs[0] / "G3.pak").write_bytes(b"MPEG")
            (discs[0] / "Setup" / "Bgrs").mkdir(parents=True)
            (discs[0] / "Setup" / "Bgrs" / "test.bgr").write_bytes(b"BGR")
            (discs[0] / "Setup" / "alpha.dll").write_bytes(b"ALPHA_100")
            hdr, cab = _build_synthetic_is5_cab([
                ("Font", "G3Eng.ttf", b"ENG", True),
                ("", "G3Launch.exe", b"MZ", False),
            ])
            (discs[0] / "Setup" / "data1.hdr").write_bytes(hdr)
            (discs[0] / "Setup" / "data1.cab").write_bytes(cab)

            # Case variants across discs 1 & 2 with identical content -> deduped cleanly
            (discs[1] / "Bgms").mkdir()
            (discs[1] / "Bgms" / "0001.bgm").write_bytes(b"BGM1")
            (discs[2] / "BGMs").mkdir()
            (discs[2] / "BGMs" / "0001.bgm").write_bytes(b"BGM1")
            (discs[3] / "obts").mkdir()
            (discs[3] / "obts" / "0002.obt").write_bytes(b"OBT2")

            patch_zip = root / "G3104a.zip"
            with zipfile.ZipFile(patch_zip, "w") as zf:
                zf.writestr("G3104a/alpha.dll", b"ALPHA_104A")
                zf.writestr("G3104a/Btls/0000.btl", b"BTL")
                zf.writestr("G3104a/G3Update.exe", b"SKIPME")

            out = root / "installed"
            summary = ext.build_portable_install(
                discs,
                out,
                patch_104a=patch_zip,
                verify_alpha_hash=False,
                with_cdda=False,
            )
            self.assertEqual((out / "alpha.dll").read_bytes(), b"ALPHA_104A")
            self.assertEqual((out / "BGRs" / "test.bgr").read_bytes(), b"BGR")
            self.assertEqual((out / "Btls" / "0000.btl").read_bytes(), b"BTL")
            self.assertFalse((out / "G3Update.exe").exists())
            self.assertEqual((out / "Font" / "G3Eng.ttf").read_bytes(), b"ENG")
            self.assertEqual((out / "G3Part1LocalCD" / "G3CD_0").read_bytes(), b"")
            self.assertEqual((out / "G3Part1LocalCD" / "Bgms" / "0001.bgm").read_bytes(), b"BGM1")
            self.assertEqual((out / "G3Part1LocalCD" / "Obts" / "0002.obt").read_bytes(), b"OBT2")
            self.assertEqual(summary["local_cd_duplicates_removed"], 1)

    def test_build_portable_install_rejects_disc_collision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            discs = [root / f"G3Part1Disk{i}" for i in range(4)]
            for d in discs:
                d.mkdir()
            (discs[0] / "G3CD_0").write_bytes(b"")
            (discs[0] / "Setup").mkdir()
            hdr, cab = _build_synthetic_is5_cab([("", "Tracks.ini", b"T", False)])
            (discs[0] / "Setup" / "data1.hdr").write_bytes(hdr)
            (discs[0] / "Setup" / "data1.cab").write_bytes(cab)
            (discs[1] / "Snd").mkdir()
            (discs[1] / "Snd" / "a.pak").write_bytes(b"ONE")
            (discs[2] / "Snd").mkdir()
            (discs[2] / "Snd" / "a.pak").write_bytes(b"TWO")
            with self.assertRaises(ext.ExtractError):
                ext.build_portable_install(discs, root / "out", with_cdda=False)


class PortablePublishTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "installed"
        self.out.mkdir()
        self.save = self.out / "save.dat"
        self.save.write_bytes(b"old")
        self.discs = [self.root / f"Disk{i}" for i in range(4)]
        self.setup = self.discs[0] / "Setup"
        self.setup.mkdir(parents=True)
        hdr, cab = _build_synthetic_is5_cab([("", "Tracks.ini", b"T", False)])
        (self.setup / "data1.hdr").write_bytes(hdr)
        (self.setup / "data1.cab").write_bytes(cab)
        (self.setup / "alpha.dll").write_bytes(b"engine")
        (self.discs[0] / "G3CD_0").touch()
        (self.discs[0] / "G3.pak").write_bytes(b"media")
        for disc in self.discs[1:]:
            (disc / "Snd").mkdir(parents=True)
            (disc / "Snd" / "same.pak").write_bytes(b"sound")
        self.components = ["build/launcher/G3Portable.exe", "launcher/genesis3.ini.example",
                           "patch/DDrawCompat/ddraw.dll", "patch/DDrawCompat/DDrawCompat.ini"]
        for name in self.components:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"component")

    def install(self, **kwargs):
        with patch.object(ext, "OFFICIAL_ALPHA_SHA256", hashlib.sha256(b"engine").hexdigest()):
            return ext.build_portable_install(self.discs, self.out, force=True,
                                              stage_portable=True, repo_root=self.root, **kwargs)

    def test_force_preserves_previous_tree_and_stages_complete_layout(self):
        result = self.install()
        self.assertEqual((Path(result["backup"]) / "save.dat").read_bytes(), b"old")
        self.assertEqual(result["output"], str(self.out.resolve()))
        self.assertEqual(result["cdda_status"], "unavailable")
        self.assertTrue(result["portable_staged"])
        for name in ("G3Portable.exe", "genesis3.ini", "ddraw.dll", "DDrawCompat.ini",
                     "G3Part1LocalCD/G3CD_0", "G3Part1LocalCD/G3.pak", "alpha.dll"):
            self.assertTrue((self.out / name).is_file(), name)

    def test_missing_inputs_leave_existing_install_untouched(self):
        for name in self.components + ["Disk0/Setup/data1.cab", "Disk0/Setup/alpha.dll",
                                      "Disk0/G3CD_0", "Disk0/G3.pak",
                                      "Disk1/Snd/same.pak", "Disk2/Snd/same.pak", "Disk3/Snd/same.pak"]:
            with self.subTest(name=name):
                path = self.root / name
                original = path.read_bytes()
                path.unlink()
                with self.assertRaises(ext.ExtractError):
                    self.install()
                self.assertEqual(self.save.read_bytes(), b"old")
                path.write_bytes(original)

    def test_wrong_update_and_launcher_overlap_preserve_save(self):
        update = self.root / "patch104"
        update.mkdir()
        (update / "alpha.dll").write_bytes(b"wrong")
        with self.assertRaisesRegex(ext.ExtractError, "SHA-256"):
            self.install(patch_104a=update)
        with self.assertRaisesRegex(ext.ExtractError, "overlaps"):
            self.install(launcher_exe=self.save)
        self.assertEqual(self.save.read_bytes(), b"old")

    def test_interrupted_publish_rolls_back(self):
        rename = Path.rename

        def interrupt(path, target):
            if path.name == "game" and target == self.out.resolve():
                raise KeyboardInterrupt
            return rename(path, target)

        with patch.object(Path, "rename", interrupt), self.assertRaises(KeyboardInterrupt):
            self.install()
        self.assertEqual(self.save.read_bytes(), b"old")
        self.assertEqual(list(self.root.glob(".g3-stage-*")), [])


if __name__ == "__main__":
    unittest.main()
