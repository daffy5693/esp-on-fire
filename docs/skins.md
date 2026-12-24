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

## Making your own

Copy one of the supplied folders, rename it and change the pictures. All of them are PNG files.

| File | Content |
|---|---|
| `skin.json` | name, colors and positions |
| `base.png` | the whole picture with nothing pressed, in the size given in `skin.json` |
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
  "size": [760, 520],
  "background": "#07060f",
  "text": "#d8f6ff",
  "accent": "#ff2bd6",
  "buttons": {"A": [545, 254], "B": [584, 215]},
  "sticks": {
    "left": {"center": [225, 215], "travel": 16},
    "right": {"center": [455, 322], "travel": 16}
  },
  "triggers": {
    "empty": "#120a24",
    "full": "#ff2bd6",
    "LT": {"box": [173, 42, 74, 18], "direction": "right"},
    "RT": {"box": [513, 42, 74, 18], "direction": "left"}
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

## The supplied skins

*Cyberpunk Neon*, *Steampunk Gold* and *Mystery Dark* are drawn by
[`tools/make_skins.py`](../tools/make_skins.py). To change them, edit the script and see
[Development](development.md#drawing-the-skins).
