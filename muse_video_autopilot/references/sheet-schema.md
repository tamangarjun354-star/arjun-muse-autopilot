# The control sheet

One Google Sheet controls everything. **`sheet_schema.json` is the exact definition**: Setup creates the sheet from it, and every run *migrates* an older sheet to it. Migrating adds missing tabs, columns and settings, and never deletes, renames, reorders or overwrites anything. Muse finds columns **by header name**, so a person can reorder columns safely. Renaming a header breaks it.

## Tab `Videos`: one row per video

| Column | Who | Meaning |
|---|---|---|
| `ID` | Muse | `V0001`, `V0002`, … Assigned once. It names the job folder and the Drive folder. |
| `Title` | **you, required** | The video title. A row with no title is ignored. It is also used for the intro title card. |
| `Script` | you | The narration: pasted text, or a link to a Google Doc / Drive text file. |
| `Audio` | you | A Drive link to a finished voice-over (mp3, wav or m4a). If set, AI33 voice is not used. |
| `Style` | you | One of the names in the `Styles` tab: `documentary` (stock footage edit) or `folk_celestial` (slow spiritual story: one AI folk-art picture every 5-8 s, Path of Inspiration look; Visuals, Sources and SFX are not used) or `albert_documentary` (CH-006: true Einstein stories, real public-domain archive photos + no-face period pictures + timeless library clips, letter quote cards, maps and timelines) or `lh_talk` (calm Louise Hay-style talk: real stock footage, light warm colour, soft fades, captions only, 12 rotating caption looks, channel logo from `watermark_link`). Blank means `default_style`. |
| `Minutes` | you | Target length (1-60) for a script Muse writes. Ignored when Script or Audio is given. |
| `Visuals` | you | `mixed` · `stock` · `archive` · `ai33_image` · `muse_image` · `muse_video`. Blank means `default_visuals`. |
| `Music` | you | `none` · `ai33` · `drive_folder` · `muse` · `generated` (made in Python, free). Muse has no music tool yet: `muse` uses `drive_folder`, else `ai33`, else `generated`; a source that fails falls through the same way. Blank means `default_music`. |
| `SFX` | you | `on` · `off`: sound effects on transitions and text. Blank means `default_sfx`. |
| `Captions` | you | `style` (the style decides) · `none` (no text at all) · `keywords` (animated key words only) · `kinetic` (key words + word-by-word captions) · `full` (key words + plain captions). Blank means `default_captions`. |
| `Voice ID` | you | AI33 voice for this row only. Blank means `voice_id`. |
| `Status` | Muse (you may set `REDO`/`SKIP`) | blank/`NEW` → `RUNNING` → `DONE`, or `ERROR` → `FAILED`. |
| `Step`, `Attempts`, `Error` | Muse | Where it is or where it failed, how many tries, and the exact reason. |
| `Script File`, `Video Link`, `Folder Link`, `Duration`, `Updated At` | Muse | Results. |
| `Quality` | Muse | The quality report's score (0-100) and, below 80, what failed (qc.py). |
| `Notes` | you | Extra instructions for this video (angle, facts to include, things to avoid). |
| `Sources` | you | Exactly where footage may come from, a comma list: `pexels`, `pixabay`, `wikimedia` (photos and videos), `openverse` (openly licensed photos from Flickr, museums and more), `archive`, `nasa`, `own`, `ai33_image`, `library` (Arjun's clip library in the skill: no API requests; with Settings `clip_library` = `on` it goes first by itself; which list is used comes from the style's `clip_library_set`: `pexels_batch2` by default, `all_sources` (the 238K 'Clip Library - All Sources' sheet) for albert_documentary). Only public domain, CC0 and CC BY material is ever used (never CC BY-SA or NC). Examples: real footage only = `pexels,pixabay,wikimedia,openverse,archive,nasa,own`; only your clips = `own`; real + AI for gaps = `pexels,pixabay,wikimedia,ai33_image`. Blank means `default_sources`, then `Visuals`. With `ai33_image` in the list, a shot with no good real footage gets an AI33 picture instead of a weak clip. |
| `Footage Links` | you | Your own or licensed clips for this video, one link per line: Google Drive files or folders, or direct links to files you have the rights to. Muse cuts them into pieces and uses the ones that fit first. YouTube links are skipped (YouTube's terms forbid downloading): upload the file to Drive instead. |
| `Real Clips` | Claude | Only read when Settings `real_clips` = `on`. Short credited segments of a real speaker, one per line: `CLIP1 | <video link> | 10:20.6-10:28.8 | <speaker> | <source>` (3-20 s each). The script has a line `[CLIP1]` where it plays. Muse cuts only that segment (Settings `clip_min_height`, 720p by default, or better), shows the name and source on screen for 4 s, and cuts it into the video at the pause after the sentence before the marker (scripts/realclips.py). Never chosen or changed by Muse. |

### The four input cases
| Script | Audio | What happens |
|---|---|---|
| – | – | Muse researches the title and writes the script, then AI33 voices it. |
| ✓ | – | Muse cleans the script (no rewording), then AI33 voices it. |
| – | ✓ | AI33 speech-to-text makes script.txt, and your audio is used as is. |
| ✓ | ✓ | Both are used as given. |

### Status rules
- **Picked up by a run:** blank, `NEW`, `REDO`, `ERROR` with Attempts < 3, and `RUNNING` with `Updated At` older than 26 hours (a run that died).
- **Never touched:** `DONE`, `FAILED`, `SKIP`, and `RUNNING` updated within 26 hours.
- **Waiting for the PC relay:** `RUNNING` with `Step` = `upload: waiting for PC relay`. Never made again; every run only checks whether the PC has put the full video in its folder (SKILL.md "Relay check"), and after 24 hours (or when the PC has been off for 6 hours) it uploads a smaller copy instead.
- `REDO`: make the video again from scratch (job folder cleared, Attempts reset).
- `ERROR` → `FAILED` after the 3rd failed attempt, or straight away for an input problem. Fix the cause, then set `REDO`.

## Tab `Settings`: `Key | Value | Help`
Every key, its default and its meaning are in `sheet_schema.json`. The main ones:
- **Voice:** `voice_id` (required), `voice_speed`
- **Defaults per row:** `default_style`, `default_minutes`, `default_visuals`, `default_sources`, `default_music`, `default_sfx`, `default_captions`
- **Sound:** `music_folder`, `music_volume_db`, `sfx_source` (`ai33` or `builtin`), `sfx_volume_db` (default -6), `sfx_density` (`low` default, `medium`, `high`)
- **Editing:** `intro_card`, `chapter_cards`, `watermark_link` (the channel logo PNG; used by styles that show a logo, e.g. `lh_talk`), `footage_ranking`, `candidates_per_shot`
- **Limits:** `max_videos_per_run`, `ai_images_max_per_video`
- **Real clips:** `real_clips` (`off` default; `on` only on the Muse sheets of the channels Arjun allowed: Mentors Explained, Hay's Mirror); `clip_min_height` (720 default; 480 for archive speakers like Louise Hay whose talks exist only in SD)
- **Big videos:** `pc_relay` (`off` default; `on` = videos over 1 GB are uploaded in pieces and joined back to full size by your always-on PC, see `pc_relay/README.md` on GitHub)
- **Script:** `language`, `channel_notes`
- **Upkeep:** `auto_update`, `update_channel` (`stable`: only versions proven by a real test video; `main`: the newest, untested work)
- **Managed by Muse, don't edit:** `run_lock`, `last_run`, `render_speed`, `skill_version`, `schema_version`

## Tab `Dashboard`: the status at a glance
The first tab. Muse rewrites it at the start of a run, at every step and at the end: run status, the video being made now with its step and time left, the queue in order, rows waiting for the next run, counts per status, what needs you (FAILED rows and what to fix), the last 5 problems and what was done about each, last run, next scheduled runs, AI33 credits and skill version.

## Tab `Styles`: `Name | Label | Description`
Refreshed from `styles/*.json` at Setup and after every update (`documentary`, `folk_celestial`, `eye_of_wisdom`, `quiz`, `lh_talk`). It is the dropdown source for `Videos.Style`. Each video's look is its own recipe (`recipe.json`); rows that still name an old style (`history_documentary`, …) keep working.

## Tab `Log`: `Time | ID | Title | Step | Result | Message`
One line per finished step, error, update and run summary.

## Tab `Used Clips`: `Clip ID | Video ID | Source | Date`
One row per stock clip a finished video used (written at step 10 from `library.py record`). It is the readable copy of `$WORK/used_clips.json`, the channel ledger: a clip listed here is never used in this channel again. If the workspace is lost, R1 step 4b puts it back from this tab. Never edit or delete rows by hand.
