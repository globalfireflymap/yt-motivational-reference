"""Free neural TTS with Microsoft Edge voices (edge-tts) + word timings for subtitles."""
import asyncio
import subprocess
import wave

import edge_tts

import config

SECTION_GAP = 0.8  # seconds of silence between sections
SR = 24000


async def _synth(text, mp3_path, rate):
    comm = edge_tts.Communicate(
        text, config.TTS_VOICE, rate=rate, pitch=config.TTS_PITCH, boundary="WordBoundary"
    )
    words = []
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append(
                    {
                        "text": chunk["text"],
                        "start": chunk["offset"] / 1e7,
                        "end": (chunk["offset"] + chunk["duration"]) / 1e7,
                    }
                )
    return words


def _to_wav(mp3, wav):
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ac", "1", "-ar", str(SR), str(wav)], check=True
    )


def synthesize(script, out_dir, rate=None):
    """Returns (wav_path, total_seconds, words[], section_spans[(start,end)])"""
    rate = rate or config.TTS_RATE
    all_words, spans, frames = [], [], []
    t = 0.0
    for i, sec in enumerate(script["sections"]):
        mp3 = out_dir / f"sec{i:02d}.mp3"
        wav = out_dir / f"sec{i:02d}.wav"
        for attempt in range(4):
            try:
                words = asyncio.run(_synth(sec["narration"], mp3, rate))
                break
            except Exception as e:
                print(f"  tts retry {attempt + 1}:", e)
                if attempt == 3:
                    raise
        _to_wav(mp3, wav)
        with wave.open(str(wav)) as w:
            data = w.readframes(w.getnframes())
            dur = w.getnframes() / SR
        frames.append(data)
        _restore_punctuation(words, sec["narration"])
        for wd in words:
            all_words.append({"text": wd["text"], "start": wd["start"] + t, "end": wd["end"] + t, "section": i})
        spans.append((t, t + dur))
        t += dur
        if i < len(script["sections"]) - 1:
            frames.append(b"\x00\x00" * int(SR * SECTION_GAP))
            t += SECTION_GAP
        print(f"  section {i + 1}: {dur:.1f}s")

    out = out_dir / "narration.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        for f in frames:
            w.writeframes(f)
    return out, t, all_words, spans


LEAD = "¿¡«\"'(“"
TRAIL = ",.;:!?…»\"')”"


def _restore_punctuation(words, text):
    """Word-boundary events have no punctuation; copy it back from the original narration."""
    cur = 0
    for w in words:
        i = text.find(w["text"], cur)
        if i < 0 or i - cur > 40:
            continue
        a, b = i, i + len(w["text"])
        while a > cur and text[a - 1] in LEAD:
            a -= 1
        while b < len(text) and text[b] in TRAIL:
            b += 1
        w["text"] = text[a:b]
        cur = b


def subtitle_chunks(words, max_words=7, pause=0.35):
    chunks, cur = [], []
    for w in words:
        if cur and (len(cur) >= max_words or w["start"] - cur[-1]["end"] > pause or w["section"] != cur[-1]["section"]
                    or cur[-1]["text"][-1:] in ".!?…"):
            chunks.append(cur)
            cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    return [
        {"text": " ".join(x["text"] for x in c), "start": c[0]["start"], "end": c[-1]["end"], "section": c[0]["section"]}
        for c in chunks
    ]
