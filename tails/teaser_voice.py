"""Record the spoken lines of a teaser that are not part of the story's narration.

usage: uv run --project ~/work/tts --with librosa python tails/teaser_voice.py TEXT SAY OUT.wav
       uv run --project ~/work/tts python tails/teaser_voice.py --time TEXT RECORDING

TEXT is what the screen shows; SAY is the same words written for the voice ("nineteen-sixties", not
"1960s"). Writes OUT.wav and OUT.json: {"text", "say", "voice", "words": [[word, start, end], ...]}.

The voice is a narrator with a natural, conversational read. These lines invite people in, so a
newsreader's delivery is too flat, and "[excited]" reads are over the top. Each take is checked: the
transcript must have the right words, and the pitch must stay in the range of a natural read. The first
take that passes is kept. --time only writes the word times for a recording that already exists.
"""
import difflib, json, os, sys
import numpy as np
from words import norm, transcribe

VOICE, TAG = "standard:uk-woman-northern", "[curious, conversational] "
PITCH = (185, 245)           # Hz, median: this voice read plainly at about 211 in its audition (Amol's pick, Dec 2026); excited reads run higher
TAKES, TARGET_DB, PEAK = 6, -15.5, 0.89


def timed(text, heard):
    """([[word, start, end]], words the transcript missed) for text, from a transcript of its recording."""
    said = text.split()
    out = [[w, None, None] for w in said]
    sm = difflib.SequenceMatcher(None, [norm(w) for w in said], [norm(h[0]) for h in heard], autojunk=False)
    missed = 0
    for op, a1, a2, b1, b2 in sm.get_opcodes():
        if op == "equal":
            for k in range(a2 - a1):
                out[a1 + k][1:] = [heard[b1 + k][1], heard[b1 + k][2]]
            continue
        missed += max(a2 - a1, b2 - b1)
        if a1 == a2:
            continue
        t0 = heard[b1][1] if b1 < b2 else (heard[b1 - 1][2] if b1 else 0.0)
        t1 = heard[b2 - 1][2] if b1 < b2 else (heard[b1][1] if b1 < len(heard) else t0 + 0.3 * (a2 - a1))
        step = (t1 - t0) / (a2 - a1)
        for k in range(a2 - a1):
            out[a1 + k][1:] = [t0 + step * k, t0 + step * (k + 1)]
    return [[w, round(float(a), 2), round(float(b), 2)] for w, a, b in out], missed


def level(a):
    """Bring speech to the narration's loudness without clipping."""
    loud = a[np.abs(a) > 0.01]
    gain = 10 ** ((TARGET_DB - 20 * np.log10(np.sqrt(np.mean(loud ** 2)))) / 20)
    return a * min(gain, PEAK / np.abs(a).max())


def pitch(a, sr):
    import librosa
    f0, voiced, _ = librosa.pyin(librosa.resample(a, orig_sr=sr, target_sr=16000), fmin=70, fmax=600, sr=16000)
    return float(np.median(f0[voiced])) if voiced.any() else 0.0


def save(path, text, say, words):
    with open(os.path.splitext(path)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump({"text": text, "say": say, "voice": VOICE, "words": words}, f, ensure_ascii=False, indent=1)
        f.write("\n")


def record(text, say, out):
    import mlx.core as mx, soundfile as sf
    from tts.engines import Local
    engine, tried = Local("standard", "en"), os.path.splitext(out)[0] + ".take.wav"
    for take in range(1, TAKES + 1):
        mx.random.seed(take)
        a = level(engine.say(TAG + say, VOICE))
        sf.write(tried, a, engine.sr)
        words, missed = timed(text, transcribe(tried))
        hz = pitch(a, engine.sr)
        good = missed <= 1 and PITCH[0] <= hz <= PITCH[1]      # one miss allows a name or number spelled another way
        print(f"take {take}: {len(a) / engine.sr:.1f} s, {hz:.0f} Hz, {missed} words differ: {'kept' if good else 'rejected'}",
              file=sys.stderr)
        if good:
            os.replace(tried, out)
            return save(out, text, say, words)
    sys.exit(f"no usable take of {text!r} in {TAKES}; change its wording (\"say\" in data/teasers.json)")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--time"] and len(sys.argv) == 4:
        words, missed = timed(sys.argv[2], transcribe(sys.argv[3]))
        if missed:
            sys.exit(f"{missed} words differ from the recording")
        save(sys.argv[3], sys.argv[2], sys.argv[2], words)
    elif len(sys.argv) == 4:
        record(*sys.argv[1:])
    else:
        sys.exit(__doc__)
