# Dispatches from the Tails

One newspaper story a day from the edges of the future, 5 December 2026 to 2 January 2027.
Served at https://amolkelkar.me/singularity/dispatches-from-the-tails/ (one page per tale at `/singularity/dispatches-from-the-tails/<slug>/`, RSS at `/singularity/dispatches-from-the-tails/feed.xml`).

- `stories/` holds only the tales released so far. Each carries `tale` (its number) and `published` (the real date it went out), which the page shows as a permanent record.
- `data/visuals.json` holds captions and chart data for released tales.
- Each dispatch's address is its own path, `/singularity/dispatches-from-the-tails/<slug>/`, with its own title and preview tags. The reader moves between dispatches by changing the path without reloading, and old `#<slug>` links are rewritten to the path (query strings such as UTM tags are kept).
- `build.py` + `template.html` + `config.json` generate the static site into `public/singularity/dispatches-from-the-tails/`. Eleventy copies it through untouched; `scripts/verify-build.mjs` skips `singularity/dispatches-from-the-tails/` routes.

Unreleased tales are not in this repository. A daily scheduled job adds the day's tale and rebuilds:
`python3 release.py --repo <this checkout>` then commit and push to `main`.

## Publishing a dispatch

After the daily release puts a story in `stories/`, `publish.py` on the Mac makes everything it goes out with, in `tails/bundles/<id>/` (not in git): the text, the multi-voice narration, word timings, a transcript diff to check the narration against, a social teaser video under 1 minute, and the X post, LinkedIn post and LinkedIn first comment.

Prepare each dispatch the day before it goes out. On its release day, releasing it is only a timed step: put the prepared story in `stories/`, run `publish.py <id> --live`, then commit and push. All the work below, including Amol's review of the edits and his voice picks, is done the day before, in a private worktree. Nothing unreleased is committed or pushed, because this repository is public.

A dispatch is prepared on the local models, which cost nothing, and read on ElevenLabs once, at the end:

1. **Stage and iterate locally.** Stage the dispatch, listen, and fix what's wrong (pronunciations in `data/pronounce.json`, the cast in `data/casts/<id>.json`, the question, the excerpt), staging again until it's right. With no ElevenLabs picks yet, the narration is read by Fish Audio Drama 3 (or Maya2 for India).
2. **Audition the characters on ElevenLabs.** `audition.py` finds three library voices for each character and renders each character's longest quote in all three. Publish `bundles/<id>/auditions/` as a private artifact and send Amol the link. The narrators are fixed (Amol's "Narrator male" and "Narrator female"), so only characters are auditioned.
3. **Save Amol's picks.** He copies his picks from the page; `--picks` saves them as `data/casts/<id>.elevenlabs.json`.
4. **Stage again.** With picks saved, staging renders the narration once on ElevenLabs `eleven_v3` and redoes the timings and the teaser. Read `asr-diff.txt` and listen before going live.
5. **Go live.** Upload the MP3, then commit and push at once.

```bash
python3 tails/publish.py <id> --schedule <press folder>/schedule.json      # 1 and 4: stage and check; uploads nothing
uv run --project ~/work/tts python tails/audition.py <id> --dry-run       # 2: see the voices it would choose, and the cost
uv run --project ~/work/tts python tails/audition.py <id>                 # 2: auditions in bundles/<id>/auditions/
uv run --project ~/work/tts python tails/audition.py <id> --picks picks.txt   # 3: save the picks
python3 tails/publish.py <id> --live                                        # 5: upload the MP3 to R2, then commit and push
```

ElevenLabs is billed by character on Amol's Starter plan (30,000 credits a month). Auditions cost about three times the characters of the quotes they read, and a whole dispatch about 8,000 characters sent; on `eleven_v3` the plan has billed about 0.4 credits per character so far. `tts` keeps every reply in `~/.cache/tts/elevenlabs/`, so staging again, or a render that stopped part way, doesn't pay twice for a sentence it already has. A changed sentence, or one that moves to the other narrator, is billed again. The key is read from 1Password (`op://Ragafied/ElevenLabs API key/credential`), or from `ELEVENLABS_API_KEY` when 1Password can't be read; it needs "Voices: Read" access for the auditions. `--local` (on `publish.py` or `narrate.py`) ignores the picks and renders on this Mac.

Staging runs `narrate.py --no-upload`, `opening.py`, `words.py`, `teaser.py` and `build.py`, and lists any problems: sentence counts that disagree, a teaser over 60 s or 9.5 MB (so it can be attached in Chrome), an X post over 280 characters, or post text missing. `--live` refuses a bundle with problems. Upload and push together, so the live MP3 never runs against old timings. Nothing already made is made again: the narration is kept while the story text is unchanged (`audio.json` records a hash of it) and, once there are ElevenLabs picks, while it was read on ElevenLabs, the question once chosen and recorded, the timings while they are newer than the MP3, the excerpt once chosen, and the teaser while everything it is made from is unchanged. `--redo narration|question|words|hook|teaser|all` makes a step again, and a new narration or question also redoes the timings and the teaser.

The post text is copied from the press schedule (`x3`, `li_post`, `li_comment`, matched by slug). The schedule lists every unreleased dispatch, so it stays out of this public repo.

### The opening question

Each dispatch opens on one short question that makes people curious about the story, both in its teaser and before the headline on its page. `data/teasers.json` holds it as `question` (what the screen shows) and `say` (the same words for the voice, with numbers spelled out). When a dispatch has none, `publish.py` asks Claude (`claude -p`) for one, based on the question in the LinkedIn post.

`teaser_voice.py` records it in a conversational voice (Fish Audio Drama 3, the Northern English woman, Amol's pick in December 2026; the Irish woman before that), because a newsreader's delivery is too flat for an invitation and an excited one is over the top. It keeps the first take with the right words and a natural pitch. `opening.py` then joins the recording to the front of the narration without rendering or encoding the narration again, moves the sentence marks to match, and keeps the narration without it as `bundles/<id>/narration.mp3`. To change the wording, edit `question` and `say` and stage again. Dispatches staged before this step existed have no opening question until they are staged again.

### Jingles

Three short instrumental jingles made with Eleven Music (Amol's Starter plan allows commercial use online, no attribution needed) live in `public/singularity/dispatches-from-the-tails/jingles/`, level-matched to the narration: `intro.mp3` (a 4 s sting), `chime-1.mp3` to `chime-3.mp3` (1.8 s each; dispatch N gets chime ((N-1) mod 3)+1, on the page and in its teaser) and `outro.mp3` (an 8 s bed). The page player plays them beside the narration, so the MP3s in R2 don't change: on a listen from the very start the sting leads in for 1.6 s before the opening question, the chime falls in the pause between the question and the headline (from `opening.seconds` in `audio.json`), and the outro follows the last word. Both the sting and the outro are on the player's timeline: the clock and bar run from the sting's first note to the end of the outro, and seeking into either plays it from that point. Resuming part way skips the sting. The teaser mixes in the same files (see below).

### The teaser

`teaser.py` renders a 1:1 video in four parts, with where and when the story happens ("ABILENE, Texas, United States · Friday, 18 June 2027", from the story's `dateline` and `report_date`) at the top of every frame, centred under the dispatch badge, with the date in large capitals above the place, because the date matters most (the site's audiogram shows the same line top left): the question, on screen from the first frame; "This story explores that question. Here's an excerpt."; the excerpt; and an end card with the link, the series line and the voice credit, while the narrator says where to find the full story. The second and last lines are the same in every teaser, so their recordings are in `data/teaser-voice/`.

The excerpt looks cut from a full-length video: the hero art pans under word-by-word captions, the voice fades in over 3 s mid-sentence with the words before it already lit, and fades out over 6 s. The intro sting opens the video (the question is heard from 1.0 s), the chime sits between the question and the bridge line, and the outro bed starts as the end card comes up and fades out with the video. It should speak to the question, come from the middle of the story, and end on a line that is hard to stop at.

`data/teasers.json` also holds each excerpt as word positions (`start` is the first word heard, `end` the first word not heard; sentence and word count from 0), so it survives a new narration. When a dispatch has none, `teaser.py <id> --pick` asks Claude for one and checks it: 30 to 42 s, starting at word 3 or later of a sentence, past the opening of the story. Edit `start` and `end` by hand to change it; `from` and `until` show the words they point at.

```bash
python3 tails/teaser.py <id> --pick              # choose and save an excerpt
python3 tails/teaser.py <id> out.mp4             # render it
python3 tails/teaser.py <id> out.png --still 5   # one frame, at 5 s
```

## Read-aloud audio

Each dispatch page with `audio/<id>.mp3` plays its narration in the hero image (see below). Two narrators, one male and one female, take turns every 3 to 7 sentences, and quoted words are read in a voice cast for the character who speaks them (`data/casts/<id>.json`). `narrate.py` renders the audio with the shared [`tts` CLI](../../tts/README.md) (`~/work/tts`, installed with `uv tool install --editable .`):

- **Published narration: ElevenLabs.** When `data/casts/<id>.elevenlabs.json` exists (Amol's picks, see "Publishing a dispatch"), the narrators and characters are read on ElevenLabs `eleven_v3`: the narrators are Amol's "Narrator male" and "Narrator female", and each character has the library voice he picked by audition. The local cast still decides who says each quote; only the voices change. `audio.json` records the engine as `elevenlabs`, and the page credits "AI voices from ElevenLabs and Fish Audio", because the opening question is still a Fish Audio voice.
- **While preparing, on this Mac,** the sound depends on the country in the dispatch's dateline:
  - **India:** `tts --sound indic`, Maya2 (`maya-research/maya2-native`, Apache 2.0), an Indic-aware model, with its built-in Siddhant and Vaidehi voices.
  - **Everywhere else:** `tts --sound standard`, Fish Audio Drama 3, with voices cloned from reference clips in `~/work/tts/voices/`. Its licence requires the "Fish Audio" credit shown under the Listen button.

`tts` trims each ElevenLabs reply to its speech and fades both ends before joining, because `eleven_v3` often ends a reply in a burst that the API cuts off mid-sound, which is heard as a pop at the join.

```bash
python3 tails/narrate.py    # renders every released dispatch that has no audio yet
python3 tails/build.py
```

`narrate.py <id>` re-renders one dispatch, on ElevenLabs when it has picks (that costs credits; add `--local` to stay on this Mac). It decides each sentence's voice and paragraph, and passes them to `tts render` as a JSON transcript, with the dispatch's pronunciation list as the lexicon. Before synthesis `tts` spells numbers out, turns "Rs 6 lakh" and "$600" into words, and reads shouted runs such as "OWNER WILL PAY" as words rather than letters. `data/pronounce.json` maps words to how they should be said, per story id (`"*"` applies to every story). Write local names and terms in the local script, for example "Pune" → "पुणे" in an Indian dispatch; Maya2 pronounces them far better that way than in English spelling. Drama 3 with local script is untested so far, so listen to each new render before you publish it.

Quotes are read in the speaker's gender. `data/quote_voices.json` maps each story id to the paragraphs where a person speaks, keyed by the paragraph's first 48 characters, with "M" or "F" for the speaker's gender in the story. In those paragraphs, every sentence with a quotation mark, or inside a quote left open by an earlier sentence, is read by that voice instead of the current turn's. Leave scare quotes, written statements and speakers the story gives no gender out. If a paragraph's opening changes, `narrate.py` warns that its tag went unused: update the key and re-render.

While audio plays, the page highlights the sentence being read, and clicking a sentence jumps the audio there. `narrate.py` renders one sentence at a time and records each body sentence's start time as `marks` in `data/audio.json`. `build.py` and `narrate.py` share `sentences.py`, so the page's sentence spans and the timings always match; if their counts differ, the page turns the highlight off for that dispatch.

### The hero image is the player

On a dispatch with audio, the hero image carries a **Listen** button, and there is no separate Listen or Watch button. Pressing it plays the narration in the image itself, with a play/pause button beside the timeline. The image pans slowly, and captions light up word by word, with section headings shown as title cards. Clicking the image pauses or resumes, and the seek bar along its bottom has a handle you can drag (or click anywhere on the bar; the arrow keys move it 5 seconds when it has focus). While it plays, hovering shows two buttons in the top-right corner: a speed button that cycles 1×, 1.25× and 1.5× (shared with the mini player and remembered), and one that toggles full screen. On touch screens that button is always shown. Where the browser can't put an element in full screen (iPhone Safari), the image fills the window instead. In full screen, Space pauses and the arrow keys skip 10 seconds. The top-bar mini player appears only when the image is scrolled out of view, or on the index page.

Captions start with the opening question, if there is one, and the spoken headline and byline. They use word timings when the dispatch has them. Otherwise they are spread across each sentence from its start mark, so every dispatch with audio gets captions, but less precise ones.

Word timings come from `words.py`, which transcribes the MP3 with Parakeet on this Mac and lines the transcript up with the story's own words. Run it after `narrate.py` and before `build.py`:

```bash
uv run --project ~/work/tts python tails/words.py <id>    # writes data/words/<id>.json
python3 tails/build.py                                    # copies it to words/<id>.json, fetched when the player starts
```

The MP3s live in the `dispatch-audio` R2 bucket, not in git. `narrate.py` writes each file to `public/singularity/dispatches-from-the-tails/audio/` (ignored by git), uploads it with `wrangler r2 object put`, and records its length and size in `data/audio.json`, which is what `build.py` reads. The site worker (`worker.mjs`) serves `/singularity/dispatches-from-the-tails/audio/<id>.mp3` from the bucket, with byte ranges for seeking. To serve the files from another host instead, set `"audio_base": "https://audio.example.com/"` in `config.json`; the player and the RSS enclosures use it.
