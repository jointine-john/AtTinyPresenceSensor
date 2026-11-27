#!/usr/bin/env python3
"""Stripboard layout for the presence sensor prototype.

Writes docs/images/stripboard-layout.svg and checks the layout against the
intended netlist: every pin must land on a strip segment of its own net, no
two nets may share a segment, and no hole may hold two leads.

    python3 hardware/gen_stripboard.py

Strips run left to right (rows A-P), holes are numbered 1-24 from the left,
viewed from the component side.
"""
import os
import sys
from collections import defaultdict

ROWS = "ABCDEFGHIJKLMNOP"
NCOLS = 24

# Track cuts: (row, column). The ATtiny84 sits across column 11.
CUTS = [(r, 11) for r in "CDEFGHI"]

# Wire links: (name, hole, hole). They join the strips at both ends.
LINKS = [
    ("L1", "A8", "C8"),     # pin 1 VCC to the 3V3 rail
    ("L2", "B14", "C14"),   # pin 14 GND to the GND rail
    ("L3", "I8", "J8"),     # SDA (pin 7) to the SDA strip
    ("L4", "H14", "K14"),   # SCL (pin 9) to the SCL strip
    ("L5", "H7", "L7"),     # radar enable (pin 6) to the MOSFET gate strip
    ("L6", "A24", "M24"),   # 3V3 rail to the MOSFET source strip
    ("L7", "B1", "O1"),     # GND rail to the lower GND strip
]

# Parts: ref -> (kind, value, [(hole, pin label, net)])
# kind: r, c, cpol (polarised capacitor), header, socket, fet, wires
PARTS = {
    "U1": ("socket", "ATtiny84A", [
        ("C10", "1", "3V3"), ("D10", "2", "PB0"), ("E10", "3", "PB1"),
        ("F10", "4", "RESET"), ("G10", "5", "PB2"), ("H10", "6", "RADAR_EN"),
        ("I10", "7", "SDA"),
        ("I13", "8", "TX_DATA"), ("H13", "9", "SCL"), ("G13", "10", "RADAR_OUT"),
        ("F13", "11", "PIR_OUT"), ("E13", "12", "DIV_EN"), ("D13", "13", "BAT_ADC"),
        ("C13", "14", "GND"),
    ]),
    "C1": ("c", "100 nF", [("B9", "", "GND"), ("C9", "", "3V3")]),
    "C2": ("cpol", "10 µF", [("A15", "+", "3V3"), ("B15", "", "GND")]),
    "C3": ("cpol", "100 µF", [("N22", "+", "RADAR_VCC"), ("O22", "", "GND")]),
    "C4": ("c", "100 nF", [("C18", "", "GND"), ("D18", "", "BAT_ADC")]),
    "R1": ("r", "220 k", [("D17", "", "BAT_ADC"), ("P17", "", "BAT+")]),
    "R2": ("r", "100 k", [("D16", "", "BAT_ADC"), ("E16", "", "DIV_EN")]),
    "R3": ("r", "100 k", [("L21", "", "RADAR_EN"), ("M21", "", "3V3")]),
    "R4": ("r", "10 k", [("A6", "", "3V3"), ("F6", "", "RESET")]),
    "Q1": ("fet", "AO3401A", [
        ("L20", "G", "RADAR_EN"), ("M20", "S", "3V3"), ("N20", "D", "RADAR_VCC"),
    ]),
    "J1": ("header", "ISP / radar UART", [
        ("B2", "GND", "GND"), ("C2", "VCC", "3V3"), ("D2", "R-TX", "PB0"),
        ("E2", "R-RX", "PB1"), ("F2", "RST", "RESET"),
    ]),
    "J2": ("header", "ISP", [
        ("I15", "MISO", "TX_DATA"), ("J15", "MOSI", "SDA"), ("K15", "SCK", "SCL"),
    ]),
    "PWR": ("wires", "3.3 V in", [("A4", "+", "3V3"), ("B4", "−", "GND")]),
    "Radar": ("wires", "LD2410S", [
        ("D5", "TX", "PB0"), ("E5", "RX", "PB1"),
        ("G19", "OT1", "RADAR_OUT"), ("N19", "3V3", "RADAR_VCC"), ("O19", "GND", "GND"),
    ]),
    "PIR": ("wires", "AM312", [
        ("A18", "VCC", "3V3"), ("B18", "GND", "GND"), ("F18", "OUT", "PIR_OUT"),
    ]),
    "STX882": ("wires", "433 MHz", [
        ("A21", "VCC", "3V3"), ("B21", "GND", "GND"), ("I21", "DATA", "TX_DATA"),
    ]),
    "SHT40": ("wires", "breakout", [
        ("A22", "VIN", "3V3"), ("B22", "GND", "GND"), ("J22", "SDA", "SDA"),
        ("K22", "SCL", "SCL"),
    ]),
    "VEML7700": ("wires", "breakout", [
        ("A23", "VIN", "3V3"), ("B23", "GND", "GND"), ("J23", "SDA", "SDA"),
        ("K23", "SCL", "SCL"),
    ]),
    "BAT": ("wires", "2×AA", [("O24", "−", "GND"), ("P24", "+", "BAT+")]),
}


def hole(h):
    return ROWS.index(h[0]), int(h[1:])


def segment(r, c):
    """Strip segment id for a hole: (row, index of the cut-bounded piece)."""
    k = sum(1 for (cr, cc) in CUTS if ROWS.index(cr) == r and cc < c)
    return (r, k)


def check():
    errors = []
    used = {}
    for name, a, b in LINKS:
        for h in (a, b):
            if h in used:
                errors.append(f"hole {h} used by {used[h]} and {name}")
            used[h] = name
    for ref, (_, _, pins) in PARTS.items():
        for h, _, _ in pins:
            if h in used:
                errors.append(f"hole {h} used by {used[h]} and {ref}")
            used[h] = ref
    for h in used:
        r, c = hole(h)
        if not 1 <= c <= NCOLS:
            errors.append(f"hole {h} off the board")
        if (ROWS[r], c) in CUTS:
            errors.append(f"hole {h} is a track cut")

    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for _, a, b in LINKS:
        parent[find(segment(*hole(a)))] = find(segment(*hole(b)))

    net_of_group = {}
    for ref, (_, _, pins) in PARTS.items():
        for h, label, net in pins:
            g = find(segment(*hole(h)))
            other = net_of_group.setdefault(g, net)
            if other != net:
                errors.append(f"{ref} {label or h} ({net}) shorted to {other} at {h}")
    groups = defaultdict(set)
    for g, net in net_of_group.items():
        groups[net].add(g)
    for net, gs in groups.items():
        if len(gs) > 1:
            errors.append(f"net {net} is split into {len(gs)} unconnected pieces")
    return errors, net_of_group, find


# --- Drawing ---------------------------------------------------------------

P = 30                 # hole pitch in px
X0, Y0 = 70, 150       # hole A1
W = X0 + (NCOLS - 1) * P + 230
H = Y0 + (len(ROWS) - 1) * P + 100

INK, MUTED, BLUE, RED = "#1f2328", "#57606a", "#0969da", "#cf222e"
WIRE_COLOURS = {"3V3": RED, "RADAR_VCC": "#bc4c00", "BAT+": "#8250df", "GND": INK}


def xy(h):
    r, c = hole(h)
    return X0 + (c - 1) * P, Y0 + r * P


def text_width(s, size):
    return len(s) * size * 0.6


def draw(net_of_group, find):
    out = []
    add = out.append
    add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
        f'height="{H}" font-family="Helvetica, Arial, sans-serif" font-size="12">')
    add('  <title>Presence sensor stripboard layout</title>')
    add(f'  <rect width="{W}" height="{H}" rx="8" fill="#ffffff"/>')
    bx, by = X0 - 22, Y0 - 22
    bw, bh = (NCOLS - 1) * P + 44, (len(ROWS) - 1) * P + 44
    add(f'  <rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="4" fill="#f3e9d2" stroke="#b59b6a"/>')
    for r, name in enumerate(ROWS):
        y = Y0 + r * P
        add(f'  <rect x="{bx + 4}" y="{y - 9}" width="{bw - 8}" height="18" rx="3" fill="#e2a868" opacity="0.55"/>')
        add(f'  <text x="{bx - 12}" y="{y + 4}" text-anchor="middle" fill="{MUTED}">{name}</text>')
    for c in range(1, NCOLS + 1):
        x = X0 + (c - 1) * P
        add(f'  <text x="{x}" y="{by + bh + 16}" text-anchor="middle" fill="{MUTED}" font-size="10">{c}</text>')
        for r in range(len(ROWS)):
            add(f'  <circle cx="{x}" cy="{Y0 + r * P}" r="3" fill="#ffffff" stroke="#9a7b4f"/>')

    # Track cuts
    for r, c in CUTS:
        x, y = xy(f"{r}{c}")
        add(f'  <path d="M{x - 7} {y - 7}l14 14M{x - 7} {y + 7}l14-14" stroke="{RED}" stroke-width="3" stroke-linecap="round"/>')

    # Part headings above the board, staggered so neighbours don't overlap.
    headings = []

    def heading(ref, value, x):
        headings.append((x, ref, value))

    # IC socket
    kind, value, pins = PARTS["U1"]
    x1, y1 = xy("C10")
    x2, y2 = xy("I13")
    add(f'  <rect x="{x1 - 10}" y="{y1 - 14}" width="{x2 - x1 + 20}" height="{y2 - y1 + 28}" rx="3" fill="#1f2328" opacity="0.9"/>')
    add(f'  <path d="M{(x1 + x2) / 2 - 8} {y1 - 14}a8 8 0 0 0 16 0" fill="#f3e9d2"/>')
    for h, label, _ in pins:
        x, y = xy(h)
        add(f'  <rect x="{x - 4}" y="{y - 4}" width="8" height="8" fill="#d4a72c"/>')
        tx = x + 13 if hole(h)[1] == 10 else x - 13
        add(f'  <text x="{tx}" y="{y + 3}" text-anchor="middle" font-size="9" fill="#ffffff">{label}</text>')
    add(f'  <text x="{(x1 + x2) / 2}" y="{(y1 + y2) / 2 + 4}" text-anchor="middle" font-size="10" fill="#ffffff" '
        f'transform="rotate(-90 {(x1 + x2) / 2} {(y1 + y2) / 2})">ATtiny84A</text>')
    heading("U1", value, (x1 + x2) / 2)

    # Wire links
    for name, a, b in LINKS:
        xa, ya = xy(a)
        xb, yb = xy(b)
        add(f'  <path d="M{xa} {ya}L{xb} {yb}" stroke="{BLUE}" stroke-width="4" stroke-linecap="round" opacity="0.85"/>')

    for ref, (kind, value, pins) in PARTS.items():
        if kind in ("r", "c", "cpol"):
            (xa, ya), (xb, yb) = xy(pins[0][0]), xy(pins[1][0])
            add(f'  <path d="M{xa} {ya}L{xb} {yb}" stroke="{MUTED}" stroke-width="2"/>')
            mx, my = (xa + xb) / 2, (ya + yb) / 2
            span = abs(yb - ya)
            if kind == "r":
                h_ = min(40, span - 8)
                add(f'  <rect x="{mx - 6}" y="{my - h_ / 2}" width="12" height="{h_}" rx="4" fill="#d9c7a0" stroke="#8a6d1d"/>')
            elif kind == "c":
                add(f'  <rect x="{mx - 8}" y="{my - 7}" width="16" height="14" rx="5" fill="#ddb34a" stroke="#8a6d1d"/>')
            else:
                add(f'  <circle cx="{mx}" cy="{my}" r="11" fill="#3b6fb6" stroke="#1d3f73"/>')
                px, py = xy([p for p in pins if p[1] == "+"][0][0])
                add(f'  <text x="{px + 9}" y="{py + 4}" font-size="11" font-weight="bold" fill="{INK}">+</text>')
            heading(ref, value, mx)
        elif kind == "fet":
            x, ya = xy(pins[0][0])
            _, yb = xy(pins[-1][0])
            add(f'  <rect x="{x - 9}" y="{ya - 10}" width="18" height="{yb - ya + 20}" rx="2" fill="#2d6a4f"/>')
            for h, label, _ in pins:
                hx, hy = xy(h)
                add(f'  <rect x="{hx - 3}" y="{hy + 3}" width="6" height="6" fill="#d4a72c"/>')
                add(f'  <text x="{hx}" y="{hy + 1}" text-anchor="middle" font-size="9" fill="#ffffff">{label}</text>')
            heading(ref, value, x)
        elif kind == "header":
            x, ya = xy(pins[0][0])
            _, yb = xy(pins[-1][0])
            add(f'  <rect x="{x - 11}" y="{ya - 13}" width="22" height="{yb - ya + 26}" rx="2" fill="#1f2328"/>')
            for h, label, _ in pins:
                hx, hy = xy(h)
                add(f'  <rect x="{hx - 4}" y="{hy - 4}" width="8" height="8" fill="#d4a72c"/>')
                add(f'  <text x="{hx + 14}" y="{hy + 4}" font-size="9" fill="{INK}" stroke="#f3e9d2" stroke-width="3" paint-order="stroke">{label}</text>')
            heading(ref, value, x)
        elif kind == "wires":
            xs = []
            for h, label, net in pins:
                hx, hy = xy(h)
                xs.append(hx)
                colour = WIRE_COLOURS.get(net, "#1a7f37")
                add(f'  <circle cx="{hx}" cy="{hy}" r="5" fill="{colour}"/>')
                add(f'  <text x="{hx + 7}" y="{hy - 6}" font-size="8" fill="{INK}" stroke="#f3e9d2" stroke-width="3" paint-order="stroke">{label}</text>')
            # Head the group over its rightmost column
            heading(ref, value, max(xs) if ref != "Radar" else xy("G19")[0])

    # Headings, staggered over up to four levels.
    headings.sort()
    levels = []
    for x, ref, value in headings:
        w = max(text_width(ref, 12), text_width(value, 10)) / 2 + 4
        for i, right in enumerate(levels):
            if x - w > right:
                levels[i] = x + w
                break
        else:
            i = len(levels)
            levels.append(x + w)
        y = 22 + i * 24
        add(f'  <text x="{x}" y="{y}" text-anchor="middle" font-weight="bold" font-size="12">{ref}</text>')
        add(f'  <text x="{x}" y="{y + 11}" text-anchor="middle" fill="{MUTED}" font-size="10">{value}</text>')
        add(f'  <path d="M{x} {y + 14}V{by - 2}" stroke="#d0d7de" stroke-width="1" stroke-dasharray="2 2"/>')

    # Net names down the right-hand side
    for r, name in enumerate(ROWS):
        y = Y0 + r * P
        right = net_of_group.get(find(segment(r, NCOLS)), "")
        left = net_of_group.get(find(segment(r, 1)), "")
        label = right if left == right else f"{left} | {right}"
        add(f'  <text x="{bx + bw + 10}" y="{y + 4}" fill="{BLUE}" font-size="11">{label}</text>')

    ly = by + bh + 44
    add(f'  <path d="M{X0 - 7} {ly - 11}l14 14M{X0 - 7} {ly + 3}l14-14" stroke="{RED}" stroke-width="3" stroke-linecap="round"/>')
    add(f'  <text x="{X0 + 14}" y="{ly}">track cut</text>')
    add(f'  <path d="M{X0 + 90} {ly - 4}h30" stroke="{BLUE}" stroke-width="4" stroke-linecap="round"/>')
    add(f'  <text x="{X0 + 130}" y="{ly}">wire link</text>')
    add(f'  <circle cx="{X0 + 210}" cy="{ly - 4}" r="5" fill="#1a7f37"/>')
    add(f'  <text x="{X0 + 222}" y="{ly}">flying lead to a module</text>')
    add(f'  <text x="{X0 + 380}" y="{ly}" fill="{MUTED}">Component side. Strips run left–right. Net names: left of cut | right of cut.</text>')
    add('</svg>')
    return "\n".join(out) + "\n"


def main():
    errors, net_of_group, find = check()
    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        sys.exit(1)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "docs", "images", "stripboard-layout.svg")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(draw(net_of_group, find))
    print("layout checks passed; wrote", os.path.relpath(path, root))


if __name__ == "__main__":
    main()
