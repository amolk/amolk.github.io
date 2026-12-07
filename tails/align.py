#!/usr/bin/env python3
"""Time each sentence of a dispatch's audio, for the read-along highlight.

Transcribes the MP3 with a speech-recognition model (parakeet, which gives a
start time for every word), lines the transcript up with the story text, and
records when each body sentence starts in tails/data/audio.json as "marks".
The page then highlights the sentence being read.

Usage (from the repo root, with the same Python as narrate.py):
  ~/work/tts-lab/.venv/bin/python tails/align.py            # dispatches with audio but no marks
  ~/work/tts-lab/.venv/bin/python tails/align.py flatline   # one dispatch, again
Then run: python3 tails/build.py
"""
import difflib, glob, json, os, re, sys

from narrate import INDEX, OUT, ROOT, speakable
from sentences import blocks

ASR = "mlx-community/parakeet-tdt-0.6b-v2"


def words(text):
    return re.sub(r"[^a-z0-9 ]", " ", speakable(text).lower().replace("%", " percent")).split()


def units(path):
    """Spoken text as a list of sentences. The first two (headline, byline) have no span on the page."""
    text = open(path, encoding="utf-8").read()
    front, body = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S).groups()
    meta = {k.strip(): v.strip().strip("\"'") for k, v in (l.split(":", 1) for l in front.splitlines() if ":" in l)}
    body = re.split(r"^### ", body, flags=re.M)[0]
    out = [meta["headline"], meta["byline"]]
    for _, ss in blocks(body):
        out += [re.sub(r"(?<!\w)[*_](\S.*?\S|\S)[*_](?!\w)", r"\1", s) for s in ss]
    return meta["id"], out


def transcript(model, mp3):
    """(word, start seconds) for every word heard, with numbers spelled out like the script."""
    out, cur = [], None
    for sent in model.generate(mp3).sentences:
        for t in sent.tokens:
            if t.text.startswith(" ") or cur is None:
                if cur: out.append(cur)
                cur = [t.text.strip(), t.start]
            else:
                cur[0] += t.text
    if cur: out.append(cur)
    return [(w, start) for text, start in out for w in words(text)]


def marks(model, path):
    sid, sents = units(path)
    script, owner = [], []
    for i, s in enumerate(sents):
        ws = words(s)
        script += ws; owner += [i] * len(ws)
    heard = transcript(model, os.path.join(OUT, sid + ".mp3"))
    sm = difflib.SequenceMatcher(None, script, [w for w, _ in heard], autojunk=False)
    start = [None] * len(sents)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            i = owner[a + k]
            if start[i] is None:
                start[i] = heard[b + k][1]
    # A sentence with no recognised word starts where the one before it does.
    for i in range(len(start)):
        if start[i] is None:
            start[i] = start[i - 1] if i else 0.0
    for i in range(1, len(start)):
        start[i] = max(start[i], start[i - 1])
    found = sum(n for *_, n in sm.get_matching_blocks()) / max(1, len(script))
    return sid, [round(t, 2) for t in start[2:]], found


def main(ids):
    index = json.load(open(INDEX))
    paths = {units(p)[0]: p for p in sorted(glob.glob(os.path.join(ROOT, "stories", "*.md")))}
    todo = ids or [sid for sid in index if sid in paths and "marks" not in index[sid]]
    if not todo:
        print("Every dispatch with audio already has sentence timings."); return
    from mlx_audio.stt.utils import load_model
    model = load_model(ASR)
    for sid in todo:
        _, m, found = marks(model, paths[sid])
        index[sid]["marks"] = m
        json.dump(index, open(INDEX, "w"), indent=1, sort_keys=True)
        print(f"{sid}: {len(m)} sentences timed, {found:.0%} of words matched")


if __name__ == "__main__":
    main(sys.argv[1:])
