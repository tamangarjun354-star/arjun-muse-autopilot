# Styles `cartoon` and `cartoon_<look>`: how Muse makes these videos

A separate engine: `scripts/cartoon.py` (commands), `scripts/cartoon_draw.py` (looks, characters, icons),
`scripts/cartoon_scenes.py` (30 animated scenes). It changes no other file. A row whose Style is `cartoon` or starts with
`cartoon_` follows this page instead of SKILL.md steps 2, 4, 5, 6, 7 and 8. Steps 1 (inputs), 3 (voice), 9 (upload) and
10 (done) stay as SKILL.md says.

What a video looks like: a company or thing is a little character in a suit (a chip, a camera, a building, an oil
barrel...) and people are funny thumb-shaped persons. They walk, fall, cheer, sneak and talk while the voice tells the
story; numbers slam in, graphs crash, newspapers spin, with light music and sounds. No AI pictures, no stock clips, no
image credits: **never use your image tool for these rows.**

| Style | look |
|---|---|
| `cartoon` | one of the 10 looks, a different one for every video |
| `cartoon_paper_print` | printed paper, ink outlines, dots |
| `cartoon_chalk` | chalk on a blackboard |
| `cartoon_neon` | glowing neon lines at night |
| `cartoon_papercut` | layered paper cut-outs, no outlines |
| `cartoon_noir` | black-and-white comic with one red |
| `cartoon_blueprint` | white lines on blue plan paper |
| `cartoon_oldfilm` | 1930s cartoon on scratched brown film |
| `cartoon_pixel` | old video game pixels |
| `cartoon_crayon` | a child's crayon book |
| `cartoon_notebook` | blue pen and highlighter in a notebook |

Options in the row's `Notes` (leave them out unless the user asked: random is what keeps videos apart):
`cartoon: look=chalk; palette=ocean; transition=iris; music=swing`

- `palette`: classic, sunset, ocean, candy, forest, berry, autumn, mint, royal, soft
- `transition`: rip, iris, stripes, slide, spin, dots · `music`: sneaky, swing, bright, tense, lofi, march

## Steps

`C = python3 $SKILL_DIR/scripts/cartoon.py`, `J = $WORK/jobs/<ID>`.

0. **once per computer**: `C setup`. It finds the drawing library (Cairo) or fetches it once from pypi.org and github.com.
1. **recipe**: `C recipe --job J --style <the row's Style> --notes "<the row's Notes>" --language <Settings.language>`.
2. **script** (replaces SKILL.md step 2 when the row gives no script and no audio): research the topic on the web, put
   the sources in `J/sources.md`, write `J/script.txt`, then `plan.py check-script` as usual. Cartoon scripts are:
   - short spoken sentences (6-16 words), simple words, one fact per sentence, the surprise first. No "Hello", no "Welcome";
   - concrete: dates, amounts, names of things. Every number checked against a reliable source. Say "about", "said" or
     "is thought to" when the source does;
   - a story: a strange fact → how it began → why it worked → what went wrong → the turn → what it means. A question or a
     turn ("But here is the strange part") about every 40-60 seconds;
   - fair to real companies and people: facts only, no crimes or motives nobody proved, no advice to buy or sell.
   - a new opening and a new ending for every video.
   Script or Audio given by the user: keep the words exactly.
3. **voice** = SKILL.md step 3.
4. **scenes**: run `C guide` (every scene with its parameters, icons, mascots, places), then write `J/cartoon.json`:

   ```json
   {"cast": {"kodak": {"kind": "building", "color": "coral", "label": "KODAK", "suit": "navy", "tie": "mustard"},
             "cam": {"kind": "camera", "color": "mustard", "label": "1975", "suit": "plum"}},
    "scenes": [
      {"text": "In 1975, a young engineer at Kodak built something nobody had seen before. A camera with no film.",
       "scene": "box_reveal",
       "params": {"box": "KODAK 1975", "guest": "camera", "guest_color": "mustard", "speech": "No film inside!", "place": "lab"},
       "at": {"open": "engineer"}},
      {"text": "In 1976, Kodak sold about ninety percent of all the film in America.",
       "scene": "big_number",
       "params": {"number": "90%", "kicker": "IN 1976", "unit": "of all film in America", "mood": "good", "hero": "kodak"},
       "at": {"number": "ninety", "unit": "all the film"}},
      {"text": "Film sales fell. Then the jobs. Then the share price.",
       "scene": "domino", "params": {"labels": ["FILM", "JOBS", "SHARES"], "hero": "kodak"},
       "at": {"push": "fell", "end": "share price"}}
    ]}
   ```
   Rules:
   - `text` = the script's exact words, all of them, in order. One scene = 1-3 sentences, usually 3-7 seconds (8-18 words).
   - `at` = the exact words of that text at which each moment of the scene happens. This is what makes the picture follow
     the voice: give every moment whose word is in the text.
   - Choose the scene that SHOWS the sentence: a crash → `chart_line`, `hero_fall` or `domino`; people panic → `stampede`
     or `crowd_talk`; a comparison → `split_compare`, `bars_compare` or `balance`; a process → `icon_row` with arrows or
     `machine`; years → `timeline`; news → `newspaper`; hype → `bubble_burst`; theft or secrets → `heist`; a deadline →
     `clock_deadline`; a court → `gavel`; growth → `tower_rise`; shipping → `journey`.
   - Never the same scene twice in a row; spread all 30 over a long video. Change the parameters, places and heroes every
     time a scene comes back.
   - The first scene must move in the first 3 seconds (`plan` refuses a slow start).
   - The cast: 1-6 mascots, one per company or thing in the story, each a different `kind` and colour. Plain names as
     labels; never describe or copy a logo. **Never draw a real person** (no look-alikes): real people are "a young
     engineer", shown as one of the invented persons, and speech bubbles are short jokes that nobody can take for a real
     quote.
   - On-screen words are short: 1-4 words, in the video's language (Hindi in Devanagari). They must agree with the voice.
   - Videos over 6 minutes: a `title_card` for every chapter (3 or more give YouTube timestamps).
   Also write `J/description_intro.txt`: 2-3 sentences about the story (no disclaimer, no hashtags).
   Then `C check --job J` and fix what it lists (max 4 rounds).
5. **plan**: `C plan --job J` times every scene and moment to the voice. Fix what it refuses (too long → split the text;
   slow → an earlier word), run `check` and `plan` again.
6. **look**: `C sheet --job J` → open every `J/preview/sheet_NN.jpg` (two frames of each scene). Fix in cartoon.json:
   words that do not fit the voice, a wrong icon or mood, two neighbours that look alike. Then `plan` and `sheet` again.
7. **render**: `C render --job J [--music auto|none|<file>]` (`auto` = music made new for this video; a row's Music set to
   `drive_folder`: download one track to `J/music.mp3` and pass `--music music.mp3`; `none` = no music). It writes
   `out/video.mp4`, `description.txt`, `timestamps.txt` and verifies the video. If it is stopped, run it again: finished
   scenes are kept, and after a change only the changed scenes are drawn again.
   Measured 20 Dec 2026 on 2 CPUs: 0.76 s of work per second of video: 73 seconds in 51 s, a 25-minute test (288 scenes)
   in 19 minutes, about 500 MB, 2 GB of memory at the end. Not yet measured on Muse: log the `render_seconds` it reports.
8. **review**: look at 8 frames spread over `out/video.mp4`. `Quality` = `cartoon`. Put the `timestamps.txt` lines in the
   row's `Notes` under a line `timestamps:`.
9. **upload** = SKILL.md step 9, with this `description.txt` as it is.

## Why videos stay apart

`recipe` draws look, colours, title font, transition and music away from the last 40 cartoon videos
(`$WORK/cartoon_looks.json`), and people, places, backgrounds and cut points come from the job's own seed. The engine only
gives the stage: **the story, the facts, the choice of scenes and their words must be new work every time.** Do not reuse a
cartoon.json from another video.

## When something fails

| Error | What to do |
|---|---|
| `cartoon_setup` | the library could not be fetched: approve pypi.org and github.com ("run netcheck"), then `C setup` again |
| "the scenes' texts joined must be script.txt word for word" | it names the first wrong word: copy the script's words |
| "at.x '...' is not in this scene's text" | use words exactly as they are in that scene's `text` |
| "moments must come in the order ..." | the words picked are in another order than the scene plays them: pick others or another scene |
| timing says `word_count` | the voice came without a transcript: the moments are only roughly right; make the voice again |
