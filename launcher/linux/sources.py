"""Recognizes the files of the player and reads the Xbox 360 disc image.

Keep these rules in step with launcher/Sources.cs.
"""
import os
import struct
from pathlib import Path

from texts import get

TITLE_ID, MEDIA_ID = 0x4B4F07D5, 0x6EBE8410
DLC_TYPE, UPDATE_TYPE = 2, 0xB0000
MAX_FILES = 20000
SECTOR = 2048


class UserError(Exception):
    """An error with a text of texts.py, so it is shown in the chosen language."""

    def __init__(self, key, *args):
        super().__init__(key)
        self.key, self.values = key, args


def explain(error):
    return get(error.key, *error.values).strip() if isinstance(error, UserError) else str(error) or repr(error)


def inspect(path):
    """Finds everything useful in a file or folder: {"iso", "tu", "dlc": path}, and how many DLC."""
    path = Path(path)
    if path.is_file():
        if DiscImage.is_disc(path):
            check_disc(path)
            return {"iso": path}, 0
        kind = package_type(path)
        if kind == UPDATE_TYPE:
            return {"tu": path}, 0
        raise UserError("err.dlcfile") if kind == DLC_TYPE else UserError("err.unknown", path.name)
    if not path.is_dir():
        raise UserError("err.missing", path)
    folder = path.resolve()
    if os.path.ismount(folder):
        raise UserError("err.drive")

    found, dlc, has_xl, count = {}, 0, False, 0
    for parent, _, names in os.walk(folder):    # does not follow links
        for name in names:
            count += 1
            if count > MAX_FILES:
                break
            file = Path(parent, name)
            try:
                kind = package_type(file)
                if kind == DLC_TYPE:
                    dlc += 1
                    has_xl = has_xl or contains_xl(file)
                elif kind == UPDATE_TYPE:
                    found.setdefault("tu", file)
                elif kind is None and name.lower().endswith(".iso") and "iso" not in found and DiscImage.is_disc(file):
                    check_disc(file)
                    found["iso"] = file
            except (UserError, OSError):        # another game or update in the same folder
                pass
    if has_xl:
        found["dlc"] = folder
    elif dlc and not found:
        raise UserError("err.noxl", dlc)
    if not found:
        raise UserError("err.emptyfolder", folder.name)
    return found, dlc


def package_type(path):
    """Reads the header of an STFS package. Raises when it is of another game or update."""
    if not path.is_file():                      # sockets and the like would block
        return None
    with path.open("rb") as file:
        header = file.read(0x400)
    if len(header) < 0x400 or header[:4] not in (b"LIVE", b"PIRS", b"CON "):
        return None
    word = lambda at: struct.unpack_from(">I", header, at)[0]
    if word(0x360) != TITLE_ID:
        raise UserError("err.othergame", path.name)
    if word(0x344) == UPDATE_TYPE and (word(0x354) != MEDIA_ID or word(0x358) != 3):
        raise UserError("err.otherupdate")
    return word(0x344)


def contains_xl(path):
    with path.open("rb") as file:               # the file table is near the start
        return b"SW2XL_US.dll" in file.read(4 << 20)


def check_disc(path):
    with DiscImage(path) as disc:
        entry = next((f for f in disc.files if f[0].lower() == "default.xex"), None)
        if not entry:
            raise UserError("err.otheriso")
        xex = disc.read(entry[1], min(entry[2], 0x10000))
    title = media = 0
    if len(xex) > 0x18 and xex[:4] == b"XEX2":
        for i in range(struct.unpack_from(">I", xex, 0x14)[0]):
            if 0x20 + 8 * i > len(xex):
                break
            key, at = struct.unpack_from(">2I", xex, 0x18 + 8 * i)
            if key == 0x40006 and at + 16 <= len(xex):      # execution info
                media, _, _, title = struct.unpack_from(">4I", xex, at)
    if title != TITLE_ID:
        raise UserError("err.otheriso")
    if media != MEDIA_ID:
        raise UserError("err.otherregion")


class DiscImage:
    """The GDFX file system of Xbox 360 discs. files has (path, offset, size)."""

    STARTS = (0, 0xFB20, 0x20600, 0x2080000, 0xFD90000)

    @classmethod
    def find_start(cls, stream):
        for start in cls.STARTS:
            stream.seek(start + 32 * SECTOR)
            if stream.read(20) == b"MICROSOFT*XBOX*MEDIA":
                return start
        return None

    @classmethod
    def is_disc(cls, path):
        with open(path, "rb") as stream:
            return cls.find_start(stream) is not None

    def __init__(self, path):
        self.stream = open(path, "rb")
        try:
            self.size = os.fstat(self.stream.fileno()).st_size
            self.start = self.find_start(self.stream)
            if self.start is None:
                raise UserError("err.badiso")
            self.files = []
            sector, size = struct.unpack("<2I", self.read(self.start + 32 * SECTOR + 20, 8))
            self.read_folder(sector, size, "", 0)
        except BaseException:
            self.stream.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.stream.close()

    def read(self, offset, count):
        if offset + count > self.size:
            raise UserError("err.badiso")
        self.stream.seek(offset)
        return self.stream.read(count)

    def read_folder(self, sector, size, parent, depth):
        if not size:
            return
        if size > 32 << 20 or depth > 32:
            raise UserError("err.badiso")
        table = self.read(self.start + sector * SECTOR, size)
        pending, seen = [0], set()
        while pending:
            at = pending.pop() * 4
            if at + 14 > len(table) or at in seen:
                raise UserError("err.badiso")
            seen.add(at)
            left, right, first, count, flags, length = struct.unpack_from("<2H2I2B", table, at)
            raw = table[at + 14:at + 14 + length]
            name = raw.decode("cp1252", "replace")
            # A name must not leave the destination folder.
            if len(raw) < length or name in ("", ".", "..") or any(c in "/\\\0" for c in name):
                raise UserError("err.badiso")
            if flags & 0x10:
                # The console update of the disc is not part of the game.
                if depth or name != "$SystemUpdate":
                    self.read_folder(first, count, parent + name + "/", depth + 1)
            else:
                self.files.append((parent + name, self.start + first * SECTOR, count))
            pending += [n for n in (left, right) if n]

    def missing(self, folder):
        """Bytes that are not extracted yet."""
        done = lambda f: (folder / f[0]).is_file() and (folder / f[0]).stat().st_size == f[2]
        return sum(f[2] for f in self.files if not done(f))

    def extract(self, folder, canceled, progress):
        """default.xex goes last: it marks a complete extraction, so an interrupted
        one continues with the files that are missing."""
        total, done = sum(f[2] for f in self.files), 0
        for name, offset, size in sorted(self.files, key=lambda f: (f[0].lower() == "default.xex", f[1])):
            target = folder / name
            if target.is_file() and target.stat().st_size == size:
                done += size
                continue
            if offset + size > self.size:
                raise UserError("err.badiso")
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_name(target.name + ".partial")
            self.stream.seek(offset)
            with partial.open("wb") as output:
                left = size
                while left:
                    canceled()
                    data = self.stream.read(min(left, 4 << 20))
                    if not data:
                        raise UserError("err.badiso")
                    output.write(data)
                    left -= len(data)
                    done += len(data)
                    progress(done, total)
            partial.replace(target)
