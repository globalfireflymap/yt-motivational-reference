"""Timeline -> book pages (JPEG slices) -> ffmpeg composite with footage, narration and music."""
import random
import subprocess

from PIL import Image, ImageDraw

import book
import config
from assets import emoji_image, font


def _stickers_for(script):
    out = []
    for sec in script["sections"]:
        imgs = [im for im in (emoji_image(e, 220) for e in sec["stickers"]) if im is not None]
        out.append(imgs or [emoji_image("💪", 220)])
    return out


def build_timeline(script, spans, total, subs):
    """List of (start, end, state) where state = (section, sticker_idx, subtitle_text)."""
    cuts = {0.0, total}
    for s, _ in spans:
        cuts.add(s)
    sec_starts = [s for s, _ in spans]
    for i, s in enumerate(sec_starts):
        end = sec_starts[i + 1] if i + 1 < len(sec_starts) else total
        t = s + config.STICKER_SECONDS
        while t < end:
            cuts.add(t)
            t += config.STICKER_SECONDS
    sub_windows = []
    for i, c in enumerate(subs):
        nxt = subs[i + 1]["start"] if i + 1 < len(subs) else total
        end = min(nxt, c["end"] + 0.6)
        sub_windows.append((c["start"], end, c["text"]))
        cuts.update((c["start"], end))
    cuts = sorted(t for t in cuts if 0 <= t <= total)

    def section_at(t):
        idx = 0
        for i, s in enumerate(sec_starts):
            if t >= s - 1e-6:
                idx = i
        return idx

    timeline, si = [], 0
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 1 / config.FPS:
            continue
        mid = (a + b) / 2
        sec = section_at(mid)
        stk = int((mid - sec_starts[sec]) // config.STICKER_SECONDS)
        while si < len(sub_windows) and sub_windows[si][1] <= mid:
            si += 1
        text = sub_windows[si][2] if si < len(sub_windows) and sub_windows[si][0] <= mid < sub_windows[si][1] else ""
        state = (sec, stk, text)
        if timeline and timeline[-1][2] == state:
            timeline[-1] = (timeline[-1][0], b, state)
        else:
            timeline.append((a, b, state))
    return timeline


def render_pages(script, timeline, out_dir):
    base = book.make_base(script["title"])
    cards = [book.make_card_layer(i, s["card_title"], s["card_points"]) for i, s in enumerate(script["sections"])]
    stickers = _stickers_for(script)
    cache, lines = {}, []
    for a, b, (sec, stk, text) in timeline:
        if (sec, stk, text) not in cache:
            pool = stickers[sec]
            img = book.render_page(base, cards[sec], pool[stk % len(pool)], sec + stk, sec * 100 + stk, text)
            p = out_dir / f"page{len(cache):05d}.jpg"
            img.save(p, quality=90)
            cache[(sec, stk, text)] = p.name
        lines.append(f"file '{cache[(sec, stk, text)]}'\nduration {b - a:.3f}\n")
    lines.append(f"file '{cache[timeline[-1][2]]}'\n")
    lst = out_dir / "pages.txt"
    lst.write_text("".join(lines), encoding="utf-8")
    print(f"  {len(cache)} unique pages, {len(timeline)} slices")
    return lst


def compose(pages_list, footage, narration, total, out_path):
    music = sorted((config.ASSETS_DIR / "music").glob("*.mp3"))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stats",
           "-f", "concat", "-safe", "0", "-i", str(pages_list.name),
           "-i", str(footage), "-i", str(narration)]
    fade_out = max(0, total - 1.5)
    vf = (f"[0:v]fps={config.FPS},format=yuv420p,setsar=1[bg];"
          f"[1:v]setpts=PTS-STARTPTS[fg];"
          f"[bg][fg]overlay={book.PX}:{book.PY}:eof_action=repeat,"
          f"fade=t=in:d=1,fade=t=out:st={fade_out:.2f}:d=1.5[v];")
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(random.choice(music))]
        af = (f"[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=1.0[n];"
              f"[3:a]aresample=48000,aformat=channel_layouts=stereo,volume={config.MUSIC_VOLUME},"
              f"afade=t=out:st={fade_out:.2f}:d=1.5[m];"
              f"[n][m]amix=inputs=2:duration=first:normalize=0[a]")
    else:
        af = "[2:a]aresample=48000,aformat=channel_layouts=stereo[a]"
    cmd += ["-filter_complex", vf + af, "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", str(config.FPS),
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_path)]
    subprocess.run(cmd, check=True, cwd=pages_list.parent)
    return out_path


def thumbnail(script, footage, out_path):
    frame = out_path.with_suffix(".frame.jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "3", "-i", str(footage), "-frames:v", "1", str(frame)],
                   check=True)
    W, H = 1280, 720
    bg = Image.open(frame).convert("RGB").resize((W, H), Image.LANCZOS)
    img = bg.convert("RGBA")
    shade = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(shade)
    for x in range(W):
        d.line((x, 0, x, H), fill=int(225 * max(0, 1 - x / (W * 0.78))))
    img = Image.composite(Image.new("RGBA", (W, H), (25, 12, 4, 255)), img, shade)
    d = ImageDraw.Draw(img)
    d.rectangle((14, 14, W - 14, H - 14), outline=book.GOLD, width=6)
    d.rectangle((28, 28, W - 28, H - 28), outline=(150, 115, 55), width=2)

    words = script["thumbnail_text"].upper().split()
    max_w = W - 520  # keep clear of the sticker on the right
    for size in (120, 108, 96, 84, 72):
        f = font("cinzel", size)
        lines, cur = [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if cur and d.textlength(trial, font=f) > max_w:
                lines.append(cur)
                cur = w
            else:
                cur = trial
        lines.append(cur)
        if len(lines) <= 4 and all(d.textlength(l, font=f) <= max_w for l in lines):
            break
    y = H // 2 - len(lines) * (size + 18) // 2
    for i, ln in enumerate(lines):
        color = (246, 214, 120) if i == len(lines) - 1 else (250, 240, 220)
        d.text((70, y), ln, font=f, fill=color, stroke_width=6, stroke_fill=(20, 10, 4))
        y += size + 18
    st = emoji_image(script["sections"][0]["stickers"][0], 260)
    if st:
        img.alpha_composite(st.rotate(-10, expand=True, resample=Image.BICUBIC), (W - 380, 40))
    img.convert("RGB").save(out_path, quality=92)
    return out_path
