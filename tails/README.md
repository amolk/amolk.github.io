# Dispatches from the Tails

One newspaper story a day from the edges of the future, 5 December 2026 to 2 January 2027.
Served at https://amolkelkar.me/singularity/dispatches-from-the-tails/ (one page per tale at `/singularity/dispatches-from-the-tails/<slug>/`, RSS at `/singularity/dispatches-from-the-tails/feed.xml`).

- `stories/` holds only the tales released so far. Each carries `tale` (its number) and `published` (the real date it went out), which the page shows as a permanent record.
- `data/visuals.json` holds captions and chart data for released tales.
- `build.py` + `template.html` + `config.json` generate the static site into `public/singularity/dispatches-from-the-tails/`. Eleventy copies it through untouched; `scripts/verify-build.mjs` skips `singularity/dispatches-from-the-tails/` routes.

Unreleased tales are not in this repository. A daily scheduled job adds the day's tale and rebuilds:
`python3 release.py --repo <this checkout>` then commit and push to `main`.

## Read-aloud audio

Each dispatch page shows a Listen button, which opens a mini player docked in the top bar, when `audio/<id>.mp3` exists. Two AI voices (`voices/male.wav`, `voices/female.wav`) take turns every 3 to 7 sentences. The audio is rendered locally on an Apple Silicon Mac with Fish Audio Drama 3 through mlx-audio, about 5 minutes per dispatch:

```bash
~/work/tts-lab/.venv/bin/python tails/narrate.py    # renders every released dispatch that has no audio yet
~/work/tts-lab/.venv/bin/python tails/align.py      # times each sentence for the read-along highlight
python3 tails/build.py
```

While audio plays, the page highlights the sentence being read, and clicking a sentence jumps the audio there. `align.py` transcribes each MP3 with a speech-recognition model (parakeet), lines the words up with the story text, and stores each body sentence's start time as `marks` in `data/audio.json`. `build.py`, `narrate.py` and `align.py` share `sentences.py`, so the page's sentence spans and the timings always match; if their counts differ, the page turns the highlight off for that dispatch. Re-run `align.py <id>` after re-rendering or editing a dispatch.

`narrate.py <id>` re-renders one dispatch. Numbers are spelled out before synthesis, and `data/pronounce.json` maps names to how they should be said. Drama 3's licence requires the "Built with Fish Audio" credit shown next to the player.

The MP3s live in git under `public/singularity/dispatches-from-the-tails/audio/`. To serve them from elsewhere (for example an R2 bucket), set `"audio_base": "https://audio.example.com/"` in `config.json`; the player and the RSS enclosures use it, and `narrate.py` still writes the files locally for upload.
