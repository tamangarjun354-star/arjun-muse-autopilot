# Writing the script (title-only rows)

The output is **narration only**: the exact words the voice will say. Nothing else goes in `script.txt`.

## Research first (no invented facts)
1. Search the web for the title. Read at least 3 reliable sources (encyclopaedias, museums, universities, major news outlets, official records). Save them in `<job>/sources.md` as title + URL + 1-2 facts taken from each.
2. Every name, date, number and quote in the script must appear in `sources.md`. If sources disagree, say so in the narration ("estimates range from … to …") or leave the detail out.
3. Never invent quotes, statistics, or dialogue presented as real. For true crime: no speculation presented as fact, no naming of uncharged suspects, and respectful language about victims.
4. If the title rests on a false or unverifiable premise, write the video around what *is* known and say what isn't.

## Length
- Target words = `Minutes` × the voice's real pace. Always run `plan.py check-script --job <dir> --minutes <m> --voice <voice id> --speed <voice_speed>`: it uses the pace `ai33.py tts` measured on earlier videos with that voice (`voice_pace.json`), or 150 words a minute for a new voice, and reports the target and allowed range (±15% under 5 min, ±10% from 5 min). Aim for the target, not the edge of the range. (Live: George reads about 171 words a minute on long scripts, so 3,000 words gave 16 minutes, not 20.)
- For 20+ minutes: write it in parts (outline → sections of about 1,500 words → join), keeping facts consistent with `sources.md`.

## Shape
- **Hook (first 2-3 sentences):** the most surprising true fact or question. No "In this video…", no "Welcome back".
- **Body:** in time order, or as numbered points for explainer and list topics. Each paragraph moves the story forward. Change scene every 1-3 sentences: a new place, person, object or idea, so there is something new to show.
- **Ending:** a payoff or reflection that answers the hook. No "like and subscribe", no calls to action.
- Sentences of 8-25 words, spoken style, active voice. Spell out symbols ("percent", "dollars"). Write years and numbers as they should be read ("nineteen twenty-two" is optional, since the TTS reads "1922" fine).
- Use the `language` setting. Follow `channel_notes` and the row's `Notes`.

## Forbidden in script.txt (`check-script` rejects these)
Headings, `#`, `**bold**`, bullet points, `[stage directions]`, `(music)`/`(pause)`-style directions, speaker labels like `Narrator:`, scene numbers, URLs.

## When the row already has a script
Only clean it: remove headings, labels, directions and links. **Do not change the wording or facts.** If cleaning removed more than 5% of the words, log it.

## Style folk_celestial (slow spiritual story videos, like PATH OF INSPIRATION)
The voice speaks to one listener ("you"), calm and warm, about what the sky and the date mean for them. Measured on their videos (13 Dec 2026): 36-39 minutes, about 140 words a minute, one video a day. Write **new words every time**: never copy another channel's script or lines, only this order of parts.
1. **Hook (0:00-0:40):** what happened yesterday or what happens today, in the second person ("Yesterday the universe asked one thing of you…", "This week the sky changes direction…"). No greeting.
2. **Promise (~1:00):** "In this message I will show you … I will give you three signs that … and one warning, because …". Keep the promise: the signs and the warning come later, each clearly announced.
3. **"Not by accident" (~1:40):** one or two lines that this message reached them for a reason.
4. **Comment line (~2:00):** ask them to write two or three words in the comments (e.g. "I am ready", "I received it"). Change the words every video.
5. **Subscribe line (~2:10)**, one sentence. If `channel_notes` names a product, one or two calm sentences about it here; never invent one.
6. **Body (2:30 to about 30:00):** the real sky facts of the date (planets, moon phase, retrogrades, eclipses), then sign one, sign two, sign three, then the warning, each 4-7 minutes with a short story or everyday example. Facts about the sky only from `sources.md` (an astronomy or almanac source for dates and positions); meanings are written as spiritual belief ("many believe…", "this is a time to…"), never as guaranteed outcomes, money promises or health claims.
7. **Affirmations (about the last 6 minutes):** 15-30 short lines in the first person ("I receive what is mine. I release what is not."), slow, one per sentence.
8. **Close:** the comment words again, and one line of blessing.
Short sentences (6-18 words), many pauses (full stops), no lists, no headings. A daily title follows their pattern but in our own words: the date or the sky event + what it means for the listener, a few words in capitals, at most 90 characters (e.g. "DECEMBER 14: The Door You Prayed For Opens QUIETLY").
