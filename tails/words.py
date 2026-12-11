"""Word start times for a dispatch's narration, for the cinematic listen mode.

usage: uv run --project ~/work/tts python tails/words.py ID [MP3] [--marks MARKS.json] [--out OUT.json]

--diff PATH writes each place where the transcript differs from the text.
--marks reads the sentence marks from a narrate.py-style record ({"marks": [...]})
instead of data/audio.json, and --out writes somewhere other than data/words/,
for a draft render that is not live yet.

Transcribes the MP3 with Parakeet (mlx-audio, on this Mac), lines the transcript up
with the story's own words, and writes data/words/<id>.json:

    {"id": ..., "pre": [[["North", 0.4], ...], [["By", 8.1], ...]], "s": [[["Before", 115.32], ...], ...]}

"pre" is the opening question and the place and date (each if the narration has one), the headline
and the byline; "s" has one
list per body sentence, in the same order as the marks in data/audio.json.
Words are the story's text split on spaces, so captions show the story's spelling
("twenty", "1,190"), not the transcript's. A word the transcript has no match for
gets a time spread evenly between its neighbours.
"""
import difflib, json, os, re, sys
from sentences import blocks

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = "mlx-community/parakeet-tdt-0.6b-v2"


def norm(w):
    w = w.lower().replace("’", "'").replace("%", "")
    return re.sub(r"[^a-z0-9']", "", w)


def story_sentences(sid):
    """(prelude, body): the headline and byline as narrate.py reads them, then the body sentences."""
    path = next(os.path.join(HERE, "stories", f) for f in sorted(os.listdir(os.path.join(HERE, "stories")))
                if f.endswith(".md") and f.split("-", 1)[1][:-3] == sid)
    _, front, body = open(path, encoding="utf-8").read().split("---", 2)
    meta = dict((k.strip(), v.strip()) for k, v in (l.split(":", 1) for l in front.splitlines() if ":" in l))
    body = re.split(r"^### ", body, flags=re.M)[0]
    pre = [meta["headline"] + ".", "By " + meta["byline"] + "."]
    return pre, [re.sub(r"\*\*?|\[|\]\([^)]*\)", "", s) for _, ss in blocks(body) for s in ss]


def transcribe(mp3):
    from mlx_audio.stt.utils import load_model
    out = []
    for s in load_model(MODEL).generate(mp3).sentences:
        for t in s.tokens:
            if t.text.startswith(" ") or not out:
                out.append([t.text.strip(), t.start, t.end])
            elif re.fullmatch(r"[.,?!;:]", t.text):
                continue
            else:
                out[-1][0] += t.text
                out[-1][2] = t.end
    return [w for w in out if norm(w[0])]


def main():
    args = sys.argv[1:]
    opt = {}
    for k in ("--marks", "--out", "--diff"):
        if k in args:
            i = args.index(k); opt[k] = args[i + 1]; del args[i:i + 2]
    sid = args[0]
    mp3 = args[1] if len(args) > 1 else os.path.join(HERE, "..", "public", "singularity", "dispatches-from-the-tails", "audio", sid + ".mp3")
    entry = json.load(open(opt["--marks"])) if "--marks" in opt else json.load(open(os.path.join(HERE, "data", "audio.json")))[sid]
    marks = entry["marks"]
    pre, sents = story_sentences(sid)
    if entry.get("place_date"):     # "Des Moines, June 18, 2027." read before the headline (narrate.py)
        pre.insert(0, entry["place_date"])
    if entry.get("opening"):        # the question spoken before the headline (opening.py)
        pre.insert(0, entry["opening"]["question"])
    if len(sents) != len(marks):
        sys.exit(f"{sid}: {len(sents)} sentences but {len(marks)} marks; re-run narrate.py first")
    words = [[w, i - len(pre), None] for i, s in enumerate(pre + sents) for w in s.split()]
    asr = transcribe(mp3)
    sm = difflib.SequenceMatcher(None, [norm(w[0]) for w in words], [norm(w[0]) for w in asr], autojunk=False)
    for op, a1, a2, b1, b2 in sm.get_opcodes():
        if op == "equal":
            for k in range(a2 - a1):
                words[a1 + k][2] = asr[b1 + k][1]
        elif op == "replace":       # "twenty" vs "20": spread the transcript's span over the story's words
            t0, t1 = asr[b1][1], asr[b2 - 1][2]
            for k in range(a2 - a1):
                words[a1 + k][2] = t0 + (t1 - t0) * k / (a2 - a1)
    if words[0][2] is None:
        words[0][2] = 0.0
    for i, t in enumerate(marks):   # a sentence starts at its mark if the transcript missed its first word
        first = next(w for w in words if w[1] == i)
        if first[2] is None or abs(first[2] - t) > 1.0:
            first[2] = t
    for i, w in enumerate(words):   # fill the rest between known neighbours
        if w[2] is None:
            j = next((k for k in range(i + 1, len(words)) if words[k][2] is not None), None)
            nxt = words[j][2] if j is not None else w[2] or words[i - 1][2] + 0.4
            w[2] = words[i - 1][2] + (nxt - words[i - 1][2]) / (j - i + 1) if j is not None else nxt
    for i in range(1, len(words)):  # never go backwards
        words[i][2] = max(words[i][2], words[i - 1][2])
    out = [[] for _ in pre + sents]
    for w, i, t in words:
        out[i + len(pre)].append([w, round(t, 2)])
    missed = sum(a2 - a1 for op, a1, a2, _, _ in sm.get_opcodes() if op != "equal")
    out_path = opt.get("--out") or os.path.join(HERE, "data", "words", sid + ".json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"id": sid, "pre": out[:len(pre)], "s": out[len(pre):]}, f, ensure_ascii=False, separators=(",", ":"))
    if "--diff" in opt:             # what was heard where it differs from the text, to check the narration by eye
        with open(opt["--diff"], "w", encoding="utf-8") as f:
            for op, a1, a2, b1, b2 in sm.get_opcodes():
                if op != "equal":
                    t = asr[b1][1] if b1 < len(asr) else asr[-1][2]
                    f.write(f"{int(t // 60)}:{t % 60:04.1f}  text: {' '.join(w[0] for w in words[a1:a2]) or '-'}"
                            f"  |  heard: {' '.join(w[0] for w in asr[b1:b2]) or '-'}\n")
    print(f"{sid}: {len(words)} words, {missed} not matched exactly", file=sys.stderr)


if __name__ == "__main__":
    main()
