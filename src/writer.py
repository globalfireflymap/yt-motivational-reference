"""Free AI script writer (Google Gemini free tier, Groq free tier as fallback).

Step 1 writes an ORIGINAL script inspired by the reference channel's *topics*.
Step 2 rewrites every section, one at a time, to an exact word budget so the video lands at
13-15 minutes, and "humanizes" it so it sounds like a real person talking.
"""
import json
import random
import re
import time

import requests

import config

STICKER_HINT = (
    "Emojis útiles: 🔥💪🧠⏳🚀🌱🎯⚡🏆❤️🙏📖🕯️🗝️⛰️🌅🧭⚠️🚫❌✅💡🛑😔😤🤝💰⌛🌧️☀️🦁🐺🦅. "
    "Banderas de países hispanohablantes: 🇲🇽🇪🇸🇦🇷🇨🇴🇵🇪🇨🇱🇻🇪🇪🇨🇬🇹🇨🇺🇧🇴🇩🇴🇭🇳🇵🇾🇸🇻🇳🇮🇨🇷🇵🇦🇺🇾🇵🇷🇬🇶."
)

DRAFT_PROMPT = """Eres guionista de un canal de YouTube de motivación y desarrollo personal en español
(audiencia: todos los países hispanohablantes). Escribe un guion ORIGINAL — no copies a nadie.

Temas recientes de un canal de referencia (solo como inspiración del estilo/temática, NO los copies):
{ref_titles}

Títulos que YA publicamos (no repitas el tema):
{used}

Requisitos:
- Elige un tema nuevo, poderoso y concreto. Duración de narración: unas {words} palabras en total.
- Entre 8 y 10 secciones (el video dura 13-15 minutos, así que cada sección debe ser larga y rica:
  ejemplos concretos, mini historias, reflexiones): 1) gancho fuerte en los primeros 15 segundos, 2-6) cuerpo (por ejemplo:
  "Lo que NO debes hacer", "Los hábitos que sí funcionan", una historia/ejemplo, etc.), última) cierre
  emotivo con una llamada a suscribirse y comentar.
- En el gancho o el cierre saluda de forma natural a la audiencia de distintos países hispanohablantes.
- Cada sección tiene una TARJETA (card) que resume esa parte: un título corto en mayúsculas
  (máx. 4 palabras) y 2-4 puntos breves (máx. 6 palabras cada uno).
- "stickers": lista de emojis que acompañan lo que se dice, en orden. Necesito AL MENOS
  1 emoji por cada 25 palabras de narración de la sección (cambian cada 10 segundos).
  Usa banderas cuando se mencione un país o se salude a la audiencia. {sticker_hint}
- "footage_queries": 3-5 búsquedas EN INGLÉS para videos de stock (Pexels) que encajen visualmente
  (p. ej. "man walking alone sunrise", "old library candle", "runner mountain"). Nada de caras famosas ni marcas.
- Español neutro, cálido, cercano, frases cortas, preguntas retóricas, pausas naturales.
  Nada de listas en la narración; es texto para ser hablado.

Responde SOLO con JSON válido con esta forma exacta:
{{
  "topic": "tema en pocas palabras",
  "title": "título de YouTube atractivo (máx. 70 caracteres, sin clickbait engañoso)",
  "thumbnail_text": "3-5 palabras impactantes",
  "description": "descripción de 2-3 párrafos + 3-5 hashtags",
  "tags": ["15 etiquetas"],
  "sections": [
    {{
      "card_title": "LO QUE NO DEBES HACER",
      "card_points": ["...", "..."],
      "narration": "texto hablado...",
      "footage_queries": ["...", "..."],
      "stickers": ["🚫", "😔", "🇲🇽"]
    }}
  ]
}}"""

SECTION_PROMPT = """Guion de un video motivacional de YouTube en español: "{title}".
Estructura completa (para que no repitas lo que dicen otras secciones):
{outline}

Reescribe la narración de la sección {num} de {total} ("{card_title}") para que tenga ENTRE {lo} y {hi}
palabras (objetivo: {words} palabras). {direction}
Que suene como una persona real hablando a cámara, de corazón: ritmo natural, frases de distinta
longitud, alguna pausa con "...", preguntas al oyente, conectores orales ("mira", "piénsalo",
"y aquí viene lo importante"), sin sonar a texto leído ni a IA. Nada de listas ni viñetas.
{role}

Narración actual:
{narration}

Responde SOLO con JSON: {{"narration": "texto hablado...", "stickers": ["emoji", ...]}}
"stickers": al menos {stickers} emojis en el orden en que acompañan lo que se dice. {sticker_hint}"""


def _gemini(prompt):
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent",
        headers={"x-goog-api-key": config.GEMINI_API_KEY, "Content-Type": "application/json"},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"},
        },
        timeout=300,
    )
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def _groq(prompt):
    for attempt in range(6):
        r = _groq_once(prompt)
        if r.status_code != 429 or attempt == 5:
            break
        wait = min(float(r.headers.get("retry-after", 20)), 90)  # free-tier tokens-per-minute limit
        print(f"  groq rate limit, waiting {wait:.0f}s")
        time.sleep(wait + 1)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def _groq_once(prompt):
    return requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
        json={
            "model": config.GROQ_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.9,
            "response_format": {"type": "json_object"},
            "max_tokens": 16000,
        },
        timeout=300,
    )


def _ask(prompt):
    errors = []
    for name, fn, key in (("gemini", _gemini, config.GEMINI_API_KEY), ("groq", _groq, config.GROQ_API_KEY)):
        if not key:
            continue
        try:
            return _parse(fn(prompt))
        except Exception as e:  # try the next provider
            errors.append(f"{name}: {e}")
            print("  LLM error ->", errors[-1])
    raise RuntimeError("No LLM worked. Set GEMINI_API_KEY and/or GROQ_API_KEY. " + " | ".join(errors))


def _parse(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start : end + 1])


def _validate(s):
    assert s.get("title") and s.get("sections"), "script missing title/sections"
    for sec in s["sections"]:
        sec.setdefault("card_title", "")
        sec.setdefault("card_points", [])
        sec.setdefault("footage_queries", ["sunrise mountain", "old book library"])
        sec.setdefault("stickers", ["💪"])
        assert sec.get("narration"), "section without narration"
    s.setdefault("thumbnail_text", s["title"])
    s.setdefault("tags", [])
    s.setdefault("description", s["title"])
    return s


def word_count(s):
    return sum(len(sec["narration"].split()) for sec in s["sections"])


def write_script(reference_titles, used_titles):
    refs = list(reference_titles)
    random.shuffle(refs)
    prompt = DRAFT_PROMPT.format(
        ref_titles="\n".join(f"- {t}" for t in refs[:30]) or "- (sin datos)",
        used="\n".join(f"- {t}" for t in used_titles[-60:]) or "- (ninguno)",
        words=config.TARGET_WORDS,
        sticker_hint=STICKER_HINT,
    )
    script = _validate(_ask(prompt))
    print(f"  draft: '{script['title']}' ({word_count(script)} words)")
    return fit_length(script, config.TARGET_WORDS, rewrite_all=True)


def _section_words(n):
    return len(n.split())


def fit_length(script, target_words, rewrite_all=False, tolerance=0.08):
    """Rewrite sections so the narration totals about target_words.

    The hook (first section) gets a smaller share, the rest split the budget by their current
    weight. rewrite_all=True also humanizes sections that are already the right size.
    """
    secs = script["sections"]
    n = len(secs)
    hook_share = min(0.06, 1 / n)
    budgets = [round(target_words * hook_share)] + [0] * (n - 1)
    rest = target_words - budgets[0]
    cur = [max(_section_words(s["narration"]), 1) for s in secs[1:]]
    for i, c in enumerate(cur, start=1):
        # mix current weight with an even split so a tiny draft section still grows properly
        budgets[i] = round(rest * (0.5 * c / sum(cur) + 0.5 / (n - 1)))
    outline = "\n".join(f"{i + 1}. {s['card_title']}: {', '.join(s['card_points'])}" for i, s in enumerate(secs))

    for i, sec in enumerate(secs):
        have, want = _section_words(sec["narration"]), budgets[i]
        if not rewrite_all and abs(have - want) <= tolerance * want:
            continue
        lo, hi = int(want * 0.93), int(want * 1.07)
        if have < lo:
            direction = ("Hay que ALARGARLA: añade ejemplos concretos de la vida diaria, una pequeña historia, "
                         "reflexiones y preguntas al oyente. Nada de relleno ni repeticiones.")
        elif have > hi:
            direction = "Hay que ACORTARLA: quita repeticiones y frases de relleno, conserva lo más potente."
        else:
            direction = "La longitud ya es casi correcta; mantenla."
        role = ("Es el GANCHO: los primeros 15 segundos deben atrapar." if i == 0 else
                "Es el CIERRE: emotivo, con llamada a suscribirse y comentar, y un saludo a la audiencia "
                "de distintos países hispanohablantes." if i == n - 1 else "")
        best = None
        for _ in range(2):
            try:
                out = _ask(SECTION_PROMPT.format(
                    title=script["title"], outline=outline, num=i + 1, total=n, card_title=sec["card_title"],
                    lo=lo, hi=hi, words=want, direction=direction, role=role, narration=sec["narration"],
                    stickers=max(3, want // 25), sticker_hint=STICKER_HINT))
            except Exception as e:
                print(f"  section {i + 1} rewrite failed:", e)
                continue
            text = (out.get("narration") or "").strip()
            if not text:
                continue
            if best is None or abs(_section_words(text) - want) < abs(_section_words(best["narration"]) - want):
                best = {"narration": text, "stickers": out.get("stickers") or sec["stickers"]}
            if lo <= _section_words(text) <= hi:
                break
            direction = (f"Tu versión anterior tenía {_section_words(text)} palabras; necesito entre {lo} y {hi}. "
                         + direction)
            sec = dict(sec, narration=text)  # retry from the closer version
        if best:
            secs[i]["narration"] = best["narration"]
            secs[i]["stickers"] = [str(e) for e in best["stickers"]] or secs[i]["stickers"]
        print(f"  section {i + 1}: {have} -> {_section_words(secs[i]['narration'])} words (target {want})")
    print(f"  script total: {word_count(script)} words (target {target_words})")
    return script
