"""Free fonts (Google Fonts, OFL) and emoji stickers (Noto Emoji, Apache-2.0 / Twemoji CC-BY 4.0)."""
import io

import requests
from PIL import Image, ImageFilter, ImageFont

import config

FONT_DIR = config.CACHE_DIR / "fonts"
EMOJI_DIR = config.CACHE_DIR / "emoji"
FONT_DIR.mkdir(parents=True, exist_ok=True)
EMOJI_DIR.mkdir(parents=True, exist_ok=True)

GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FONTS = {
    "fell": [GF + "imfellenglish/IMFellEnglish-Regular.ttf", GF + "imfellenglish/IMFeENrm28P.ttf"],
    "fell_italic": [GF + "imfellenglish/IMFellEnglish-Italic.ttf", GF + "imfellenglish/IMFeENit28P.ttf"],
    "cinzel": [GF + "cinzel/Cinzel%5Bwght%5D.ttf"],
    "garamond": [GF + "ebgaramond/EBGaramond%5Bwght%5D.ttf"],
}
FALLBACKS = ["DejaVuSerif.ttf", "georgia.ttf", "times.ttf", "C:/Windows/Fonts/georgia.ttf"]


def font_path(name):
    p = FONT_DIR / f"{name}.ttf"
    if not p.exists():
        for url in FONTS[name]:
            try:
                r = requests.get(url, timeout=30)
                if r.status_code == 200 and len(r.content) > 10000:
                    p.write_bytes(r.content)
                    break
            except requests.RequestException:
                pass
    return p if p.exists() else None


_font_cache = {}


def font(name, size):
    key = (name, size)
    if key not in _font_cache:
        p = font_path(name)
        f = None
        if p:
            f = ImageFont.truetype(str(p), size)
            if name in ("cinzel", "garamond"):
                try:
                    f.set_variation_by_axes([700 if name == "cinzel" else 500])
                except Exception:
                    pass
        else:
            for fb in FALLBACKS:
                try:
                    f = ImageFont.truetype(fb, size)
                    break
                except OSError:
                    continue
        _font_cache[key] = f or ImageFont.load_default(size)
    return _font_cache[key]


def _codepoints(emoji, keep_fe0f=False):
    cps = [f"{ord(c):x}" for c in emoji if keep_fe0f or ord(c) != 0xFE0F]
    return cps


def emoji_image(emoji, size=230):
    """Download emoji PNG and return it styled like a die-cut sticker (white border + shadow)."""
    emoji = emoji.strip()
    if not emoji:
        return None
    name = "_".join(_codepoints(emoji))
    cache = EMOJI_DIR / f"{name}.png"
    if not cache.exists():
        urls = [
            f"https://fonts.gstatic.com/s/e/notoemoji/latest/{name}/512.png",
            f"https://cdn.jsdelivr.net/gh/jdecked/twemoji@latest/assets/72x72/{'-'.join(_codepoints(emoji))}.png",
            f"https://cdn.jsdelivr.net/gh/jdecked/twemoji@latest/assets/72x72/{'-'.join(_codepoints(emoji, True))}.png",
        ]
        for u in urls:
            try:
                r = requests.get(u, timeout=20)
                if r.status_code == 200:
                    Image.open(io.BytesIO(r.content)).verify()
                    cache.write_bytes(r.content)
                    break
            except Exception:
                continue
    if not cache.exists():
        return None
    img = Image.open(cache).convert("RGBA")
    img = img.resize((size, int(size * img.height / img.width)), Image.LANCZOS)
    return _stickerize(img)


def _stickerize(img, border=12):
    pad = border * 3
    canvas = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    canvas.paste(img, (pad, pad), img)
    alpha = canvas.getchannel("A").point(lambda a: 255 if a > 40 else 0)
    outline = alpha.filter(ImageFilter.MaxFilter(border * 2 + 1)).filter(ImageFilter.GaussianBlur(1))
    white = Image.new("RGBA", canvas.size, (250, 244, 228, 255))
    white.putalpha(outline)
    shadow = Image.new("RGBA", canvas.size, (40, 25, 10, 0))
    shadow.putalpha(outline.filter(ImageFilter.GaussianBlur(8)).point(lambda a: int(a * 0.55)))
    out = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    out.alpha_composite(shadow, (6, 8))
    out.alpha_composite(white)
    out.alpha_composite(canvas)
    return out
