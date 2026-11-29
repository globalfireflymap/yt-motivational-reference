"""Pipeline: topic research -> AI script -> TTS -> stock footage -> old-book render -> YouTube upload.

    python src/main.py            # normal run (skips if the last upload was < 48h ago)
    python src/main.py --force    # ignore the 48h rule
    python src/main.py --demo     # offline test with data/demo_script.json, no upload
    python src/main.py --no-upload
"""
import argparse
import json
import shutil
import sys

import config
import history
import render
import tts
import writer
import youtube_api
from footage import build_track
from book import PW, PH

FALLBACK_TOPICS = [
    "La disciplina vence a la motivación", "Cómo dejar de procrastinar", "El poder de los hábitos pequeños",
    "Lo que nadie te dice sobre el éxito", "Cómo superar el miedo al fracaso", "La soledad que te hace fuerte",
    "Deja de buscar aprobación", "Cómo reinventarte después de los 30", "El arte de la paciencia",
]


def _rate_pct(rate):
    return float(rate.rstrip("%"))


def voice_in_range(script, work, enforce=True):
    """Synthesize, then make sure the video is VIDEO_MIN..VIDEO_MAX minutes long.

    1) If the narration is off, resize the script using the real words-per-minute of this voice.
    2) If it is still slightly off, nudge the speaking rate (max +-10 points from the default).
    """
    lo, hi = config.VIDEO_MIN_MINUTES * 60, config.VIDEO_MAX_MINUTES * 60
    mid = (lo + hi) / 2
    rate = config.TTS_RATE
    for attempt in range(4):
        narration, total, words, spans = tts.synthesize(script, work, rate)
        print(f"  narration {total / 60:.2f} min (need {lo / 60:.0f}-{hi / 60:.0f}), rate {rate}")
        if not enforce or lo <= total <= hi:
            return narration, total, words, spans
        n_gaps = len(script["sections"]) - 1
        speech = total - n_gaps * tts.SECTION_GAP
        wpm = writer.word_count(script) / (speech / 60)
        if attempt < 2:
            target = int(wpm * (mid - n_gaps * tts.SECTION_GAP) / 60)
            print(f"  resizing script to {target} words ({wpm:.0f} words/min)")
            writer.fit_length(script, target)
        else:
            # duration scales with 1 / (1 + rate); aim for the middle of the window
            base = _rate_pct(config.TTS_RATE)
            speed = (1 + _rate_pct(rate) / 100) * speech / (mid - n_gaps * tts.SECTION_GAP)
            new = int(max(base - 10, min(base + 10, round((speed - 1) * 100))))
            rate = f"{new:+d}%"
    raise RuntimeError(f"Could not fit the video into {lo / 60:.0f}-{hi / 60:.0f} minutes (got {total / 60:.2f}).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--no-upload", action="store_true")
    args = ap.parse_args()

    if not (args.force or args.demo) and not history.is_due():
        print(f"Not due yet: last upload {history.hours_since_last_upload():.1f}h ago "
              f"(< {config.MIN_HOURS_BETWEEN_UPLOADS}h). Exiting.")
        return 0

    work = config.BUILD_DIR
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)

    yt = None if args.demo else youtube_api.client()

    print("1) Script")
    if args.demo:
        script = json.loads((config.DATA_DIR / "demo_script.json").read_text(encoding="utf-8"))
    else:
        refs = youtube_api.reference_titles(yt, config.REFERENCE_CHANNEL_HANDLE) if yt else []
        print(f"  {len(refs)} reference titles")
        script = writer.write_script(refs or FALLBACK_TOPICS, history.used_titles())
    (work / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    print("2) Voice")
    narration, total, words, spans = voice_in_range(script, work, enforce=not args.demo)
    (work / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    subs = tts.subtitle_chunks(words)
    print(f"  total {total / 60:.1f} min, {len(subs)} subtitle lines")

    print("3) Footage")
    footage = build_track(script, spans, total, PW, PH, work)

    print("4) Book pages")
    timeline = render.build_timeline(script, spans, total, subs)
    pages = render.render_pages(script, timeline, work)

    print("5) Compose video")
    video = render.compose(pages, footage, narration, total, work / "video.mp4")
    thumb = render.thumbnail(script, footage, work / "thumbnail.jpg")
    print("  ->", video)

    if args.demo or args.no_upload:
        return 0
    if not yt:
        print("Missing YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN, cannot upload.")
        return 1

    print("6) Upload")
    vid = youtube_api.upload(yt, video, script["title"], script["description"], script["tags"],
                             config.YT_PRIVACY, config.YT_CATEGORY_ID, config.LANGUAGE)
    print(f"  https://youtu.be/{vid}")
    youtube_api.set_thumbnail(yt, vid, thumb)
    history.add({"title": script["title"], "topic": script.get("topic", ""), "video_id": vid})
    return 0


if __name__ == "__main__":
    sys.exit(main())
