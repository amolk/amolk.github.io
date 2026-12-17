#!/usr/bin/env python3
"""Make everything one dispatch needs to go out, then put its audio live.

A dispatch goes out as one bundle, in tails/bundles/<id>/ (kept out of git):
  story.md               the text, as released in tails/stories/
  <id>.mp3               the multi-voice narration (narrate.py), opening on a spoken question (opening.py)
  question.wav           that question, also used in the teaser; narration.mp3 is the narration without it
  words.json             word-by-word timings (words.py)
  asr-diff.txt           where a transcript of the MP3 differs from the text: read it before going live
  teaser.mp4             the social teaser (teaser.py), 1:1 and under 1 minute: the question, then an excerpt
  x.txt                  the X post, with the link
  linkedin.txt           the LinkedIn post
  linkedin_comment.txt   the LinkedIn first comment, with the link
  manifest.json          paths, lengths, the teaser's hook and the checks below

Steps (run on the Mac, from the repo root, after the day's release has put the story in tails/stories/):
  python3 tails/publish.py ID --schedule PATH/schedule.json   # stage on the local models; iterate until it's right
  uv run --project ~/work/tts python tails/audition.py ID     # ElevenLabs auditions: 3 voices per character
  uv run --project ~/work/tts python tails/audition.py ID --picks FILE   # save Amol's picks
  python3 tails/publish.py ID --schedule PATH/schedule.json   # stage again: renders once on ElevenLabs
  python3 tails/publish.py ID --live                          # upload the MP3 to R2; then commit and push at once

When data/casts/<id>.elevenlabs.json exists (the picks), the narration is read on ElevenLabs eleven_v3, and
a narration made on the local models is made again; that costs ElevenLabs credits for about 8,000
characters (cached sentences are free). --local ignores the picks and stages on the local models.

Staging writes tails/data/audio.json, data/words/<id>.json and data/teasers.json and rebuilds the site, but
the live site keeps the old audio until --live, so review the bundle first. The MP3 and the pushed
timings must go live together: run --live right before pushing, never days ahead.

Nothing already made is made again. Each step is skipped when its output exists and is current:
  narration      the MP3 and its audio.json entry exist, the story text is the one they were made from, and it
                 was read on ElevenLabs if the dispatch has ElevenLabs picks
  question       data/teasers.json has one, its recording exists, and the MP3 opens on it
  word timings   data/words/<id>.json is newer than the MP3 and has one entry per sentence
  teaser hook    data/teasers.json has an excerpt that fits the length limits
  teaser video   the bundle's teaser.mp4 was rendered from the same MP3, timings, question, hook and code
To make one again anyway: --redo narration|question|words|hook|teaser|all (comma-separated). A new narration
or question makes the timings and the teaser out of date, so they are made again too. --redo question chooses
and records a new one; to set the wording yourself, edit "question" and "say" in data/teasers.json and stage again.
  narrate.py's --voices, --sounds, --narrators and --local are passed through.

The post text comes from the press schedule (schedule.json: x3, li_post and li_comment, matched by slug).
It holds every unreleased dispatch, so it is never copied into this public repo; only the released
dispatch's three texts go into its bundle.
"""
import glob, hashlib, json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(ROOT)
SITE = os.path.join(REPO, "public", "singularity", "dispatches-from-the-tails")
BUNDLES = os.path.join(ROOT, "bundles")
MAX_TEASER = 60.0            # seconds; longer is no longer a teaser
MAX_MB = 9.5                 # Claude in Chrome's file_upload takes under 10 MB a call


def run(cmd, **kw):
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=True, cwd=REPO, **kw)


def x_length(text):
    """Characters X counts: every link counts as 23."""
    return len(re.sub(r"https?://\S+", "x" * 23, text))


def sha(*paths):
    h = hashlib.sha256()
    for p in paths:
        h.update(open(p, "rb").read())
    return h.hexdigest()[:16]


def stage(sid, schedule, redo, passthrough):
    sys.path.insert(0, ROOT)
    import opening, sentences, teaser
    story = glob.glob(os.path.join(ROOT, "stories", f"*-{sid}.md"))
    if not story:
        sys.exit(f"{sid}: no released story in tails/stories/")
    out = os.path.join(BUNDLES, sid)
    os.makedirs(out, exist_ok=True)
    problems = []

    man_path = os.path.join(out, "manifest.json")
    old = json.load(open(man_path, encoding="utf-8")) if os.path.exists(man_path) else {}
    body = open(story[0], encoding="utf-8").read().split("\n---\n", 1)[1]
    body = re.split(r"^### ", body, flags=re.M)[0]
    n_page = sum(len(ss) for _, ss in sentences.blocks(body))
    text_sha = sha(story[0])

    # 1. narration (no upload yet)
    mp3 = os.path.join(SITE, "audio", sid + ".mp3")
    audio = os.path.join(ROOT, "data", "audio.json")
    entry = json.load(open(audio)).get(sid)
    have = os.path.exists(mp3) and entry and len(entry["marks"]) == n_page and entry.get("text", text_sha) == text_sha
    picked = os.path.exists(os.path.join(ROOT, "data", "casts", sid + ".elevenlabs.json")) and "--local" not in passthrough
    if have and picked and entry.get("engine") != "elevenlabs":
        print(f"{sid}: ElevenLabs picks exist and the narration was made locally, so it is made again on ElevenLabs")
        have = False
    if "narration" in redo or not have:
        run([sys.executable, "tails/narrate.py", "--no-upload"] + passthrough + [sid])
        redo |= {"words", "teaser"}
    else:
        print(f"{sid}: narration exists, kept ({os.path.relpath(mp3, REPO)})")
    idx = json.load(open(audio))
    idx[sid]["text"] = text_sha                    # what the narration was made from
    with open(audio, "w") as f:
        json.dump(idx, f, indent=1, sort_keys=True)

    # 2. the opening question: choose it, record it, and put it in front of the narration
    entry = None
    if schedule:
        entry = next((e for e in json.load(open(schedule, encoding="utf-8")) if e.get("slug") == sid), None)
    if "question" in redo or not opening.entries().get(sid, {}).get("question"):
        opening.save(sid, **opening.choose(sid, entry and entry["li_post"]))
        redo |= {"hook"}                           # the excerpt has to speak to the question
    q_wav, q_words = opening.record(sid, again="question" in redo)
    if q_words[-1][2] > opening.MAX_SECONDS:
        problems.append(f"the question takes {q_words[-1][2]:.1f} s to say, over {opening.MAX_SECONDS} s")
    q_sha = sha(q_wav)
    if idx[sid].get("opening", {}).get("recording") != q_sha:
        idx[sid] = opening.add(sid, mp3, idx[sid])
        idx[sid]["opening"]["recording"] = q_sha
        with open(audio, "w") as f:
            json.dump(idx, f, indent=1, sort_keys=True)
        redo |= {"words", "teaser"}
    index = idx[sid]

    # 3. word timings, and a transcript diff to check the narration against the text
    diff = os.path.join(out, "asr-diff.txt")
    wpath = os.path.join(ROOT, "data", "words", sid + ".json")
    fresh = (os.path.exists(wpath) and os.path.exists(diff) and os.path.getmtime(wpath) > os.path.getmtime(mp3)
             and len(json.load(open(wpath, encoding="utf-8"))["s"]) == n_page)
    if "words" in redo or not fresh:
        r = run(["uv", "run", "--project", os.path.expanduser("~/work/tts"), "python", "tails/words.py", sid,
                 "--diff", diff], capture_output=True, text=True)
        asr_line = r.stderr.strip().splitlines()[-1]
        redo.add("teaser")
    else:
        asr_line = old.get("audio", {}).get("asr", f"{sid}: timings exist, kept")
        print(f"{sid}: word timings exist, kept")
    print(asr_line)

    # 4. sentence counts: the page's highlight spans, the narration's marks and the word timings must agree
    words = teaser.load_words(sid)
    if not n_page == len(index["marks"]) == len(words):
        problems.append(f"sentence counts differ: page {n_page}, marks {len(index['marks'])}, words {len(words)}")

    # 5. teaser: pick the hook (or keep the saved one), then render
    if "hook" in redo or teaser.check(words, opening.entries()[sid]):
        teaser.save_hook(sid, teaser.pick(sid, words), words)
    hook = json.load(open(teaser.TEASERS, encoding="utf-8"))[sid]
    hook.update(teaser.describe(words, hook))          # the text it points at may have moved with a new render
    teaser.save_hook(sid, hook, words)
    mp4 = os.path.join(out, "teaser.mp4")
    made_from = {"mp3": sha(mp3), "words": sha(wpath), "question": q_sha, "hook": [hook["start"], hook["end"]],
                 "code": sha(os.path.join(ROOT, "teaser.py"), *sorted(glob.glob(os.path.join(teaser.LINES, "*"))),
                          *sorted(glob.glob(os.path.join(teaser.JINGLES, "*.mp3"))))}
    if "teaser" not in redo and os.path.exists(mp4) and old.get("teaser", {}).get("made_from") == made_from:
        seconds = old["teaser"]["seconds"]
        print(f"{sid}: teaser exists, kept")
    else:
        seconds = teaser.render(sid, mp4)
    mb = os.path.getsize(mp4) / 1e6
    if seconds >= MAX_TEASER:
        problems.append(f"teaser is {seconds:.1f} s, over {MAX_TEASER:.0f} s")
    if mb > MAX_MB:
        problems.append(f"teaser is {mb:.1f} MB, over {MAX_MB:.0f} MB")

    # 6. post text for this dispatch only
    posts = {}
    if schedule:
        if not entry:
            problems.append(f"no entry with slug {sid!r} in {schedule}")
        else:
            for name, key in (("x.txt", "x3"), ("linkedin.txt", "li_post"), ("linkedin_comment.txt", "li_comment")):
                with open(os.path.join(out, name), "w", encoding="utf-8") as f:
                    f.write(entry[key].rstrip() + "\n")
                posts[name] = entry[key]
            if x_length(entry["x3"]) > 280:
                problems.append(f"X post is {x_length(entry['x3'])} characters, over 280")
            if sid not in entry["x3"] or sid not in entry["li_comment"]:
                problems.append("the X post or the LinkedIn comment does not link to this dispatch")
    else:
        problems.append("no --schedule given, so the bundle has no post text")

    # 7. the rest of the bundle, and the site rebuilt with the new timings
    shutil.copy(story[0], os.path.join(out, "story.md"))
    shutil.copy(mp3, os.path.join(out, sid + ".mp3"))
    shutil.copy(os.path.join(ROOT, "data", "words", sid + ".json"), os.path.join(out, "words.json"))
    run([sys.executable, "tails/build.py"])
    manifest = {
        "id": sid, "story": os.path.basename(story[0]),
        "audio": {"file": sid + ".mp3", "seconds": index["seconds"], "engine": index["engine"],
                  "sentences": len(index["marks"]), "asr": asr_line, "live": False},
        "teaser": {"file": "teaser.mp4", "seconds": round(seconds, 1), "mb": round(mb, 1), "hook": hook,
                   "made_from": made_from},
        "posts": {k: x_length(v) if k == "x.txt" else len(v) for k, v in posts.items()},
        "problems": problems,
    }
    with open(man_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    print(f"\n{sid}: bundle in {os.path.relpath(out, REPO)}/")
    print(f"  narration {index['seconds'] // 60}:{index['seconds'] % 60:02d}, {asr_line.split(': ', 1)[-1]} (see asr-diff.txt)")
    print(f"  question: {hook['question']}")
    print(f"  teaser {seconds:.1f} s, {mb:.1f} MB: {hook['from']} {hook['until']}")
    for p in problems:
        print(f"  PROBLEM: {p}")
    print("  Not live yet. After review: python3 tails/publish.py", sid, "--live, then commit and push.")
    return 1 if problems else 0


def live(sid):
    sys.path.insert(0, ROOT)
    import narrate
    man = os.path.join(BUNDLES, sid, "manifest.json")
    m = json.load(open(man, encoding="utf-8"))
    if m["problems"]:
        sys.exit(f"{sid}: the bundle has problems; fix them and stage again: {m['problems']}")
    narrate.upload(sid)
    m["audio"]["live"] = True
    with open(man, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=1, ensure_ascii=False)
    print(f"{sid}: MP3 uploaded. Commit tails/data and the rebuilt pages, and push now so the timings match.")


def main():
    args = sys.argv[1:]
    opt, passthrough = {}, []
    for k in ("--schedule", "--redo", "--voices", "--sounds", "--narrators"):
        if k in args:
            i = args.index(k)
            if k in ("--schedule", "--redo"): opt[k] = args[i + 1]
            else: passthrough += [k, args[i + 1]]
            del args[i:i + 2]
    if "--local" in args:
        args.remove("--local"); passthrough.append("--local")
    flags = {a for a in args if a.startswith("--")}
    ids = [a for a in args if not a.startswith("--")]
    redo = set(opt.get("--redo", "").split(",")) - {""}
    if "all" in redo:
        redo = {"narration", "question", "words", "hook", "teaser"}
    if len(ids) != 1 or flags - {"--live"} or redo - {"narration", "question", "words", "hook", "teaser"}:
        sys.exit(__doc__)
    if "--live" in flags:
        live(ids[0])
    else:
        sys.exit(stage(ids[0], opt.get("--schedule"), redo, passthrough))


if __name__ == "__main__":
    main()
