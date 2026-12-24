#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Draws the skins that come with ESP on Fire. Only needed to change their artwork.

Needs: pip install playwright pillow, playwright install chromium, and the free fonts
       npm install @fontsource/orbitron @fontsource/cinzel @fontsource/im-fell-english-sc
Usage: python tools/make_skins.py FONT_FOLDER   (the node_modules/@fontsource folder)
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
        o.append(f'<path d="M215 124C165 119 128 146 108 202" fill="none" stroke="#fff" opacity=".22" stroke-width="3" stroke-linecap="round"/>')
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
    folder, name = "mystery-dark", "Mystery Dark"
    background, text, accent, font = "#08070d", "#cfc8e6", "#7df0d0", "IM Fell English SC"
    slot_empty, slot_full = "#0d0b16", "#58d8b8"
    defs = '''
    <radialGradient id="night" cx=".5" cy=".3" r=".9"><stop offset="0" stop-color="#241d3a"/><stop offset=".45" stop-color="#120e20"/><stop offset="1" stop-color="#050409"/></radialGradient>
    <radialGradient id="moon" cx=".4" cy=".38" r=".7"><stop offset="0" stop-color="#f3efff"/><stop offset=".7" stop-color="#b9b0d8"/><stop offset="1" stop-color="#7a7199"/></radialGradient>
    <radialGradient id="halo"><stop offset="0" stop-color="#a79ad6" stop-opacity=".5"/><stop offset="1" stop-color="#a79ad6" stop-opacity="0"/></radialGradient>
    <linearGradient id="stone" x2=".2" y2="1"><stop offset="0" stop-color="#37304c"/><stop offset=".35" stop-color="#1a1626"/><stop offset="1" stop-color="#0a0810"/></linearGradient>
    <radialGradient id="well" cy=".6"><stop offset="0" stop-color="#050409"/><stop offset="1" stop-color="#17132200"/></radialGradient>
    <radialGradient id="ghost" cx=".5" cy=".45" r=".7"><stop offset="0" stop-color="#f2fffb"/><stop offset=".45" stop-color="#7df0d0"/><stop offset="1" stop-color="#1f7f74"/></radialGradient>
    <filter id="glow" x="-90%" y="-90%" width="280%" height="280%"><feGaussianBlur stdDeviation="8" result="b"/><feFlood flood-color="#46e0bd"/><feComposite in2="b" operator="in" result="c"/><feMerge><feMergeNode in="c"/><feMergeNode in="c"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <filter id="faint" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="1.6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <filter id="drop" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="6" stdDeviation="9" flood-color="#000" flood-opacity=".8"/></filter>
    <filter id="fog"><feTurbulence type="fractalNoise" baseFrequency=".006 .014" numOctaves="4" seed="11"/><feColorMatrix values="0 0 0 0 .62 0 0 0 0 .57 0 0 0 0 .8 0 0 0 1.1 -.42"/><feComposite in2="SourceGraphic" operator="in"/></filter>
    <filter id="rough"><feTurbulence type="fractalNoise" baseFrequency=".05" numOctaves="4" seed="2"/><feColorMatrix values="0 0 0 0 .75 0 0 0 0 .7 0 0 0 0 1 0 0 0 .5 -.2"/><feComposite in2="SourceGraphic" operator="in"/></filter>
    <linearGradient id="fade" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".05"/><stop offset="1" stop-color="#fff"/></linearGradient><mask id="low"><rect width="760" height="520" fill="url(#fade)"/></mask>
    <clipPath id="body"><path d="''' + BODY + '''"/></clipPath>'''
    SIGNS = ["M4 -9A9 9 0 1 0 4 9A7 7 0 1 1 4 -9Z", "M0 -10L2 -2L10 0L2 2L0 10L-2 2L-10 0L-2 -2Z", "M-9 0A9 9 0 1 0 9 0A9 9 0 1 0 -9 0M-1 0H1", "M-9 6L-3 -7L4 2L9 -8M-10 6H-8M-4 -7H-2M3 2H5M8 -8H10",
             "M-4 -9A9 9 0 1 1 -4 9A7 7 0 1 0 -4 -9Z", "M-9 0Q0 -9 9 0Q0 9 -9 0ZM-1 0H1", "M0 -9V9M-8 -4.5L8 4.5M-8 4.5L8 -4.5", "M-7 7Q-9 -8 2 -7Q9 -5 5 2Q0 6 -2 1Q-2 -2 1 -2"]

    def base(self):
        r = random.Random(7)
        o = [f'<rect width="{W}" height="{H}" fill="url(#night)"/>']
        o += [f'<circle cx="{r.randint(0, W)}" cy="{r.randint(0, 300)}" r="{r.choice((.6, .8, 1.2))}" fill="#fff" opacity="{r.uniform(.2, .8):.2f}"/>' for _ in range(110)]
        o.append('<circle cx="380" cy="66" r="120" fill="url(#halo)"/><circle cx="380" cy="66" r="38" fill="url(#moon)"/><g fill="#8b82ab" opacity=".45"><circle cx="368" cy="56" r="7"/><circle cx="392" cy="76" r="9"/><circle cx="386" cy="48" r="4"/><circle cx="364" cy="80" r="4"/></g>')
        for x, h, d in ((8, 330, 1), (60, 250, -1), (742, 340, -1), (694, 240, 1)):                                    # bare trees
            o.append(f'<g stroke="#040308" fill="none" stroke-linecap="round"><path d="M{x} 520C{x + 4 * d} {520 - h * .5:.0f} {x - 4 * d} {520 - h * .7:.0f} {x + 6 * d} {520 - h}" stroke-width="9"/>'
                     + "".join(f'<path d="M{x + d} {520 - h * k:.0f}q{s * 14} -10 {s * 26} -{r.randint(30, 60)}m{-s * 12} 24q{s * 10} -4 {s * 22} -14" stroke-width="3"/>' for k, s in ((.45, 1), (.58, -1), (.7, 1), (.82, -1), (.9, 1))) + '</g>')
        for n in ("LT", "RT", "LB", "RB"):
            o.append(side(n, f'<path d="{TRIGGER if n[1] == "T" else BUMPER}" fill="url(#stone)" stroke="#5b5180" stroke-width="1.4"/>'))
        o.append(f'<path d="{BODY}" fill="url(#stone)" filter="url(#drop)"/><path d="{BODY}" filter="url(#rough)" opacity=".35"/>')
        o.append(f'<path d="{BODY}" fill="none" stroke="#6d6199" stroke-width="1.8" filter="url(#faint)"/>')
        o.append('<g stroke="#7f74ad" stroke-width="1.5" fill="none" stroke-linecap="round" stroke-linejoin="round" opacity=".55">')   # made-up signs along the grips
        for i, (x, y) in enumerate(((128, 292), (116, 330), (107, 368), (103, 406))):
            o.append(f'<path d="{self.SIGNS[i]}" transform="translate({x} {y})"/><path d="{self.SIGNS[i + 4]}" transform="translate({W - x} {y})"/>')
        o.append('</g><g transform="translate(380 268)" stroke="#7f74ad" fill="none" opacity=".6"><path d="M-30 0Q0 -22 30 0Q0 22 -30 0Z" stroke-width="1.6"/><circle r="9" stroke-width="1.4"/><circle r="3.4" fill="#7df0d0" stroke="none" opacity=".9"/><path d="M0 -26V-19M-19 -21L-15 -15M19 -21L15 -15M0 26V19M-19 21L-15 15M19 21L15 15" stroke-width="1.2"/></g>')
        for cx, cy in STICKS.values():
            o.append(f'<circle cx="{cx}" cy="{cy}" r="47" fill="#07060c" stroke="#5b5180" stroke-width="1.5"/><circle cx="{cx}" cy="{cy}" r="42" fill="none" stroke="#7f74ad" opacity=".35" stroke-dasharray="1 7" stroke-width="3" stroke-linecap="round"/>')
        o.append(f'<g transform="translate{PAD}"><circle r="54" fill="#07060c" stroke="#5b5180" stroke-width="1"/><path d="{CROSS}" fill="url(#stone)" stroke="#6d6199" stroke-width="1.4"/>'
                 + "".join(f'<path d="{ARROW}" fill="#8f84bd" opacity=".7" transform="rotate({a})"/>' for a in ARMS.values()) + '</g>')
        for n, (x, y) in FACE.items():
            o.append(f'<circle cx="{x}" cy="{y}" r="19" fill="#0d0a16" stroke="#6d6199" stroke-width="1.6"/><circle cx="{x}" cy="{y}" r="15.5" fill="none" stroke="#6d6199" opacity=".4"/>' + self.label(x, y, n, 21, "#a99fd0"))
        for n, (x, y) in CENTER.items():
            o.append(f'<g transform="translate({x} {y})"><circle r="{18 if n == "GUIDE" else 14}" fill="#0d0a16" stroke="#6d6199" stroke-width="1.5"/><g stroke="#a99fd0">{GLYPHS[n]}</g></g>')
        for n in ("LB", "RB"):
            o.append(self.label(side_x(n, 206), 105, n, 15, "#a99fd0"))
        for n in ("LT", "RT"):
            o.append(self.label(side_x(n, 210), 74, n, 14, "#a99fd0"))
        o.append(f'<g mask="url(#low)"><rect width="{W}" height="{H}" filter="url(#fog)" opacity=".5"/></g>')
        return "".join(o)

    def stick(self, pressed):
        if pressed:
            return '<circle cx="80" cy="80" r="30" fill="url(#ghost)" stroke="#d9fff5" stroke-width="1.5" filter="url(#glow)"/><circle cx="80" cy="80" r="20" fill="none" stroke="#0c3a34" stroke-width="1.5"/>'
        return ('<circle cx="80" cy="80" r="31" fill="url(#stone)" stroke="#7f74ad" stroke-width="1.6" filter="url(#faint)"/><circle cx="80" cy="80" r="21" fill="#0b0912" stroke="#5b5180"/>'
                '<path d="M72 72a11 11 0 1 0 14 16a9 9 0 1 1 -14 -16Z" fill="#a99fd0" opacity=".75"/>')

    def pressed(self, n):
        ink = "#06312b"
        if n in FACE:
            x, y = FACE[n]
            return f'<circle cx="{x}" cy="{y}" r="19" fill="url(#ghost)" stroke="#d9fff5" filter="url(#glow)"/>' + self.label(x, y, n, 21, ink)
        if n in CENTER:
            x, y = CENTER[n]
            return f'<g transform="translate({x} {y})"><circle r="{18 if n == "GUIDE" else 14}" fill="url(#ghost)" stroke="#d9fff5" filter="url(#glow)"/><g stroke="{ink}">{GLYPHS[n]}</g></g>'
        if n in ARMS:
            return f'<g transform="translate{PAD} rotate({ARMS[n]})"><path d="{ARM}" fill="url(#ghost)" stroke="#d9fff5" filter="url(#glow)"/><path d="{ARROW}" fill="{ink}"/></g>'
        if n[1] == "B":
            return (f'<mask id="m"><rect width="{W}" height="{H}" fill="#fff"/><path d="{BODY}" fill="#000"/></mask>'
                    + f'<g mask="url(#m)">{side(n, f"""<path d="{BUMPER}" fill="url(#ghost)" stroke="#d9fff5" filter="url(#glow)"/>""")}</g>' + self.label(side_x(n, 206), 105, n, 15, ink))
        return side(n, f'<path d="{TRIGGER}" fill="none" stroke="#7df0d0" stroke-width="2.4" filter="url(#glow)"/>') + self.label(side_x(n, 210), 74, n, 14, "#e6fff9")


def main():
    fonts = Path(sys.argv[1])
    css = ""
    for family, file in (("Orbitron", "orbitron/files/orbitron-latin-700-normal.woff2"), ("Cinzel", "cinzel/files/cinzel-latin-700-normal.woff2"),
                         ("IM Fell English SC", "im-fell-english-sc/files/im-fell-english-sc-latin-400-normal.woff2")):
        data = base64.b64encode((fonts / file).read_bytes()).decode()
        css += f"@font-face{{font-family:'{family}';font-weight:700;src:url(data:font/woff2;base64,{data})}}"

    with sync_playwright() as p:
        browser = p.chromium.launch()

        def draw(page, skin, content, w=W, h=H):
            page.set_content(f'<style>{css}body{{margin:0;background:transparent}}</style><svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block"><defs>{skin.defs}</defs>{content}</svg>')
            page.evaluate("document.fonts.ready")
            return Image.open(BytesIO(page.screenshot(omit_background=True, clip={"x": 0, "y": 0, "width": w, "height": h}))).convert("RGBA")

        for skin in (Cyberpunk(), Steampunk(), Mystery()):
            folder = SKINS / skin.folder
            folder.mkdir(parents=True, exist_ok=True)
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
