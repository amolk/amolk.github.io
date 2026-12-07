#!/usr/bin/env python3
"""Render read-aloud MP3s for released dispatches.

Two voices take turns every 3 to 7 sentences, switching only at paragraph
ends. Speech is generated locally with Fish Audio Drama 3 through mlx-audio
(Apple Silicon only), using the reference clips in tails/voices/.

Usage (from the repo root, with a Python that has mlx-audio and num2words):
  ~/work/tts-lab/.venv/bin/python tails/narrate.py            # dispatches with no audio yet
  ~/work/tts-lab/.venv/bin/python tails/narrate.py flatline   # one dispatch, re-rendered
Then run: python3 tails/build.py

Writes public/singularity/dispatches-from-the-tails/audio/<id>.mp3 and records
its length in tails/data/audio.json. Needs ffmpeg on PATH.
"""
import glob, json, os, re, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(ROOT), "public", "singularity", "dispatches-from-the-tails", "audio")
INDEX = os.path.join(ROOT, "data", "audio.json")
PRONOUNCE = os.path.join(ROOT, "data", "pronounce.json")
MODEL = "mlx-community/fish-audio-drama-3-4bit"
# Each reference clip says exactly this sentence; Drama 3 copies voice and pace from it.
REF_TEXT = ("Before dawn on Tuesday, Rufus Delacroix was parked on the shoulder of "
            "Farm Road twelve thirty-five with a tablet propped on the dashboard of his truck.")
VOICES = [os.path.join(ROOT, "voices", "male.wav"), os.path.join(ROOT, "voices", "female.wav")]
TURN_MIN, TURN_MAX, GAP_S, BITRATE = 3, 7, 0.45, "64k"


def script(path):
    """The words a listener should hear: headline, byline and body, without the end sections."""
    text = open(path, encoding="utf-8").read()
    front, body = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S).groups()
    meta = dict(l.split(":", 1) for l in front.splitlines() if ":" in l)
    meta = {k.strip(): v.strip().strip("\"'") for k, v in meta.items()}
    body = re.split(r"^### ", body, flags=re.M)[0]
    body = re.sub(r"\*\*(.+?)\*\*", r"\1.", body)              # section heads become short sentences
    body = re.sub(r"(?<!\w)[*_](\S.*?\S|\S)[*_](?!\w)", r"\1", body)  # drop emphasis marks
    return meta["id"], f"{meta['headline']}.\n\nBy {meta['byline']}.\n\n{body.strip()}"


def speakable(text):
    """Spell out numbers and apply the pronunciation list; every model misreads some digits otherwise."""
    from num2words import num2words
    for word, say in json.load(open(PRONOUNCE)).items():
        text = re.sub(rf"\b{re.escape(word)}\b", say, text)
    text = re.sub(r"(\d+)\.(\d+)", lambda m: num2words(int(m.group(1))) + " point " +
                  " ".join(num2words(int(d)) for d in m.group(2)), text)

    def number(m):
        s = m.group(0); n = int(s.replace(",", ""))
        if "," not in s and len(s) == 4 and 1100 <= n <= 2099:
            return num2words(n, to="year")                       # 2026 -> twenty twenty-six
        return num2words(n).replace(" and ", " ").replace(",", "")
    return re.sub(r"\d{1,3}(?:,\d{3})+|\d+", number, text)


def sentences(p):
    p = p.replace("a.m.", "a․m․").replace("p.m.", "p․m․")
    parts = re.split(r'(?:(?<=[.?!])|(?<=[.?!]["”]))\s+(?=["“A-Z])', p)
    return [s.replace("․", ".") for s in parts if s.strip()]


def turns(text):
    """Group paragraphs into turns of TURN_MIN..TURN_MAX sentences. Headline and byline are one turn."""
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    out, cur, n = [[paras[0], paras[1]]], [], 0
    for p in paras[2:]:
        k = len(sentences(p))
        heading = k == 1 and len(p) < 60
        if cur and (heading or (n >= TURN_MIN and n + k > TURN_MAX)):
            out.append(cur); cur, n = [], 0
        if k > TURN_MAX and not cur:                             # one long paragraph: split it
            ss = sentences(p)
            out += [[" ".join(ss[i:i + 5])] for i in range(0, len(ss), 5)]
            continue
        cur.append(p); n += k
    if cur:
        out.append(cur)
    return ["\n\n".join(t) for t in out]


def render(model, story_id, text):
    import numpy as np
    from mlx_audio.audio_io import write
    pieces, sr = [], None
    for i, turn in enumerate(turns(speakable(text))):
        parts = []
        for r in model.generate(text=turn, ref_audio=VOICES[i % 2], ref_text=REF_TEXT):
            parts.append(np.array(r.audio).reshape(-1)); sr = r.sample_rate
        pieces += [np.concatenate(parts), np.zeros(int(sr * GAP_S), dtype=parts[0].dtype)]
    os.makedirs(OUT, exist_ok=True)
    mp3 = os.path.join(OUT, story_id + ".mp3")
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        write(wav, np.concatenate(pieces[:-1]), sr)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", BITRATE, mp3], check=True)
    return mp3, round(sum(len(p) for p in pieces[:-1]) / sr)


def main(ids):
    index = json.load(open(INDEX)) if os.path.exists(INDEX) else {}
    stories = {sid: (sid, text) for sid, text in (script(p) for p in sorted(glob.glob(os.path.join(ROOT, "stories", "*.md"))))}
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
        mp3, seconds = render(model, *stories[sid])
        index[sid] = {"seconds": seconds}
        json.dump(index, open(INDEX, "w"), indent=1, sort_keys=True)
        print(f"{sid}: {seconds // 60}:{seconds % 60:02d} of audio, {os.path.getsize(mp3) / 1e6:.1f} MB, rendered in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
