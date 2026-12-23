"""QR Code Model 2 encoder, written from ISO/IEC 18004, standard library only.

`qr_matrix(text, level="M")` returns the finished symbol (no quiet zone) as rows of booleans, `True` = dark.
Steps: pick the mode (numeric, alphanumeric, else UTF-8 bytes) and the smallest version that fits; add Reed-Solomon
error correction per block and interleave; draw the function patterns; place the data; try the 8 masks and keep the
one with the lowest penalty; write the format and version information.
"""

from __future__ import annotations

from functools import lru_cache
from itertools import groupby, pairwise

from .tables import BLOCKS, ECC_PER_BLOCK, FORMAT_BITS, LEVELS, MAX_VERSION, MIN_VERSION

Matrix = tuple[tuple[bool, ...], ...]
Grid = list[list[bool]]

NUMERIC, ALNUMERIC, BYTE = 0b0001, 0b0010, 0b0100  # mode indicators
ALNUM_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"
COUNT_BITS = {NUMERIC: (10, 12, 14), ALNUMERIC: (9, 11, 13), BYTE: (8, 16, 16)}  # versions 1-9, 10-26, 27-40
PAD_BYTES = (0xEC, 0x11)
GF_POLY = 0x11D  # x^8 + x^4 + x^3 + x^2 + 1
FORMAT_POLY, FORMAT_MASK = 0x537, 0x5412
VERSION_POLY = 0x1F25
MASKS = 8
PENALTY_RUN, PENALTY_BLOCK, PENALTY_FINDER, PENALTY_BALANCE = 3, 3, 40, 10  # the four rules of the spec (8.8.2)
RUN_MIN = 5


def _put(bits: list[int], value: int, count: int) -> None:
    bits.extend((value >> i) & 1 for i in range(count - 1, -1, -1))


def _payload(text: str) -> tuple[int, int, list[int]]:
    """Mode, character count and data bits of the text, in the densest single mode it fits."""
    bits: list[int] = []
    if text and set(text) <= set("0123456789"):
        for i in range(0, len(text), 3):
            chunk = text[i : i + 3]
            _put(bits, int(chunk), len(chunk) * 3 + 1)
        return NUMERIC, len(text), bits
    if text and set(text) <= set(ALNUM_CHARS):
        values = [ALNUM_CHARS.index(c) for c in text]
        for i in range(0, len(values) - 1, 2):
            _put(bits, values[i] * 45 + values[i + 1], 11)
        if len(values) % 2:
            _put(bits, values[-1], 6)
        return ALNUMERIC, len(text), bits
    try:
        data = text.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("QR code: the text is not valid Unicode (lone surrogate)") from None
    for byte in data:
        _put(bits, byte, 8)
    return BYTE, len(data), bits


def _raw_modules(version: int) -> int:
    """Modules left for data and error correction once the function patterns are out."""
    total = (16 * version + 128) * version + 64
    if version >= 2:
        align = version // 7 + 2
        total -= (25 * align - 10) * align - 55
        if version >= 7:
            total -= 36
    return total


def _data_codewords(version: int, level: int) -> int:
    return _raw_modules(version) // 8 - ECC_PER_BLOCK[level][version - 1] * BLOCKS[level][version - 1]


def _data_bits(text: str, level: int) -> tuple[int, list[int]]:
    """The smallest version that fits and the padded data codewords as bits."""
    mode, count, payload = _payload(text)
    for version in range(MIN_VERSION, MAX_VERSION + 1):
        capacity = _data_codewords(version, level) * 8
        width = COUNT_BITS[mode][0 if version <= 9 else 1 if version <= 26 else 2]
        if 4 + width + len(payload) <= capacity:
            break
    else:
        raise ValueError(
            f"QR code: the text is too long for version {MAX_VERSION} at level {LEVELS[level]} "
            f"({len(text)} characters, {_mode_name(mode)} mode)"
        )
    bits: list[int] = []
    _put(bits, mode, 4)
    _put(bits, count, width)
    bits += payload
    bits += [0] * min(4, capacity - len(bits))  # terminator
    bits += [0] * (-len(bits) % 8)
    for pad in range(capacity // 8 - len(bits) // 8):
        _put(bits, PAD_BYTES[pad % 2], 8)
    return version, bits


def _mode_name(mode: int) -> str:
    return {NUMERIC: "numeric", ALNUMERIC: "alphanumeric", BYTE: "byte"}[mode]


# ---------------------------------------------------------------- Reed-Solomon over GF(256)


def _gf_mul(a: int, b: int) -> int:
    result = 0
    while b:
        if b & 1:
            result ^= a
        a <<= 1
        if a & 0x100:
            a ^= GF_POLY
        b >>= 1
    return result


def rs_remainder(data: list[int], degree: int) -> list[int]:
    """The `degree` error correction codewords of `data` (remainder of data * x^degree by the generator)."""
    generator, root = [1], 1
    for _ in range(degree):  # product of (x - a^i)
        generator = [
            (generator[i - 1] if i else 0) ^ _gf_mul(generator[i] if i < len(generator) else 0, root)
            for i in range(len(generator) + 1)
        ]
        root = _gf_mul(root, 2)
    # generator[i] is the coefficient of x^i of the monic polynomial read from the highest degree down
    coefficients = generator[::-1][1:]
    rest = [0] * degree
    for byte in data:
        factor = byte ^ rest.pop(0)
        rest.append(0)
        for i, coefficient in enumerate(coefficients):
            rest[i] ^= _gf_mul(coefficient, factor)
    return rest


def codewords(version: int, level: int, bits: list[int]) -> list[int]:
    """Data split in blocks, each with its error correction, interleaved (spec 7.6)."""
    data = [int("".join(map(str, bits[i : i + 8])), 2) for i in range(0, len(bits), 8)]
    blocks, ecc_length = BLOCKS[level][version - 1], ECC_PER_BLOCK[level][version - 1]
    raw = _raw_modules(version) // 8
    short = blocks - raw % blocks
    short_data = raw // blocks - ecc_length
    parts, start = [], 0
    for index in range(blocks):
        size = short_data + (index >= short)
        chunk = data[start : start + size]
        start += size
        parts.append((chunk, rs_remainder(chunk, ecc_length)))
    out = [c[i] for i in range(short_data + 1) for c, _ in parts if i < len(c)]
    return out + [e[i] for i in range(ecc_length) for _, e in parts]


# ---------------------------------------------------------------- the symbol


def _alignment_positions(version: int) -> list[int]:
    if version == 1:
        return []
    count, size = version // 7 + 2, version * 4 + 17
    step = 26 if version == 32 else (version * 8 + count * 3 + 5) // (count * 4 - 4) * 2
    return [6] + [size - 7 - step * i for i in range(count - 2, -1, -1)]


def _function_patterns(version: int) -> tuple[Grid, Grid]:
    """Grid with the finder, separator, timing and alignment patterns and which modules they own."""
    size = version * 4 + 17
    cells = [[False] * size for _ in range(size)]
    owned = [[False] * size for _ in range(size)]

    def put(x: int, y: int, dark: bool) -> None:
        if 0 <= x < size and 0 <= y < size:
            cells[y][x], owned[y][x] = dark, True

    for i in range(size):
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):  # finders with their separators
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                put(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
    positions = _alignment_positions(version)
    for cx in positions:
        for cy in positions:
            if (cx, cy) in {(6, 6), (6, positions[-1]), (positions[-1], 6)}:
                continue  # these three would overlap a finder
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    put(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)
    for i in (*range(6), 7, 8):  # the format areas are reserved now and written for real after the mask
        put(8, i, False)
        put(i, 8, False)
    for i in range(8):
        put(size - 1 - i, 8, False)
        put(8, size - 1 - i, False)
    if version >= 7:
        for i in range(18):
            put(size - 11 + i % 3, i // 3, False)
            put(i // 3, size - 11 + i % 3, False)
    return cells, owned


def format_bits(level: int, mask: int) -> int:
    """The 15 format information bits: BCH(15,5) of level and mask, xor 0x5412."""
    data = FORMAT_BITS[LEVELS[level]] << 3 | mask
    rest = data
    for _ in range(10):
        rest = rest << 1 ^ (rest >> 9) * FORMAT_POLY
    return (data << 10 | rest) ^ FORMAT_MASK


def version_bits(version: int) -> int:
    """The 18 version information bits: BCH(18,6) of the version."""
    rest = version
    for _ in range(12):
        rest = rest << 1 ^ (rest >> 11) * VERSION_POLY
    return version << 12 | rest


def _place_data(cells: Grid, owned: Grid, data: list[int]) -> None:
    size, i, total = len(cells), 0, len(data) * 8
    for right in range(size - 1, 0, -2):
        right -= right < 7  # skips the vertical timing column: pairs 8-7, then 5-4, 3-2, 1-0
        for vert in range(size):
            for j in range(2):
                x = right - j
                y = size - 1 - vert if (right + 1) & 2 == 0 else vert
                if not owned[y][x] and i < total:
                    cells[y][x] = bool(data[i >> 3] >> (7 - (i & 7)) & 1)
                    i += 1


MASK_RULES = (
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
)


def _with_mask(cells: Grid, owned: Grid, version: int, level: int, mask: int) -> Grid:
    size = len(cells)
    rule = MASK_RULES[mask]
    out = [[cells[y][x] ^ (not owned[y][x] and rule(x, y)) for x in range(size)] for y in range(size)]
    bits = format_bits(level, mask)

    def put(x: int, y: int, i: int) -> None:
        out[y][x] = bool(bits >> i & 1)

    for i in range(6):
        put(8, i, i)
        put(i, 8, 14 - i)
    put(8, 7, 6)
    put(8, 8, 7)
    put(7, 8, 8)
    for i in range(8):
        put(size - 1 - i, 8, i)
    for i in range(7):
        put(8, size - 7 + i, 8 + i)
    out[size - 8][8] = True  # the dark module
    if version >= 7:
        info = version_bits(version)
        for i in range(18):
            out[i // 3][size - 11 + i % 3] = out[size - 11 + i % 3][i // 3] = bool(info >> i & 1)
    return out


def _runs(line: str) -> list[int]:
    """Lengths of the alternating runs of a line, light first (a leading 0 when it starts dark)."""
    runs = [len(list(group)) for _, group in groupby(line)]
    return [0, *runs] if line[0] == "1" else runs


def _line_penalty(runs: list[int]) -> int:
    """Rule 1 (runs of 5 or more) and rule 3 (a 1:1:3:1:1 dark-light-dark-dark-dark-light-dark band with 4 light
    modules, at its scale, before or after it; the symbol edge counts as light)."""
    score, count = 0, len(runs)
    for i, run in enumerate(runs):
        if run >= RUN_MIN:
            score += PENALTY_RUN + run - RUN_MIN
        if not (i & 1 and 3 <= i < count - 2 and run % 3 == 0):
            continue
        unit = run // 3
        if all(runs[i + k] == unit for k in (-2, -1, 1, 2)) and (
            i == 3 or runs[i - 3] >= 4 * unit or i + 4 >= count or runs[i + 3] >= 4 * unit
        ):
            score += PENALTY_FINDER
    return score


def penalty(cells: Grid) -> int:
    """Mask penalty, the four rules of the spec: runs, 2x2 blocks, finder-like bands, dark/light balance."""
    size = len(cells)
    rows = ["".join("1" if c else "0" for c in row) for row in cells]
    score = sum(_line_penalty(_runs(line)) for line in rows + ["".join(col) for col in zip(*rows, strict=True)])
    ints = [int(r, 2) for r in rows]
    full = (1 << size) - 1
    for a, b in pairwise(ints):
        same = ~(a ^ b) & full  # columns where the two rows agree
        flat = ~(a ^ a >> 1) & full >> 1  # x and x + 1 agree in row a
        score += (same & same >> 1 & flat).bit_count() * PENALTY_BLOCK
    dark = sum(r.count("1") for r in rows)
    return score + abs(dark * 20 - size * size * 10) // (size * size) * PENALTY_BALANCE


@lru_cache(maxsize=32)  # a view is built on every event, and the best mask takes tens of ms to find
def qr_matrix(text: str, *, level: str = "M") -> Matrix:
    """The QR symbol for `text` as rows of booleans (`True` = dark), without quiet zone.

    Smallest version (1-40) that fits; `level` is the error correction: `L` ~7%, `M` ~15%, `Q` ~25%, `H` ~30%.
    Raises `ValueError` on an empty text, an unknown level or a text too long for version 40.
    """
    if level not in tuple(LEVELS):
        raise ValueError(f"QR code: level must be one of L, M, Q, H, got {level!r}")
    if not text:
        raise ValueError("QR code: the text is empty")
    index = LEVELS.index(level)
    version, bits = _data_bits(text, index)
    cells, owned = _function_patterns(version)
    _place_data(cells, owned, codewords(version, index, bits))
    best = min(
        (_with_mask(cells, owned, version, index, m) for m in range(MASKS)),
        key=penalty,
    )
    return tuple(tuple(row) for row in best)
