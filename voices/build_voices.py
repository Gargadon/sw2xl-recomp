#!/usr/bin/env python3
"""Puts the Japanese voices and movies in your own copy of the game.

Usage: python voices/build_voices.py [--from GAME] [--texts original|es] [--voices ja|en] [--if-needed]
  --from GAME       folder or ISO of Sengoku Musou 2 with Moushouden (Japan, Xbox 360).
                    Needed once: what is used of it is copied to voices-ja
  --texts original  English texts: builds userdata-ja, with its own saves (default)
  --texts es        Spanish texts: changes userdata-es, which keeps its saves
  --voices en       goes back to the English voices (only changes userdata-es)
  --if-needed       do nothing when it is already done

userdata, the base game and the Japanese game are only read. Nothing of the games is in
this repository. Needs Python 3.
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "translation"), str(ROOT / "launcher" / "linux")]
from build_translation import MODULE_BASE, REDIRECTS, SECTOR, read_module, write_module  # noqa: E402
from sources import DiscImage, UserError, explain  # noqa: E402

ASSETS = ROOT / "voices-ja"
BASE = ROOT.parent / "Samurai Warriors 2 (USA, Europe)/data/linkdata/LINKDATA_BNS_NA.IDX"
TITLE_ID, MEDIA_ID = 0x4B4F07D5, 0x29484048     # of the Japanese disc

# Folder of the Japanese game: (file there, name in voices-ja, size)
FILES = [("data/linkdata/LINKDATA_ANS.LNK", "sw2xl_ja/LINKDATA_ANS.LNK", 392837120),
         ("data/linkdata/VO_DATXL.BIN", "sw2xl_ja/vo_datXL.bin", 114118656),
         ("data/linkdata/LINK_SEBANK.HDX", "sw2xl_ja/LINK_SEBANK.HDX", 225280),
         ("data/linkdata/LINK_SEBANK.BDX", "sw2xl_ja/LINK_SEBANK.BDX", 16009216)]
MOVIES = [n for n in range(101) if n != 77]
# Three movies are longer in the Japanese game. In 81 the rest comes after the last
# subtitle. 86 has 554 more pictures before the subtitles that start at 802, which must
# wait: {block of its subtitles: (first picture to move, pictures)}.
LONGER = {3206: (802, 554)}
OTHER_SCENE = 83                                # another scene there: the one of the subtitles stays
# Where each list of lines is: (block of the Japanese archive, block of the XL archive, lines)
LISTS = {"ans": (354, 359, 7551), "xl": (355, 360, 2320)}
# Line of each phrase of the game. From 10000 it is one of the XL file.
PHRASES, JAPANESE_PHRASES, PHRASE_COUNT = 0x31B58, 0x3A3E0, 9871
PATHS = {0x971C: (b"game:\\data\\linkdata\\LINKDATA_ANS_NA.LNK", b"dlcp:\\data\\sw2xl_ja\\LINKDATA_ANS.LNK"),
         0x9744: (b"dlcp:\\data\\sw2xl_us\\vo_datXL.bin", b"dlcp:\\data\\sw2xl_ja\\vo_datXL.bin"),
         0x471F0: (b"\\data\\sw2xl_us\\", b"\\data\\sw2xl_ja\\"),
         0x62C2C: (b"game:\\data\\movie\\MEV%02u.wmv", b"dlcp:\\data\\mv_ja\\MEV%02u.wmv"),
         0x62C4C: (b"dlcp:\\data\\movie_us\\MEV%02u.wmv", b"dlcp:\\data\\mv_ja\\MEV%02u.wmv")}

# The stories before the battles. The English scripts say one line less in some of them:
# (first line, second line, line of the script that says both).
INTROS = range(2946, 3128)
JOINED = [(793, 794, 794), (997, 998, 997), (1159, 1160, 1159), (1175, 1176, 1175), (1180, 1181, 1180),
          (1240, 1241, 1240), (1245, 1246, 1245), (1304, 1305, 1304), (1312, 1313, 1312)]
OTHER_VOICE = {2987: {885: 886}}                # there the Japanese game says another line
FIRST_NARRATION = 948                           # phrase of the voice 0 of those scripts
SCRIPT = 0x4000                                 # more than what a script takes


class Failure(Exception):
    pass


# -- The Japanese game ------------------------------------------------------------------

class JapaneseGame:
    """Its files, from a folder or from an ISO."""

    def __init__(self, path):
        path, self.disc = Path(path), None
        if path.is_file():
            self.disc = DiscImage(path)
            self.files = {name.lower(): (offset, size) for name, offset, size in self.disc.files}
        elif path.is_dir():
            root = path if (path / "default.xex").is_file() else path.parent
            self.files = {str(p.relative_to(root)).replace("\\", "/").lower(): p
                          for p in [root / "default.xex", *(root / "data").rglob("*")] if p.is_file()}
        else:
            raise Failure(f"Not found: {path}")
        head = self.read("default.xex", 0, 0x10000) if "default.xex" in self.files else b""
        found = None
        if head[:4] == b"XEX2":
            for i in range(struct.unpack_from(">I", head, 0x14)[0]):
                key, at = struct.unpack_from(">2I", head, 0x18 + 8 * i)
                if key == 0x40006:
                    media, _, _, title = struct.unpack_from(">4I", head, at)
                    found = title, media
        if found != (TITLE_ID, MEDIA_ID):
            raise Failure("That is not Sengoku Musou 2 with Moushouden (Japan, Xbox 360).")
        for name, _, size in FILES:
            if self.size(name) != size:
                raise Failure(f"The Japanese game is incomplete or damaged: {name}")
        missing = [n for n in MOVIES if not self.size(self.movie(n))]
        if missing:
            raise Failure(f"The Japanese game is incomplete or damaged: {self.movie(missing[0])}")

    @staticmethod
    def movie(number):
        return f"data/movie/MEV{number:02}.wmv"

    def size(self, name):
        entry = self.files.get(name.lower())
        return 0 if entry is None else entry[1] if self.disc else entry.stat().st_size

    def open(self, name):
        """A file at the start of the data."""
        entry = self.files.get(name.lower())
        if entry is None:
            raise Failure(f"The Japanese game is incomplete or damaged: {name}")
        if not self.disc:
            return entry.open("rb")
        stream = open(self.disc.stream.name, "rb")
        stream.seek(entry[0])
        return stream

    def read(self, name, at=0, count=None):
        count = self.size(name) - at if count is None else min(count, self.size(name) - at)
        with self.open(name) as stream:
            stream.seek(at, 1)
            data = stream.read(count)
        if len(data) != count:
            raise Failure(f"The Japanese game is incomplete or damaged: {name}")
        return data


def join(first, second):
    """Two lines as one. Each packet of 2048 bytes says where its first sound is, so they
    only have to go one after the other, with the table of times that follows the sound."""
    size = lambda line: struct.unpack_from("<I", line, 0x38)[0]
    sound = [line[0x3C:0x3C + size(line)] for line in (first, second)]
    times = []
    for line, data in zip((first, second), sound):
        table = line[0x3C + len(data):]
        count = len(data) // SECTOR
        if len(data) % SECTOR or table[:4] != b"seek" or struct.unpack_from("<2I", table, 8) != (1, count):
            raise Failure("The lines of the Japanese game are not the expected ones.")
        times.append(struct.unpack_from(f"<{count}I", table, 16))
    length = math.ceil(seconds(first) * 48000 / 512) * 512
    times = [*times[0], *(length + t for t in times[1])]
    data = b"".join(sound)
    end = b"seek" + struct.pack(f"<{3 + len(times)}I", 8 + 4 * len(times), 1, len(times), *times)
    head = bytearray(first[:0x3C])
    struct.pack_into("<I", head, 0x38, len(data))
    struct.pack_into("<I", head, 4, len(head) + len(data) + len(end) - 8)
    return bytes(head) + data + end


def seconds(line):
    return struct.unpack_from("<I", line, 0x38)[0] / struct.unpack_from("<I", line, 0x20)[0]


def read_list(data, lines):
    if len(data) < 8 or struct.unpack_from(">I", data)[0] != lines or len(data) < 8 + 20 * lines:
        raise Failure("The lists of voices of the Japanese game are not the expected ones.")
    return [list(struct.unpack_from(">5I", data, 8 + 20 * i)) for i in range(lines)]


def import_game(path):
    game = JapaneseGame(path)
    index = game.read("data/linkdata/LINKDATA_BNS.IDX")
    if index[:4] != b"SM4L":
        raise Failure("The Japanese game is incomplete or damaged: LINKDATA_BNS.IDX")
    lists = {}
    for name, (block, _, lines) in LISTS.items():
        start, _, size, _ = struct.unpack_from(">4I", index, 16 + 16 * block)
        data = game.read("data/linkdata/LINKDATA_BNS.LNK", start * SECTOR, size)
        lists[name] = data[:8], read_list(data, lines), data[8 + 20 * lines:]
    try:
        image = read_module(game.read("default.xex"))
    except (ValueError, StopIteration, struct.error):
        raise Failure("The program of the Japanese game could not be read.")
    phrases = image[JAPANESE_PHRASES:JAPANESE_PHRASES + 2 * PHRASE_COUNT]
    if len(phrases) != 2 * PHRASE_COUNT or not all(
            v < (LISTS["xl"][2] + 10000 if v >= 10000 else LISTS["ans"][2]) for v in
            struct.unpack(f">{PHRASE_COUNT}h", phrases)):
        raise Failure("The phrases of the Japanese game are not the expected ones.")

    copies = [(name, ASSETS / copy) for name, copy, _ in FILES]
    copies += [(game.movie(n), ASSETS / f"mv_ja/MEV{n:02}.wmv") for n in MOVIES]
    total = sum(game.size(name) for name, _ in copies)
    kept = sum(p.stat().st_size for _, p in copies if p.is_file())
    ASSETS.mkdir(exist_ok=True)
    if shutil.disk_usage(ASSETS).free < total - kept + (1 << 30):
        raise Failure(f"Not enough space: {(total - kept >> 30) + 2} GB are needed.")
    (ASSETS / "ready.json").unlink(missing_ok=True)     # until everything is copied
    done = shown = 0
    for name, copy in copies:
        copy.parent.mkdir(exist_ok=True)
        size, partial = game.size(name), copy.with_name(copy.name + ".partial")
        if copy.is_file() and copy.stat().st_size == size and not name.endswith("ANS.LNK"):
            done += size                        # an interrupted copy goes on
            continue
        with game.open(name) as source, partial.open("wb") as out:
            left = size
            while left:
                data = source.read(min(left, 4 << 20))
                if not data:
                    raise Failure(f"The Japanese game is incomplete or damaged: {name}")
                out.write(data)
                left -= len(data)
                done += len(data)
                if done * 20 // total != shown:
                    shown = done * 20 // total
                    print(f"{shown * 5}%", flush=True)
        if name.endswith("ANS.LNK"):            # the joined lines go at the end
            lines = lists["ans"][1]
            with partial.open("r+b") as out:
                def read(i):
                    out.seek(lines[i][1] * SECTOR)
                    return out.read(lines[i][3])
                joined = {place: join(read(a), read(b)) for a, b, place in JOINED}
                sector = size // SECTOR
                out.seek(0, 2)
                for place, line in joined.items():
                    count = -(-len(line) // SECTOR)
                    out.write(line.ljust(count * SECTOR, b"\0"))
                    lines[place][1:4] = sector, count, len(line)
                    sector += count
        partial.replace(copy)
    for name, (head, lines, rest) in lists.items():
        (ASSETS / f"{name}.lines").write_bytes(head + b"".join(struct.pack(">5I", *line) for line in lines) + rest)
    (ASSETS / "phrases.bin").write_bytes(phrases)
    (ASSETS / "ready.json").write_text(json.dumps({"tool": tool_state(), "sizes": sizes()}))


def tool_state():
    return hashlib.sha1(Path(__file__).read_bytes()).hexdigest()


def assets():
    names = [copy for _, copy, _ in FILES] + [f"mv_ja/MEV{n:02}.wmv" for n in MOVIES]
    return [ASSETS / name for name in names]


def sizes():
    return {p.relative_to(ASSETS).as_posix(): p.stat().st_size if p.is_file() else -1 for p in assets()}


def imported():
    try:
        return json.loads((ASSETS / "ready.json").read_text())["sizes"] == sizes()
    except (OSError, ValueError, KeyError):
        return False


# -- The scripts of the stories ---------------------------------------------------------

def decode(data, least):
    """The start of a compressed block, and where the compressed data goes on."""
    out, at = bytearray(), 16
    while len(out) < least and data[at]:
        code = data[at]
        at += 1
        if code & 0x80:
            back, count = ((code & 7) << 8 | data[at]) + 1, (code >> 3 & 15) + 3
            at += 1
            for _ in range(count):
                out.append(out[-back])
        elif code & 0x40:
            out += bytes([data[at + 1]]) * ((code & 0x3F) << 8 | data[at]) + bytes([data[at + 1]]) * 4
            at += 2
        else:
            out += data[at:at + code]
            at += code
    return bytes(out), at


def encode(data, start, at):
    """A compressed block with another start of the same size, stored as it is."""
    body = b"".join(bytes([len(start[i:i + 63])]) + start[i:i + 63] for i in range(0, len(start), 63)) + data[at:]
    body += b"\0" * (-len(body) % 16)
    return data[:12] + struct.pack("<I", len(body)) + body


def scripts(read):
    """[[(offset, kind, value)]]: the times ("time") and voices ("voice") of each script.
    read(offset) gives the data from there, or None when that part is not available."""
    found, pending, seen = [], [0], set()
    while pending:
        start = pending.pop(0)
        if start in seen:
            continue
        seen.add(start)
        events, at, data = [], 0, read(start)
        if data is None:
            continue
        while True:
            following = struct.unpack_from(">I", data, at)[0]
            command = data[at + 4:at + 8]
            if command[:1] == b"\xff":
                break
            if command == b"\0\0\1\6":
                events.append((start + at + 12, "time", struct.unpack_from(">f", data, at + 12)[0]))
            elif command == b"\0\5\1\x0b":
                events.append((start + at + 10, "voice", struct.unpack_from(">H", data, at + 10)[0]))
            elif command[:3] == b"\0\x10\1":
                pending.append(struct.unpack_from(">I", data, at + 12)[0] + 4)
            if not at < following < SCRIPT - 64:
                break
            at = following
        found.append(events)
    return found


def adjust(block, read, borrowed, length):
    """What to change in a block for the voices of the Japanese game: {offset: bytes}, and
    the frames added. A line waits until the one before ends. length(voice) is in seconds;
    the scripts count 60 frames per second."""
    changes, delayed, others = {}, 0, dict(OTHER_VOICE.get(block, {}))
    for events in scripts(read):
        delay, speaking, now = 0, None, 0       # speaking: when the last line ends
        voices = [e for e in events if e[1] == "voice"]
        for i, (place, kind, value) in enumerate(events):
            if kind == "voice":
                number = value
                if borrowed:                    # the base game counts them in another way
                    number -= 307 if number >= 1088 else 488
                number = others.pop(number, number)
                if number != value:
                    changes[place] = struct.pack(">H", number)
                # The last line of each script may go on in the next scene, as in English.
                speaking = now + length(number) * 60 + 6 if voices[-1][0] != place else None
                continue
            following = events[i + 1] if i + 1 < len(events) else None
            if speaking is not None and following and following[1] == "voice" and value + delay < speaking:
                more = math.ceil(speaking - value - delay)
                delay += more
                delayed += more
            now = value + delay
            if delay:
                changes[place] = struct.pack(">f", now)
    if others:
        raise Failure(f"Unexpected script: {block}")
    return changes, delayed


# -- Building ---------------------------------------------------------------------------

def content(root):
    module = next(root.glob("*/4B4F07D5/00000002/*/SW2XL_US.dll"), None)
    if not module or not (module.parent / "data/sw2xl_us/LINKDATA_BNS.IDX").is_file():
        raise Failure(f"{root.name} has no XL content. Install the game first.")
    return module, module.parent / "data/sw2xl_us/LINKDATA_BNS.IDX"


def replace_file(path, data):
    partial = path.with_name(path.name + ".partial")
    partial.write_bytes(data)
    partial.replace(path)


def share(source, copy):
    """The same file in another folder, without using more space when the disk allows it."""
    if copy.is_file() and (os.path.samefile(source, copy) or
                           (copy.stat().st_size, copy.stat().st_mtime_ns // 10**9) ==
                           (source.stat().st_size, source.stat().st_mtime_ns // 10**9)):
        return
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.unlink(missing_ok=True)
    try:
        os.link(source, copy)
    except OSError:
        shutil.copy2(source, copy)


def patch(module, index, link_path):
    """The module and the index with the Japanese voices. The new blocks are added at the
    end of the archive: the rest of it does not change, so the English index still works."""
    image = bytearray(read_module(module))
    for at, (old, new) in PATHS.items():
        if image[at:at + len(old) + 1] != old + b"\0":
            raise Failure("SW2XL_US.dll is not the expected one. Reinstall the texts patch.")
        image[at:at + len(old)] = new.ljust(len(old), b"\0")
    ours = struct.unpack_from(f">{PHRASE_COUNT}h", image, PHRASES)
    data = (ASSETS / "phrases.bin").read_bytes()
    phrases = struct.unpack(f">{PHRASE_COUNT}h", data)
    if sum(a == b for a, b in zip(ours, phrases)) < 7000:
        raise Failure("The phrases of SW2XL_US.dll are not the expected ones.")
    image[PHRASES:PHRASES + len(data)] = data

    total = struct.unpack_from(">I", index, 8)[0]
    entries = [list(struct.unpack_from(">4I", index, at)) for at in range(16, len(index), 16)]
    if index[:4] != b"SM4L" or link_path.stat().st_size < total * SECTOR:
        raise Failure("Unexpected LINKDATA_BNS format.")
    lines, lengths = {}, {}
    streams = {name: (ASSETS / file).open("rb") for name, file in (("ans", FILES[0][1]), ("xl", FILES[1][1]))}
    for name, (_, _, count) in LISTS.items():
        lines[name] = read_list((ASSETS / f"{name}.lines").read_bytes(), count)

    def length(voice):
        if voice not in lengths:
            line = phrases[FIRST_NARRATION + voice]
            name, line = ("xl", line - 10000) if line >= 10000 else ("ans", line)
            streams[name].seek(lines[name][line][1] * SECTOR)
            head = streams[name].read(0x3C)
            if head[:4] != b"RIFF":
                raise Failure("voices-ja is damaged. Install the Japanese voices again.")
            lengths[voice] = seconds(head)
        return lengths[voice]

    redirects = {}
    for at in range(REDIRECTS[0], REDIRECTS[0] + 8 * REDIRECTS[1], 8):
        there, here = struct.unpack_from(">2i", image, at)
        if there != -1:
            redirects[here] = at, there
    base = None
    if BASE.is_file():
        base_index, base = BASE.read_bytes(), BASE.with_suffix(".LNK").open("rb")
    changed = delayed = 0
    with link_path.open("r+b") as link:
        link.truncate(total * SECTOR)
        sector = total

        def append(block, data):
            nonlocal sector
            count = -(-len(data) // SECTOR)
            link.seek(sector * SECTOR)
            link.write(data.ljust(count * SECTOR, b"\0"))
            entries[block][:3] = sector, count, len(data)
            sector += count

        for name, (_, block, _) in LISTS.items():
            append(block, (ASSETS / f"{name}.lines").read_bytes())
        for block, (first, more) in LONGER.items():
            start, _, size, _ = entries[block]
            link.seek(start * SECTOR)
            data = bytearray(link.read(size))
            count = struct.unpack_from(">I", data)[0]
            if not 0 < count < 200 or size < 4 + 8 * count:
                raise Failure(f"Unexpected subtitles: {block}")
            for at in range(4, 4 + 8 * count, 8):
                begin, end = struct.unpack_from(">2I", data, at)
                if begin >= first:
                    struct.pack_into(">2I", data, at, begin + more, end + more)
            append(block, bytes(data))
        for block in INTROS:
            borrowed = block in redirects
            if borrowed and not base:
                continue
            if borrowed:
                start, _, size, _ = struct.unpack_from(">4I", base_index, 16 + 16 * redirects[block][1])
                source = base
            else:
                (start, _, size, _), source = entries[block], link
            def read(at, count=SCRIPT):
                source.seek(start * SECTOR + at)
                return source.read(min(count, size - at))

            # In the compressed ones only the first script is needed: the second has just
            # the title of the chapter, with the same times in every version.
            packed = read(0, 4) == b"LZP2"
            if packed:
                head = read(0, 2 * SCRIPT)
                plain, at = decode(head, SCRIPT)
            changes, delay = adjust(block, (lambda place: plain[place:] if place < 2048 else None) if packed else read,
                                    borrowed, length)
            if not delay and block not in OTHER_VOICE:
                continue
            data = bytearray(plain if packed else read(0, size))
            for place, value in changes.items():
                data[place:place + len(value)] = value
            if packed:
                # What follows may repeat bytes of up to 2048 before, which must not change.
                if max(changes) + 4 + 2048 > len(data):
                    raise Failure(f"Unexpected script: {block}")
                data = encode(read(0, size), bytes(data), at)
            append(block, bytes(data))
            if borrowed:                        # from now on, from the archive of XL
                struct.pack_into(">i", image, redirects[block][0], -1)
            changed, delayed = changed + 1, delayed + delay
    for stream in [*streams.values(), base]:
        if stream:
            stream.close()
    index = index[:8] + struct.pack(">I", sector) + index[12:16] + b"".join(struct.pack(">4I", *e) for e in entries)
    print(f"{changed} stories adjusted ({delayed / 60:.1f} s in all).")
    return write_module(module, bytes(image)), index


def share_assets(folder):
    kept = folder / f"movie_us/MEV{OTHER_SCENE}.wmv"
    for path in assets():
        same = path.name == kept.name and kept.is_file()
        share(kept if same else path, folder / path.relative_to(ASSETS))


def signature(*files):
    text = [tool_state(), (ASSETS / "ready.json").read_text()] if (ASSETS / "ready.json").is_file() else []
    return hashlib.sha1("\n".join(text + [f"{p.stat().st_size} {p.stat().st_mtime_ns}" for p in files]).encode()).hexdigest()


def build_original(if_needed):
    """userdata-ja: a copy of userdata with the Japanese voices."""
    source, target = ROOT / "userdata", ROOT / "userdata-ja"
    module, index = content(source)
    link = index.with_suffix(".LNK")
    stamp, now = target / "voices.stamp", signature(module, index, link)
    if if_needed and stamp.is_file() and stamp.read_text() == now:
        print("userdata-ja is up to date.")
        return
    if shutil.disk_usage(ROOT).free < 2 * link.stat().st_size + (1 << 30):
        raise Failure("Not enough space: 5 GB are needed.")
    stamp.unlink(missing_ok=True)
    data = module.parent / "data"
    for path in source.rglob("*"):              # saves are only copied the first time
        copy = target / path.relative_to(source)
        if path.is_dir():
            copy.mkdir(parents=True, exist_ok=True)
        elif path in (module, index, link):
            continue
        elif data in path.parents:
            share(path, copy)
        elif not copy.exists():
            shutil.copy2(path, copy)
    place = lambda path: target / path.relative_to(source)
    partial = place(link).with_suffix(".partial")
    shutil.copyfile(link, partial)
    new_module, new_index = patch(module.read_bytes(), index.read_bytes(), partial)
    share_assets(place(data))
    partial.replace(place(link))
    replace_file(place(index), new_index)
    replace_file(place(module), new_module)
    stamp.write_text(now)
    print(f"Japanese voices ready. Play with --app.user_root={target}")


def build_spanish(japanese, if_needed):
    """userdata-es changes in place. Its English module and index are kept in "voices"."""
    root = ROOT / "userdata-es"
    built, stamp, kept = root / "translation.stamp", root / "voices.stamp", root / "voices"
    if not built.is_file():
        raise Failure("Install the Spanish patch first.")
    module, index = content(root)
    version, saved = signature_of_texts(built), kept / "version"
    ours = saved.is_file() and saved.read_text() == version     # else the texts were built again, in English
    if not japanese:
        if stamp.is_file() and ours:
            replace_file(index, (kept / index.name).read_bytes())
            replace_file(module, (kept / module.name).read_bytes())
        stamp.unlink(missing_ok=True)
        print("English voices ready.")
        return
    now = hashlib.sha1((signature() + version).encode()).hexdigest()
    if if_needed and ours and stamp.is_file() and stamp.read_text() == now:
        print("userdata-es already has the Japanese voices.")
        return
    if not ours:
        saved.unlink(missing_ok=True)
        kept.mkdir(exist_ok=True)
        replace_file(kept / index.name, index.read_bytes())
        replace_file(kept / module.name, module.read_bytes())
        saved.write_text(version)
    share_assets(module.parent / "data")
    # The game has to find the English files if this stops halfway.
    english_module, english_index = (kept / module.name).read_bytes(), (kept / index.name).read_bytes()
    replace_file(index, english_index)
    replace_file(module, english_module)
    stamp.write_text("unfinished")
    new_module, new_index = patch(english_module, english_index, index.with_suffix(".LNK"))
    replace_file(index, new_index)
    replace_file(module, new_module)
    stamp.write_text(now)
    print(f"Japanese voices ready. Play with --app.user_root={root}")


def signature_of_texts(stamp):
    return f"{stamp.read_text()} {stamp.stat().st_mtime_ns}"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--from", dest="game", help="folder or ISO of the Japanese game")
    parser.add_argument("--texts", choices=("original", "es"), default="original")
    parser.add_argument("--voices", choices=("ja", "en"), default="ja")
    parser.add_argument("--if-needed", action="store_true")
    options = parser.parse_args()
    if options.voices == "en":
        if options.texts == "es":
            build_spanish(False, True)
        return
    if options.game:
        import_game(options.game)
    elif not imported():
        raise Failure("The Japanese game is needed: --from FOLDER_OR_ISO")
    if options.texts == "es":
        build_spanish(True, options.if_needed)
    else:
        build_original(options.if_needed)


if __name__ == "__main__":
    try:
        main()
    except UserError as error:
        sys.exit(explain(error))
    except (Failure, ValueError, OSError) as error:
        sys.exit(str(error))
