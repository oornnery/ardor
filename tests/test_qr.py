"""QR code: encoder checked against the spec's worked example, structural rules and, when installed, other tools."""

import re

import pytest

from ardor import QRCode, qr_matrix, qr_svg, wifi_qr
from ardor.components import qr_encode as enc
from ardor.components.qr_tables import LEVELS


def size_of(text: str, level: str = "M") -> int:
    return len(qr_matrix(text, level=level))


# ---------------------------------------------------------------- spec worked example (ISO/IEC 18004 annex I)


def test_spec_example_01234567_codewords() -> None:
    version, bits = enc._data_bits("01234567", LEVELS.index("M"))
    data = [int("".join(map(str, bits[i : i + 8])), 2) for i in range(0, len(bits), 8)]
    assert version == 1
    assert data == [0x10, 0x20, 0x0C, 0x56, 0x61, 0x80, 0xEC, 0x11, 0xEC, 0x11, 0xEC, 0x11, 0xEC, 0x11, 0xEC, 0x11]
    assert enc.rs_remainder(data, 10) == [0xA5, 0x24, 0xD4, 0xC1, 0xED, 0x36, 0xC7, 0x87, 0x2C, 0x55]


def test_reed_solomon_generators_match_the_standard() -> None:
    # coefficients below the leading 1 of the generator polynomials of degree 7 and 10
    assert enc.rs_remainder([1], 7) == [127, 122, 154, 164, 11, 68, 117]
    assert enc.rs_remainder([1], 10) == [216, 194, 159, 111, 199, 94, 95, 113, 157, 193]


def test_interleaves_blocks_of_a_large_version() -> None:
    version, level = 10, LEVELS.index("Q")
    out = enc.codewords(version, level, [0] * 8 * enc._data_codewords(version, level))
    assert len(out) == enc._raw_modules(version) // 8


# ---------------------------------------------------------------- format and version information


def test_format_information_known_values() -> None:
    assert enc.format_bits(LEVELS.index("M"), 0) == 0b101010000010010
    assert enc.format_bits(LEVELS.index("L"), 0) == 0b111011111000100
    assert enc.format_bits(LEVELS.index("Q"), 0) == 0b011010101011111
    assert enc.format_bits(LEVELS.index("H"), 0) == 0b001011010001001
    assert enc.format_bits(LEVELS.index("M"), 5) == 0b100000011001110


@pytest.mark.parametrize("level", range(4))
@pytest.mark.parametrize("mask", range(8))
def test_format_information_is_a_bch_codeword(level: int, mask: int) -> None:
    rest = enc.format_bits(level, mask) ^ enc.FORMAT_MASK
    for shift in range(4, -1, -1):  # divisible by the generator polynomial
        if rest >> (shift + 10) & 1:
            rest ^= enc.FORMAT_POLY << shift
    assert rest == 0


def test_version_information_known_values() -> None:
    assert enc.version_bits(7) == 0b000111110010010100
    assert enc.version_bits(8) == 0b001000010110111100
    assert enc.version_bits(40) == 0b101000110001101001


def test_matrix_carries_its_format_bits() -> None:
    for level in "LMQH":
        m = qr_matrix("hello", level=level)
        bits = [m[8][i] for i in (0, 1, 2, 3, 4, 5, 7, 8)] + [m[7][8]] + [m[i][8] for i in (5, 4, 3, 2, 1, 0)]
        value = sum(int(b) << (14 - i) for i, b in enumerate(bits))  # read as the standard orders them
        mask = next(k for k in range(8) if enc.format_bits(LEVELS.index(level), k) == value)
        assert 0 <= mask < 8


# ---------------------------------------------------------------- shape of the symbol


@pytest.mark.parametrize("version", [1, 2, 6, 7, 10, 20, 40])
@pytest.mark.parametrize("level", list("LMQH"))
def test_size_follows_the_version(version: int, level: str) -> None:
    capacity = (enc._data_codewords(version, LEVELS.index(level)) * 8 - 4 - (8 if version < 10 else 16)) // 8
    assert size_of("a" * capacity, level) == 17 + 4 * version
    if version < 40:
        assert size_of("a" * (capacity + 1), level) > 17 + 4 * version


def test_finder_patterns_timing_and_dark_module() -> None:
    m = qr_matrix("https://example.com", level="Q")
    n = len(m)
    finder = [[(max(abs(x - 3), abs(y - 3)) not in (2, 4)) for x in range(7)] for y in range(7)]
    for ox, oy in ((0, 0), (n - 7, 0), (0, n - 7)):
        assert [list(m[oy + y][ox : ox + 7]) for y in range(7)] == finder
    assert all(m[6][x] == (x % 2 == 0) for x in range(8, n - 8))
    assert all(m[y][6] == (y % 2 == 0) for y in range(8, n - 8))
    assert m[n - 8][8]


def test_alignment_pattern_of_version_2() -> None:
    m = qr_matrix("https://example.com", level="Q")  # version 2: one alignment pattern centred at (18, 18)
    assert len(m) == 25
    ring = [m[16][x] for x in range(16, 21)] + [m[20][x] for x in range(16, 21)]
    ring += [m[y][16] for y in range(16, 21)] + [m[y][20] for y in range(16, 21)]
    assert all(ring)
    assert m[18][18]
    assert not m[17][17]


def test_picks_the_densest_mode() -> None:
    assert size_of("1" * 41, "L") == 21  # numeric: 41 in version 1-L
    assert size_of("1" * 42, "L") == 25
    assert size_of("A" * 25, "L") == 21  # alphanumeric: 25
    assert size_of("A" * 26, "L") == 25
    assert size_of("a" * 17, "L") == 21  # bytes: 17
    assert size_of("a" * 18, "L") == 25
    assert enc._payload("12345")[0] == enc.NUMERIC
    assert enc._payload("AB 12")[0] == enc.ALNUMERIC
    assert enc._payload("ab")[0] == enc.BYTE


def test_utf8_counts_bytes() -> None:
    mode, count, _ = enc._payload("ação 😀")
    assert mode == enc.BYTE
    assert count == len("ação 😀".encode())


def test_limits_and_errors() -> None:
    assert size_of("9" * 7089, "L") == 177
    assert size_of("a" * 2953, "L") == 177
    with pytest.raises(ValueError, match="too long for version 40 at level L"):
        qr_matrix("9" * 7090, level="L")
    with pytest.raises(ValueError, match="too long"):
        qr_matrix("a" * 2954, level="L")
    with pytest.raises(ValueError, match="too long for version 40 at level H"):
        qr_matrix("a" * 1274, level="H")
    with pytest.raises(ValueError, match="level"):
        qr_matrix("x", level="Z")
    with pytest.raises(ValueError, match="empty"):
        qr_matrix("")
    with pytest.raises(ValueError, match="Unicode"):
        qr_matrix("\ud800")


def test_is_deterministic_and_immutable() -> None:
    assert qr_matrix("hello") == qr_matrix("hello")
    assert qr_matrix("hello") != qr_matrix("hellp")
    assert isinstance(qr_matrix("hello"), tuple)
    assert isinstance(qr_matrix("hello")[0], tuple)


def test_masks_all_differ_and_penalty_picks_the_lowest() -> None:
    version, bits = enc._data_bits("hello", 1)
    cells, owned = enc._function_patterns(version)
    enc._place_data(cells, owned, enc.codewords(version, 1, bits))
    grids = [enc._with_mask(cells, owned, version, 1, m) for m in range(8)]
    assert len({tuple(map(tuple, g)) for g in grids}) == 8
    best = min(grids, key=enc.penalty)
    assert tuple(map(tuple, best)) == qr_matrix("hello")


def test_penalty_rules_on_a_line() -> None:
    assert enc._line_penalty(enc._runs("0" * 8)) == 3 + 3  # one run of 8: 3 + (8 - 5)
    assert enc._line_penalty(enc._runs("00001011101" + "0")) >= enc.PENALTY_FINDER  # 1:1:3:1:1 after 4 light
    assert enc._line_penalty(enc._runs("0101")) == 0


# ---------------------------------------------------------------- SVG and component


def attr(svg: str, name: str) -> str:
    found = re.search(rf'<svg [^>]*?\b{name}="([^"]*)"', svg)
    assert found
    return found.group(1)


def modules_from(svg: str, border: int) -> tuple[tuple[bool, ...], ...]:
    """Rebuild the matrix from the `<path>` of the SVG."""
    total = int(attr(svg, "viewBox").split()[2]) - 2 * border
    grid = [[False] * total for _ in range(total)]
    for x, y, w in re.findall(r"M(\d+) (\d+)h(\d+)v1h-\d+z", svg):
        for i in range(int(w)):
            grid[int(y) - border][int(x) - border + i] = True
    return tuple(tuple(r) for r in grid)


@pytest.mark.parametrize("text", ["hi", "https://example.com/a?b=1", "ação ☃", "12345678901234567890"])
def test_svg_path_is_the_matrix(text: str) -> None:
    assert modules_from(qr_svg(text, border=2), 2) == qr_matrix(text)


def test_svg_is_well_formed_and_escaped() -> None:
    svg = qr_svg("hello", label='<script>alert("x")</script>', size=100)
    assert attr(svg, "aria-label") == "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;"
    assert attr(svg, "role") == "img"
    assert attr(svg, "width") == "100"
    assert attr(svg, "shape-rendering") == "crispEdges"
    assert "<script" not in svg
    assert attr(svg, "viewBox") == f"0 0 {21 + 8} {21 + 8}"
    assert svg.count("<svg") == 1
    assert svg.endswith("</svg>")


def test_svg_colours_and_border_are_validated() -> None:
    assert 'fill="#123456"' in qr_svg("a", color="#123456")
    for bad in ('red" onload="x', "url(x);y", "<b>"):
        with pytest.raises(ValueError, match="CSS colour"):
            qr_svg("a", color=bad)
    with pytest.raises(ValueError, match="border"):
        qr_svg("a", border=-1)
    with pytest.raises(ValueError, match="border"):
        qr_svg("a", border=99)


def test_qrcode_default_label_never_holds_the_content() -> None:
    node = QRCode("WIFI:T:WPA;S:home;P:topsecret;;")
    markup = node.props["html"]
    assert 'aria-label="QR code"' in markup
    assert "topsecret" not in markup
    assert 'aria-label="Menu"' in QRCode("x", label="Menu").props["html"]
    assert "var(--qr-dark)" in markup
    assert "var(--qr-light)" in markup


def test_qrcode_custom_colours_and_size() -> None:
    markup = QRCode("x", color="#102030", background="white", size=200).props["html"]
    assert 'fill="#102030"' in markup
    assert 'fill="white"' in markup
    assert 'width="200"' in markup
    with pytest.raises(ValueError, match="size"):
        QRCode("x", size=0)


def test_wifi_text_escapes_special_characters() -> None:
    assert wifi_qr("home", "pw") == "WIFI:T:WPA;S:home;P:pw;;"
    assert wifi_qr("a\\b;c", 'p"q,r:s') == 'WIFI:T:WPA;S:a\\\\b\\;c;P:p\\"q\\,r\\:s;;'
    assert wifi_qr("open", security="nopass") == "WIFI:T:nopass;S:open;;"
    with pytest.raises(ValueError, match="security"):
        wifi_qr("a", "b", "WPA9")
    with pytest.raises(ValueError, match="empty"):
        wifi_qr("")


# ---------------------------------------------------------------- a real decoder, when the machine has one


@pytest.mark.parametrize("text", ["hello", "https://example.com", "ação ☃ 😀", "1234567890" * 20])
def test_decodes_back_with_opencv(text: str) -> None:
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    m = np.array(qr_matrix(text), dtype=np.uint8)
    image = np.pad(np.kron(1 - m, np.ones((8, 8), dtype=np.uint8)) * 255, 32, constant_values=255)
    decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(image)
    assert decoded == text
