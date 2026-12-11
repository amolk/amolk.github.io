"""The question a dispatch opens on: choose it, record it, and put it in front of the page's narration.

Each dispatch has one short question that makes people curious about its story, saved in
data/teasers.json as "question" (what the screen shows) and "say" (the same words written for the
voice, with numbers spelled out). The teaser and the page's narration open on the same recording,
kept in bundles/<id>/question.wav with its word times in question.json. publish.py runs these steps.
"""
import glob, json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
TEASERS = os.path.join(ROOT, "data", "teasers.json")
BUNDLES = os.path.join(ROOT, "bundles")
TTS = os.path.expanduser("~/work/tts")
MAX_WORDS, MAX_SECONDS = 20, 8.5
GAP = 0.7                    # seconds of silence between the question and the headline


def entries():
    return json.load(open(TEASERS, encoding="utf-8")) if os.path.exists(TEASERS) else {}


def save(sid, **fields):
    """Update a dispatch's entry in teasers.json, keeping its other fields."""
    allh = entries()
    allh[sid] = {**allh.get(sid, {}), **fields}
    with open(TEASERS, "w", encoding="utf-8") as f:
        json.dump(allh, f, indent=1, ensure_ascii=False); f.write("\n")
    return allh[sid]


def check(q):
    """Problems with a chosen question, as strings."""
    out = []
    question, say = q.get("question"), q.get("say")
    if not isinstance(question, str) or not isinstance(say, str) or not question.strip() or not say.strip():
        return ['"question" and "say" must both be text']
    if not question.strip().endswith("?") or question.count("?") != 1:
        out.append("it must be one question, ending in a question mark")
    if len(question.split()) > MAX_WORDS:
        out.append(f"it has {len(question.split())} words; the limit is {MAX_WORDS}")
    if re.search(r"\d", say):
        out.append('"say" must have no digits; write numbers as words')
    return out


def choose(sid, post=None):
    """Ask Claude for the question and return {"question", "say"} (not saved)."""
    story = open(glob.glob(os.path.join(ROOT, "stories", f"*-{sid}.md"))[0], encoding="utf-8").read()
    ask = f"""Write the opening question for a narrated fiction story about the future of AI.
A narrator asks it at the start of a short social video and at the start of the story's audio,
to make people curious enough to keep listening.

- If the post below asks a question that introduces the story, use that question. Shorten it only as
  much as needed to stand on its own, and keep its words. Ignore the post's closing question to readers.
- One question, at most {MAX_WORDS} words, shorter if possible. Plain words that are easy to say aloud.
- It must make sense to someone who has seen nothing else, and must not give away the story's answer.

<post>
{post or "(no post; write the question from the story)"}
</post>

<story>
{story}
</story>

Reply with JSON only, no prose:
{{"question": "...", "say": "..."}}
"say" is the same question, word for word, written for a text-to-speech voice: numbers as words
("nineteen-sixties", not "1960s"), everything else unchanged."""
    for attempt in range(3):
        r = subprocess.run(["claude", "-p", ask], capture_output=True, text=True, check=True)
        m = re.search(r"\{.*\}", r.stdout, re.S)
        try:
            q = json.loads(m.group(0)) if m else {}
        except json.JSONDecodeError:
            q = {}
        problems = check(q)
        if not problems:
            return {"question": q["question"].strip(), "say": q["say"].strip()}
        print(f"{sid}: question attempt {attempt + 1} rejected: {'; '.join(problems)}", file=sys.stderr)
        ask += f"\n\nYour last answer {json.dumps(q)} was rejected: {'; '.join(problems)}. Try again."
    sys.exit(f"{sid}: no usable question after 3 attempts; set \"question\" and \"say\" by hand in {TEASERS}")


def record(sid, again=False):
    """The recording of the saved question, made only if it is missing or the question changed. Returns (path, words)."""
    q = entries()[sid]
    problems = check(q)
    if problems:
        sys.exit(f"{sid}: the question in {TEASERS} is not usable: {'; '.join(problems)}")
    wav = os.path.join(BUNDLES, sid, "question.wav")
    meta = wav[:-4] + ".json"
    old = json.load(open(meta, encoding="utf-8")) if os.path.exists(wav) and os.path.exists(meta) else {}
    if again or (old.get("text"), old.get("say")) != (q["question"], q["say"]):
        os.makedirs(os.path.dirname(wav), exist_ok=True)
        subprocess.run(["uv", "run", "--project", TTS, "--with", "librosa", "python",
                        os.path.join(ROOT, "teaser_voice.py"), q["question"], q["say"], wav], check=True)
    else:
        print(f"{sid}: question recording exists, kept")
    return wav, json.load(open(meta, encoding="utf-8"))["words"]


def seconds(path):
    """Length by decoding, because an MP3's header length can be off."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", "44100", "-"],
                         capture_output=True, check=True).stdout
    return len(raw) / 2 / 44100


def add(sid, mp3, entry):
    """Put the recorded question in front of the narration at mp3 and return the updated audio.json entry.

    The narration is not rendered or encoded again: the question is encoded the same way and the files are
    joined. The narration without a question is kept in the bundle, so a new question replaces the old one."""
    wav, _ = record(sid)
    plain = os.path.join(BUNDLES, sid, "narration.mp3")
    had = entry.get("opening")
    if had:
        if not os.path.exists(plain):
            sys.exit(f"{sid}: {plain} is missing, so the old question can't be replaced; run --redo narration")
        marks = [m - had["seconds"] for m in entry["marks"]]
    else:
        shutil.copy2(mp3, plain)
        marks = entry["marks"]
    with tempfile.TemporaryDirectory() as tmp:
        q, joined, lst = (os.path.join(tmp, n) for n in ("q.mp3", "joined.mp3", "list.txt"))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-af", f"adelay=150,apad=pad_dur={GAP}",
                        "-ac", "1", "-ar", "44100", "-b:a", "64k", q], check=True)
        with open(lst, "w") as f:
            f.write(f"file '{q}'\nfile '{plain}'\n")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined], check=True)
        total = seconds(joined)
        shift = total - seconds(plain)
        shutil.copy(joined, mp3)
    return {**entry, "marks": [round(m + shift, 2) for m in marks], "seconds": round(total), "bytes": os.path.getsize(mp3),
            "opening": {"question": entries()[sid]["question"], "seconds": round(shift, 3)}}
