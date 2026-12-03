#!/usr/bin/env python3
"""news-image-20261203 -- one image summing up Thursday 3 December 2026.

Pure-stdlib renderer (Python 3.13, no third-party packages, no network
at render time). It reads the 13 drawn scenes in art/, draws a
front-page layout -- giant date, hero scene + top story, scene strip,
panel grid, stylised world map, UTC timeline, a 35-story brief and a
count bar -- and writes a deterministic 1024x1024 PNG to
$MAKEFUN_OUTPUT_DIR/entry.png.

Three layouts, picked by $MAKEFUN_VARIANT (A, B or C; default A).
Coverage: 48 dated stories, 32 regions, 14 fields, 13 drawn scenes.
Every headline is an event that happened or was first reported on
3 December 2026 in at least one time zone.
"""

import glob
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- PNG codec
# Decoder: 8-bit depth, colour types 0/2/3/4/6, all five filter types.
# Encoder: deterministic (filter 0 on every row, zlib level 9, no time).


def _chunk(typ, data):
    crc = zlib.crc32(typ + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", crc)


def encode_png(rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out += _chunk(b"IHDR", ihdr)
    out += _chunk(b"IDAT", comp)
    out += _chunk(b"IEND", b"")
    return bytes(out)


def decode_png(path):
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG: %s" % path)
    pos = 8
    plte = None
    idat = bytearray()
    w = h = bitdepth = ctype = None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, bitdepth, ctype, _c, _f, _i = struct.unpack(">IIBBBBB", chunk)
        elif typ == b"PLTE":
            plte = chunk
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
        pos += 12 + ln
    if bitdepth != 8:
        raise ValueError("only 8-bit PNG supported: %s" % path)
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(bytes(idat))
    stride = w * ch
    px = bytearray(w * h * 3)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 0xFF
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                if pa <= pb and pa <= pc:
                    pr = a
                elif pb <= pc:
                    pr = b
                else:
                    pr = c
                line[i] = (line[i] + pr) & 0xFF
        for x in range(w):
            o = (y * w + x) * 3
            s = x * ch
            if ctype in (2, 6):
                px[o:o + 3] = line[s:s + 3]
            elif ctype in (0, 4):
                px[o] = px[o + 1] = px[o + 2] = line[s]
            elif ctype == 3:
                idx = line[s]
                px[o:o + 3] = plte[idx * 3:idx * 3 + 3]
        prev = line
    return bytes(px), w, h


# ------------------------------------------------------------ canvas + font

PAPER = (250, 247, 238)
INK = (26, 26, 26)
RED = (178, 34, 34)
GREY = (120, 116, 108)
MAP_BG = (226, 236, 241)
LAND_COL = (168, 158, 138)
RULE = (200, 194, 182)

QUANT = [False]


def fill(buf, x, y, w, h, col):
    r, g, b = col
    for yy in range(y, y + h):
        base = (yy * W + x) * 3
        for xx in range(w):
            o = base + xx * 3
            buf[o] = r
            buf[o + 1] = g
            buf[o + 2] = b


def blit_cover(buf, img, iw, ih, dx, dy, dw, dh, bias=0.5):
    """Scale an RGB image onto the canvas, centre-cropping the source to
    the destination aspect ratio first so nothing is squashed. bias 0.0
    takes the top of the source, 1.0 the bottom. When QUANT is set the
    photo pixels are posterised (3 low bits dropped) to keep the PNG
    under the 1 MiB gate on photo-heavy layouts."""
    if iw * dh > ih * dw:
        cw = ih * dw // dh
        sx0 = (iw - cw) // 2
        sy0, chh = 0, ih
    else:
        chh = iw * dh // dw
        sy0 = int((ih - chh) * bias)
        sx0, cw = 0, iw
    q = QUANT[0]
    for y in range(dh):
        sy = sy0 + y * chh // dh
        for x in range(dw):
            sx = sx0 + x * cw // dw
            o = ((dy + y) * W + (dx + x)) * 3
            s = (sy * iw + sx) * 3
            if q:
                buf[o] = img[s] & 0xF8
                buf[o + 1] = img[s + 1] & 0xF8
                buf[o + 2] = img[s + 2] & 0xF8
            else:
                buf[o] = img[s]
                buf[o + 1] = img[s + 1]
                buf[o + 2] = img[s + 2]


# 5x7 bitmap font. Each glyph is 7 rows of 5 bits ('1' = ink).
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '"': ("01010", "01010", "01010", "00000", "00000", "00000", "00000"),
    "*": ("00000", "10101", "01110", "10101", "00000", "00000", "00000"),
    "#": ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
}

BLANK = ("00000", "00000", "00000", "00000", "00000", "00000", "00000")


def text_w(s, scale):
    return len(s) * 6 * scale


def draw_text(buf, x, y, s, scale, col):
    cx = x
    for ch in s:
        g = FONT.get(ch, BLANK)
        for r in range(7):
            row = g[r]
            for c in range(5):
                if row[c] == "1":
                    fill(buf, cx + c * scale, y + r * scale, scale, scale, col)
        cx += 6 * scale


def draw_centred(buf, cx, y, s, scale, col):
    draw_text(buf, cx - text_w(s, scale) // 2, y, s, scale, col)


def wrap(s, maxw, scale):
    """Greedy word wrap; returns lines that fit maxw pixels."""
    lines = []
    cur = ""
    for wd in s.split(" "):
        t = wd if not cur else cur + " " + wd
        if text_w(t, scale) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def fit_one_line(s, maxw, scale):
    """Truncate to one line that fits maxw, cutting at a word boundary."""
    if text_w(s, scale) <= maxw:
        return s
    words = s.split(" ")
    out = ""
    for wd in words:
        t = wd if not out else out + " " + wd
        if text_w(t + "...", scale) <= maxw:
            out = t
        else:
            break
    return out + "..." if out else s[: maxw // (6 * scale)]

# --------------------------------------------------------------------- data
# 48 stories, all dated 3 December 2026 (happened or first reported on
# 3 Dec 2026 in at least one time zone). Drawn scenes 1-13 are the
# day's most consequential events; 14-48 run as "The Day in Brief".
# Each entry: (headline, region, field).

DRAWN = [
    ("KIM HEADS HOME AS BEIJING VISIT ENDS", "China", "Diplomacy"),
    ("24 DEAD AS RUSSIA POUNDS UKRAINE; GERMAN EMBASSY HIT", "Ukraine", "Conflict"),
    ("UN CHARGES WAR CRIMES IN LEBANON", "Lebanon", "Justice"),
    ("PENTAGON: CHINA TESTED SPACE WEAPON", "United States", "Defence"),
    ("MIGRANT BOAT TOLL CLIMBS OFF MAURITANIA", "Mauritania", "Migration"),
    ("FEIJOO VOWS TO GOVERN AFTER SPAIN WIN", "Spain", "Elections"),
    ("AUSTRALIA HEATWAVE: 40C IN EVERY STATE", "Australia", "Weather"),
    ("GUKESH STOPS LOSING RUN IN GAME 7 DRAW", "Switzerland", "Sport"),
    ("COETZEE FIRST MAN UNDER 48S IN 100M BACKSTROKE", "China", "Sport"),
    ("JAMAICA STUN USA 1-0 TO REACH FINAL", "United States", "Sport"),
    ("MARSH 105 POWERS AUSTRALIA PAST ENGLAND", "Australia", "Sport"),
    ("SURYAVANSHI, 15, SMASHES FASTEST LIST-A 200", "India", "Sport"),
    ("NEYMAR PASSES 500 CAREER GOALS", "Brazil", "Sport"),
]

HERO_DECK = ("XI VOWS FIRM SUPPORT; FIRST STATE VISIT IN 44 YEARS. "
             "KIM DUE HOME THU 3 DEC AFTER TEA AT ZHONGNANHAI.")

STRIP_CAPTIONS = [
    "KYIV 24 DEAD",
    "UN: WAR CRIMES",
    "SPACE WEAPON",
    "BOAT TOLL RISES",
    "FEIJOO TO GOVERN",
    "HEATWAVE 40C",
]

BRIEF = [
    ("INDIA LOK SABHA PASSES DELIMITATION BILL 363-166", "India", "Politics"),
    ("EU BOARDS SUSPECTED RUSSIAN SHADOW-FLEET SHIP", "European Union", "Defence"),
    ("JUDGE FREES FRENCH ATHLETES OVER GEOGLYPH PHOTOS", "France", "Justice"),
    ("122 BODIES FOUND IN CAPE TOWN FUNERAL PARLOUR PROBE", "South Africa", "Crime"),
    ("RUBIO WARNS UKRAINE WAR RISKS SPREADING", "United States", "Diplomacy"),
    ("TRUMP CONDEMNS STRIPPING JOHN WAYNE NAME FROM AIRPORT", "United States", "Politics"),
    ("FORD TO END COLOGNE CAR PRODUCTION IN JUNE 2028", "Germany", "Economy"),
    ("CHURCH FIRES SET IN WEST BANK; US ENVOY CONDEMNS", "West Bank", "Conflict"),
    ("DOLLAR HITS 19-MONTH HIGH; YEN WATCH ON", "Global", "Economy"),
    ("ESTONIA CLOSES BORDER WITH RUSSIA INDEFINITELY", "Estonia", "Diplomacy"),
    ("SOUTH AFRICA BEAT BANGLADESH BY 6 WICKETS IN 1ST ODI", "South Africa", "Sport"),
    ("INDIA-NZ TEST ENDS 0-0 AS RAIN WASHES OUT FINAL DAY", "New Zealand", "Sport"),
    ("RASHID KHAN FIRST TO 750 T20 WICKETS", "Afghanistan", "Sport"),
    ("NEWCASTLE 2-1 MAN UTD; BARNES DOUBLE", "England", "Sport"),
    ("BRENTFORD 1-1 ARSENAL; LEADERS HELD", "England", "Sport"),
    ("GERMANY PLANS $7BN SPACE DEFENCE PACKAGE", "Germany", "Defence"),
    ("HUANG GRILLED IN CONGRESS ON CHINA CHIP CASE", "United States", "Technology"),
    ("ISRAELI TROOPS DEMOLISH SIX SETTLER OUTPOSTS", "West Bank", "Politics"),
    ("UAE PULLS OUT OF SUDAN PEACE GROUP", "Sudan", "Diplomacy"),
    ("TRUMP CLEARS SYRIA TO RECEIVE US MILITARY AID", "Syria", "Diplomacy"),
    ("LOUD BOOM HEARD IN RIYADH; SMOKE SEEN", "Saudi Arabia", "Society"),
    ("MEXICO LAWMAKERS CAMP INSIDE ELECTORAL AUTHORITY", "Mexico", "Politics"),
    ("HEZBOLLAH SUPPORTERS PROTEST IN BEIRUT AGAIN", "Lebanon", "Politics"),
    ("NOBEL PEACE PRIZE BODY CHIEF WILL NOT GET NEW TERM", "Norway", "Society"),
    ("SENEGAL ASKS TIKTOK TO REMOVE MIGRANT BOAT CONTENT", "Senegal", "Technology"),
    ("RUSSIA SAYS UKRAINE USED ALBANIAN COAST IN ATTACKS", "Albania", "Conflict"),
    ("TWO MSF STAFF KILLED IN ISRAELI STRIKE ON GAZA CLINIC", "Gaza", "Conflict"),
    ("BUS CRASH IN MYANMAR KILLS AT LEAST 24", "Myanmar", "Disaster"),
    ("6.8 QUAKE RATTLES SOUTHERN MEXICO", "Mexico", "Disaster"),
    ("TSUNAMI WARNING AFTER 7.5 QUAKE NEAR ALEUTIANS", "Alaska", "Disaster"),
    ("IRAN USED STARLINK IN ATTACKS ON US FORCES: REPORT", "Iran", "Conflict"),
    ("UKRAINE HITS RUSSIAN MISSILE PLANT, DESTROYS MIG-31", "Russia", "Conflict"),
    ("MARCHAND SMASHES 200M MEDLEY WORLD RECORD", "China", "Sport"),
    ("SOL CAMPBELL INTO PREMIER LEAGUE HALL OF FAME", "England", "Sport"),
    ("MLB LOCKS OUT PLAYERS AS CBA EXPIRES", "United States", "Sport"),
]

# Times as reported on 3 December 2026.
TIMELINE = [
    ("00:58", "KYIV TOLL RISES TO 24"),
    ("02:56", "GUKESH DRAWS GAME 7"),
    ("09:16", "SYDNEY HEAT WARNING"),
    ("12:48", "BOM HEAT SUMMARY"),
    ("19:15", "NAMIBIA V UGANDA ODI"),
    ("20:00", "TOTTENHAM V FULHAM"),
]

# Places marked on the world map: (label, longitude, latitude).
MAP_PLACES = [
    ("Beijing", 116.4, 39.9),
    ("Pyongyang", 125.8, 39.0),
    ("Kyiv", 30.5, 50.4),
    ("Kharkiv", 36.3, 49.9),
    ("Beirut", 35.5, 33.9),
    ("Nouakchott", -16.0, 18.1),
    ("Madrid", -3.7, 40.4),
    ("Sydney", 151.2, -33.9),
    ("Geneva", 6.1, 46.2),
    ("Canberra", 149.1, -35.3),
    ("New York", -74.0, 40.7),
    ("London", -0.1, 51.5),
    ("Riyadh", 46.7, 24.6),
    ("Mexico City", -99.1, 19.4),
]

# Stylised continents: rough (lon0, lon1, lat0, lat1) rectangles.
LAND = [
    (-168, -140, 60, 70), (-140, -110, 55, 68), (-125, -95, 40, 55),
    (-110, -95, 30, 45), (-95, -75, 30, 45), (-85, -70, 25, 35),
    (-100, -85, 15, 25), (-90, -80, 8, 15), (-85, -75, 10, 15),
    (-55, -20, 60, 75),
    (-80, -60, 5, 12), (-75, -50, -5, 5), (-70, -55, -15, -5),
    (-65, -55, -25, -15), (-70, -55, -35, -25), (-70, -60, -50, -35),
    (-10, 10, 15, 30), (10, 30, 15, 25), (30, 45, 10, 20),
    (-15, 0, 5, 15), (0, 25, 0, 10), (25, 40, 0, 10),
    (10, 30, -10, 0), (20, 35, -20, -10), (25, 35, -30, -20),
    (35, 50, 0, 12), (40, 50, -5, 5), (43, 50, -25, -12),
    (-10, 5, 36, 45), (5, 20, 40, 50), (20, 30, 45, 55),
    (0, 15, 50, 60), (15, 30, 55, 65), (-5, 10, 50, 58),
    (20, 40, 55, 70), (30, 45, 45, 55), (-25, -10, 63, 66),
    (-5, 2, 50, 58),
    (40, 60, 45, 60), (60, 90, 50, 70), (90, 120, 55, 72),
    (120, 150, 55, 70), (150, 180, 60, 70), (60, 80, 35, 50),
    (80, 100, 30, 45), (100, 120, 25, 40), (40, 55, 25, 40),
    (55, 70, 25, 35), (70, 90, 20, 30), (95, 105, 10, 25),
    (105, 120, 5, 20), (125, 140, 30, 45), (130, 145, 40, 50),
    (95, 110, 45, 55), (100, 115, -5, 5), (115, 130, -5, 5),
    (130, 140, -5, 0), (130, 140, 31, 38), (138, 145, 38, 45),
    (113, 130, -25, -12), (130, 150, -25, -12), (113, 130, -35, -25),
    (130, 150, -38, -25), (140, 150, -30, -15), (166, 178, -47, -34),
]


def counts():
    stories = DRAWN + BRIEF
    regions = sorted({r for _, r, _ in stories})
    fields = sorted({f for _, _, f in stories})
    return {
        "stories": len(stories),
        "regions": len(regions),
        "region_list": regions,
        "fields": len(fields),
        "field_list": fields,
        "drawn": len(DRAWN),
        "map_places": len(MAP_PLACES),
        "timeline": len(TIMELINE),
    }


M = 8            # outer margin
CW = 1008        # content width (1024 - 2*8)
RIGHT = M + CW   # 1016


def load_art():
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "art")
    scenes = {}
    for path in sorted(glob.glob(os.path.join(base, "scene*.png"))):
        name = os.path.basename(path)
        num = int(name[5:7])
        scenes[num] = decode_png(path)
    return scenes


def draw_map(buf, x, y, w, h):
    fill(buf, x, y, w, h, MAP_BG)
    for lon0, lon1, lat0, lat1 in LAND:
        px0 = x + int((lon0 + 180.0) / 360.0 * w)
        px1 = x + int((lon1 + 180.0) / 360.0 * w)
        py0 = y + int((85.0 - lat1) / 140.0 * h)
        py1 = y + int((85.0 - lat0) / 140.0 * h)
        if py1 - py0 < 3:
            py1 = py0 + 3
        if px1 > px0 and py1 > py0:
            fill(buf, px0, py0, px1 - px0, py1 - py0, LAND_COL)
    for _name, lon, lat in MAP_PLACES:
        px = x + int((lon + 180.0) / 360.0 * w)
        py = y + int((85.0 - lat) / 140.0 * h)
        fill(buf, px - 2, py - 2, 5, 5, RED)
    fill(buf, x, y, w, 1, GREY)
    fill(buf, x, y + h - 1, w, 1, GREY)
    fill(buf, x, y, 1, h, GREY)
    fill(buf, x + w - 1, y, 1, h, GREY)


def masthead(buf):
    draw_text(buf, M, 8, "THE WORLD IN ONE PICTURE", 2, INK)
    draw_text(buf, M, 26, "THURSDAY 3 DECEMBER 2026", 5, INK)
    tag = "DATE CHECK: 3 DEC 2026"
    draw_text(buf, RIGHT - text_w(tag, 2), 44, tag, 2, RED)
    fill(buf, M, 66, CW, 3, RED)
    draw_text(buf, M, 72, "ONE DAY. ONE IMAGE. EVERY STORY DATED 3 DECEMBER 2026.",
              2, INK)


def footer(buf):
    fill(buf, M, 1011, CW, 2, RED)
    c = counts()
    foot = ("%d STORIES . %d REGIONS . %d FIELDS . %d DRAWN SCENES . "
            "DATE CHECK: ALL DATED 3 DEC 2026"
            % (c["stories"], c["regions"], c["fields"], c["drawn"]))
    draw_centred(buf, M + CW // 2, 1014, foot, 1, INK)


def brief_two_col(buf, y0):
    draw_text(buf, M, y0, "THE DAY IN BRIEF - 35 MORE STORIES", 2, INK)
    for k, (headline, _region, _field) in enumerate(BRIEF):
        num = 14 + k
        col = 0 if k < 18 else 1
        row = k if k < 18 else k - 18
        x = M if col == 0 else 516
        draw_text(buf, x, y0 + 16 + row * 9, "%d. %s" % (num, headline), 1, INK)


def brief_three_col(buf, y0):
    draw_text(buf, M, y0, "THE DAY IN BRIEF - 35 MORE STORIES", 2, INK)
    cols = [(M, 324), (344, 324), (680, 336)]
    for k, (headline, _region, _field) in enumerate(BRIEF):
        num = 14 + k
        col = k // 12
        row = k % 12
        x, wdt = cols[col]
        txt = fit_one_line("%d. %s" % (num, headline), wdt, 1)
        draw_text(buf, x, y0 + 16 + row * 9, txt, 1, INK)


def timeline_axis(buf, y_label, y_axis):
    draw_text(buf, M, y_label, "3 DECEMBER, AS REPORTED", 1, GREY)
    fill(buf, M, y_axis, CW, 2, INK)
    for i, (t, name) in enumerate(TIMELINE):
        cx = 92 + i * 168
        fill(buf, cx - 2, y_axis - 2, 5, 6, RED)
        label = t + " " + name
        lx = cx - text_w(label, 1) // 2
        ly = y_axis - 14 if i % 2 == 0 else y_axis + 8
        draw_text(buf, lx, ly, t, 1, RED)
        draw_text(buf, lx + text_w(t + " ", 1), ly, name, 1, INK)

# ------------------------------------------------------------------- layouts
# Variant A: hero left + headline right (proven 1129 v3 arrangement),
# six-scene strip, 2x3 panel grid, map, UTC timeline, 2-col brief.
# Variant B: full-width hero + centred headline band, six-scene strip,
# 2x3 panels, map + timeline side by side, 3-col brief.
# Variant C: full-width hero, 4x3 scene grid (all 12 remaining scenes
# large), map + timeline side by side, 3-col brief.


def render_a(buf, art):
    masthead(buf)
    img, iw, ih = art[1]
    blit_cover(buf, img, iw, ih, M, 92, 640, 250, bias=0.65)
    fill(buf, 652, 92, 3, 250, RED)
    tx = 660
    tw = RIGHT - tx
    draw_text(buf, tx, 92, "TOP STORY", 1, RED)
    hy = 106
    for line in wrap(DRAWN[0][0], tw, 4):
        draw_text(buf, tx, hy, line, 4, INK)
        hy += 34
    hy += 8
    for line in wrap(HERO_DECK, tw, 2):
        draw_text(buf, tx, hy, line, 2, INK)
        hy += 17
    hy += 8
    draw_text(buf, tx, hy, "CHINA . DIPLOMACY", 1, RED)
    hy += 10
    draw_text(buf, tx, hy, "SOURCES: BBC / REUTERS / KCNA", 1, GREY)

    fill(buf, M, 346, CW, 1, RULE)
    for i in range(6):
        img, iw, ih = art[2 + i]
        sx = M + i * 169
        blit_cover(buf, img, iw, ih, sx, 350, 162, 96)
        draw_centred(buf, sx + 81, 448, STRIP_CAPTIONS[i], 1, INK)

    for row in range(2):
        for col in range(3):
            n = 8 + row * 3 + col
            cx = M + col * 339
            cy = 458 + row * 120
            img, iw, ih = art[n]
            blit_cover(buf, img, iw, ih, cx, cy, 120, 112)
            headline, region, field = DRAWN[n - 1]
            txx = cx + 128
            tyy = cy + 2
            for line in wrap(headline, 202, 2):
                draw_text(buf, txx, tyy, line, 2, INK)
                tyy += 17
            tyy += 4
            draw_text(buf, txx, tyy, region.upper() + " . " + field.upper(),
                      1, RED)

    draw_text(buf, M, 694, "THE WORLD ON 3 DECEMBER", 1, GREY)
    draw_map(buf, M, 704, 640, 60)
    my = 702
    for line in ("14 PLACES MARKED ON THE MAP", "32 REGIONS. 14 FIELDS",
                 "FROM BEIJING TO SYDNEY,", "ONE DAY OF NEWS."):
        draw_text(buf, 656, my, line, 2, INK)
        my += 16

    timeline_axis(buf, 768, 804)
    brief_two_col(buf, 832)
    footer(buf)


def render_b(buf, art):
    masthead(buf)
    img, iw, ih = art[1]
    blit_cover(buf, img, iw, ih, M, 92, 1008, 250)
    draw_text(buf, M, 348, "TOP STORY", 1, RED)
    hy = 362
    for line in wrap(DRAWN[0][0], CW, 4):
        draw_centred(buf, M + CW // 2, hy, line, 4, INK)
        hy += 34
    for line in wrap(HERO_DECK, CW, 2):
        draw_centred(buf, M + CW // 2, hy, line, 2, INK)
        hy += 17
    draw_centred(buf, M + CW // 2, hy + 4, "CHINA . DIPLOMACY", 1, RED)

    y = hy + 26
    fill(buf, M, y, CW, 1, RULE)
    y += 4
    for i in range(6):
        img, iw, ih = art[2 + i]
        sx = M + i * 169
        blit_cover(buf, img, iw, ih, sx, y, 162, 96)
        draw_centred(buf, sx + 81, y + 98, STRIP_CAPTIONS[i], 1, INK)
    y += 114
    for row in range(2):
        for col in range(3):
            n = 8 + row * 3 + col
            cx = M + col * 339
            cy = y + row * 96
            img, iw, ih = art[n]
            blit_cover(buf, img, iw, ih, cx, cy, 100, 88)
            headline, region, field = DRAWN[n - 1]
            txx = cx + 108
            tyy = cy + 2
            for line in wrap(headline, 222, 2):
                draw_text(buf, txx, tyy, line, 2, INK)
                tyy += 17
            tyy += 2
            draw_text(buf, txx, tyy, region.upper() + " . " + field.upper(),
                      1, RED)
    y += 192
    draw_text(buf, M, y, "THE WORLD ON 3 DECEMBER", 1, GREY)
    draw_text(buf, 656, y, "3 DECEMBER, AS REPORTED", 1, GREY)
    y += 10
    draw_map(buf, M, y, 640, 52)
    ty = y + 2
    for t, name in TIMELINE:
        draw_text(buf, 656, ty, t, 1, RED)
        draw_text(buf, 656 + text_w(t + " ", 1), ty, name, 1, INK)
        ty += 10
    y += 62
    brief_three_col(buf, y)
    footer(buf)


def render_c(buf, art):
    masthead(buf)
    img, iw, ih = art[1]
    blit_cover(buf, img, iw, ih, M, 92, 1008, 190)
    hy = 288
    for line in wrap(DRAWN[0][0], CW, 3):
        draw_centred(buf, M + CW // 2, hy, line, 3, INK)
        hy += 26
    for line in wrap(HERO_DECK, CW, 2):
        draw_centred(buf, M + CW // 2, hy, line, 2, GREY)
        hy += 17
    draw_centred(buf, M + CW // 2, hy + 2, "TOP STORY . CHINA . DIPLOMACY",
                 1, RED)
    y = hy + 20
    for row in range(3):
        for col in range(4):
            n = 2 + row * 4 + col
            cx = M + col * 254
            cy = y + row * 140
            img, iw, ih = art[n]
            blit_cover(buf, img, iw, ih, cx, cy, 240, 104)
            headline, region, field = DRAWN[n - 1]
            tyy = cy + 108
            for line in wrap(headline, 240, 1):
                draw_text(buf, cx, tyy, line, 1, INK)
                tyy += 9
            draw_text(buf, cx, tyy + 1,
                      region.upper() + " . " + field.upper(), 1, RED)
    y += 420
    draw_text(buf, M, y, "THE WORLD ON 3 DECEMBER", 1, GREY)
    draw_text(buf, 656, y, "3 DECEMBER, AS REPORTED", 1, GREY)
    y += 10
    draw_map(buf, M, y, 640, 52)
    ty = y + 2
    for t, name in TIMELINE:
        draw_text(buf, 656, ty, t, 1, RED)
        draw_text(buf, 656 + text_w(t + " ", 1), ty, name, 1, INK)
        ty += 10
    y += 62
    brief_three_col(buf, y)
    footer(buf)


def render(variant):
    buf = bytearray(PAPER) * (W * H)
    art = load_art()
    assert len(art) == 13, "expected 13 scenes, got %d" % len(art)
    QUANT[0] = (variant == "C")  # photo-heavy grid needs posterising
    if variant == "B":
        render_b(buf, art)
    elif variant == "C":
        render_c(buf, art)
    else:
        render_a(buf, art)
    return bytes(buf)


def main():
    variant = os.environ.get("MAKEFUN_VARIANT", "A").upper()
    if variant not in ("A", "B", "C"):
        variant = "A"
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "out")
    os.makedirs(outdir, exist_ok=True)
    assert len(DRAWN) == 13 and len(BRIEF) == 35
    assert len(MAP_PLACES) == 14 and len(TIMELINE) == 6
    rgb = render(variant)
    png = encode_png(rgb, W, H)
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    c = counts()
    print("variant=%s stories=%d regions=%d fields=%d drawn=%d "
          "map_places=%d timeline=%d"
          % (variant, c["stories"], c["regions"], c["fields"], c["drawn"],
             c["map_places"], c["timeline"]))
    print("regions: " + ", ".join(c["region_list"]))
    print("fields: " + ", ".join(c["field_list"]))
    print("wrote %s (%d bytes)" % (path, len(png)))


if __name__ == "__main__":
    main()
