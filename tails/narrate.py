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
Once Amol has picked ElevenLabs voices by audition (tails/audition.py writes
data/casts/<id>.elevenlabs.json), the dispatch is read on ElevenLabs eleven_v3
instead, with his fixed narrators and the picked character voices, and its
engine is recorded as "elevenlabs". That costs credits; --local ignores the
picks and renders on this Mac. The ElevenLabs key comes from 1Password (OP_KEY),
or ELEVENLABS_API_KEY when 1Password can't be read.
In all cases, write local names and terms in the local script in
data/pronounce.json (keyed by story id; "*" applies to every story). It is
passed to tts as the lexicon, and tts spells out numbers, currencies and
shouted runs.

Quotes are read in the speaker's own voice. `tts cast` lists the characters
who speak, says who says each quote, and gives each character a voice from the
voice registry in ~/work/tts (approved voices only, once any are approved). The
cast is saved in data/casts/<id>.json, a tts job config; edit a narrator's or
character's voice there to change it. It is reused
until the story's text changes; then the story is cast again, keeping each
character's voice. The narrator still reads "she said".
With --gender-tags, quotes are instead read by the narrators' M or F voice from
the hand-written tags in data/quote_voices.json.

Usage (from the repo root; needs `tts` on PATH, see ~/work/tts/README.md):
  python3 tails/narrate.py            # dispatches with no audio yet
  python3 tails/narrate.py flatline   # one dispatch, re-rendered
  python3 tails/narrate.py --voices standard:uk-man,standard:irish-woman flatline   # cast from these voices only
  python3 tails/narrate.py --sounds standard,indic,elevenlabs flatline   # characters may use these models/services
  python3 tails/narrate.py --narrators standard:story-female flatline    # one narrator instead of the pair
  python3 tails/narrate.py --no-upload flatline   # render and index only (tails/publish.py uploads at go-live)
  python3 tails/narrate.py --local flatline       # on this Mac even if it has ElevenLabs picks
Then run: python3 tails/build.py

Writes public/singularity/dispatches-from-the-tails/audio/<id>.mp3 (kept out of
git), uploads it to the dispatch-audio R2 bucket with wrangler, and records its
length, size and sentence start times in tails/data/audio.json. The site's worker
serves the MP3s from the bucket. Needs a wrangler login.
"""
import datetime
import glob, hashlib, json, os, re, subprocess, sys, tempfile, time

from sentences import blocks

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(ROOT), "public", "singularity", "dispatches-from-the-tails", "audio")
INDEX = os.path.join(ROOT, "data", "audio.json")
PRONOUNCE = os.path.join(ROOT, "data", "pronounce.json")
# Who speaks each quoted paragraph: story id -> {first 48 characters of the paragraph: "M" or "F"}.
# In a tagged paragraph the narrating voice of the turn still reads the paragraph, and only the
# words inside quotation marks are read by the voice of the speaker's gender (tts's "quote"
# field). Untagged quotes (scare quotes, written statements, speakers whose gender the story
# doesn't give) stay with the narrating voice.
QUOTES = os.path.join(ROOT, "data", "quote_voices.json")
CASTS = os.path.join(ROOT, "data", "casts")         # tts cast output per story, reviewable
CAST = True                                          # False: use QUOTES (--gender-tags)
VOICES = None                                        # allow list for casting; None: tts's default
CAST_SOUNDS = None                                   # models/services characters may use; None: local ones
NARRATORS = None                                     # one or two narrator voice ids; None: the sound's pair
UPLOAD = True                                        # False (--no-upload): render and index only; publish.py uploads later
# Engine name recorded in audio.json (build.py picks the credit from it) -> tts sound.
SOUNDS = {"maya2": "indic", "drama3": "standard", "elevenlabs": "elevenlabs"}
LOCAL = False                                        # True (--local): ignore an ElevenLabs cast and render on this Mac
OP_KEY = "op://Ragafied/ElevenLabs API key/credential"   # the ElevenLabs key; ELEVENLABS_API_KEY if it can't be read
BUCKET = "dispatch-audio"
INDIC = {"India"}                     # countries whose dispatches Maya2 reads
TURN_MIN, TURN_MAX = 3, 7

def opener(meta):
    """Where and when the dispatch is set ("Des Moines, June 18, 2027."), read before the headline so a
    listener knows the year. words.py and the page's fallback captions use the same sentence."""
    place = meta.get("dateline", "").split(",")[0].strip().strip("\"'").title()
    when = datetime.date.fromisoformat(meta["report_date"].strip("\"'"))
    return (f"{place}, " if place else "") + f"{when:%B} {when.day}, {when.year}."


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
    paras = [[opener(meta), meta["headline"] + "."], ["By " + meta["byline"] + "."]]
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
    """{paragraph: "M"|"F"}: the voice for the quoted words of each tagged paragraph.

    tts splits each sentence at its quotation marks, so the narrator keeps "she
    said" and a quote left open carries on into the next sentence."""
    tags = json.load(open(QUOTES, encoding="utf-8")).get(story_id, {}) if os.path.exists(QUOTES) else {}
    out, used = {}, set()
    for p, sents in enumerate(paras[2:], 2):
        # A key is the paragraph's first 48 characters, which may run past its first sentence.
        key = next((k for k in tags if " ".join(sents).startswith(k)), None)
        if key:
            out[p] = tags[key]
            used.add(key)
    for key in set(tags) - used:
        print(f"warning: {story_id}: no paragraph starts with {key!r}; its quote voice is unused", file=sys.stderr)
    return out


def cast_file(story_id, units, transcript, sound):
    """The story's cast, made with `tts cast` when missing or made for other text."""
    path = os.path.join(CASTS, story_id + ".json")
    want = hashlib.sha256("\n".join(u["text"] for u in units).encode()).hexdigest()[:16]   # tts cast.fingerprint
    if os.path.exists(path) and json.load(open(path, encoding="utf-8")).get("transcript") == want:
        return path
    os.makedirs(CASTS, exist_ok=True)
    keep = []
    if os.path.exists(path):              # text changed: re-cast, but keep each character's voice
        keep = ["--config", path + ".old"]
        os.replace(path, path + ".old")
    subprocess.run(["tts", "cast", transcript, "--sound", sound, "-o", path] + keep
                   + (["--voices", ",".join(VOICES)] if VOICES else [])
                   + (["--sounds", ",".join(CAST_SOUNDS)] if CAST_SOUNDS else [])
                   + (["--narrators", ",".join(NARRATORS)] if NARRATORS else []), check=True)
    if keep:
        os.remove(path + ".old")
    return path


REGISTRY = os.path.expanduser("~/work/tts/voices/registry.json")


def contrast(units, cast_path, story_id):
    """Narrate each quoted paragraph in the narrator of the other gender to the voice that speaks the quote.

    Amol's rule: a character's quote must sound clearly different from the narration around it, so a
    paragraph where a woman is quoted is narrated by the male narrator, and the other way round. Turns
    still alternate every 3 to 7 sentences; a quoted paragraph that needs the other narrator switches
    early, at its own start, and the narration carries on in that voice until the next turn ends."""
    c = json.load(open(cast_path, encoding="utf-8"))
    gender = {v["id"]: v["gender"] for v in json.load(open(REGISTRY, encoding="utf-8"))["voices"]}
    gender.update(c.get("genders") or {})            # ElevenLabs voices aren't in the registry
    narr = c.get("narrators") or {}
    if NARRATORS or "Narrator 2" not in narr:
        return units                                  # one narrator: nothing to choose
    letter_of = {gender.get(narr["Narrator 1"]): "M", gender.get(narr["Narrator 2"]): "F"}   # tts: M is Narrator 1
    if len(letter_of) < 2 or None in letter_of:
        return units
    voice = {ch["name"]: ch["voice"] for ch in c.get("characters", [])}
    quoted = {}                                       # paragraph -> genders of the voices quoted in it
    for sp in c.get("spans", []):
        g = gender.get(voice.get(sp.get("character")))
        for r in sp.get("ranges", []):
            if g:
                quoted.setdefault(units[r["unit"]]["para"], set()).add(g)
    need = {}
    for p, gs in quoted.items():
        if len(gs) == 1:
            other = next(x for x in letter_of if x not in gs)
            need[p] = letter_of[other]
        else:
            print(f"warning: {story_id}: paragraph {p} quotes both a man and a woman; its narrator is left as is",
                  file=sys.stderr)
    cur, prev_turn, prev_para, moved = None, None, None, 0
    for u in units:
        if u["para"] != prev_para:
            if u["speaker"] != prev_turn:             # a planned turn starts: alternate
                cur = u["speaker"] if cur is None else ("F" if cur == "M" else "M")
                prev_turn = u["speaker"]
            if need.get(u["para"], cur) != cur:
                cur, moved = need[u["para"]], moved + 1
            prev_para = u["para"]
        u["speaker"] = cur
    print(f"{story_id}: {len(need)} quoted paragraphs, narrator switched early for {moved}", file=sys.stderr)
    return units


def elevenlabs_cast(story_id):
    """The ElevenLabs cast Amol picked by audition (tails/audition.py), or None to render on this Mac."""
    path = os.path.join(CASTS, story_id + ".elevenlabs.json")
    return None if LOCAL or not os.path.exists(path) else json.load(open(path, encoding="utf-8"))


def on_elevenlabs(cast_path, el, out):
    """The local cast with ElevenLabs narrators and character voices, as a job config at out.

    The local cast still says who speaks each quote (its spans follow the text); only the voices change."""
    c = json.load(open(cast_path, encoding="utf-8"))
    missing = [ch["name"] for ch in c["characters"] if ch["name"] not in el["characters"]]
    if missing:
        sys.exit(f"no ElevenLabs voice for {', '.join(missing)}; audition them (tails/audition.py) and save the picks again")
    c["narrators"] = el["narrators"]
    for ch in c["characters"]:
        ch["voice"] = el["characters"][ch["name"]]
    c.update(sound="elevenlabs", sounds=["elevenlabs"], genders=el.get("genders", {}))
    json.dump(c, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    return out


def elevenlabs_env(el):
    """tts's environment for an ElevenLabs render: the model, and the key from 1Password (OP_KEY), or
    ELEVENLABS_API_KEY when 1Password can't be read."""
    env = {**os.environ, "TTS_ELEVENLABS_MODEL": el.get("model", "eleven_v3")}
    r = subprocess.run(["op", "read", OP_KEY], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip():
        env["ELEVENLABS_API_KEY"] = r.stdout.strip()
    elif not env.get("ELEVENLABS_API_KEY"):
        sys.exit(f"No ElevenLabs key: 1Password ({OP_KEY}) can't be read and ELEVENLABS_API_KEY is unset")
    return env


def render(engine, story_id, paras, base=None):
    """Speak the dispatch with tts. Returns the MP3 path, its length and each body sentence's start time.

    With an ElevenLabs cast (data/casts/<id>.elevenlabs.json) and engine "elevenlabs", the narrators
    and characters are read on ElevenLabs; otherwise by the local model for the dispatch's country."""
    lists = json.load(open(PRONOUNCE, encoding="utf-8"))
    lexicon = {**lists.get("*", {}), **lists.get(story_id, {})}
    quoted = {} if CAST else quote_voices(story_id, paras)
    units = [{"text": sentence, "speaker": "MF"[turn_no % 2], "para": para_no,
              **({"quote": quoted[para_no]} if para_no in quoted else {})}
             for turn_no, turn in enumerate(turns(paras)) for para_no in turn
             for sentence in paras[para_no]]
    os.makedirs(OUT, exist_ok=True)
    mp3 = os.path.join(OUT, story_id + ".mp3")
    with tempfile.TemporaryDirectory() as tmp:
        transcript, lex = os.path.join(tmp, "units.json"), os.path.join(tmp, "lexicon.json")
        json.dump({"units": units}, open(transcript, "w", encoding="utf-8"), ensure_ascii=False)
        json.dump(lexicon, open(lex, "w", encoding="utf-8"), ensure_ascii=False)
        el = elevenlabs_cast(story_id) if engine == "elevenlabs" else None
        local = SOUNDS[base or engine] if (base or engine) != "elevenlabs" else "standard"   # cast locally as usual
        cast = ["--config", cast_file(story_id, units, transcript, local)] if CAST or el else []
        if el:
            cast[1] = on_elevenlabs(cast[1], el, os.path.join(tmp, "elevenlabs.json"))
        if CAST or el:                                      # the cast says who is quoted; pick narrators to contrast
            units = contrast(units, cast[1], story_id)
            json.dump({"units": units}, open(transcript, "w", encoding="utf-8"), ensure_ascii=False)
        cast += ["--narrators", ",".join(NARRATORS)] if NARRATORS and not el else []
        subprocess.run(["tts", "render", transcript, "--sound", SOUNDS[engine], "--lang", "en",
                        "--lexicon", lex, "-o", mp3] + cast, check=True, env=elevenlabs_env(el) if el else None)
    report = json.load(open(os.path.splitext(mp3)[0] + ".json", encoding="utf-8"))
    # Marks are the body's sentences only (headline and byline are paragraphs 0 and 1).
    starts = [t["start"] for u, t in zip(units, report["units"]) if u["para"] >= 2]
    return mp3, round(report["seconds"]), starts


def upload(sid):
    """Put the rendered MP3 in the R2 bucket the site serves audio from."""
    subprocess.run(["npx", "wrangler", "r2", "object", "put", f"{BUCKET}/{sid}.mp3", "--file", os.path.join(OUT, sid + ".mp3"),
                    "--content-type", "audio/mpeg", "--remote"], check=True, cwd=os.path.dirname(ROOT))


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
        base, paras = stories[sid]
        engine = "elevenlabs" if elevenlabs_cast(sid) else base
        t0 = time.time()
        mp3, seconds, marks = render(engine, sid, paras, base)
        if UPLOAD:
            upload(sid)
        index[sid] = {"seconds": seconds, "marks": marks, "engine": engine, "bytes": os.path.getsize(mp3),
                      "place_date": paras[0][0]}       # spoken before the headline; words.py captions it
        json.dump(index, open(INDEX, "w"), indent=1, sort_keys=True)
        print(f"{sid}: {seconds // 60}:{seconds % 60:02d} of audio read by {engine}, {len(marks)} sentences, "
              f"{os.path.getsize(mp3) / 1e6:.1f} MB, rendered in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--no-upload" in args:
        args.remove("--no-upload"); UPLOAD = False
    if "--local" in args:
        args.remove("--local"); LOCAL = True
    if "--gender-tags" in args:
        args.remove("--gender-tags"); CAST = False
    if "--voices" in args:
        i = args.index("--voices"); VOICES = args[i + 1].split(","); del args[i:i + 2]
    if "--narrators" in args:
        i = args.index("--narrators"); NARRATORS = args[i + 1].split(","); del args[i:i + 2]
    if "--sounds" in args:
        i = args.index("--sounds"); CAST_SOUNDS = args[i + 1].split(","); del args[i:i + 2]
    main(args)
