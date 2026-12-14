# Style `eye_of_wisdom`: how Muse makes these videos

A separate engine (`scripts/eyewisdom.py` + `scripts/eow_fx.py`). It does not change `folk_celestial`, `slowstory.py` or
any other file: a row whose Style is `eye_of_wisdom` follows this page instead of SKILL.md steps 4, 5, 6, 7 and 8.
Steps 1-3 (inputs, script, voice), 9 (upload) and 10 (done) stay as SKILL.md says.

Look (measured on EYE OF WISDOM, youtube.com/watch?v=ZLcpFnYy1bc): AI pictures in two old-print looks (cream etching on a
black star field; navy / burnt orange / cream stipple woodblock), each held 10-25 s with a slow zoom in and a 0.5 s
crossfade; big white captions in the middle (small at the bottom before the first chapter); a black star-field chapter
card for every chapter, the voice pausing 3.2 s for it while the music keeps playing; faint dust, vignette and grain.
Voice: ElevenLabs voice id `onwK4e9ZLuTAKqWW03F9` through AI33 (`ai33.py tts --voice onwK4e9ZLuTAKqWW03F9`), unless the
row's Voice ID says another. Logo: only the channel's own logo PNG (`--logo`), else none.

## Options (in the row's `Notes`, no new columns)

One line in Notes, any order, any subset; what is missing uses the default:

    eow: effect=film; caption=serif; card=gold; music=soft_piano; footage=light; seconds=10-25

| option | values (default first) |
|---|---|
| `effect` | `dust` (faint dust + vignette + grain) · `dust_soft` · `film` (grain, flicker, specks) · `glow` (soft bloom) · `starfall` (twinkling stars, slow falling sparkles) · `haze` (slow mist) · `random` |
| `caption` | `center_big` (~104 px white semibold, middle) · `center_small` (~62 px, middle) · `bottom` (~58 px, low) · `serif` (bold italic serif, middle) · `caps` (ALL CAPS, middle) · `random` |
| `card` | `stars` (grey italic serif title) · `gold` · `ornament` (thin line and a star under the title) · `number` ("CHAPTER 2" above) · `random` |
| `music` | `calm_pads` · `warm` · `soft_piano` · `celestial_bells` · `warm_strings` · `random` (all calm: no cinematic, no sad, no harmonium) |
| `footage` | `off` · `light` (about 1 slot in 6 is free-licence real footage) · `medium` (about 1 in 3) · `random` (off or light) |
| `seconds` | `10-25` (each picture) · `8-15` · `5-8` · `15-30` · `random` (10-25 or 8-15) |

`random` is drawn once from the row's ID and kept in `eow_recipe.json`, so every video gets its own mix and a re-render
keeps it. Colours stay the style's own in every option: real footage is graded into sepia or navy / orange.

Chapter titles the user wants (optional), also in Notes, `|` between titles, without Intro:

    eow-chapters: Why Tonight Is NOT an Ordinary Night... | What If the Silence Was Never Empty? | ...

## Steps (replace SKILL.md R3 steps 4-8 for these rows)

`E = python3 $SKILL_DIR/scripts/eyewisdom.py`, `J = $WORK/jobs/<ID>`.

1. **recipe**: `E recipe --job J --notes "<the row's Notes cell>"`. Bad option → `FAILED` with its error (input problem).
2. **chapters**: write `J/chapters.json`:
   `[{"title": "Intro", "starts_with": "<first words of the script>"}, {"title": "...", "starts_with": "<first words of the sentence where it starts>"}, ...]`
   - Titles: the recipe's `chapters_from_notes` if given (in that order). Otherwise write them from the title and the
     script: 10-14 for a 25-35 min video (one about every 2-3 min; at least 3 in all for a short test), Title Case, some
     ending in "..." or "?", one or two CAPS words, each true to what that part says, no health or money promises, no
     quotes put in a real person's mouth.
   - Each starts at a sentence start, in script order. Then `E chapters --job J` until ok.
3. **plan**: `E plan --job J` (the picture length comes from the recipe). Open `J/eow_plan.json` and write a `scene` for
   every slot whose `kind` is `a`, `b` or `c` (the style's `planner_hint`: one big symbolic subject for those lines, no
   text, no real or famous people, a different subject from the slot before). Slots of `kind` `f` are real footage:
   you may change their `footage_query` (2-4 plain words that show the lines: "candle flame dark", "milky way night").
4. **pictures**: `E prompts --job J` → make every picture in `J/needs_muse.json` with your image tool (prompt as it is,
   16:9, at least 1280 px wide, one tool and model for the video), save at `save_as`, **look at each one** and redo bad
   ones as SKILL.md 5s says (text, wrong eyes or hands, real faces, photo or 3D look, busy scene). Log redos in
   `state/picture_redos.json`.
5. **footage** (only when the plan lists `footage_slots`):
   `E footage --job J` → `python3 $SKILL_DIR/scripts/fetch_media.py --job J/footage --style eye_of_wisdom --visuals stock --mode auto --sources <the row's Sources, else pexels,pixabay>`
   → `E footage --job J --collect`. Clips that could not be found: `E footage --job J --collect --fallback` (they become
   picture slots), then step 4 again for them. Only free-licence sources; never YouTube; credits go into CREDITS.md.
6. **check**: `E check --job J` until ok.
7. **music**: `E music --job J` gives the mood's `music_prompt`. Make `J/music.mp3` from the row's Music source
   (SKILL.md step 6) using that prompt where the source takes one; the free fallback is `E music --job J --make`.
   `none` = no music.
8. **render**: `E render --job J --music music.mp3 --music-db <music_volume_db or -22> [--logo <channel logo png>]`.
   It writes `out/video.mp4`, `description.txt` (the 2-3 sentence summary from `J/description_intro.txt` if you wrote
   it, then the `Timestamps:` block) and `timestamps.txt`, and runs **verify** by itself: every card seen exactly once
   on the video, timestamps start at 0:00, go up, at least 3, each chapter at least 10 s, voice + pauses = video ±1 s.
   Write the 2-3 sentence summary to `J/description_intro.txt` before render (no disclaimer, no hashtags).
9. **review**: look at 6 frames spread over the video (captions readable, cards there, no black edges). `Quality` =
   `eye_of_wisdom`. Put the `timestamps.txt` lines in the row's `Notes` under a line `timestamps:` (no column for them).
10. **upload**: as SKILL.md step 9, but upload this `description.txt` as it is (it already ends with the timestamps;
    append nothing after them; CREDITS.md is its own file).

Only `eyewisdom.py verify --job J` is needed to re-check a finished video.
