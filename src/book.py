"""Procedurally drawn 'old knowledge book' layout.

Left page  : chapter card (summary of what the narration is talking about) + sticker
Right page : stock-footage 'illustration plate' + subtitles written in ink
"""
import random
import textwrap

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import config
from assets import font

W, H = config.W, config.H
INK = (48, 30, 16)
INK_SOFT = (96, 66, 38)
GOLD = (196, 158, 84)
RED_WAX = (128, 22, 20)

# page geometry
TOP, BOTTOM = 52, 1030
LEFT_PAGE = (78, 958)
RIGHT_PAGE = (962, 1842)
# footage plate on the right page (16:9, even numbers for x264)
PX, PY, PW, PH = 1002, 122, 800, 450
SUB_BOX = (1012, 610, 1792, 960)

STICKER_SPOTS = [  # (x, y) top-left positions on the left page; sticker is ~300px
    (120, 690), (590, 700), (360, 705),
]


def roman(n):
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


def _noise(size, sigma, base=128):
    return Image.effect_noise(size, sigma).point(lambda v: max(0, min(255, v - 128 + base)))


def _parchment(size, seed):
    rnd = random.Random(seed)
    w, h = size
    img = Image.new("RGB", size, (233, 214, 168))
    grain = _noise(size, 22).convert("RGB")
    img = ImageChops.multiply(img, Image.merge("RGB", [grain.getchannel(0).point(lambda v: 190 + v // 4)] * 3))
    # cloudy blotches + coffee stains
    blot = Image.new("L", size, 0)
    d = ImageDraw.Draw(blot)
    for _ in range(26):
        x, y, r = rnd.randint(0, w), rnd.randint(0, h), rnd.randint(40, 220)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.randint(20, 60))
    blot = blot.filter(ImageFilter.GaussianBlur(60))
    img = Image.composite(Image.new("RGB", size, (190, 150, 95)), img, blot)
    ring = Image.new("L", size, 0)
    d = ImageDraw.Draw(ring)
    for _ in range(2):
        x, y, r = rnd.randint(80, w - 80), rnd.randint(80, h - 80), rnd.randint(50, 90)
        d.ellipse((x - r, y - r, x + r, y + r), outline=70, width=5)
    img = Image.composite(Image.new("RGB", size, (150, 105, 60)), img, ring.filter(ImageFilter.GaussianBlur(3)))
    # burnt / aged edges
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rectangle((30, 30, w - 30, h - 30), fill=255)
    edge = ImageChops.invert(m.filter(ImageFilter.GaussianBlur(45)))
    img = Image.composite(Image.new("RGB", size, (120, 78, 40)), img, edge.point(lambda v: int(v * 0.8)))
    return img


def _leather(size):
    base = Image.new("RGB", size, (78, 40, 22))
    n = _noise(size, 40).filter(ImageFilter.GaussianBlur(1.2))
    tex = Image.merge("RGB", [n.point(lambda v: 150 + v // 3)] * 3)
    img = ImageChops.multiply(base.point(lambda v: min(255, v * 2)), tex)
    vign = Image.new("L", size, 0)
    ImageDraw.Draw(vign).rectangle((60, 60, size[0] - 60, size[1] - 60), fill=255)
    vign = ImageChops.invert(vign.filter(ImageFilter.GaussianBlur(80)))
    return Image.composite(Image.new("RGB", size, (25, 12, 6)), img, vign)


def _ornament_corner(d, x, y, sx, sy, color, s=26):
    d.line((x, y, x + sx * s, y), fill=color, width=3)
    d.line((x, y, x, y + sy * s), fill=color, width=3)
    d.polygon([(x + sx * 8, y + sy * 8), (x + sx * 14, y + sy * 14), (x + sx * 8, y + sy * 20), (x + sx * 2, y + sy * 14)],
              fill=color)


def _diamond(d, cx, cy, r, color):
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=color)


def make_base(title, channel_name="Better Day by Day"):
    img = _leather((W, H))
    d = ImageDraw.Draw(img)
    # gold tooling on the cover
    d.rounded_rectangle((22, 14, W - 22, H - 14), radius=28, outline=GOLD, width=3)
    d.rounded_rectangle((34, 26, W - 34, H - 26), radius=22, outline=(150, 115, 55), width=1)

    # page stack (edges under the pages)
    for k in range(7, 0, -1):
        c = 200 - k * 12
        d.rounded_rectangle((LEFT_PAGE[0] - k * 3, TOP + k * 2, RIGHT_PAGE[1] + k * 3, BOTTOM + k * 3), radius=10,
                            fill=(c, c - 22, c - 60))

    for i, (x0, x1) in enumerate((LEFT_PAGE, RIGHT_PAGE)):
        page = _parchment((x1 - x0, BOTTOM - TOP), seed=i + 7)
        img.paste(page, (x0, TOP))

    # gutter shadow in the middle of the book
    shade = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(shade)
    for k in range(70):
        sd.line((960 - k, TOP, 960 - k, BOTTOM), fill=int(150 * (1 - k / 70) ** 2))
        sd.line((960 + k, TOP, 960 + k, BOTTOM), fill=int(150 * (1 - k / 70) ** 2))
    img = Image.composite(Image.new("RGB", (W, H), (60, 35, 15)), img, shade)
    d = ImageDraw.Draw(img)

    # running heads + page numbers
    f = font("cinzel", 22)
    head_l = title.upper() if len(title) < 40 else title[:38].rstrip().upper() + "…"
    d.text(((LEFT_PAGE[0] + 958) // 2, TOP + 38), head_l, font=f, fill=INK_SOFT, anchor="mm")
    d.text(((RIGHT_PAGE[0] + RIGHT_PAGE[1]) // 2, TOP + 38), channel_name.upper(), font=f, fill=INK_SOFT, anchor="mm")
    for cx in ((LEFT_PAGE[0] + 958) // 2, (RIGHT_PAGE[0] + RIGHT_PAGE[1]) // 2):
        d.line((cx - 150, TOP + 58, cx + 150, TOP + 58), fill=INK_SOFT, width=1)
        _diamond(d, cx, TOP + 58, 4, INK_SOFT)

    # frame around the footage plate
    m = 14
    d.rectangle((PX - m - 10, PY - m - 10, PX + PW + m + 10, PY + PH + m + 10), outline=INK, width=2)
    d.rectangle((PX - m, PY - m, PX + PW + m, PY + PH + m), outline=INK_SOFT, width=5)
    for (x, y, sx, sy) in ((PX - m - 10, PY - m - 10, 1, 1), (PX + PW + m + 10, PY - m - 10, -1, 1),
                           (PX - m - 10, PY + PH + m + 10, 1, -1), (PX + PW + m + 10, PY + PH + m + 10, -1, -1)):
        _ornament_corner(d, x, y, sx, sy, INK)
    # shadow beneath where the footage will sit
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rectangle((PX + 8, PY + 10, PX + PW + 8, PY + PH + 10), fill=140)
    img = Image.composite(Image.new("RGB", (W, H), (70, 45, 20)), img, sh.filter(ImageFilter.GaussianBlur(10)))
    return img


def make_card_layer(section_idx, card_title, points):
    """An aged note card pinned on the left page, with a wax seal."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cw, ch = 780, 560
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    paper = _parchment((cw, ch), seed=100 + section_idx).point(lambda v: min(255, int(v * 1.06)))
    card.paste(paper, (0, 0))
    d = ImageDraw.Draw(card)
    d.rectangle((14, 14, cw - 14, ch - 14), outline=INK_SOFT, width=2)
    d.rectangle((22, 22, cw - 22, ch - 22), outline=INK_SOFT, width=1)

    d.text((cw // 2, 70), f"CAPÍTULO {roman(section_idx + 1)}", font=font("cinzel", 28), fill=RED_WAX, anchor="mm")
    y = 112
    title_font = font("cinzel", 46)
    for line in textwrap.wrap(card_title.upper(), 22)[:2]:
        d.text((cw // 2, y + 26), line, font=title_font, fill=INK, anchor="mm")
        y += 60
    d.line((cw // 2 - 200, y + 14, cw // 2 + 200, y + 14), fill=INK_SOFT, width=2)
    _diamond(d, cw // 2, y + 14, 7, INK)
    y += 50
    pf = font("fell", 36)
    for p in points[:4]:
        lines = textwrap.wrap(p, 34)[:2]
        _diamond(d, 70, y + 20, 8, RED_WAX)
        for ln in lines:
            d.text((96, y), ln, font=pf, fill=INK)
            y += 44
        y += 14
    card = card.crop((0, 0, cw, max(380, y + 40)))
    d = ImageDraw.Draw(card)
    ch = card.height
    d.rectangle((14, 14, cw - 14, ch - 14), outline=INK_SOFT, width=2)
    d.rectangle((22, 22, cw - 22, ch - 22), outline=INK_SOFT, width=1)

    # wax seal
    seal = Image.new("RGBA", (110, 110), (0, 0, 0, 0))
    sd = ImageDraw.Draw(seal)
    sd.ellipse((6, 6, 104, 104), fill=RED_WAX)
    sd.ellipse((22, 22, 88, 88), outline=(170, 50, 40), width=3)
    sd.text((55, 56), roman(section_idx + 1), font=font("cinzel", 30), fill=(200, 90, 70), anchor="mm")

    shadow = Image.new("RGBA", (cw + 60, ch + 60), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle((30, 34, cw + 30, ch + 34), fill=(50, 30, 10, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    angle = random.Random(section_idx).uniform(-2.2, 2.2)
    card = card.rotate(angle, resample=Image.BICUBIC, expand=True)
    shadow = shadow.rotate(angle, resample=Image.BICUBIC, expand=True)
    x, y = 128, 140
    layer.alpha_composite(shadow, (x - 30, y - 30))
    layer.alpha_composite(card, (x, y))
    layer.alpha_composite(seal, (x - 30, y - 34))
    return layer


def place_sticker(layer, sticker, spot_idx, seed):
    if sticker is None:
        return
    s = sticker.rotate(random.Random(seed).uniform(-14, 14), resample=Image.BICUBIC, expand=True)
    x, y = STICKER_SPOTS[spot_idx % len(STICKER_SPOTS)]
    layer.alpha_composite(s, (x, y))


def draw_subtitle(img, text):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = SUB_BOX
    f = font("garamond", 54)
    lines = textwrap.wrap(text, 26)[:4]
    lh = 70
    y = (y0 + y1) // 2 - len(lines) * lh // 2
    for ln in lines:
        d.text(((x0 + x1) // 2 + 2, y + 2), ln, font=f, fill=(150, 115, 70), anchor="ma")
        d.text(((x0 + x1) // 2, y), ln, font=f, fill=INK, anchor="ma")
        y += lh


def render_page(base, card_layer, sticker, spot_idx, sticker_seed, subtitle):
    img = base.convert("RGBA")
    img.alpha_composite(card_layer)
    place_sticker(img, sticker, spot_idx, sticker_seed)
    img = img.convert("RGB")
    if subtitle:
        draw_subtitle(img, subtitle)
    return img
