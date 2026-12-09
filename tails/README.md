# Dispatches from the Tails

One newspaper story a day from the edges of the future, 5 December 2026 to 2 January 2027.
Served at https://amolkelkar.me/singularity/dispatches-from-the-tails/ (one page per tale at `/singularity/dispatches-from-the-tails/<slug>/`, RSS at `/singularity/dispatches-from-the-tails/feed.xml`).

- `stories/` holds only the tales released so far. Each carries `tale` (its number) and `published` (the real date it went out), which the page shows as a permanent record.
- `data/visuals.json` holds captions and chart data for released tales.
- `build.py` + `template.html` + `config.json` generate the static site into `public/singularity/dispatches-from-the-tails/`. Eleventy copies it through untouched; `scripts/verify-build.mjs` skips `singularity/dispatches-from-the-tails/` routes.

Unreleased tales are not in this repository. A daily scheduled job adds the day's tale and rebuilds:
`python3 release.py --repo <this checkout>` then commit and push to `main`.

## Read-aloud audio

Each dispatch page shows a Listen button, which opens a mini player docked in the top bar, when `audio/<id>.mp3` exists. Two AI voices, one male and one female, take turns every 3 to 7 sentences. `narrate.py` renders the audio locally on an Apple Silicon Mac with the shared [`tts` CLI](../../tts/README.md) (`~/work/tts`, installed with `uv tool install --editable .`), and the sound depends on the country in the dispatch's dateline:

- **India:** `tts --sound indic`, Maya2 (`maya-research/maya2-native`, Apache 2.0), an Indic-aware model, with its built-in Siddhant and Vaidehi voices.
- **Everywhere else:** `tts --sound standard`, Fish Audio Drama 3, with voices cloned from reference clips in `~/work/tts/voices/`. Its licence requires the "Fish Audio" credit shown under the Listen button.

```bash
python3 tails/narrate.py    # renders every released dispatch that has no audio yet
python3 tails/build.py
```

`narrate.py <id>` re-renders one dispatch. It decides each sentence's voice and paragraph, and passes them to `tts render` as a JSON transcript, with the dispatch's pronunciation list as the lexicon. Before synthesis `tts` spells numbers out, turns "Rs 6 lakh" and "$600" into words, and reads shouted runs such as "OWNER WILL PAY" as words rather than letters. `data/pronounce.json` maps words to how they should be said, per story id (`"*"` applies to every story). Write local names and terms in the local script, for example "Pune" → "पुणे" in an Indian dispatch; Maya2 pronounces them far better that way than in English spelling. Drama 3 with local script is untested so far, so listen to each new render before you publish it.

Quotes are read in the speaker's gender. `data/quote_voices.json` maps each story id to the paragraphs where a person speaks, keyed by the paragraph's first 48 characters, with "M" or "F" for the speaker's gender in the story. In those paragraphs, every sentence with a quotation mark, or inside a quote left open by an earlier sentence, is read by that voice instead of the current turn's. Leave scare quotes, written statements and speakers the story gives no gender out. If a paragraph's opening changes, `narrate.py` warns that its tag went unused: update the key and re-render.

While audio plays, the page highlights the sentence being read, and clicking a sentence jumps the audio there. `narrate.py` renders one sentence at a time and records each body sentence's start time as `marks` in `data/audio.json`. `build.py` and `narrate.py` share `sentences.py`, so the page's sentence spans and the timings always match; if their counts differ, the page turns the highlight off for that dispatch.

### The hero image is the player

On a dispatch with audio, the hero image carries a **Listen** button, and there is no separate Listen or Watch button. Pressing it plays the narration in the image itself, with a play/pause button beside the timeline. The image pans slowly, and captions light up word by word, with section headings shown as title cards. Clicking the image pauses or resumes, and the bar along its bottom seeks. While it plays, hovering shows a button in the top-right corner that toggles full screen. On touch screens that button is always shown. Where the browser can't put an element in full screen (iPhone Safari), the image fills the window instead. In full screen, Space pauses and the arrow keys skip 10 seconds. The top-bar mini player appears only when the image is scrolled out of view, or on the index page.

Captions start with the spoken headline and byline. They use word timings when the dispatch has them. Otherwise they are spread across each sentence from its start mark, so every dispatch with audio gets captions, but less precise ones.

Word timings come from `words.py`, which transcribes the MP3 with Parakeet on this Mac and lines the transcript up with the story's own words. Run it after `narrate.py` and before `build.py`:

```bash
uv run --project ~/work/tts python tails/words.py <id>    # writes data/words/<id>.json
python3 tails/build.py                                    # copies it to words/<id>.json, fetched only when Watch is pressed
```

The MP3s live in the `dispatch-audio` R2 bucket, not in git. `narrate.py` writes each file to `public/singularity/dispatches-from-the-tails/audio/` (ignored by git), uploads it with `wrangler r2 object put`, and records its length and size in `data/audio.json`, which is what `build.py` reads. The site worker (`worker.mjs`) serves `/singularity/dispatches-from-the-tails/audio/<id>.mp3` from the bucket, with byte ranges for seeking. To serve the files from another host instead, set `"audio_base": "https://audio.example.com/"` in `config.json`; the player and the RSS enclosures use it.
