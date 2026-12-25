#!/usr/bin/env python3
"""Patches your own copy of the game: builds userdata-es from userdata, in Spanish.

Usage: python translation/build_translation.py [option]
  --if-needed         do nothing when userdata-es is already up to date
  --originals         write the English and Spanish texts side by side in
                      translation/originals, to compare them (never publish that folder)
  --preview font.png  draw the font and stop (needs Pillow)

The original userdata is only read. Saves already in userdata-es are kept.
Nothing of the game is in this repository: translation/es has a fingerprint of each
English text and its Spanish text, and images.bin has our drawings of the titles and
buttons. The rest comes from userdata.
Needs Python 3. The cryptography package or the openssl command make it faster.
"""
import hashlib
import lzma
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE, TARGET = ROOT / "userdata", ROOT / "userdata-es"
SECTOR = 2048
FONT = 19                 # 512x256 DXT5, cells of 20x24, 16 per row, from 0x20
TEXTS = ROOT / "translation" / "es"
IMAGES = ROOT / "translation" / "images.bin"    # titles and buttons drawn as pictures
WIDTHS = ROOT / "translation" / "widths.tsv"    # how much of each picture the game shows
BASE_INDEX = ROOT.parent / "Samurai Warriors 2 (USA, Europe)/data/linkdata/LINKDATA_BNS_NA.IDX"
# XL reads some of its blocks from the archive of the base game: pairs (there, here).
# With -1 as the first number it uses its own archive, where we put them translated.
REDIRECTS = 0x9790, 299
SUBTITLES = range(3001, 3300)                   # where the cutscene subtitles are
PHRASES, LOOSE_SCRIPT = 65, 2276                # generic battle lines, script without dialogue
OFFICERS = 66                                   # records of 44 bytes: surname, given name
SCENES = [*range(2633, 2677), *range(2740, 2845)]
LABELS = range(2740, 2845)                      # place names inside the scenes
GUIDE, SPANISH_GUIDE = 92, 96                   # information pages, English and official Spanish

# The game draws bytes 0xB1..0xCE as cells 96..125, but the code that measures and
# wraps lines counts them as zero pixels, so lines with accents broke too late.
# The frequent letters therefore use ASCII signs that no text of the game contains;
# those are measured. ORIGINAL is where the font of the game has each letter.
ORIGINAL = {"í": 0xB3, "ù": 0xB4, "é": 0xB6, "ó": 0xB9, "ñ": 0xBF, "á": 0xC3}
CHARS = {"ō": 0x7C, "ū": 0x7E, "Ō": 0x7B,
         "á": ord("^"), "é": ord("_"), "í": ord("`"), "ó": ord("}"), "ú": ord("="),
         "ñ": ord("$"), "¿": ord(">"), "¡": ord("<"),
         # Rare: these stay in the cells that are not measured.
         "ü": 0xB5, "Á": 0xB2, "É": 0xB7, "Í": 0xBC, "Ó": 0xBB, "Ú": 0xB8, "Ñ": 0xBA}
NAMES = {0x7C: "ō", 0x7E: "ū", 0x7B: "Ō"}


def encode(text):
    out = bytearray()
    for c in text:
        code = CHARS.get(c, ord(c))
        if c == "\n":
            out.append(code)
            continue
        if code > 0xCE or (c not in CHARS and (not 32 <= code < 0x7B or c in "^_`=$><")):
            raise ValueError(f"The font has no {c!r}: {text}")
        out.append(code)
    return bytes(out)


def decode(raw):
    return "".join(NAMES.get(c, chr(c)) for c in raw)


def encode_original(text):                      # the opposite of decode
    codes = {name: code for code, name in NAMES.items()}
    return bytes(codes.get(c, ord(c)) for c in text)


def fingerprint(english):
    return hashlib.sha1(english.encode("utf-8")).hexdigest()[:12]


def load(name):
    """Fingerprint of the English text<TAB>Spanish. "=" when it does not change."""
    table = {}
    for number, line in enumerate((TEXTS / name).read_text("utf-8").split("\n"), 1):
        if not line or line.startswith("#"):
            continue
        parts = line.rstrip("\r").split("\t")
        if len(parts) != 2 or not re.fullmatch("[0-9a-f]{12}", parts[0]) or parts[0] in table:
            raise ValueError(f"{name}:{number}: expected a new fingerprint<TAB>Spanish")
        table[parts[0]] = parts[1].replace("\\n", "\n")
    return table


class Table(dict):
    """Fingerprint to Spanish, remembering what was used and what was missing."""

    def __init__(self, name):
        super().__init__(load(name))
        self.used, self.absent, self.wrong = {}, [], []

    def has(self, english):
        return fingerprint(english) in self

    def find(self, english):
        key = fingerprint(english)
        if key in self:
            spanish = english if self[key] == "=" else self[key]
            if key not in self.used and (
                    any(sorted(re.findall(mark, english)) != sorted(re.findall(mark, spanish))
                        for mark in (r"\[(\d\d)", r"##\w+##", "\u00f0."))
                    or re.findall(r"%[\d.]*[a-z]", english) != re.findall(r"%[\d.]*[a-z]", spanish)
                    or spanish.count("[") != spanish.count("]")):
                self.wrong.append(spanish)
            self.used[key] = english
            return spanish
        if re.search(r"[A-Za-z]{2}", english) and english != "DUMMY" and \
                all(ord(c) >= 32 or c == "\n" for c in english):
            self.absent.append(english)
        return None


def strings(section):
    count = struct.unpack_from(">I", section)[0]
    offsets = struct.unpack_from(f">{count}I", section, 4)
    return [section[o:section.index(b"\0", o)] for o in offsets]


def pack(items):
    head, body = [], b""
    for item in items:
        head.append(4 + 4 * len(items) + len(body))
        body += item + b"\0"
    data = struct.pack(f">{len(items) + 1}I", len(items), *head) + body
    return data + b"\0" * (-len(data) % 4)


def translate_line(raw, table):
    """Two digits (colour or speaker), the text and the voice that says it."""
    parts = re.fullmatch(rb"(\d\d)(.*?)(@\d+)?", raw, re.S)
    prefix, text, voice = parts.groups() if parts else (b"", raw, b"")
    spanish = table.find(decode(text))
    return raw if spanish is None else prefix + encode(spanish) + (voice or b"")


def translate_strings(section, table, line=translate_line):
    items = strings(section)
    return pack([line(s, table) for s in items]) if items else section


def whole(raw, table):
    spanish = table.find(decode(raw))
    return raw if spanish is None else encode(spanish)


def is_table(data, start, end):
    if start + 8 > end:
        return False
    count = struct.unpack_from(">I", data, start)[0]
    if not 0 < count < 6000 or start + 4 + 4 * count > end:
        return False
    offsets = struct.unpack_from(f">{count}I", data, start + 4)
    return (offsets[0] == 4 + 4 * count and all(x <= y for x, y in zip(offsets, offsets[1:]))
            and start + offsets[-1] < end
            and 0 <= end - data.find(b"\0", start + offsets[-1], end) <= 16)   # and nothing after it


def is_script(data):
    if len(data) < 20:
        return False
    kind, a, _, messages, dialogue = struct.unpack_from(">5I", data)
    return (kind == 4 and a == 20 and messages < dialogue <= len(data)
            and is_table(data, messages, dialogue)
            and (dialogue == len(data) or is_table(data, dialogue, len(data))))


def translate_script(data, table):
    messages, dialogue = struct.unpack_from(">2I", data, 12)
    first = translate_strings(data[messages:dialogue], table)
    second = translate_strings(data[dialogue:], table) if dialogue < len(data) else b""
    return (data[:12] + struct.pack(">2I", messages, messages + len(first))
            + data[20:messages] + first + second)


def translate_subtitles(data, table):
    count = struct.unpack_from(">I", data)[0]
    start = 4 + 8 * count                       # start and end frame of each line
    lines = data[start:].split(b"\0")
    lines[:count] = [whole(s, table) for s in lines[:count]]
    return data[:start] + b"\0".join(lines)


def directory(data, start, count):
    pairs = struct.unpack_from(f">{2 * count}I", data, start)
    return [data[pairs[i]:pairs[i] + pairs[i + 1]] for i in range(0, 2 * count, 2)]


def pack_directory(parts, head):
    pairs, body = [], b""
    for part in parts:
        pairs += [len(head) + 8 * len(parts) + len(body), len(part)]
        body += part
    return head + struct.pack(f">{len(pairs)}I", *pairs) + body


def translate_phrases(data, table):
    count = struct.unpack_from(">I", data)[0]
    sections = directory(data, 4, count)
    for i, section in enumerate(sections):
        if i in (2, 3):                         # one table per character
            parts = directory(section, 0, struct.unpack_from(">I", section)[0] // 8)
            sections[i] = pack_directory([translate_strings(p, table) if p else p for p in parts], b"")
        else:
            sections[i] = translate_strings(section, table)
    return pack_directory(sections, data[:4])


def replace(data, at, room, text, spanish):
    raw = encode(spanish)
    if len(raw) > room:
        raise ValueError(f"Only {room} characters fit: {text}: {spanish}")
    size = max(len(raw), len(encode_original(text)))
    data[at:at + size] = raw.ljust(size, b"\0")


def translate_scene(data, lines, labels):
    """These blocks mix code and text, so each text stays in its place."""
    data = bytearray(data)
    for at in range(0, len(data) - 8, 16):
        size = struct.unpack_from(">H", data, at + 2)[0]
        if size % 16 or not 16 <= size <= 0x100 or at + size > len(data):
            continue
        record = bytes(data[at + 4:at + size])
        text = record.split(b"\0", 1)[0]
        if len(text) < 3 or len(text) == len(record) or record[len(text):].strip(b"\0") \
                or not re.fullmatch(rb"[\x20-\x7e\n]+", text) or not re.search(rb"[A-Za-z]{2}", text):
            continue
        spanish = lines.find(decode(text))
        if spanish is not None:
            replace(data, at + 4, size - 5, decode(text), spanish)
    if labels is None:
        return bytes(data)
    for found in list(re.finditer(rb"\xff{4}([\x20-\x7e]{4,})\0", bytes(data))):
        text, at = decode(found[1]), found.start(1)
        if not labels.has(text):                # names that are the same in Spanish, codes
            continue
        end = free = at + len(found[1])
        while free < len(data) and not data[free]:
            free += 1
        replace(data, at, min(free, -(-(end + 1) // 16) * 16) - at - 1, text, labels.find(text))
    return bytes(data)


# "Defense Captain" is shown as given name + surname. In Spanish the captain goes first.
SWAPPED = [("Captain", "Reserve"), ("Captain", "Defense"), ("Captain", "Supply"),
           ("Captain", "Spy"), ("Ramp", "Siege")]


def swap_officers(data, words):
    data, count = bytearray(data), 0
    for at in range(0x170C % 44, len(data) - 4, 44):
        surname, given = struct.unpack_from(">2H", data, at)
        if max(surname, given) < len(words) and (words[surname], words[given]) in SWAPPED:
            struct.pack_into(">2H", data, at, given, surname)
            count += 1
    if count != 6:
        raise ValueError(f"Unexpected officer records: {count}")
    return bytes(data)


def swap(raw):                                  # Xbox 360 textures are 16-bit big-endian
    out = bytearray(raw)
    out[0::2], out[1::2] = raw[1::2], raw[0::2]
    return bytes(out)


def palette(a, b):
    if a > b:
        return [a, b] + [((7 - i) * a + i * b) // 7 for i in range(1, 7)]
    return [a, b] + [((5 - i) * a + i * b) // 5 for i in range(1, 5)] + [0, 255]


class Font:
    """Alpha of the DXT5 font; its colour is the same everywhere."""

    def __init__(self, data):
        self.data = bytearray(data)
        self.base = 36

    def block(self, x, y):
        return self.base + (y // 4 * 128 + x // 4) * 16

    def cell(self, code):
        index = code - 32 if code < 0x7F else code - 0xB1 + 96
        return index % 16 * 20, index // 16 * 24

    def get(self, code):
        left, top = self.cell(code)
        rows = [[0] * 20 for _ in range(24)]
        for by in range(0, 24, 4):
            for bx in range(0, 20, 4):
                at = self.block(left + bx, top + by)
                raw = swap(self.data[at:at + 8])
                values, bits = palette(raw[0], raw[1]), int.from_bytes(raw[2:], "little")
                for i in range(16):
                    rows[by + i // 4][bx + i % 4] = values[bits >> 3 * i & 7]
        return rows

    def put(self, code, rows):
        left, top = self.cell(code)
        for by in range(0, 24, 4):
            for bx in range(0, 20, 4):
                pixels = [rows[by + i // 4][bx + i % 4] for i in range(16)]
                high, low = max(pixels), min(pixels)
                values, bits = palette(high, low), 0
                for i, p in enumerate(pixels):
                    best = min(range(8), key=lambda k: abs(values[k] - p)) if high > low else 0
                    bits |= best << 3 * i
                at = self.block(left + bx, top + by)
                alpha = bytes([high, low]) + bits.to_bytes(6, "little")
                self.data[at:at + 8] = swap(alpha)
                self.data[at + 8:at + 16] = bytes.fromhex("c618bdf7ffffffff") if high else bytes(8)


def bounds(rows):
    ys = [y for y, r in enumerate(rows) if max(r) > 24]
    xs = [x for x in range(20) if max(r[x] for r in rows) > 24]
    return xs[0], ys[0], xs[-1] + 1, ys[-1] + 1


def crop(rows, box):
    return [r[box[0]:box[2]] for r in rows[box[1]:box[3]]]


def resize(img, width, height):                 # area average, for shrinking
    def axis(line, size):
        out, scale = [], len(line) / size
        for i in range(size):
            lo, hi, total = i * scale, (i + 1) * scale, 0.0
            for k in range(int(lo), min(len(line), int(hi) + 1)):
                total += line[k] * max(0.0, min(hi, k + 1) - max(lo, k))
            out.append(min(255, round(total / scale)))
        return out
    rows = [axis(r, width) for r in img]
    cols = [axis(list(c), height) for c in zip(*rows)]
    return [list(r) for r in zip(*cols)]


def paste(rows, img, x, y):
    for j, line in enumerate(img):
        for i, v in enumerate(line):
            if 0 <= x + i < 20 and 0 <= y + j < 24:
                rows[y + j][x + i] = max(rows[y + j][x + i], v)


def blank():
    return [[0] * 20 for _ in range(24)]


def make_font(data):
    font = Font(data)
    source = {c: font.get(ord(c)) for c in "AEIOUN?!"}
    acute = font.get(ORIGINAL["ó"])[:6]            # accents above the lowercase body
    tilde = font.get(ORIGINAL["ñ"])[:6]
    grave_u = font.get(ORIGINAL["ù"])                    # ù: its accent mirrored gives ú

    def trim(mark):
        rows = mark + [[0] * 20 for _ in range(18)]
        return crop(rows, bounds(rows))

    acute, tilde = trim(acute), trim(tilde)
    new = {}
    u = blank()
    x0, y0, x1, y1 = bounds(grave_u)
    paste(u, crop(grave_u, (0, 6, 20, 24)), 0, 6)
    paste(u, acute, (x0 + x1 - len(acute[0]) + 1) // 2, y0)
    new["ú"] = u
    for char, letter, mark in (("Á", "A", acute), ("É", "E", acute), ("Í", "I", acute),
                               ("Ó", "O", acute), ("Ú", "U", acute), ("Ñ", "N", tilde)):
        img = crop(source[letter], bounds(source[letter]))
        width = min(len(img[0]), 14)            # these cells advance 16 pixels
        img = resize(img, width, 14)
        rows, left = blank(), (16 - width) // 2
        paste(rows, img, left, 6)
        paste(rows, mark, left + (width - len(mark[0]) + 1) // 2, 1)
        new[char] = rows
    for char, letter, left in (("¿", "?", 0), ("¡", "!", 5)):
        img = crop(source[letter], bounds(source[letter]))
        rows = blank()
        paste(rows, [r[::-1] for r in img[::-1]], left, 5)
        new[char] = rows
    for char in "éíóñ":
        new[char] = font.get(ORIGINAL[char])
    low = font.get(ORIGINAL["á"])               # drawn lower than the other vowels
    drop = max(0, bounds(low)[3] - bounds(font.get(ORIGINAL["é"]))[3])
    new["á"] = low[drop:] + blank()[:drop]
    for char, rows in new.items():
        font.put(CHARS[char], rows)
    return bytes(font.data)


def preview(data, path):
    from PIL import Image
    font = Font(data)
    lines = ["¡Mátalo! ¿Qué ves, samurái? ÁÉÍÓÚÑ", "Kojirō añadió: aún así, según él...",
             "aeiou áéíóú nñ uü !¡ ?¿ AÁ EÉ IÍ OÓ UÚ NÑ"]
    widths = [8,7,11,17,15,18,19,7,11,11,12,17,7,13,7,18,19,12,17,18,18,18,18,18,20,20,8,7,13,17,13,15,
              20,19,17,17,17,16,16,18,19,8,14,17,15,20,19,19,15,19,17,16,17,17,18,20,18,18,17,10,20,10,15,16,
              8,15,16,15,15,15,13,16,16,8,10,15,9,20,16,15,15,15,11,14,13,16,16,20,17,16,14,18,16,18,16,8,
              16,16,8,16,16,16,16,16,16,16,16,16,16,16,16,16,8,16,16]
    image = Image.new("L", (640, 28 * len(lines)))
    for n, line in enumerate(lines):
        x = 4
        for code in encode(line):
            rows = font.get(code)
            for j in range(24):
                for i in range(20):
                    if rows[j][i] and x + i < 640:
                        at = (x + i, n * 28 + j)
                        image.putpixel(at, max(image.getpixel(at), rows[j][i]))
            x += widths[code - 32 if code < 0x7F else code - 0xB1 + 96]
    image.resize((1280, 56 * len(lines))).save(path)


# The texts of menus and windows are inside the XL module, SW2XL_US.dll. It is an XEX
# with "basic" compression (blocks of data followed by zeros) and AES encryption.
MODULE_BASE = 0x88000000
MODULE_TEXTS = (0x1000, 0x48000)                # read-only data with the texts
MODULE_POINTERS = [(0x1C000, 0x2A000), (0x2D000, 0x2E000), (0x3D000, 0x3F000)]
MODULE_SPACE = [(0x491A40, 0x4A0000), (0xD6600, 0xE0000)]     # unused, between sections
MODULE_AT = {0x28D38: "Asedio", 0x28D3C: "Defensa"}   # there they are not part of a name
MODULE_OLD = {0x22C5C: ("STORY MODE", "HISTORIA")}    # moved, but a screen still shows the old one
# The code adds an article to generic units ("A Peasant"), sometimes before the whole
# sentence, so no Spanish article fits every case: they are removed.
MODULE_ARTICLES = {0x31330: b"A %s", 0x31338: b"a %s", 0x31540: b"The %s", 0x31548: b"the %s"}
NAME_WORDS = 739                                # words with that limit (sub_8824DAA8)
MODULE_WORDS = (0x278D8, 663)                   # words that make the names of the officers


def console_key():
    """The key of the retail console, taken from the source code of the ReXGlue SDK."""
    for sdk in (ROOT.parent, ROOT / "rexglue-sdk"):
        source = sdk / "src" / "filesystem" / "xex.cpp"
        if source.is_file():
            found = re.search(r"kMasterKeys\s*=\s*\{\{\s*\{([^}]*)\}", source.read_text("utf-8"))
            key = bytes(int(v, 16) for v in re.findall(r"0x([0-9A-Fa-f]{2})", found[1])) if found else b""
            if len(key) == 16:
                return key
    raise ValueError("The source code of the ReXGlue SDK was not found next to the project.")


def slow_aes(key, data, encrypt):
    """AES-128-CBC without other programs. Takes several seconds."""
    double = lambda v: v << 1 ^ (0x11B if v & 0x80 else 0)
    power, log, value = [0] * 510, [0] * 256, 1
    for i in range(255):
        power[i] = power[i + 255] = value
        log[value] = i
        value ^= double(value)
    times = lambda a, b: power[log[a] + log[b]] if a and b else 0
    box = [0] * 256
    for i in range(256):
        value = power[255 - log[i]] if i else 0
        box[i] = 0x63
        for shift in range(5):
            box[i] ^= (value << shift | value >> 8 - shift) & 0xFF
    inverse = [0] * 256
    for i, value in enumerate(box):
        inverse[value] = i

    words, round_value = list(struct.unpack(">4I", key)), 1
    for i in range(4, 44):
        word = words[-1]
        if i % 4 == 0:
            word = (word << 8 | word >> 24) & 0xFFFFFFFF
            word = int.from_bytes(bytes(box[b] for b in word.to_bytes(4, "big")), "big") ^ round_value << 24
            round_value = double(round_value)
        words.append(words[i - 4] ^ word)

    final, mix, step = (box, (2, 1, 1, 3), 1) if encrypt else (inverse, (14, 9, 13, 11), 3)
    column = lambda v: int.from_bytes(bytes(times(v, m) for m in mix), "big")
    t0 = [column(v) for v in final]
    t1, t2, t3 = ([v >> n | (v << 32 - n) & 0xFFFFFFFF for v in t0] for n in (8, 16, 24))
    if not encrypt:
        plain = [column(v) for v in range(256)]
        unmix = lambda w: plain[w >> 24] ^ (lambda a, b, c: (a >> 8 | a << 24 & 0xFFFFFFFF) ^ (b >> 16 | b << 16 & 0xFFFFFFFF)
                                            ^ (c >> 24 | c << 8 & 0xFFFFFFFF))(plain[w >> 16 & 255], plain[w >> 8 & 255], plain[w & 255])
        rounds = [words[i:i + 4] for i in range(40, -1, -4)]
        words = rounds[0] + [unmix(w) for r in rounds[1:10] for w in r] + rounds[10]
    order = [(i, (i + step) % 4, (i + 2) % 4, (i + 3 * step) % 4) for i in range(4)]

    out, previous = [], (0, 0, 0, 0)
    for block in struct.iter_unpack(">4I", data):
        s = [b ^ k for b, k in zip(block, words)]
        if encrypt:
            s = [a ^ b for a, b in zip(s, previous)]
        for at in range(4, 40, 4):
            s = [t0[s[a] >> 24] ^ t1[s[b] >> 16 & 255] ^ t2[s[c] >> 8 & 255] ^ t3[s[d] & 255] ^ words[at + a]
                 for a, b, c, d in order]
        s = [(final[s[a] >> 24] << 24 | final[s[b] >> 16 & 255] << 16 | final[s[c] >> 8 & 255] << 8 | final[s[d] & 255])
             ^ words[40 + a] for a, b, c, d in order]
        if not encrypt:
            s = [a ^ b for a, b in zip(s, previous)]
        previous = s if encrypt else block
        out += s
    return struct.pack(f">{len(out)}I", *out)


def aes(key, data, encrypt=False):
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError:
        openssl = shutil.which("openssl")
        if not openssl:
            return slow_aes(key, data, encrypt)
        return subprocess.run([openssl, "enc", "-e" if encrypt else "-d", "-aes-128-cbc", "-nopad", "-K", key.hex(),
                               "-iv", "0" * 32], input=data, stdout=subprocess.PIPE, check=True).stdout
    cipher = Cipher(algorithms.AES(key), modes.CBC(bytes(16)))
    work = cipher.encryptor() if encrypt else cipher.decryptor()
    return work.update(data) + work.finalize()


def module_blocks(module):
    word = lambda at: struct.unpack_from(">I", module, at)[0]
    if module[:4] != b"XEX2":
        raise ValueError("SW2XL_US.dll is not an XEX")
    info = next(word(28 + 8 * i) for i in range(word(20)) if word(24 + 8 * i) == 0x3FF)
    if module[info + 4:info + 8] != bytes.fromhex("00010001"):
        raise ValueError("SW2XL_US.dll has another compression")
    sizes = [struct.unpack_from(">2I", module, at) for at in range(info + 8, info + word(info), 8)]
    key = aes(console_key(), module[word(16) + 0x150:word(16) + 0x160])
    return word(8), info + 8, sizes, key


def read_module(module):
    start, _, sizes, key = module_blocks(module)
    plain = aes(key, module[start:start + sum(size for size, _ in sizes)])
    image, at = b"", 0
    for size, zeros in sizes:
        image += plain[at:at + size] + bytes(zeros)
        at += size
    return image


def write_module(module, image):
    start, table, sizes, key = module_blocks(module)
    header = bytearray(module[:start])
    for i, (size, zeros) in enumerate(sizes):   # the zeros now hold texts: store them all
        struct.pack_into(">2I", header, table + 8 * i, size + zeros, 0)
    return bytes(header) + aes(key, image, True)


def encode_screen(text):
    """Like encode, keeping the buttons (0xF0 and a letter)."""
    parts = re.split("(\u00f0.)", text)
    return b"".join(p.encode("latin-1") if i % 2 else encode(p) for i, p in enumerate(parts))


def resize_pictures(image, own):
    """Show the new pictures whole, and read the blocks in own from the archive of XL."""
    for line in WIDTHS.read_text().splitlines():
        at, old, new = line.split("\t")
        at = int(at, 16)
        if struct.unpack_from(">I", image, at)[0] != int(old):
            raise ValueError("The sizes of the pictures are not the expected ones.")
        struct.pack_into(">I", image, at, int(new))
    left = dict(own)
    for at in range(REDIRECTS[0], REDIRECTS[0] + 8 * REDIRECTS[1], 8):
        there, here = struct.unpack_from(">2I", image, at)
        if here in left:
            if left.pop(here) != there:
                raise ValueError("The blocks of the base game are not the expected ones.")
            struct.pack_into(">i", image, at, -1)
    if left:
        raise ValueError("Blocks of the base game not found in SW2XL_US.dll")


def translate_module(module, table, own):
    image = bytearray(read_module(module))
    original = bytes(image)
    pointers = {}
    for low, high in MODULE_POINTERS:
        for at in range(low, high, 4):
            pointers.setdefault(struct.unpack_from(">I", original, at)[0] - MODULE_BASE, []).append(at)
    words = []
    for i in range(MODULE_WORDS[1]):
        at = struct.unpack_from(">I", original, MODULE_WORDS[0] + 4 * i)[0] - MODULE_BASE
        words.append(decode(original[at:original.index(b"\0", at)]))

    space, moved = [list(s) for s in MODULE_SPACE], {}

    def store(raw):
        if raw not in moved:
            hole = next((s for s in space if s[1] - s[0] > len(raw)), None)
            if not hole:
                raise ValueError("No space left in SW2XL_US.dll")
            at = moved[raw] = hole[0]
            if any(original[at:at + len(raw) + 1]):
                raise ValueError("The space of SW2XL_US.dll is not empty")
            image[at:at + len(raw)] = raw
            hole[0] += -(-(len(raw) + 1) // 4) * 4
        return moved[raw]

    # Texts start at multiples of 4, after another text unless a pointer says so.
    for at in range(MODULE_TEXTS[0], MODULE_TEXTS[1], 4):
        if original[at - 1] and at not in pointers and original[at:at + 8] != b"Xbox 360":
            continue
        raw = original[at:original.index(b"\0", at)]
        if len(raw) < 2 or not table.has(decode(raw)):
            continue
        spanish = table.find(decode(raw))
        new, end = encode_screen(spanish), at + len(raw) + 1
        end += -end % 4
        if len(new) < end - at:
            image[at:end] = new.ljust(end - at, b"\0")
        elif at in pointers:
            place = struct.pack(">I", MODULE_BASE + store(new))
            for pointer in pointers[at]:
                image[pointer:pointer + 4] = place
        else:
            raise ValueError(f"Only {end - at - 1} characters fit: {spanish}")
    for at, article in MODULE_ARTICLES.items():
        if original[at:at + len(article) + 1] != article + b"\0":
            raise ValueError(f"Article not found: {article}")
        image[at:at + len(article)] = b"%s".ljust(len(article), b"\0")
    for at, (english, text) in MODULE_OLD.items():
        if original[at:at + len(english) + 1] != english.encode() + b"\0":
            raise ValueError(f"Text not found: {english}")
        image[at:at + len(english)] = encode(text).ljust(len(english), b"\0")
    for pointer, text in MODULE_AT.items():
        image[pointer:pointer + 4] = struct.pack(">I", MODULE_BASE + store(encode(text)))
    # The game keeps the letters of each word in 16 places, and the length after them.
    # A longer word breaks its own length: only its first letters are shown.
    for i in range(NAME_WORDS):
        at = struct.unpack_from(">I", image, MODULE_WORDS[0] + 4 * i)[0] - MODULE_BASE
        word = bytes(image[at:image.index(b"\0", at)])
        if len(word) > 16 or any(not 32 <= c <= 126 for c in word):
            raise ValueError(f"Names: 16 letters at most, without accented capitals: {decode(word)}")
    resize_pictures(image, own)
    return write_module(module, bytes(image)), words


def write_originals(names, texts):
    folder = ROOT / "translation" / "originals"
    folder.mkdir(exist_ok=True)
    for name, table in zip(names, texts):
        lines = [f"{key}\t{table.used[key]}\t{table[key]}".replace("\n", "\\n") for key in table]
        (folder / (name + ".tsv")).write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    print(f"Written to {folder}. It has the texts of the game: do not publish it.")


def load_images():
    """The blocks with pictures: {block: (block of the base game or None, sha1, size, pieces)}.

    A piece is (offset, size), copied from the original block, or our own bytes. They
    keep the LZP2 compression of the game, so nothing has to be decompressed here.
    """
    data = lzma.decompress(IMAGES.read_bytes())
    count, size = struct.unpack_from(">2I", data)
    at, drawn, blocks = 8, 8 + size, {}
    for _ in range(count):
        block, base, digest, total, pieces = struct.unpack_from(">2I20s2I", data, at)
        at += 36
        blocks[block] = None if base == 0xFFFFFFFF else base, digest, total, []
        for _ in range(pieces):
            start, length = struct.unpack_from(">2I", data, at)
            at += 8
            if start == 0xFFFFFFFF:
                blocks[block][3].append(data[drawn:drawn + length])
                drawn += length
            else:
                blocks[block][3].append((start, length))
    return blocks


def draw_images(data, image):
    _, digest, total, pieces = image
    if hashlib.sha1(data).digest() != digest:
        raise ValueError("The pictures of the game are not the expected ones.")
    new = b"".join(p if isinstance(p, bytes) else data[p[0]:p[0] + p[1]] for p in pieces)
    if len(new) != total:
        raise ValueError("translation/images.bin is damaged.")
    return new


def state(files):
    """Changes when the translation, this tool or the data of the game change."""
    digest = hashlib.sha1()
    for path in [Path(__file__), IMAGES, WIDTHS, *sorted(TEXTS.glob("*.tsv"))]:
        digest.update(path.read_bytes())
    for path in files:
        digest.update(f"{path.stat().st_size} {path.stat().st_mtime_ns}".encode())
    return digest.hexdigest()


def main():
    index_path = next(SOURCE.glob("*/4B4F07D5/00000002/*/data/sw2xl_us/LINKDATA_BNS.IDX"), None)
    if not index_path:
        sys.exit("userdata has no XL content. Run build or install-dlc first.")
    link_path = index_path.with_suffix(".LNK")
    module_path = index_path.parents[2] / "SW2XL_US.dll"
    stamp, now = TARGET / "translation.stamp", state([index_path, link_path, module_path] +
                                                         [BASE_INDEX] * BASE_INDEX.is_file())
    if "--if-needed" in sys.argv and stamp.is_file() and stamp.read_text() == now:
        print("userdata-es is up to date.")
        return
    index = index_path.read_bytes()
    entries = [list(struct.unpack_from(">4I", index, at)) for at in range(16, len(index), 16)]
    if index[:4] != b"SM4L" or link_path.stat().st_size != struct.unpack_from(">I", index, 8)[0] * SECTOR:
        sys.exit("Unexpected LINKDATA_BNS format.")

    names = ("batallas", "tablas", "subtitulos", "frases", "escenas", "rotulos", "interfaz")
    scripts, tables, subtitles, phrases, scenes, labels, screen = texts = \
        [Table(name + ".tsv") for name in names]
    changed, images = {}, load_images()
    if BASE_INDEX.is_file():
        base_index = BASE_INDEX.read_bytes()
        base_link = BASE_INDEX.with_suffix(".LNK").open("rb")
    else:
        print(f"Not found: {BASE_INDEX}. The stories before the battles stay in English.")
        images = {i: image for i, image in images.items() if image[0] is None}

    def read_base(i):
        start, _, size, _ = struct.unpack_from(">4I", base_index, 16 + 16 * i)
        base_link.seek(start * SECTOR)
        return base_link.read(size)

    borrowed = {i: image[0] for i, image in images.items() if image[0] is not None}
    module, words = translate_module(module_path.read_bytes(), screen, borrowed)
    with link_path.open("rb") as link:
        def read(i):
            link.seek(entries[i][0] * SECTOR)
            return link.read(entries[i][2])

        for i, entry in enumerate(entries):
            if i in borrowed:                   # 1 GB in all: read when they are written
                continue
            if i in images:
                changed[i] = draw_images(read(i), images[i])
                continue
            if not 12 <= entry[2] <= 3_000_000:
                continue
            data = read(i)
            if i == PHRASES:
                new = translate_phrases(data, phrases)
            elif i == LOOSE_SCRIPT:
                start, end = struct.unpack_from(">2I", data, 12)
                first = translate_strings(data[start:end], phrases)
                new = data[:16] + struct.pack(">I", start + len(first)) + data[20:start] + first + data[end:]
            elif i == OFFICERS:
                new = swap_officers(data, words)
            elif i == FONT:
                new = make_font(data)
            elif i == GUIDE:
                new = read(SPANISH_GUIDE)
            elif i in SCENES:
                new = translate_scene(data, scenes, labels if i in LABELS else None)
            elif data[:3] in (b"G1T", b"G1M", b"G1A", b"LZP", b"KSH") or data[:4] == b"[glo":
                continue
            elif is_script(data):
                new = translate_script(data, scripts)
            elif is_table(data, 0, len(data)):
                new = translate_strings(data, tables, whole)
            elif i in SUBTITLES and 0 < struct.unpack_from(">I", data)[0] < 200:
                new = translate_subtitles(data, subtitles)
            else:
                continue
            if new != data:
                changed[i] = new
    problems = [f"{name}: without translation: {t}" for name, table in zip(names, texts) for t in table.absent]
    problems += [f"{name}: not in the game: {key} {table[key]}" for name, table in zip(names, texts)
                 for key in table if key not in table.used]
    problems += [f"{name}: the marks or codes differ: {t}" for name, table in zip(names, texts) for t in table.wrong]
    if problems:
        sys.exit("\n".join(problems[:40] + [f"{len(problems)} problems"]))
    if "--originals" in sys.argv:
        write_originals(names, texts)
        return
    if "--preview" in sys.argv:
        preview(changed[FONT], sys.argv[sys.argv.index("--preview") + 1])
        return

    out_index = TARGET / index_path.relative_to(SOURCE)
    out_link = out_index.with_suffix(".LNK")
    if stamp.is_file():                         # until everything is written
        stamp.unlink()
    for path in SOURCE.rglob("*"):              # first time: DLC, settings and saves
        copy = TARGET / path.relative_to(SOURCE)
        if path.is_dir():
            copy.mkdir(parents=True, exist_ok=True)
        elif path not in (index_path, link_path, module_path) and not copy.exists():
            shutil.copy2(path, copy)

    # Later entries move, so the archive stays contiguous like the original.
    sector, new = 0, []
    temporary = out_link.with_suffix(".tmp")
    with link_path.open("rb") as link, temporary.open("wb") as out:
        for i, (start, count, size, flag) in enumerate(entries):
            if i in changed or i in borrowed:
                data = changed[i] if i in changed else draw_images(read_base(borrowed[i]), images[i])
                size, count = len(data), -(-len(data) // SECTOR)
                out.write(data + b"\0" * (count * SECTOR - size))
            else:
                link.seek(start * SECTOR)
                out.write(link.read(count * SECTOR))
            new.append(struct.pack(">4I", sector, count, size, flag))
            sector += count
    temporary.replace(out_link)
    out_index.write_bytes(index[:8] + struct.pack(">I", sector) + index[12:16] + b"".join(new))
    (TARGET / module_path.relative_to(SOURCE)).write_bytes(module)
    stamp.write_text(now)
    print(f"{sum(len(t.used) for t in texts)} texts and {len(images)} blocks of pictures. Play with --app.user_root={TARGET}")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        sys.exit(str(error))
