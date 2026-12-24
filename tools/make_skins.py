#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Draws the skins that come with ESP on Fire. Only needed to change their artwork.

Needs: pip install playwright pillow numpy scipy, playwright install chromium, and the free fonts
       npm install @fontsource/orbitron @fontsource/cinzel @fontsource/bodoni-moda
Usage: python tools/make_skins.py FONT_FOLDER [SKIN ...]   (the node_modules/@fontsource folder; default: all skins)
"""
import base64
import json
import math
import random
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

W, H = 760, 520
SKINS = Path(__file__).resolve().parent.parent / "skins"

BODY = ("M215 118C160 112 120 140 100 200C70 290 45 400 62 448C78 494 130 496 165 455C195 420 215 392 255 386"
        "L505 386C545 392 565 420 595 455C630 496 682 494 698 448C715 400 690 290 660 200C640 140 600 112 545 118"
        "C510 122 490 132 460 132L300 132C270 132 250 122 215 118Z")
BUMPER = "M124 142C130 104 160 90 205 90L262 92Q275 93 275 106L275 128L215 120C178 117 148 122 124 142Z"
TRIGGER = "M150 84L158 46Q162 30 178 30L242 30Q258 30 260 46L264 84Z"
SLOT = (173, 42, 74, 18)
FACE = {"A": (545, 254), "B": (584, 215), "X": (506, 215), "Y": (545, 176)}
STICKS = {"left": (225, 215), "right": (455, 322)}
PAD = (305, 322)
CENTER = {"BACK": (335, 214), "GUIDE": (380, 172), "START": (425, 214)}
ARMS = {"UP": 0, "RIGHT": 90, "DOWN": 180, "LEFT": 270}
CROSS = "M-14 -42Q-14 -46 -10 -46H10Q14 -46 14 -42V-14H42Q46 -14 46 -10V10Q46 14 42 14H14V42Q14 46 10 46H-10Q-14 46 -14 42V14H-42Q-46 14 -46 10V-10Q-46 -14 -42 -14H-14Z"
ARM = "M-14 -42Q-14 -46 -10 -46H10Q14 -46 14 -42V-14L0 0L-14 -14Z"
ARROW = "M0 -37L7 -26H-7Z"
GLYPHS = {  # drawn around 0,0
    "BACK": '<path d="M4 -7L-4 0L4 7" fill="none" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>',
    "START": '<path d="M-6 -5H6M-6 0H6M-6 5H6" fill="none" stroke-width="2.4" stroke-linecap="round"/>',
    "GUIDE": '<path d="M-9 0L0 -9L9 0M-6 -2V8H6V-2" fill="none" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>',
}
NAMES = ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "UP", "DOWN", "LEFT", "RIGHT", "BACK", "START", "GUIDE"]


def mirror(content):
    return f'<g transform="translate({W} 0) scale(-1 1)">{content}</g>'


def side(name, content):
    return content if name[0] == "L" else mirror(content)


def side_x(name, x):
    return x if name[0] == "L" else W - x


def gear(cx, cy, r, teeth, attributes, hole=0.42, turn=0.0):
    points = []
    for i in range(teeth):
        for k, radius in ((-.32, .84), (-.2, 1), (.2, 1), (.32, .84)):
            a = (i + k) * 2 * math.pi / teeth + turn
            points.append(f"{cx + r * radius * math.cos(a):.1f} {cy + r * radius * math.sin(a):.1f}")
    h = r * hole
    return (f'<path fill-rule="evenodd" {attributes} d="M{"L".join(points)}Z'
            f'M{cx - h:.1f} {cy}a{h:.1f} {h:.1f} 0 1 0 {2 * h:.1f} 0a{h:.1f} {h:.1f} 0 1 0 {-2 * h:.1f} 0Z"/>')


class Skin:
    def prepare(self, draw):
        """For artwork that is computed once before drawing; draw(content) returns a picture in double size."""

    folder = name = background = text = accent = font = ""
    slot_empty = slot_full = "#000"
    defs = ""

    def label(self, x, y, s, size, fill, extra=""):
        return (f'<text x="{x}" y="{y + size * .36:.1f}" font-size="{size}" text-anchor="middle" fill="{fill}" '
                f'font-family="{self.font}" font-weight="700" {extra}>{s}</text>')

    def slots(self):
        """The trigger windows are cut out of the picture; the program draws the level behind it."""
        x, y, w, h = SLOT
        return "".join(f'<rect x="{a}" y="{y}" width="{w}" height="{h}" rx="6" fill="#000"/>' for a in (x, W - x - w))


class Cyberpunk(Skin):
    folder, name = "cyberpunk-neon", "Cyberpunk Neon"
    background, text, accent, font = "#070514", "#d6f7ff", "#ff2bd6", "Orbitron"
    slot_empty, slot_full = "#0d0b22", "#ff2bd6"
    colors = {"A": "#39ff9c", "B": "#ff3d6e", "X": "#2bd9ff", "Y": "#ffe23d"}
    defs = '''
    <linearGradient id="sky" x2="0" y2="1"><stop offset="0" stop-color="#05030f"/><stop offset=".55" stop-color="#1a0836"/>
      <stop offset=".78" stop-color="#4a0f5e"/><stop offset=".8" stop-color="#0b0420"/><stop offset="1" stop-color="#05030f"/></linearGradient>
    <linearGradient id="sun" x2="0" y2="1"><stop offset="0" stop-color="#ffe23d"/><stop offset="1" stop-color="#ff2bd6"/></linearGradient>
    <linearGradient id="glass" x2=".3" y2="1"><stop offset="0" stop-color="#232048"/><stop offset=".5" stop-color="#100e26"/><stop offset="1" stop-color="#080716"/></linearGradient>
    <linearGradient id="edge" x2="1"><stop offset="0" stop-color="#2bd9ff"/><stop offset=".5" stop-color="#8f5bff"/><stop offset="1" stop-color="#ff2bd6"/></linearGradient>
    <filter id="glow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <filter id="soft" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <clipPath id="body"><path d="''' + BODY + '''"/></clipPath>'''

    def color(self, n):
        return self.colors.get(n, "#ff2bd6" if n in ("RB", "RT", "START", "RIGHT", "UP") else "#2bd9ff")

    def base(self):
        r = random.Random(4)
        o = [f'<rect width="{W}" height="{H}" fill="url(#sky)"/>']
        o.append('<circle cx="380" cy="300" r="190" fill="url(#sun)" opacity=".34"/>')
        o += [f'<rect x="180" y="{y}" width="400" height="{h}" fill="#1a0836" opacity=".9"/>' for y, h in ((210, 4), (240, 6), (272, 8), (306, 10), (344, 13))]
        x = 0
        while x < W:                                                    # skyline
            w, h = r.randint(22, 56), r.randint(60, 230)
            o.append(f'<rect x="{x}" y="{412 - h}" width="{w}" height="{h}" fill="#0a0620"/>')
            for wy in range(412 - h + 8, 404, 11):
                for wx in range(x + 5, x + w - 5, 8):
                    if r.random() < .22:
                        o.append(f'<rect x="{wx}" y="{wy}" width="3" height="4" fill="{r.choice(["#2bd9ff", "#ff2bd6", "#ffe23d"])}" opacity=".5"/>')
            x += w + r.randint(0, 5)
        o.append(f'<rect y="411" width="{W}" height="110" fill="#070418"/><g stroke="#ff2bd6" opacity=".5" filter="url(#soft)"><path d="M0 411H{W}"/>')
        o += [f'<path d="M380 411L{380 + i * 130} 520" opacity=".7"/>' for i in range(-9, 10)]
        o += [f'<path d="M0 {y}H{W}" opacity=".7"/>' for y in (420, 433, 452, 480, 516)]
        o.append('</g>')
        for n in ("LT", "RT", "LB", "RB"):
            c = self.color(n)
            o.append(side(n, f'<path d="{TRIGGER if n[1] == "T" else BUMPER}" fill="url(#glass)" stroke="{c}" stroke-width="2" filter="url(#soft)"/>'))
        x, y, w, h = SLOT
        for a, c in ((x, "#2bd9ff"), (W - x - w, "#ff2bd6")):
            o.append(f'<rect x="{a - 2}" y="{y - 2}" width="{w + 4}" height="{h + 4}" rx="8" fill="none" stroke="{c}" opacity=".55"/>')
        o.append(f'<path d="{BODY}" fill="#000" opacity=".5" transform="translate(0 8)"/><path d="{BODY}" fill="url(#glass)"/>')
        o.append('<g clip-path="url(#body)" stroke="#2bd9ff" stroke-width="1.2" fill="none" opacity=".3">')      # circuit traces
        for px, py, d in ((95, 330, 1), (110, 370, 1), (92, 408, 1), (665, 330, -1), (650, 370, -1), (668, 408, -1)):
            o.append(f'<path d="M{px} {py}h{34 * d}l{16 * d} -16h{26 * d}"/><circle cx="{px + 80 * d}" cy="{py - 16}" r="3.5"/>')
        o.append('<path d="M330 132V150L350 170M430 132V150L410 170M340 386V372L320 360M420 386V372L436 362"/></g>')
        o.append('<path d="M215 124C165 119 128 146 108 202" fill="none" stroke="#fff" opacity=".22" stroke-width="3" stroke-linecap="round"/>')
        o.append(f'<path d="{BODY}" fill="none" stroke="url(#edge)" stroke-width="3" filter="url(#glow)"/>')
        for cx, cy in STICKS.values():
            o.append(f'<circle cx="{cx}" cy="{cy}" r="46" fill="#06051a" stroke="#8f5bff" stroke-width="2" filter="url(#soft)"/><circle cx="{cx}" cy="{cy}" r="39" fill="none" stroke="#2bd9ff" opacity=".35" stroke-dasharray="3 6"/>')
        o.append(f'<g transform="translate{PAD}"><circle r="55" fill="#06051a" opacity=".7"/><path d="{CROSS}" fill="#131130" stroke="#2bd9ff" stroke-width="2" filter="url(#soft)"/>'
                 + "".join(f'<path d="{ARROW}" fill="#2bd9ff" opacity=".6" transform="rotate({a})"/>' for a in ARMS.values()) + '</g>')
        for n, (x, y) in FACE.items():
            c = self.colors[n]
            o.append(f'<circle cx="{x}" cy="{y}" r="19" fill="#0b0920" stroke="{c}" stroke-width="2.4" filter="url(#soft)"/>' + self.label(x, y, n, 18, c))
        for n, (x, y) in CENTER.items():
            c = self.color(n) if n != "GUIDE" else "#ffe23d"
            o.append(f'<g transform="translate({x} {y})"><circle r="{18 if n == "GUIDE" else 14}" fill="#0b0920" stroke="{c}" stroke-width="2" filter="url(#soft)"/><g stroke="{c}">{GLYPHS[n]}</g></g>')
        for n in ("LB", "RB"):
            o.append(self.label(side_x(n, 206), 105, n, 13, self.color(n)))
        for n in ("LT", "RT"):
            o.append(self.label(side_x(n, 210), 73, n, 12, self.color(n)))
        o.append(self.label(380, 256, "ESP ON FIRE", 10, "#8f5bff", 'letter-spacing="2"'))
        return "".join(o)

    def stick(self, pressed):
        c, f = ("#ffe23d", "#4a3f10") if pressed else ("#2bd9ff", "#15133a")
        g = "glow" if pressed else "soft"
        return (f'<circle cx="80" cy="80" r="30" fill="{f}" stroke="{c}" stroke-width="3" filter="url(#{g})"/><circle cx="80" cy="80" r="19" fill="#0a0820" stroke="{c}" opacity=".9"/>'
                + "".join(f'<circle cx="{80 + 25 * math.cos(a * math.pi / 4):.1f}" cy="{80 + 25 * math.sin(a * math.pi / 4):.1f}" r="1.6" fill="{c}"/>' for a in range(8)))

    def pressed(self, n):
        c = self.color(n)
        if n in FACE:
            x, y = FACE[n]
            return f'<circle cx="{x}" cy="{y}" r="19" fill="{c}" stroke="#fff" stroke-width="2" filter="url(#glow)"/>' + self.label(x, y, n, 18, "#07051a")
        if n in CENTER:
            x, y = CENTER[n]
            c = "#ffe23d" if n == "GUIDE" else c
            return f'<g transform="translate({x} {y})"><circle r="{18 if n == "GUIDE" else 14}" fill="{c}" stroke="#fff" stroke-width="1.5" filter="url(#glow)"/><g stroke="#07051a">{GLYPHS[n]}</g></g>'
        if n in ARMS:
            return f'<g transform="translate{PAD} rotate({ARMS[n]})"><path d="{ARM}" fill="#2bd9ff" stroke="#fff" stroke-width="1.5" filter="url(#glow)"/><path d="{ARROW}" fill="#07051a"/></g>'
        if n[1] == "B":
            return (f'<mask id="m"><rect width="{W}" height="{H}" fill="#fff"/><path d="{BODY}" fill="#000"/></mask>'
                    + f'<g mask="url(#m)">{side(n, f"""<path d="{BUMPER}" fill="{c}" stroke="#fff" stroke-width="1.5" filter="url(#glow)"/>""")}</g>' + self.label(side_x(n, 206), 105, n, 13, "#07051a"))
        return side(n, f'<path d="{TRIGGER}" fill="none" stroke="{c}" stroke-width="3.5" filter="url(#glow)"/>') + self.label(side_x(n, 210), 73, n, 12, "#fff")


class Steampunk(Skin):
    folder, name = "steampunk-gold", "Steampunk Gold"
    background, text, accent, font = "#1c110a", "#f3dfb0", "#ffb52e", "Cinzel"
    slot_empty, slot_full = "#2a1709", "#ff9a1f"
    defs = '''
    <radialGradient id="wood" cx=".5" cy=".45" r=".8"><stop offset="0" stop-color="#4b2c18"/><stop offset=".6" stop-color="#2a170c"/><stop offset="1" stop-color="#120905"/></radialGradient>
    <linearGradient id="brass" x2=".25" y2="1"><stop offset="0" stop-color="#fff0b8"/><stop offset=".18" stop-color="#e3b75a"/><stop offset=".45" stop-color="#a8742a"/><stop offset=".62" stop-color="#d9a748"/><stop offset="1" stop-color="#6e4515"/></linearGradient>
    <linearGradient id="copper" x2="0" y2="1"><stop offset="0" stop-color="#ffc79a"/><stop offset=".35" stop-color="#c56f3a"/><stop offset="1" stop-color="#5e2b12"/></linearGradient>
    <linearGradient id="dark" x2="0" y2="1"><stop offset="0" stop-color="#4a3520"/><stop offset="1" stop-color="#1d120a"/></linearGradient>
    <radialGradient id="ivory" cx=".4" cy=".32" r=".8"><stop offset="0" stop-color="#fffbe9"/><stop offset=".7" stop-color="#ecd9ae"/><stop offset="1" stop-color="#b79a63"/></radialGradient>
    <radialGradient id="lamp" cx=".45" cy=".4" r=".75"><stop offset="0" stop-color="#fffbe0"/><stop offset=".45" stop-color="#ffd24a"/><stop offset="1" stop-color="#ff7a00"/></radialGradient>
    <filter id="glow" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="6" result="b"/><feFlood flood-color="#ff9a1f"/><feComposite in2="b" operator="in" result="c"/><feMerge><feMergeNode in="c"/><feMergeNode in="c"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <filter id="drop" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="3" stdDeviation="3" flood-color="#000" flood-opacity=".6"/></filter>
    <filter id="brush"><feTurbulence type="fractalNoise" baseFrequency=".9 .012" numOctaves="2" seed="3"/><feColorMatrix values="0 0 0 0 .25 0 0 0 0 .14 0 0 0 0 .03 0 0 0 .55 -.12"/><feComposite in2="SourceGraphic" operator="in"/></filter>
    <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".014 .5" numOctaves="3" seed="8"/><feColorMatrix values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 .7 -.2"/><feComposite in2="SourceGraphic" operator="in"/></filter>
    <clipPath id="body"><path d="''' + BODY + '''"/></clipPath>'''

    @staticmethod
    def rivet(x, y, r=4):
        return f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#brass)" stroke="#4a2c0c" stroke-width="1" filter="url(#drop)"/><circle cx="{x - r * .3}" cy="{y - r * .35}" r="{r * .3}" fill="#fff6d0"/>'

    def base(self):
        o = [f'<rect width="{W}" height="{H}" fill="url(#wood)"/><rect width="{W}" height="{H}" filter="url(#grain)" opacity=".5"/>']
        for cx, cy, r, t, turn in ((60, 70, 74, 16, 0), (148, 8, 34, 10, .2), (706, 60, 66, 14, .1), (30, 300, 40, 10, 0), (738, 300, 46, 12, .15), (380, 470, 62, 14, 0), (466, 500, 34, 10, .1), (296, 505, 30, 9, .3)):
            o.append(f'<g opacity=".55" filter="url(#drop)">{gear(cx, cy, r, t, """fill="url(#copper)" stroke="#2a1206" stroke-width="1.5" """, turn=turn)}<circle cx="{cx}" cy="{cy}" r="{r * .6}" fill="none" stroke="#2a1206" opacity=".5" stroke-width="2"/></g>')
        o.append('<path d="M275 74C300 60 330 58 380 58S460 60 485 74" fill="none" stroke="#2a1206" stroke-width="13"/><path d="M275 74C300 60 330 58 380 58S460 60 485 74" fill="none" stroke="url(#copper)" stroke-width="9"/>')
        for n in ("LT", "RT", "LB", "RB"):
            o.append(side(n, f'<path d="{TRIGGER if n[1] == "T" else BUMPER}" fill="url(#{"copper" if n[1] == "T" else "brass"})" stroke="#4a2c0c" stroke-width="2" filter="url(#drop)"/>'))
        x, y, w, h = SLOT
        for a in (x, W - x - w):
            o.append(f'<rect x="{a - 5}" y="{y - 5}" width="{w + 10}" height="{h + 10}" rx="10" fill="url(#brass)" stroke="#4a2c0c"/>')
        o.append(f'<path d="{BODY}" fill="url(#brass)" stroke="#4a2c0c" stroke-width="3" filter="url(#drop)"/><path d="{BODY}" filter="url(#brush)" opacity=".8"/>')
        o.append(f'<g clip-path="url(#body)"><path d="{BODY}" fill="none" stroke="#5e2b12" stroke-width="17"/><path d="{BODY}" fill="none" stroke="url(#copper)" stroke-width="13"/></g>')
        o += [self.rivet(*p) for p in ((112, 206), (88, 296), (72, 386), (90, 456), (648, 206), (672, 296), (688, 386), (670, 456), (300, 379), (460, 379), (380, 379), (300, 139), (460, 139))]
        o.append('<g transform="translate(150 340)" opacity=".9">' + gear(0, 0, 30, 12, 'fill="url(#copper)" stroke="#4a2c0c"') + gear(34, 34, 17, 9, 'fill="url(#brass)" stroke="#4a2c0c"', turn=.2) + '</g>')
        o.append(mirror('<g transform="translate(150 340)" opacity=".9">' + gear(0, 0, 30, 12, 'fill="url(#copper)" stroke="#4a2c0c"') + gear(34, 34, 17, 9, 'fill="url(#brass)" stroke="#4a2c0c"', turn=.2) + '</g>'))
        for cx, cy in STICKS.values():
            o.append(f'<circle cx="{cx}" cy="{cy}" r="49" fill="url(#copper)" stroke="#4a2c0c" stroke-width="2" filter="url(#drop)"/><circle cx="{cx}" cy="{cy}" r="41" fill="#160c06" stroke="#4a2c0c" stroke-width="2"/>')
            o += [f'<path d="M{cx} {cy - 47}v5" stroke="#3a1c0a" stroke-width="2" transform="rotate({a} {cx} {cy})"/>' for a in range(0, 360, 30)]
        o.append(f'<g transform="translate{PAD}"><circle r="56" fill="url(#copper)" stroke="#4a2c0c" stroke-width="2" filter="url(#drop)"/><circle r="50" fill="#1d120a"/><path d="{CROSS}" fill="url(#brass)" stroke="#4a2c0c" stroke-width="1.5"/>'
                 + "".join(f'<path d="{ARROW}" fill="#4a2c0c" transform="rotate({a})"/>' for a in ARMS.values()) + '<circle r="6" fill="url(#copper)" stroke="#4a2c0c"/></g>')
        for n, (x, y) in FACE.items():
            o.append(f'<circle cx="{x}" cy="{y}" r="21" fill="url(#copper)" stroke="#4a2c0c" stroke-width="1.5" filter="url(#drop)"/><circle cx="{x}" cy="{y}" r="16" fill="url(#ivory)" stroke="#6b4a1c"/>' + self.label(x, y, n, 19, "#3a1f0a"))
        for n, (x, y) in CENTER.items():
            q = 19 if n == "GUIDE" else 15
            o.append(f'<g transform="translate({x} {y})"><circle r="{q}" fill="url(#copper)" stroke="#4a2c0c" stroke-width="1.5" filter="url(#drop)"/><circle r="{q - 4}" fill="url(#ivory)" stroke="#6b4a1c"/><g stroke="#3a1f0a" transform="scale(.82)">{GLYPHS[n]}</g></g>')
        for n in ("LB", "RB"):
            o.append(self.label(side_x(n, 206), 106, n, 14, "#3a1f0a"))
        for n in ("LT", "RT"):
            o.append(self.label(side_x(n, 210), 75, n, 12, "#2a1206"))
        o.append('<rect x="352" y="243" width="56" height="20" rx="4" fill="url(#dark)" stroke="url(#brass)" stroke-width="2"/>' + self.label(380, 253, "MMXV", 11, "#f3dfb0"))
        return "".join(o)

    def stick(self, pressed):
        f = 'filter="url(#glow)"' if pressed else 'filter="url(#drop)"'
        return (f'<g {f}>{gear(80, 80, 34, 18, """fill="url(#brass)" stroke="#4a2c0c" stroke-width="1.2" """, hole=.1)}</g><circle cx="80" cy="80" r="23" fill="url(#{"lamp" if pressed else "dark"})" stroke="#4a2c0c" stroke-width="2"/>'
                f'<circle cx="80" cy="80" r="15" fill="none" stroke="{"#a34a00" if pressed else "#c9973f"}" stroke-width="1.5"/>')

    def pressed(self, n):
        if n in FACE:
            x, y = FACE[n]
            return f'<circle cx="{x}" cy="{y}" r="17" fill="url(#lamp)" stroke="#fff3c0" stroke-width="1.5" filter="url(#glow)"/>' + self.label(x, y, n, 19, "#5a1f00")
        if n in CENTER:
            x, y = CENTER[n]
            return f'<g transform="translate({x} {y})"><circle r="{16 if n == "GUIDE" else 12}" fill="url(#lamp)" stroke="#fff3c0" filter="url(#glow)"/><g stroke="#5a1f00" transform="scale(.82)">{GLYPHS[n]}</g></g>'
        if n in ARMS:
            return f'<g transform="translate{PAD} rotate({ARMS[n]})"><path d="{ARM}" fill="url(#lamp)" stroke="#fff3c0" filter="url(#glow)"/><path d="{ARROW}" fill="#5a1f00"/></g>'
        if n[1] == "B":
            return (f'<mask id="m"><rect width="{W}" height="{H}" fill="#fff"/><path d="{BODY}" fill="#000"/></mask>'
                    + f'<g mask="url(#m)">{side(n, f"""<path d="{BUMPER}" fill="url(#lamp)" stroke="#fff3c0" filter="url(#glow)"/>""")}</g>' + self.label(side_x(n, 206), 106, n, 14, "#5a1f00"))
        x, y, w, h = SLOT
        return side(n, f'<rect x="{x - 3}" y="{y - 3}" width="{w + 6}" height="{h + 6}" rx="8" fill="none" stroke="#ffd24a" stroke-width="3" filter="url(#glow)"/>') + self.label(side_x(n, 210), 75, n, 12, "#fff3c0")


class Mystery(Skin):
    """A cool vampire lady, told by materials only: latex, steel, platinum hair, dark red lips."""
    folder, name = "mystery-dark", "Mystery Dark"
    background, text, accent, font = "#0a0a0e", "#e8e6e4", "#e3264a", "Bodoni Moda"
    slot_empty, slot_full = "#14060a", "#b00a28"
    defs = '''
    <radialGradient id="room" cx=".5" cy=".9" r=".75"><stop offset="0" stop-color="#3a0713"/><stop offset=".4" stop-color="#15070d"/><stop offset="1" stop-color="#07070a"/></radialGradient>
    <linearGradient id="hair1" gradientUnits="userSpaceOnUse" x2="60" y2="520"><stop offset="0" stop-color="#8d8a88"/><stop offset=".12" stop-color="#ffffff"/><stop offset=".24" stop-color="#ded6c4"/><stop offset=".42" stop-color="#96908a"/><stop offset=".56" stop-color="#fffaee"/><stop offset=".7" stop-color="#c4bba9"/><stop offset="1" stop-color="#4a4748"/></linearGradient>
    <linearGradient id="hair2" gradientUnits="userSpaceOnUse" x2="-40" y2="520"><stop offset="0" stop-color="#5c5a5e"/><stop offset=".15" stop-color="#f2ead8"/><stop offset=".3" stop-color="#958f88"/><stop offset=".5" stop-color="#e2d9c6"/><stop offset=".62" stop-color="#fbf4e4"/><stop offset=".8" stop-color="#74747d"/><stop offset="1" stop-color="#2d2b30"/></linearGradient>
    <linearGradient id="hair3" gradientUnits="userSpaceOnUse" y2="520" x2="0"><stop offset="0" stop-color="#2b2a30"/><stop offset=".2" stop-color="#74747d"/><stop offset=".45" stop-color="#3b393d"/><stop offset=".6" stop-color="#898993"/><stop offset="1" stop-color="#151418"/></linearGradient>
    <linearGradient id="latex" x2=".15" y2="1"><stop offset="0" stop-color="#2b2c35"/><stop offset=".3" stop-color="#0e0e13"/><stop offset=".7" stop-color="#050507"/><stop offset="1" stop-color="#15161c"/></linearGradient>
    <linearGradient id="steel" x2=".2" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".3" stop-color="#b4bcc8"/><stop offset=".48" stop-color="#5d6674"/><stop offset=".52" stop-color="#2b313b"/><stop offset=".6" stop-color="#8e98a6"/><stop offset=".85" stop-color="#eef2f7"/><stop offset="1" stop-color="#6d7683"/></linearGradient>
    <linearGradient id="shine" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset="1" stop-color="#fff" stop-opacity=".05"/></linearGradient>
    <radialGradient id="dome" cx=".45" cy=".3" r=".8"><stop offset="0" stop-color="#3a3b46"/><stop offset=".5" stop-color="#0d0d12"/><stop offset="1" stop-color="#000"/></radialGradient>
    <radialGradient id="blood" cx=".45" cy=".3" r=".85"><stop offset="0" stop-color="#ff5a70"/><stop offset=".35" stop-color="#d30a30"/><stop offset="1" stop-color="#5c0014"/></radialGradient>
    <linearGradient id="lip" x2="0" y2="1"><stop offset="0" stop-color="#3d000c"/><stop offset=".55" stop-color="#86041c"/><stop offset="1" stop-color="#33000a"/></linearGradient>
    <linearGradient id="lip2" x2="0" y2="1"><stop offset="0" stop-color="#4a000f"/><stop offset=".45" stop-color="#970621"/><stop offset="1" stop-color="#260007"/></linearGradient>
    <filter id="glow" x="-90%" y="-90%" width="280%" height="280%"><feGaussianBlur stdDeviation="7" result="b"/><feFlood flood-color="#ff1240"/><feComposite in2="b" operator="in" result="c"/><feMerge><feMergeNode in="c"/><feMergeNode in="c"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <filter id="drop" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="5" stdDeviation="6" flood-color="#000" flood-opacity=".85"/></filter>
    <filter id="near" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#000" flood-opacity=".9"/></filter>
    <filter id="blur3" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3"/></filter><filter id="blur9" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9"/></filter><filter id="blur1"><feGaussianBlur stdDeviation=".7"/></filter>
    <clipPath id="body"><path d="''' + BODY + '''"/></clipPath>
    <clipPath id="mouth"><path d="M-78 0C-50 -6 -30 -10 -14 -8C-8 -7 -4 -5 0 -5C4 -5 8 -7 14 -8C30 -10 50 -6 78 0C50 8 25 15 0 15C-25 15 -50 8 -78 0Z"/></clipPath>'''

    def prepare(self, draw):
        """Latex: inflate the outline, add soft folds and let bright studio lights reflect in it."""
        import numpy as np
        from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
        inside = np.asarray(draw(f'<path d="{BODY}"/>').getchannel("A")) > 127
        k = inside.shape[1] / W
        d = distance_transform_edt(inside) / k
        height = gaussian_filter(np.sqrt(np.clip(1 - (1 - np.clip(d / 46, 0, 1)) ** 2, 0, 1)) * 34, 2.2 * k)
        r = np.random.default_rng(5)
        yy, xx = np.mgrid[:inside.shape[0], :inside.shape[1]] / k

        def noise(size):
            grid = gaussian_filter(r.standard_normal((H // 4, W // 4)), size / 4)
            return map_coordinates(grid / grid.std(), [yy / 4, xx / 4], order=3, mode="reflect")
        # stretched folds run towards the zipper and are strongest at the grips
        pull = np.clip(np.abs(xx - W / 2) / 260, .12, 1) * np.clip((yy - 90) / 200, .25, 1)
        warp = noise(46) * 30
        height = height + pull * (5.2 * np.sin((yy * .9 + np.abs(xx - W / 2) * .55 + warp) / 13) * np.clip(noise(38) + .2, 0, 1.6) + 8 * noise(24))
        gy, gx = np.gradient(gaussian_filter(height, 1.6 * k), 1 / k)
        length = np.sqrt(gx * gx + gy * gy + 1)
        nx, ny = -gx / length, -gy / length

        def light(x, y, w, h, soft):                                    # a rectangular lamp, seen as a reflection
            q = np.maximum(np.abs(nx - x) - w, np.abs(ny - y) - h)
            return np.clip(.5 - q / soft, 0, 1) ** 1.5
        white = 1.0 * light(-.4, -.5, .34, .1, .05) + .95 * light(.42, -.5, .3, .08, .05) + .5 * light(-.72, .1, .035, .4, .06) + .4 * light(.74, .1, .03, .4, .06)
        soft = .42 * light(-.3, -.42, .35, .2, .35) + .32 * light(.4, -.4, .3, .18, .35) + .16 * light(0, .62, .6, .08, .25)
        red = .55 * light(.35, .55, .3, .07, .16) + .4 * light(-.4, .6, .2, .06, .16)     # the lips below
        alpha = np.clip(white + soft + red, 0, 1)
        color = (white[..., None] * (255, 255, 255) + soft[..., None] * (170, 190, 230) + red[..., None] * (225, 20, 55)) / np.maximum(white + soft + red, 1e-4)[..., None]
        picture = BytesIO()
        Image.fromarray(np.dstack((color, alpha * 255)).clip(0, 255).astype("uint8"), "RGBA").save(picture, "PNG")
        self.surface = f'<image href="data:image/png;base64,{base64.b64encode(picture.getvalue()).decode()}" width="{W}" height="{H}"/>'

    @staticmethod
    def hair():
        """Both sides fall from a parting at the top, in shared waves with loose single strands."""
        r, o = random.Random(12), []

        def strand(u, wild):
            points, phase, shift = [], u * 2.1 + r.gauss(0, .13 * wild), r.gauss(0, 7 * wild)
            for i in range(23):
                t = i / 22
                spread = 1 - (1 - t) ** 3.4
                x = 376 - u * 50 - spread * (70 + 345 * u) + shift * t + (6 + 34 * t) * math.sin(t * 11.5 + phase)
                points.append((x, -14 + t * 550))
            d = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
            for a, b, c in zip(points, points[1:], points[2:] + [points[-1]]):
                d += f"Q{b[0]:.1f} {b[1]:.1f} {(b[0] + c[0]) / 2:.1f} {(b[1] + c[1]) / 2:.1f}"
            return d
        for count, color, width, opacity, wild in ((210, "hair3", (5, 10), .95, .6), (330, "hair2", (1.2, 3.6), .75, .9), (380, "hair1", (.5, 1.7), .8, 1), (46, "hair1", (.4, .8), .9, 3.2)):
            for _ in range(count):
                path = f'<path d="{strand(r.random(), wild)}" stroke="url(#{color})" stroke-width="{r.uniform(*width):.1f}" opacity="{opacity * r.uniform(.6, 1):.2f}"/>'
                o.append(path if r.random() < .5 else mirror(path))
        return '<g fill="none" stroke-linecap="round">' + "".join(o) + '</g>'

    @staticmethod
    def lips(x, y, size):
        upper = "M-78 0C-55 -14 -38 -33 -18 -33C-9 -33 -5 -27 0 -26C5 -27 9 -33 18 -33C38 -33 55 -14 78 0C50 -6 30 -10 14 -8C8 -7 4 -5 0 -5C-4 -5 -8 -7 -14 -8C-30 -10 -50 -6 -78 0Z"
        lower = "M-78 0C-50 8 -25 15 0 15C25 15 50 8 78 0C58 30 32 49 0 49C-32 49 -58 30 -78 0Z"
        tooth = "".join(f'<rect x="{a}" y="-12" width="11.4" height="{h}" rx="3.5"/>' for a, h in ((-12, 13), (.6, 13), (-23, 11), (11.8, 11), (-46, 10), (34.6, 10)))
        fang = '<path d="M-36 -12H-23.5C-24 0 -27 9 -30 14C-33 8 -36 -2 -36 -12Z"/>'
        return (f'<g transform="translate({x} {y}) scale({size})"><g filter="url(#drop)"><path d="M-78 0C-50 -12 50 -12 78 0C50 18 -50 18 -78 0Z" fill="#120004"/></g>'
                f'<g clip-path="url(#mouth)" fill="#f3f1ee">{tooth}{fang}<g transform="scale(-1 1)">{fang}</g><path d="M-78 -14H78V-8Q0 -4 -78 -6Z" fill="#3a0010" opacity=".55" filter="url(#blur1)"/></g>'
                f'<path d="{upper}" fill="url(#lip)"/><path d="{lower}" fill="url(#lip2)"/>'
                # wet highlights: a soft one below, a sharp one on top
                '<g fill="#ff7088" filter="url(#blur3)" opacity=".7"><path d="M-46 -13C-36 -22 -28 -27 -18 -27C-24 -20 -34 -14 -46 -13Z"/><path d="M46 -13C36 -22 28 -27 18 -27C24 -20 34 -14 46 -13Z"/><path d="M-38 24C-16 33 16 33 38 24C24 42 -24 42 -38 24Z"/></g>'
                '<g fill="#fff" filter="url(#blur1)"><path d="M-37 -18C-31 -24 -25 -27.5 -19 -28C-23 -24 -29 -19.5 -37 -18Z" opacity=".9"/><path d="M12 -26C17 -30 22 -28 26 -25C21 -25 17 -25 12 -26Z" opacity=".75"/>'
                '<path d="M-33 24C-24 29 -12 31 -2 30.5C-10 37 -26 34 -33 24Z" opacity=".95"/><path d="M5 30.5C10 30.5 15 30 20 28.5C16 33 9 34 5 30.5Z" opacity=".8"/></g>'
                # one drop runs from the corner of the mouth
                '<path d="M34 34C39 36 42 40 41.5 48C39 57 50 57 47.5 48C46.5 40 47 34 52 26C46 32 40 35 34 34Z" fill="url(#blood)"/><path d="M43 47Q42 52 44 54" stroke="#fff" stroke-width="1.2" fill="none" opacity=".9"/></g>')

    @staticmethod
    def zipper():
        o = ['<path d="M380 254C390 290 397 340 402 392H358C363 340 370 290 380 254Z" fill="#000"/><path d="M380 262C387 296 393 345 397 392H363C367 345 373 296 380 262Z" fill="url(#lip2)"/>'
             '<path d="M374 300C371 330 369 360 368 390" stroke="#ff8c9e" stroke-width="3" fill="none" opacity=".5" filter="url(#blur1)"/>']
        for i in range(19):
            t = i / 18
            y, d = 262 + t * 122, 1 + 20 * t ** 1.15
            o += [f'<rect x="{380 + s * d - 3:.1f}" y="{y:.1f}" width="6" height="3.6" rx="1.2" fill="url(#steel)" transform="rotate({s * -7} {380 + s * d:.1f} {y:.1f})"/>' for s in (-1, 1)]
        o.append('<g filter="url(#near)"><path d="M371 243Q380 236 389 243L386 262Q380 267 374 262Z" fill="url(#steel)" stroke="#20242b" stroke-width=".8"/>'
                 '<path d="M376 256H384L387 284Q380 292 373 284Z" fill="url(#steel)" stroke="#20242b" stroke-width=".8"/><circle cx="380" cy="281" r="3" fill="#0a0a0e"/></g>')
        return "".join(o)

    @staticmethod
    def lacing():
        """Corset lacing along a grip."""
        rows = [((116 - i * 5.2, 262 + i * 27), (150 - i * 5.2, 270 + i * 27)) for i in range(6)]
        o = [f'<path d="M{a[0]:.1f} {a[1]}L{d[0]:.1f} {d[1]}M{b[0]:.1f} {b[1]}L{c[0]:.1f} {c[1]}"/>' for (a, b), (c, d) in zip(rows, rows[1:])]
        lace = "".join(o)
        return (f'<g fill="none" stroke-linecap="round"><g stroke="#000" stroke-width="7">{lace}</g><g stroke="#8c0a22" stroke-width="4.5">{lace}</g><g stroke="#ff8c9e" stroke-width="1" opacity=".8" transform="translate(-.8 -.8)">{lace}</g></g>'
                + "".join(f'<circle cx="{x:.1f}" cy="{y}" r="5" fill="#000" stroke="url(#steel)" stroke-width="2.6"/>' for row in rows for x, y in row))

    @staticmethod
    def gloss(x, y, r):
        """The reflection of a softbox on a dome."""
        return f'<path d="M{x - r * .62:.1f} {y - r * .28:.1f}Q{x} {y - r * 1.25:.1f} {x + r * .62:.1f} {y - r * .28:.1f}Q{x} {y - r * .62:.1f} {x - r * .62:.1f} {y - r * .28:.1f}Z" fill="url(#shine)" opacity=".85"/>'

    def dome(self, x, y, r, content, fill="dome"):
        return f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#{fill})"/>{self.gloss(x, y, r)}{content}'

    def base(self):
        o = [f'<rect width="{W}" height="{H}" fill="url(#room)"/>', self.hair()]
        o.append(f'<path d="M150 520C230 380 530 380 610 520Z" fill="#0a0306" filter="url(#blur9)" opacity=".9"/><path d="{BODY}" fill="#000" filter="url(#blur9)" transform="translate(0 12)" opacity=".8"/>')
        for n in ("LT", "RT", "LB", "RB"):
            t = n[1] == "T"
            hl = '<path d="M166 46Q170 36 182 35H238Q250 35 252 41Q210 36 180 41Q172 44 168 56Z" fill="#fff" opacity=".8" filter="url(#blur1)"/>' if t else '<path d="M134 124C142 104 168 95.5 206 94.5L262 95.5Q206 97.5 176 103Q150 109 134 124Z" fill="#fff" opacity=".8" filter="url(#blur1)"/>'
            o.append(side(n, f'<path d="{TRIGGER if t else BUMPER}" fill="url(#latex)" stroke="url(#steel)" stroke-width="2.2" filter="url(#near)"/>{hl}'))
        x, y, w, h = SLOT
        o += [f'<rect x="{a - 3}" y="{y - 3}" width="{w + 6}" height="{h + 6}" rx="9" fill="#000" stroke="url(#steel)" stroke-width="2"/>' for a in (x, W - x - w)]
        o.append(f'<path d="{BODY}" fill="url(#latex)"/><g clip-path="url(#body)">{self.surface}')
        o.append('</g>')
        o.append(f'<path d="{BODY}" fill="none" stroke="#000" stroke-width="5"/><path d="{BODY}" fill="none" stroke="url(#steel)" stroke-width="2.6"/>')
        o += [self.zipper(), self.lacing(), mirror(self.lacing())]
        for cx, cy in STICKS.values():
            o.append(f'<circle cx="{cx}" cy="{cy}" r="49" fill="url(#steel)" filter="url(#near)"/><circle cx="{cx}" cy="{cy}" r="44.5" fill="none" stroke="#20242b" stroke-width="1"/><circle cx="{cx}" cy="{cy}" r="42" fill="#030304"/><circle cx="{cx}" cy="{cy}" r="41" fill="none" stroke="#7a0a1e" stroke-width="1.5" opacity=".9"/>')
        o.append(f'<g transform="translate{PAD}"><circle r="55" fill="url(#steel)" filter="url(#near)"/><circle r="51" fill="#050507"/><path d="{CROSS}" fill="url(#steel)" stroke="#fff" stroke-width=".8" filter="url(#near)"/><path d="{CROSS}" fill="url(#latex)" transform="scale(.9)"/>'
                 + "".join(f'<path d="{ARROW}" fill="#e8e6e4" transform="rotate({a})"/>' for a in ARMS.values()) + '</g>')
        for n, (x, y) in FACE.items():
            o.append(f'<circle cx="{x}" cy="{y}" r="21" fill="url(#steel)" filter="url(#near)"/>' + self.dome(x, y, 17.5, self.label(x, y + 1, n, 20, "#f2eee6")))
        for n, (x, y) in CENTER.items():
            q = 19 if n == "GUIDE" else 15
            o.append(f'<circle cx="{x}" cy="{y}" r="{q}" fill="url(#steel)" filter="url(#near)"/>' + self.dome(x, y, q - 3, f'<g transform="translate({x} {y}) scale(.84)" stroke="#f2eee6">{GLYPHS[n]}</g>'))
        for n in ("LB", "RB"):
            o.append(self.label(side_x(n, 210), 107, n, 14, "#f2eee6"))
        for n in ("LT", "RT"):
            o.append(self.label(side_x(n, 210), 75, n, 13, "#f2eee6"))
        o.append(self.lips(380, 452, 1.02))
        return "".join(o)

    def stick(self, pressed):
        if pressed:
            return '<g filter="url(#glow)"><circle cx="80" cy="80" r="31" fill="url(#steel)"/></g>' + self.dome(80, 80, 27, '<circle cx="80" cy="80" r="17" fill="none" stroke="#4a000f" stroke-width="1.5" opacity=".7"/>', "blood")
        return '<circle cx="80" cy="80" r="32" fill="url(#steel)" filter="url(#near)"/>' + self.dome(80, 80, 28, '<circle cx="80" cy="80" r="17" fill="none" stroke="#5d6674" stroke-width="1.2" opacity=".8"/>')

    def pressed(self, n):
        ink = "#fff"
        if n in FACE:
            x, y = FACE[n]
            return f'<circle cx="{x}" cy="{y}" r="19" fill="#d30a30" filter="url(#glow)"/>' + self.dome(x, y, 19, self.label(x, y + 1, n, 20, ink), "blood")
        if n in CENTER:
            x, y = CENTER[n]
            q = 17 if n == "GUIDE" else 13
            return f'<circle cx="{x}" cy="{y}" r="{q}" fill="#d30a30" filter="url(#glow)"/>' + self.dome(x, y, q, f'<g transform="translate({x} {y}) scale(.84)" stroke="{ink}">{GLYPHS[n]}</g>', "blood")
        if n in ARMS:
            return f'<g transform="translate{PAD} rotate({ARMS[n]})"><path d="{ARM}" fill="url(#blood)" stroke="#ff9aa9" stroke-width="1" filter="url(#glow)"/><path d="{ARROW}" fill="{ink}"/></g>'
        if n[1] == "B":
            return (f'<mask id="m"><rect width="{W}" height="{H}" fill="#fff"/><path d="{BODY}" fill="#000"/></mask>'
                    + f'<g mask="url(#m)">{side(n, f"""<path d="{BUMPER}" fill="url(#blood)" stroke="#ff9aa9" filter="url(#glow)"/><path d="M134 124C142 104 168 95.5 206 94.5L262 95.5Q206 97.5 176 103Q150 109 134 124Z" fill="#fff" opacity=".85" filter="url(#blur1)"/>""")}</g>' + self.label(side_x(n, 210), 107, n, 14, ink))
        return side(n, f'<path d="{TRIGGER}" fill="none" stroke="#ff2f52" stroke-width="2.6" filter="url(#glow)"/>') + self.label(side_x(n, 210), 75, n, 13, ink)


def main():
    fonts = Path(sys.argv[1])
    css = ""
    for family, file in (("Orbitron", "orbitron/files/orbitron-latin-700-normal.woff2"), ("Cinzel", "cinzel/files/cinzel-latin-700-normal.woff2"),
                         ("Bodoni Moda", "bodoni-moda/files/bodoni-moda-latin-700-normal.woff2")):
        data = base64.b64encode((fonts / file).read_bytes()).decode()
        css += f"@font-face{{font-family:'{family}';font-weight:700;src:url(data:font/woff2;base64,{data})}}"

    with sync_playwright() as p:
        browser = p.chromium.launch()

        def draw(page, skin, content, w=W, h=H):
            page.set_content(f'<style>{css}body{{margin:0;background:transparent}}</style><svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block"><defs>{skin.defs}</defs>{content}</svg>')
            page.evaluate("document.fonts.ready")
            return Image.open(BytesIO(page.screenshot(omit_background=True, clip={"x": 0, "y": 0, "width": w, "height": h}))).convert("RGBA")

        for skin in [s() for s in (Cyberpunk, Steampunk, Mystery) if s.folder in sys.argv[2:] or not sys.argv[2:]]:
            folder = SKINS / skin.folder
            folder.mkdir(parents=True, exist_ok=True)
            page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
            skin.prepare(lambda content: draw(page, skin, content))
            page.close()
            buttons = {}
            for scale, suffix in ((1, ""), (2, "@2x")):
                page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=scale)
                base = draw(page, skin, skin.base())
                holes = draw(page, skin, skin.slots()).getchannel("A").point(lambda a: 255 - a)
                base.putalpha(holes)
                base.save(folder / f"base{suffix}.png", optimize=True)
                for name in NAMES:
                    picture = draw(page, skin, skin.pressed(name))
                    if scale == 1:              # crop symmetrically, in full pixels of the small size
                        a, b, c, d = picture.getchannel("A").point(lambda v: 255 if v > 3 else 0).getbbox()
                        a, b, c, d = max(0, a - 2), max(0, b - 2), min(W, c + 2), min(H, d + 2)
                        c, d = c - (c - a) % 2, d - (d - b) % 2
                        buttons[name] = (a, b, c, d)
                    a, b, c, d = (v * scale for v in buttons[name])
                    picture.crop((a, b, c, d)).save(folder / f"{name}{suffix}.png", optimize=True)
                for pressed in (False, True):
                    draw(page, skin, skin.stick(pressed), 160, 160).crop(tuple(v * scale for v in (26, 26, 134, 134))).save(
                        folder / f"stick{'-pressed' if pressed else ''}{suffix}.png", optimize=True)
                page.close()
            x, y, w, h = SLOT
            (folder / "skin.json").write_text(json.dumps({
                "name": skin.name, "author": "ESP on Fire", "size": [W, H],
                "background": skin.background, "text": skin.text, "accent": skin.accent,
                "buttons": {n: [(a + c) // 2, (b + d) // 2] for n, (a, b, c, d) in buttons.items()},
                "sticks": {k: {"center": list(v), "travel": 16} for k, v in STICKS.items()},
                "triggers": {"LT": {"box": [x, y, w, h], "direction": "right"}, "RT": {"box": [W - x - w, y, w, h], "direction": "left"},
                             "empty": skin.slot_empty, "full": skin.slot_full},
            }, indent=2) + "\n", encoding="utf-8")
            print(skin.name, sum(f.stat().st_size for f in folder.iterdir()) // 1024, "KB")
        browser.close()


if __name__ == "__main__":
    main()
