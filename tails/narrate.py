#!/usr/bin/env python3
"""Render read-aloud MP3s for released dispatches.

Two voices take turns every 3 to 7 sentences, switching only at paragraph
ends. Speech is generated locally, one sentence at a time, with Maya2
(maya-research/maya2-native, an Indic-aware model) through mlx-audio on Apple
Silicon. Because each sentence is rendered on its own, its start time in the
MP3 is known exactly; those times drive the page's read-along highlight.

Usage (from the repo root, with a Python that has mlx-audio and num2words):
  ~/work/tts-lab/.venv/bin/python tails/narrate.py            # dispatches with no audio yet
  ~/work/tts-lab/.venv/bin/python tails/narrate.py flatline   # one dispatch, re-rendered
Then run: python3 tails/build.py

Writes public/singularity/dispatches-from-the-tails/audio/<id>.mp3 and records
its length and sentence start times in tails/data/audio.json. Needs ffmpeg on PATH.
"""
import glob, json, os, re, subprocess, sys, tempfile, time

from sentences import blocks

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(ROOT), "public", "singularity", "dispatches-from-the-tails", "audio")
INDEX = os.path.join(ROOT, "data", "audio.json")
PRONOUNCE = os.path.join(ROOT, "data", "pronounce.json")
MODEL = "maya-research/maya2-native"
VOICES = ["Siddhant", "Vaidehi"]      # male, female: built-in Maya2 voices
LANG = "en"                           # Devanagari words inside English text are read as Hindi
TURN_MIN, TURN_MAX, BITRATE = 3, 7, "64k"
GAP_SENTENCE, GAP_PARAGRAPH, GAP_TURN = 0.3, 0.55, 0.7   # seconds of silence
# All-caps words that are read as letters. Other all-caps runs (signs, banners) are read as words.
ACRONYMS = {"AI", "BHK", "EMI", "FY", "GPU", "HR", "IT", "PF", "RBI", "UK", "UN", "US", "USA"}


def script(path):
    """The dispatch as spoken paragraphs of sentences: headline, byline, then the body.

    Sentences come from sentences.blocks, the same split build.py uses for the
    page, so each body sentence lines up with one highlight span."""
    text = open(path, encoding="utf-8").read()
    front, body = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S).groups()
    meta = dict(l.split(":", 1) for l in front.splitlines() if ":" in l)
    meta = {k.strip(): v.strip().strip("\"'") for k, v in meta.items()}
    body = re.split(r"^### ", body, flags=re.M)[0]
    paras = [[meta["headline"] + "."], ["By " + meta["byline"] + "."]]
    for kind, ss in blocks(body):
        ss = [re.sub(r"(?<!\w)[*_](\S.*?\S|\S)[*_](?!\w)", r"\1", s) for s in ss]   # drop emphasis marks
        paras.append([ss[0] + "."] if kind == "h3" else ss)                           # a heading is a short sentence
    return meta["id"], paras


def speakable(text):
    """Spell out numbers and apply the pronunciation list; every model misreads some digits otherwise."""
    from num2words import num2words
    # Shouted runs (a banner, a sign) read as words, not letters: "OWNER WILL PAY" -> "Owner Will Pay".
    text = re.sub(r"\b[A-Z]{2,}(?:\W+[A-Z]{2,}\b)+",
                  lambda m: re.sub(r"[A-Z]{2,}", lambda w: w.group(0) if w.group(0) in ACRONYMS else w.group(0).title(), m.group(0)),
                  text)
    num = r"\d[\d,]*(?:\.\d+)?"
    text = re.sub(rf"\bRs\.?\s*({num}(?:\s+(?:lakh|crore|million|billion)\b)?)", r"\1 rupees", text, flags=re.I)  # Rs 6 lakh -> 6 lakh rupees
    text = re.sub(rf"\$({num}(?:\s+(?:million|billion|trillion)\b)?)", r"\1 dollars", text)            # $600 -> 600 dollars
    text = re.sub(rf"({num})\s*%", r"\1 percent", text)
    text = re.sub(r"(\d)([A-Z]{2,})\b", r"\1 \2", text)                                                # 3BHK -> 3 BHK
    for word, say in json.load(open(PRONOUNCE, encoding="utf-8")).items():
        text = re.sub(rf"\b{re.escape(word)}\b", say, text, flags=re.I if word.islower() else 0)
    text = re.sub(r"(\d+)\.(\d+)", lambda m: num2words(int(m.group(1))) + " point " +
                  " ".join(num2words(int(d)) for d in m.group(2)), text)

    def number(m):
        s = m.group(0); n = int(s.replace(",", ""))
        if "," not in s and len(s) == 4 and 1100 <= n <= 2099:
            return num2words(n, to="year")                       # 2026 -> twenty twenty-six
        return num2words(n).replace(" and ", " ").replace(",", "")
    return re.sub(r"\d{1,3}(?:,\d{3})+|\d+", number, text)


def turns(paras):
    """Group paragraph indexes into turns of TURN_MIN..TURN_MAX sentences. Headline and byline are one turn."""
    out, cur, n = [[0, 1]], [], 0
    for i, p in enumerate(paras[2:], 2):
        k = len(p)
        heading = k == 1 and len(p[0]) < 60
        if cur and (heading or (n >= TURN_MIN and n + k > TURN_MAX)):
            out.append(cur); cur, n = [], 0
        cur.append(i); n += k
    if cur:
        out.append(cur)
    return out


def render(model, story_id, paras):
    """Render sentence by sentence. Returns the MP3 path, its length and each body sentence's start time."""
    import numpy as np
    from mlx_audio.audio_io import write
    pieces, starts, sr, t = [], [], None, 0.0

    def silence(seconds):
        nonlocal t
        if pieces:
            pieces.append(np.zeros(int(sr * seconds), dtype=np.float32)); t += seconds

    for turn_no, turn in enumerate(turns(paras)):
        silence(GAP_TURN)
        for pi, para_no in enumerate(turn):
            if pi:
                silence(GAP_PARAGRAPH)
            for si, sentence in enumerate(paras[para_no]):
                if si:
                    silence(GAP_SENTENCE)
                audio = []
                for r in model.generate(text=speakable(sentence), voice=VOICES[turn_no % 2], lang_code=LANG):
                    audio.append(np.array(r.audio, dtype=np.float32).reshape(-1)); sr = r.sample_rate
                if para_no >= 2:
                    starts.append(round(t, 2))
                pieces.append(np.concatenate(audio)); t += len(pieces[-1]) / sr
    os.makedirs(OUT, exist_ok=True)
    mp3 = os.path.join(OUT, story_id + ".mp3")
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        write(wav, np.concatenate(pieces), sr)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", BITRATE, mp3], check=True)
    return mp3, round(t), starts


def main(ids):
    index = json.load(open(INDEX)) if os.path.exists(INDEX) else {}
    stories = dict(script(p) for p in sorted(glob.glob(os.path.join(ROOT, "stories", "*.md"))))
    todo = ids or [sid for sid in stories if not os.path.exists(os.path.join(OUT, sid + ".mp3"))]
    unknown = [i for i in todo if i not in stories]
    if unknown:
        sys.exit(f"No released story with id: {', '.join(unknown)}")
    if not todo:
        print("Every released dispatch already has audio."); return
    from mlx_audio.tts.utils import load_model
    model = load_model(MODEL)
    for sid in todo:
        t0 = time.time()
        mp3, seconds, marks = render(model, sid, stories[sid])
        index[sid] = {"seconds": seconds, "marks": marks, "engine": "maya2"}
        json.dump(index, open(INDEX, "w"), indent=1, sort_keys=True)
        print(f"{sid}: {seconds // 60}:{seconds % 60:02d} of audio, {len(marks)} sentences, "
              f"{os.path.getsize(mp3) / 1e6:.1f} MB, rendered in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
