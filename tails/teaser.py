#!/usr/bin/env python3
"""Render a dispatch's social teaser: a 30 to 50 second excerpt of its narration as a 1:1 video.

The video looks like a cut from a full-length video of the story, labelled with its dispatch number. The hero art pans
slowly under word-by-word captions, the voice fades in mid-sentence (the words before
it already lit) and fades out on a line that leaves the listener wanting the rest,
then an end card points to the full story.

The excerpt is chosen by words, not seconds, so it survives a re-render of the audio.
data/teasers.json maps each story id to:
  {"start": [sentence, word], "end": [sentence, word], "why": "...",
   "from": "first words heard ...", "until": "... last words heard"}
Sentences count body sentences from 0, as in data/words/<id>.json; words count from 0
within the sentence. The audio starts at the start word and stops where the end word
begins, so the end word is the first word not heard. "from", "until" and "why" are
for reading and editing by hand; only "start" and "end" are used.

Usage (from the repo root):
  python3 tails/teaser.py ID --pick          # ask Claude for a hook and save it in data/teasers.json
  python3 tails/teaser.py ID OUT.mp4         # render the saved hook
Options: --mp3 PATH and --words PATH render from a draft narration; --still T saves one frame.

Needs: data/words/<id>.json (words.py), the MP3 (narrate.py writes it to
public/.../audio/<id>.mp3), the hero art at public/.../images/<id>.jpg, ffmpeg, and
macOS's Avenir Next. `--pick` needs the `claude` CLI.
"""
import glob, json, os, re, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(os.path.dirname(ROOT), "public", "singularity", "dispatches-from-the-tails")
TEASERS = os.path.join(ROOT, "data", "teasers.json")
CONFIG = json.load(open(os.path.join(ROOT, "config.json")))
FPS, W, H = 30, 1080, 1080
# Video capped at 1.4 Mb/s, so a 53 s teaser stays under the 10 MB a browser upload tool can attach.
FADE_IN, FADE_OUT = 3.0, 6.0          # seconds of audio fade at each end of the excerpt
HOLD = 3.4                            # end card shown after the audio ends
MIN_LEN, MAX_LEN = 30.0, 50.0         # excerpt length, seconds (the whole video stays under 60 s)

SERIES = "DISPATCHES FROM THE TAILS"
TAGLINE = "Fictional news stories from beyond the singularity"
CREDITS = {"drama3": "Read by AI voices, built with Fish Audio",          # Fish Audio's licence asks for this
           "maya2": "Read by AI voices from Maya Research (Maya2)"}
AMBER = (255, 196, 64)

AV = "/System/Library/Fonts/Avenir Next.ttc"
AV_BOLD, AV_DEMI, AV_MED, AV_REG, AV_HEAVY = 0, 2, 5, 7, 8     # faces in Avenir Next.ttc
def font(size, face): return ImageFont.truetype(AV, size, index=face)


# ---------- the excerpt ----------
def load_words(sid, path=None):
    return json.load(open(path or os.path.join(ROOT, "data", "words", sid + ".json"), encoding="utf-8"))["s"]


def excerpt(sents, hook):
    """(start s, end s, caption words) for a hook. Caption times are relative to the start."""
    (s0, w0), (s1, w1) = hook["start"], hook["end"]
    a = sents[s0][w0][1] - 0.04
    b = sents[s1][w1][1] - 0.04 if w1 < len(sents[s1]) else sents[s1 + 1][0][1] - 0.04
    flat = [(w, t, si) for si, ws in enumerate(sents) for w, t in ws]
    words = []
    for i, (w, t, si) in enumerate(flat):
        if s0 <= si <= s1:            # whole sentences, so the first caption shows earlier words already read
            nxt = flat[i + 1][1] if i + 1 < len(flat) else t + 0.5
            words.append({"w": w, "s": si, "t0": t - a, "t1": min(nxt, t + 1.2) - a})
    return a, b, words


def describe(sents, hook):
    (s0, w0), (s1, w1) = hook["start"], hook["end"]
    a, b, _ = excerpt(sents, hook)
    last = sents[s1][:w1] if w1 else sents[s1 - 1]
    return {"from": " ".join(w for w, _ in sents[s0][w0:w0 + 8]) + " ...",
            "until": "... " + " ".join(w for w, _ in last[-8:]), "seconds": round(b - a, 1)}


def check(sents, hook):
    """Problems with a hook, as strings; empty when it is usable."""
    try:
        (s0, w0), (s1, w1) = hook["start"], hook["end"]
        a, b, _ = excerpt(sents, hook)
    except (KeyError, IndexError, TypeError, ValueError) as e:
        return [f"start/end are not valid [sentence, word] pairs: {e}"]
    out = []
    if not MIN_LEN <= b - a <= MAX_LEN:
        out.append(f"the excerpt is {b - a:.1f} s; it must be {MIN_LEN:.0f} to {MAX_LEN:.0f} s")
    if w0 < 3:
        out.append("start inside a sentence (word 3 or later), so it is clearly cut from a longer reading")
    if s0 < len(sents) * 0.15:
        out.append(f"start after the opening of the story (sentence {int(len(sents) * 0.15)} or later)")
    return out


def pick(sid, sents):
    """Ask Claude for the hook and return it (not saved)."""
    story = "\n".join(f"[{i}] ({ws[0][1]:.1f}s) " + " ".join(f"{j}:{w}" for j, (w, _) in enumerate(ws))
                      for i, ws in enumerate(sents))
    ask = f"""You are choosing the excerpt for a social-media teaser of a narrated fiction story.
The teaser is a {MIN_LEN:.0f} to {MAX_LEN:.0f} second clip of the narration. Its audio fades in over
{FADE_IN:.0f} s and fades out over the last {FADE_OUT:.0f} s, then an end card says where to find the full story.

What makes a good excerpt:
- It is a strong hook: a surprising fact, a vivid quote or a turn in the story that makes people want the rest.
- It ends on a line that is hard to stop at: forward-looking, unresolved, or a question left open,
  so the fade-out leaves the listener curious about what happens next. Fading out mid-sentence is good.
- It comes from the middle of the story, not the opening, and starts mid-sentence (word 3 or later),
  so it is obviously a cut from a longer reading.
- It makes sense to someone who has not read the story.

The story's body sentences follow. Each line is [sentence] (start time) then word:text pairs.

{story}

Reply with JSON only, no prose:
{{"start": [sentence, word], "end": [sentence, word], "why": "one sentence on why this hooks"}}
"start" is the first word heard. "end" is the first word NOT heard (the audio stops as it begins).
The time from start to end must be {MIN_LEN:.0f} to {MAX_LEN:.0f} seconds."""
    for attempt in range(3):
        r = subprocess.run(["claude", "-p", ask], capture_output=True, text=True, check=True)
        m = re.search(r"\{.*\}", r.stdout, re.S)
        try:
            hook = json.loads(m.group(0)) if m else {}
        except json.JSONDecodeError:
            hook = {}
        problems = check(sents, hook) if hook else ["the reply had no JSON object"]
        if not problems:
            return hook
        print(f"{sid}: hook attempt {attempt + 1} rejected: {'; '.join(problems)}", file=sys.stderr)
        ask += f"\n\nYour last answer {json.dumps(hook)} was rejected: {'; '.join(problems)}. Try again."
    sys.exit(f"{sid}: no usable hook after 3 attempts; set one by hand in {TEASERS}")


# ---------- drawing ----------
def ease(x): x = min(max(x, 0), 1); return x * x * (3 - 2 * x)

def darken(img, k):
    return img if k >= 0.999 else Image.fromarray((np.asarray(img, np.float32) * k).astype(np.uint8))

def wrap(text, f, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if f.getlength(t) <= width or not cur: cur = t
        else: lines.append(cur); cur = w
    return lines + [cur] if cur else lines

def tracked(d, xy, text, f, fill, track=0.12, anchor_right=False):
    """Letter-spaced text; returns its width."""
    widths = [f.getlength(c) + f.size * track for c in text]
    total = sum(widths) - f.size * track
    x, y = xy
    if anchor_right: x -= total
    for c, cw in zip(text, widths):
        d.text((x, y), c, font=f, fill=fill); x += cw
    return total

def pill(d, xy, text, f, fg, bg, pad=(18, 9), track=0.16):
    w = sum(f.getlength(c) + f.size * track for c in text) - f.size * track
    x, y = xy
    asc, _ = f.getmetrics()
    d.rounded_rectangle((x, y, x + w + 2 * pad[0], y + asc + 2 * pad[1] - 4), radius=6, fill=bg)
    tracked(d, (x + pad[0], y + pad[1] - 3), text, f, fg, track)

def curly(w):
    if w.startswith('"'): w = "“" + w[1:]
    return w.replace('"', "”").replace("'", "’")

def pages(words, f, width, max_lines=2, min_comma=4):
    """Caption pages: (t0, t1, words) that fit max_lines lines, broken at sentence ends, pauses and commas."""
    out, cur = [], []
    def fits(ws): return len(wrap(" ".join(x["w"] for x in ws), f, width)) <= max_lines
    for i, w in enumerate(words):
        if cur and not fits(cur + [w]):
            out.append(cur); cur = []
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        end_sent = nxt is None or nxt["s"] != w["s"]
        gap = nxt and nxt["t0"] - w["t1"] > 0.55
        comma = w["w"].endswith((",", ",”")) and len(cur) >= min_comma
        if end_sent or gap or comma:
            out.append(cur); cur = []
    res = []
    for i, p in enumerate(out):
        t0 = p[0]["t0"] - 0.08
        t1 = min(out[i + 1][0]["t0"] - 0.08, p[-1]["t1"] + 0.9) if i + 1 < len(out) else p[-1]["t1"] + 1.2
        res.append((t0, t1, p))
    return res

def layout(p, f, width, lh):
    lines, cur = [], []
    for w in p:
        if cur and f.getlength(" ".join(x["w"] for x in cur + [w])) > width: lines.append(cur); cur = []
        cur.append(w)
    lines.append(cur)
    sp, pos = f.getlength(" "), []
    for li, line in enumerate(lines):
        x = (width - f.getlength(" ".join(x["w"] for x in line))) / 2
        for w in line:
            pos.append((x, li * lh, w)); x += f.getlength(w["w"]) + sp
    return pos, len(lines)

def end_card(url, credit):
    """Series label, where to find the full story, the series line and the voice credit."""
    im = Image.new("RGB", (W, H), (8, 8, 10)); d = ImageDraw.Draw(im)
    small, lab = font(int(W * 0.028), AV_MED), font(int(W * 0.024), AV_DEMI)
    fine, tiny = font(int(W * 0.021), AV_REG), font(int(W * 0.017), AV_REG)
    rows = [(SERIES, lab, AMBER, "track"), (None, None, None, H * 0.035),
            ("See full story at link below", small, (245, 245, 245), None), (url, small, AMBER, None),
            (None, None, None, H * 0.03), (TAGLINE, fine, (150, 150, 150), None), (None, None, None, H * 0.012),
            (credit, tiny, (110, 110, 110), None)]
    y = H * 0.47 - sum(r[3] if r[0] is None else r[1].size * 1.5 for r in rows) / 2
    for text, f, c, kind in rows:
        if text is None: y += kind; continue
        if kind == "track":
            tw = tracked(d, (0, -999), text, f, c)
            tracked(d, ((W - tw) / 2, y), text, f, c)
        else:
            d.text(((W - f.getlength(text)) / 2, y), text, font=f, fill=c)
        y += f.size * 1.5
    return im


def frames(hero, words, t_audio, url, credit, label):
    """frame(t) for the video: hero art panning under captions, fade to black, end card."""
    t_end, card_in = t_audio + HOLD, t_audio - 2.6
    src = Image.open(hero).convert("RGB")
    mx, my = int(src.width * 0.022), int(src.height * 0.022)             # some heroes have a paper border
    src = src.crop((mx, my, src.width - mx, src.height - my))
    grad = Image.new("L", (1, H))
    for y in range(H): grad.putpixel((0, y), int(235 * ease((y - H * 0.45) / (H * 0.5))))
    grad = grad.resize((W, H))
    topg = Image.new("L", (1, H))
    for y in range(H): topg.putpixel((0, y), int(150 * (1 - ease(y / 170))))
    topg = topg.resize((W, H))
    black = Image.new("RGB", (W, H), (0, 0, 0))
    cf, lab = font(54, AV_HEAVY), font(24, AV_BOLD)
    pg = pages(words, cf, W - 140)
    card = end_card(url, credit)

    def kenburns(t, z0=1.06, z1=1.22, cx0=0.30, cx1=0.55, cy=0.52):
        p = ease(t / t_end) * 0.6 + (t / t_end) * 0.4
        z, cx = z0 + (z1 - z0) * p, cx0 + (cx1 - cx0) * p
        cw = min(src.width, src.height) / z
        x0 = max(min(cx * src.width - cw / 2, src.width - cw), 0)
        y0 = max(min(cy * src.height - cw / 2, src.height - cw), 0)
        return src.resize((W, H), Image.Resampling.BILINEAR, box=(x0, y0, x0 + cw, y0 + cw))

    def frame(t):
        im = darken(kenburns(t), 0.3 + 0.7 * ease(t / FADE_IN))        # rise from dim with the voice
        im = Image.composite(black, im, grad); im = Image.composite(black, im, topg)
        d = ImageDraw.Draw(im)
        pill(d, (44, 40), label, lab, (10, 10, 10), AMBER)
        tracked(d, (W - 44, 47), SERIES, lab, (240, 240, 240), 0.12, anchor_right=True)
        p = next((p for t0, t1, p in pg if t0 <= t < t1), None)
        if p:
            pos, n = layout(p, cf, W - 140, 70)
            for x, y, w in pos:
                col = AMBER if w["t0"] <= t < w["t1"] + 0.05 else ((255, 255, 255) if t >= w["t1"] else (150, 150, 150))
                d.text((70 + x, 905 - n * 70 + y), w["w"], font=cf, fill=col)
        d.rectangle((0, H - 6, int(W * min(t / t_audio, 1)), H), fill=AMBER)
        if t >= card_in:                                               # fade to black, then the card fades up
            im = darken(im, 1 - ease((t - card_in) / 1.6)) if t < card_in + 1.6 else darken(card, ease((t - card_in - 1.6) / 1.0))
        if t > t_end - 0.5: im = darken(im, max(0, (t_end - t) / 0.5))
        return im
    return frame, t_end


def render(sid, out, mp3=None, words_path=None, still=None):
    """Render the saved hook for sid to out (MP4). Returns its length in seconds."""
    hook = json.load(open(TEASERS, encoding="utf-8"))[sid]
    sents = load_words(sid, words_path)
    problems = check(sents, hook)
    if problems:
        sys.exit(f"{sid}: the hook in {TEASERS} is not usable: {'; '.join(problems)}")
    a, b, words = excerpt(sents, hook)
    for w in words: w["w"] = curly(w["w"])
    engine = json.load(open(os.path.join(ROOT, "data", "audio.json")))[sid]["engine"]
    url = re.sub(r"^https?://(www\.)?", "", CONFIG["url"]).rstrip("/") + "/" + sid      # shown without https://
    story = open(glob.glob(os.path.join(ROOT, "stories", f"*-{sid}.md"))[0], encoding="utf-8").read()
    label = "DISPATCH " + re.search(r"^tale:\s*(\d+)", story, re.M).group(1)          # the number it went out as
    frame, t_end = frames(os.path.join(SITE, "images", sid + ".jpg"), words, b - a, url, CREDITS[engine], label)
    if still is not None:
        frame(still).save(out); return t_end
    mp3 = mp3 or os.path.join(SITE, "audio", sid + ".mp3")
    with tempfile.TemporaryDirectory() as tmp:
        m4a = os.path.join(tmp, "clip.m4a")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", mp3, "-af",
                        f"afade=t=in:st=0:d={FADE_IN},afade=t=out:st={b - a - FADE_OUT:.3f}:d={FADE_OUT},"
                        f"apad=whole_dur={t_end:.3f}", "-ac", "1", "-ar", "48000", "-c:a", "aac", "-b:a", "160k", m4a],
                       check=True)
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                               "-r", str(FPS), "-i", "-", "-i", m4a, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
                               "-preset", "slow", "-crf", "23", "-maxrate", "1.4M", "-bufsize", "2.8M", "-pix_fmt", "yuv420p", "-c:a", "copy",
                               "-movflags", "+faststart", "-t", f"{t_end:.3f}", out], stdin=subprocess.PIPE)
        for i in range(int(t_end * FPS)):
            ff.stdin.write(frame(i / FPS).tobytes())
        ff.stdin.close()
        if ff.wait():
            sys.exit(f"{sid}: ffmpeg failed")
    return t_end


def save_hook(sid, hook, sents):
    allh = json.load(open(TEASERS, encoding="utf-8")) if os.path.exists(TEASERS) else {}
    allh[sid] = {"start": hook["start"], "end": hook["end"], "why": hook.get("why", ""), **describe(sents, hook)}
    with open(TEASERS, "w", encoding="utf-8") as f:
        json.dump(allh, f, indent=1, ensure_ascii=False); f.write("\n")
    return allh[sid]


def main():
    args = sys.argv[1:]
    opt = {}
    for k in ("--mp3", "--words", "--still"):
        if k in args:
            i = args.index(k); opt[k] = args[i + 1]; del args[i:i + 2]
    sid = args[0]
    if "--pick" in args:
        sents = load_words(sid, opt.get("--words"))
        print(json.dumps(save_hook(sid, pick(sid, sents), sents), indent=1, ensure_ascii=False))
        return
    t = render(sid, args[1], opt.get("--mp3"), opt.get("--words"), float(opt["--still"]) if "--still" in opt else None)
    print(f"{sid}: {args[1]}, {t:.1f} s")


if __name__ == "__main__":
    main()
