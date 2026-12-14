"""Options of the eye_of_wisdom style (14 Dec 2026): every one chosen per video from the Sheet, or 'random'.

All options keep the same colours and the same calm look (Arjun: "color haru effect haru chai yeai huni"); they only
change the details, so 1,000 videos don't all look like one template. 'random' is drawn once per video from its
ID, saved in eow_recipe.json and kept on a re-render.

  effect           dust (faint dust + vignette + grain, the competitor's) | dust_soft | film (grain, flicker, specks)
                   | glow (soft bloom on the light parts) | starfall (twinkling stars, slow falling sparkles)
                   | haze (slow drifting mist)
  caption_style    center_big (~104 px white semibold, middle) | center_small (~60 px, middle) | bottom (~58 px, low)
                   | serif (white italic serif, middle) | caps (ALL CAPS semibold, middle)
  card_style       stars (grey italic serif title) | gold (gold title) | ornament (a thin line and a star under the
                   title) | number ("CHAPTER 2" above the title)
  music_mood       calm_pads | warm | soft_piano | celestial_bells | warm_strings   (calm, not cinematic, not sad)
  footage_mix      off | light (~1 slot in 6 is free-licence real footage) | medium (~1 in 3)
  picture_seconds  10-25 (competitor) | 8-15 | 5-8 | 15-30
"""
import hashlib
import math
import random
import subprocess
from pathlib import Path

from common import ASSETS_DIR, StepError

OPTIONS = {
    "effect": ["dust", "dust_soft", "film", "glow", "starfall", "haze"],
    "caption_style": ["center_big", "center_small", "bottom", "serif", "caps"],
    "card_style": ["stars", "gold", "ornament", "number"],
    "music_mood": ["calm_pads", "warm", "soft_piano", "celestial_bells", "warm_strings"],
    "footage_mix": ["off", "light", "medium"],
    "picture_seconds": ["10-25", "8-15", "5-8", "15-30"],
}
DEFAULTS = {"effect": "dust", "caption_style": "center_big", "card_style": "stars", "music_mood": "calm_pads",
            "footage_mix": "off", "picture_seconds": "10-25"}
# random never picks these (they change the video too much to happen by chance)
NOT_RANDOM = {"footage_mix": ["medium"], "picture_seconds": ["5-8", "15-30"]}

FONTS = ASSETS_DIR / "fonts"
# caption styles: font, px, centre y (share of height), max words, max characters a line, lines, upper case
CAPTIONS = {
    "center_big":   dict(font="FiraSans-SemiBold.ttf", px=104, y=0.50, words=7, chars=26, lines=2, upper=False),
    "center_small": dict(font="FiraSans-SemiBold.ttf", px=62, y=0.50, words=10, chars=40, lines=2, upper=False),
    "bottom":       dict(font="FiraSans-SemiBold.ttf", px=58, y=0.86, words=10, chars=56, lines=1, upper=False),
    "serif":        dict(font="Merriweather-BoldItalic.ttf", px=80, y=0.50, words=7, chars=28, lines=2, upper=False),
    "caps":         dict(font="FiraSans-SemiBold.ttf", px=90, y=0.50, words=6, chars=22, lines=2, upper=True),
}
INTRO_CAPTION = dict(font="FiraSans-SemiBold.ttf", px=42, y=0.91, words=10, chars=56, lines=1, upper=False)

MUSIC = {   # prompt for a music service; the free generated fallback uses music_gen.py's mood number
    "calm_pads": ("soft ambient pads, slow and calm, spiritual, hopeful, no drums, no vocals, not cinematic, not sad", 4),
    "warm": ("warm gentle ambient bed with soft major chords, peaceful, no drums, no vocals, not cinematic, not sad", 0),
    "soft_piano": ("slow soft felt piano notes over light ambient pads, calm, hopeful, no drums, no vocals, not sad", 4),
    "celestial_bells": ("airy ambient pads with soft distant chimes and bells, calm, heavenly, no drums, no vocals", 0),
    "warm_strings": ("slow warm string pads, calm and hopeful, no percussion, no vocals, not cinematic, not sad", 0),
}

FOOTAGE_QUERIES = ["night sky stars timelapse", "milky way night", "candle flame dark", "full moon clouds night",
                   "ocean waves night moon", "misty forest night", "hands holding light", "sunrise clouds golden",
                   "aurora night sky", "meteor shower", "starry sky mountains", "lantern in the dark"]


ALIASES = {"effect": "effect", "effects": "effect", "caption": "caption_style", "captions": "caption_style",
           "caption_style": "caption_style", "card": "card_style", "cards": "card_style", "card_style": "card_style",
           "music": "music_mood", "mood": "music_mood", "music_mood": "music_mood", "footage": "footage_mix",
           "footage_mix": "footage_mix", "seconds": "picture_seconds", "picture": "picture_seconds",
           "picture_seconds": "picture_seconds"}


def from_notes(notes):
    """the row's Notes cell -> ({option: value}, [chapter titles]).
    Lines it reads (anything else in Notes is left alone):
      eow: effect=film; caption=serif; card=gold; music=soft_piano; footage=light; seconds=10-25
      eow-chapters: Why Tonight Is NOT an Ordinary Night... | What If the Silence Was Never Empty? | ..."""
    import re
    opts, chapters = {}, []
    for line in str(notes or "").splitlines():
        m = re.match(r"^\s*eow\s*:\s*(.*)$", line, re.I)
        if m:
            for part in re.split(r"[;,]", m.group(1)):
                if "=" in part:
                    k, v = [x.strip() for x in part.split("=", 1)]
                    key = ALIASES.get(k.lower().replace(" ", "_"))
                    if not key:
                        raise StepError("eow_recipe", f"Notes 'eow:' has an unknown option '{k}': use effect, caption, card, "
                                        "music, footage, seconds", retry=False)
                    opts[key] = v
        m = re.match(r"^\s*eow-chapters\s*:\s*(.*)$", line, re.I)
        if m:
            chapters = [x.strip() for x in m.group(1).split("|") if x.strip()]
    return opts, chapters


def clean(name, value):
    v = str(value or "").strip().lower().replace(" ", "_").replace("–", "-")
    if v in ("", "default"):
        return ""
    if v == "random" or v in OPTIONS[name]:
        return v
    raise StepError("eow_recipe", f"{name} '{value}': use one of {', '.join(OPTIONS[name])} or random", retry=False)


def resolve(job_name, chosen):
    """chosen: {option: value or '' or 'random'} -> every option set; random is drawn from the job's name"""
    out = {}
    for k, opts in OPTIONS.items():
        v = chosen.get(k) or DEFAULTS[k]
        if v == "random":
            pool = [o for o in opts if o not in NOT_RANDOM.get(k, [])]
            h = int(hashlib.sha1(f"{job_name}:{k}".encode()).hexdigest(), 16)
            v = pool[h % len(pool)]
        out[k] = v
    return out


def seconds_range(recipe):
    lo, hi = recipe["picture_seconds"].split("-")
    return float(lo), float(hi)


# ---------------------------------------------------------------- particle loops (made once per work folder)
def _write_loop(path, frames_fn, n, w, h, fps):
    tmp = path.with_suffix(".part.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", str(fps),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(tmp)],
                         stdin=subprocess.PIPE)
    for k in range(n):
        p.stdin.write(frames_fn(k).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise StepError("eow_render", f"could not make {path.name}")
    tmp.replace(path)
    return path


def loop(kind, work, fps=30):
    """12 s seamless grey loops: specks (film), twinkle (starfall), haze. White = shown."""
    import cv2
    import numpy as np
    f = Path(work) / "assets" / f"eow_{kind}_12s.mp4"
    if f.exists() and f.stat().st_size > 20000:
        return f
    f.parent.mkdir(parents=True, exist_ok=True)
    T, N = 12, 12 * fps
    rnd = random.Random(7)
    if kind == "specks":
        W, H = 1920, 1080
        ev = [(rnd.randrange(N), rnd.uniform(0, W), rnd.uniform(0, H), rnd.choice(["dot", "dot", "hair"]), rnd.uniform(0, 6.28))
              for _ in range(220)]

        def fr(k):
            im = np.zeros((H, W), np.uint8)
            for (k0, x, y, typ, a) in ev:
                if k0 <= k < k0 + 2:
                    if typ == "dot":
                        cv2.circle(im, (int(x), int(y)), rnd.choice([1, 2, 2, 3]), 200, -1, cv2.LINE_AA)
                    else:
                        x2, y2 = int(x + 40 * math.cos(a)), int(y + 40 * math.sin(a))
                        cv2.line(im, (int(x), int(y)), (x2, y2), 150, 1, cv2.LINE_AA)
            if k % 97 < 3:   # a faint vertical scratch now and then
                x = int(rnd.uniform(0.1, 0.9) * W)
                cv2.line(im, (x, 0), (x + 4, H), 70, 1, cv2.LINE_AA)
            return im
        return _write_loop(f, fr, N, W, H, fps)
    if kind == "twinkle":
        W, H = 1920, 1080
        stars = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(0.8, 1.8), rnd.choice([1, 2, 3]), rnd.uniform(0, 6.28))
                 for _ in range(140)]
        falls = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(0, 6.28)) for _ in range(9)]

        def fr(k):
            t = k / fps
            im = np.zeros((H, W), np.uint8)
            for x, y, r, m, ph in stars:
                v = max(0.0, math.sin(2 * math.pi * m * t / T + ph))
                if v > 0.2:
                    cv2.circle(im, (int(x), int(y)), int(round(r)), int(230 * v), -1, cv2.LINE_AA)
            for x, y, ph in falls:     # slow falling sparkles, one pass per loop
                yy = (y + H * t / T) % H
                xx = x + 25 * math.sin(2 * math.pi * t / T + ph)
                for j in range(6):
                    cv2.circle(im, (int(xx), int(yy - j * 7)), max(1, 3 - j // 2), int(220 * (1 - j / 6)), -1, cv2.LINE_AA)
            return cv2.GaussianBlur(im, (0, 0), 0.8)
        return _write_loop(f, fr, N, W, H, fps)
    if kind == "haze":
        W, H = 480, 270
        blobs = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(60, 140), rnd.uniform(0.3, 0.7), rnd.uniform(0, 6.28))
                 for _ in range(14)]

        def fr(k):
            t = k / fps
            im = np.zeros((H, W), np.float32)
            for x, y, r, a, ph in blobs:
                xx = (x + W * t / T) % (W + 2 * r) - r
                yy = y + 12 * math.sin(2 * math.pi * t / T + ph)
                cv2.circle(im, (int(xx), int(yy)), int(r), float(a), -1)
            im = cv2.GaussianBlur(im, (0, 0), 40)
            return np.clip(im * 255, 0, 255).astype(np.uint8)
        return _write_loop(f, fr, N, W, H, fps)
    raise StepError("eow_render", f"unknown loop {kind}")


def effect_graph(effect, dust, work, W, H, FPS, first_input):
    """extra ffmpeg inputs and the filter chain [0:v] -> [v] for an effect. Inputs are numbered from first_input."""
    lut = {"dust": 0.55, "dust_soft": 0.32, "film": 0.25, "glow": 0.45, "starfall": 0.30, "haze": 0.30}[effect]
    vig = {"dust": 0.75, "dust_soft": 0.6, "film": 0.85, "glow": 0.7, "starfall": 0.75, "haze": 0.7}[effect]
    grain = {"dust": 8, "dust_soft": 6, "film": 14, "glow": 7, "starfall": 7, "haze": 7}[effect]
    inputs = ["-stream_loop", "-1", "-i", str(dust)]
    layers = [(first_input, lut, W, H)]
    extra = {"film": ("specks", 0.9), "starfall": ("twinkle", 0.85), "haze": ("haze", 0.22)}.get(effect)
    if extra:
        inputs += ["-stream_loop", "-1", "-i", str(loop(extra[0], work, FPS))]
        layers.append((first_input + 1, extra[1], W, H))
    fc, last = [], "0:v"
    if effect == "glow":
        fc.append("[0:v]format=gbrp,split[g0][g1];[g1]scale=480:270,gblur=sigma=5,scale=1920:1080[gb];"
                  "[g0][gb]blend=all_mode=screen:all_opacity=0.30,format=yuv420p[gl]")
        last = "gl"
    for k, (idx, a, w, h) in enumerate(layers):
        fc.append(f"[{idx}:v]format=gray,scale={w}:{h},lutyuv=y=val*{a},setpts=PTS-STARTPTS[m{k}];"
                  f"color=c=white:s={w}x{h}:r={FPS},format=rgba[w{k}];[w{k}][m{k}]alphamerge[d{k}];"
                  f"[{last}][d{k}]overlay=shortest=1:format=auto[o{k}]")
        last = f"o{k}"
    tail = f"[{last}]vignette=angle={vig}"
    if effect == "film":
        tail += ",eq=eval=frame:brightness='0.012*sin(2*PI*t*1.7)+0.006*sin(2*PI*t*7.3)'"
    tail += f",noise=c0s={grain}:c0f=t+u,format=yuv420p[v]"
    fc.append(tail)
    return inputs, ";".join(fc) + ";"
