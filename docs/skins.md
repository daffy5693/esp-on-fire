# Skins

[Back to the overview](../README.md)

A skin is a folder in `skins` with pictures and a file `skin.json`. It contains no code.
Choose it at the top right of the controller window; *Open skins folder* in the same menu
shows where to put new ones. New folders appear in the menu without a restart.

To try a skin without any hardware, run

```
py esp_on_fire.py --demo
```

It presses all buttons in turn and moves the sticks and triggers.

## Making your own from two pictures

This is the easy way, and how the supplied skins were made. You need two pictures with
1536 x 1024 pixels: the controller at rest, and the same picture with everything pressed.

1. Use [`skins/template/normal.png`](../skins/template/normal.png) as the layout. Paint over it, or
   give it to an image generator with a description of the style and these rules: keep the position,
   size and shape of all buttons, sticks and the two dark bars; front view; sticks centered;
   nothing pressed.
2. Make the second picture from the finished first one, with
   [`skins/template/pressed.png`](../skins/template/pressed.png): everything that is yellow there lights up,
   the rest stays the same.
3. Cut out the parts (needs `py -m pip install pillow`):

```
py tools/cut_skin.py normal.png pressed.png skins/my-skin --name "My skin" --accent "#ff3fb4" --full "#ff3fb4"
```

If the sticks do not sit exactly on the template, give their centers with `--left X Y`,
`--right X Y` and `--right-pressed X Y`, and their size with `--radius`. `--help` shows all options.

## Files of a skin

You can also make or change the single pictures by hand. All of them are PNG files.

| File | Content |
|---|---|
| `skin.json` | name, colors and positions |
| `base.png` | the whole picture with nothing pressed and without the movable parts of the sticks, in the size given in `skin.json` |
| `A.png`, `B.png`, `X.png`, `Y.png`, `LB.png`, `RB.png`, `LT.png`, `RT.png`, `UP.png`, `DOWN.png`, `LEFT.png`, `RIGHT.png`, `BACK.png`, `START.png`, `GUIDE.png` | the pressed button, drawn over `base.png`; `START` is the Menu button, `GUIDE` is Home |
| `stick.png` | the movable part of a stick, used for both |
| `stick-pressed.png` | the same while the stick is pressed (optional) |

A button without a picture is not highlighted; everything else still works. For
high-resolution screens you can add every picture in exactly double size as `A@2x.png`,
`base@2x.png` and so on. Without them the normal pictures are enlarged.

## `skin.json`

Positions are pixels in `base.png`, counted from the top left corner.

```json
{
  "name": "My skin",
  "author": "Your name",
  "size": [768, 512],
  "background": "#07060f",
  "text": "#d8f6ff",
  "accent": "#ff2bd6",
  "buttons": {"A": [549, 250], "B": [588, 211]},
  "sticks": {
    "left": {"center": [227, 212], "travel": 14},
    "right": {"center": [460, 319], "travel": 14}
  },
  "triggers": {
    "empty": "#120a24",
    "full": "#ff2bd6",
    "LT": {"box": [177, 38, 74, 18], "direction": "right"},
    "RT": {"box": [517, 38, 74, 18], "direction": "left"}
  }
}
```

| Entry | Meaning |
|---|---|
| `name` | shown in the menu, up to 40 characters |
| `size` | width and height of `base.png`, 200 to 2000 |
| `background`, `text`, `accent` | colors of the lines above and below the picture, always `#rrggbb` |
| `buttons` | center of each button picture |
| `sticks` | `center` at rest, `travel`: how far the picture moves, in pixels |
| `triggers` | `box` is x, y, width and height of the level bar, `direction` where it grows to: `left`, `right`, `up` or `down` |

The level bars are drawn **behind** `base.png`, so the picture needs a transparent opening
there. This allows bars with round corners.

A skin with a mistake in `skin.json` does not appear in the menu. If a picture is broken, the
window says so and keeps the previous skin.

`LT.png` and `RT.png` lie over the bars as well and need the same opening.

## The supplied skins

*Neutral* is the default and made from the template itself.
The artwork of *Cyberpunk Neon*, *Steampunk Gold* and *Mystery Dark* was created with ChatGPT
from the template and cut out with [`tools/cut_skin.py`](../tools/cut_skin.py).
