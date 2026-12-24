#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Cuts a skin out of two pictures: the controller at rest and the same with everything pressed.

Both pictures have to follow skins/template (1536 x 1024). See docs/skins.md. Needs: pip install pillow
Example: python tools/cut_skin.py normal.png pressed.png skins/my-skin --name "My skin" --accent "#ff3fb4"
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

SIZE = (1536, 1024)                                                     # everything here is in double size
TEMPLATE = Path(__file__).resolve().parent.parent / "skins" / "template" / "pressed.png"
SEEDS = {"A": (1068, 500), "B": (1146, 422), "X": (990, 422), "Y": (1068, 344), "LB": (340, 220), "RB": (1196, 220),
         "LT": (350, 140), "RT": (1186, 140), "BACK": (656, 420), "START": (836, 420), "GUIDE": (738, 350)}
PAD = (618, 636)                                                        # center of the D-pad
ARMS = {"UP": ((-90, -120), (90, -120)), "DOWN": ((-90, 120), (90, 120)), "LEFT": ((-120, -90), (-120, 90)), "RIGHT": ((120, -90), (120, 90))}
SLOTS = {"LT": (354, 76, 148, 36), "RT": (1034, 76, 148, 36)}


def color(text):
    if len(text) != 7 or text[0] != "#":
        raise argparse.ArgumentTypeError("use a color like #1a2b3c")
    int(text[1:], 16)
    return text


def circle(center, radius, feather):
    mask = Image.new("L", SIZE, 0)
    x, y = center
    ImageDraw.Draw(mask).ellipse((x - radius, y - radius, x + radius, y + radius), fill=255)
    return mask.filter(ImageFilter.GaussianBlur(feather))


def area(seed, grow, feather):
    """The yellow area of the template around seed, without holes from lettering, slightly larger and with soft edges."""
    template = Image.open(TEMPLATE).convert("RGB")
    ImageDraw.floodfill(template, seed, (0, 0, 255), thresh=90)
    mask = Image.new("L", SIZE, 0)
    mask.paste(255, mask=ImageChops.difference(template, Image.new("RGB", SIZE, (0, 0, 255))).convert("L").point(lambda v: 255 if v == 0 else 0))
    mask = mask.filter(ImageFilter.MaxFilter(25)).filter(ImageFilter.MinFilter(25 - 2 * grow))
    return mask.filter(ImageFilter.GaussianBlur(feather))


def without_slots(mask):
    for x, y, w, h in SLOTS.values():
        hole = Image.new("L", (w * 4, h * 4), 255)
        ImageDraw.Draw(hole).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), 56, fill=0)
        box = (x, y, x + w, y + h)
        mask.paste(ImageChops.multiply(mask.crop(box), hole.resize((w, h), Image.LANCZOS)), box)
    return mask


def save(picture, folder, name):
    picture.save(folder / f"{name}@2x.png", optimize=True)
    # reduce with premultiplied alpha, otherwise soft edges get dark fringes
    picture.convert("RGBa").resize((picture.width // 2, picture.height // 2), Image.LANCZOS).convert("RGBA").save(folder / f"{name}.png", optimize=True)


def cut(picture, mask, folder, name, center=None):
    """Save the masked part; returns its center in normal size."""
    a, b, c, d = mask.point(lambda v: 255 if v > 3 else 0).getbbox()
    if center:                                                          # sticks: exactly around their center
        r = max(center[0] - a, c - center[0], center[1] - b, d - center[1])
        a, b, c, d = center[0] - r, center[1] - r, center[0] + r, center[1] + r
    a, b = a - a % 2, b - b % 2                                         # whole pixels in normal size, even width there
    c, d = c + -(c - a) % 4, d + -(d - b) % 4
    result = picture.convert("RGBA")
    result.putalpha(mask)
    save(result.crop((a, b, c, d)), folder, name)
    return [(a + c) // 4, (b + d) // 4]


def main():
    p = argparse.ArgumentParser(description="Cut a skin out of two pictures")
    p.add_argument("normal")
    p.add_argument("pressed")
    p.add_argument("folder", type=Path)
    p.add_argument("--name", required=True)
    p.add_argument("--author", default="")
    for option, default in (("background", "#0b0b10"), ("text", "#f0f0f0"), ("accent", "#ffb52e"), ("empty", "#16151a"), ("full", "#ffb52e")):
        p.add_argument("--" + option, type=color, default=default)
    p.add_argument("--left", type=int, nargs=2, default=(458, 422), metavar=("X", "Y"), help="center of the left stick in the normal picture")
    p.add_argument("--right", type=int, nargs=2, default=(918, 636), metavar=("X", "Y"), help="center of the right stick; its picture is used for both")
    p.add_argument("--right-pressed", type=int, nargs=2, metavar=("X", "Y"), help="the same in the pressed picture")
    p.add_argument("--radius", type=int, default=66, help="radius of the movable part of a stick")
    p.add_argument("--radius-pressed", type=int, default=70)
    p.add_argument("--well", type=color, help="color below the sticks, by default a dark one taken from the picture")
    p.add_argument("--travel", type=int, default=14)
    o = p.parse_args()
    normal, pressed = (Image.open(f).convert("RGB") for f in (o.normal, o.pressed))
    if normal.size != SIZE or pressed.size != SIZE:
        p.error(f"both pictures need {SIZE[0]} x {SIZE[1]} pixels")
    o.folder.mkdir(parents=True, exist_ok=True)

    # The sticks move, so the picture below them needs an empty, dark well
    base = normal.copy()
    for center in (o.left, o.right):
        ring = ImageChops.subtract(circle(center, o.radius + 9, .1), circle(center, o.radius + 4, .1))
        edge = ImageStat.Stat(normal, ring).mean
        edge = [v * min(1, 24 / max(1, sum(edge) / 3)) for v in edge]   # the hue of the surrounding, but always dark
        if o.well:
            base.paste(o.well, mask=circle(center, o.radius + 1, .1))
            continue
        for radius, light in ((o.radius + 4, 1), (o.radius - 10, .8), (o.radius - 26, .6)):
            base.paste(tuple(int(v * light) for v in edge), mask=circle(center, radius, 2 if light == 1 else 9))
    base.putalpha(without_slots(Image.new("L", SIZE, 255)))
    save(base, o.folder, "base")
    cut(normal, circle(o.right, o.radius, 1.2), o.folder, "stick", o.right)
    at = o.right_pressed or o.right
    cut(pressed, circle(at, o.radius_pressed, 3), o.folder, "stick-pressed", at)

    buttons = {}
    for name, seed in SEEDS.items():
        buttons[name] = cut(pressed, without_slots(area(seed, 5 if name[1:] in ("T", "B") else 8, 3)), o.folder, name)
    cross = area(PAD, 8, 3)
    for name, corners in ARMS.items():
        wedge = Image.new("L", SIZE, 0)
        points = [PAD] + [(PAD[0] + x, PAD[1] + y) for x, y in corners]
        ImageDraw.Draw(wedge).polygon(points, fill=255)
        buttons[name] = cut(pressed, ImageChops.multiply(cross, wedge.filter(ImageFilter.GaussianBlur(2))), o.folder, name)

    (o.folder / "skin.json").write_text(json.dumps({
        "name": o.name, "author": o.author, "size": [v // 2 for v in SIZE],
        "background": o.background, "text": o.text, "accent": o.accent, "buttons": buttons,
        "sticks": {n: {"center": [round(v / 2) for v in c], "travel": o.travel} for n, c in (("left", o.left), ("right", o.right))},
        "triggers": {**{n: {"box": [v // 2 for v in box], "direction": "right" if n == "LT" else "left"} for n, box in SLOTS.items()},
                     "empty": o.empty, "full": o.full},
    }, indent=2) + "\n", encoding="utf-8")
    print(o.name, sum(f.stat().st_size for f in o.folder.iterdir()) // 1024, "KB")


if __name__ == "__main__":
    main()
