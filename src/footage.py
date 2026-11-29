"""Free stock footage (Pexels, Pixabay fallback) -> one footage track matching the narration."""
import math
import random
import subprocess

import requests

import config

FOOT_CACHE = config.CACHE_DIR / "footage"
FOOT_CACHE.mkdir(parents=True, exist_ok=True)


def _pexels(query, n=6):
    if not config.PEXELS_API_KEY:
        return []
    r = requests.get(
        "https://api.pexels.com/videos/search",
        headers={"Authorization": config.PEXELS_API_KEY},
        params={"query": query, "orientation": "landscape", "per_page": 15, "size": "medium"},
        timeout=30,
    )
    if r.status_code != 200:
        print("  pexels", r.status_code, r.text[:120])
        return []
    out = []
    for v in r.json().get("videos", []):
        files = [f for f in v["video_files"] if f.get("width") and f["width"] >= f.get("height", 0) and 960 <= f["width"] <= 1920]
        if not files:
            continue
        f = min(files, key=lambda f: abs(f["width"] - 1280))
        out.append({"id": f"px{v['id']}", "url": f["link"], "duration": v.get("duration", 10)})
    random.shuffle(out)
    return out[:n]


def _pixabay(query, n=6):
    if not config.PIXABAY_API_KEY:
        return []
    r = requests.get(
        "https://pixabay.com/api/videos/",
        params={"key": config.PIXABAY_API_KEY, "q": query, "per_page": 20, "safesearch": "true"},
        timeout=30,
    )
    if r.status_code != 200:
        return []
    out = []
    for h in r.json().get("hits", []):
        v = h["videos"].get("medium") or h["videos"].get("large")
        if v and v.get("url") and v.get("width", 0) >= v.get("height", 1):
            out.append({"id": f"pb{h['id']}", "url": v["url"], "duration": h.get("duration", 10)})
    random.shuffle(out)
    return out[:n]


def _download(clip):
    path = FOOT_CACHE / f"{clip['id']}.mp4"
    if not path.exists():
        with requests.get(clip["url"], stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(path, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
    return path


def _pool_for(queries, used_ids):
    pool = []
    for q in queries:
        for clip in _pexels(q) or _pixabay(q):
            if clip["id"] in used_ids:
                continue
            try:
                clip["path"] = _download(clip)
            except Exception as e:
                print("  download failed:", e)
                continue
            used_ids.add(clip["id"])
            pool.append(clip)
            if len(pool) >= 3 * len(queries):
                return pool
        if len(pool) >= 8:
            break
    return pool


def _look(pw, ph):
    vf = f"scale={pw}:{ph}:force_original_aspect_ratio=increase,crop={pw}:{ph},fps={config.FPS},setsar=1"
    if config.SEPIA_FOOTAGE:
        vf += ",eq=saturation=0.6:contrast=1.06,colorbalance=rs=.10:gs=.03:bs=-.10,vignette=PI/5"
    return vf + ",format=yuv420p"


def _segment(clip, frames, pw, ph, out):
    max_start = max(0.0, float(clip.get("duration", 10)) - frames / config.FPS - 0.5)
    start = random.uniform(0, max_start) if max_start > 0 else 0
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-ss", f"{start:.2f}", "-i", str(clip["path"]),
         "-vf", _look(pw, ph), "-frames:v", str(frames), "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(out)],
        check=True,
    )


def _fallback_segment(frames, pw, ph, out):
    src = f"gradients=s={pw}x{ph}:c0=0x2b1d10:c1=0x8a6a3a:c2=0x4a3420:speed=0.004:r={config.FPS}"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", src, "-vf", "vignette=PI/4,format=yuv420p",
           "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", str(out)]
    if subprocess.run(cmd).returncode != 0:
        cmd[5] = f"color=c=0x4a3420:s={pw}x{ph}:r={config.FPS}"
        subprocess.run(cmd, check=True)


def build_track(script, spans, total, pw, ph, out_dir):
    used, segs = set(), []
    starts = [s for s, _ in spans] + [total]
    k = 0
    for i, sec in enumerate(script["sections"]):
        sec_frames = round(starts[i + 1] * config.FPS) - round(starts[i] * config.FPS)
        pool = _pool_for(sec["footage_queries"], used)
        print(f"  section {i + 1}: {len(pool)} clips")
        per = int(config.CLIP_SECONDS * config.FPS)
        n = max(1, math.ceil(sec_frames / per))
        for j in range(n):
            frames = min(per, sec_frames - j * per)
            if frames <= 0:
                break
            out = out_dir / f"seg{k:04d}.mp4"
            if pool:
                _segment(pool[j % len(pool)], frames, pw, ph, out)
            else:
                _fallback_segment(frames, pw, ph, out)
            segs.append(out)
            k += 1
    lst = out_dir / "footage.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in segs), encoding="utf-8")
    track = out_dir / "footage.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(track)],
                   check=True, cwd=out_dir)
    return track
