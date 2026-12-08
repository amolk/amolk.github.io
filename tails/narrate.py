#!/usr/bin/env python3
"""Render read-aloud MP3s for released dispatches, with the shared `tts` CLI.

Two voices take turns every 3 to 7 sentences, switching only at paragraph
ends. `tts` (in ~/work/tts) speaks one sentence at a time, so each sentence's
start time in the MP3 is known exactly; those times drive the page's
read-along highlight.

The sound depends on where the dispatch is set (the country in its dateline):
  India      -> tts --sound indic: Maya2, voices Siddhant and Vaidehi.
                Indic-aware: Devanagari words inside English are read as Hindi.
  elsewhere  -> tts --sound standard: Fish Audio Drama 3, voices cloned from
                reference clips.
In both cases, write local names and terms in the local script in
data/pronounce.json (keyed by story id; "*" applies to every story). It is
passed to tts as the lexicon, and tts spells out numbers, currencies and
shouted runs.

Usage (from the repo root; needs `tts` on PATH, see ~/work/tts/README.md):
  python3 tails/narrate.py            # dispatches with no audio yet
  python3 tails/narrate.py flatline   # one dispatch, re-rendered
Then run: python3 tails/build.py

Writes public/singularity/dispatches-from-the-tails/audio/<id>.mp3 (kept out of
git), uploads it to the dispatch-audio R2 bucket with wrangler, and records its
length, size and sentence start times in tails/data/audio.json. The site's worker
serves the MP3s from the bucket. Needs a wrangler login.
"""
import glob, json, os, re, subprocess, sys, tempfile, time

from sentences import blocks

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(ROOT), "public", "singularity", "dispatches-from-the-tails", "audio")
INDEX = os.path.join(ROOT, "data", "audio.json")
PRONOUNCE = os.path.join(ROOT, "data", "pronounce.json")
# Who speaks each quoted paragraph: story id -> {first 48 characters of the paragraph: "M" or "F"}.
# Quoted sentences in a tagged paragraph are read by the voice of the speaker's gender in the
# story, whatever the turn. Untagged quotes (scare quotes, written statements, speakers whose
# gender the story doesn't give) stay with the narrating voice.
QUOTES = os.path.join(ROOT, "data", "quote_voices.json")
# Engine name recorded in audio.json (build.py picks the credit from it) -> tts sound.
SOUNDS = {"maya2": "indic", "drama3": "standard"}
BUCKET = "dispatch-audio"
INDIC = {"India"}                     # countries whose dispatches Maya2 reads
TURN_MIN, TURN_MAX = 3, 7

def script(path):
    """The dispatch as spoken paragraphs of sentences: headline, byline, then the body.

    Sentences come from sentences.blocks, the same split build.py uses for the
    page, so each body sentence lines up with one highlight span."""
    text = open(path, encoding="utf-8").read()
    front, body = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S).groups()
    meta = dict(l.split(":", 1) for l in front.splitlines() if ":" in l)
    meta = {k.strip(): v.strip().strip("\"'") for k, v in meta.items()}
    body = re.split(r"^### ", body, flags=re.M)[0]
    engine = "maya2" if meta.get("dateline", "").split(",")[-1].strip() in INDIC else "drama3"
    paras = [[meta["headline"] + "."], ["By " + meta["byline"] + "."]]
    for kind, ss in blocks(body):
        ss = [re.sub(r"(?<!\w)[*_](\S.*?\S|\S)[*_](?!\w)", r"\1", s) for s in ss]   # drop emphasis marks
        paras.append([ss[0] + "."] if kind == "h3" else ss)                           # a heading is a short sentence
    return meta["id"], (engine, paras)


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


def quote_voices(story_id, paras):
    """{(paragraph, sentence): "M"|"F"} for quoted sentences in tagged paragraphs.

    A sentence counts as quoted if it has a quotation mark or falls inside a quote
    left open by an earlier sentence of the same paragraph."""
    tags = json.load(open(QUOTES, encoding="utf-8")).get(story_id, {}) if os.path.exists(QUOTES) else {}
    out, used = {}, set()
    for p, sents in enumerate(paras[2:], 2):
        voice = tags.get(sents[0][:48])
        if not voice:
            continue
        used.add(sents[0][:48])
        inside = False
        for i, s in enumerate(sents):
            t = s.replace("\u201c", '"').replace("\u201d", '"')
            if '"' in t or inside:
                out[(p, i)] = voice
            if t.count('"') % 2:
                inside = not inside
    for key in set(tags) - used:
        print(f"warning: {story_id}: no paragraph starts with {key!r}; its quote voice is unused", file=sys.stderr)
    return out


def render(engine, story_id, paras):
    """Speak the dispatch with tts. Returns the MP3 path, its length and each body sentence's start time."""
    lists = json.load(open(PRONOUNCE, encoding="utf-8"))
    lexicon = {**lists.get("*", {}), **lists.get(story_id, {})}
    quoted = quote_voices(story_id, paras)
    units = [{"text": sentence, "speaker": quoted.get((para_no, i), "MF"[turn_no % 2]), "para": para_no}
             for turn_no, turn in enumerate(turns(paras)) for para_no in turn
             for i, sentence in enumerate(paras[para_no])]
    os.makedirs(OUT, exist_ok=True)
    mp3 = os.path.join(OUT, story_id + ".mp3")
    with tempfile.TemporaryDirectory() as tmp:
        transcript, lex = os.path.join(tmp, "units.json"), os.path.join(tmp, "lexicon.json")
        json.dump({"units": units}, open(transcript, "w", encoding="utf-8"), ensure_ascii=False)
        json.dump(lexicon, open(lex, "w", encoding="utf-8"), ensure_ascii=False)
        subprocess.run(["tts", "render", transcript, "--sound", SOUNDS[engine], "--lang", "en",
                        "--lexicon", lex, "-o", mp3], check=True)
    report = json.load(open(os.path.splitext(mp3)[0] + ".json", encoding="utf-8"))
    # Marks are the body's sentences only (headline and byline are paragraphs 0 and 1).
    starts = [t["start"] for u, t in zip(units, report["units"]) if u["para"] >= 2]
    return mp3, round(report["seconds"]), starts


def main(ids):
    index = json.load(open(INDEX)) if os.path.exists(INDEX) else {}
    stories = dict(script(p) for p in sorted(glob.glob(os.path.join(ROOT, "stories", "*.md"))))
    todo = ids or [sid for sid in stories if sid not in index]
    unknown = [i for i in todo if i not in stories]
    if unknown:
        sys.exit(f"No released story with id: {', '.join(unknown)}")
    if not todo:
        print("Every released dispatch already has audio."); return
    for sid in todo:
        engine, paras = stories[sid]
        t0 = time.time()
        mp3, seconds, marks = render(engine, sid, paras)
        subprocess.run(["npx", "wrangler", "r2", "object", "put", f"{BUCKET}/{sid}.mp3", "--file", mp3,
                        "--content-type", "audio/mpeg", "--remote"], check=True, cwd=os.path.dirname(ROOT))
        index[sid] = {"seconds": seconds, "marks": marks, "engine": engine, "bytes": os.path.getsize(mp3)}
        json.dump(index, open(INDEX, "w"), indent=1, sort_keys=True)
        print(f"{sid}: {seconds // 60}:{seconds % 60:02d} of audio read by {engine}, {len(marks)} sentences, "
              f"{os.path.getsize(mp3) / 1e6:.1f} MB, rendered in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
