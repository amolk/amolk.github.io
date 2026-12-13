"""ElevenLabs auditions: three library voices for each character of a dispatch, and Amol's picks.

The narration of a dispatch is prepared and checked on the local models first (publish.py stages it
with Fish Audio Drama 3 or Maya2). Before it goes out, each character is auditioned on ElevenLabs:

  uv run --project ~/work/tts python tails/audition.py <id>             # search, choose, render, write the page
  uv run --project ~/work/tts python tails/audition.py <id> --dry-run    # search and choose; render nothing
  uv run --project ~/work/tts python tails/audition.py <id> --picks FILE # save the picks ("-" reads stdin)

1. Needs the story's local cast, data/casts/<id>.json (staging makes it), for each character's
   name, gender, age, accent and quotes.
2. Searches the ElevenLabs voice library for each character (gender, age band, accent, and words
   from the accent such as "Texas" or "Southern"), and asks Claude (`claude -p`) to choose three
   natural, conversational voices per character, none used twice. Give --options FILE
   ({"<character>": ["<voice id>", x3]}) to choose them yourself instead.
3. Renders each character's longest quote in each voice on eleven_v3 (seed 1), through tts, so the
   replies are cached and trimmed as the final render's are.
4. Writes bundles/<id>/auditions/: index.html (the audition page; publish it as a private
   artifact), the MP3s, and options.json (voice id, name, labels and library description).

On the page Amol picks one voice per character and copies his picks. Paste them into a file and run
--picks: it writes data/casts/<id>.elevenlabs.json, which narrate.py then uses to render the story
on ElevenLabs. The narrators stay the same for every dispatch (NARRATORS below).

Costs ElevenLabs credits: about 3 x the characters of the quotes rendered. The key comes from 1Password
(OP_KEY), or from ELEVENLABS_API_KEY when 1Password can't be read. It needs "Voices: Read" access.
"""
import glob, html, json, os, re, subprocess, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
CASTS = os.path.join(ROOT, "data", "casts")
BUNDLES = os.path.join(ROOT, "bundles")
OP_KEY = "op://Ragafied/ElevenLabs API key/credential"
MODEL = "eleven_v3"
# Amol's ElevenLabs narrators, the same for every dispatch: "Narrator male" and "Narrator female".
NARRATORS = {"Narrator 1": "elevenlabs:DUuJPHitwh1FTaJodsda", "Narrator 2": "elevenlabs:wMCbgOffpHOXGJKX2Ys0"}
NARRATOR_GENDERS = {"elevenlabs:DUuJPHitwh1FTaJodsda": "male", "elevenlabs:wMCbgOffpHOXGJKX2Ys0": "female"}
API = "https://api.elevenlabs.io/v1/shared-voices?"


def key():
    """The key from 1Password (OP_KEY), or ELEVENLABS_API_KEY when 1Password can't be read."""
    if not getattr(key, "k", None):
        r = subprocess.run(["op", "read", OP_KEY], capture_output=True, text=True)
        key.k = r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else os.environ.get("ELEVENLABS_API_KEY")
        if not key.k:
            sys.exit(f"No ElevenLabs key: 1Password ({OP_KEY}) can't be read and ELEVENLABS_API_KEY is unset")
        os.environ["ELEVENLABS_API_KEY"] = key.k
    return key.k


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def cast(sid):
    path = os.path.join(CASTS, sid + ".json")
    if not os.path.exists(path):
        sys.exit(f"{sid}: no local cast in {path}; stage the dispatch first (publish.py {sid})")
    return json.load(open(path, encoding="utf-8"))


def lines(c):
    """Each character's longest quote."""
    out = {}
    for s in c.get("spans", []):
        name = s.get("character")
        if name and len(s["text"]) > len(out.get(name, "")):
            out[name] = s["text"]
    return out


def age_band(age):
    try:
        n = int(re.sub(r"\D", "", str(age)) or "x")
    except ValueError:
        return None
    return "young" if n < 35 else "middle_aged" if n < 60 else "old"


# Words in a cast's accent, in order, and the library accent each one means. The first match wins, so
# "American (Michigan), possibly Indian English" is American and "Indian English" is Indian. An accent
# with none of these words is searched without an accent filter.
ACCENTS = [("american", "american"), ("texas", "american"), ("southern", "american"), ("british", "british"),
           ("scottish", "scottish"), ("irish", "irish"), ("australian", "australian"), ("indian", "indian"),
           ("nigerian", "nigerian"), ("canadian", "canadian"), ("south african", "south african"),
           ("korean", "korean"), ("japanese", "japanese"), ("chinese", "chinese"), ("french", "french"),
           ("german", "german"), ("spanish", "spanish"), ("italian", "italian"), ("russian", "russian"),
           ("english", "british")]


def accent_of(ch):
    acc = (ch.get("accent") or "").lower()
    return next((v for k, v in ACCENTS if k in acc), None)


def queries(ch):
    """Library searches for one character: filters for gender, age and accent, plus words from the accent."""
    acc = (ch.get("accent") or "").lower()
    accent = accent_of(ch)
    genders = [ch["gender"]] if ch.get("gender") in ("male", "female") else ["female", "male"]
    band = age_band(ch.get("age"))
    words = [w for w in re.findall(r"[a-z]+", acc) if w not in {"american", "english", "british", "accent", "possibly", "standard", "general"}]
    out = []
    for g in genders:
        base = {"gender": g, "language": "en", "page_size": 30, **({"accent": accent} if accent else {})}
        if band:
            base["age"] = band
        out.append({**base, "use_cases": "conversational", "sort": "usage_character_count_1y"})
        out.append({**base, "use_cases": "narrative_story"})
        for w in words[:3]:
            out.append({**base, "search": w})
        out.append({k: v for k, v in base.items() if k != "age"})           # the library's age labels are sparse
    return out


MIN_FOUND = 12     # fewer matches than this for a character: search again without the accent filter


def search(params):
    req = urllib.request.Request(API + urllib.parse.urlencode(params), headers={"xi-api-key": key()})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["voices"]


def candidates(c):
    out = {}
    for ch in c["characters"]:
        seen = {}
        for q in queries(ch):
            for v in search(q):
                seen.setdefault(v["voice_id"], v)
        if len(seen) < MIN_FOUND and accent_of(ch):
            print(f"  {ch['name']}: only {len(seen)} {accent_of(ch)} voices, so also searching every accent", file=sys.stderr)
            for q in queries({**ch, "accent": ""}):
                for v in search(q):
                    seen.setdefault(v["voice_id"], v)
        out[ch["name"]] = list(seen.values())
    return out


def choose(c, found):
    """Ask Claude for three voices per character, distinct across characters."""
    brief = []
    for ch in c["characters"]:
        brief.append({"character": ch["name"], "gender": ch.get("gender"), "age": ch.get("age"), "accent": ch.get("accent"),
                      "voices": [{"id": v["voice_id"], "name": v["name"], "age": v.get("age"), "accent": v.get("accent"),
                                  "use_case": v.get("use_case"), "descriptive": v.get("descriptive"),
                                  "uses_last_year": v.get("usage_character_count_1y"),
                                  "description": (v.get("description") or "")[:200]} for v in found[ch["name"]]]})
    ask = f"""You are casting characters in a narrated fiction story (a realistic newspaper story) on ElevenLabs.
For each character, choose the 3 best voices from that character's list. Rules:
- Natural, conversational, realistic people. No announcer, trailer, radio-host, cartoon, ASMR, sultry or
  customer-service voices, and nothing over the top.
- Match the character's gender, age and accent as closely as the list allows.
- Three clearly different voices per character, so the audition is a real choice.
- Never use one voice for two characters.
- Prefer voices with real use (uses_last_year) over obscure ones when they fit equally well.
Answer with JSON only: {{"<character name>": ["<voice id>", "<voice id>", "<voice id>"], ...}}

{json.dumps(brief, ensure_ascii=False)}"""
    r = subprocess.run(["claude", "-p", ask], capture_output=True, text=True)
    m = re.search(r"\{.*\}", r.stdout, re.S)
    try:
        picks = json.loads(m.group(0)) if r.returncode == 0 and m else {}
    except json.JSONDecodeError:
        picks = {}
    if not picks:
        print(f"Claude didn't choose voices (exit {r.returncode}); every slot is filled with the most used match",
              file=sys.stderr)
    used, out = set(), {}
    for ch in c["characters"]:
        ids = [i for i in picks.get(ch["name"], []) if i in {v["voice_id"] for v in found[ch["name"]]} and i not in used]
        for v in sorted(found[ch["name"]], key=lambda v: -(v.get("usage_character_count_1y") or 0)):   # fill any gap
            if len(ids) >= 3:
                break
            if v["voice_id"] not in used and v["voice_id"] not in ids:
                ids.append(v["voice_id"])
        by_claude = sum(i in picks.get(ch["name"], []) for i in ids[:3])
        if by_claude < 3:
            print(f"  {ch['name']}: {3 - by_claude} of 3 voices filled by use count, not chosen by Claude", file=sys.stderr)
        out[ch["name"]] = ids[:3]
        used |= set(ids[:3])
    return out


def render(text, voice_id):
    """One line in one voice, cached and trimmed by tts; returns (MP3 bytes, seconds)."""
    from tts import engines
    import numpy as np
    os.environ["TTS_ELEVENLABS_MODEL"] = MODEL
    key()
    e = engines.ElevenLabs("en")
    audio = e.say(text, "elevenlabs:" + voice_id)
    pcm = np.clip(audio, -1, 1).astype(np.float32).tobytes()
    mp3 = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(e.sr), "-ac", "1", "-i", "-",
                          "-c:a", "libmp3lame", "-b:a", "128k", "-f", "mp3", "-"], input=pcm, capture_output=True, check=True).stdout
    return mp3, len(audio) / e.sr


def page(sid, title, options):
    data = json.dumps([{"name": o["name"], "desc": o["desc"], "line": o["line"], "local": o["local"],
                        "opts": [{"k": k, "id": v["voice_id"], "n": v["name"], "l": v["labels_text"], "d": v["description"][:220],
                                  "f": v["file"], "s": v["seconds"]} for k, v in o["options"].items()]} for o in options],
                      ensure_ascii=False).replace("</", "<\\/")
    return PAGE.replace("TITLE", html.escape(title)).replace("STORY", sid).replace("JSONDATA", data)


def audition(sid, options_file=None, dry=False):
    c = cast(sid)
    said = lines(c)
    chars = [ch for ch in c["characters"] if ch["name"] in said]
    out = os.path.join(BUNDLES, sid, "auditions")
    os.makedirs(os.path.join(out, "a"), exist_ok=True)
    if options_file:
        chosen = json.load(open(options_file, encoding="utf-8"))
        found = {}
        for ch in chars:                                   # labels for hand-chosen voices come from the library too
            found[ch["name"]] = [v for q in queries(ch) for v in search(q)]
    else:
        found = candidates({"characters": chars})
        json.dump(found, open(os.path.join(out, "candidates.json"), "w"), ensure_ascii=False)
        chosen = choose({"characters": chars}, found)
    if dry:
        for ch in chars:
            by_id = {v["voice_id"]: v for v in found[ch["name"]]}
            print(f"{ch['name']} ({accent_of(ch) or 'any'} accent, {len(said[ch['name']])} characters): " +
                  "; ".join(by_id.get(i, {"name": i})["name"] for i in chosen[ch["name"]]))
        print(f"{sid}: would send {3 * sum(len(said[ch['name']]) for ch in chars)} characters")
        return
    sent, options = 0, []
    for ch in chars:
        by_id = {v["voice_id"]: v for v in found[ch["name"]]}
        opt = {}
        for k, vid in zip("ABC", chosen[ch["name"]]):
            v = by_id.get(vid, {"voice_id": vid, "name": vid})
            mp3, seconds = render(said[ch["name"]], vid)
            f = f"a/{slug(ch['name'])}-{k}.mp3"
            open(os.path.join(out, f), "wb").write(mp3)
            sent += len(said[ch["name"]])
            labels = {x: v.get(x) for x in ("gender", "age", "accent", "use_case", "descriptive")}
            opt[k] = {"voice_id": vid, "name": v["name"], "labels": labels,
                      "labels_text": " · ".join(str(x).replace("_", " ") for x in labels.values() if x),
                      "description": v.get("description") or "", "file": f, "seconds": round(seconds, 1)}
            print(f"  {ch['name']} {k}: {v['name']}", file=sys.stderr)
        options.append({"name": ch["name"], "gender": ch.get("gender"), "line": said[ch["name"]], "local": ch.get("voice"),
                        "desc": ", ".join(str(ch.get(x)) for x in ("gender", "age", "accent") if ch.get(x)), "options": opt})
    meta = re.match(r"---\n(.*?)\n---", open(glob.glob(os.path.join(ROOT, "stories", f"*-{sid}.md"))[0], encoding="utf-8").read(), re.S).group(1)
    title = next((l.split(":", 1)[1].strip().strip("\"'") for l in meta.splitlines() if l.startswith("headline:")), sid)
    json.dump({"story": sid, "model": MODEL, "seed": 1, "narrators": NARRATORS, "characters": options,
               "characters_sent": sent}, open(os.path.join(out, "options.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(page(sid, title, options))
    print(f"{sid}: {len(options)} characters, {sum(len(o['options']) for o in options)} auditions, {sent} characters sent "
          f"(cached lines cost nothing). Page: {os.path.relpath(out, os.path.dirname(ROOT))}/index.html")


def picks(sid, text):
    """Save Amol's picks ("<character>: <letter> (<voice name>, <voice id>)" per line) as the ElevenLabs cast."""
    opts = json.load(open(os.path.join(BUNDLES, sid, "auditions", "options.json"), encoding="utf-8"))
    by_name = {o["name"]: o for o in opts["characters"]}
    chosen, genders = {}, dict(NARRATOR_GENDERS)
    for line in text.splitlines():
        m = re.match(r"\s*(.+?):\s*([ABC])\b", line)
        if not m or m.group(1) not in by_name:
            continue
        v = by_name[m.group(1)]["options"][m.group(2)]
        chosen[m.group(1)] = "elevenlabs:" + v["voice_id"]
        g = v["labels"].get("gender") or by_name[m.group(1)].get("gender")
        if g in ("male", "female"):
            genders[chosen[m.group(1)]] = g
    missing = [n for n in by_name if n not in chosen]
    if missing:
        sys.exit(f"{sid}: no pick for {', '.join(missing)}")
    path = os.path.join(CASTS, sid + ".elevenlabs.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"model": opts["model"], "narrators": NARRATORS, "characters": chosen, "genders": genders},
                  f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{sid}: ElevenLabs cast saved to {os.path.relpath(path, os.path.dirname(ROOT))}")


PAGE = r'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TITLE: voice auditions</title>
<meta name="claude:search" content="An audition sheet for picking voices for the characters of a short audio story. Each character has three recorded readings of the same line in different synthetic voices; you play them, pick one per character and copy the picks.">
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;600;800&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;--bg:light-dark(#ece6da,#17140f);--card:light-dark(#fffdf8,#221e17);--ink:light-dark(#1c1a17,#efe8da);--mut:light-dark(#5d564b,#b3aa99);--ac:light-dark(#007c9c,#3cc4e6);--line:light-dark(#d6cdbc,#3a3328)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Archivo,system-ui,sans-serif;overflow-x:clip}
header{background:var(--ink);color:var(--bg);padding:28px 16px 24px}
.w{max-width:1100px;margin:0 auto;padding:0 16px}
h1{font-size:clamp(32px,6vw,48px);line-height:1.05;margin:0 0 10px;font-weight:800}
header p{margin:0;max-width:68ch;opacity:.85}
h2{font-size:22px;margin:0 0 4px}
.char{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px;margin:18px 0}
.meta{color:var(--mut);font-size:14px}
blockquote{margin:10px 0 14px;padding-left:12px;border-left:3px solid var(--ac);font-style:italic}
.opts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:12px}
.opt{border:1px solid var(--line);border-radius:8px;padding:12px;display:flex;flex-direction:column;gap:6px;cursor:pointer}
.opt.on{border-color:var(--ac);box-shadow:0 0 0 2px var(--ac)}
.opt small{color:var(--mut);font-size:13px}.opt p{margin:0;font-size:14px}
audio{width:100%;height:40px}
label.pick{display:flex;gap:8px;align-items:center;font-weight:600;min-height:44px}
input[type=radio]{width:20px;height:20px;accent-color:var(--ac)}
.bar{position:sticky;bottom:0;background:var(--ink);color:var(--bg);padding:12px 0;margin-top:24px}
.bar .w{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
button{font:inherit;font-weight:600;background:var(--ac);color:#fff;border:0;border-radius:8px;padding:10px 18px;min-height:44px;cursor:pointer}
button:focus-visible,input:focus-visible{outline:3px solid var(--ac);outline-offset:2px}
footer{color:var(--mut);font-size:13px;padding:20px 0 90px}
</style></head><body>
<header><div class="w"><h1>TITLE: pick a voice for each character</h1>
<p>Each character reads their longest line from the story in three ElevenLabs library voices (eleven_v3). Play them, pick one per character, then copy your picks and paste them into the chat. The narrators stay fixed: Narrator male and Narrator female.</p></div></header>
<main class="w"><div id="list"></div></main>
<div class="bar"><div class="w"><span id="count"></span><button id="copy" type="button">Copy my picks</button><span id="msg" aria-live="polite"></span></div></div>
<footer class="w">Voice descriptions come from the ElevenLabs voice library and are written by each voice's creator.</footer>
<script>{
const D=JSONDATA, K="picks-STORY";let P={};try{P=JSON.parse(localStorage.getItem(K)||"{}")}catch(e){}
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
const list=document.getElementById("list");
list.innerHTML=D.map((c,i)=>`<section class="char"><h2>${esc(c.name)}</h2><div class="meta">${esc(c.desc)} · local voice: ${esc(c.local||"")}</div><blockquote>${esc(c.line)}</blockquote><div class="opts">${c.opts.map(o=>`<div class="opt" data-c="${i}" data-k="${o.k}"><label class="pick"><input type="radio" name="c${i}" value="${o.k}"> ${o.k}. ${esc(o.n)}</label><small>${esc(o.l)} · ${o.s}s</small><audio controls preload="none" src="${esc(o.f)}"></audio><p>${esc(o.d)}</p></div>`).join("")}</div></section>`).join("");
function sync(){let n=0;document.querySelectorAll(".opt[data-c]").forEach(el=>{const c=D[el.dataset.c],on=P[c.name]===el.dataset.k;el.classList.toggle("on",on);el.querySelector("input").checked=on;if(on)n++});document.getElementById("count").textContent=n+" of "+D.length+" picked"}
list.addEventListener("click",e=>{const el=e.target.closest(".opt[data-c]");if(!el||e.target.closest("audio"))return;P[D[el.dataset.c].name]=el.dataset.k;try{localStorage.setItem(K,JSON.stringify(P))}catch(x){}sync()});
document.addEventListener("play",e=>{document.querySelectorAll("audio").forEach(a=>{if(a!==e.target)a.pause()})},true);
document.getElementById("copy").addEventListener("click",async()=>{const t="STORY voice picks:\n"+D.map(c=>{const o=c.opts.find(o=>o.k===P[c.name]);return c.name+": "+(o?o.k+" ("+o.n+", "+o.id+")":"no pick")}).join("\n");const m=document.getElementById("msg");try{await navigator.clipboard.writeText(t);m.textContent="Copied."}catch(x){m.textContent="Copy was blocked. Select the text below instead.";let p=document.getElementById("fallback");if(!p){p=document.createElement("pre");p.id="fallback";p.style.whiteSpace="pre-wrap";document.querySelector("main").append(p)}p.textContent=t}});
sync();
}</script></body></html>'''


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) >= 3 and args[1] == "--picks":
        picks(args[0], sys.stdin.read() if args[2] == "-" else open(args[2], encoding="utf-8").read())
    elif len(args) == 3 and args[1] == "--options":
        audition(args[0], args[2])
    elif len(args) == 2 and args[1] == "--dry-run":
        audition(args[0], dry=True)
    elif len(args) == 1:
        audition(args[0])
    else:
        sys.exit(__doc__)
